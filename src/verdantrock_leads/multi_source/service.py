"""Shared discovery service: safe metadata centrally, lawful content by source."""
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import time
from uuid import uuid4
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import select
from sqlalchemy.orm import Session
from shapely import wkt
from ..config import Config
from ..classifier import classify
from ..geo import Boundary, fetch_boundary
from ..models import ScanJob, PlaceRecord, Company, SourceRecord
from ..storage import make_engine, persist, record_assessment, add_review
from ..rules import rule_hash
from .config import ProviderConfig
from .evaluation import overlap
from .http import Transport
from .odbl_store import ODbLStore
from .policy import allowed, require_fields, PolicyError
from .registry import create_adapter
from .types import Candidate, SearchRequest, ProviderError
from .usage import UsageLedger, timestamp
from .google_errors import safe_diagnostics


def database_path(config: Config) -> Path:
    if not config.app.database_url.startswith("sqlite:///"):
        raise ProviderError("sqlite_required")
    return Path(config.app.database_url.removeprefix("sqlite:///"))


def migrate(config: Config) -> dict:
    """Always back up an existing DB through SQLite before applying migrations."""
    path = database_path(config)
    backup = None
    if path.exists():
        backup = path.parent / "backups" / f"pre_migrate_{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}.sqlite3"
        backup.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(path) as source, sqlite3.connect(backup) as destination:
            source.backup(destination)
            if destination.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ProviderError("backup_integrity_failed")
    path.parent.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[3]
    alembic = AlembicConfig(str(root / "alembic.ini"))
    alembic.set_main_option("script_location", str(root / "migrations"))
    alembic.set_main_option("sqlalchemy.url", config.app.database_url)
    command.upgrade(alembic, "head")
    with sqlite3.connect(path) as con:
        revision = con.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    return {"backup":str(backup) if backup else None, "revision":revision}


def boundary_for(config: Config, country: str, region: str) -> tuple[Boundary, str | None]:
    """Read a pinned historical boundary only; never fetch outside the Worker."""
    if not database_path(config).is_file():
        raise ProviderError('worker_execution_required')
    with Session(make_engine(config.app.database_url)) as session:
        job = session.scalar(select(ScanJob).where(ScanJob.country_code==country, ScanJob.region==region,
                                                  ScanJob.status=="completed").order_by(ScanJob.created_at.desc()))
        if job:
            return Boundary(wkt.loads(job.boundary_wkt), job.boundary_url, job.boundary_license, job.boundary_id), job.source_version
    raise ProviderError('worker_execution_required')


def _save_ids(path: Path, candidates: list[Candidate], policies: dict) -> int:
    now, count = timestamp(), 0
    with sqlite3.connect(path) as con:
        for candidate in candidates:
            if allowed(candidate.source_provider, "source_record_id", "identifiers", policies):
                exists = con.execute("SELECT 1 FROM provider_identifiers WHERE provider=? AND source_record_id=?",
                                     (candidate.source_provider,candidate.source_record_id)).fetchone()
                con.execute("INSERT INTO provider_identifiers VALUES (?,?,?,?) ON CONFLICT(provider,source_record_id) "
                            "DO UPDATE SET last_seen_at=excluded.last_seen_at", (candidate.source_provider,candidate.source_record_id,now,now))
                count += not bool(exists)
    return count


