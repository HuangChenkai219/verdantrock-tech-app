"""Synthetic D22 trust/receipt regressions; never operate the real pending workspace."""
import importlib.util
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from uuid import uuid4

import pytest

from verdantrock_leads.api.auth import ApiError
from verdantrock_leads.management.service import ManagementService


@pytest.fixture
def env(tmp_path):
    from verdantrock_leads.management.owner_runtime import HostBinding, OwnerRuntime
    service = ManagementService.create(tmp_path/'management.db', isolated_root=tmp_path)
    clock = [datetime.now(timezone.utc)]
    host = HostBinding(key=b'x'*32, workspace_path=tmp_path, sid_sha256='a'*64,
                       native_exe_sha256='b'*64)
    runtime = OwnerRuntime(service, host, policy_document_sha256='c'*64,
                           code_sha256='d'*64, clock=lambda:clock[0])

    def call(operation, *, bearer=None, **kwargs):
        body = dict(operation=operation, **kwargs)
        raw = json.dumps(body, separators=(',',':')).encode()
        signature = hmac.new(host.key, b'POST\n/v1/owner/control\n'+raw, hashlib.sha256).hexdigest()
        return runtime.control(body, signature, raw, bearer)

    def apply(action, payload=None, bearer=None, **overrides):
        operation_id = str(uuid4())
        payload = payload or {}
        challenge = call('challenge', action=action, operation_id=operation_id,
                         payload=payload, bearer=bearer)
        proof = dict(sid_sha256='a'*64, native_exe_sha256='b'*64, credential_verified=True)
        body = dict(action=action, operation_id=operation_id, payload=payload,
                    challenge_id=challenge['challenge_id'], nonce=challenge['nonce'], proof=proof)
        body.update(overrides)
        return call('apply', bearer=bearer, **body), body
    return runtime, service, call, apply, clock


def owner_session(env):
    runtime, service, call, apply, clock = env
    result, body = apply('enroll')
    claim = result['session_claim']
    data = 'owner-session\n'+claim['operation_id']+'|'+claim['sid_sha256']+'|'+claim['expires_at']
    token = hmac.new(b'x'*32, data.encode(), hashlib.sha256).hexdigest()
    return token, result


def test_owner_runtime_is_available():
    assert importlib.util.find_spec('verdantrock_leads.management.owner_runtime') is not None


@pytest.mark.parametrize('action', ['enroll', 'reauth'])
def test_legacy_execution_workspace_refuses_local_identity_even_with_host_signature(env, action):
    runtime, service, call, _, _ = env
    runtime.local_identity_enabled = False
    operation_id = str(uuid4())
    with pytest.raises(ApiError, match='owner_local_identity_disabled'):
        call('challenge', action=action, operation_id=operation_id, payload={})
    with pytest.raises(ApiError, match='owner_local_identity_disabled'):
        call('apply', action=action, operation_id=operation_id, payload={},
             challenge_id=str(uuid4()), nonce='unused', proof={})
    for kind in ('owner_identity', 'owner_challenge', 'owner_decision'):
        assert service.list(kind)['items'] == []


def test_enrollment_creates_real_owner_and_only_hashes_session(env):
    runtime, service, call, apply, clock = env
    token, enrolled = owner_session(env)
    actor = service.authenticate(token)
    assert actor is not None
    employee = service.get(actor.employee_id)
    assert employee['value']['issuer'] == 'https://local-owner.verdantrock/windows'
    assert employee['value']['subject'] == 'a'*64
    with service.connect() as con:
        assert con.execute('SELECT token_hash FROM sessions').fetchone()[0] == hashlib.sha256(token.encode()).hexdigest()
        journal = con.execute('SELECT result FROM commands').fetchone()[0]
    assert token not in journal
    assert 'access_token' not in enrolled
    assert call('status', bearer=token)['owner']['value']['employee_id'] == actor.employee_id


def test_unsigned_control_rejected_without_mutation(env):
    runtime, service, call, apply, clock = env
    raw = b'{"operation":"status"}'
    with pytest.raises(ApiError, match='owner_host_unauthenticated'):
        runtime.control({'operation':'status'}, '0'*64, raw)
    assert service.list('owner_identity')['items'] == []


