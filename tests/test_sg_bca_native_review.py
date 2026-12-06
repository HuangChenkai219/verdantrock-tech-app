from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from types import SimpleNamespace
from uuid import uuid4

import pytest

from test_sg_bca import UEN, document, encode, record
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.lead_collection.bca_history import project_directory_history
from verdantrock_leads.lead_collection.contracts import stable_id
from verdantrock_leads.management.contracts import EmployeeWrite
from verdantrock_leads.management.service import ManagementService
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.service import WorkerService
from verdantrock_leads.worker.sg_bca import DECISION_KIND, LICENCE


def test_candidate_preview_requires_current_review_and_receipts(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import dev_sg_bca_review as native

    candidate = str(uuid4())
    body = dict(id=candidate, status='evidence_usable',
        evidence={'source_receipt_id':'fixture-source', 'snapshot_id':'fixture-snapshot'},
        candidate_receipt={'committed':True, 'receipt_id':'fixture-receipt'},
        review_expires_at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
        content_expires_at=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),
        fields={'uen':UEN, 'entity_type_description':'Local Company', 'entity_status_description':'Live Company'})

    def local_api(port, path, *, token):
        assert (port, path, token) == (1, '/v1/acra-candidates/'+candidate, 'fixture')
        return {'data':body}

    monkeypatch.setattr(native, 'get_local_api', local_api)
    connection = {'port':1, 'token':'fixture'}
    assert native._candidate_local_uen(connection, candidate) == UEN
    body['status'] = 'pending'
    with pytest.raises(ApiError, match='bca_local_candidate_unavailable'):
        native._candidate_local_uen(connection, candidate)


