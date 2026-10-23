from types import SimpleNamespace
from uuid import UUID, uuid4
import base64
import hashlib
import sqlite3
import pytest
from pydantic import ValidationError


def key(): return str(uuid4())

@pytest.fixture
def env(tmp_path):
    from verdantrock_material.repository import MaterialRepository
    from verdantrock_material.service import MaterialService
    admin=SimpleNamespace(employee_id=key(),role='admin',countries=['SG'])
    researcher=SimpleNamespace(employee_id=key(),role='researcher',countries=['SG'])
    directory=[dict(id=a.employee_id,value=dict(enabled=True,role=a.role,display_name=a.role)) for a in [admin,researcher]]
    repo=MaterialRepository.create(tmp_path/'material.sqlite3',isolated_root=tmp_path)
    return MaterialService(repo,employee_directory=lambda _:directory),repo,admin,researcher,directory


def product(env,name='Material'):
    from verdantrock_material.models import ProductWrite
    service,_,admin,*_=env
    return service.write(admin,key(),'product',ProductWrite(name=name,category='cement replacement',owner_id=admin.employee_id))


def graph(env):
    from verdantrock_material.models import ProjectWrite,TemplateWrite,FormulaWrite,TrialWrite
    service,_,admin,*_=env;p=product(env)
    project=service.write(admin,key(),'project',ProjectWrite(name='Research',product_id=p['id'],owner_id=admin.employee_id))
    metric=dict(code='strength',name='Compressive strength',unit='MPa',method='compression',standard_version='EN 196-1:2016',conditions='28 days, 20 C')
    template=service.write(admin,key(),'template',TemplateWrite(name='Strength test',product_id=p['id'],metrics=[metric]))
    formula=service.write(admin,key(),'formula',FormulaWrite(name='Mix A',product_id=p['id'],version_label='v1',components=[dict(name='Binder',amount='1.5',unit='kg')]))
    body=TrialWrite(name='Batch 1',batch_id='B001',product_id=p['id'],project_id=project['id'],owner_id=admin.employee_id,template_id=template['id'],formula_id=formula['id'],tested_at='2026-10-19T10:00:00+08:00',measurements=[dict({k:v for k,v in metric.items() if k!='name'},value='32.5')])
    trial=service.write(admin,key(),'trial',body)
    return p,project,template,formula,trial,body


def test_material_atomic_persistence_receipts_history_conflicts(env):
    from verdantrock_material.models import ProductWrite
    service,repo,admin,*_=env
    body=ProductWrite(name='New material',category='custom category',owner_id=admin.employee_id)
    op=key();row=service.write(admin,op,'product',body)
    assert service.write(admin,op,'product',body)==row
    assert service.operation(admin,op)==dict(status='committed',operation_id=op,result=row)
    assert service.operation(admin,key()) is None
    with pytest.raises(ValueError,match='idempotency_conflict'):service.write(admin,op,'product',body.model_copy(update={'name':'other'}))
    with pytest.raises(ValueError,match='revision_conflict'):service.write(admin,key(),'product',body,row['id'],key())
    changed=service.write(admin,key(),'product',body.model_copy(update={'name':'Updated'}),row['id'],row['revision'])
    assert len(service.history(admin,'product',row['id'])['items'])==2
    reopened=type(service)(type(repo)(repo.path,isolated_root=repo.isolated_root),employee_directory=service.employee_directory)
    assert reopened.get(admin,'product',row['id'])=={k:v for k,v in changed.items() if k!='operation_id'}
    with repo.connect() as con:
        assert con.execute('SELECT count(*) FROM material_audit').fetchone()[0]==2
        assert con.execute('SELECT count(*) FROM material_receipts').fetchone()[0]==2


