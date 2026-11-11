"""D26.2 uses only a fixed clock, synthetic policy material and isolated M3."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import sqlite3
from uuid import uuid4

import pytest

from verdantrock_leads.api.auth import ApiError
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.management.owner_runtime import HostBinding, OwnerRuntime, sign_control
from verdantrock_leads.management.service import ManagementService


class Harness:
    def __init__(self, path, *, external_review='verified_no_dual'):
        self.path = path
        self.now = datetime(2030, 1, 2, tzinfo=timezone.utc)
        self.host = HostBinding(b'x' * 32, path, 'a' * 64, 'b' * 64)
        self.service = ManagementService.create(path / 'management.db', isolated_root=path)
        self.source_policy = {'fixture': 'registry-policy-v1'}
        self.manifest = dict(synthetic=True, provider='fixture', product='registry', dataset='sample',
            version='manifest-v1', price_version='free-v1', credential_ref='fixture:none',
            source_policy_sha256=fingerprint(self.source_policy), evidence_sha256='1' * 64,
            license_url='https://fixture.invalid/license', external_review=external_review,
            profile=dict(kind='registry', classification_version='fixture-v1', industry_codes=['23951']),
            purposes=['registry_identity'], operations=['query'], regions={'SG':['west']},
            fields=['company_name'], uses=self.evidence_uses(),
            retention=dict(days=14, deletion_required=True, attribution_required=True))
        self.runtime = self.open_runtime()
        self.token = None
        enrolled, _ = self.apply('enroll')
        self.owner = self.use_session(enrolled)
        self.policy = self.activate_policy()
        with self.service.connect(True) as con:
            self.publication = self.service._insert(con, 'publication', self.owner, dict(
                status='published', snapshot=dict(real_network_enabled=False,
                    worker_spec=dict(provider='fixture', handler='offline_fixture',
                        scope=dict(country_code='SG', region='west', purposes=['registry_identity'])),
                    compilation=dict(snapshot=dict(tasks=[dict(provider='fixture',
                        source_policy=self.source_policy, source_policy_hash=fingerprint(self.source_policy))])))))

    def use_session(self, receipt):
        claim = receipt['session_claim']
        message = 'owner-session\n' + claim['operation_id'] + '|' + claim['sid_sha256'] + '|' + claim['expires_at']
        self.token = hmac.new(self.host.key, message.encode(), hashlib.sha256).hexdigest()
        return claim['employee_id']

    def time(self, **delta):
        return (self.now + timedelta(**delta)).isoformat()

    @staticmethod
    def evidence_uses():
        return {'process':['company_name'], 'view':['company_name'], 'retain':['company_name']}

    def open_runtime(self, *, code='d', enabled=True):
        return OwnerRuntime(ManagementService(self.path/'management.db', isolated_root=self.path), self.host,
            policy_document_sha256='c'*64, code_sha256=code*64, clock=lambda: self.now,
            standing_manifests=[self.manifest] if enabled else ())

    def call(self, operation, **body):
        body = dict(operation=operation, **body)
        raw = json.dumps(body, separators=(',', ':')).encode()
        return self.runtime.control(body, sign_control(self.host, raw), raw, self.token)

    def challenge(self, action, payload, key):
        challenge = self.call('challenge', action=action, payload=payload, operation_id=key)
        return dict(action=action, payload=payload, operation_id=key,
            challenge_id=challenge['challenge_id'], nonce=challenge['nonce'],
            proof=dict(sid_sha256='a'*64, native_exe_sha256='b'*64, credential_verified=action in {'enroll','reauth'}))

    def apply(self, action, payload=None, key=None):
        key = key or str(uuid4())
        return self.call('apply', **self.challenge(action, payload or {}, key)), key

    def activate_policy(self, **overrides):
        data = dict(document_sha256='c'*64, reason='synthetic decision',
            external_requirement='no_external_dual_identified', valid_until=self.time(days=30))
        return self.apply('activate_policy', dict(data, **overrides))[0]['result']

    def evidence(self, **overrides):
        data = dict(rights=dict(provider_id='fixture', product_id='registry', dataset_id='sample',
            contract_reference='fixture-terms', license_url='https://fixture.invalid/license',
            countries=['SG'], identity_kinds=['legal_entity'], fields=['company_name'],
            commercial_internal='permitted', retention='permitted', reviewer='fixture-reviewer',
            reviewed_at=self.time(days=-1), expires_at=self.time(days=29)),
            regions={'SG':['west']}, operations=['query'], purposes=['registry_identity'],
            uses={'process':['company_name'], 'view':['company_name'], 'retain':['company_name']},
            retention=dict(days=14, deletion_required=True, attribution_required=True),
            document_sha256='1'*64, evidence_version='evidence-v1', credential_ref='fixture:none',
            manifest_version='manifest-v1', price_version='free-v1', external_review=self.manifest['external_review'],
            valid_from=self.time(days=-1), valid_until=self.time(days=20))
        return dict(data, **overrides)

    def terms(self, evidence, **overrides):
        data = dict(evidence=dict(id=evidence['id'], revision=evidence['revision'], sha256=evidence['sha256']),
            regions={'SG':['west']}, operations=['query'], purpose='registry_identity', fields=['company_name'],
            uses={'process':['company_name'], 'view':['company_name'], 'retain':['company_name']},
            provider_scope=dict(kind='registry', classification_version='fixture-v1', industry_codes=['23951']),
            subjects=dict(employees=[self.owner], roles=[]),
            retention=dict(days=7, deletion_required=True, attribution_required=True),
            budget=dict(requests_per_run=1, requests_per_day=2, requests_per_month=10, requests_total=20,
                cost_per_run_microusd=0, cost_per_day_microusd=0, cost_per_month_microusd=0, cost_total_microusd=0,
                concurrency=1, minimum_interval_seconds=30),
            publications=[dict(id=self.publication['id'], revision=self.publication['revision'])],
            valid_from=self.time(), valid_until=self.time(days=1))
        return dict(data, **overrides)

    @staticmethod
    def reference(item):
        return {k:item[k] for k in ('id', 'revision', 'sha256')}

    def change(self, action, item, **extra):
        if action=='approve':
            extra = dict(policy_id=self.policy['id'], policy_revision=self.policy['revision'], **extra)
        return self.apply('standing_'+action, dict(self.reference(item), **extra))[0]['result']

    def draft(self):
        evidence = self.apply('standing_evidence', {'evidence': self.evidence()})[0]['result']
        return self.apply('standing_draft', {'terms': self.terms(evidence)})[0]['result']

    def approved(self):
        return self.change('approve', self.change('submit', self.draft()), reason='fixture review')


@pytest.fixture
def env(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail('D26.2 must never open a socket')
    monkeypatch.setattr('socket.socket.connect', offline)
    monkeypatch.setattr('socket.socket.connect_ex', offline)
    return Harness(tmp_path)


def test_lifecycle_durable_and_only_synthetic(env):
    approved = env.approved()
    active = env.change('activate', approved)
    assert active['status']=='Active' and active['synthetic'] is True
    assert active['executable'] is False and active['real_network_enabled'] is False
    assert active['worker_execution_ref'] is None
    paused = env.change('pause', active, reason='fixture pause')
    resumed = env.change('resume', paused)
    revoked = env.change('revoke', resumed, reason='fixture stop')
    with pytest.raises(ApiError, match='standing_invalid_transition'):
        env.change('activate', revoked)
    env.runtime = env.open_runtime()
    history = env.call('standing_history', kind='grant', id=active['id'])
    assert [v['status'] for v in history['items']]==['Revoked','Active','Paused','Active','Approved','Review','Draft']
    assert history['current_status']=='Revoked'
    decision = env.service.get(approved['owner_decision_id'])
    assert decision['value']['subject_sha256']==approved['approved_subject_sha256']
    assert decision['value']['policy_revision']==env.policy['revision']


def test_signed_action_is_disabled_without_trusted_composition(env):
    env.runtime = env.open_runtime(enabled=False)
    assert 'standing_draft' not in env.call('status')['actions']
    with pytest.raises(ApiError, match='standing_unconfigured'):
        env.apply('standing_evidence', {'evidence':env.evidence()})
    assert not env.service.list('standing_rights_revision')['items']


def test_same_operation_concurrent_receipt_and_conflict(env):
    key = str(uuid4())
    payload = {'evidence':env.evidence()}
    bodies = [env.challenge('standing_evidence', payload, key) for _ in range(2)]
    with ThreadPoolExecutor(2) as pool:
        receipts = list(pool.map(lambda body:env.call('apply', **body), bodies))
    assert receipts[0] == receipts[1]
    assert len(env.service.list('standing_rights_revision')['items'])==1
    env.runtime = env.open_runtime()
    assert env.call('receipt', operation_id=key)==receipts[0]
    with pytest.raises(ApiError, match='operation_conflict'):
        env.apply('standing_evidence', {'evidence':env.evidence(evidence_version='different')}, key)


def test_approval_not_activation_and_stale_object_is_rejected(env):
    draft = env.draft()
    with pytest.raises(ApiError, match='standing_invalid_transition'):
        env.change('activate', draft)
    review = env.change('submit', draft)
    with pytest.raises(ApiError, match='standing_subject_changed'):
        env.apply('standing_approve', dict(env.reference(review), sha256='0'*64, reason='wrong hash',
            policy_id=env.policy['id'], policy_revision=env.policy['revision']))
    with pytest.raises(ApiError, match='revision_conflict'):
        env.change('supplement', draft, terms=draft['terms'])
    assert env.call('standing_history', kind='grant', id=draft['id'])['current_status']=='Review'


def test_external_review_blocks_approval_even_with_owner_session(env):
    evidence = env.apply('standing_evidence', {'evidence':env.evidence(external_review='unknown')})[0]['result']
    draft = env.apply('standing_draft', {'terms':env.terms(evidence)})[0]['result']
    review = env.change('submit', draft)
    with pytest.raises(ApiError, match='standing_external_review_required'):
        env.change('approve', review, reason='no self-asserted override')
    assert not env.service.list('owner_decision')['items']


def test_external_dual_requirement_cannot_be_overridden_by_evidence(env):
    env.manifest['external_review'] = 'dual_required'
    env.runtime = env.open_runtime()
    evidence = env.apply('standing_evidence', {'evidence':env.evidence(external_review='verified_no_dual')})[0]['result']
    draft = env.apply('standing_draft', {'terms':env.terms(evidence)})[0]['result']
    review = env.change('submit', draft)
    with pytest.raises(ApiError, match='standing_external_review_required'):
        env.change('approve', review, reason='external dual required')


def test_policy_revision_and_digest_rechecked(env):
    review = env.change('submit', env.draft())
    original = env.policy
    env.policy = env.activate_policy(revision=original['revision'])
    with pytest.raises(ApiError, match='revision_conflict'):
        env.apply('standing_approve', dict(env.reference(review), reason='stale policy',
            policy_id=original['id'], policy_revision=original['revision']))
    env.runtime = env.open_runtime(code='e')
    with pytest.raises(ApiError, match='owner_policy_inactive'):
        env.change('approve', review, reason='changed code digest')


def test_approval_is_rejected_after_owner_verification_expires(env):
    review = env.change('submit', env.draft())
    body = env.challenge('standing_approve', dict(env.reference(review), reason='expires',
        policy_id=env.policy['id'], policy_revision=env.policy['revision']), str(uuid4()))
    env.now += timedelta(minutes=4, seconds=30)
    body = env.challenge('standing_approve', body['payload'], str(uuid4()))
    env.now += timedelta(seconds=40)
    with pytest.raises(ApiError, match='owner_fresh_auth_required'):
        env.call('apply', **body)
    assert not env.service.list('owner_decision')['items']


def test_guarded_revision_survives_failed_updates_and_legacy_reads(env):
    draft = env.draft()
    with env.service.connect(True) as con:
        snapshot = con.execute("SELECT id FROM objects WHERE kind='standing_grant_revision'").fetchone()[0]
        for sql in ('UPDATE objects SET value=? WHERE id=?','DELETE FROM objects WHERE id=?'):
            with pytest.raises(sqlite3.IntegrityError, match='standing_revision_immutable'):
                con.execute(sql, ('{}', snapshot) if sql.startswith('UPDATE') else (snapshot,))
    env.runtime = env.open_runtime()
    assert env.call('standing_history', kind='grant', id=draft['id'])['items']==[draft]
    assert env.service.get(env.publication['id'])==env.publication
    assert env.call('status')['policy']==env.policy


def test_replacement_and_supplement_do_not_mutate_previous_evidence_or_grant(env):
    evidence = env.apply('standing_evidence', {'evidence':env.evidence()})[0]['result']
    draft = env.apply('standing_draft', {'terms':env.terms(evidence)})[0]['result']
    review = env.change('submit', draft)
    current = env.apply('standing_evidence', {'evidence':env.evidence(evidence_version='evidence-v2'),
        'previous':env.reference(evidence)})[0]['result']
    with pytest.raises(ApiError, match='revision_conflict'):
        env.change('approve', review, reason='old evidence')
    supplemented = env.change('supplement', review, terms=env.terms(current))
    assert supplemented['status']=='Draft' and supplemented['previous_sha256']==review['sha256']
    assert env.call('standing_history', kind='evidence', id=evidence['id'])['items']==[current,evidence]
    assert env.call('standing_history', kind='grant', id=draft['id'])['items'][1:]==[review,draft]


def test_renewal_requires_new_approval_and_old_decision_is_unchanged(env):
    approved = env.approved()
    active = env.change('activate', approved)
    decision = env.service.get(approved['owner_decision_id'])
    renewed = env.change('renew', active, terms=dict(active['terms'],valid_until=env.time(days=2)))
    assert renewed['status']=='Draft' and 'owner_decision_id' not in renewed
    with pytest.raises(ApiError, match='revision_conflict'):
        env.change('activate', approved)
    with pytest.raises(ApiError, match='standing_invalid_transition'):
        env.change('activate', renewed)
    updated = env.change('approve', env.change('submit', renewed), reason='renewal')
    assert updated['owner_decision_id'] != approved['owner_decision_id']
    assert env.service.get(approved['owner_decision_id'])==decision


def test_expiry_and_publication_drift_stop_activation(env):
    approved = env.approved()
    with env.service.connect(True) as con:
        env.service._update(con,env.publication,dict(env.publication['value'],status='revoked'))
    with pytest.raises(ApiError, match='standing_publication_changed'):
        env.change('activate', approved)
    env.now += timedelta(days=1)
    env.use_session(env.apply('reauth')[0])
    history = env.call('standing_history', kind='grant', id=approved['id'])
    assert history['current_status']=='Expired'
    assert history['items'][0]['status']=='Approved'


def test_multicountry_shape_does_not_expand_d22_owner_scope_or_policy_window(env):
    from verdantrock_leads.management.standing_contracts import GrantTerms

    evidence = env.apply('standing_evidence', {'evidence':env.evidence()})[0]['result']
    terms = env.terms(evidence, regions={'SG':['west'], 'MY':['selangor']})
    assert set(GrantTerms.model_validate(terms).regions)=={'SG','MY'}
    with pytest.raises(ApiError, match='standing_owner_scope'):
        env.apply('standing_draft', {'terms':terms})
    with pytest.raises(ApiError, match='invalid_input'):
        env.activate_policy(revision=env.policy['revision'], valid_until=env.time(days=30, seconds=1))
    assert env.call('status')['policy']==env.policy


def test_no_arbitrary_endpoints_budgets_or_unsupported_rights(env):
    evidence = env.apply('standing_evidence', {'evidence':env.evidence()})[0]['result']
    terms = env.terms(evidence)
    for changed in [
        dict(terms,operations=['https://fixture.invalid/query']),
        dict(terms,regions={'*':['west']}),
        dict(terms,budget=dict(terms['budget'],requests_total=1_000_001)),
    ]:
        with pytest.raises(ApiError, match='standing_invalid_input'):
            env.apply('standing_draft', {'terms':changed})
    for changed in [
        dict(terms,uses={'export':['company_name']}),
        dict(terms,provider_scope={'kind':'places','geography_version':'v1','category_ids':['p']}),
        dict(terms,retention=dict(terms['retention'],days=15)),
        dict(terms,retention=dict(terms['retention'],attribution_required=False)),
    ]:
        with pytest.raises(ApiError, match='standing_rights_scope'):
            env.apply('standing_draft', {'terms':changed})
    with pytest.raises(ApiError, match='standing_evidence_mismatch'):
        env.apply('standing_evidence', {'evidence':env.evidence(document_sha256='0'*64)})


def test_expired_policy_rejected_receipt_is_durable(env):
    review = env.change('submit', env.draft())
    env.policy = env.activate_policy(revision=env.policy['revision'], valid_until=env.time(seconds=1))
    env.now += timedelta(seconds=1)
    key = str(uuid4())
    payload = dict(env.reference(review), policy_id=env.policy['id'],
                   policy_revision=env.policy['revision'], reason='expired policy')
    with pytest.raises(ApiError, match='owner_policy_inactive'):
        env.apply('standing_approve', payload, key)
    env.runtime = env.open_runtime()
    receipt = env.call('receipt', operation_id=key)
    assert receipt['state']=='rejected' and receipt['error']['code']=='owner_policy_inactive'
    assert env.apply('standing_approve',payload,key)[0]==receipt


def test_decision_revocation_blocks_activation_but_preserves_receipt(env):
    approved = env.approved()
    decision = env.service.get(approved['owner_decision_id'])
    env.apply('revoke', dict(target_id=decision['id'], revision=decision['revision'], reason='fixture revocation'))
    history = env.call('standing_history', kind='grant', id=approved['id'])
    assert not history['activation_ready'] and history['blocked_reason']=='owner_decision_inactive'
    with pytest.raises(ApiError, match='owner_decision_inactive'):
        env.change('activate', approved)
    assert history['items'][0]==approved


def test_ordinary_admin_and_unsigned_requests_cannot_write_standing(env):
    from verdantrock_leads.management.contracts import EmployeeWrite
    from verdantrock_leads.management.identity import VerifiedIdentity

    other = env.service.bootstrap_employee(EmployeeWrite(issuer='https://fixture.invalid',subject='admin',
        display_name='Other admin',role='admin',countries=['SG']))
    key = str(uuid4())
    payload = {'evidence':env.evidence()}
    body = env.challenge('standing_evidence', payload, key)
    raw = json.dumps(dict(operation='apply', **body)).encode()
    with pytest.raises(ApiError, match='owner_host_unauthenticated'):
        env.runtime.control(json.loads(raw), '0'*64, raw, env.token)
    original = env.token
    env.token = env.service.verified_session(VerifiedIdentity(
        other['value']['issuer'], other['value']['subject']))['access_token']
    with env.service.connect(True) as con:
        con.execute('UPDATE sessions SET expires_at=? WHERE token_hash=?',
                    (env.time(minutes=10), hashlib.sha256(env.token.encode()).hexdigest()))
    assert env.service.authenticate(env.token).employee_id==other['id']
    with pytest.raises(ApiError, match='owner_session_required'):
        env.call('apply', **body)
    env.token = original
    with pytest.raises(ApiError, match='not_found'):
        env.call('receipt', operation_id=key)
    assert not env.service.list('standing_rights_revision')['items']


def test_owner_control_http_reuses_signed_route_and_original_receipt(env, monkeypatch):
    from fastapi import FastAPI
    from starlette.requests import Request
    from verdantrock_leads.api import owner_routes

    app = FastAPI()
    app.state.owner_runtime = env.runtime
    owner_routes.install(app, ok=lambda request, data:dict(api_version='lead-http.v1', data=data))
    endpoint = next(route.endpoint for route in app.routes if route.path=='/v1/owner/control')

    async def inline(handler, *args):
        return handler(*args)
    monkeypatch.setattr(owner_routes, 'run_in_threadpool', inline)

    def post(body):
        raw = json.dumps(body).encode()
        async def receive():
            return {'type':'http.request', 'body':raw, 'more_body':False}
        headers = [(b'content-type',b'application/json'), (b'authorization',('Bearer '+env.token).encode()),
                   (b'x-owner-host-signature',sign_control(env.host,raw).encode())]
        request = Request(dict(type='http', headers=headers), receive=receive)
        call = endpoint(request)
        try:
            call.send(None)
        except StopIteration as completed:
            return completed.value
        finally:
            call.close()
        pytest.fail('in-memory request unexpectedly suspended')

    body = env.challenge('standing_evidence', {'evidence':env.evidence()}, str(uuid4()))
    receipt = post(dict(operation='apply', **body))
    assert receipt['data']['result']['synthetic']
    assert post(dict(operation='receipt', operation_id=body['operation_id']))==receipt


def test_approval_and_receipt_roll_back_together(env, monkeypatch):
    review = env.change('submit', env.draft())
    payload = dict(env.reference(review), policy_id=env.policy['id'],
                   policy_revision=env.policy['revision'], reason='fixture rollback')
    key = str(uuid4())
    original = env.runtime._record

    def interrupted(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError('fixture transaction interrupted')

    with monkeypatch.context() as patch:
        patch.setattr(env.runtime, '_record', interrupted)
        with pytest.raises(RuntimeError, match='fixture transaction interrupted'):
            env.apply('standing_approve', payload, key)
    assert env.call('standing_history', kind='grant', id=review['id'])['items'][0]==review
    assert not env.service.list('owner_decision')['items']
    with pytest.raises(ApiError, match='not_found'):
        env.call('receipt', operation_id=key)
    receipt, _ = env.apply('standing_approve', payload, key)
    assert env.call('receipt', operation_id=key)==receipt


def test_lost_draft_response_cannot_be_replaced_by_new_key(env):
    evidence = env.apply('standing_evidence', {'evidence':env.evidence()})[0]['result']
    payload = {'terms':env.terms(evidence)}
    original, key = env.apply('standing_draft', payload)
    with pytest.raises(ApiError, match='standing_scope_already_recorded'):
        env.apply('standing_draft', payload)
    assert env.call('receipt', operation_id=key)==original
    assert len(env.service.list('standing_grant')['items'])==1
