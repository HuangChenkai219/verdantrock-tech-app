"""Task orchestration shared by CLI and future service layer."""
import json
import logging
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from uuid import uuid4
from sqlalchemy.orm import Session
from .classifier import classify
from .config import Config
from .geo import fetch_boundary
from .models import SearchTask, TaskRun, utcnow
from .providers import OvertureAdapter, ProviderAdapter
from .storage import add_review, make_engine, persist, record_assessment
from .rules import rule_hash
from .multi_source.policy import require_central, require_fields


@dataclass
class Metrics:
    raw_candidates: int = 0
    industry_passed: int = 0
    new_companies: int = 0
    updated_companies: int = 0
    duplicate_records: int = 0
    review_items: int = 0
    errors: int = 0
    outside_boundary: int = 0
    excluded: int = 0
    review_candidates: int = 0
    duration_seconds: float = 0.0


def _logger(log_dir: str, run_id: str) -> logging.Logger:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"verdantrock.{run_id}")
    logger.setLevel(logging.INFO)
    handler = logging.FileHandler(Path(log_dir) / f"{run_id}.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def run(config: Config, country_code: str, region_name: str, industry_group: str | None = None,
        max_records: int | None = None, max_scan_records: int | None = None,
        dry_run: bool = False, provider: ProviderAdapter | None = None,
        max_read_mb: int | None = None) -> tuple[str, Metrics]:
    from .multi_source.types import ProviderError
    if provider is None or isinstance(provider,OvertureAdapter):
        raise ProviderError('worker_execution_required')
    from .multi_source.service import database_path,require_offline_database
    if not dry_run:
        require_offline_database(database_path(config))
    country = config.country(country_code)
    region = config.region(country_code, region_name)
    industries = [x for x in config.industries if industry_group is None or x.group == industry_group]
    if not industries:
        raise ValueError(f"Unknown or empty industry group: {industry_group}")
    max_records = max_records or config.search_rules.max_records
    max_scan_records = max_scan_records or config.search_rules.max_scan_records
    max_read_mb = max_read_mb or config.search_rules.max_download_mb
    if not (1 <= max_records <= 100_000 and max_records <= max_scan_records <= 1_000_000
            and 1 <= max_read_mb <= 4096):
        raise ValueError("Invalid record limits")
    run_id = str(uuid4())
    logger = _logger(config.app.log_dir, run_id)
    start = time.monotonic()
    metrics = Metrics()
    provider = provider or OvertureAdapter(config.app.request_timeout_seconds, config.app.user_agent)
    current_rule_hash = rule_hash(config)
    logger.info("run_id=%s started country=%s region=%s industry_group=%s dry_run=%s", run_id,
                country_code, region_name, industry_group, dry_run)
    engine = None
    task_id = None
    try:
        boundary = fetch_boundary(country, region, config.app.request_timeout_seconds, config.app.user_agent)
        source_version = provider.version()
        logger.info("boundary=%s bbox=%s boundary_license=%s source=Overture version=%s",
                    boundary.boundary_id, boundary.bbox, boundary.license, source_version)
        if not dry_run:
            engine = make_engine(config.app.database_url)
            with Session(engine) as session, session.begin():
                task = SearchTask(country_code=country_code, region=region_name, industry_group=industry_group,
                                  parameters_json=json.dumps({"max_records": max_records,
                                                              "max_scan_records": max_scan_records,
                                                              "max_read_mb": max_read_mb,
                                                              "bbox": boundary.bbox, "boundary_id": boundary.boundary_id}))
                session.add(task)
                session.flush()
                task_id = task.id
                session.add(TaskRun(id=run_id, task_id=task_id, status="running", source_version=source_version))
        for record in provider.iter_places(boundary.bbox, country_code, region_name,
                                           max_scan_records, config.search_rules.batch_size,
                                           max_read_mb):
            require_central(record.source_provider)
            if config.provider_field_policies is not None:
                require_fields(record.source_provider,set(record.model_dump()),"log",config.provider_field_policies)
                require_fields(record.source_provider,set(record.model_dump()),"central",config.provider_field_policies)
            metrics.raw_candidates += 1
            if not boundary.contains(record.longitude, record.latitude):
                metrics.outside_boundary += 1
                continue
            try:
                match = classify(record, industries, config.scoring, config.taxonomy_map, config.roles)
                if match.status == "excluded":
                    metrics.excluded += 1
                    logger.info("industry_excluded source_record_id=%s name=%s evidence=%s",
                                record.source_record_id, record.company_name, match.evidence)
                    if not dry_run and engine is not None:
                        with Session(engine) as session, session.begin():
                            record_assessment(session, record, match, current_rule_hash)
                    continue
                if match.status == "unmatched":
                    continue
                metrics.industry_passed += 1
                if match.status == "review":
                    metrics.review_candidates += 1
                if dry_run:
                    logger.info("dry_candidate id=%s name=%s score=%s status=%s", record.source_record_id,
                                record.company_name, match.match_score, match.status)
                elif engine is not None:
                    with Session(engine) as session, session.begin():
                        record_assessment(session, record, match, current_rule_hash)
                        if match.match_score < config.search_rules.review_min_score:
                            if add_review(session, record, "weak industry evidence", match.evidence):
                                metrics.review_items += 1
                        else:
                            outcome = persist(session, record, match)
                            if outcome == "new": metrics.new_companies += 1
                            elif outcome == "updated": metrics.updated_companies += 1
                            elif outcome == "duplicate": metrics.duplicate_records += 1
                            elif outcome == "review": metrics.review_items += 1
                            if match.status == "review" and outcome in ("new", "updated"):
                                if add_review(session, record, "industry classification needs verification", match.evidence):
                                    metrics.review_items += 1
                if metrics.industry_passed >= max_records:
                    break
            except Exception:
                metrics.errors += 1
                logger.exception("record_error source_record_id=%s", record.source_record_id)
        invalid_records = getattr(provider, "invalid_records", 0)
        metrics.raw_candidates = max(metrics.raw_candidates, getattr(provider, "scanned_records", 0))
        metrics.errors += invalid_records
        source_exhausted = bool(getattr(provider, "exhausted", False))
        logger.info("source_exhausted=%s read_limit_reached=%s; a bounded collect is not a region coverage claim",
                    source_exhausted, getattr(provider, "limit_reached", False))
        if invalid_records:
            logger.warning("invalid_source_records=%s", invalid_records)
        logger.info("source_scan raw_records=%s decoded_bytes=%s bbox=%s", metrics.raw_candidates,
                    getattr(provider, "decoded_bytes", "unknown"), boundary.bbox)
        status = "completed"
    except KeyboardInterrupt:
        status = "cancelled"
        logger.warning("run cancelled")
    except Exception:
        status = "failed"
        metrics.errors += 1
        logger.exception("run failed")
    finally:
        metrics.duration_seconds = round(time.monotonic() - start, 3)
        if engine is not None and task_id is not None:
            with Session(engine) as session, session.begin():
                row = session.get(TaskRun, run_id)
                row.status = status
                row.ended_at = utcnow()
                row.metrics_json = json.dumps(asdict(metrics))
                if status == "failed": row.error = "See run log"
        logger.info("run_id=%s finished status=%s metrics=%s", run_id, status, json.dumps(asdict(metrics)))
        for handler in logger.handlers[:]:
            handler.close()
            logger.removeHandler(handler)
    if status != "completed":
        raise RuntimeError(f"Collection {status}; see {config.app.log_dir}/{run_id}.log")
    return run_id, metrics