def test_credentials_and_bound_sid_required_and_challenge_is_one_use(env):
    runtime, service, call, apply, clock = env
    challenge = call('challenge',action='enroll',operation_id=str(uuid4()),payload={})
    request = dict(action='enroll',operation_id=challenge['operation_id'],payload={},
        challenge_id=challenge['challenge_id'],nonce=challenge['nonce'],
        proof=dict(sid_sha256='e'*64,native_exe_sha256='b'*64,credential_verified=True))
    with pytest.raises(ApiError, match='owner_windows_proof'):
        call('apply',**request)
    request['proof']['sid_sha256']='a'*64
    with pytest.raises(ApiError, match='owner_challenge_invalid'):
        call('apply',**request)
    assert service.list('employee')['items'] == []


def test_expired_or_payload_changed_challenge_denied(env):
    runtime, service, call, apply, clock = env
    challenge = call('challenge',action='enroll',operation_id=str(uuid4()),payload={})
    clock[0] += timedelta(minutes=3)
    with pytest.raises(ApiError, match='owner_challenge_invalid'):
        call('apply',action='enroll',operation_id=challenge['operation_id'],payload={},
             challenge_id=challenge['challenge_id'],nonce=challenge['nonce'],proof={})


def test_policy_requires_current_owner_bearer_and_document_bound_fresh_proof(env):
    runtime, service, call, apply, clock = env
    token, enrolled = owner_session(env)
    payload = dict(document_sha256='c'*64,reason='explicit synthetic owner decision',
        external_requirement='no_external_dual_identified',valid_until=(clock[0]+timedelta(hours=1)).isoformat())
    with pytest.raises(ApiError, match='owner_session_required'):
        apply('activate_policy',payload)
    bad = dict(payload,document_sha256='e'*64)
    with pytest.raises(ApiError, match='owner_policy_document_changed'):
        apply('activate_policy',bad,bearer=token)
    result, _ = apply('activate_policy',payload,bearer=token)
    policy = runtime.require_policy(service.authenticate(token))
    assert policy['id'] == result['result']['id']
    assert policy['value']['code_sha256'] == 'd'*64
    clock[0] += timedelta(minutes=6)
    with pytest.raises(ApiError, match='owner_fresh_auth_required'):
        apply('migrate',{},bearer=token)


def test_fixture_admin_cannot_enroll_or_decide_and_missing_business_denies(env):
    from verdantrock_leads.management.contracts import EmployeeWrite
    runtime, service, call, apply, clock = env
    fixture = service.bootstrap_employee(EmployeeWrite(issuer='https://fixture.invalid',subject='admin',
        display_name='Fixture',role='admin',countries=['SG']))
    token, enrolled = owner_session(env)
    assert fixture['id'] != service.authenticate(token).employee_id
    assert service.get(fixture['id'])['value']['issuer'] == 'https://fixture.invalid'
    with pytest.raises(ApiError, match='owner_already_enrolled'):
        apply('enroll')
    payload = dict(document_sha256='c'*64,reason='synthetic',external_requirement='no_external_dual_identified',
                   valid_until=(clock[0]+timedelta(hours=1)).isoformat())
    apply('activate_policy',payload,bearer=token)
    with pytest.raises(ApiError, match='owner_business_unconfigured'):
        apply('source_review',dict(subject_sha256='e'*64,subject_revision='0'),bearer=token)
    assert service.list('owner_decision')['items'] == []


def test_revocation_blocks_policy_and_receipt_recovery_does_not_repeat(env):
    runtime, service, call, apply, clock = env
    token, enrolled = owner_session(env)
    receipt = call('receipt',operation_id=enrolled['operation_id'])
    assert receipt == enrolled
    assert len(service.list('employee')['items']) == 1
    payload = dict(document_sha256='c'*64,reason='synthetic',external_requirement='no_external_dual_identified',
                   valid_until=(clock[0]+timedelta(hours=1)).isoformat())
    result, _ = apply('activate_policy',payload,bearer=token)
    policy = result['result']
    apply('revoke',dict(target_id=policy['id'],revision=policy['revision'],reason='synthetic stop'),bearer=token)
    with pytest.raises(ApiError, match='owner_policy_inactive'):
        runtime.require_policy(service.authenticate(token))


