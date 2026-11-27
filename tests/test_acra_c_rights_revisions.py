from dataclasses import replace
from datetime import datetime, timedelta, timezone
import sqlite3
from uuid import uuid4

import pytest

from test_acra_c_candidate_receipts import received
from test_acra_c_observed_binding import forbid_external_http, observed, observed_environment
from test_owner_dev_bootstrap import dev_owner, workspace
from verdantrock_leads.api.auth import Principal


@pytest.fixture
def registry(workspace, monkeypatch):
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsRegistry, ReviewTerms

    directory, _, _, _ = workspace
    owner = dev_owner(monkeypatch)(directory)
    import d4_workspaces
    config = d4_workspaces.read_json(directory / 'desktop-connection.json')
    config.update(owner.session(config))
    account = owner.require_existing(config)
    actor = Principal(employee_id=account['id'], role='admin', countries=account['value']['countries'])
    clock = [datetime.now(timezone.utc)]
    binding = dict(workspace_id=directory.name[5:], candidate=str(directory / 'acra-c-pilot-candidates.sqlite3'),
                   protocol=str(directory / 'acra-c-pilot-protocol.sqlite3'), candidate_authority=str(uuid4()),
                   worker_authority=str(uuid4()))
    terms = ReviewTerms(processing_country='SG', storage_country='SG', local_only_attested=True)
    return RightsRegistry(owner.service, binding, clock=lambda:clock[0]), terms, owner, config, actor, clock


def test_revision_requires_approval_audits_and_cannot_be_overwritten(registry):
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError

    store, terms, owner, config, actor, clock = registry
    key = str(uuid4())
    with pytest.raises(RightsError):
        store.require()
    receipt = store.approve(actor, key, terms, verify_owner=lambda con:owner._current(con))
    assert receipt == store.approve(actor, key, terms, verify_owner=lambda con:owner._current(con))
    revision = store.require()
    assert revision.revision_id == receipt['revision_id'] and not receipt['execution_authorized']
    with owner.service.connect() as con:
        assert con.execute('SELECT count(*) FROM audit WHERE target=? AND result=?',(revision.revision_id,'success')).fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        with owner.service.connect(True) as con:
            con.execute('UPDATE objects SET value=? WHERE id=?', ('{}',revision.revision_id))


def test_review_revisions_are_independent_of_session_and_revoke_closes_access(registry):
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError, RightsRegistry

    store, terms, owner, config, actor, clock = registry
    one = store.approve(actor,str(uuid4()),terms,verify_owner=lambda con:owner._current(con))
    clock[0] += timedelta(days=8)
    assert datetime.fromisoformat(config['expires_at']) < clock[0]
    assert store.require().revision_id==one['revision_id']
    alternate=RightsRegistry(owner.service,store.binding | {'candidate_authority':str(uuid4())},clock=lambda:clock[0])
    with pytest.raises(RightsError):alternate.require()
    two = store.approve(actor,str(uuid4()),terms,verify_owner=lambda con:owner._current(con))
    assert two['grant_id']==one['grant_id'] and two['revision_id']!=one['revision_id']
    with pytest.raises(RightsError):store.require(one['revision_id'])
    event=store.revoke(actor,str(uuid4()),two['revision_id'],verify_owner=lambda con:owner._current(con))
    assert event['state']=='revoked'
    with pytest.raises(RightsError):store.require()


def test_reviewer_must_still_be_verified_and_rights_expire(registry):
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError

    store, terms, owner, _, actor, clock = registry
    with pytest.raises(ApiError):
        store.approve(actor,str(uuid4()),terms,verify_owner=lambda con:None)
    store.approve(actor,str(uuid4()),terms,verify_owner=lambda con:owner._current(con))
    clock[0] += timedelta(days=91)
    with pytest.raises(RightsError):store.require()


def test_retention_deadlines_are_per_artifact_and_bound_to_rights(registry):
    store, terms, owner, _, actor, clock = registry
    store.approve(actor,str(uuid4()),terms,verify_owner=lambda con:owner._current(con))
    revision=store.require()
    start=clock[0]
    deadlines=revision.deadlines(start)
    assert deadlines['csv']==start+timedelta(hours=72)
    assert deadlines['candidate']==deadlines['metadata']==deadlines['review']==start+timedelta(days=30)
    assert deadlines['audit']==start+timedelta(days=365)
    near=revision.review_expires_at-timedelta(hours=6)
    assert revision.deadlines(near)['candidate']==revision.review_expires_at


def test_native_confirmation_default_and_sync_overlap_gate(registry,monkeypatch):
    import dev_acra_c_rights as review
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError

    store, terms, *_ = registry
    never=lambda *args: pytest.fail('unconfirmed deployment reached dialog')
    assert not review.native_confirm(review.review_preview(store.binding),dialog=never)

    def cancel(_window,message,_title,flags):
        assert flags & 0x100 and all(field in message for field in ('23951','72 小时','确认'))
        return 7

    assert not review.native_confirm(review.review_preview(store.binding,terms),dialog=cancel)
    assessment=dict(workspace_id=store.binding['workspace_id'],drive_type='fixed',sync_root_overlaps=[])
    monkeypatch.setattr(review,'assess_region',lambda:assessment)
    review.require_local_target(store.binding)
    assessment['sync_root_overlaps']=['OneDrive']
    with pytest.raises(RightsError,match='acra_review_local_storage_unverified'):
        review.require_local_target(store.binding)