def search_source(config: Config, providers: ProviderConfig, provider: str, request: SearchRequest,
                  *, boundary: Boundary | None = None, adapter=None, enable_once: bool = False,
                  details_id: str | None = None) -> dict:
    """Do not return raw Google contents to CLI/logging callers; details DTOs belong in adapter API."""
    # No approved Worker plan/Operation/modern reservation is carried by this
    # legacy call. enable_once is not admission. Explicit adapters remain an
    # isolated offline test seam, never an option on the runtime CLI.
    configured = providers.providers.get(provider)
    if adapter is not None:
        require_offline_adapter(adapter)
    if adapter is None and not (configured and provider == 'osm' and configured.options.get('mode') == 'local'):
        raise ProviderError('worker_execution_required')
    if provider not in providers.providers:
        raise ProviderError("unknown_provider")
    spec = providers.providers[provider].model_copy(deep=True)
    if not spec.enabled and not enable_once:
        raise ProviderError("provider_disabled")
    if request.country_code not in spec.countries or request.region not in spec.regions:
        raise ProviderError("provider_region_disabled")
    path = database_path(config)
    if not path.exists():
        raise ProviderError("run_init_db_first")
    require_offline_database(path)
    if provider == 'osm':
        require_offline_database(Path(spec.options.get('database','data/osm_leads.sqlite3')))
    local_osm = provider=='osm' and (spec.options.get('mode')=='local' or getattr(adapter,'mode',None)=='local')
    local_backups=[]
    if local_osm:
        if boundary is None:raise ProviderError('local_boundary_required')
        from .osm_local import backup_local_database
        for target in (path,Path(spec.options.get('database','data/osm_leads.sqlite3'))):
            backup=backup_local_database(target)
            if backup:local_backups.append(backup)
        spec.options['boundary_wkt']=boundary.geometry.wkt
    run_id, started, clock_start = str(uuid4()), timestamp(), time.monotonic()
    # Task parameters are user-defined, not text copied from provider responses.
    parameters = request.model_dump(mode="json")
    parameters["rule_hash"] = rule_hash(config)
    if boundary:
        parameters.update(boundary_id=boundary.boundary_id,boundary_license=boundary.license,boundary_url=boundary.source_url)
    stats = {"run_id":run_id,"provider":provider,"status":"running", "returned_candidates":0,
             "processed_candidates":0,"industry_candidates":None if provider=="google_places" else 0,
             "review_candidates":None if provider=="google_places" else 0,"human_confirmed":0,
             "possible_duplicates":None if provider=="google_places" else 0,"new_records":0,"duplicate_source_records":0,"outside_boundary":0,
             "invalid_records":0,"excluded":0,"unmatched":0,"query_errors":0,"queries":0,
             "permitted_ids_saved":0,"truncated":False,"has_next_page":False,"exhaustive_selected_query":False,
             "full_administrative_coverage":False,"source_version":None,
             "scope":None,"duration_seconds":0.0,"requests":0,"estimated_usd":0.0}
    stats["data_available"] = False
    with sqlite3.connect(path) as con:
        con.execute("INSERT INTO provider_runs VALUES (?,?,?,?,?,?,?,?)",
                    (run_id,provider,started,None,"running",json.dumps(parameters),"{}",None))
    ledger = UsageLedger(path, initialize=False)
    # Local parsing / explicit in-memory adapter fixtures require no HTTP client.
    transport = None if adapter is not None or local_osm else Transport(ledger,provider,run_id,providers.limits[provider],config.app.user_agent)
    error_code = None
    try:
        if enable_once:
            local = providers.model_copy(deep=True)
            local.providers[provider].enabled = True
        else:
            local = providers
        if local_osm:
            local = local.model_copy(deep=True)
            local.providers[provider].options.update(boundary_wkt=boundary.geometry.wkt)
        source = adapter or create_adapter(local,provider,transport)
        if details_id:
            from .types import SearchBatch
            batch = SearchBatch(candidates=[source.details(details_id,request)], returned=1, queries=1, scope="live_details_no_content_output")
        else:
            batch = source.search(request)
        if any(candidate.metadata.get('synthetic') for candidate in batch.candidates):
            raise ProviderError('synthetic_import_denied')
        stats.update(returned_candidates=batch.returned,invalid_records=batch.invalid,queries=batch.queries,
                     truncated=batch.truncated,has_next_page=batch.has_next_page,exhaustive_selected_query=batch.exhaustive,
                     source_version=batch.source_version,scope=batch.scope,decoded_bytes=batch.decoded_bytes)
        stats["data_available"] = not batch.error_code or batch.returned > 0
        if provider == "google_places":
            # Do not classify, spatially filter, join IDs to companies, or store Google-derived data.
            stats["permitted_ids_saved"] = _save_ids(path,batch.candidates,providers.field_policies)
            stats["processed_candidates"] = len(batch.candidates)
        else:
            odbl = None
            if provider == "osm":
                osm_path = Path(spec.options.get("database","data/osm_leads.sqlite3"))
                if osm_path.resolve() == path.resolve():
                    raise PolicyError("odbl_database_must_be_separate")
                odbl = ODbLStore(osm_path)
            for candidate in batch.candidates:
                if candidate.source_provider != provider:
                    raise PolicyError("adapter_source_mismatch")
                if not allowed(provider,"company_name","odbl" if odbl else "central",providers.field_policies):
                    raise PolicyError("content_storage_denied")
                fields = set(candidate.model_dump()) | {"industry_category","lead_priority","match_score","status","role","evidence"}
                if provider == "overture":
                    fields |= set(candidate.metadata.get("independent_record",{}))
                require_fields(provider,fields,"odbl" if odbl else "central",providers.field_policies)
                if candidate.latitude is None or candidate.longitude is None:
                    stats["invalid_records"] += 1
                    continue
                if boundary and not boundary.contains(candidate.longitude,candidate.latitude):
                    stats["outside_boundary"] += 1
                    continue
                stats["processed_candidates"] += 1
                # Unnamed industrial facilities remain unknown, not invented enterprise names.
                match = classify(candidate.model_copy(update={"company_name":candidate.company_name or ""}),
                                 config.industries,config.scoring,config.taxonomy_map,config.roles)
                if match.status in {"matched","review"}:
                    stats["industry_candidates"] += 1
                if match.status == "review": stats["review_candidates"] += 1
                if match.status == "excluded": stats["excluded"] += 1
                if match.status == "unmatched": stats["unmatched"] += 1
                if odbl:
                    is_new = (odbl.save_local if local_osm else odbl.save)(candidate,match.model_dump(),rule_hash(config))
                    stats["new_records"] += is_new
                    stats["duplicate_source_records"] += not is_new
                elif provider == "overture":
                    # Original provenance, never reconstruct data from another provider's fields.
                    record = PlaceRecord.model_validate(candidate.metadata["independent_record"])
                    with Session(make_engine(config.app.database_url)) as session, session.begin():
                        if match.status != "unmatched":
                            record_assessment(session,record,match,rule_hash(config))
                        if match.status in {"matched","review"}:
                            if match.match_score >= config.search_rules.review_min_score:
                                outcome = persist(session,record,match)
                                stats["new_records"] += outcome=="new"
                                stats["duplicate_source_records"] += outcome=="duplicate"
                                stats["possible_duplicates"] += outcome=="review"
                            if match.status == "review":
                                add_review(session,record,"industry classification needs verification",match.evidence)
                else:
                    raise PolicyError("provider_policy_unreviewed")
            if odbl:
                stats["pending_human_review_in_source_store"] = odbl.quality_report()["pending_human_review"]
        stats["status"] = "limited" if batch.truncated else "completed"
        if batch.error_code:
            error_code = ProviderError(batch.error_code).code
            if provider == "google_places" and batch.error_diagnostics is not None:
                stats["error_diagnostics"] = safe_diagnostics(batch.error_diagnostics)
            stats["status"] = "stopped"
            stats["query_errors"] += 1
    except KeyboardInterrupt:
        stats["status"],error_code = "cancelled","cancelled"
    except ProviderError as exc:
        stats["status"],error_code = "stopped",exc.code
        if provider == "google_places" and exc.diagnostics is not None:
            stats["error_diagnostics"] = safe_diagnostics(exc.diagnostics)
        stats["query_errors"] += 1
    except Exception:
        # No exception text or traceback: arbitrary adapter/validation errors may carry source contents.
        stats["status"],error_code = "failed","source_processing_error"
        stats["query_errors"] += 1
    stats["duration_seconds"] = round(time.monotonic()-clock_start,3)
    if local_osm:
        stats['local_mode_backups']=local_backups
        stats['resources']=getattr(source,'statistics',{}) if 'source' in locals() else {}
    if provider == 'osm' and error_code:
        from .reliability import describe_failure
        stats['failure'] = describe_failure(error_code)
        stats['unfinished_bbox'] = list(request.bbox)
    usage = ledger.summary(run_id=run_id)
    stats.update(requests=usage["requests"],estimated_usd=usage["estimated_usd"])
    stats.update(response_bytes_received=getattr(transport,'response_bytes_received',0),http_status_codes=getattr(transport,'http_status_codes',[]),
                 resource_measurement_scope='HTTP 200 body bytes and decoded Arrow data; error/S3 network bytes unavailable')
    if not stats["data_available"] and usage["requests"]:
        stats["queries"] = 1  # one attempted logical query/extraction, no successful result
    ended = timestamp()
    with sqlite3.connect(path) as con:
        con.execute("UPDATE provider_runs SET ended_at=?,status=?,statistics_json=?,error_code=? WHERE id=?",
                    (ended,stats["status"],json.dumps(stats),error_code,run_id))
    log_path = Path(config.app.log_dir) / f"source_{run_id}.json"
    log_path.parent.mkdir(parents=True,exist_ok=True)
    log_path.write_text(json.dumps({"started_at":started,"ended_at":ended,"parameters":parameters,"statistics":stats,
                                    "error_code":error_code},ensure_ascii=False,indent=2),encoding="utf-8")
    return {**stats,"error_code":error_code}