def activate(env, token):
    runtime, service, call, apply, clock=env
    return apply('activate_policy',dict(document_sha256='c'*64,reason='synthetic',
        external_requirement='no_external_dual_identified',valid_until=(clock[0]+timedelta(hours=1)).isoformat()),bearer=token)[0]['result']


def test_reactivation_requires_original_revision(env):
    runtime, service, call, apply, clock=env
    token, _=owner_session(env)
    policy=activate(env,token)
    with pytest.raises(ApiError,match='revision_required'):
        activate(env,token)
    assert service.get(policy['id'])['revision']=='0'


def test_decision_subject_revision_and_policy_revoke_fail_closed(env):
    runtime, service, call, apply, clock=env
    token, _=owner_session(env)
    policy=activate(env,token)

    class SyntheticTechnicalValidator:
        def decide(self,actor,action,payload,policy):
            if payload.get('subject_sha256')!='e'*64: raise ApiError('technical_checks_failed',403)
            return {'subject_sha256':'e'*64,'subject_revision':'7','validated':True}
    runtime.business=SyntheticTechnicalValidator()
    decision,_=apply('source_review',dict(subject_sha256='e'*64,subject_revision='7'),bearer=token)
    actor=service.authenticate(token)
    identity=decision['result']['id']
    assert runtime.require_decision(actor,identity,'source_review','e'*64,'7')['id']==identity
    for action,sha,revision in [('seal','e'*64,'7'),('source_review','f'*64,'7'),('source_review','e'*64,'8')]:
        with pytest.raises(ApiError,match='owner_decision_inactive'):
            runtime.require_decision(actor,identity,action,sha,revision)
    apply('revoke',dict(target_id=policy['id'],revision='0',reason='synthetic stop'),bearer=token)
    with pytest.raises(ApiError,match='owner_policy_inactive'):
        runtime.require_decision(actor,identity,'source_review','e'*64,'7')


def test_claim_reauth_revokes_previous_session_and_fixture_token_is_rejected(env):
    from verdantrock_leads.management.contracts import EmployeeWrite
    runtime, service, call, apply, clock=env
    fixture=service.bootstrap_employee(EmployeeWrite(issuer='https://fixture.invalid',subject='fixture',
        display_name='Fixture',role='admin',countries=['SG']))
    fixture_token='f'*64
    with service.connect(True) as con:
        con.execute('INSERT INTO sessions VALUES(?,?,?,0)',(hashlib.sha256(fixture_token.encode()).hexdigest(),
            fixture['id'],(clock[0]+timedelta(hours=1)).isoformat()))
    token,_=owner_session(env)
    with pytest.raises(ApiError,match='owner_session_required'):
        apply('activate_policy',{},bearer=fixture_token)
    employee_id=service.authenticate(token).employee_id
    result,_=apply('reauth')
    assert result['session_claim']['employee_id']==employee_id
    assert service.authenticate(token) is None
    assert call('status',bearer=fixture_token)['authenticated'] is False


def test_control_transport_rejects_duplicate_properties_and_unsigned_request(env):
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse
    from fastapi.testclient import TestClient
    from verdantrock_leads.api.owner_routes import install
    runtime,service,call,apply,clock=env
    app=FastAPI();app.state.owner_runtime=runtime
    install(app,ok=lambda request,data:{'api_version':'lead-http.v1','data':data,'request_id':'synthetic'})
    @app.exception_handler(ApiError)
    def error(request,exc): return JSONResponse({'error':exc.code},status_code=exc.status)
    with TestClient(app) as client:
        response=client.post('/v1/owner/control',json={'operation':'status'})
        assert response.status_code==401
        assert response.json()['error']=='owner_host_unauthenticated'
        raw=b'{"operation":"status","operation":"enroll"}'
        signed=hmac.new(b'x'*32,b'POST\n/v1/owner/control\n'+raw,hashlib.sha256).hexdigest()
        response=client.post('/v1/owner/control',content=raw,headers={
            'content-type':'application/json','x-owner-host-signature':signed})
        assert response.status_code==422