def test_execution_preview_reuses_only_cn_rights_and_never_authorizes(registry):
    from scripts.dev_acra_c_rights import directed_execution_preview
    from verdantrock_leads.b2b_sources.acra.rights_revisions import ReviewTerms, RightsError
    from verdantrock_leads.worker.contracts import TaskSpec, task_hash

    store, terms, owner, _, actor, clock = registry
    verify = lambda con: owner._current(con)
    store.approve(actor,str(uuid4()),terms,verify_owner=verify)
    with pytest.raises(RightsError,match='acra_c_cn_retention_scope'):
        directed_execution_preview(store,clock[0])
    cn = ReviewTerms(processing_country='CN',storage_country='CN',local_only_attested=True)
    store.approve(actor,str(uuid4()),cn,verify_owner=verify)
    first=directed_execution_preview(store,clock[0])
    second=directed_execution_preview(store,clock[0])
    assert first['execution_id']!=second['execution_id'] and first['operation_id']!=second['operation_id']
    assert first['rights_grant_revision']==store.require().revision_id
    assert task_hash(TaskSpec.model_validate(first['worker_spec']))==first['worker_scope_sha256']
    assert first['limits']['total_requests']==6 and first['limits']['api_requests']==5
    assert first['execution_mode']=='manual_once' and not first['authorized']


def test_live_candidate_content_reads_require_its_own_current_revision(received):
    from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateError, CandidateStore
    from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError

    env, original, identity = received
    current = [original.receipt(env['run']['execution_id'])['rights_grant_revision']]
    def require(revision=None):
        if current[0] is None or revision not in (None,current[0]):raise RightsError('acra_candidate_rights_unverified')
        return current[0]
    protected=CandidateStore(original.path, clock=original.clock, require_revision=require)
    assert protected.detail(identity)['fields']
    current[0] = 'another-revision'
    assert not protected.list()['items']
    with pytest.raises(CandidateError,match='acra_candidate_rights_unverified'):protected.detail(identity)
    current[0] = None
    with pytest.raises(CandidateError,match='acra_candidate_rights_unverified'):protected.list()


def test_worker_layered_retention_outlasts_raw_evidence(tmp_path):
    from verdantrock_leads.b2b_sources.acra.filtered_transport import FilteredDownloadError
    from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateError, CandidateStore
    from verdantrock_leads.b2b_sources.acra.pinned_csv_evidence import read_observed_response
    from verdantrock_leads.b2b_sources.acra.rights_revisions import ReviewTerms, RightsRegistry
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.management.service import ManagementService
    from verdantrock_leads.worker.runtime import Worker

    def provision(env,scope):
        target=CandidateStore.initialize_fixture(env['adapter'].database)
        management=ManagementService.create(tmp_path/'management.sqlite3',isolated_root=tmp_path)
        account=management.bootstrap_employee(EmployeeWrite(issuer='https://owner.fixture.invalid',subject='test-owner',
            display_name='Test Owner',role='admin',countries=['SG']))
        actor=Principal(employee_id=account['id'],role='admin',countries=['SG'])
        registry=RightsRegistry(management,dict(workspace_id=str(uuid4()),candidate=str(target.path),
            protocol=str(env['store'].path),candidate_authority=target.installed(),
            worker_authority=env['service'].authority_id),clock=lambda:env['now'][0])
        registry.approve(actor,str(uuid4()),ReviewTerms(processing_country='SG',storage_country='SG',
            local_only_attested=True),verify_owner=lambda con:management.get(account['id'],con=con))
        current=registry.require()
        env['rights_registry']=registry
        return replace(scope,rights_revision_id=current.revision_id,rights_json=current.rights.model_dump_json()),registry

    for env in observed_environment(tmp_path,provision_rights=provision):
        execution=env['run']['execution_id']
        assert Worker(env['service'],lease_seconds=90).run_once(execution_id=execution)
        run=env['service'].run(execution)
        assert run['status']=='completed',run['error_code']
        store=CandidateStore(env['adapter'].database,clock=lambda:env['now'][0],
            require_revision=lambda revision:env['rights_registry'].require(revision).revision_id)
        candidate=store.list()['items'][0]['id']
        receipt=store.receipt(execution)
        csv_until=datetime.fromisoformat(receipt['retention']['csv'])
        assert read_observed_response(env['store'].path,execution,now=csv_until-timedelta(seconds=1))[0]
        env['now'][0]=csv_until
        with pytest.raises(FilteredDownloadError):
            read_observed_response(env['store'].path,execution,now=csv_until)
        assert store.detail(candidate)['candidate_receipt']['raw_file_status']=='expired'
        assert store.cleanup(env['store'])['counts']==dict(candidate=0,review=0,metadata=0,csv=1)
        assert store.detail(candidate)['fields']['uen']
        store.review(candidate,str(uuid4()),str(uuid4()),'0','evidence_usable','Synthetic review',authorized=True)
        env['now'][0]=datetime.fromisoformat(receipt['retention']['candidate'])+timedelta(minutes=1)
        with pytest.raises(CandidateError,match='candidate_expired'):
            store.detail(candidate)
        assert store.cleanup(env['store'])['counts']==dict(candidate=1,review=1,metadata=2,csv=0)
        assert store.cleanup(env['store'])['counts']==dict(candidate=0,review=0,metadata=0,csv=0)
        assert store.receipt(execution)==receipt
        assert len(env['transport'].calls)==6
