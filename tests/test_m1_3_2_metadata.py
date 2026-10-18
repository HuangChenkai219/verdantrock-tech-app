"""Local Parquet + mock wire + isolated original ledger. Not real SG data."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
import io
import json
import sqlite3
import struct
from uuid import uuid4

import pyarrow.parquet as pq
import pytest

from test_m1_3_1_transport import setup,Sender,Response
from test_m1_3_1_trial import TrialSender,admission as business_admission
from test_m1_3_1_parquet import parquet_bytes
from test_m1_application import stores,permission,command,evidence
from test_m1_3_overture import grant
from test_m3_api import api,headers


def fixture(tmp_path,stores=None,*,body=None,consent=True,**caps):
    from verdantrock_leads.multi_source.overture_controlled.metadata import MetadataCampaign,MetadataApproval
    from verdantrock_leads.multi_source.overture_controlled.budget import Caps
    old=setup(tmp_path)
    old_rows=old.parameters()
    now=datetime.now(timezone.utc)
    approval=MetadataApproval(authorization_id='m1_3_2_'+str(uuid4()),actor='Fixture approver',
        reference='SYNTHETIC APPROVAL NOT LIVE',approved_at=now-timedelta(seconds=1),expires_at=now+timedelta(hours=1),
        scope_hash=MetadataCampaign.scope_hash(),allow_canonical_audit_writes=True,
        approve_http_entity_body_metric=True,approve_technical_metadata=True,
        approve_potentially_sensitive_footer=consent,synthetic=True)
    campaign=MetadataCampaign.prepare(old.ledger.path,approval,caps=Caps(**caps),daily_limit=1000)
    campaign.checkpoint('prepared',output_directory=str(tmp_path))
    if stores:
        for path,name in [(stores['database'],'isolated_leads.sqlite3'),(stores['osm_database'],'isolated_osm.sqlite3')]:
            with sqlite3.connect(path) as source,sqlite3.connect(tmp_path/name) as target:source.backup(target)
    return campaign,TrialSender(body or parquet_bytes()),old,old_rows


def permit(campaign,**changes):
    from verdantrock_leads.multi_source.overture_controlled.metadata import TechnicalAdmission
    state=campaign.snapshot()['state']
    value=dict(release=state['release'],asset=state['discovered_assets'][0],
        document_sha256=state['document_sha256'],reviewer='Isolated metadata reviewer',
        approved_at=datetime.now(timezone.utc),license_url='https://cdla.dev/permissive-2-0/',
        technical_use='permitted',reception_basis='explicit_bounded_content_approval',
        evidence_reference='SYNTHETIC FOOTER CONTENT APPROVAL ONLY')
    value.update(changes)
    return TechnicalAdmission(**value)


def discover(campaign,sender):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    result=execute(campaign,sender=sender)
    assert result['status']=='waiting_metadata_admission' and result['requests']==5


def test_metadata_has_new_scope_but_legacy_scope_and_approval_remain_unchanged(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.budget import Campaign
    from verdantrock_leads.multi_source.overture_controlled.metadata import MetadataCampaign,MetadataApproval
    c,s,old,before=fixture(tmp_path)
    assert c.scope_hash()!=old.scope_hash()
    assert Campaign.scope_hash()=='1d2c25a63c0efe53a07896a91fc881679434f21dbd25ca73c6b53ba6e108cf2d'
    assert old.parameters()==before and c.run_id!=old.run_id
    with pytest.raises(ValueError):MetadataApproval.model_validate(old.approval.model_dump())
    with pytest.raises(Exception):MetadataCampaign.check_approval(c.approval.model_copy(update={'approve_technical_metadata':False}))


def test_three_ranges_measured_in_same_ledger_and_no_raw_footer_persisted(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,old,before=fixture(tmp_path);discover(c,s)
    result=execute(c,technical=permit(c),sender=s)
    size=len(s.body);length=struct.unpack('<I',s.body[-8:-4])[0]
    assert s.calls==[(0,3),(size-8,size-1),(size-8-length,size-9)]
    assert result['status']=='waiting_admission' and result['requests']==8
    report=result['state']['metadata_summary']
    assert report['footer_sha256']==sha256(s.body[-8-length:-8]).hexdigest()
    assert report['business_eligible'] and report['required_field_count']==9
    assert result['state']['scanned']==0 and result['state']['metadata_attempts']==3
    assert result['state']['bytes_received']==sum(x['received'] for x in result['state']['calls'])
    with c.ledger.connect() as con:
        assert con.execute('SELECT count(*) FROM provider_usage WHERE run_id=?',(c.run_id,)).fetchone()[0]==8
    assert old.parameters()==before
    assert 'SYNTHETIC CONCRETE' not in json.dumps(result)
    assert not list(tmp_path.glob('*footer*'))
    with pytest.raises(Exception):execute(c,technical=permit(c),sender=s)
    assert len(s.calls)==3


@pytest.mark.parametrize('change',[{'technical_use':'unknown'},{'release':'other'},
    {'document_sha256':{}},{'reception_basis':'unknown'},{'approved_at':datetime.now(timezone.utc)+timedelta(days=1)}])
def test_invalid_technical_gate_sends_no_range(tmp_path,change):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path);discover(c,s)
    with pytest.raises(Exception):execute(c,technical=permit(c,**change),sender=s)
    assert not s.calls and c.snapshot()['requests']==5


def test_unapproved_sensitive_reception_is_refused_before_any_header_or_footer(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path,consent=False,body=parquet_bytes(contacts=True));discover(c,s)
    with pytest.raises(Exception,match='metadata_reception_unapproved'):execute(c,technical=permit(c),sender=s)
    assert not s.calls


def test_independent_hash_evidence_can_receive_only_without_risk_consent(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path,consent=False);discover(c,s)
    length=struct.unpack('<I',s.body[-8:-4])[0]
    p=permit(c,reception_basis='independent_minimality_evidence',expected_footer_sha256=sha256(s.body[-8-length:-8]).hexdigest())
    assert execute(c,technical=p,sender=s)['status']=='waiting_admission'


def test_extra_statistics_stop_business_and_values_never_enter_receipt_or_files(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path,body=parquet_bytes(contacts=True));discover(c,s)
    result=execute(c,technical=permit(c),sender=s)
    assert result['status']=='blocked' and result['state']['metadata_summary']['unselected_statistics_present']
    assert not result['state']['metadata_summary']['business_eligible']
    assert 'UNAPPROVED_CONTACT_SENTINEL' not in json.dumps(result)
    assert b'UNAPPROVED_CONTACT_SENTINEL' not in c.ledger.path.read_bytes()
    assert len(s.calls)==3
    with pytest.raises(Exception):execute(c,admission=business_admission(c,s),sender=s)
    assert len(s.calls)==3


@pytest.mark.parametrize('failure',['etag','length','redirect','oversized_footer','magic','network'])
def test_safe_failures_stop_without_retry_or_asset_fallback(tmp_path,failure):
    import requests
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path);discover(c,s);p=permit(c)
    original=s.request
    def broken(method,url,**kw):
        if failure=='network':raise requests.ConnectionError('SECRET PROXY CREDENTIAL SENTINEL')
        response=original(method,url,**kw)
        if failure=='etag':response.headers['ETag']='"changed"'
        if failure=='length':response.headers['Content-Range']='bytes 0-4/999'
        if failure=='redirect':response.status_code=302
        if failure=='magic':response.raw=io.BytesIO(b'FAIL')
        if failure=='oversized_footer' and len(s.calls)==2:
            response.raw=io.BytesIO(struct.pack('<I',2*1024**2+1)+b'PAR1')
        return response
    s.request=broken
    with pytest.raises(Exception):execute(c,technical=p,sender=s)
    assert c.snapshot()['status'] in {'blocked','needs_reconciliation'}
    assert c.snapshot()['requests']==(7 if failure=='oversized_footer' else 6)
    assert 'SECRET' not in json.dumps(c.snapshot())


def test_pending_reopen_cannot_restart_metadata_or_renew_allowance(tmp_path,monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled.metadata import MetadataCampaign,execute
    c,s,_,_=fixture(tmp_path);discover(c,s)
    # Simulate termination after durable reservation but before a response.
    def interrupted(*args,**kwargs):raise SystemExit()
    p=permit(c);monkeypatch.setattr(s,'request',interrupted)
    with pytest.raises(SystemExit):execute(c,technical=p,sender=s)
    reopened=MetadataCampaign(c.ledger.path)
    with pytest.raises(Exception):execute(reopened,technical=permit(c),sender=s)
    assert reopened.snapshot()['needs_reconciliation'] and reopened.snapshot()['requests']==6
    with pytest.raises(Exception):MetadataCampaign.prepare(c.ledger.path,c.approval,daily_limit=1000)


@pytest.mark.parametrize('caps',[{'max_requests':6},{'max_bytes':1500}])
def test_global_quota_and_bytes_cover_technical_stage(tmp_path,caps):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path,**caps);discover(c,s)
    with pytest.raises(Exception):execute(c,technical=permit(c),sender=s)
    assert c.snapshot()['requests']<=c.caps.max_requests
    assert c.snapshot()['state']['byte_charge']<=c.caps.max_bytes


def test_whitelisted_asset_and_business_admission_cannot_skip_metadata(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path);discover(c,s)
    with pytest.raises(Exception):execute(c,admission=business_admission(c,s),sender=s)
    wrong=dict(permit(c).asset);wrong['url']=wrong['url'].replace('fixture.parquet','other.parquet')
    with pytest.raises(Exception):execute(c,technical=permit(c,asset=wrong),sender=s)
    assert c.snapshot()['requests']==5


def test_version_drift_after_metadata_stops_business_before_columns(tmp_path,stores):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path,stores);discover(c,s);execute(c,technical=permit(c),sender=s)
    s.release='new-release'
    with pytest.raises(Exception,match='source_version_changed'):execute(c,admission=business_admission(c,s),sender=s)
    assert len(s.calls)==3 and c.snapshot()['requests']==9


def test_end_to_end_reuses_review_undo_m3_map_and_export(api,tmp_path,monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    import pyarrow.fs as fs
    monkeypatch.setattr(fs,'S3FileSystem',lambda *a,**k:pytest.fail('native remote filesystem forbidden'))
    c,s,old,history=fixture(tmp_path,api['stores']);discover(c,s);execute(c,technical=permit(c),sender=s)
    result=execute(c,admission=business_admission(c,s),sender=s)
    assert result['state']['import_result']['outcomes']['new']==1
    assert result['state']['repeated_import']['outcomes']['duplicate']==1
    svc=LeadCollectionService(tmp_path/'isolated_leads.sqlite3',tmp_path/'isolated_osm.sqlite3',
        overture_permission=grant(),allow_writes=True)
    place=svc.query(LeadQuery(provider='overture')).items[0]
    assert svc.suggestions(api['stores']['candidate_id'])
    relation=svc.propose_relationship(api['stores']['candidate_id'],place.id,
        permission().model_copy(update={'place_provider':'overture'}))
    with pytest.raises(Exception):svc.review_relationship(command(relation,'confirm'))
    deferred=svc.review_relationship(command(relation,'defer'))
    undone=svc.review_relationship(command({**relation,'revision':deferred['revision']},'undo'))
    assert undone['status']=='proposed'
    api['app'].state.leads=svc
    response=api['client'].get('/v1/map/places?provider=overture',headers=headers(api))
    assert response.status_code==200 and response.json()['data']['items'][0]['synthetic'] is True
    assert 'CDLA' in (tmp_path/'review.csv').read_text(encoding='utf-8-sig')
    assert result['state']['independent_confirmed_links']==0 and result['state']['sales_qualifications']==0
    assert old.parameters()==history and result['requests']==len(s.urls)<=24
    (tmp_path/'m1_3_2_result.json').write_text(json.dumps(dict(synthetic=True,real_http_requests=0,
        receipt=result,map_api_status=response.status_code,review_defer_undo=True),indent=2),encoding='utf-8')


def test_technical_ledger_disallows_business_ranges_even_with_valid_asset(tmp_path,monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path);discover(c,s);original=s.request
    def probe(method,url,**kw):
        # While header attempt is pending, any overlapping data read is denied.
        with pytest.raises(Exception):c.reserve('range',url_key=sha256(url.encode()).hexdigest(),requested_range=[4,20])
        return original(method,url,**kw)
    monkeypatch.setattr(s,'request',probe)
    assert execute(c,technical=permit(c),sender=s)['requests']==8


def test_metadata_cap_and_range_order_are_atomic_inside_reservation(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path);discover(c,s);execute(c,technical=permit(c),sender=s)
    c.claim('waiting_admission');c.checkpoint('running',phase='metadata')
    with pytest.raises(Exception,match='metadata_limit'):
        c.reserve('range',url_key=sha256(permit(c).asset['url'].encode()).hexdigest(),requested_range=[0,3])
    assert c.snapshot()['requests']==8


@pytest.mark.parametrize('change',['asset','footer','rights'])
def test_technical_success_does_not_authorize_changed_business_scope(tmp_path,change):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path);discover(c,s);execute(c,technical=permit(c),sender=s)
    a=business_admission(c,s)
    if change=='asset':a.assets[0]['etag']='"not-approved"'
    if change=='footer':a.footer_sha256[a.assets[0]['url']]='0'*64
    if change=='rights':a.map_permission.grant.crm_storage='unknown'
    with pytest.raises(Exception):execute(c,admission=a,sender=s)
    assert c.snapshot()['requests']==8


def test_mutating_memory_flags_does_not_expand_committed_approval(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute
    c,s,_,_=fixture(tmp_path,consent=False);discover(c,s)
    c.approval.approve_potentially_sensitive_footer=True
    with pytest.raises(Exception,match='scope_changed'):execute(c,technical=permit(c),sender=s)
    assert not s.calls and c.snapshot()['requests']==5


def test_technical_schema_and_opaque_metadata_do_not_silently_pass():
    import pyarrow as pa
    from verdantrock_leads.multi_source.overture_controlled.metadata import inspect_footer
    out=pa.BufferOutputStream()
    table=pa.Table.from_pylist([{'id':'ONLY-ID'}]).replace_schema_metadata({b'opaque':b'SENSITIVE_VALUE'})
    pq.write_table(table,out)
    body=out.getvalue().to_pybytes();size=struct.unpack('<I',body[-8:-4])[0]
    result=inspect_footer(body[-8-size:-8],body[-8:])
    assert not result['business_eligible'] and result['unknown_embedded_metadata']
    assert 'SENSITIVE_VALUE' not in json.dumps(result)


def test_verify_reconciles_original_ledger_and_distinguishes_unknown_metrics(tmp_path,monkeypatch):
    import verdantrock_leads.multi_source.overture_controlled.trial as legacy_trial
    from verdantrock_leads.multi_source.overture_controlled.metadata import execute,verify
    # Verify's application default audits canonical stores; a unit test supplies
    # isolated ones instead, and must also work in a clean checkout without data.
    monkeypatch.setattr(legacy_trial,'ROOT',tmp_path)
    (tmp_path/'data').mkdir()
    for name in ('leads.sqlite3','osm_leads.sqlite3','acra_tasks.sqlite3'):
        with sqlite3.connect(tmp_path/'data'/name) as con:
            con.execute('CREATE TABLE alembic_version(version_num TEXT)')
            con.execute("INSERT INTO alembic_version VALUES('isolated-fixture')")
    c,s,_,_=fixture(tmp_path);discover(c,s)
    result=verify(c)
    assert result['ledger_consistent'] and result['metrics']['actual_external_http_attempts']==0
    assert result['metrics']['relationship_suggestions'] is None
    execute(c,technical=permit(c),sender=s)
    assert verify(c)['ledger_consistent']
    with c.ledger.connect() as con:
        con.execute('INSERT INTO provider_usage(provider,run_id,created_at,operation,sku,cost_microusd,status) VALUES(?,?,?,?,?,?,?)',
            ('overture',c.run_id,datetime.now(timezone.utc).isoformat(),'range','synthetic-tamper',0,'ok'))
    assert verify(c)['ledger_consistent'] is False


def test_ambiguous_root_names_cannot_masquerade_as_selected_nested_columns():
    import pyarrow as pa
    from verdantrock_leads.multi_source.overture_controlled.metadata import inspect_footer
    original=pq.read_table(io.BytesIO(parquet_bytes()))
    table=original.append_column('names.private_contact',pa.array(['SENSITIVE_VALUE']))
    output=pa.BufferOutputStream();pq.write_table(table,output)
    body=output.getvalue().to_pybytes();size=struct.unpack('<I',body[-8:-4])[0]
    result=inspect_footer(body[-8-size:-8],body[-8:])
    assert not result['business_eligible']
    assert result['ambiguous_field_paths']


def test_external_column_chunk_files_are_not_admitted():
    from verdantrock_leads.multi_source.overture_controlled.metadata import inspect_footer
    metadata=pq.read_metadata(io.BytesIO(parquet_bytes()))
    metadata.set_file_path('https://unapproved.invalid/SENSITIVE_VALUE')
    output=io.BytesIO();metadata.write_metadata_file(output)
    body=output.getvalue();size=struct.unpack('<I',body[-8:-4])[0]
    result=inspect_footer(body[-8-size:-8],body[-8:])
    assert not result['business_eligible'] and result['external_chunk_paths_present']
    assert 'SENSITIVE_VALUE' not in json.dumps(result)