def test_roles_directory_and_typed_ids_fail_closed(env):
    from verdantrock_material.models import ProductWrite
    service,repo,admin,researcher,directory=env;p=product(env)
    sales=SimpleNamespace(employee_id=key(),role='sales')
    readonly=SimpleNamespace(employee_id=key(),role='readonly')
    with pytest.raises(ValueError,match='material_forbidden'):service.get(sales,'product',p['id'])
    with pytest.raises(ValueError,match='material_forbidden'):service.write(readonly,key(),'product',ProductWrite(name='X',category='X',owner_id=admin.employee_id))
    assert service.get(readonly,'product',p['id'])['id']==p['id']
    service.write(researcher,key(),'product',ProductWrite(name='X',category='X',owner_id=researcher.employee_id))
    directory[1]['value']['enabled']=False
    with pytest.raises(ValueError,match='owner_invalid'):service.write(admin,key(),'product',ProductWrite(name='X',category='X',owner_id=researcher.employee_id))
    with pytest.raises(ValidationError):ProductWrite(name='X',category='X',owner_id=admin.employee_id,id=key())


def test_trial_snapshots_reference_consistency_and_comparison_conditions(env):
    from verdantrock_material.models import TemplateWrite,ResultWrite,TrialWrite
    service,_,admin,*_=env;p,project,template,formula,trial,body=graph(env)
    changed=TemplateWrite(**dict(template['value'],description='new template revision'))
    service.write(admin,key(),'template',changed,template['id'],template['revision'])
    assert service.get(admin,'trial',trial['id'])['value']['template_snapshot']['revision']==template['revision']
    with pytest.raises(ValueError,match='measurement_contract_mismatch'):
        service.write(admin,key(),'trial',TrialWrite(**dict(body.model_dump(mode='json'),measurements=[dict(body.measurements[0].model_dump(mode='json'),unit='psi')])))
    other=product(env,'Other')
    with pytest.raises(ValueError,match='product_reference_mismatch'):
        service.write(admin,key(),'trial',body.model_copy(update={'product_id':UUID(other['id'])}))
    # A trial update cannot silently pick up the current template/formula revisions.
    updated=service.write(admin,key(),'trial',body.model_copy(update={'notes':'reviewed'}),trial['id'],trial['revision'])
    assert updated['value']['template_snapshot']==trial['value']['template_snapshot']
    result=service.write(admin,key(),'result',ResultWrite(name='Observation',product_id=p['id'],project_id=project['id'],trial_ids=[trial['id']],notes='Raw observation only'))
    assert 'conclusion' not in result['value']


def file_body(p,content=b'%PDF-1.7\nD3 isolated fixture\n%%EOF',**extra):
    from verdantrock_material.models import FileUpload
    return FileUpload(name='Evidence.pdf',product_id=p['id'],content_base64=base64.b64encode(content).decode(),size=len(content),sha256=hashlib.sha256(content).hexdigest(),**extra)


def test_file_versions_metadata_history_hash_and_no_disk_path(env):
    from verdantrock_material.models import FileMetadataWrite
    service,repo,admin,*_=env;p=product(env)
    row=service.write(admin,key(),'file',file_body(p));first_revision=row['revision']
    updated=service.upload_version(admin,key(),row['id'],row['revision'],file_body(p,b'%PDF-1.7\nSecond version\n%%EOF'))
    old=service.download(admin,row['id'],first_revision)
    assert old['content'].startswith(b'%PDF-1.7') and old['sha256']==row['value']['sha256']
    assert service.download(admin,row['id'])['sha256']==updated['value']['sha256']
    metadata=FileMetadataWrite(**{k:v for k,v in updated['value'].items() if k not in {'size','sha256','media_type','blob_revision'}})
    renamed=service.write(admin,key(),'file',metadata.model_copy(update={'name':'Renamed.pdf'}),row['id'],updated['revision'])
    assert service.download(admin,row['id'])['content']==service.download(admin,row['id'],updated['revision'])['content']
    assert len(service.history(admin,'file',row['id'])['items'])==3
    assert 'content_base64' not in str(renamed) and 'path' not in renamed['value']
    with repo.connect(True) as con:con.execute('UPDATE material_blobs SET content=? WHERE revision=?',(b'corrupt',first_revision))
    with pytest.raises(ValueError,match='file_integrity_mismatch'):service.download(admin,row['id'],first_revision)

