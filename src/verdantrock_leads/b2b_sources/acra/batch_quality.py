"""Read-only task measurements; waiting and partial totals remain unknown."""
from __future__ import annotations

import json
from typing import Any


def task_quality(store,identity: str) -> dict[str,Any]:
    job=store.job(identity);plan=json.loads(job['plan_json']);stats=json.loads(job['statistics_json'])
    calls=[c for c in store.calls() if c['job_id']==identity]
    with store.connect() as connection:
        if connection.execute("SELECT 1 FROM sqlite_master WHERE name='version_selections'").fetchone():
            initial={r[0] for r in connection.execute('SELECT initial_call_id FROM version_selections WHERE job_id=?',(identity,))}
            calls=[c for c in store.calls() if c['job_id']==identity or c['id'] in initial]
    measured='csv_records' in stats
    partial=job['status']=='partial' or bool(stats.get('sample_truncated'))
    processed=stats.get('csv_records') if measured else None
    keys=('valid_uen','unique_uen','new_uen','existing_uen_associations','active_candidates',
          'inactive_records','new_candidates','new_reviews','primary_matches','secondary_matches',
          'same_source_duplicates','cross_rule_duplicates','cross_shard_duplicates',
          'cross_industry_duplicates','multi_industry_uen','description_missing',
          'description_lexical_mismatches','description_conflicts','needs_review',
          'industry_confirmed','production_confirmed','contacts_observed','sales_eligible')
    return dict(task_id=identity,shard=plan['shard'],dataset_id=plan['dataset_id'],side=plan['side'],code=plan['code'],
        status=job['status'],generation_status=job['generation_status'],error_code=job['error_code'],
        source_version=job['resolved_version'] or plan['source_version'],rule_version=plan['rule_version'],
        synthetic=bool(stats.get('synthetic',store.dataset(plan['dataset_id'])['synthetic'])),
        historical_receipt_only=bool(stats.get('historical_task5_2_4_reference')),
        http_requests=sum(c['http_status'] is not None for c in calls),
        reserved_http_requests=len(calls),uncertain_http_requests=sum(c['http_status'] is None for c in calls),
        observed_http_responses=sum(c['http_status'] is not None for c in calls),
        poll_requests=sum(c['operation']=='poll_download' for c in calls),
        response_bytes=sum(c['response_bytes'] for c in calls),file_bytes=stats.get('file_bytes'),
        file_bytes_received=sum(c['response_bytes'] for c in calls if c['operation']=='download_file'),
        last_attempted_sync=job['last_attempt_at'],last_successful_sync=job['last_success_at'],
        csv_processed_rows=processed,csv_returned_rows=processed if measured and not partial else None,
        minimum_returned_rows=processed+1 if partial and processed is not None else processed,
        coverage_complete=bool(measured and not partial and job['status']=='completed'),
        partial=partial,metrics={key:stats.get(key) for key in keys},cost_estimate_usd='0',
        receipt_scope='This filtered sample only; not nationwide or all industries',
        source_url=plan['source_url'],license_url=plan['license_url'])
