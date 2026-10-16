"""Read-only aggregate registry quality; missing evidence is unknown, not false."""
from collections import Counter
from pathlib import Path
import json
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from ...search_planning.rules import readonly
from .models import ACRAEnterprise
from .adapter import valid_uen
from .config import ACRAConfig


def _observed_count(run: dict, key: str, fallback: str) -> int:
    """Sum observed receipts; a failed run's NULL must remain unmeasured."""
    value=run.get(key)
    if value is None:value=run.get(fallback)
    return value if type(value) is int and value>=0 else 0


def registry_quality(database: Path,config: ACRAConfig) -> dict:
    with readonly(database) as con:
        rows=con.execute('SELECT dto_json,assessment_json,industry_confirmation,production_confirmation,factory_confirmation,sales_approval,status,company_id,suspected_links_json FROM acra_candidates').fetchall()
        runs=[json.loads(r[0]) for r in con.execute('SELECT statistics_json FROM acra_runs')]
        calls=con.execute('SELECT operation,http_status,status,count(*) FROM acra_calls GROUP BY 1,2,3').fetchall()
        observations=con.execute('SELECT count(*) FROM acra_observations').fetchone()[0]
        duplicate_operations=sum(_observed_count(r,'duplicate_candidates','replay_duplicates') for r in runs)
    records=[ACRAEnterprise.model_validate_json(r[0]) for r in rows]
    actual=sum(c[3] for c in calls)
    # Metadata or an HTTP failure does not establish a zero-match industry result.
    # Accepted page receipts (including valid empty pages) establish observations.
    business_available=bool(actual and (any(r.get('pages') or r.get('csv_validation') for r in runs) or records))
    eligible=set()
    if actual:
        from ...enrichment.service import EnrichmentService
        engine=create_engine('sqlite://',creator=lambda:readonly(database))
        try:
            with Session(engine) as session:
                registry_companies={r[7] for r in rows if r[7]}
                eligible={r['company_id'] for r in EnrichmentService(session).sales_rows() if r['company_id'] in registry_companies}
        finally:engine.dispose()
    returned_records=sum(_observed_count(r,'returned_records','records_received') for r in runs)
    real_metrics=dict(returned_records=returned_records,
        valid_uen=sum(valid_uen(r.registration_number or '') for r in records),
        ssic_matched=sum(json.loads(r[1])['status'] in {'possible','material_unconfirmed','related_supplier'} for r in rows),
        live_corporate_candidates=len(records),source_duplicates=duplicate_operations,
        suspected_historical_links=sum(bool(json.loads(r[8])) for r in rows),
        registration_identity_observed=len(records),production_confirmed=sum(r[3]=='confirmed' for r in rows),
        factories_confirmed=sum(r[4]=='confirmed' for r in rows),website_observed=0,website_verified=0,phone_observed=0,email_observed=0,
        needs_review=sum(r[2]=='unknown' or r[3]=='unknown' for r in rows),storable_registry_candidates=len(records),
        sales_approved=len(eligible)) if business_available else {
            key:None for key in ('returned_records','valid_uen','ssic_matched','live_corporate_candidates','source_duplicates',
                'suspected_historical_links','registration_identity_observed','production_confirmed','factories_confirmed',
                'website_observed','website_verified','phone_observed','email_observed','needs_review','storable_registry_candidates','sales_approved')}
    if actual:real_metrics['returned_records']=returned_records
    # Contact fields are not supplied by this registry; future supplements are reported by Task4 separately.
    return dict(provider=config.provider_id,network_requests=0,
        real_data_status='queried' if business_available else 'attempted_no_valid_search_response' if actual else 'not_queried',
        business_metrics_available=business_available,
        actual_requests=actual,stored_candidates=len(records),synthetic_records=sum(r.synthetic for r in records),
        immutable_observations=observations,real_trial_metrics=real_metrics,
        assessment_states=dict(Counter(json.loads(r[1])['status'] for r in rows)),
        candidate_states=dict(Counter(r[6] for r in rows)),
        source_versions=sorted({r.source_version for r in records if r.source_version}
            | {r['source_version'] for r in runs if r.get('source_version')}),
        queried_shards=sorted({shard for run in runs for shard in (run.get('shards') or [])}
            | {d.shard for d in config.datasets if d.dataset_id in {r.dataset_id for r in records}}),
        configured_shards=[d.shard for d in config.datasets],full_singapore_coverage=False,
        calls=[dict(operation=op,http_status=http,status=status,count=n) for op,http,status,n in calls],
        ssic_rule_version=config.ssic.rule_version,licence=config.license_name,licence_url=config.license_url,
        returned_records_scope='Sum of observed receipts; NULL historical failures are unmeasured',
        cost_estimate_usd='0',precision=None,recall=None,
        contact_metrics_scope='ACRA publication only; independent supplement evidence stays in Task4',
        sales_eligibility_basis='Current Task4 export gate: admitted, permitted evidence, industry/existence/production confirmed and sales approved',
        limitations=['Registry identity is not proof of current production or factory existence',
            'No address retained because non-personal status is not certified',
            'No full labeled sample; accuracy and recall not measured','Unqueried shards/codes are uncovered',
            'Corporate entities and map elements have different identity granularity'])