def require_offline_adapter(adapter):
    """Known online adapters cannot use the isolated fixture injection seam."""
    from .google_places import GooglePlaces
    from .overture import OvertureSource
    from .osm import OSMSource
    if (adapter is None or isinstance(adapter,(GooglePlaces,OvertureSource)) or
            isinstance(adapter,OSMSource) and adapter.options.get('mode','online')!='local'):
        raise ProviderError('worker_execution_required')


def require_offline_database(path):
    """Legacy fixtures/local parsing cannot become a desktop authority writer."""
    from ..worker.store import protect
    protect(path)
    if any((Path(path).parent/name).exists() for name in
            ('windows-dev-profile.json','owner-host.json','desktop-connection.json')):
        raise ProviderError('worker_execution_required')


def source_runs(config: Config, provider: str | None = None, limit: int = 20) -> list[dict]:
    with sqlite3.connect(database_path(config)) as con:
        rows = con.execute("SELECT id,provider,started_at,ended_at,status,parameters_json,statistics_json,error_code FROM provider_runs" +
                           (" WHERE provider=?" if provider else "") + " ORDER BY started_at DESC LIMIT ?",
                           ([provider] if provider else [])+[limit]).fetchall()
    return [{"run_id":i,"provider":p,"started_at":s,"ended_at":e,"status":t,
             "parameters":json.loads(params),"statistics":json.loads(stats),"error_code":error}
            for i,p,s,e,t,params,stats,error in rows]


