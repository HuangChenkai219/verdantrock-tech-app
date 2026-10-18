"""Export integration uses only managed, isolated M1/M3 fixtures."""
import csv,io
from concurrent.futures import ThreadPoolExecutor
from test_m3_1_management import managed,api,stores,headers

def body(mode='review'):
    return dict(mode=mode,query=dict(country_code='SG',provider='sg_acra',limit=100))

def test_export_operation_history_and_separate_sales_gate(managed):
    c=managed['client'];h=headers(managed,'researcher',key='export-b-one')
    created=c.post('/v1/exports',json=body(),headers=h)
    assert created.status_code==202
    job=created.json()['data'];assert job['value']['status']=='completed'
    lookup=c.get('/v1/exports/operations/export-b-one',headers=headers(managed,'researcher'))
    assert lookup.status_code==200 and lookup.json()['data']['receipt']['id']==job['id']
    assert c.get('/v1/exports/'+job['id']+'/history',headers=headers(managed,'researcher')).json()['data']['items']
    assert c.get('/v1/exports/'+job['id']+'/history',headers=headers(managed,'admin')).status_code==404
    sales=c.post('/v1/exports',json=body('sales'),headers=headers(managed,'sales',key='sales-b-no'))
    assert sales.status_code==202
    assert sales.json()['data']['value']['status']=='failed'
    assert sales.json()['data']['value']['error_code']=='sales_not_eligible'
    assert c.get('/v1/exports/'+sales.json()['data']['id']+'/download',headers=headers(managed,'sales')).status_code==409
    assert c.post('/v1/exports',json=body(),headers=headers(managed,'readonly',key='export-b-deny')).status_code==403
    failed=c.get('/v1/exports/history',headers=headers(managed,'readonly')).json()['data']['items']
    assert any(row['result']=='forbidden' for row in failed)

def test_download_operation_is_audited_once_and_rechecks_rights(managed):
    c=managed['client'];h=headers(managed,'researcher')
    job=c.post('/v1/exports',json=body(),headers=headers(managed,'researcher',key='export-b-download')).json()['data']
    url='/v1/exports/'+job['id']+'/download';download_headers=headers(managed,'researcher',key='download-b-once')
    a=c.get(url,headers=download_headers);b=c.get(url,headers=download_headers)
    assert a.status_code==b.status_code==200 and a.content==b.content
    assert a.content.startswith(b'\xef\xbb\xbf')
    rows=list(csv.DictReader(io.StringIO(a.content.decode('utf-8-sig'))))
    assert len(rows)==1 and 'phone' not in rows[0] and 'registration' not in rows[0]
    assert 'attribution' in rows[0]
    receipt=c.get('/v1/exports/operations/download-b-once',headers=h).json()['data']['receipt']
    assert receipt['export_id']==job['id'] and receipt['sha256']==job['value']['sha256']
    audit=c.get('/v1/exports/'+job['id']+'/history',headers=h).json()['data']['items']
    assert len([r for r in audit if r['action']=='export_download'])==1
    managed['app'].state.leads.registry.config.rights.csv_export='denied'
    assert c.get(url,headers=download_headers).status_code==403

def test_concurrent_same_key_creates_exactly_one_job(managed):
    c=managed['client'];h=headers(managed,'researcher',key='export-b-concurrent')
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies=list(pool.map(lambda _:c.post('/v1/exports',json=body(),headers=h),range(2)))
    assert [r.status_code for r in replies]==[202,202]
    assert replies[0].json()['data']['id']==replies[1].json()['data']['id']
    assert c.post('/v1/exports',json={**body(),'expires_in_seconds':60},headers=h).status_code==409
    assert len(c.get('/v1/exports',headers=headers(managed,'researcher')).json()['data']['items'])==1

def test_download_rights_refusal_is_in_own_attempt_history(managed):
    c=managed['client'];h=headers(managed,'researcher')
    job=c.post('/v1/exports',json=body(),headers=headers(managed,'researcher',key='export-b-revocation-audit')).json()['data']
    managed['app'].state.leads.registry.config.rights.csv_export='denied'
    response=c.get('/v1/exports/'+job['id']+'/download',headers=headers(managed,'researcher',key='download-b-revoked'))
    assert response.status_code==403
    attempts=c.get('/v1/exports/history',headers=h).json()['data']['items']
    assert any(r['action']=='export_download' and r['result']=='rights_denied' for r in attempts)
