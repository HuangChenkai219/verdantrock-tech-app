"""Real version binding and budget services, synthetic HTTP in temporary DBs."""
import json
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from test_task5_2_5_batch import catalog, payload, A, C
from test_task5_2_acra_service import setup_db
from test_task5_2_acra_adapter import metadata
from test_task5_2_5_executor import initiation, pending, ready
from test_task5_2_4_filtered_transport import Transport, Response
from verdantrock_leads.b2b_sources.acra.batch_planning import plan_selected

B = 'd_3a3807c023c61ddfba947dc069eb53f2'
SELECTIONS = [dict(shard='B', dataset_id=B, side='primary', code='23951'),
              dict(shard='A', dataset_id=A, side='secondary', code='23951'),
              dict(shard='C', dataset_id=C, side='primary', code='23959')]


def environment(tmp_path):
    store, config = catalog(tmp_path)
    store.import_catalog([dict(shard='B', dataset_id=B, name="ACRA Information on Corporate Entities ('B')",
        source_version='2026-09-16T00:00:00Z')], source='official_api', synthetic=True)
    with store.connect(write=True) as c:
        c.execute("UPDATE datasets SET origin='official_api'")
    old = plan_selected(store, config, selections=['B:primary:23951','A:secondary:23951','C:primary:23959'],
                        max_tasks=3, request_budget=18)
    store.save_tasks(old)
    old_jobs = store.jobs()
    engine, legacy, _ = setup_db(tmp_path)
    return store, config, engine, legacy, old_jobs


def authorization(*, budget=18):
    return dict(kind='acra_versions_v1', authorization_id='acra_batch_synthetic_versions_'+str(uuid4()),
        execution_id=str(uuid4()), actor='Synthetic test operator',
        reference='SYNTHETIC fixed-business authorization, latest version once; no retries or new selections.',
        issued_at=datetime.now(timezone.utc).isoformat(), selections=json.loads(json.dumps(SELECTIONS)),
        maximum_requests=budget, maximum_polls_per_task=2, maximum_requests_per_task=6,
        maximum_download_bytes=2097152, maximum_records_per_task=20,
        ssic_version='2025', rule_version='acra-batch-2026-10-13-v1',
        entity_type='Local Company', active_only=True)


def meta(selection, version='2026-10-14T09:16:54Z'):
    p = metadata(); p['data'].update(datasetId=selection['dataset_id'],
        name=f"ACRA Information on Corporate Entities ('{selection['shard']}')", lastUpdatedAt=version)
    return Response(200, json.dumps(p).encode())


def data(selection, n):
    return payload(uen=f'20261234{n}A', primary=selection['code'] if selection['side']=='primary' else '41009',
                   secondary=selection['code'] if selection['side']=='secondary' else '',
                   name=f'SYNTHETIC COMPANY {n} PTE LTD')


def responses(*, twice=False, drift=False):
    result = [meta(s) for s in SELECTIONS]
    for n, s in enumerate(SELECTIONS):
        result.append(initiation())
        if twice: result.append(pending())
        result.extend([ready(), meta(s, '2026-10-15T00:00:00Z' if drift and n==0 else '2026-10-14T09:16:54Z'),
                       Response(200, data(s,n))])
    return result


def run(tmp_path, **kwargs):
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions
    store, config, engine, legacy, old = environment(tmp_path)
    transport = Transport(*responses(**kwargs)); auth = authorization()
    result = execute_with_versions(store,engine,legacy,config,auth,session=transport,sleeper=lambda _:None,synthetic=True)
    return result, store, engine, old, transport, auth


def test_first_metadata_refreshes_versions_once_and_old_jobs_are_immutable(tmp_path):
    result, store, engine, old, transport, auth = run(tmp_path)
    assert result['network_requests']==15 and result['phase']=='completed'
    assert len(result['plan']['tasks'])==3
    assert all(t['source_version']=='2026-10-14T09:16:54+00:00' for t in result['plan']['tasks'])
    assert all(store.job(j['id'])==j for j in old)
    assert sum(o.get('new_candidates',0) for o in result['outcomes'])==3
    from verdantrock_leads.b2b_sources.acra.batch_quality import task_quality
    assert task_quality(store,result['plan']['tasks'][0]['id'])['http_requests']==5
    assert store.dataset('B')['enabled']
    assert len({t['id'] for t in result['plan']['tasks']})==3
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions
    with pytest.raises(ValueError,match='version_batch_already_started'):
        execute_with_versions(store,engine,load_legacy(),load_config(),auth,session=Transport(),synthetic=True)
    engine.dispose()


def load_legacy():
    from verdantrock_leads.b2b_sources.acra.config import load_acra
    return load_acra('config')


def load_config():
    from verdantrock_leads.b2b_sources.acra.batch import load_batch_config
    return load_batch_config('config')


def test_discovery_counts_toward_exact_eighteen_request_ceiling(tmp_path):
    result, store, engine, _, _, _ = run(tmp_path, twice=True)
    assert result['network_requests']==18 and result['poll_count']==6
    assert all(t['http_requests']==6 for t in result['qualities'])
    assert result['phase']=='completed'
    engine.dispose()


def test_locked_version_drift_stops_before_csv_and_never_rebinds(tmp_path):
    result, store, engine, _, transport, _ = run(tmp_path, drift=True)
    assert result['network_requests']==6 and result['phase']=='failed'
    assert result['outcomes'][0]['error_code']=='source_version_or_schema_changed'
    assert result['snapshots'][0]['initial']['source_version']=='2026-10-14T09:16:54+00:00'
    assert result['snapshots'][0]['recheck']['source_version']=='2026-10-15T00:00:00+00:00'
    assert store.links()==[]
    engine.dispose()


