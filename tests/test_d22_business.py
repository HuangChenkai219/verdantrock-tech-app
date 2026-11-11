"""D22 isolated synthetic path; never enroll/approve the real Owner or CSV."""
import pytest
from test_d19_csv import publication, environment


def test_real_business_module_has_no_implicit_authority():
    from verdantrock_leads.management.owner_business import OwnerBusiness
    assert OwnerBusiness.protocol == 'official_csv_single_owner.v1'


def test_owner_csv_registry_stays_closed():
    from verdantrock_leads.worker.owner_csv_provider import OwnerCsvRegistry
    from verdantrock_leads.worker.contracts import WorkerError
    with pytest.raises(WorkerError): OwnerCsvRegistry(object())


def test_synthetic_owner_review_seal_original_worker_and_revoke(publication):
    from datetime import datetime,timedelta,timezone
    from uuid import uuid4
    import json,hmac,hashlib
    from test_d19_csv import pending
    from verdantrock_leads.management.owner_business import OwnerBusiness
    from verdantrock_leads.management.owner_runtime import OwnerRuntime,HostBinding
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    from verdantrock_leads.worker.runtime import Worker
    from verdantrock_leads.worker.service import WorkerService
    from verdantrock_leads.api.auth import ApiError
    p=publication;m=p['m'];original=pending(p);root=m.path.parent
    database=root/'leads.sqlite3'
    cfg=load_config('config');cfg.app.database_url='sqlite:///'+database.as_posix();migrate(cfg)
    business=OwnerBusiness(m,config_dir='config',pending_id=original['id'])
    key=b'z'*32
    runtime=OwnerRuntime(m,HostBinding(key,root,'a'*64,'b'*64),business,
                         policy_document_sha256='c'*64,code_sha256='d'*64)
    business.runtime=runtime
    token=None
    def call(operation,**kwargs):
        body=dict(operation=operation,**kwargs);raw=json.dumps(body).encode()
        sig=hmac.new(key,b'POST\n/v1/owner/control\n'+raw,hashlib.sha256).hexdigest()
        return runtime.control(body,sig,raw,token)
    def apply(action,payload,fail_final_receipt=False):
        op=str(uuid4());challenge=call('challenge',action=action,operation_id=op,payload=payload)
        old=runtime._record
        def fail(con,actor,key,digest,selected,result,**extra):
            if selected==action:raise ApiError('synthetic_final_journal_failure',503)
            return old(con,actor,key,digest,selected,result,**extra)
        if fail_final_receipt:runtime._record=fail
        try:
            result=call('apply',action=action,operation_id=op,payload=payload,challenge_id=challenge['challenge_id'],nonce=challenge['nonce'],
                        proof=dict(sid_sha256='a'*64,native_exe_sha256='b'*64,credential_verified=True))
        except ApiError:
            if not fail_final_receipt:raise
            runtime._record=old
            result=call('receipt',operation_id=op)
            assert result.get('recovered') is True
        finally:runtime._record=old
        return result
    enrollment=apply('enroll',dict(display_name='SYNTHETIC test-only Owner'))
    claim=enrollment['session_claim'];token=hmac.new(key,('owner-session\n'+claim['operation_id']+'|'+claim['sid_sha256']+'|'+claim['expires_at']).encode(),hashlib.sha256).hexdigest()
    until=(datetime.now(timezone.utc)+timedelta(minutes=30)).isoformat()
    reason='SYNTHETIC isolated approval; no actual source rights or human decision'
    apply('activate_policy',dict(document_sha256='c'*64,reason=reason,valid_until=until,external_requirement='no_external_dual_identified'))
    migrated=apply('migrate',dict(pending_id=original['id'],pending_revision=original['revision'],reason=reason),True)['result']
    base=dict(subject_id=migrated['id'],subject_sha256=migrated['value']['subject_sha256'],subject_revision=migrated['revision'],reason=reason,valid_until=until)
    review=apply('source_review',dict(base,lawful_use_confirmed=True,manual_source_review=True,external_requirement='no_external_dual_identified'))['result']
    seal_decision=apply('seal',base)['result']
    sealed=apply('execute_seal',dict(base,decision_id=seal_decision['id']))['result']
    assert sealed['value']['payload']['synthetic'] is True
    assert sealed['value']['payload']['protocol']=='official_csv_single_owner.v1'
    worker_decision=apply('worker_execution',dict(base,configuration_refs=business._configuration_refs()))['result']
    queued=apply('execute_worker',dict(base,decision_id=worker_decision['id']))['result']
    assert queued['state']=='queued' and queued['worker_committed'] is False
    worker=WorkerService(p['e']['service'].path,provider_registry=business.worker_registry())
    assert Worker(worker).run_once()
    result=worker.compiled_result(queued['run_id'])
    assert result['persistence']['committed'] and result['persistence']['synthetic']
    assert result['persistence']['counts']['created']==1
    # A revoked execution decision must also fail the FINAL ingress guard,
    # even if the owning Worker validated it before the revocation.
    adapter=worker.provider_registry.adapter
    worker.provider_registry.authorize_run(worker.run(queued['run_id']))
    apply('revoke',dict(target_id=worker_decision['id'],revision=worker_decision['revision'],reason=reason))
    with pytest.raises((ValueError,ApiError)):
        list(adapter.source._rows())
    reopened=OwnerBusiness(m,config_dir='config',pending_id=original['id']);reopened.runtime=runtime
    assert reopened.inspect(m.authenticate(token))['seal']['id']==sealed['id']
    apply('revoke',dict(target_id=review['id'],revision=review['revision'],reason=reason))
    with pytest.raises((ValueError,ApiError)):
        list(business.worker_registry().adapter.source._rows())
    assert original==m.get(original['id'])
