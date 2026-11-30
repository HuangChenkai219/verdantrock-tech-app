"""Directed P lookup with a real isolated Worker and an inert wire boundary."""
from datetime import timedelta
from hashlib import sha256
import json
from uuid import uuid4

import pytest

from test_acra_c_metadata import response_data
from test_acra_c_observed_live_bridge import bridge
from test_acra_identity_query import p_query, response
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.worker import acra_identity_lookup as worker
from verdantrock_leads.worker.acra_quota import require_source_available
from verdantrock_leads.worker.collection_live import append_policy, approve_collection_rights, collection_terms
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.runtime import Worker


@pytest.mark.parametrize('case', ['match', 'cooldown', 'unknown', 'revoked', 'rejected'])
def test_p_identity_send_settles_shared_ledger_and_never_resends(bridge, monkeypatch, case):
    service, _, _, registry, _, existing, _, _, _ = bridge
    query = p_query()
    scope = query.scope
    actor = Principal(employee_id=existing.employee, role='admin', countries=['SG'])
    verify = lambda con: registry.management.get(actor.employee_id, con=con)
    decision = approve_collection_rights(registry, actor, str(uuid4()), collection_terms(), [scope.dataset],
        verify_owner=verify, standing_scope=True, queries_by_dataset={scope.dataset.dataset_id: [scope.industry]})
    append_policy(registry, actor, str(uuid4()), verify_owner=verify)
    approval = dict(operation_id=str(uuid4()), owner_id=actor.employee_id, binding=registry.binding,
        scope_sha256=fingerprint(scope.model_dump(mode='json')), rights_revision=decision['revisions'][0]['revision_id'],
        issued_at=service.clock().isoformat(), valid_until=(service.clock() + timedelta(minutes=10)).isoformat())
    active = [True]

    def verify_approval(value):
        if not active[0] or value != approval:
            raise WorkerError('authorization_revoked')

    metadata = response_data()
    metadata['data'].update(datasetId=scope.dataset.dataset_id, name=scope.dataset.name)
    for item in metadata['data']['columnMetadata']['metaMapping'].values():
        item['dataType'] = 'Text (UEN)' if item['name'] == 'uen' else 'Text'
    wire = []

    def get(context, url, *, parameters=None):
        wire.append((url, parameters))
        if len(wire) == 1:
            if case == 'revoked':
                active[0] = False
            return 200, {'Content-Type':'application/json'}, json.dumps(metadata).encode(), 'complete'
        if case == 'unknown':
            raise worker.TransportUnknown()
        if case == 'cooldown':
            return 429, {'Retry-After':'75'}, b'', 'complete'
        if case == 'rejected':
            return 200, {'Content-Type':'application/json'}, b'{"success":false,"error":{"__type":"Validation Error","message":"invalid fields","example":"PRIVATE"}}', 'complete'
        return 200, {'Content-Type':'application/json'}, response(query), 'complete'

    original_structure = worker.response_structure

    def structure_after_fingerprint(raw):
        with service.store.connect() as con:
            usage = con.execute('SELECT max(id) FROM provider_usage WHERE run_id=?',(execution,)).fetchone()[0]
            received = worker.response_checkpoint(con, execution, usage, 'received')
            assert received['body_sha256'] == sha256(raw).hexdigest()
            assert received['body_bytes'] == len(raw)
            assert received['contract_version'] == 'source_response_fingerprint.v1'
            assert received['format'] == 'json' and received['content_type'] == 'application/json'
            assert received['execution_id'] == execution and received['usage_id'] == usage
            assert worker.response_checkpoint(con, execution, usage, 'structure') is None
        return original_structure(raw)

    original_validate = worker.DatastoreIdentityQuery.validate_projection

    def validate_after_structure(query, raw, **kwargs):
        with service.store.connect() as con:
            usage = con.execute('SELECT max(id) FROM provider_usage WHERE run_id=?',(execution,)).fetchone()[0]
            assert worker.response_checkpoint(con, execution, usage, 'structure') == original_structure(raw)
        return original_validate(query, raw, **kwargs)

    admitted = []

    def accept(context, lookup_scope, revision_registry, *, rows, evidence):
        worker.verify_identity_proof(context, evidence)
        assert lookup_scope == scope and revision_registry == registry
        assert evidence['candidate_projection_sha256'] == fingerprint(rows)
        assert evidence['metadata_usage_id'] != evidence['datastore_usage_id']
        admitted.extend(rows)
        return {'committed':True, 'candidate_count':len(rows)}

    monkeypatch.setattr(worker, '_get', get)
    monkeypatch.setattr(worker, 'response_structure', structure_after_fingerprint)
    monkeypatch.setattr(worker.DatastoreIdentityQuery, 'validate_projection', validate_after_structure)
    execution = worker.stage_identity(service, scope, registry, load_acra('config'), approval, verify_approval, accept)
    assert execution == worker.identity_execution_id(service.authority_id, approval['operation_id'])
    with pytest.raises(WorkerError, match='real_network_disabled'):
        Worker(service).run_once()
    assert Worker(service).run_once(execution_id=execution)
    assert not Worker(service).run_once(execution_id=execution)
    if case != 'revoked':
        with pytest.raises(WorkerError, match='unsafe_resume'):
            worker.stage_identity(service, scope, registry, load_acra('config'), approval, verify_approval, accept)
    assert wire[0][0].endswith(scope.dataset.dataset_id + '/metadata')
    status = service.run(execution)
    if case == 'match':
        assert status['status'] == 'completed' and status['receipt']['synthetic'] is False
        assert len(admitted) == 1 and admitted[0]['uen'] == '202612345A'
        assert wire[1][0] == 'https://data.gov.sg/api/action/datastore_search'
        assert json.loads(wire[1][1]['filters'])['uen'] == '202612345A'
    else:
        assert not admitted
        assert status['status'] == ('failed' if case in {'cooldown','rejected'} else 'needs_reconciliation')
    with service.store.connect() as con:
        usage = con.execute('SELECT operation,status FROM provider_usage ORDER BY id').fetchall()
        assert [tuple(row) for row in usage] == {
            'match':[('acra_metadata','ok'),('acra_datastore_identity','ok')],
            'cooldown':[('acra_metadata','ok'),('acra_datastore_identity','http_error')],
            'unknown':[('acra_metadata','ok'),('acra_datastore_identity','UNKNOWN')],
            'revoked':[('acra_metadata','reserved')],
            'rejected':[('acra_metadata','ok'),('acra_datastore_identity','format_error')],
        }[case]
        if case == 'rejected':
            assert status['error_code'] == 'datastore_rejected'
            raw = con.execute('SELECT result_json FROM worker_provider_runs WHERE run_id=?',(execution,)).fetchone()[0]
            assert 'PRIVATE' not in raw
            assert json.loads(raw)['provider_diagnostics']['reason'] == 'invalid_fields'
            assert json.loads(raw)['response_rejection']['code'] == 'datastore_rejected'
            saved = con.execute("SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key LIKE 'identity-response:%'",(execution,)).fetchall()
            assert len(saved) == 4 and all('PRIVATE' not in row[0] for row in saved)
        if case == 'cooldown':
            with pytest.raises(WorkerError, match='rate_limit_busy'):
                require_source_available(con, service.clock())