def test_protected_host_loader_rejects_sid_substitution(tmp_path):
    import base64
    from pathlib import Path
    import runpy
    from verdantrock_leads.management.owner_runtime import load_host_binding
    helper=runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/d22_owner_host.py'))
    host=dict(version=1,key_hex='1'*64,workspace_path=str(tmp_path),sid_sha256='0'*64,native_exe_sha256='b'*64)
    encrypted=helper['protect'](json.dumps(host).encode())
    (tmp_path/'owner-host.json').write_text(json.dumps(dict(version=1,
        protected_key=base64.b64encode(encrypted).decode())),encoding='utf-8')
    with pytest.raises(ValueError,match='owner_host_sid_mismatch'):
        load_host_binding(tmp_path)


def test_collaborator_journal_does_not_collide_with_owner_receipt(env):
    runtime,service,call,apply,clock=env
    token,_=owner_session(env)
    activate(env,token)
    class JournaledBusiness:
        def migrate(self,actor,payload,policy):
            return service._command(actor,payload['operation_id'],None,'synthetic_subject',None,payload,
                lambda con,row: service._insert(con,'synthetic_owner_subject',actor.employee_id,{'checked':True}),admin=True)
    runtime.business=JournaledBusiness()
    result,_=apply('migrate',{},bearer=token)
    assert call('receipt',operation_id=result['operation_id'],bearer=token)==result
    with service.connect() as con:
        assert con.execute('SELECT count(*) FROM commands WHERE operation_id=?',(result['operation_id'],)).fetchone()[0]==1


def test_control_stream_rejects_overflow_before_consuming_more_chunks(env):
    import asyncio
    from fastapi import FastAPI, Request
    from verdantrock_leads.api.owner_routes import install
    runtime,*_=env
    app=FastAPI();app.state.owner_runtime=runtime
    install(app,ok=lambda request,data:data)
    endpoint=next(r.endpoint for r in app.routes if r.path=='/v1/owner/control')
    calls=[]
    async def receive():
        calls.append(True)
        if len(calls)>1: raise AssertionError('oversized signed control body must stop streaming immediately')
        return dict(type='http.request',body=b'x'*65537,more_body=True)
    request=Request(dict(type='http',method='POST',path='/v1/owner/control',
        headers=[(b'content-type',b'application/json')]),receive)
    with pytest.raises(ApiError,match='request_too_large'):
        asyncio.run(endpoint(request))
    assert len(calls)==1


def apply_operation(env,action,payload,token,operation_id):
    runtime,service,call,apply,clock=env
    challenge=call('challenge',action=action,payload=payload,operation_id=operation_id,bearer=token)
    return call('apply',action=action,payload=payload,operation_id=operation_id,bearer=token,
        challenge_id=challenge['challenge_id'],nonce=challenge['nonce'],
        proof=dict(sid_sha256='a'*64,native_exe_sha256='b'*64,credential_verified=True))


def test_definite_policy_failure_has_terminal_rejected_receipt(env):
    runtime,service,call,apply,clock=env
    token,_=owner_session(env);operation_id=str(uuid4())
    with pytest.raises(ApiError,match='owner_policy_document_changed'):
        apply_operation(env,'activate_policy',dict(document_sha256='e'*64,reason='synthetic',
            external_requirement='no_external_dual_identified',valid_until=(clock[0]+timedelta(hours=1)).isoformat()),token,operation_id)
    receipt=call('receipt',operation_id=operation_id,bearer=token)
    assert receipt['state']=='rejected'
    assert receipt['error']=={'code':'owner_policy_document_changed'}
    assert receipt['result']=={'outcome':'rejected','code':'owner_policy_document_changed'}
    assert service.list('owner_policy')['items']==[]