@pytest.mark.parametrize('name,content,error',[
    ('../escape.pdf',b'%PDF-1.7','filename_invalid'),('bad.exe.pdf',b'%PDF-1.7','filename_invalid'),
    ('bad.doc',b'legacy','file_type_unsupported'),('bad.png',b'%PDF-1.7','file_signature_invalid'),
])
def test_file_payload_rejected_atomically(env,name,content,error):
    service,repo,admin,*_=env;p=product(env);body=file_body(p,content).model_copy(update={'name':name})
    with pytest.raises(ValueError,match=error):service.write(admin,key(),'file',body)
    assert service.list(admin,'file')['total']==0
    with repo.connect() as con:assert con.execute('SELECT count(*) FROM material_blobs').fetchone()[0]==0


def test_hash_size_limits_and_invalid_plan_dates(env):
    from verdantrock_material.models import PlanWrite
    service,_,admin,*_=env;p=product(env)
    with pytest.raises(ValueError,match='file_integrity_mismatch'):service.write(admin,key(),'file',file_body(p).model_copy(update={'sha256':'0'*64}))
    with pytest.raises(ValidationError):PlanWrite(name='Plan',product_id=p['id'],project_id=key(),owner_id=admin.employee_id,start_date='2026-10-20',due_date='2026-10-19')


def test_repository_path_identity_hardlink_and_unknown_schema(tmp_path,monkeypatch):
    from verdantrock_material.repository import MaterialRepository
    root=tmp_path/'isolated';root.mkdir()
    with pytest.raises(ValueError,match='isolated_material_required'):MaterialRepository.create(tmp_path/'outside.sqlite',isolated_root=root)
    repo=MaterialRepository.create(root/'material.sqlite3',isolated_root=root)
    alias=root/'alias.sqlite3'
    try:
        alias.hardlink_to(repo.path)
    except PermissionError:
        # Windows sandbox forbids creating links. Exercise the stat guard explicitly.
        from pathlib import Path
        import os
        original=Path.stat
        def linked_stat(path,*args,**kwargs):
            result=original(path,*args,**kwargs)
            if path==repo.path:
                values=list(result);values[3]=2;return os.stat_result(values)
            return result
        monkeypatch.setattr(Path,'stat',linked_stat)
        alias=repo.path
    with pytest.raises(ValueError,match='unsafe_material_path'):MaterialRepository(alias,isolated_root=root)


def test_plan_folder_result_and_filters_are_real_business_records(env):
    from verdantrock_material.models import FolderWrite,PlanWrite,ResultWrite,TrialWrite,TemplateWrite
    service,repo,admin,researcher,_=env;p,project,template,formula,trial,body=graph(env)
    folder=service.write(admin,key(),'folder',FolderWrite(name='Evidence',product_id=p['id'],project_id=project['id']))
    nested=service.write(admin,key(),'folder',FolderWrite(name='Nested',product_id=p['id'],project_id=project['id'],parent_id=folder['id']))
    with pytest.raises(ValueError,match='folder_cycle'):
        service.write(admin,key(),'folder',FolderWrite(name='Evidence',product_id=p['id'],project_id=project['id'],parent_id=nested['id']),folder['id'],folder['revision'])
    plan=service.write(admin,key(),'plan',PlanWrite(name='Research milestones',product_id=p['id'],project_id=project['id'],owner_id=researcher.employee_id,start_date='2026-10-19',due_date='2026-11-19',tasks=[dict(name='Cure batch',owner_id=researcher.employee_id,start_date='2026-10-20',due_date='2026-11-17',milestone='28 days')]))
    assert service.get(researcher,'plan',plan['id'])['value']['tasks'][0]['milestone']=='28 days'
    uploaded=service.write(admin,key(),'file',file_body(p,project_id=project['id'],folder_id=nested['id'],trial_id=trial['id']))
    result=service.write(admin,key(),'result',ResultWrite(name='Measured observations',product_id=p['id'],project_id=project['id'],trial_ids=[trial['id']],file_ids=[uploaded['id']]))
    assert result['value']['trial_snapshots'][0]['revision']==trial['revision']
    assert service.list(admin,'file',product_id=p['id'],project_id=project['id'],text='Evidence')['total']==1
    assert service.stats(admin)['counts']['file']==1 and service.stats(admin)['open_plans']==1
    assert service.history(admin,'file',uploaded['id'])['items'][0]['actor']==admin.employee_id
    bad=body.model_dump(mode='json');bad['batch_id']='B002';bad['measurements'][0]['conditions']='7 days, 20 C'
    metric=dict(template['value']['metrics'][0],conditions='7 days, 20 C')
    template2=service.write(admin,key(),'template',TemplateWrite(name='7 day test',product_id=p['id'],metrics=[metric]))
    bad['template_id']=template2['id'];trial2=service.write(admin,key(),'trial',TrialWrite(**bad))
    with pytest.raises(ValueError,match='comparison_contract_mismatch'):
        service.write(admin,key(),'result',ResultWrite(name='Invalid comparison',product_id=p['id'],project_id=project['id'],trial_ids=[trial['id'],trial2['id']],comparison_requested=True))
    assert service.list(admin,'result')['total']==1