def compare_sources(config: Config, providers: ProviderConfig) -> dict:
    """Read existing lawful data; comparison does not issue more API requests."""
    with Session(make_engine(config.app.database_url)) as session:
        enterprise = []
        for company in session.scalars(select(Company)):
            independent = session.scalar(select(SourceRecord).where(SourceRecord.company_id==company.internal_id,
                                                                     SourceRecord.source_provider=="overture"))
            if independent:
                enterprise.append(Candidate(source_provider="overture",source_record_id=independent.source_record_id,
                    company_name=company.company_name,country_code=company.country_code,website=company.website))
        baseline = session.scalar(select(ScanJob).where(ScanJob.status=="completed").order_by(ScanJob.created_at.desc()))
        baseline_id = baseline.id if baseline else None
    path = Path(providers.providers["osm"].options.get("database","data/osm_leads.sqlite3"))
    osm = ODbLStore(path).records() if path.exists() else []
    osm_comparison = (overlap(osm,enterprise) if path.exists() else
                      {"status":"unavailable","possible_overlap":None,"reason":"no_successful_osm_dataset"})
    from ..scanning import load_coverage
    return {"latest_runs":source_runs(config),"task2_pinned_baseline":load_coverage(config,baseline_id) if baseline_id else None,
            "osm_vs_retained_overture_enterprises":osm_comparison,
            "google_entity_comparison":"not_performed_standard_terms_no_derivative_crm_analysis",
            "coverage_warning":"bounded extracts, selected OSM tags and ranked Google queries have different recall; search hits are not verified clients"}
