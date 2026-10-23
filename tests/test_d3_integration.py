"""D3 composition, current employee authority and narrowly bounded file transport."""
import base64
import hashlib
from uuid import uuid4

import pytest
from test_m3_1_management import managed, api, stores, headers, employee_input


@pytest.fixture
def material_api(managed, tmp_path):
    from verdantrock_material.repository import MaterialRepository
    from verdantrock_material.service import MaterialService
    service=MaterialService(MaterialRepository.create(tmp_path/'material.sqlite3',isolated_root=tmp_path),
        employee_directory=lambda actor:managed['management'].list('employee',limit=100)['items'])
    managed['app'].state.material=service
    return managed


def command(env, key=None, revision=None, role='admin'):
    return headers(env,role,key=key or str(uuid4()),revision=revision)


def product_body(env):
    return dict(name='Isolated research product',category='Future extensible material',owner_id=env['employees']['researcher']['id'])


def test_material_current_identity_roles_receipts_and_version_requery(material_api):
    env=material_api;c=env['client'];body=product_body(env);key=str(uuid4())
    assert c.get('/v1/material/products').status_code==401
    assert c.get('/v1/material/products',headers=headers(env,'sales')).status_code==403
    assert c.post('/v1/material/products',json=body,headers=command(env,role='readonly')).status_code==403
    row=c.post('/v1/material/products',json=body,headers=command(env,key=key))
    assert row.status_code==201,row.text
    first=row.json()['data'];assert row.headers['etag']=='"'+first['revision']+'"'
    assert c.post('/v1/material/products',json=body,headers=command(env,key=key)).json()['data']==first
    receipt=c.get('/v1/material/operations/'+key,headers=headers(env)).json()['data']
    assert receipt['operation_id']==key and receipt['result']==first
    changed={**body,'name':'Updated persisted product'}
    second=c.put('/v1/material/products/'+first['id'],json=changed,headers=command(env,revision=first['revision']))
    assert second.status_code==200,second.text
    assert second.json()['data']['revision']!=first['revision']
    conflict=c.put('/v1/material/products/'+first['id'],json=body,headers=command(env,revision=first['revision']))
    assert conflict.status_code==409
    assert c.get('/v1/material/products/'+first['id'],headers=headers(env,'readonly')).json()['data']['value']['name']==changed['name']
    assert c.get('/v1/material/operations/'+key,headers=headers(env,'researcher')).status_code==404
    assert c.delete('/v1/material/products/'+first['id'],headers=headers(env)).status_code==403


def test_material_revoked_employee_is_rechecked_before_read_and_write(material_api):
    env=material_api;c=env['client'];employee=env['employees']['researcher'];token=headers(env,'researcher')
    assert c.get('/v1/material/stats',headers=token).status_code==200
    response=c.put('/v1/employees/'+employee['id'],json=employee_input(employee,enabled=False),
        headers=command(env,revision=employee['revision']))
    assert response.status_code==200,response.text
    assert c.get('/v1/material/stats',headers=token).status_code==401
    assert c.post('/v1/material/products',json=product_body(env),headers=command(env,role='researcher')).status_code==401


def test_material_file_body_budget_only_exact_upload_and_binary_is_bound(material_api):
    env=material_api;c=env['client']
    product=c.post('/v1/material/products',json=product_body(env),headers=command(env)).json()['data']
    # More than the ordinary 64 KiB budget, still below the isolated file budget.
    content=b'%PDF-1.4\n'+b' bounded inert content '*4000+b'\n%%EOF\n'
    metadata=dict(name='research.pdf',product_id=product['id'],classification='test_document')
    upload={**metadata,'content_base64':base64.b64encode(content).decode(),'size':len(content),'sha256':hashlib.sha256(content).hexdigest()}
    row=c.post('/v1/material/files',json=upload,headers=command(env))
    assert row.status_code==201,row.text
    record=row.json()['data'];key=str(uuid4())
    response=c.get('/v1/material/files/'+record['id']+'/download',params={'revision':record['revision']},headers=command(env,key=key))
    assert response.status_code==200,response.text
    assert response.content==content
    assert response.headers['x-file-id']==record['id']
    assert response.headers['x-content-revision']==record['revision']
    assert response.headers['x-content-sha256']==upload['sha256']
    assert response.headers['x-operation-id']==key
    assert c.get('/v1/material/operations/'+key,headers=headers(env)).json()['data']['result']['kind']=='file_download'
    assert c.get('/v1/material/files/'+record['id']+'/download',headers=headers(env)).status_code==422
    assert c.post('/v1/material/products',json={**product_body(env),'description':'x'*70000},headers=command(env)).status_code==413
    assert c.put('/v1/material/files/'+record['id'],json=upload,headers=command(env,revision=record['revision'])).status_code==413
    assert c.post('/v1/material/files/not-a-uuid/versions',json=upload,headers=command(env)).status_code==413


def test_material_storage_unconfigured_and_no_generic_operations(managed):
    c=managed['client'];h=headers(managed)
    assert c.get('/v1/material/stats',headers=h).status_code==503
    assert c.delete('/v1/material/files/'+str(uuid4()),headers=h).status_code==503
    assert c.get('/v1/material/products',params={'path':'C:/secret'},headers=h).status_code==422