def test_atomic_rollback_after_blob_write_and_concurrent_update(env,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from verdantrock_material.models import ProductWrite
    service,repo,admin,*_=env;p=product(env)
    save=repo.save
    def failed(*args):raise RuntimeError('injected_after_blob')
    monkeypatch.setattr(repo,'save',failed)
    operation=key()
    with pytest.raises(RuntimeError,match='injected_after_blob'):service.write(admin,operation,'file',file_body(p))
    monkeypatch.setattr(repo,'save',save)
    with repo.connect() as con:
        assert con.execute('SELECT count(*) FROM material_blobs').fetchone()[0]==0
        assert con.execute('SELECT count(*) FROM material_objects WHERE kind=?',('file',)).fetchone()[0]==0
    assert service.operation(admin,operation) is None
    def update(index):
        try:return service.write(admin,key(),'product',ProductWrite(**dict(p['value'],name='changed '+str(index))),p['id'],p['revision'])
        except ValueError as error:return str(error)
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(update,[1,2]))
    assert sum(isinstance(r,dict) for r in results)==1 and results.count('revision_conflict')==1


def office_bytes(kind='docx',extra=None):
    import io,zipfile
    output=io.BytesIO()
    main='word/document.xml' if kind=='docx' else 'xl/workbook.xml'
    content_type='wordprocessingml.document.main+xml' if kind=='docx' else 'spreadsheetml.sheet.main+xml'
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml',f'<Types><Override PartName="/{main}" ContentType="application/vnd.openxmlformats-officedocument.{content_type}" /></Types>')
        archive.writestr(main,'<document>isolated fixture</document>')
        for name,value in (extra or {}).items():archive.writestr(name,value)
    return output.getvalue()


@pytest.mark.parametrize('extra,error',[
    ({'word/vbaProject.bin':b'no macros'},'file_active_content_forbidden'),
    ({'../outside.xml':b'<xml/>'},'file_archive_unsafe'),
    ({'word/_rels/document.xml.rels':b'<Relationships><Relationship TargetMode="External" Target="https://invalid.example" /></Relationships>'},'file_active_content_forbidden'),
    ({'word/bomb.xml':b'x'*1024*1024},'file_archive_unsafe'),
])
def test_office_unsafe_archives_are_rejected_without_receipts(env,extra,error):
    service,repo,admin,*_=env;p=product(env);op=key()
    body=file_body(p,office_bytes(extra=extra)).model_copy(update={'name':'Evidence.docx'})
    with pytest.raises(ValueError,match=error):service.write(admin,op,'file',body)
    assert service.operation(admin,op) is None
    assert service.list(admin,'file')['total']==0


