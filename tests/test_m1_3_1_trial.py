"""Full synthetic discovery/admission/Parquet/old ingestion loop, no live requests."""
from datetime import datetime,timezone
from hashlib import sha256
import json
import sqlite3
import struct

import pytest

from test_m1_application import stores
from test_m1_3_overture import grant
from test_m1_3_1_parquet import parquet_bytes,RangeSender
from test_m1_3_1_transport import setup,Response
from verdantrock_leads.multi_source.overture_controlled.http import DOC_URLS,ORIGIN,STAC
from verdantrock_leads.multi_source.overture_controlled.trial import execute,Admission
from test_m3_api import api,headers


class TrialSender(RangeSender):
    def __init__(self,body,*,release='fixture-release'):
        super().__init__(body);self.urls=[];self.release=release
    def request(self,method,url,**kwargs):
        self.urls.append(url)
        if url==STAC:return Response(json.dumps({'latest':self.release}).encode())
        if url in DOC_URLS:return Response(b'SYNTHETIC licence text; not legal evidence')
        if url.startswith(ORIGIN+'/?'):
            return Response(('<ListBucketResult><IsTruncated>false</IsTruncated><Contents>'
                '<Key>release/fixture-release/theme=places/type=place/fixture.parquet</Key>'
                f'<Size>{len(self.body)}</Size><ETag>"fixture-etag"</ETag></Contents></ListBucketResult>').encode())
        return super().request(method,url,**kwargs)


def fixture(stores,tmp_path):
    campaign=setup(tmp_path)
    campaign.checkpoint('prepared',output_directory=str(tmp_path))
    for path,name in [(stores['database'],'isolated_leads.sqlite3'),(stores['osm_database'],'isolated_osm.sqlite3')]:
        with sqlite3.connect(path) as src,sqlite3.connect(tmp_path/name) as dst:src.backup(dst)
    sender=TrialSender(parquet_bytes())
    return campaign,sender


def admission(campaign,sender):
    state=campaign.snapshot()['state'];asset=state['discovered_assets'][0]
    length=struct.unpack('<I',sender.body[-8:-4])[0]
    return Admission(release='fixture-release',assets=[asset],document_sha256=state['document_sha256'],
        map_permission=grant(),reviewer='Synthetic fixture reviewer',approved_at=datetime.now(timezone.utc),
        footer_safety_evidence={asset['url']:'SYNTHETIC local footer reviewed, no unselected business data'},
        footer_sha256={asset['url']:sha256(sender.body[-8-length:-8]).hexdigest()})


def test_full_offline_discovery_admission_data_idempotency_review_and_m3(stores,tmp_path):
    from verdantrock_leads.api.app import _lead
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    from verdantrock_leads.lead_collection.contracts import LeadQuery
    campaign,sender=fixture(stores,tmp_path)
    result=execute(campaign,sender=sender)
    assert result['status']=='waiting_admission' and result['requests']==5
    with pytest.raises(Exception,match='admission_required'):execute(campaign,sender=sender)
    assert len(sender.urls)==5
    result=execute(campaign,sender=sender,admission=admission(campaign,sender))
    assert result['status']=='completed' and result['requests']<=24 and result['requests']==len(sender.urls)
    assert result['state']['import_result']['outcomes']['new']==1
    assert result['state']['repeated_import']['outcomes']['duplicate']==1
    assert result['state']['association_suggestions']==1
    assert result['state']['production_confirmations']==0
    app=LeadCollectionService(tmp_path/'isolated_leads.sqlite3',tmp_path/'isolated_osm.sqlite3',overture_permission=grant())
    row=app.query(LeadQuery(provider='overture')).items[0]
    assert _lead(row).geometry and _lead(row).map_display=='permitted'
    assert 'CDLA' in (tmp_path/'review.csv').read_text(encoding='utf-8-sig')
    (tmp_path/'trial_result.json').write_text(json.dumps(dict(synthetic=True,actual_external_http_requests=0,
        receipt=result,m3_projection_validated=True,source='local synthetic Parquet and mock HTTP'),indent=2),encoding='utf8')
    with pytest.raises(Exception,match='execution_claimed'):execute(campaign,sender=sender)
    assert result['requests']==len(sender.urls)


def test_version_drift_stops_before_parquet_and_does_not_rebind(stores,tmp_path):
    campaign,sender=fixture(stores,tmp_path)
    execute(campaign,sender=sender);approved=admission(campaign,sender)
    sender.release='other-release'
    with pytest.raises(Exception,match='source_version_changed'):execute(campaign,sender=sender,admission=approved)
    assert not sender.calls and campaign.snapshot()['requests']==6
    assert campaign.snapshot()['status']=='blocked'


def test_unknown_rights_or_footer_projection_blocks_before_data_requests(stores,tmp_path):
    campaign,sender=fixture(stores,tmp_path);execute(campaign,sender=sender)
    approved=admission(campaign,sender);approved.map_permission.grant.crm_storage='unknown'
    with pytest.raises(Exception,match='rights_denied'):execute(campaign,sender=sender,admission=approved)
    assert not sender.calls and campaign.snapshot()['requests']==5
    approved=admission(campaign,sender);approved.footer_safety_evidence={}
    with pytest.raises(Exception,match='admission_required'):execute(campaign,sender=sender,admission=approved)
    assert campaign.snapshot()['requests']==5


def test_restart_with_pending_request_requires_reconciliation(tmp_path):
    from verdantrock_leads.multi_source.overture_controlled.budget import Campaign
    c=setup(tmp_path);c.reserve('stac',url_key='fixture')
    recovered=Campaign(c.ledger.path)
    with pytest.raises(Exception):recovered.claim('prepared')
    assert recovered.snapshot()['needs_reconciliation'] and recovered.snapshot()['requests']==1


def test_completed_mock_trial_is_readable_through_actual_m3_map_endpoint(api,tmp_path):
    from verdantrock_leads.lead_collection.service import LeadCollectionService
    campaign,sender=fixture(api['stores'],tmp_path)
    execute(campaign,sender=sender)
    execute(campaign,sender=sender,admission=admission(campaign,sender))
    api['app'].state.leads=LeadCollectionService(tmp_path/'isolated_leads.sqlite3',tmp_path/'isolated_osm.sqlite3',
        overture_permission=grant())
    response=api['client'].get('/v1/map/places?provider=overture',headers=headers(api))
    assert response.status_code==200
    row=response.json()['data']['items'][0]
    assert row['geometry']['coordinates']==[103.76,1.35] and row['synthetic'] is True
    assert row['confirmations']['production']=='unknown' and row['address_type']=='unknown'
