"""D26.6.1 audit helpers: synthetic test databases, no transport or Owner."""
import importlib.util
import sqlite3
from pathlib import Path

import pytest


@pytest.fixture
def audit(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError('D26.6.1 tests must never connect to a network')
    monkeypatch.setattr('socket.socket.connect', denied)
    path = Path(__file__).parents[1] / 'scripts/d2661_migration_audit.py'
    spec = importlib.util.spec_from_file_location('d2661_audit', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def material(tmp_path):
    from verdantrock_leads.worker.store import Store
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.config import Limits
    from verdantrock_leads.management.service import ManagementService
    source = tmp_path / 'source'
    source.mkdir()
    worker = Store.create(source / 'worker.sqlite3')
    UsageLedger(worker.path, initialize=False).reserve('fixture', 'synthetic-unit-run',
        'fixture_request', 'offline_simulation', 0,
        Limits(max_requests_per_run=3, max_requests_per_day=3, monthly_budget_usd=0))
    management = ManagementService.create(source / 'management.sqlite3', isolated_root=source)
    lab = tmp_path / 'd2661-lab'
    lab.mkdir()
    return worker.path, management.path, lab


def test_readonly_backup_preserves_history_and_is_independent(audit, material):
    source, _, lab = material
    before = audit.snapshot(source)
    target = lab / 'original.sqlite3'
    receipt = audit.backup_database(source, target, lab)
    assert receipt['source_open_mode'] == 'ro' and receipt['query_only'] == 1
    assert not source.samefile(target)
    assert audit.snapshot(target)['logical_sha256'] == before['logical_sha256']
    with sqlite3.connect(target) as con:
        con.execute('CREATE TABLE synthetic_copy_only(id INTEGER PRIMARY KEY)')
    assert audit.snapshot(source) == before


def test_source_connection_rejects_writes(audit, material):
    source, _, _ = material
    before = audit.snapshot(source)
    with audit.read_only(source) as con:
        with pytest.raises(sqlite3.OperationalError):
            con.execute("DELETE FROM provider_usage")
    assert audit.snapshot(source) == before


def test_backup_refuses_overwrite_and_paths_outside_lab(audit, material):
    source, _, lab = material
    with pytest.raises(ValueError):
        audit.backup_database(source, source, lab)
    occupied = lab / 'occupied.sqlite3'
    occupied.write_bytes(b'synthetic sentinel')
    with pytest.raises(ValueError):
        audit.backup_database(source, occupied, lab)
    with pytest.raises(ValueError):
        audit.backup_database(source, lab.parent / 'outside.sqlite3', lab)
    assert occupied.read_bytes() == b'synthetic sentinel'


def test_original_ddl_drill_is_additive_and_idempotent(audit, material):
    source, _, lab = material
    target = lab / 'drill.sqlite3'
    audit.backup_database(source, target, lab)
    before = audit.snapshot(target)
    first = audit.structure_drill(target, lab)
    middle = audit.snapshot(target)
    second = audit.structure_drill(target, lab)
    after = audit.snapshot(target)
    assert first['kind'] == second['kind'] == 'STRUCTURE_DRILL'
    assert first['created'] == 12 and second['created'] == 0
    assert second['verified_existing'] == 12 and middle == after
    assert audit.original_tables_equal(before, after)
    assert after['checks'] == {'quick_check': ['ok'], 'foreign_key_check': []}


def test_conflicting_definition_is_rejected_without_partial_migration(audit, material):
    source, _, lab = material
    target = lab / 'conflict.sqlite3'
    audit.backup_database(source, target, lab)
    with sqlite3.connect(target) as con:
        con.execute('CREATE TABLE usage_budget_prices(wrong INTEGER)')
    before = audit.snapshot(target)
    with pytest.raises(ValueError, match='structure_definition_mismatch'):
        audit.structure_drill(target, lab)
    assert audit.snapshot(target) == before


def test_original_services_reject_copied_identity(audit, material):
    worker, management, lab = material
    wc, mc = lab / 'worker.sqlite3', lab / 'management.sqlite3'
    audit.backup_database(worker, wc, lab)
    audit.backup_database(management, mc, lab)
    before = [audit.snapshot(p) for p in (wc, mc)]
    result = audit.probe_identity(wc, mc, lab)
    assert result == {'worker': 'authority_path_mismatch',
                      'management': 'management_identity_mismatch'}
    assert [audit.snapshot(p) for p in (wc, mc)] == before


def test_network_guard_preserves_first_attempt(audit, tmp_path):
    original = tmp_path / 'network-guard.json'
    original.write_bytes(b'{"attempted_events":[{"blocked":true}]}')
    before = original.read_bytes()
    saved = audit.save_network_guard(tmp_path, [])
    assert saved != original and saved.exists()
    assert original.read_bytes() == before
    assert '"attempted_events": []' in saved.read_text(encoding='utf-8')