@pytest.mark.parametrize('kind',['docx','xlsx'])
def test_office_valid_container_and_exact_historical_download_audit(env,kind):
    service,repo,admin,*_=env;p=product(env)
    body=file_body(p,office_bytes(kind)).model_copy(update={'name':'Evidence.'+kind})
    row=service.write(admin,key(),'file',body);op=key()
    first=service.download(admin,row['id'],row['revision'],op)
    assert service.download(admin,row['id'],row['revision'],op)==first
    assert service.operation(admin,op)['result']['kind']=='file_download'
    assert service.operation(SimpleNamespace(employee_id=key(),role='readonly'),op) is None
    with repo.connect() as con:assert con.execute("SELECT count(*) FROM material_audit WHERE action='file.download'").fetchone()[0]==1
    assert service.history(admin,'file',row['id'])['total']==1
    with pytest.raises(ValueError,match='idempotency_conflict'):service.download(admin,row['id'],key(),op)


@pytest.fixture
def material_client(env):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from fastapi.responses import JSONResponse
    from verdantrock_leads.api.auth import ApiError
    from verdantrock_leads.api.material_routes import install
    service,repo,admin,*_=env;app=FastAPI();app.state.material=service
    @app.exception_handler(ApiError)
    async def failed(request,error):return JSONResponse({'error':{'code':error.code}},status_code=error.status)
    def keys(request,needs_revision=True):
        operation=request.headers.get('idempotency-key');revision=request.headers.get('if-match')
        if not operation or needs_revision and not revision:raise ApiError('precondition_required',428)
        return operation,revision.strip('"') if revision else None
    install(app,require=lambda permission:lambda:admin,ok=lambda request,data:dict(api_version='lead-http.v1',request_id='test',data=data),key_revision=keys)
    with TestClient(app) as client:yield client


def test_http_typed_dtos_uuid_preconditions_etag_receipts_history_and_delete(env,material_client):
    client=material_client;_,_,admin,*_=env
    assert client.get('/v1/material/schema').json()['data']['disabled']==['delete','legacy_doc_xls','scientific_conclusions']
    body=dict(name='Material',category='Custom category',owner_id=admin.employee_id)
    assert client.post('/v1/material/products',json=body).status_code==428
    assert client.post('/v1/material/products',headers={'Idempotency-Key':key()},json=dict(body,id=key())).status_code==422
    assert client.post('/v1/material/products',headers={'Idempotency-Key':'invalid'},json=body).status_code==422
    op=key();created=client.post('/v1/material/products',headers={'Idempotency-Key':op},json=body)
    assert created.status_code==201,created.text
    row=created.json()['data'];assert created.headers['etag']=='"'+row['revision']+'"'
    assert client.get('/v1/material/operations/'+op).json()['data']['result']==row
    assert client.get('/v1/material/products/'+row['id']+'/history').json()['data']['items'][0]['action']=='product.create'
    assert client.put('/v1/material/products/'+row['id'],headers={'Idempotency-Key':key()},json=body).status_code==428
    assert client.put('/v1/material/products/'+row['id'],headers={'Idempotency-Key':key(),'If-Match':'"'+key()+'"'},json=body).status_code==409
    assert client.get('/v1/material/products?limit=101').status_code==422
    assert client.delete('/v1/material/products/'+row['id']).json()['error']['code']=='material_delete_disabled'