@pytest.mark.parametrize('mode', ['matched', 'zero', 'timeout', 'rights_lost'])
def test_native_lookup_requires_owner_then_reads_back_without_redispatch(tmp_path, monkeypatch, mode):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import dev_sg_bca_review as native

    management = ManagementService.create(tmp_path / 'management.sqlite3', isolated_root=tmp_path)
    employee = management.bootstrap_employee(EmployeeWrite(issuer='https://owner.fixture.invalid',
        subject='native-bca-owner', display_name='Fixture', role='admin', countries=['SG'], enabled=True))
    worker = WorkerService.create(tmp_path / 'worker.sqlite3', clock=lambda: datetime(2026, 12, 6, tzinfo=timezone.utc))
    connection = {'port': 1, 'token': 'fixture-token-never-sent'}
    binding = {'owner_id': employee['id'], 'worker_authority': worker.authority_id}
    monkeypatch.setattr(native, 'workspace_binding', lambda *_: binding.copy())
    monkeypatch.setattr(native, 'require_local_target', lambda _: None)
    monkeypatch.setattr(native, '_listener', lambda _: (1, 1.0, 'DEV_LOCAL_NORMAL'))
    monkeypatch.setattr(native, 'validate_local', lambda _: connection)
    monkeypatch.setattr(native.workspaces, 'file_lock', lambda _: nullcontext())
    monkeypatch.setattr(native, 'idle_or_safe_start', lambda *_: nullcontext())
    enterprise = stable_id('registered_entity', 'SG-ACRA', UEN)
    candidate = str(uuid4())
    response = {
        '/v1/formal-leads?limit=2': dict(total=1, partial=False, next_offset=None, items=[
            dict(id=stable_id('formal_sales_lead', enterprise), enterprise_id=enterprise,
                 country_code='SG', state='converted')]),
        '/v1/lead-fusion/' + enterprise: dict(enterprise_id=enterprise, candidate_id=candidate,
            country_code='SG', synthetic=False, status='consistent', review_status='evidence_usable'),
        '/v1/acra-candidates/' + candidate: dict(id=candidate, status='evidence_usable',
            evidence={'source_url': 'fixture', 'source_receipt_id':'fixture-receipt', 'snapshot_id':'fixture-snapshot'},
            candidate_receipt={'committed':True},
            review_expires_at='2026-12-07T00:00:00+00:00', content_expires_at='2026-12-08T00:00:00+00:00',
            fields={'uen':UEN, 'entity_type_description':'Local Company', 'entity_status_description':'Live Company'}),
    }

    def local_api(port, path, *, token):
        assert (port, token) == (connection['port'], connection['token'])
        return {'data': response[path]}

    monkeypatch.setattr(native, 'get_local_api', local_api)

    def init(owner, directory, *, read_only=False):
        owner.directory = directory
        owner.service = ManagementService(directory / 'management.sqlite3', isolated_root=directory, read_only=read_only)

    reusable = True
    monkeypatch.setattr(native.DevLocalOwner, '__init__', init)
    monkeypatch.setattr(native.DevLocalOwner, '_current', lambda *_: employee)
    monkeypatch.setattr(native.DevLocalOwner, '_reusable', lambda *_: reusable)
    monkeypatch.setattr(native, 'WorkerService', lambda _: worker)

    requests = []

    def transport(_, plan):
        requests.append(plan)
        if mode == 'timeout':
            raise TimeoutError
        if mode == 'rights_lost':
            response['/v1/formal-leads?limit=2']['items'][0]['state'] = 'needs_recheck'
        payload = document(total=0) if mode == 'zero' else document(record())
        if mode == 'zero':
            payload['result']['fields'] = [{'type':'text'} for _ in range(4)]
        return 200, 'application/json', encode(payload)

    monkeypatch.setattr('verdantrock_leads.worker.sg_bca._get', transport)

    def run(action, operation=None, dialog=lambda *_: pytest.fail('unexpected review'), *, uen=None):
        return native.native_bca_lookup(tmp_path, connection, action, uen, dialog, operation=operation,
                                        accepted_local_lead=uen is None)

    assert run('status') == {'state': 'ready', 'requests': 1}
    candidate_fields = response['/v1/acra-candidates/' + candidate]['fields']
    candidate_fields['entity_type_description'] = 'Sole Proprietorship'
    with pytest.raises(ApiError, match='bca_accepted_lead_unavailable'):
        run('status')
    candidate_fields['entity_type_description'] = 'Local Company'
    assert run('lookup', uuid4(), lambda *_: 7) == {'state': 'cancelled'}
    assert run('receipt', uuid4()) == {'state': 'approval_missing'}
    assert requests == [] and worker.history() == []

    def lead_expires(*_):
        response['/v1/formal-leads?limit=2']['items'][0]['state'] = 'needs_recheck'
        return 6

    with pytest.raises(ApiError, match='bca_accepted_lead_unavailable'):
        run('lookup', uuid4(), lead_expires)
    assert requests == [] and worker.history() == []
    response['/v1/formal-leads?limit=2']['items'][0]['state'] = 'converted'

    def revoke(_, prompt, title, flags):
        nonlocal reusable
        assert UEN in prompt and LICENCE in prompt and flags == 0x124 and 'BCA' in title
        reusable = False
        return 6

    with pytest.raises(WorkerError, match='authorization_scope'):
        run('lookup', uuid4(), revoke)
    assert requests == [] and worker.history() == []

    reusable = True
    operation = uuid4()
    result = run('lookup', operation, lambda *_: 6)
    retained = {'matched':1, 'zero':0, 'timeout':None, 'rights_lost':None}[mode]
    assert result['state'] == {'timeout':'needs_reconciliation','rights_lost':'blocked'}.get(mode, 'completed')
    assert result['requests'] == len(requests) == 1
    assert result['records'] == (1 if mode == 'rights_lost' else retained)
    assert result['attribution']['licence'] == LICENCE and result['attribution']['date'] == '2026-12-06'
    assert result['attribution']['catalogue_through'] == '2026-01-12'
    assert result['retained_observations'] == retained
    assert result['descriptor_projection_verified'] is {'matched': True, 'zero': False}.get(mode)
    assert result['current_eligibility_attested'] is False
    assert UEN not in repr(result)
    assert run('lookup', operation) == run('receipt', operation) == result
    response['/v1/formal-leads?limit=2']['total'] = 2
    assert run('receipt', operation) == result
    response['/v1/formal-leads?limit=2']['total'] = 1
    with pytest.raises(WorkerError, match='authorization_scope'):
        run('receipt', operation, uen='203099999B')
    if mode == 'timeout':
        with pytest.raises(WorkerError, match='unsafe_resume'):
            run('lookup', uuid4())
    assert len(requests) == 1 and len(worker.history()) == 1
    principal = Principal(employee_id=employee['id'], role='admin', countries=['SG'])
    row = response['/v1/lead-fusion/' + enterprise]
    store = SimpleNamespace(detail=lambda identity:response['/v1/acra-candidates/'+identity], clock=worker.clock)
    history = lambda item=row, actor=principal: project_directory_history(
        management, lambda _: employee, actor, item, store)
    if retained is None:
        assert history() is None
    else:
        historical = history()
        assert historical['kind'] == 'historical_registration'
        assert historical['catalogue_through'] == '2026-01-12'
        assert historical['current_eligibility_attested'] is historical['business_activity_attested'] is False
        assert historical['observations'][0]['entries'] == (
            [dict(workhead='CR06', grade='Single Grade', expiry_date='2030-07-01')] if retained else [])
        assert UEN not in repr(historical)
        assert history(row | {'synthetic':True}) is None
        assert history(actor=Principal(employee_id=str(uuid4()), role='admin', countries=['SG'])) is None
        assert history(actor=Principal(employee_id=employee['id'], role='sales', countries=['SG'])) is None
        candidate_fields['uen'] = '203099999B'
        assert history() is None
        candidate_fields['uen'] = UEN
        response['/v1/acra-candidates/' + candidate]['review_expires_at'] = '2026-12-05T00:00:00+00:00'
        assert history() is None
    assert len(requests) == 1
    with management.connect() as con:
        assert con.execute('SELECT count(*) FROM objects WHERE kind=?', (DECISION_KIND,)).fetchone()[0] == 1
        evidence = management.list('sg_bca_directory_evidence', limit=10)['items']
        assert len(evidence) == int(retained is not None)
        if retained is not None:
            value = evidence[0]['value']
            assert value['enterprise_id'] == enterprise
            assert value['source']['catalogue_through'] == '2026-01-12'
            assert value['rows'] == ([dict(uen_no=UEN, workhead='CR06', grade='Single Grade',
                                           expiry_date='2030-07-01')] if retained else [])
            assert value['fingerprint']['usage_id'] and value['fingerprint']['body_sha256']
    with management.connect(True) as con:
        with pytest.raises(sqlite3.IntegrityError, match='immutable BCA decision'):
            con.execute('DELETE FROM objects WHERE kind=?', (DECISION_KIND,))
        if retained is not None:
            with pytest.raises(sqlite3.IntegrityError, match='immutable BCA evidence'):
                con.execute("UPDATE objects SET value='{}' WHERE kind='sg_bca_directory_evidence'")
