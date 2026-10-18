"""Synthetic HTTP + temporary original ledger; never a real investigation."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from uuid import uuid4

import pytest
import requests

from test_m1_3_1_transport import Response, Sender
from test_m1_3_2_metadata import fixture, discover


def module():
    from verdantrock_leads.multi_source.overture_controlled import supplemental
    return supplemental


def setup(tmp_path):
    m = module()
    parent, wire, _, _ = fixture(tmp_path)
    discover(parent, wire)  # exactly five historical Overture attempts
    before = parent.parameters(), parent.snapshot()
    now = datetime.now(timezone.utc)
    approval = m.SupplementalApproval(
        authorization_id='m1_3_2_supplemental_' + str(uuid4()), actor='Synthetic investigator',
        reference='SYNTHETIC LOCAL APPROVAL, NOT REAL', approved_at=now-timedelta(seconds=1),
        expires_at=now+timedelta(minutes=30), scope_hash=m.SupplementalCampaign.scope_hash(),
        parent_authorization_id=parent.approval.authorization_id,
        parent_execution_id=parent.parameters()['execution_id'],
        allow_canonical_audit_writes=True, approve_http_entity_body_metric=True,
        daily_http_limit=24, approve_daily_http_limit_override=True, synthetic=True)
    child = m.SupplementalCampaign.prepare(parent.ledger.path, approval)
    child.checkpoint('prepared', output_directory=str(tmp_path/'output'))
    (tmp_path/'output').mkdir()
    return m, parent, child, before


def stac(parent, **changes):
    value = dict(type='Catalog', stac_version='1.1.0', id='root', latest=parent.snapshot()['state']['release'],
                 links=[dict(rel='child', href='./actual-child/catalog.json', id='actual-child')])
    value.update(changes)
    return json.dumps(value).encode()


def test_success_preserves_raw_evidence_original_run_and_single_authority(tmp_path):
    m, parent, child, before = setup(tmp_path)
    body = stac(parent)
    sender = Sender(Response(body, headers={'ETag':'"catalog-123"'}), Response(b'Apache license'),
                    Response(b'Foursquare notice', headers={'Last-Modified':'Wed, 14 Oct 2026 00:00:00 GMT'}))
    result = m.execute(child, sender=sender)
    assert result['status'] == 'completed_pending_review'
    assert result['requests'] == 3 and len(sender.calls) == 3
    assert child.caps.max_bytes == 786432 and child.caps.max_response_bytes == 262144
    assert parent.parameters() == before[0] and parent.snapshot() == before[1]
    assert (tmp_path/'output/stac.raw.json').read_bytes() == body
    report = m.verify(child)
    assert report['ledger_consistent'] and report['evidence_complete']
    assert report['parent_unchanged'] and report['needs_reconciliation'] is False
    assert report['stac']['links'][0]['href'] == './actual-child/catalog.json'
    assert report['technical_admission_issued'] is False and report['business_rights_grant_issued'] is False
    assert report['response_evidence'][0]['etag'] == '"catalog-123"'
    assert report['response_evidence'][1]['etag'] is None
    assert report['response_evidence'][2]['last_modified'] == 'Wed, 14 Oct 2026 00:00:00 GMT'
    with child.ledger.connect() as con:
        assert con.execute('SELECT count(*) FROM provider_usage WHERE provider="overture"').fetchone()[0] == 8


@pytest.mark.parametrize('url', [
    'https://stac.overturemaps.org/catalog.json?anything=1',
    'https://www.apache.org/licenses/LICENSE-2.0/',
    'https://opensource.foursquare.com/places-notice-txt/#x',
    'http://stac.overturemaps.org/catalog.json',
    'https://evil.invalid/catalog.json',
    'https://overturemaps-us-west-2.s3.amazonaws.com/file.parquet',
])
def test_exact_urls_reject_before_reservation(tmp_path, url):
    m, parent, child, _ = setup(tmp_path); child.claim('prepared'); sender = Sender()
    http = m.SupplementalHTTP(child, sender=sender)
    with pytest.raises(Exception, match='url_denied'): http.get('supplemental_stac', url)
    assert child.snapshot()['requests'] == 0 and not sender.calls


def test_each_url_once_and_reservation_precedes_sender(tmp_path):
    m, parent, child, _ = setup(tmp_path); child.claim('prepared')
    class BeforeSend(Sender):
        def request(self, *args, **kwargs):
            assert child.snapshot()['requests'] == 1
            assert child.snapshot()['state']['pending']
            return super().request(*args, **kwargs)
    sender = BeforeSend(Response(stac(parent)))
    http = m.SupplementalHTTP(child, sender=sender)
    http.get('supplemental_stac', m.URLS[0])
    with pytest.raises(Exception, match='request_limit'): http.get('supplemental_stac', m.URLS[0])
    assert len(sender.calls) == 1


def test_global_daily_limit_includes_parent_five(tmp_path):
    m, parent, child, _ = setup(tmp_path)
    with child.ledger.connect() as con:
        now = datetime.now(timezone.utc).isoformat()
        for i in range(19):
            con.execute('INSERT INTO provider_usage(provider,run_id,created_at,operation,sku,cost_microusd,status) VALUES (?,?,?,?,?,?,?)',
                        ('overture','other-history',now,'historical','fixture',0,'ok'))
    sender = Sender(Response(stac(parent)))
    with pytest.raises(Exception, match='daily_quota'): m.execute(child, sender=sender)
    assert not sender.calls and child.snapshot()['requests'] == 0


@pytest.mark.parametrize('response', [Response(b'x', 302), Response(b'x', 403), Response(b'x', 429),
                                      Response(b'x'*262145), Response(headers={'Content-Encoding':'gzip'})])
def test_http_or_resource_error_stops_entire_batch_without_retry(tmp_path, response):
    m, parent, child, _ = setup(tmp_path); sender = Sender(response, Response(), Response())
    with pytest.raises(Exception): m.execute(child, sender=sender)
    assert len(sender.calls) == 1 and child.snapshot()['requests'] == 1
    assert sender.calls[0][0] == 'GET'
    assert sender.calls[0][2]['verify'] is True and sender.calls[0][2]['allow_redirects'] is False
    with pytest.raises(Exception): m.execute(child, sender=sender)
    assert len(sender.calls) == 1


@pytest.mark.parametrize('error', [requests.ConnectTimeout('SECRET'), requests.ReadTimeout('SECRET'),
                                    requests.ConnectionError('SECRET proxy credentials')])
def test_uncertain_request_keeps_hold_and_reconciliation(tmp_path, error):
    m, parent, child, _ = setup(tmp_path); sender = Sender(error)
    with pytest.raises(Exception, match='needs_reconciliation'): m.execute(child, sender=sender)
    result = m.verify(child)
    assert result['needs_reconciliation'] and result['byte_charge'] == 262144
    assert 'SECRET' not in json.dumps(result)
    with pytest.raises(Exception): m.execute(child, sender=sender)
    assert len(sender.calls) == 1


def test_total_entity_cap_and_fourth_request_cannot_be_bypassed(tmp_path):
    m, parent, child, _ = setup(tmp_path); child.claim('prepared')
    sender = Sender(*[Response(b'x'*262144) for _ in range(3)])
    http = m.SupplementalHTTP(child, sender=sender)
    for operation, url in zip(m.OPERATIONS, m.URLS): http.get(operation, url)
    assert child.snapshot()['state']['bytes_received'] == child.snapshot()['state']['byte_charge'] == 786432
    with pytest.raises(Exception, match='request_limit'): http.get(m.OPERATIONS[0], m.URLS[0])
    assert len(sender.calls) == 3


def test_expired_extended_and_memory_tampered_approvals_refused(tmp_path):
    m, parent, child, _ = setup(tmp_path)
    approval = child.approval
    with pytest.raises(Exception): m.SupplementalCampaign.check_approval(approval.model_copy(update={'expires_at':datetime.now(timezone.utc)-timedelta(seconds=1)}))
    extended = approval.model_copy(update={'expires_at':parent.approval.expires_at+timedelta(seconds=1)})
    with pytest.raises(Exception): m.SupplementalCampaign.prepare(parent.ledger.path, extended)
    child.approval = approval.model_copy(update={'actor':'changed'})
    sender = Sender(Response(stac(parent)))
    with pytest.raises(Exception): m.execute(child, sender=sender)
    assert not sender.calls


def test_duplicate_registration_concurrent_execute_and_parent_change_refused(tmp_path):
    m, parent, child, _ = setup(tmp_path)
    with pytest.raises(Exception, match='campaign_exists'):
        m.SupplementalCampaign.prepare(parent.ledger.path, child.approval.model_copy(update={'authorization_id':'m1_3_2_supplemental_'+str(uuid4())}))
    other = m.SupplementalCampaign(child.ledger.path); child.claim('prepared')
    with pytest.raises(Exception, match='execution_claimed'): other.claim('prepared')
    parent.checkpoint('blocked', last_error='fixture')
    sender = Sender(Response())
    with pytest.raises(Exception): m.SupplementalHTTP(child, sender=sender).get(m.OPERATIONS[0], m.URLS[0])
    assert not sender.calls


def test_stac_global_extent_and_link_never_select_first_asset(tmp_path):
    m, parent, child, _ = setup(tmp_path)
    assets = parent.snapshot()['state']['discovered_assets']
    body = stac(parent, bbox=[-180,-90,180,90], assets={'data':{'href':assets[0]['url']}})
    result = m.parse_stac(body, parent.snapshot()['state'], m.URLS[0])
    assert result['asset_reference_count'] == 1
    assert result['single_asset_selected'] is False
    assert result['asset_references'][0]['file_spatial_mapping_confirmed'] is False


def test_interruption_after_receive_before_save_cannot_resend(tmp_path, monkeypatch):
    m, parent, child, _ = setup(tmp_path)
    def crash(*args, **kwargs): raise OSError('PRIVATE filesystem error')
    monkeypatch.setattr(m, 'save_evidence', crash)
    sender = Sender(Response(stac(parent)))
    with pytest.raises(Exception): m.execute(child, sender=sender)
    result = m.verify(child)
    assert result['needs_reconciliation'] and result['requests'] == 1
    with pytest.raises(Exception): m.execute(child, sender=sender)
    assert len(sender.calls) == 1


def test_real_gate_and_other_methods_ranges_are_not_available(tmp_path):
    m, parent, child, _ = setup(tmp_path)
    child.claim('prepared'); sender = Sender()
    with pytest.raises(Exception): m.SupplementalHTTP(child, sender=sender).get(m.OPERATIONS[0], m.URLS[0], byte_range=(0,3))
    with pytest.raises(Exception): m.SupplementalCampaign.check_approval(child.approval.model_copy(update={'synthetic':False}))
    assert not sender.calls and child.snapshot()['requests'] == 0


@pytest.mark.parametrize('target', ['raw_and_sidecar', 'analysis'])
def test_evidence_cannot_be_changed_together_with_untrusted_sidecar(tmp_path, target):
    from hashlib import sha256
    m, parent, child, _ = setup(tmp_path)
    m.execute(child, sender=Sender(Response(stac(parent)), Response(b'Apache'), Response(b'NOTICE')))
    folder = tmp_path/'output'
    if target == 'raw_and_sidecar':
        (folder/'apache.raw.txt').write_bytes(b'forged')
        meta = json.loads((folder/'evidence_1.json').read_text())
        meta.update(bytes=6, sha256=sha256(b'forged').hexdigest())
        (folder/'evidence_1.json').write_text(json.dumps(meta))
    else:
        analysis = json.loads((folder/'stac_analysis.json').read_text())
        analysis['single_asset_selected'] = True
        (folder/'stac_analysis.json').write_text(json.dumps(analysis))
    result = m.verify(child)
    assert not result['evidence_complete'] and result['needs_reconciliation']


def test_simultaneous_executors_cannot_double_send(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    m, parent, child, before = setup(tmp_path)
    other = m.SupplementalCampaign(child.ledger.path)
    sender = Sender(Response(stac(parent)), Response(b'Apache'), Response(b'NOTICE'))
    def run(c):
        try: return m.execute(c, sender=sender)['status']
        except Exception: return 'blocked'
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, [child, other]))
    assert sorted(results) == ['blocked', 'completed_pending_review']
    assert len(sender.calls) == 3 and child.snapshot()['requests'] == 3
    assert parent.parameters() == before[0] and parent.snapshot() == before[1]


def test_unknown_http_status_is_durable_safe_and_never_retried(tmp_path):
    m, parent, child, _ = setup(tmp_path)
    sender = Sender(Response(b'private body', status=None))
    with pytest.raises(Exception, match='needs_reconciliation'): m.execute(child, sender=sender)
    result = m.verify(child)
    assert result['needs_reconciliation'] and result['requests'] == 1
    assert result['network_diagnostic'] is not None
    assert 'private body' not in json.dumps(result)
    with pytest.raises(Exception): m.execute(child, sender=sender)
    assert len(sender.calls) == 1


def test_invalid_stac_is_known_protocol_failure_with_original_evidence(tmp_path):
    m, parent, child, _ = setup(tmp_path)
    sender = Sender(Response(b'not JSON'), Response(), Response())
    with pytest.raises(Exception, match='response_format'): m.execute(child, sender=sender)
    result = m.verify(child)
    assert result['status'] == 'blocked' and result['evidence_complete']
    assert result['needs_reconciliation'] is False and result['requests'] == 1
    assert len(sender.calls) == 1


def test_registration_backups_three_isolated_databases_and_full_history(tmp_path, monkeypatch):
    import sqlite3
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.overture_controlled import trial
    from test_m1_3_1_trial import TrialSender
    from test_m1_3_1_parquet import parquet_bytes
    m = module(); root = tmp_path/'isolated_company'; (root/'data/diagnostics').mkdir(parents=True)
    authority = root/'data/leads.sqlite3'; ledger = UsageLedger(authority)
    with ledger.connect() as con:
        con.execute('CREATE TABLE provider_runs (id TEXT PRIMARY KEY,provider TEXT,started_at TEXT,ended_at TEXT,status TEXT,parameters_json TEXT,statistics_json TEXT,error_code TEXT)')
    for name in m.DATABASES:
        with sqlite3.connect(root/'data'/name) as con:
            con.execute('CREATE TABLE alembic_version (version_num TEXT)')
            con.execute("INSERT INTO alembic_version VALUES ('isolated_fixture')")
            con.execute('CREATE TABLE historical_business (id INTEGER PRIMARY KEY, value TEXT)')
            con.execute("INSERT INTO historical_business VALUES (1, 'SYNTHETIC PRESERVED')")
    _, parent_template, template, _ = setup(tmp_path)
    parent = m.MetadataCampaign.prepare(authority, parent_template.approval)
    parent_folder = root/'data/diagnostics/parent'; parent_folder.mkdir()
    parent.checkpoint('prepared', output_directory=str(parent_folder))
    discover(parent, TrialSender(parquet_bytes()))
    approval = template.approval.model_copy(update={
        'parent_authorization_id':parent.approval.authorization_id,
        'parent_execution_id':parent.parameters()['execution_id']})
    monkeypatch.setattr(trial, 'ROOT', root)
    folder = root/'data/diagnostics/investigation'
    result = m.register(folder, approval, authority=authority)
    assert result['requests'] == 0
    assert len(list(folder.glob('backup_*.sqlite3'))) == 3
    assert not list(folder.glob('isolated_*.sqlite3'))
    child = m.SupplementalCampaign(authority)
    result = m.execute(child, sender=Sender(Response(stac(parent)), Response(b'Apache'), Response(b'NOTICE')))
    assert result['historical_rows_unchanged'] and result['parent_unchanged']
    assert all(x['integrity'] == 'ok' and x['foreign_key_errors'] == 0 for x in result['databases'].values())
    assert result['source_databases_unchanged'] and result['actual_external_http_attempts'] == 0


def test_read_only_verify_after_expiry_still_distinguishes_history_changes(tmp_path, monkeypatch):
    m, parent, child, _ = setup(tmp_path)
    m.execute(child, sender=Sender(Response(stac(parent)), Response(b'Apache'), Response(b'NOTICE')))
    def expired(*args): raise m.TrialError('approval_expired')
    monkeypatch.setattr(m.MetadataCampaign, 'check_approval', expired)
    result = m.verify(child)
    assert result['parent_unchanged'] and not result['needs_reconciliation']
    parent.checkpoint('blocked', last_error='SYNTHETIC HISTORY CHANGE')
    result = m.verify(child)
    assert not result['parent_unchanged'] and result['needs_reconciliation']