def test_c_pilot_strict_projection_reaches_candidate_through_version_gate(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions

    store, config, engine, legacy, old = environment(tmp_path)
    selected = dict(shard='C', dataset_id=C, side='primary', code='23951')
    transport = Transport(meta(selected), initiation(), ready(), meta(selected), Response(200, data(selected,1)))
    grant = authorization(budget=7) | {'selections':[selected], 'live_company_only':True}
    result = execute_with_versions(store,engine,legacy,config.model_copy(update={'min_interval_seconds':13}),
        grant,session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['phase']=='completed' and result['outcomes'][0]['new_reviews']==1
    assert result['network_requests']==5
    assert all(kw['json']['filters'][-1]['value']=='Live Company' for _,url,kw in transport.calls
               if url.endswith(('/initiate-download','/poll-download')))
    assert all(store.job(job['id'])==job for job in old)
    assert result['outcomes'][0]['csv_sha256']
    engine.dispose()


def test_total_budget_includes_three_discovery_metadata_calls(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions
    store,config,engine,legacy,_ = environment(tmp_path)
    transport=Transport(*responses())
    result=execute_with_versions(store,engine,legacy,config,authorization(budget=4),
        session=transport,sleeper=lambda _:None,synthetic=True)
    assert result['network_requests']==4
    assert result['outcomes'][0]['error_code']=='grant_request_limit' and store.links()==[]
    engine.dispose()


def test_fixed_authorization_cannot_be_changed_after_persistence(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import authorize_versions
    store,config,engine,legacy,_ = environment(tmp_path); auth=authorization()
    authorize_versions(store,config,auth,synthetic=True)
    changed={**auth, 'maximum_requests':17}
    with pytest.raises(ValueError,match='version_authorization_conflict'):
        authorize_versions(store,config,changed,synthetic=True)
    assert store.calls()==[]
    engine.dispose()


def test_structure_failure_consumes_one_call_without_enabling_b(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions
    store,config,engine,legacy,_=environment(tmp_path)
    result=execute_with_versions(store,engine,legacy,config,authorization(),
        session=Transport(Response(200,b'{"data":{}}')),sleeper=lambda _:None,synthetic=True)
    assert result['network_requests']==1 and result['phase']=='failed'
    assert result['error_code']=='metadata_schema' and not store.dataset('B')['enabled']
    engine.dispose()


def test_same_version_new_authorization_cannot_download_completed_jobs_again(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions
    result,store,engine,_,_,_=run(tmp_path)
    transport=Transport(*(meta(s) for s in SELECTIONS))
    repeated=execute_with_versions(store,engine,load_legacy(),load_config(),authorization(),
        session=transport,sleeper=lambda _:None,synthetic=True)
    assert repeated['network_requests']==3 and all(o['status']=='completed' and o['resume_skipped'] for o in repeated['outcomes'])
    assert all(o.get('new_candidates',0)==0 for o in repeated['outcomes'])
    assert [t['id'] for t in result['plan']['tasks']]==[t['id'] for t in repeated['plan']['tasks']]
    engine.dispose()


def test_waiting_retains_initiation_and_continues_other_authorized_tasks(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions
    store,config,engine,legacy,_=environment(tmp_path)
    replies=[meta(s) for s in SELECTIONS]+[initiation(),pending(),pending()]
    for n,s in enumerate(SELECTIONS[1:],1):
        replies.extend([initiation(),ready(),meta(s),Response(200,data(s,n))])
    result=execute_with_versions(store,engine,legacy,config,authorization(),
        session=Transport(*replies),sleeper=lambda _:None,synthetic=True)
    assert result['phase']=='waiting' and result['network_requests']==14
    assert result['poll_count']==4 and result['outcomes'][0]['status']=='waiting'
    assert store.job(result['plan']['tasks'][0]['id'])['initiated_at']
    assert all(o['status']=='completed' for o in result['outcomes'][1:])
    engine.dispose()


def test_missing_metadata_types_remain_unknown_and_csv_still_validates_uen(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import execute_with_versions
    store,config,engine,legacy,_=environment(tmp_path)
    replies=responses()
    for r in replies:
        if r.status_code==200 and b'columnMetadata' in r.raw.getvalue():
            p=json.loads(r.raw.getvalue()); p['data']['columnMetadata']['metaMapping']['uen'].pop('dataType')
            r.raw=__import__('io').BytesIO(json.dumps(p).encode())
    result=execute_with_versions(store,engine,legacy,config,authorization(),
        session=Transport(*replies),sleeper=lambda _:None,synthetic=True)
    assert result['phase']=='completed'
    assert all(r['initial']['data_types']['uen'] is None for r in result['snapshots'])
    assert all(o['valid_uen']==1 for o in result['outcomes'])
    engine.dispose()


def test_unbound_fixed_authorization_cannot_be_used_as_old_execution_protocol(tmp_path):
    from verdantrock_leads.b2b_sources.acra.version_binding import authorize_versions
    from verdantrock_leads.b2b_sources.acra.batch_executor import execute_batch,scope_hash
    store,config,engine,legacy,old=environment(tmp_path); auth=authorization()
    authorize_versions(store,config,auth,synthetic=True)
    view=dict(kind='acra_batch_v1',authorization_id=auth['authorization_id'],actor=auth['actor'],reference=auth['reference'],
        issued_at=auth['issued_at'],scope_hash=scope_hash(store,[j['id'] for j in old]),task_ids=[j['id'] for j in old],
        maximum_requests=18,maximum_polls_per_task=2)
    with pytest.raises(ValueError,match='version_binding_scope'):
        execute_batch(store,engine,legacy,config,view,session=Transport(),synthetic=True)
    assert store.calls()==[]
    engine.dispose()
