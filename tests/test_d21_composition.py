"""Reuse original synthetic seals and authority; never touch the D20 workspace."""
import sqlite3
import pytest
from verdantrock_leads.api.auth import ApiError
from test_d19_csv import publication, environment, seal


def test_csv_factory_initializes_original_metadata_and_reopens_without_grant(publication):
    from verdantrock_leads.worker.csv_composition import compose_csv
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    from verdantrock_leads.management.contracts import ApprovalDecision
    p = publication; row, approval = seal(p); root = p['e']['tmp']; database = root / 'leads.sqlite3'
    config = load_config('config'); config.app.database_url = 'sqlite:///' + database.as_posix(); migrate(config)
    args = dict(management=p['m'], worker_path=p['e']['service'].path, database=database,
        config_dir='config', capture_id=row['id'])
    built = compose_csv(**args, initialize=True)
    assert built['worker'].path == p['e']['service'].path and built['adapter'].source.synthetic
    assert not built['writes_authorized'] and not built['external_requests_enabled']
    with sqlite3.connect(database) as con:
        assert con.execute('SELECT mode FROM business_ingress_source_mode').fetchone()[0] == 'synthetic_test'
        before = con.execute('SELECT * FROM business_ingress_meta').fetchall()
        assert con.execute('SELECT count(*) FROM acra_candidates').fetchone()[0] == 0
    reopened = compose_csv(**args, initialize=True)
    assert reopened['adapter'].source.observation_id == built['adapter'].source.observation_id
    with sqlite3.connect(database) as con: assert con.execute('SELECT * FROM business_ingress_meta').fetchall() == before
    p['m'].decision(p['actors']['admin'], 'd21-revoke', approval['revision'], approval['id'],
        ApprovalDecision(action='revoke', reason='SYNTHETIC D21 revoke before composition'))
    with pytest.raises((ValueError, ApiError)): compose_csv(**args)


def test_real_source_is_closed_while_governance_is_not_activated(monkeypatch):
    from verdantrock_leads.worker import csv_composition
    class UnapprovedRealSource:
        synthetic = False
    monkeypatch.setattr(csv_composition, 'CsvReception', lambda *a, **kw: UnapprovedRealSource())
    with pytest.raises(ValueError, match='single_owner_governance_not_active'):
        csv_composition.compose_csv(management=None, worker_path=None, database=None,
            config_dir='config', capture_id='33333333-3333-4333-8333-333333333333')


def test_recovery_block_rejects_before_any_target_metadata_is_created(publication):
    from verdantrock_leads.worker.csv_composition import compose_csv
    from verdantrock_leads.config import load_config
    from verdantrock_leads.multi_source.service import migrate
    p = publication; row, _ = seal(p); database = p['e']['tmp'] / 'leads.sqlite3'
    config = load_config('config'); config.app.database_url = 'sqlite:///' + database.as_posix(); migrate(config)
    with p['m'].connect(True) as con:
        p['m']._insert(con, 'lifecycle_recovery', p['actors']['admin'].employee_id,
            {'reason': 'SYNTHETIC pending reconciliation'}, natural='synthetic-d21-recovery')
    with pytest.raises(ApiError, match='management_recovery_required'):
        compose_csv(management=p['m'], worker_path=p['e']['service'].path, database=database,
            config_dir='config', capture_id=row['id'], initialize=True)
    with sqlite3.connect(database) as con:
        assert not con.execute("SELECT 1 FROM sqlite_master WHERE name='business_ingress_meta'").fetchone()
