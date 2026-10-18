"""One-GET investigation: mock wire, temporary authority, no new official data."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
from uuid import uuid4

import pytest
import requests

from test_m1_3_1_transport import Sender, Response
from test_m1_3_2_metadata import fixture, discover
from verdantrock_leads.multi_source.overture_controlled import supplemental as base

ROOT = Path(__file__).resolve().parents[1]
RELEASE = '2026-09-23.1'
URL = 'https://stac.overturemaps.org/2026-09-23.1/catalog.json'


def module():
    from verdantrock_leads.multi_source.overture_controlled import release_discovery
    return release_discovery


def setup(tmp_path, *, authority=None, create_child=True):
    m = module()
    parent, wire, _, _ = fixture(tmp_path)
    if authority is not None:
        parent = base.MetadataCampaign.prepare(authority, parent.approval)
        folder = tmp_path/'parent'; folder.mkdir()
        parent.checkpoint('prepared', output_directory=str(folder))
    discover(parent, wire)
    # Synthetic object metadata only. No real Parquet is read or written.
    assets = [dict(url=f'https://overturemaps-us-west-2.s3.amazonaws.com/release/{RELEASE}/theme=places/type=place/synthetic-{i}.parquet',
                   size=1000+i, etag=f'"synthetic-{i}"') for i in range(16)]
    parent.checkpoint('waiting_metadata_admission', release=RELEASE, discovered_assets=assets)
    now = datetime.now(timezone.utc)
    common = dict(actor='Synthetic investigator', reference='SYNTHETIC APPROVAL ONLY',
                  approved_at=now-timedelta(seconds=1), expires_at=now+timedelta(minutes=30),
                  parent_authorization_id=parent.approval.authorization_id,
                  parent_execution_id=parent.parameters()['execution_id'], allow_canonical_audit_writes=True,
                  approve_http_entity_body_metric=True, daily_http_limit=24,
                  approve_daily_http_limit_override=True, synthetic=True)
    source_approval = base.SupplementalApproval(authorization_id='m1_3_2_supplemental_'+str(uuid4()),
        scope_hash=base.SupplementalCampaign.scope_hash(), **common)
    source = base.SupplementalCampaign.prepare(parent.ledger.path, source_approval)
    folder=tmp_path/'source'; folder.mkdir(); source.checkpoint('prepared', output_directory=str(folder))
    real_public_docs=ROOT/'data/diagnostics/m1_3_2_supplemental_live_approved'
    # Existing approved public technical documents reused as immutable fixtures.
    base.execute(source, sender=Sender(*(Response((real_public_docs/n).read_bytes()) for n in base.FILENAMES)))
    approval = m.ReleaseApproval(authorization_id='m1_3_2_1_'+str(uuid4()),
        scope_hash=m.ReleaseCampaign.scope_hash(), technical_use_approved=True,
        technical_review_reference='SYNTHETIC LIMITED CATALOG REVIEW', cost_confirmed_zero=True, **common)
    if not create_child:
        return m,parent,source,approval
    child=m.ReleaseCampaign.prepare(parent.ledger.path, approval)
    out=tmp_path/'release';out.mkdir();child.checkpoint('prepared',output_directory=str(out))
    return m,parent,source,child


def body(**changes):
    value=dict(type='Catalog', stac_version='1.1.0', id=RELEASE,
               links=[dict(rel='child',href='./places/catalog.json',type='application/json',title='Places')])
    value.update(changes)
    return json.dumps(value).encode()


def test_success_one_get_complete_evidence_and_no_follow_or_asset_selection(tmp_path):
    m,parent,source,child=setup(tmp_path); old=parent.snapshot(),source.snapshot()
    sender=Sender(Response(body(),headers={'ETag':'"release-proof"'}))
    result=m.execute(child,sender=sender)
    assert result['requests']==len(sender.calls)==1 and result['status']=='completed_pending_review'
    assert sender.calls[0][0:2]==('GET',URL)
    assert sender.calls[0][2]['verify'] and sender.calls[0][2]['allow_redirects'] is False
    assert result['stac']['node_type']=='Catalog' and result['stac']['release_identity']=='explicit'
    assert len(result['stac']['places_entries'])==1 and result['stac']['single_asset_selected'] is False
    assert result['technical_admission_issued'] is result['business_rights_grant_issued'] is False
    assert result['evidence_complete'] and result['ledger_consistent'] and not result['needs_reconciliation']
    assert old==(parent.snapshot(),source.snapshot())
    with child.ledger.connect() as con:
        assert con.execute("SELECT count(*) FROM provider_usage WHERE provider='overture'").fetchone()[0]==9
    with pytest.raises(Exception):m.execute(child,sender=sender)
    assert len(sender.calls)==1


@pytest.mark.parametrize('url',[URL+'?x=1',URL+'/',URL.replace('.1/','.0/'),
                              'https://stac.overturemaps.org/catalog.json',
                              'https://overturemaps-us-west-2.s3.amazonaws.com/registry/file.parquet'])
def test_exact_url_only_before_reservation(tmp_path,url):
    m,_,_,child=setup(tmp_path);child.claim('prepared');sender=Sender()
    with pytest.raises(Exception,match='url_denied'):base.SupplementalHTTP(child,sender=sender).get('release_catalog',url)
    assert not sender.calls and child.snapshot()['requests']==0


@pytest.mark.parametrize('response,code',[(Response(status=302),'http_error'),(Response(status=403),'http_error'),
    (Response(b'x'*262145),'byte_limit'),(Response(b'not json'),'response_format'),
    (Response(body(id='2026-09-23.0')),'source_version_changed'),
    (requests.ReadTimeout('SECRET proxy credential'),'needs_reconciliation')])
def test_failures_stop_without_second_request(tmp_path,response,code):
    m,_,_,child=setup(tmp_path);sender=Sender(response,Response(body()))
    with pytest.raises(Exception,match=code):m.execute(child,sender=sender)
    assert len(sender.calls)==child.snapshot()['requests']==1
    result=m.verify(child);assert 'SECRET' not in json.dumps(result)
    with pytest.raises(Exception):m.execute(child,sender=sender)
    assert len(sender.calls)==1


def test_shared_day_twenty_four_and_reservation_before_send(tmp_path):
    m,_,_,child=setup(tmp_path)
    class Inspect(Sender):
        def request(self,*args,**kwargs):
            assert child.snapshot()['requests']==1 and child.snapshot()['state']['pending']
            return super().request(*args,**kwargs)
    sender=Inspect(Response(body()));m.execute(child,sender=sender)
    with child.ledger.connect() as con:
        for i in range(15):
            con.execute('INSERT INTO provider_usage(provider,run_id,created_at,operation,sku,cost_microusd,status) VALUES (?,?,?,?,?,?,?)',
                ('overture','fixture_history',datetime.now(timezone.utc).isoformat(),'fixture','fixture',0,'ok'))
    # The same immutable run cannot be reset even though a new ID is proposed.
    with pytest.raises(Exception,match='campaign_exists'):
        m.ReleaseCampaign.prepare(child.ledger.path,child.approval.model_copy(update={'authorization_id':'m1_3_2_1_'+str(uuid4())}))


def test_daily_budget_stops_before_any_send(tmp_path):
    m,_,_,child=setup(tmp_path)
    with child.ledger.connect() as con:
        for i in range(16):
            con.execute('INSERT INTO provider_usage(provider,run_id,created_at,operation,sku,cost_microusd,status) VALUES (?,?,?,?,?,?,?)',
                ('overture','fixture_history',datetime.now(timezone.utc).isoformat(),'fixture','fixture',0,'ok'))
    sender=Sender(Response(body()))
    with pytest.raises(Exception,match='daily_quota'):m.execute(child,sender=sender)
    assert not sender.calls and child.snapshot()['requests']==0


def test_expiry_cost_and_license_approval_are_required(tmp_path):
    m,parent,_,child=setup(tmp_path)
    for changes in [{'technical_use_approved':False},{'cost_confirmed_zero':False},
                    {'expires_at':datetime.now(timezone.utc)-timedelta(seconds=1)}]:
        with pytest.raises(Exception):m.ReleaseCampaign.check_approval(child.approval.model_copy(update=changes))
    with pytest.raises(Exception):m.ReleaseCampaign.prepare(child.ledger.path,
        child.approval.model_copy(update={'expires_at':parent.approval.expires_at+timedelta(seconds=1)}))


def test_interruption_and_new_process_verify_cannot_resend(tmp_path,monkeypatch):
    m,_,_,child=setup(tmp_path)
    def crash(*args,**kwargs):raise OSError('PRIVATE')
    monkeypatch.setattr(base,'save_evidence',crash)
    sender=Sender(Response(body()))
    with pytest.raises(Exception):m.execute(child,sender=sender)
    reopened=m.ReleaseCampaign(child.ledger.path)
    assert m.verify(reopened)['needs_reconciliation']
    with pytest.raises(Exception):m.execute(reopened,sender=sender)
    assert len(sender.calls)==1


def test_all_assets_links_and_spatial_claims_are_recorded_without_promotion(tmp_path):
    m,parent,_,child=setup(tmp_path);known=parent.snapshot()['state']['discovered_assets'][0]
    raw=body(bbox=[-180,-90,180,90],assets={
        'known':{'href':known['url'],'file:size':known['size'],'etag':known['etag']},
        'other':{'href':'./not-approved.parquet','roles':['data']}})
    result=m.execute(child,sender=Sender(Response(raw)))['stac']
    assert len(result['all_assets'])==2 and result['asset_reference_count']==1
    assert result['all_assets'][0]['file_spatial_mapping_confirmed'] is False
    assert result['mapping_decision']!='established' and not result['single_asset_selected']


def test_prior_evidence_change_and_concurrent_claim_refused(tmp_path):
    m,_,source,child=setup(tmp_path)
    other=m.ReleaseCampaign(child.ledger.path);child.claim('prepared')
    with pytest.raises(Exception):other.claim('prepared')
    source.checkpoint('blocked',last_error='SYNTHETIC TAMPER')
    sender=Sender(Response(body()))
    with pytest.raises(Exception):base.SupplementalHTTP(child,sender=sender).get('release_catalog',URL)
    assert not sender.calls and child.snapshot()['requests']==0


def test_parser_retains_extension_fields_and_unknown_release_without_inventing_identity():
    m=module();parent=dict(release=RELEASE,discovered_assets=[])
    raw=body(id='official-node-without-release',links=[dict(rel='child',href='./places/catalog.json',
        title='Places',node_path='untrusted-extension',extra_description='Actual extension text')])
    parsed=m.parse_release(raw,parent,URL)
    assert parsed['release_identity']=='provenance_only_unknown_in_body'
    assert parsed['links'][0]['metadata']['node_path']=='untrusted-extension'
    assert parsed['links'][0]['extra_description']=='Actual extension text'
    assert not parsed['file_level_spatial_mapping_confirmed'] and parsed['exploration_stopped']


@pytest.mark.parametrize('raw',[b'{"type":"Catalog","type":"Feature"}',
                              b'{"type":"Catalog","id":"x","stac_version":"1.1.0","foo":NaN}',
                              b'{"type":"Catalog","id":"x"}'])
def test_parser_rejects_ambiguous_json(raw):
    with pytest.raises(Exception,match='response_format'):
        module().parse_release(raw,dict(release=RELEASE,discovered_assets=[]),URL)


def test_new_cli_missing_authorization_refuses_without_any_io(tmp_path,monkeypatch,capsys):
    import importlib.util
    monkeypatch.syspath_prepend(str(ROOT/'scripts'))
    spec=importlib.util.spec_from_file_location('release_cli',ROOT/'scripts/m1_3_2_1_trial.py')
    cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
    def missing(*args):raise cli.TrialError('source_not_ready')
    monkeypatch.setattr(cli.trial,'ReleaseCampaign',missing)
    assert cli.main(['prepare'])==2
    assert cli.main(['execute'])==2
    assert 'source_not_ready' in capsys.readouterr().out


def test_prepare_execute_verify_three_isolated_databases(tmp_path,monkeypatch):
    import sqlite3
    from verdantrock_leads.multi_source.usage import UsageLedger
    from verdantrock_leads.multi_source.overture_controlled import trial
    root=tmp_path/'company';(root/'data/diagnostics').mkdir(parents=True)
    authority=root/'data/leads.sqlite3';ledger=UsageLedger(authority)
    with ledger.connect() as con:
        con.execute('CREATE TABLE provider_runs (id TEXT PRIMARY KEY,provider TEXT,started_at TEXT,ended_at TEXT,status TEXT,parameters_json TEXT,statistics_json TEXT,error_code TEXT)')
    for name in base.DATABASES:
        with sqlite3.connect(root/'data'/name) as con:
            con.execute('CREATE TABLE alembic_version(version_num TEXT)')
            con.execute("INSERT INTO alembic_version VALUES ('isolated_fixture')")
            con.execute('CREATE TABLE retained_business(id INTEGER PRIMARY KEY,value TEXT)')
            con.execute("INSERT INTO retained_business VALUES (1,'SYNTHETIC PRESERVED')")
    m,parent,source,approval=setup(tmp_path/'fixture',authority=authority,create_child=False)
    old=parent.snapshot(),source.snapshot()
    monkeypatch.setattr(trial,'ROOT',root)
    folder=root/'data/diagnostics/release'
    result=m.prepare(folder,approval,authority=authority)
    assert result['requests']==0 and len(list(folder.glob('backup_*.sqlite3')))==3
    child=m.ReleaseCampaign(authority)
    result=m.execute(child,sender=Sender(Response(body())))
    assert result['historical_rows_unchanged'] and result['source_databases_unchanged']
    assert all(x['integrity']=='ok' and x['foreign_key_errors']==0 for x in result['databases'].values())
    assert old==(parent.snapshot(),source.snapshot()) and result['actual_external_http_attempts']==0
    with pytest.raises(Exception):m.prepare(folder,approval,authority=authority)
