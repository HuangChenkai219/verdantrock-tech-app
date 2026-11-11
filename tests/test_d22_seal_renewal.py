"""Synthetic renewal of an invalidated seal; never touch the actual intake."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from uuid import uuid4

import pytest

from test_d19_csv import pending, publication, environment
from test_d22_owner_runtime import env, owner_session
from verdantrock_leads.api.auth import ApiError
from verdantrock_leads.config import load_config
from verdantrock_leads.lead_collection.owner_csv import OwnerCsvReception
from verdantrock_leads.management.owner_business import OwnerBusiness
from verdantrock_leads.management.owner_runtime import HostBinding, OwnerRuntime
from verdantrock_leads.multi_source.service import migrate


def test_reapproval_replaces_revoked_seal_instead_of_reporting_old_seal(publication):
    p = publication
    management = p['m']
    original = pending(p)
    root = management.path.parent
    config = load_config('config')
    config.app.database_url = 'sqlite:///' + (root / 'leads.sqlite3').as_posix()
    migrate(config)
    business = OwnerBusiness(management, config_dir='config', pending_id=original['id'])
    key = b'z' * 32
    runtime = OwnerRuntime(management, HostBinding(key, root, 'a' * 64, 'b' * 64), business,
                           policy_document_sha256='c' * 64, code_sha256='d' * 64)
    business.runtime = runtime
    token = None

    def call(operation, **kwargs):
        body = dict(operation=operation, **kwargs)
        raw = json.dumps(body).encode()
        signature = hmac.new(key, b'POST\n/v1/owner/control\n' + raw, hashlib.sha256).hexdigest()
        return runtime.control(body, signature, raw, token)

    def apply(action, payload):
        operation_id = str(uuid4())
        challenge = call('challenge', action=action, operation_id=operation_id, payload=payload)
        return call('apply', action=action, operation_id=operation_id, payload=payload,
                    challenge_id=challenge['challenge_id'], nonce=challenge['nonce'],
                    proof=dict(sid_sha256='a' * 64, native_exe_sha256='b' * 64, credential_verified=True))['result']

    # Enrollment only in the fixture-created temporary management database.
    operation_id = str(uuid4())
    challenge = call('challenge', action='enroll', operation_id=operation_id, payload={})
    enrollment = call('apply', action='enroll', operation_id=operation_id, payload={},
                      challenge_id=challenge['challenge_id'], nonce=challenge['nonce'],
                      proof=dict(sid_sha256='a' * 64, native_exe_sha256='b' * 64, credential_verified=True))
    claim = enrollment['session_claim']
    token = hmac.new(key, ('owner-session\n' + claim['operation_id'] + '|' + claim['sid_sha256']
                           + '|' + claim['expires_at']).encode(), hashlib.sha256).hexdigest()
    until = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
    reason = 'SYNTHETIC isolated seal renewal; no real source authorization'
    apply('activate_policy', dict(document_sha256='c' * 64, reason=reason, valid_until=until,
                                 external_requirement='no_external_dual_identified'))
    subject = apply('migrate', dict(pending_id=original['id'], pending_revision=original['revision'], reason=reason))
    base = dict(subject_id=subject['id'], subject_sha256=subject['value']['subject_sha256'],
                subject_revision=subject['revision'], reason=reason, valid_until=until)
    apply('source_review', dict(base, lawful_use_confirmed=True, manual_source_review=True,
                                external_requirement='no_external_dual_identified'))
    decision = apply('seal', base)
    old_seal = apply('execute_seal', dict(base, decision_id=decision['id']))
    apply('revoke', dict(target_id=decision['id'], revision=decision['revision'], reason=reason))
    with pytest.raises((ValueError, ApiError)):
        # The old evidence stays historical and admission must remain denied.
        list(OwnerCsvReception(management, old_seal['id'], config_dir='config', runtime=runtime)._rows())
    replacement = apply('seal', base)
    materials = call('materials')
    assert 'execute_seal' in materials['action_payloads']
    assert 'worker_execution' not in materials['action_payloads']
    assert materials['action_payloads']['execute_seal']['decision_id'] == replacement['id']
    new_seal = apply('execute_seal', dict(base, decision_id=replacement['id']))
    assert new_seal['id'] != old_seal['id']
    assert new_seal['value']['payload']['seal_decision_id'] == replacement['id']
    assert len(list(OwnerCsvReception(management, new_seal['id'], config_dir='config', runtime=runtime)._rows())) == 1
    assert management.get(old_seal['id']) == old_seal
    assert management.get(original['id']) == original


def test_concurrent_same_reauth_operation_does_not_revoke_returned_session(env):
    from concurrent.futures import ThreadPoolExecutor
    from itertools import count
    import threading

    runtime, management, call, apply, clock = env
    owner_session(env)
    ticks = count()
    runtime.clock = lambda: clock[0] + timedelta(microseconds=next(ticks))
    operation_id = str(uuid4())
    bodies = []
    for _ in range(2):
        challenge = call('challenge', action='reauth', operation_id=operation_id, payload={})
        bodies.append(dict(action='reauth', operation_id=operation_id, payload={},
                           challenge_id=challenge['challenge_id'], nonce=challenge['nonce'],
                           proof=dict(sid_sha256='a' * 64, native_exe_sha256='b' * 64,
                                      credential_verified=True)))
    original = runtime._session
    barrier = threading.Barrier(2)

    def concurrent_session(*args):
        # Both requests have passed the outer journal read before either commits.
        barrier.wait(timeout=10)
        return original(*args)

    runtime._session = concurrent_session
    with ThreadPoolExecutor(max_workers=2) as pool:
        receipts = list(pool.map(lambda body: call('apply', **body), bodies))
    assert receipts[0] == receipts[1]
    claim = receipts[0]['session_claim']
    message = ('owner-session\n' + claim['operation_id'] + '|' + claim['sid_sha256']
               + '|' + claim['expires_at'])
    token = hmac.new(b'x' * 32, message.encode(), hashlib.sha256).hexdigest()
    assert management.authenticate(token) is not None
    with management.connect() as con:
        # Initial enrollment plus exactly one newly minted reauthentication.
        assert con.execute('SELECT count(*) FROM sessions').fetchone()[0] == 2
