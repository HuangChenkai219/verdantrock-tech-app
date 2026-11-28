"""Synthetic coverage for the full ACRA catalog through the directed Worker."""
import csv
from datetime import datetime, timedelta
from io import StringIO
import json
from pathlib import Path
from uuid import uuid4

import pytest
import requests

from test_acra_c_metadata import response_data
from test_acra_c_observed_binding import InterruptedProcess
from test_m2_1_provider import acra_environment
from verdantrock_leads.b2b_sources.acra.collection_plan import (
    BatchLimits, BatchSelection, COLUMNS, DatasetRightsProposal, ProjectionField,
    SHARDS, ShardSchema, industry_profiles, load_catalog, preview, review_group,
)
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore
from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadClient, FilteredDownloadError
from verdantrock_leads.b2b_sources.acra.pinned_csv_evidence import read_observed_response
from verdantrock_leads.worker.acra_collection import AcraCollectionFixture
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService

CONFIG = Path('config')


@pytest.fixture(autouse=True)
def no_http(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail('synthetic collection attempted external networking')
    monkeypatch.setattr(requests.Session,'request',denied)


def test_official_catalog_and_batch_preview():
    catalog=load_catalog(CONFIG)
    source=json.loads(Path('docs/oss/evidence/oss_01_5_01/source-register.json').read_text(encoding='utf8'))
    assert {d.shard:d.dataset_id for d in catalog.datasets}=={d['label']:d['dataset_id'] for d in source['sg_acra_shards']}
    assert sum(d.public_status()['real_validation']=='historical_success' for d in catalog.datasets)==1
    assert all(not d.public_status()['batch_live_enabled'] for d in catalog.datasets)
    assert {m['priority'] for m in industry_profiles(CONFIG)}=={'P1','P2','P3'}
    limits=BatchLimits(requests_per_day=30,requests_already_reserved=6,requests_per_batch=18,requests_per_shard=6)
    selection=BatchSelection(shards=['C','A','Others'],codes=['41001','23951'],match='either')
    batch_id=uuid4()
    full=preview(CONFIG,selection,limits,batch_id)
    assert full==preview(CONFIG,BatchSelection(shards=['Others','A','C'],codes=['23951','41001'],match='either'),limits,batch_id)
    assert full['counts']=={'planned':3,'waiting_budget':9}
    assert full['worst_case']=={'api':60,'files':12,'full_plan_fits_batch':False}
    assert len({c['execution_id'] for c in full['tasks']})==12
    assert not full['can_execute']
    dataset=next(d for d in catalog.datasets if d.shard=='A')
    approval=DatasetRightsProposal(dataset_id=dataset.dataset_id,fields=COLUMNS,
        allowed_matches=(('23951','primary'),),license_evidence=(dataset.public_status()['license_url'],))
    rights=review_group(CONFIG,full,[approval])
    assert len(rights['missing_scopes'])==11 and not rights['can_execute']
    with pytest.raises(ValueError):
        review_group(CONFIG,full,[approval,approval])
    with pytest.raises(FilteredDownloadError,match='worker_execution_required'):
        FilteredDownloadClient(reserve=lambda *x: None,finish=lambda *x: None, fixture_collection=True,
                               dataset_id=dataset.dataset_id,live_company_only=True,min_interval=13)


def shard_fixture(dataset, *, variation=False):
    data=response_data()
    data['data'].update(datasetId=dataset.dataset_id,name=dataset.name)
    metadata=data['data']['columnMetadata']
    if variation:
        old='entity_name'
        new='registry_name_id'
        metadata['order']=[new if key==old else key for key in metadata['order']]
        metadata['map'][new]=metadata['map'].pop(old)
        metadata['metaMapping'][new]=metadata['metaMapping'].pop(old)
        metadata['metaMapping'][new]['name']='registered_company_name'
    ids=['registry_name_id' if variation and field=='entity_name' else field for field in COLUMNS]
    projection=tuple(ProjectionField(canonical=field, metadata_id=identifier,
        label=metadata['map'][identifier],wire_name=metadata['metaMapping'][identifier]['name'],
        data_type=metadata['metaMapping'][identifier]['dataType'],position=metadata['order'].index(identifier))
        for field,identifier in zip(COLUMNS,ids,strict=True))
    schema=ShardSchema(dataset=dataset,page_order=tuple(metadata['map'][key] for key in metadata['order']),
                       projection=projection,allow_known_secondary_markers=True)
    return schema, data


@pytest.fixture
def collection_environment(tmp_path):
    for env in acra_environment(tmp_path,protocol='acra-c-pilot-protocol.sqlite3',candidates='acra-c-pilot-candidates.sqlite3'):
        env['store'].initialize(observed=True)
        catalog=load_catalog(CONFIG)
        env['store'].import_catalog([p.model_dump() for p in catalog.datasets],source='official_api',synthetic=True)
        env['candidate_store']=CandidateStore.initialize_fixture(env['adapter'].database,clock=lambda:env['now'][0])
        env['inputs']={p.shard: shard_fixture(p,variation=p.shard=='Others') for p in catalog.datasets}
        yield env


def responses(inputs, child, schema, *, result='accepted', size_key=0):
    body=inputs[child['shard']][1]
    if result=='bad-schema':
        body=json.loads(json.dumps(body))
        body['data']['columnMetadata']['order'].pop()
        return [(200,json.dumps(body).encode(),'application/json')]
    if result=='rate-limit':
        return [(429,b'{}','application/json')]
    stream=StringIO(newline='')
    output=csv.writer(stream)
    output.writerow(schema.columns)
    if result!='empty':
        name='SYNTHETIC CHANGE PTE LTD' if result=='conflict' else 'SYNTHETIC CONCRETE PTE LTD'
        common='PRODUCTION AND SUPPLY OF CONCRETE AND RELATED PRODUCTS'
        accepted_side=child['side']
        output.writerow([f'2026{12345+size_key:05}A',name,'Local Company','Live Company','2026-01-02',
            child['code'] if accepted_side=='primary' else '23951',common,
            child['code'] if accepted_side=='secondary' else 'N.A.',
            common if accepted_side=='secondary' else 'N.A.'])
    metadata=json.dumps(body).encode()
    return [(200,metadata,'application/json'),(201,b'{"code":0,"data":{"message":"started"}}'),
            (201,b'{"code":0,"data":{"status":"SUCCESS","url":"https://data.gov.sg/projected.csv"}}'),
            (200,stream.getvalue().encode(),'text/csv'),(200,metadata,'application/json')]


def executor(env, shards, *, limits=None, match='primary'):
    plan=preview(CONFIG,BatchSelection(shards=list(shards),codes=['23951'],match=match),
                 limits or BatchLimits(requests_per_day=200),uuid4())
    spec=env['spec'].model_copy(update={'timeout_seconds':240})
    def advance(seconds):
        env['now'][0]+=timedelta(seconds=seconds+(.001 if seconds else 0))
    return AcraCollectionFixture(env['service'],plan,spec,{k:v[0] for k,v in env['inputs'].items()},delay=advance)


def test_all_27_shards_use_one_worker_and_one_candidate_store(collection_environment):
    env=collection_environment
    batch=executor(env,SHARDS)
    def fixtures(child, profile):
        state={'C':'conflict','Others':'empty'}.get(child['shard'],'accepted')
        return responses(env['inputs'],child,profile,result=state,size_key=int(child['shard']=='D'))
    assert batch.run_next(fixtures,paused=True) is None
    for _ in SHARDS:
        run=batch.run_next(fixtures)
        assert run is not None and run['status']=='completed', (run or {}).get('provider_execution')
    assert batch.run_next(fixtures) is None
    summary=batch.summary()
    assert len(summary['completed_shards'])==27
    assert summary['requests']==135 and all(row['settled']==5 for row in summary['rows'])
    assert summary['quality']=={'observations':26,'new':2,'duplicate':22,'conflict':2,'updated':0}
    assert all(row['candidate_receipt_committed'] for row in summary['rows'])
    assert len(env['candidate_store'].list(shard='B',batch_id=summary['batch_id'],code='23951',uen='202612345A')['items'])==1
    assert not env['candidate_store'].list(shard='Others')['items']
    with env['candidate_store'].connect() as con:
        assert con.execute('SELECT count(*) FROM acra_candidates').fetchone()[0]==2
        assert con.execute('SELECT count(*) FROM companies').fetchone()[0]==0
    assert len(env['transport'].calls)==135


def test_independent_schema_failure_and_source_wide_stop(collection_environment):
    env=collection_environment
    batch=executor(env,['A','B','C','D'],match='secondary')
    def fixtures(child, profile):
        return responses(env['inputs'],child,profile,result={'A':'bad-schema','C':'rate-limit'}.get(child['shard'],'accepted'))
    assert batch.run_next(fixtures)['error_code']=='metadata_full_schema_structure'
    assert batch.run_next(fixtures)['status']=='completed'
    assert batch.run_next(fixtures)['error_code']=='api_http_error'
    assert batch.run_next(fixtures) is None
    assert batch.summary()['stop_required']


def test_budget_wait_never_stages_unfunded_child(collection_environment):
    env=collection_environment
    batch=executor(env,['A','B'],limits=BatchLimits())
    def fixtures(child, profile):
        return responses(env['inputs'],child,profile)
    run=batch.run_next(fixtures)
    assert run['status']=='completed'
    assert batch.run_next(fixtures) is None
    assert batch.summary()['state_counts']=={'completed':1,'waiting_budget':1}
    assert env['candidate_store'].list(shard='A')['items']
    env['now'][0]+=timedelta(hours=1)
    assert not env['candidate_store'].list(shard='A')['items']
    with pytest.raises(FilteredDownloadError,match='csv_evidence_expired'):
        read_observed_response(env['store'].path,run['execution_id'],now=env['now'][0])


def test_queued_child_can_continue_without_new_plan_or_grant(collection_environment):
    env=collection_environment
    batch=executor(env,['A'])
    identity=batch._ids(batch.plan['tasks'][0])[2]
    def interrupt(child, profile):
        raise InterruptedProcess
    with pytest.raises(InterruptedProcess):
        batch.run_next(interrupt)
    queued=env['service'].run(identity)
    assert queued['status']=='queued' and batch.summary()['requests']==0
    env['now'][0]+=timedelta(seconds=5)
    result=batch.run_next(lambda c,p:responses(env['inputs'],c,p))
    assert result['status']=='completed'
    assert result['authorization_id']==queued['authorization_id']
    assert result['plan_id']==queued['plan_id']
    assert len(env['transport'].calls)==5


@pytest.mark.parametrize('after_commit', [True, False])
def test_collection_child_keeps_http_and_receipt_on_recovery(collection_environment, monkeypatch, after_commit):
    env=collection_environment
    batch=executor(env,['A','B'])
    name='accept' if after_commit else '_stage'
    method=getattr(CandidateStore,name)
    def interrupt(*args, **kwargs):
        method(*args, **kwargs)
        raise InterruptedProcess
    identity=batch._ids(batch.plan['tasks'][0])[2]
    with monkeypatch.context() as patch:
        patch.setattr(CandidateStore,name,interrupt)
        with pytest.raises(InterruptedProcess):
            batch.run_next(lambda c,p:responses(env['inputs'],c,p))
    previous=env['service'].run(identity,internal=True)
    receipt=env['candidate_store'].receipt(identity)
    assert bool(receipt)==after_commit
    assert batch.run_next(lambda c,p:responses(env['inputs'],c,p)) is None
    env['now'][0]=datetime.fromtimestamp(previous['lease_until'],env['now'][0].tzinfo)+timedelta(seconds=1)
    service=WorkerService(env['service'].path,clock=lambda:env['now'][0],provider_registry=env['registry'])
    assert Worker(service,lease_seconds=90).run_once(execution_id=identity,resume_observed=True)
    assert service.run(identity)['status']==('completed' if after_commit else 'needs_reconciliation')
    assert env['candidate_store'].receipt(identity)==receipt
    assert len(env['transport'].calls)==service.budget()['requests']==5
    assert batch.summary()['stop_required'] is (not after_commit)