def test_http_file_metadata_binary_headers_versions_and_receipt(env,material_client):
    client=material_client;p=product(env)
    upload=client.post('/v1/material/files',headers={'Idempotency-Key':key()},json=file_body(p).model_dump(mode='json'))
    assert upload.status_code==201,upload.text
    row=upload.json()['data'];url='/v1/material/files/'+row['id']+'/download'
    assert client.get(url,headers={'Idempotency-Key':key()}).status_code==422
    assert client.get(url+'?revision='+row['revision']).status_code==428
    op=key();download=client.get(url+'?revision='+row['revision'],headers={'Idempotency-Key':op})
    assert download.status_code==200 and download.headers['X-File-Id']==row['id']
    assert download.headers['X-Content-Revision']==row['revision'] and download.headers['X-Content-SHA256']==hashlib.sha256(download.content).hexdigest()
    assert download.headers['Content-Type']=='application/pdf' and download.headers['X-Content-Type-Options']=='nosniff'
    assert client.get('/v1/material/operations/'+op).json()['data']['result']['size']==len(download.content)
    updated=client.post('/v1/material/files/'+row['id']+'/versions',headers={'Idempotency-Key':key(),'If-Match':'"'+row['revision']+'"'},json=file_body(p,b'%PDF-1.7\nAnother revision\n%%EOF').model_dump(mode='json'))
    assert updated.status_code==201,updated.text
    assert updated.json()['data']['revision']!=row['revision']
    assert client.get(url+'?revision='+row['revision'],headers={'Idempotency-Key':key()}).content==download.content

def test_existing_relationship_scopes_and_file_type_cannot_be_reassigned(env):
    from verdantrock_material.models import FolderWrite,ProjectWrite
    service,repo,admin,*_=env;p,project,*_=graph(env)
    other=service.write(admin,key(),'project',ProjectWrite(name='Other project',product_id=p['id'],owner_id=admin.employee_id))
    folder=service.write(admin,key(),'folder',FolderWrite(name='Scope',product_id=p['id'],project_id=project['id']))
    with pytest.raises(ValueError,match='project_immutable'):
        service.write(admin,key(),'folder',FolderWrite(name='Scope',product_id=p['id'],project_id=other['id']),folder['id'],folder['revision'])
    file=service.write(admin,key(),'file',file_body(p))
    with pytest.raises(ValueError,match='file_extension_immutable'):
        service.upload_version(admin,key(),file['id'],file['revision'],file_body(p,office_bytes()).model_copy(update={'name':'Evidence.docx'}))

def test_result_preserves_linked_file_revision_after_new_content_version(env):
    from verdantrock_material.models import ResultWrite
    service,repo,admin,*_=env;p,project,_,_,trial,_=graph(env)
    file=service.write(admin,key(),'file',file_body(p,project_id=project['id']))
    result=service.write(admin,key(),'result',ResultWrite(name='Immutable evidence',product_id=p['id'],project_id=project['id'],trial_ids=[trial['id']],file_ids=[file['id']]))
    service.upload_version(admin,key(),file['id'],file['revision'],file_body(p,b'%PDF-1.7\nSubsequent evidence\n%%EOF',project_id=project['id']))
    snapshot=service.get(admin,'result',result['id'])['value']['file_snapshots'][0]
    assert snapshot['revision']==file['revision'] and snapshot['value']['sha256']==file['value']['sha256']
    assert service.download(admin,file['id'],snapshot['revision'])['sha256']==snapshot['value']['sha256']

@pytest.mark.parametrize('extension,content',[
    ('png',b'\x89PNG\r\n\x1a\n'+(13).to_bytes(4,'big')+b'IHDR'+(10000).to_bytes(4,'big')+(10000).to_bytes(4,'big')+b'\x08\x02\x00\x00\x00'+b'\x00'*4+b'\x00\x00\x00\x00IEND'+b'\x00'*4),
    ('jpg',b'\xff\xd8\xff\xc0\x00\x11\x08'+(10000).to_bytes(2,'big')+(10000).to_bytes(2,'big')+b'\x03'+b'\x01\x11\x00'*3+b'\xff\xd9'),
])
def test_image_pixel_budget_rejects_compressed_large_dimensions(env,extension,content):
    service,repo,admin,*_=env;p=product(env)
    with pytest.raises(ValueError,match='image_dimensions_invalid'):
        service.write(admin,key(),'file',file_body(p,content).model_copy(update={'name':'Evidence.'+extension}))
    assert service.list(admin,'file')['total']==0
