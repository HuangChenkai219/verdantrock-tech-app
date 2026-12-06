"""Synthetic regional Parquet exercising the guarded local Places import."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import io
import json
import struct
from uuid import UUID, uuid4

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from shapely.geometry import Point

from test_m1_3_overture import grant, stores
from test_m1_3_1_parquet import RangeSender
from test_m1_3_1_transport import http, setup
from verdantrock_leads.lead_collection.contracts import LeadQuery
from verdantrock_leads.lead_collection.errors import LeadError
from verdantrock_leads.lead_collection.service import LeadCollectionService
from verdantrock_leads.lead_collection.sg_overture import (
    PlacesLimits, RegionalPlacesAsset, RegionalPlacesRangeScope, import_sg_controlled_ranges,
    import_sg_parquet, locate_sg_places_assets, singapore_boundary,
)


RELEASE = '2026-11-18.0'
REFERENCE = 'synthetic-regional-acceptance'


def test_native_review_scope_accepts_pinned_release_and_keeps_exact_license_reference(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from dev_sg_overture_review import SINGAPORE_ASSET, _permission, _scope

    scope = _scope(SINGAPORE_ASSET, datetime.now(timezone.utc))
    permission = _permission(scope, str(uuid4()))
    assert scope.release == permission.source_version == RELEASE
    assert scope.expected_size == 732_082_173
    assert scope.source_authorization_reference == permission.grant.contract_reference
    assert scope.source_authorization_reference == 'overture-sg-local-2026-11-18-0'


def test_overture_remaining_plan_reports_complete_group_forecast_across_utc_budget(monkeypatch):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from dev_sg_overture_review import _continuation_forecast

    remaining = dict(committed=(161, 162, 163), remaining=tuple(range(164, 171)),
        requests=143, minimum_next=29, setup_requests=10,
        pending_rows=[dict(index=index, requests=19) for index in range(164, 171)],
        elapsed_seconds=792.719, measured_requests=49)
    now = datetime(2026, 12, 6, 23, 58, tzinfo=timezone.utc)
    evening = _continuation_forecast(remaining, now=now, used=132)
    assert evening['utc_available'] == 124
    assert evening['estimated_next_batch_groups'] == [164]
    assert evening['estimated_next_batch_requests'] == 29
    assert evening['reset_at'] == '2026-12-07T00:00:00+00:00'
    assert evening['more_than_one_utc_budget_window'] is True
    waiting = _continuation_forecast(remaining, now=now, used=228)
    assert waiting['estimated_next_batch_groups'] == []
    assert waiting['waiting_quota'] is True
    morning = _continuation_forecast(remaining, now=now + timedelta(minutes=3), used=0)
    assert morning['estimated_next_batch_groups'] == [164]
    assert morning['utc_available'] == 256 and morning['waiting_quota'] is False
    assert morning['more_than_one_utc_budget_window'] is False


def place(key='test-place', *, x=103.76, y=1.35, country='SG', license_name='CDLA-Permissive-2.0',
          name='SYNTHETIC Ready Mix Concrete', category='concrete_manufacturer'):
    return dict(id=key, version=1, geometry=Point(x,y).wkb, operating_status='open',
        bbox=dict(xmin=x,xmax=x+1e-7,ymin=y,ymax=y+1e-7), names=dict(primary=name),
        addresses=[dict(country=country,freeform='SYNTHETIC PLACE ADDRESS')],
        sources=[dict(property='',dataset='synthetic',license=license_name)],
        basic_category=category,taxonomy=dict(primary=category,hierarchy=[category]),
        emails=['synthetic-private@example.invalid'])


def artifact(tmp_path, rows, *, row_group_size=None, **overrides):
    table = pa.Table.from_pylist(rows)
    geo = dict(version='1.1.0',primary_column='geometry',columns={'geometry':{'encoding':'WKB'}})
    file = tmp_path/'sg-places.parquet'
    pq.write_table(table.replace_schema_metadata({b'geo':json.dumps(geo).encode()}),file,row_group_size=row_group_size)
    values = dict(asset_id='synthetic',release=RELEASE,country_code='SG',region_bbox=(103.6,1.15,104.1,1.5),
        official_url=f'https://overturemaps-us-west-2.s3.amazonaws.com/release/{RELEASE}/theme=places/type=place/part-0000.snappy.parquet',
        byte_size=file.stat().st_size,sha256=sha256(file.read_bytes()).hexdigest(),synthetic=True,
        source_authorization_reference=REFERENCE,received_at=datetime.now(timezone.utc))
    values.update(overrides)
    return file, RegionalPlacesAsset.model_validate(values)


def service(stores):
    permission = grant(source_version=RELEASE)
    permission.grant.dataset_id = RELEASE
    permission.grant.contract_reference = REFERENCE
    permission.grant.expires_at = datetime.now(timezone.utc) + timedelta(minutes=1)
    return LeadCollectionService(stores['database'], stores['osm_database'],
                                 allow_writes=True, overture_permission=permission)


def formal_worker(stores, sender, size, *, verify=None, etag='"fixture-etag"', regional=False,
                  transient_footer_review=False, ignore_unreviewed_metadata=False, compact_projection=False,
                  budget_v2=False, max_requests=None, resume_execution_id=None, existing=None,
                  commit_groups=False, full_asset=False, daily_requests=None, transport_policy=None,
                  sealed_plan=None):
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.worker.contracts import OvertureRangeLimits, WorkerError
    from verdantrock_leads.worker.overture_range import RangeDecision, stage_range_review
    from verdantrock_leads.worker.service import WorkerService

    worker, app = existing if existing else (None, service(stores))
    if regional:
        permission=app.overture.permission
        permission.regional_profile='sg_places_2026_11_cdla'
        permission.grant.crm_storage=permission.grant.csv_export='denied'
    worker=worker or WorkerService.create(app.database.parent/'worker.sqlite3')
    now=datetime.now(timezone.utc)
    scope=RegionalPlacesRangeScope(release=RELEASE,expected_size=size,etag=etag,
        official_url=f'https://overturemaps-us-west-2.s3.amazonaws.com/release/{RELEASE}/theme=places/type=place/part-test.parquet',
        region_bbox=singapore_boundary(app.config_dir).bounds,source_authorization_reference=REFERENCE,
        received_at=now,synthetic=True)
    profile = 'sg_overture_range_v3' if full_asset else 'sg_overture_range_v2' if budget_v2 else 'sg_overture_range_v1'
    decision=RangeDecision(operation_id=uuid4(),owner_id=uuid4(),worker_authority=worker.authority_id,
        target=app.database,scope=scope,permission_sha256=fingerprint(app.overture.permission.model_dump(mode='json')),
        limits=OvertureRangeLimits(profile=profile,max_requests=max_requests or (224 if full_asset else 48 if budget_v2 else 24),
                                  max_bytes=256*1024,max_records=20),
        places_limits=PlacesLimits(max_records=20),
        source_daily_requests=daily_requests or (256 if full_asset else 72 if budget_v2 else 24),max_range_bytes=128*1024,
        allow_structural_footer_receive=True,issued_at=now,
        valid_until=now+timedelta(seconds=180 if transport_policy else 55 if budget_v2 or full_asset else 30),
        resume_execution_id=resume_execution_id,transport_policy=transport_policy,sealed_plan=sealed_plan,
        **({'commit_complete_groups':True} if commit_groups else {}),
        **({'excluded_footer_statistics':'transient_structure_only'} if transient_footer_review else {}),
        **({'compact_projection':'arrow_dictionary'} if compact_projection else {}),
        **({'unreviewed_footer_metadata':'transient_ignore'} if ignore_unreviewed_metadata else {}))

    def verify_fixture(value):
        if value != decision:
            raise WorkerError('authorization_scope')

    run=stage_range_review(worker,app,decision,verify or verify_fixture,fixture_transport=sender)
    return worker,run,app


def test_full_asset_requires_the_new_signed_profile_and_complete_group_commits(stores, tmp_path):
    from pydantic import ValidationError
    from verdantrock_leads.worker.contracts import OvertureRangeLimits, WorkerError
    from verdantrock_leads.worker.service import WorkerService

    for profile, ceiling in [('sg_overture_range_v1', 24), ('sg_overture_range_v2', 48), ('sg_overture_range_v3', 224)]:
        assert OvertureRangeLimits(profile=profile, max_requests=ceiling, max_bytes=1024, max_records=100).max_requests == ceiling
        with pytest.raises(ValidationError):
            OvertureRangeLimits(profile=profile, max_requests=ceiling+1, max_bytes=1024, max_records=100)

    file, _ = artifact(tmp_path, [place()])
    body = file.read_bytes()
    app = service(stores)
    worker = WorkerService.create(app.database.parent/'worker.sqlite3')
    options = dict(regional=True, transient_footer_review=True, compact_projection=True, existing=(worker, app))
    with pytest.raises(WorkerError, match='authorization_scope'):
        formal_worker(stores, RangeSender(body), len(body), budget_v2=True, daily_requests=256, **options)
    with pytest.raises(WorkerError, match='authorization_scope'):
        formal_worker(stores, RangeSender(body), len(body), full_asset=True, **options)
    worker, run, _ = formal_worker(stores, RangeSender(body), len(body), full_asset=True, commit_groups=True, **options)
    assert worker.run(run)['status'] == 'queued'


def test_finite_group_plan_binds_scope_quota_expiry_and_runs_exact_group(stores,tmp_path,monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    from test_m1_3_1_transport import Response
    from verdantrock_leads.api.auth import Principal
    from verdantrock_leads.lead_collection.contracts import fingerprint
    from verdantrock_leads.lead_collection.map_sample import committed_region_groups
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.contracts import OvertureRangeLimits, WorkerError
    from verdantrock_leads.worker import overture_batch
    from verdantrock_leads.worker.overture_batch import BatchAuthorization
    from verdantrock_leads.worker.overture_range import OvertureSealedPlan, RangeDecision, stage_range_review
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.service import WorkerService

    rows=[place('one'),place('two',x=103.82,y=1.30,name='SYNTHETIC Precast Concrete')]
    for row in rows:
        row['sources'][0]['dataset']='Krick'
    file,_=artifact(tmp_path,rows,row_group_size=1)
    body=file.read_bytes()

    class HeadAndRanges(RangeSender):
        def request(self,method,url,**kw):
            if method=='HEAD':
                self.calls.append(None)
                return Response(b'',200,{'Accept-Ranges':'bytes','Content-Length':str(len(body)),'ETag':self.etag})
            return super().request(method,url,**kw)

    app=service(stores)
    permission=app.overture.permission
    permission.regional_profile='sg_places_2026_11_cdla'
    permission.grant.crm_storage=permission.grant.csv_export='denied'
    worker=WorkerService.create(app.database.parent/'worker.sqlite3')
    clock=worker.clock()
    first=(clock-timedelta(days=1)).replace(hour=12,minute=0,second=0,microsecond=0)
    start=first-timedelta(hours=1)
    permission.grant.reviewed_at=min(permission.grant.reviewed_at,start)
    scope=RegionalPlacesRangeScope(release=RELEASE,expected_size=len(body),etag=None,
        official_url=f'https://overturemaps-us-west-2.s3.amazonaws.com/release/{RELEASE}/theme=places/type=place/part-test.parquet',
        region_bbox=singapore_boundary(app.config_dir).bounds,source_authorization_reference=REFERENCE,
        received_at=clock,synthetic=True)
    footer_length=int.from_bytes(body[-8:-4],'little')
    footer=sha256(body[-8-footer_length:-8]).hexdigest()
    seal=OvertureSealedPlan(scope_sha256=scope.model_copy(update={'etag':'"fixture-etag"'}).scope_hash,
                            footer_sha256=footer,row_groups=(0,1))
    template=RangeDecision(operation_id=uuid4(),owner_id=uuid4(),worker_authority=worker.authority_id,target=app.database,
        scope=scope,permission_sha256=fingerprint(permission.model_dump(mode='json')),
        limits=OvertureRangeLimits(profile='sg_overture_range_v3',max_requests=224,max_bytes=256*1024,max_records=20),
        places_limits=PlacesLimits(max_records=20),source_daily_requests=256,max_range_bytes=128*1024,
        allow_structural_footer_receive=True,issued_at=start,valid_until=start+timedelta(minutes=14),
        excluded_footer_statistics='transient_structure_only',compact_projection='arrow_dictionary',
        commit_complete_groups=True,sealed_plan=seal,transport_policy='overture_resume_transport_v1')
    plan=BatchAuthorization(template=template,committed_groups=(),requests_by_group=(30,30),expires_at=clock+timedelta(days=1))
    loaded=BatchAuthorization.model_validate_json(plan.model_dump_json())
    assert loaded.children()==plan.children() and len(set(plan.children()))==2 and plan.total_requests==60
    with pytest.raises(WorkerError,match='authorization_scope'):
        plan.next_state((1,),utc_used=0,campaign_used=0,now=first)
    assert plan.next_state((),utc_used=227,campaign_used=0,now=first)=='waiting_quota'
    assert plan.next_state((),utc_used=0,campaign_used=0,now=first.replace(hour=23,minute=55))=='waiting_quota'
    assert plan.next_state((),utc_used=0,campaign_used=0,now=plan.expires_at)=='expired'
    assert plan.next_state((0,),utc_used=0,campaign_used=31,now=first)=='request_budget'
    sender=HeadAndRanges(body)
    worker.clock=lambda:first+timedelta(seconds=1)
    child=plan.decision(0,first)
    assert plan.verify_child(child) and not plan.verify_child(child.model_copy(update={'batch_group_index':1}))
    run=stage_range_review(worker,app,child,lambda candidate:plan.verify_child(candidate),fixture_transport=sender)
    assert stage_range_review(worker,app,child,lambda candidate:plan.verify_child(candidate),fixture_transport=sender)==run
    assert Worker(worker).run_once(execution_id=run)
    assert worker.run(run)['status']=='completed' and worker.run(run)['receipt']['processed_records']==1
    assert committed_region_groups(app,scope.scope_hash,seal.scope_sha256,child.permission_sha256,footer)==[0]
    assert plan.next_state((0,),utc_used=0,campaign_used=len(sender.calls),now=first)=='ready'
    assert len(app.query(LeadQuery(provider='overture')).items)==1

    # Separate local Management fixture proves the exact native audit chain.
    # No non-synthetic collection adapter is constructed or staged here.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    from dev_sg_overture_batch import _append_decision

    management=ManagementService.create(tmp_path/'management.sqlite3',isolated_root=tmp_path)
    employee=management.bootstrap_employee(EmployeeWrite(issuer='https://fixture.invalid',subject='overture-owner',
        display_name='Fixture Owner',role='admin',countries=['SG']))
    actor=Principal(employee_id=employee['id'],role='admin',countries=['SG'])
    owner=SimpleNamespace(service=management,_current=lambda _:employee,_reusable=lambda *_:True)
    local_scope=scope.model_copy(update={'synthetic':False})
    local_proof=seal.model_copy(update={'scope_sha256':local_scope.model_copy(update={'etag':'"fixture-etag"'}).scope_hash})
    native_template=template.model_copy(update={'owner_id':UUID(actor.employee_id),'scope':local_scope,'sealed_plan':local_proof})
    native=BatchAuthorization(template=native_template,committed_groups=(),requests_by_group=(30,30),expires_at=plan.expires_at)
    payload_permission=permission.model_dump(mode='json')
    batch_id=str(native.template.operation_id)
    signed_child=native.decision(0,first)
    connection={}
    with management.connect() as con, pytest.raises(WorkerError,match='authorization_missing'):
        overture_batch.verify_dispatch(owner,connection,con,signed_child)
    _append_decision(owner,actor,connection,batch_id,overture_batch.BATCH_KIND,overture_batch.BATCH_ACTION,
                     dict(batch=native.model_dump(mode='json'),permission=payload_permission))
    _append_decision(owner,actor,connection,str(signed_child.operation_id),overture_batch.DISPATCH_KIND,overture_batch.DISPATCH_ACTION,
                     dict(batch_id=batch_id,execution=signed_child.review_payload()))
    frozen=SimpleNamespace(now=lambda _:first+timedelta(seconds=1))
    monkeypatch.setattr(overture_batch,'datetime',frozen)
    with management.connect() as con:
        overture_batch.verify_dispatch(owner,connection,con,signed_child)
        tampered=signed_child.model_copy(update={'batch_group_index':1})
        with pytest.raises(WorkerError,match='authorization_scope'):
            overture_batch.verify_dispatch(owner,connection,con,tampered)
    _append_decision(owner,actor,connection,str(uuid4()),overture_batch.REVOKE_KIND,overture_batch.REVOKE_ACTION,{'batch_id':batch_id})
    with management.connect() as con, pytest.raises(WorkerError,match='authorization_revoked'):
        overture_batch.verify_dispatch(owner,connection,con,signed_child)


def test_signed_resume_transport_allows_slow_body_and_uses_explicit_idle_timeout(stores, monkeypatch):
    from types import SimpleNamespace
    from test_m1_3_1_transport import Response, Sender
    from verdantrock_leads.multi_source.overture_controlled import http as transport
    from verdantrock_leads.worker.runtime import Worker

    size = 1_000_000
    response = Response(b'PAR1',206,{'Content-Range':f'bytes 0-3/{size}','ETag':'"fixture-etag"'})
    sender = Sender(response)
    ticks = iter([0., 0., 48., 48.])
    monkeypatch.setattr(transport,'time',SimpleNamespace(monotonic=lambda:next(ticks)))
    worker, run, _ = formal_worker(stores,sender,size,regional=True,compact_projection=True,
        commit_groups=True,full_asset=True,transport_policy='overture_resume_transport_v1')
    assert Worker(worker).run_once(execution_id=run)
    assert sender.calls[0][2]['timeout']==(5,20)
    with worker.store.connect() as con:
        call = json.loads(con.execute("SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key LIKE 'places-receive:%' ORDER BY rowid LIMIT 1",(run,)).fetchone()[0])
    assert call['status']=='ok' and call['received']==4


def test_sealed_resume_skips_committed_group_and_replaces_exact_unknown_range(stores,tmp_path,monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled import TrialError
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile
    from verdantrock_leads.worker.overture_range import OvertureSealedPlan
    from verdantrock_leads.worker.runtime import Worker

    rows=[place('first'),place('second',x=103.82,y=1.30,name='SYNTHETIC Concrete Products')]
    for row in rows:
        row['sources'][0]['dataset']='Krick'
    file,_ = artifact(tmp_path,rows,row_group_size=1)
    body=file.read_bytes()
    original=RangeSender(body)
    opts=dict(regional=True,transient_footer_review=True,compact_projection=True,full_asset=True,commit_groups=True)
    worker,first,app=formal_worker(stores,original,len(body),**opts)
    original_select=RangeFile.select_group
    interrupted=[]
    def defer_second(self,metadata,index,*args,**kwargs):
        if index==1:
            interrupted.extend(kwargs['plan'][3][0])
            raise TrialError('range_invalid')
        return original_select(self,metadata,index,*args,**kwargs)
    with monkeypatch.context() as faults:
        faults.setattr(RangeFile,'select_group',defer_second)
        assert Worker(worker).run_once(execution_id=first)
    assert worker.run(first)['status']=='failed' and len(app.query(LeadQuery(provider='overture')).items)==1
    decision=worker.provider_registry.adapter.decision
    with worker.store.connect() as con:
        footer=json.loads(con.execute("SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key='places-footer'",(first,)).fetchone()[0])
    start,end=interrupted
    sealed=OvertureSealedPlan(scope_sha256=decision.scope.scope_hash,footer_sha256=footer['sha256'],
                              row_groups=(0,1),blocked_ranges=((start,end-1),))
    followup=RangeSender(body)
    _,resumed,_=formal_worker(stores,followup,len(body),existing=(worker,app),sealed_plan=sealed,
        transport_policy='overture_resume_transport_v1',**opts)
    assert Worker(worker).run_once(execution_id=resumed)
    assert worker.run(resumed)['status']=='completed' and len(app.query(LeadQuery(provider='overture')).items)==2
    assert not set(original.calls[3:]) & set(followup.calls[3:])
    assert (start,end-1) not in followup.calls
    middle=start+(end-start)//2
    assert (start,middle-1) in followup.calls and (middle,end-1) in followup.calls


def test_all_group_plan_and_committed_prefix_survive_later_group_failure(stores, tmp_path, monkeypatch):
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.multi_source.overture_controlled import TrialError
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile

    rows = [place('site-one'), place('site-two', x=103.82, y=1.30, name='SYNTHETIC Concrete Products')]
    for row in rows:
        row['sources'][0]['dataset'] = 'Krick'
    file, _ = artifact(tmp_path, rows, row_group_size=1)
    body = file.read_bytes()
    first = RangeSender(body)
    options = dict(regional=True, transient_footer_review=True, compact_projection=True,
                   budget_v2=True, commit_groups=True)
    worker, run, app = formal_worker(stores, first, len(body), **options)
    original = RangeFile.select_group

    def fail_second(self, metadata, index, *args, **kwargs):
        if index == 1:
            raise TrialError('range_invalid')
        return original(self, metadata, index, *args, **kwargs)

    with monkeypatch.context() as fault:
        fault.setattr(RangeFile, 'select_group', fail_second)
        assert Worker(worker).run_once(execution_id=run)
    assert worker.run(run)['status'] == 'failed'
    assert len(app.query(LeadQuery(provider='overture')).items) == 1
    with worker.store.connect() as con:
        plan = json.loads(con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key=?',
                                      (run, 'places-group-plan')).fetchone()[0])
    assert [row['index'] for row in plan['row_groups']] == [0, 1]
    assert sum(row['requests'] for row in plan['row_groups']) == plan['ranges']
    assert sum(row['bytes'] for row in plan['row_groups']) == plan['bytes']
    assert max(row['decode_bytes_upper'] for row in plan['row_groups']) == plan['peak_group_decode_bytes_upper']
    assert all(row['rows'] == 1 and row['commit_disk_bytes_actual'] is None for row in plan['row_groups'])

    drifted = RangeSender(body, '"drifted-etag"')
    _, changed_run, _ = formal_worker(stores, drifted, len(body), etag='"drifted-etag"', existing=(worker, app), **options)
    assert Worker(worker).run_once(execution_id=changed_run)
    assert worker.run(changed_run)['error_code'] == 'source_version_changed'
    assert len(drifted.calls) == 3  # Read structural proof only, before any new place range.
    assert len(app.query(LeadQuery(provider='overture')).items) == 1

    followup = RangeSender(body)
    _, next_run, _ = formal_worker(stores, followup, len(body), existing=(worker, app), **options)
    assert Worker(worker).run_once(execution_id=next_run)
    assert worker.run(next_run)['status'] == 'completed'
    assert len(app.query(LeadQuery(provider='overture')).items) == 2
    assert first.calls[:3] == followup.calls[:3]
    assert first.calls[3:] and followup.calls[3:]
    assert not set(first.calls[3:]) & set(followup.calls[3:])


def test_budget_resume_reuses_completed_groups_without_retransmission(stores, tmp_path):
    from verdantrock_leads.worker.runtime import Worker

    rows = [place('site-one'), place('site-two',x=103.82,y=1.30,name='SYNTHETIC Concrete Products')]
    for row in rows:
        row['sources'][0]['dataset'] = 'Krick'
    file, _ = artifact(tmp_path,rows,row_group_size=1)
    body = file.read_bytes()
    first = RangeSender(body)
    options = dict(regional=True,transient_footer_review=True,compact_projection=True,budget_v2=True)
    worker, run, app = formal_worker(stores,first,len(body),max_requests=4,**options)
    assert Worker(worker).run_once(execution_id=run)
    assert worker.run(run)['status']=='partial'
    assert len(app.query(LeadQuery(provider='overture')).items)==1
    followup = RangeSender(body)
    _, next_run, _ = formal_worker(stores,followup,len(body),resume_execution_id=run,existing=(worker,app),**options)
    assert Worker(worker).run_once(execution_id=next_run)
    assert worker.run(next_run)['status']=='completed'
    assert len(app.query(LeadQuery(provider='overture')).items)==2
    assert first.calls[:3]==followup.calls[:3]
    assert first.calls[3:] and followup.calls[3:]
    assert not set(first.calls[3:]) & set(followup.calls[3:])


def test_group_budget_distinguishes_deadline_from_request_limit():
    from contextlib import nullcontext
    from types import SimpleNamespace
    from verdantrock_leads.worker.overture_range import WorkerRangeCampaign

    now = datetime.now(timezone.utc)
    connection = SimpleNamespace(execute=lambda *args: SimpleNamespace(fetchone=lambda: (5,)))
    service = SimpleNamespace(clock=lambda: now, store=SimpleNamespace(connect=lambda: nullcontext(connection)))
    limits = SimpleNamespace(max_requests=10, max_bytes=100)
    decision = SimpleNamespace(source_daily_requests=10, limits=limits, valid_until=now + timedelta(seconds=60))
    campaign = SimpleNamespace(
        check=lambda: None, context=SimpleNamespace(service=service), adapter=SimpleNamespace(decision=decision),
        _calls=lambda _: [], transport_policy='overture_resume_transport_v1',
    )
    assert WorkerRangeCampaign.fits_group_budget(campaign, [(0, 10)]) == 'duration_limit'
    decision.valid_until = now + timedelta(seconds=90)
    assert WorkerRangeCampaign.fits_group_budget(campaign, [(0, 10)]) is None
    decision.source_daily_requests = 5
    assert WorkerRangeCampaign.fits_group_budget(campaign, [(0, 10)]) == 'request_limit'


def test_reconciliation_accepts_incomplete_second_group_only_with_durable_first_receipt(stores, tmp_path, monkeypatch):
    from pathlib import Path
    from requests import ReadTimeout
    from sqlalchemy import text
    from verdantrock_leads.lead_collection.bridges import session_at
    from verdantrock_leads.multi_source.overture_controlled.parquet import RangeFile
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import Worker

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from dev_sg_overture_review import _footer_closure_facts

    rows = [place('site-one'), place('site-two', x=103.82, y=1.30)]
    for row in rows:
        row['sources'][0]['dataset'] = 'Krick'
    file, _ = artifact(tmp_path, rows, row_group_size=1)
    body = file.read_bytes()
    sender = RangeSender(body)
    request = sender.request
    select_group = RangeFile.select_group

    class InterruptedRange(io.BytesIO):
        def read(self, size):
            raise ReadTimeout()

    def select(self, metadata, index, *args, **kwargs):
        if index == 1:
            def interrupt(*request_args, **options):
                response = request(*request_args, **options)
                response.raw = InterruptedRange()
                return response
            sender.request = interrupt
        return select_group(self, metadata, index, *args, **kwargs)

    monkeypatch.setattr(RangeFile, 'select_group', select)
    worker, run, app = formal_worker(stores, sender, len(body), regional=True,
        transient_footer_review=True, compact_projection=True, full_asset=True, commit_groups=True)
    assert Worker(worker).run_once(execution_id=run)
    assert worker.run(run)['status'] == 'needs_reconciliation'
    decision = worker.provider_registry.adapter.decision
    assert len(app.query(LeadQuery(provider='overture')).items) == 1
    with worker.store.connect() as con:
        facts = _footer_closure_facts(con, run, grouped_decision=decision)
        assert (facts['committed_groups'], facts['committed_records']) == (1, 1)
        assert facts['requests'] == len(sender.calls)
        with session_at(app.database,write=True) as session:
            session.execute(text('DELETE FROM overture_group_receipts'))
        with pytest.raises(WorkerError,match='unsafe_resume'):
            _footer_closure_facts(con, run, grouped_decision=decision)


@pytest.mark.parametrize('compact',[False,True])
def test_nested_dictionary_projection_can_decode_without_expanding_unselected_pages(stores, tmp_path, compact):
    from verdantrock_leads.worker.runtime import Worker

    accepted = place()
    rows = [accepted, *[place(f'foreign-{i}',country='MY',name=f'SYNTHETIC foreign {i:04d} '+ 'x'*150)
                        for i in range(4000)]]
    for row in rows:
        row['sources'][0]['dataset'] = 'Krick'
    file, _ = artifact(tmp_path, rows)
    body = file.read_bytes()
    sender = RangeSender(body)
    worker, run, app = formal_worker(stores,sender,len(body),regional=True,
                                    transient_footer_review=True,compact_projection=compact,budget_v2=compact)
    assert Worker(worker).run_once(execution_id=run)
    assert worker.run(run)['status'] == ('completed' if compact else 'failed')
    items = app.query(LeadQuery(provider='overture')).items
    if compact:
        assert len(items) == 1 and items[0].geometry['coordinates']==[103.76,1.35]
        with worker.store.connect() as con:
            plan = json.loads(con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key=?',
                                          (run,'places-group-plan')).fetchone()[0])
        assert plan['groups']==1 and plan['rows']==4001
        assert plan['ranges']==len(sender.calls)-3
    else:
        assert not items and worker.run(run)['error_code']=='resource_limit'
    group=pq.ParquetFile(io.BytesIO(body)).metadata.row_group(0)
    excluded=next(group.column(i) for i in range(group.num_columns) if group.column(i).path_in_schema.startswith('emails.'))
    start=min(excluded.data_page_offset,excluded.dictionary_page_offset)
    assert all(end<start or begin>=start+excluded.total_compressed_size for begin,end in sender.calls)


def test_select_sg_industry_and_licensed_points_reuses_existing_transaction(stores, tmp_path):
    sample = place()
    file, asset = artifact(tmp_path, [
        sample, sample, place('offshore', x=103.8, y=1.20), place('foreign', country='MY'),
        place('mixed', license_name='Apache-2.0'), place('irrelevant', name='SYNTHETIC Cafe', category='restaurant'),
    ])
    app = service(stores)
    outcome = import_sg_parquet(app, file, asset)
    assert outcome['processed_records'] == 1 and outcome['network_requests'] == 0
    assert outcome['statistics']['duplicate_places'] == 1
    assert outcome['statistics']['rejections'] == {
        'outside_singapore': 1, 'country_not_confirmed': 1, 'license_not_admitted': 1, 'industry_not_matched': 1,
    }
    row, = app.query(LeadQuery(provider='overture')).items
    assert row.geometry['coordinates'] == [103.76,1.35]
    assert row.kind == 'map_place' and row.synthetic and 'email' not in row.fields
    assert row.field_evidence['geometry']['regional_artifact_sha256'] == asset.sha256
    assert import_sg_parquet(app,file,asset)['outcomes']['duplicate'] == 1


def test_rights_bound_to_exact_artifact_before_any_read(stores, tmp_path):
    _, asset = artifact(tmp_path, [place()], source_authorization_reference='wrong-reference-1')
    with pytest.raises(LeadError, match='rights_denied'):
        import_sg_parquet(service(stores), tmp_path/'absent.parquet', asset)


def test_hash_conflicts_and_resource_limits_leave_store_empty(stores, tmp_path):
    file, asset = artifact(tmp_path, [place(),place(name='SYNTHETIC Concrete Products')])
    app = service(stores)
    with pytest.raises(LeadError, match='source_version_changed'):
        import_sg_parquet(app,file,asset)
    with pytest.raises(LeadError, match='resource_limit'):
        import_sg_parquet(app,file,asset,limits=PlacesLimits(max_rows_examined=1))
    with pytest.raises(LeadError, match='invalid_input'):
        import_sg_parquet(app,file,asset.model_copy(update={'sha256':'a'*64}))
    assert not app.query(LeadQuery(provider='overture')).items


def test_stac_index_returns_only_places_fragment_overlapping_sg(tmp_path):
    file = tmp_path / 'index.parquet'
    url = (f'https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/release/{RELEASE}/'
           'theme=places/type=place/part-00012.zstd.parquet')
    overlap = dict(xmin=103., xmax=104., ymin=1., ymax=2.)
    distant = dict(xmin=100., xmax=101., ymin=1., ymax=2.)
    sample = dict(id='synthetic-fragment', collection='place', type='Feature', bbox=overlap,
                  num_rows=10, num_row_groups=2, assets={'aws':{'href':url,'file:size':1024}})
    pq.write_table(pa.Table.from_pylist([sample, {**sample, 'bbox':distant}, {**sample, 'collection':'building'}]), file)
    assert locate_sg_places_assets(file, RELEASE) == [
        dict(fragment='synthetic-fragment', url=url, byte_size=1024, bbox=overlap, rows=10, row_groups=2),
    ]
    with pytest.raises(LeadError, match='invalid_input'):
        locate_sg_places_assets(file, '2026-10-21.0')


def test_nested_ranges_prune_foreign_group_and_never_fetch_contact_pages(stores,tmp_path):
    candidates=[place(),place('foreign',x=101.,y=2.,country='MY')]
    for row in candidates:
        row['addresses'][0]['unapproved']='UNAPPROVED_NESTED_FIELD'
    table=pa.Table.from_pylist(candidates)
    geo={'version':'1.1.0','primary_column':'geometry','columns':{'geometry':{'encoding':'WKB'}}}
    output=io.BytesIO()
    pq.write_table(table.replace_schema_metadata({b'geo':json.dumps(geo).encode()}),output,row_group_size=1,
        write_statistics=['bbox.xmin','bbox.xmax','bbox.ymin','bbox.ymax'],compression='NONE')
    body=output.getvalue()
    campaign=setup(tmp_path)
    app=service(stores)
    scope=RegionalPlacesRangeScope(release=RELEASE,expected_size=len(body),etag='"fixture-etag"',
        official_url=f'https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/release/{RELEASE}/theme=places/type=place/part-test.parquet',
        region_bbox=singapore_boundary(app.config_dir).bounds,source_authorization_reference=REFERENCE,
        received_at=datetime.now(timezone.utc),synthetic=True)
    length=struct.unpack('<I',body[-8:-4])[0]
    campaign.checkpoint('running',release=scope.release,assets=[scope.transport_asset],regional_scope_sha256=scope.scope_hash,
        footer_sha256={scope.official_url:sha256(body[-8-length:-8]).hexdigest()})
    sender=RangeSender(body)
    transport=http(campaign,sender)
    with pytest.raises(LeadError,match='rights_denied'):
        import_sg_controlled_ranges(app,transport,scope.model_copy(update={'etag':'"wrong"'}))
    assert sender.calls==[]
    result=import_sg_controlled_ranges(app,transport,scope)
    assert result['processed_records']==1 and result['statistics']['row_groups']==1
    assert result['statistics']['rows_examined']==1
    assert result['controlled_range_requests']==len(sender.calls)
    assert result['actual_network_entity_bytes']==0
    assert result['observed_entity_bytes']==sum(end-start+1 for start,end in sender.calls)<len(body)
    assert result['published_asset_bytes']==len(body) and result['projection_bytes']!=result['observed_entity_bytes']
    assert result['peak_sampled_rss_bytes']>=result['initial_rss_bytes'] and result['elapsed_seconds']>0
    metadata=pq.ParquetFile(io.BytesIO(body)).metadata
    excluded=[]
    for group_index in range(metadata.num_row_groups):
        group=metadata.row_group(group_index)
        for index in range(group.num_columns):
            column=group.column(index)
            if group_index==1 or column.path_in_schema in {'emails.list.element','addresses.list.element.unapproved'}:
                start=min(column.data_page_offset,column.dictionary_page_offset)
                excluded.append((start,start+column.total_compressed_size))
    assert all(end<left or start>=right for start,end in sender.calls for left,right in excluded)
    accepted,=app.query(LeadQuery(provider='overture')).items
    assert accepted.field_evidence['geometry']['regional_ranges_sha256']==result['regional_ranges_sha256']
    assert 'regional_artifact_sha256' not in accepted.field_evidence['geometry']
    audit=campaign.snapshot()['state']['calls']
    assert len(audit)==len(sender.calls)
    for call,(start,end) in zip(audit,sender.calls):
        receipt=call['response_fingerprint']
        assert receipt['usage_id']==call['usage_id'] and receipt['execution_id']==campaign.run_id
        assert receipt['body_sha256']==sha256(body[start:end+1]).hexdigest()
        assert receipt['http_status']==206 and receipt['format']=='geoparquet'
    assert 'UNAPPROVED_NESTED_FIELD' not in str(audit)


@pytest.mark.parametrize('full_asset', [False, True])
def test_formal_worker_records_actual_range_before_persisting_isolated_projection(stores, tmp_path, full_asset):
    from test_m1_3_1_transport import Response
    from verdantrock_leads.worker.runtime import Worker

    valid=place()
    valid['sources'][0]['dataset']='Krick'
    unreviewed=place('unreviewed')
    unreviewed['sources'][0]['dataset']='unreviewed-label'
    table=pa.Table.from_pylist([valid,unreviewed,place('foreign',x=101.,y=2.,country='MY')])
    geo={'version':'1.1.0','primary_column':'geometry','columns':{'geometry':{'encoding':'WKB'}}}
    file=tmp_path/'ranges.parquet'
    pq.write_table(table.replace_schema_metadata({b'geo':json.dumps(geo).encode()}),file,row_group_size=1,
        write_statistics=['bbox.xmin','bbox.xmax','bbox.ymin','bbox.ymax'],compression='NONE')
    body=file.read_bytes()

    class HeadAndRanges(RangeSender):
        def request(self,method,url,**kw):
            if method=='HEAD':
                self.calls.append(None)
                return Response(b'',200,{'Accept-Ranges':'bytes','Content-Length':str(len(body)),'ETag':self.etag})
            return super().request(method,url,**kw)

    sender=HeadAndRanges(body)
    worker,execution,app=formal_worker(stores,sender,len(body),etag=None,regional=True,full_asset=full_asset,
                                        compact_projection=full_asset,commit_groups=full_asset)
    assert Worker(worker).run_once(execution_id=execution)
    run=worker.run(execution)
    assert run['status']=='completed' and run['receipt']['synthetic']
    assert run['receipt']['actual_requests']==len(sender.calls) and run['receipt']['processed_records']==1
    place_row,=app.query(LeadQuery(provider='overture')).items
    assert place_row.source_record_id=='test-place' and 'Krick' in place_row.attribution
    assert 'map_display' in place_row.permitted_destinations and not any('crm' in key for key in place_row.permitted_destinations)
    with worker.store.connect() as con:
        usage=con.execute('SELECT id,status FROM provider_usage WHERE run_id=? ORDER BY id',(execution,)).fetchall()
        checkpoint=dict(con.execute('SELECT step_key,checkpoint_json FROM worker_steps WHERE run_id=?',(execution,)))
    assert len(usage)==len(sender.calls)
    head=json.loads(checkpoint['places-receive:'+str(usage[0][0])])
    assert head['operation']=='overture_places_head' and head['received']==0 and head['status']=='ok'
    assert sender.calls[0] is None and json.loads(checkpoint['places-etag'])['etag']==sender.etag
    for (ticket,status),(start,end) in zip(usage[1:],sender.calls[1:]):
        result=json.loads(checkpoint['places-receive:'+str(ticket)])['response_fingerprint']
        assert status=='ok' and result['body_sha256']==sha256(body[start:end+1]).hexdigest()
        assert result['execution_id']==execution and result['usage_id']==ticket
    stats=json.loads(checkpoint['places-transfer-metrics'])['statistics']
    assert stats['row_groups']==2 and stats['rejections']=={'license_not_admitted':1}
    assert 'places-footer' in checkpoint and 'synthetic-private@example.invalid' not in str(checkpoint)
    assert Worker(worker).run_once(execution_id=execution) is False


@pytest.mark.parametrize('ignore_unreviewed_metadata', [False, True])
def test_reviewed_footer_only_allows_projection_without_excluded_chunks_or_values(stores, ignore_unreviewed_metadata):
    from verdantrock_leads.worker.runtime import Worker

    row = place()
    row['emails'] = ['EXCLUDED_FOOTER_VALUE@example.invalid']
    row['addresses'][0]['unapproved'] = 'EXCLUDED_NESTED_VALUE'
    row['sources'][0].update(dataset='Krick', record_id='EXCLUDED_SOURCE_RECORD_ID')
    geo = {'primary_column': 'geometry', 'columns': {'geometry': {'encoding': 'WKB'}}}
    metadata = {b'geo':json.dumps(geo).encode()}
    if ignore_unreviewed_metadata:
        metadata[b'EXCLUDED_METADATA_KEY'] = b'EXCLUDED_METADATA_VALUE'
    table = pa.Table.from_pylist([row]).replace_schema_metadata(metadata)
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, write_statistics=True, compression='NONE')
    body = sink.getvalue().to_pybytes()
    sender = RangeSender(body)
    worker, execution, app = formal_worker(stores, sender, len(body), regional=True, transient_footer_review=True,
        ignore_unreviewed_metadata=ignore_unreviewed_metadata)

    assert Worker(worker).run_once(execution_id=execution)
    assert worker.run(execution)['status'] == 'completed'
    record, = app.query(LeadQuery(provider='overture')).items
    assert record.source_record_id == 'test-place'
    with worker.store.connect() as con:
        steps = dict(con.execute('SELECT step_key,checkpoint_json FROM worker_steps WHERE run_id=?',(execution,)))
    structure = json.loads(steps['places-structure'])
    assert 'excluded_statistics' not in structure
    assert structure['excluded_column_chunks'] == 3
    assert structure['excluded_statistics_policy'] == 'transient_structure_only'
    assert structure.get('unreviewed_metadata_entries', 0) == int(ignore_unreviewed_metadata)
    assert all('EXCLUDED_' not in persisted for persisted in (str(steps), record.model_dump_json()))
    metadata = pq.ParquetFile(io.BytesIO(body)).metadata.row_group(0)
    excluded_paths = {'emails.list.element', 'addresses.list.element.unapproved', 'sources.list.element.record_id'}
    assert excluded_paths.isdisjoint(structure['permitted_physical_types'])
    for index in range(metadata.num_columns):
        column = metadata.column(index)
        if column.path_in_schema in excluded_paths:
            start = column.dictionary_page_offset or column.data_page_offset
            assert all(last < start or first >= start + column.total_compressed_size for first, last in sender.calls)


@pytest.mark.parametrize(('failure', 'code', 'status'), [
    ('invalid_thrift', 'parquet_footer_decode', 'failed'),
    ('missing_field', 'parquet_required_columns', 'failed'),
    ('invalid_geo', 'geoparquet_metadata', 'failed'),
    ('unreviewed_metadata', 'parquet_unreviewed_metadata', 'blocked'),
    ('excluded_statistics', 'parquet_excluded_statistics', 'blocked'),
])
def test_formal_worker_distinguishes_schema_rejections_without_reading_rows(stores, monkeypatch, failure, code, status):
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from dev_sg_overture_review import _result
    from verdantrock_leads.worker.runtime import Worker

    row = place()
    if failure == 'missing_field':
        del row['taxonomy']
    geo = {'primary_column': 'geometry', 'columns': {'geometry': {'encoding': 'WKB'}}}
    metadata = {b'geo': json.dumps(geo).encode()}
    if failure == 'invalid_geo':
        metadata[b'geo'] = b'RESTRICTED_DIAGNOSTIC_FIXTURE'
    if failure == 'unreviewed_metadata':
        metadata[b'RESTRICTED_METADATA_KEY'] = b'RESTRICTED_DIAGNOSTIC_FIXTURE'
    if failure == 'excluded_statistics':
        row['emails'] = ['RESTRICTED_DIAGNOSTIC_FIXTURE']
    table = pa.Table.from_pylist([row]).replace_schema_metadata(metadata)
    sink = pa.BufferOutputStream()
    pq.write_table(table, sink, write_statistics=(
        ['emails.list.element'] if failure == 'excluded_statistics' else False
    ))
    body = sink.getvalue().to_pybytes()
    if failure == 'invalid_thrift':
        footer_size = struct.unpack('<I', body[-8:-4])[0]
        body = body[:-8-footer_size] + b'\xff' * footer_size + body[-8:]
    sender = RangeSender(body)
    worker, execution, app = formal_worker(stores, sender, len(body), regional=True,
        transient_footer_review=failure == 'unreviewed_metadata')

    assert Worker(worker).run_once(execution_id=execution)
    assert worker.run(execution)['status'] == status
    assert not app.query(LeadQuery(provider='overture')).items
    with worker.store.connect() as con:
        steps = dict(con.execute('SELECT step_key,checkpoint_json FROM worker_steps WHERE run_id=?',(execution,)))
        assert [row[0] for row in con.execute('SELECT status FROM provider_usage WHERE run_id=?',(execution,))] == ['ok'] * 3
    assert len(sender.calls) == 3
    assert 'places-footer' in steps
    if failure == 'excluded_statistics':
        structure = json.loads(steps['places-structure'])
        assert structure['excluded_statistics'] == 1
        assert structure['missing_permitted_columns'] == []
        assert 'emails' not in str(structure)
    elif failure == 'unreviewed_metadata':
        assert json.loads(steps['places-structure']) == {'unreviewed_metadata_entries': 1}
        assert 'RESTRICTED_METADATA_KEY' not in str(steps)
    else:
        assert 'places-structure' not in steps
    assert json.loads(steps['places-run-rejection']) == {
        'contract_version': 'source_response_rejection.v1', 'stage': 'schema', 'code': code,
    }
    assert 'RESTRICTED_DIAGNOSTIC_FIXTURE' not in str(steps)
    native_result = _result(worker, execution)
    assert native_result['rejection'] == json.loads(steps['places-run-rejection'])
    assert native_result['error'] == ('source_rights' if status == 'blocked' else 'response_format')
    assert 'RESTRICTED_DIAGNOSTIC_FIXTURE' not in str(native_result)


@pytest.mark.parametrize(('internal_code', 'public_code', 'receipt_code'), [
    ('row_group_too_large', 'resource_limit', 'row_group_too_large'),
    ('scan_limit', 'resource_limit', 'scan_limit'),
    ('byte_limit', 'resource_limit', 'byte_limit'),
    ('only_for_fixture', 'response_format', 'response_format'),
])
def test_formal_worker_keeps_only_allowlisted_transport_limit_details(stores, monkeypatch,
                                                                      internal_code, public_code, receipt_code):
    from verdantrock_leads.multi_source.overture_controlled import TrialError
    from verdantrock_leads.worker import overture_range
    from verdantrock_leads.worker.runtime import Worker

    worker, execution, app = formal_worker(stores, RangeSender(b'fixture'), 100, regional=True)

    def rejected_import(*args, **kwargs):
        raise TrialError(internal_code)

    monkeypatch.setattr(overture_range, 'import_sg_controlled_ranges', rejected_import)
    assert Worker(worker).run_once(execution_id=execution)
    run = worker.run(execution)
    assert run['status'] == 'failed' and run['error_code'] == public_code
    with worker.store.connect() as con:
        receipt = con.execute("SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key='places-run-rejection'",
                              (execution,)).fetchone()[0]
    assert json.loads(receipt) == {'contract_version': 'source_response_rejection.v1', 'stage': 'transport', 'code': receipt_code}
    assert not app.query(LeadQuery(provider='overture')).items


def test_formal_worker_rejects_ignored_range_before_body_read(stores):
    from test_m1_3_1_transport import Response, Sender
    from verdantrock_leads.worker.runtime import Worker

    full=Response(b'UNAPPROVED FULL RESPONSE',200)
    sender=Sender(full)
    worker,execution,app=formal_worker(stores,sender,1_000_000)
    assert Worker(worker).run_once(execution_id=execution)
    run=worker.run(execution)
    assert run['status']=='failed' and run['error_code']=='overture_http_error'
    assert run['receipt']['actual_requests']==1 and full.raw.tell()==0 and full.closed
    assert not app.query(LeadQuery(provider='overture')).items
    with worker.store.connect() as con:
        checkpoint=con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key LIKE ?',
                               (execution,'places-receive:%')).fetchone()[0]
    received=json.loads(checkpoint)['response_fingerprint']
    assert received['http_status']==200 and received['body_bytes']==0 and received['body_sha256'] is None


@pytest.mark.parametrize('origin', ['body_deadline', 'transport'])
def test_formal_worker_preserves_unknown_and_distinguishes_range_timeout(stores, monkeypatch, origin):
    from types import SimpleNamespace
    import requests

    from test_m1_3_1_transport import Response, Sender
    from verdantrock_leads.multi_source.overture_controlled import http as transport
    from verdantrock_leads.worker.runtime import Worker

    size = 1_000_000
    response = Response(b'PAR1', 206, {'Content-Range': f'bytes 0-3/{size}', 'ETag': '"fixture-etag"'})
    if origin == 'body_deadline':
        ticks = iter([0.0, 0.0, 31.0, 31.0, 31.0])
        monkeypatch.setattr(transport, 'time', SimpleNamespace(monotonic=lambda: next(ticks)))
    else:
        class TimedOut(io.BytesIO):
            def read(self, size):
                raise requests.ReadTimeout('private fixture value')
        response.raw = TimedOut()
    sender = Sender(response)
    worker, execution, app = formal_worker(stores, sender, size)
    worker_loop = Worker(worker)
    assert worker_loop.run_once(execution_id=execution)
    assert not worker_loop.run_once(execution_id=execution)
    assert worker.run(execution)['status'] == 'needs_reconciliation'
    assert len(sender.calls) == 1 and response.closed
    assert not app.query(LeadQuery(provider='overture')).items
    with worker.store.connect() as con:
        assert con.execute('SELECT status FROM provider_usage WHERE run_id=?', (execution,)).fetchone()[0] == 'UNKNOWN'
        checkpoint = con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key LIKE ?',
                                 (execution, 'places-receive:%')).fetchone()[0]
    call = json.loads(checkpoint)
    diagnostic = call['network_diagnostic']
    assert diagnostic['read_timeout_origin'] == origin
    assert diagnostic['http_status'] == 206
    assert 0 <= diagnostic['body_reader_ms'] <= diagnostic['body_elapsed_ms']
    assert call['response_fingerprint']['body_state'] == 'incomplete'
    assert call['response_fingerprint']['body_sha256'] is None
    assert call['received'] == (4 if origin == 'body_deadline' else 0)
    assert 'private fixture value' not in checkpoint


@pytest.mark.parametrize('failure', ['body_timeout', 'connection_reset'])
def test_overdue_footer_can_be_reviewed_only_before_any_decode_or_commit(stores, monkeypatch, failure):
    from pathlib import Path
    import requests
    from test_m1_3_1_transport import Response, Sender
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.worker.runtime import Worker

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from dev_sg_overture_review import _footer_closure_facts

    size = 1_000_000
    etag = '"fixture-etag"'
    footer = b'f' * 64
    start = size - 8 - len(footer)
    body = Response(footer, 206, {'Content-Range': f'bytes {start}-{size-9}/{size}', 'ETag': etag})

    class ExpiredRead(io.BytesIO):
        def read(self, size):
            raise requests.ReadTimeout()

    body.raw = ExpiredRead()
    sender = Sender(
        Response(headers={'Content-Length':str(size),'Accept-Ranges':'bytes','ETag':etag}),
        Response(b'PAR1', 206, {'Content-Range':f'bytes 0-3/{size}','ETag':etag}),
        Response(struct.pack('<I4s',len(footer),b'PAR1'), 206,
                 {'Content-Range':f'bytes {size-8}-{size-1}/{size}','ETag':etag}),
        body if failure == 'body_timeout' else requests.ConnectionError(ConnectionResetError()),
    )
    worker, execution, app = formal_worker(stores, sender, size, etag=None)
    assert Worker(worker).run_once(execution_id=execution)
    with worker.store.queue_write('request') as con:
        facts = _footer_closure_facts(con,execution)
        assert (facts['state'],facts['requests'],facts['entity_bytes']) == ('needs_reconciliation',4,12)
        con.execute('INSERT INTO worker_steps VALUES (?,?,?,0)', (execution,'places-footer','{}'))
        with pytest.raises(WorkerError, match='unsafe_resume'):
            _footer_closure_facts(con,execution)
    assert not app.query(LeadQuery(provider='overture')).items


def test_formal_worker_rechecks_map_permission_before_claim_and_reservation(stores):
    from test_m1_3_1_transport import Sender
    from verdantrock_leads.worker.runtime import Worker

    sender=Sender()
    worker,execution,app=formal_worker(stores,sender,1_000_000)
    app.overture.permission=None
    assert not Worker(worker).run_once(execution_id=execution)
    run=worker.run(execution)
    assert run['status']=='blocked' and run['error_code']=='source_rights'
    assert not sender.calls and run['receipt']['actual_requests']==0