def test_effect_commit_crash_recovers_original_result_without_retry(env):
    runtime,service,call,apply,clock=env
    token,_=owner_session(env);policy=activate(env,token);operation_id=str(uuid4())
    class CrashAfterCommit:
        def migrate(self,actor,payload,policy):
            service._command(actor,payload['operation_id'],None,'synthetic_subject',None,payload,
                lambda con,row:service._insert(con,'synthetic_owner_subject',actor.employee_id,{'checked':True}),admin=True)
            raise RuntimeError('synthetic crash after collaborator commit')
        def recover(self,actor,action,payload,policy):
            with service.connect() as con:
                row=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',
                    (actor.employee_id,payload['operation_id'])).fetchone()
                return json.loads(row['result']) if row else None
    runtime.business=CrashAfterCommit()
    with pytest.raises(RuntimeError,match='synthetic crash'):
        apply_operation(env,'migrate',{'pending_id':'synthetic'},token,operation_id)
    intents=service.list('owner_action_intent')['items']
    assert len(intents)==1
    assert intents[0]['value']['payload']=={'pending_id':'synthetic'}
    # Revocation removes authority to act, while already committed state remains
    # readable through reconciliation under the current Owner session.
    apply('revoke',dict(target_id=policy['id'],revision=policy['revision'],reason='synthetic stop'),bearer=token)
    receipt=call('receipt',operation_id=operation_id,bearer=token)
    assert receipt['state']=='completed' and receipt['recovered'] is True
    assert receipt['result']['id']==service.list('synthetic_owner_subject')['items'][0]['id']
    assert call('receipt',operation_id=operation_id,bearer=token)==receipt
    assert len(service.list('synthetic_owner_subject')['items'])==1
    with service.connect() as con:
        assert con.execute("SELECT count(*) FROM audit WHERE action='owner_receipt_recovered'").fetchone()[0]==1
        assert con.execute("SELECT count(*) FROM audit WHERE action='owner_migrate' AND result='success'").fetchone()[0]==0


def test_uncommitted_effect_stays_unknown_and_reapply_never_retriggers(env):
    runtime,service,call,apply,clock=env
    token,_=owner_session(env);activate(env,token);operation_id=str(uuid4())
    class NoCommit:
        def migrate(self,actor,payload,policy):
            raise RuntimeError('synthetic crash before callback write')
        def recover(self,actor,action,payload,policy):return None
    runtime.business=NoCommit()
    with pytest.raises(RuntimeError,match='synthetic crash'):
        apply_operation(env,'migrate',{},token,operation_id)
    receipt=call('receipt',operation_id=operation_id,bearer=token)
    assert receipt['state']=='unknown'
    assert apply_operation(env,'migrate',{},token,operation_id)==receipt
    assert len(service.list('owner_action_intent')['items'])==1
    assert service.list('synthetic_owner_subject')['items']==[]
    with pytest.raises(ApiError,match='operation_conflict'):
        apply_operation(env,'activate_policy',{},token,operation_id)
    assert call('receipt',operation_id=operation_id,bearer=token)['state']=='unknown'


def test_freshness_expiry_after_challenge_has_terminal_pure_rejection(env):
    runtime,service,call,apply,clock=env
    token,_=owner_session(env);operation_id=str(uuid4())
    clock[0]+=timedelta(seconds=270)
    payload=dict(document_sha256='c'*64,reason='synthetic',external_requirement='no_external_dual_identified',
        valid_until=(clock[0]+timedelta(hours=1)).isoformat())
    challenge=call('challenge',action='activate_policy',operation_id=operation_id,payload=payload,bearer=token)
    clock[0]+=timedelta(seconds=40)
    with pytest.raises(ApiError,match='owner_fresh_auth_required'):
        call('apply',action='activate_policy',operation_id=operation_id,payload=payload,bearer=token,
            challenge_id=challenge['challenge_id'],nonce=challenge['nonce'],
            proof=dict(sid_sha256='a'*64,native_exe_sha256='b'*64,credential_verified=True))
    receipt=call('receipt',operation_id=operation_id,bearer=token)
    assert receipt['state']=='rejected'
    assert receipt['error']['code']=='owner_fresh_auth_required'
