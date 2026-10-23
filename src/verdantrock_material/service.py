"""Material application rules, transactions, authority and bounded scientific records."""
import base64
import binascii
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import PurePosixPath
import re
import stat
import unicodedata
from uuid import UUID, uuid4
import zipfile
import xml.etree.ElementTree as ET
from .models import MODELS, FileMetadataWrite, FileUpload

MAX_FILE=5*1024*1024
MAX_RESPONSE=384*1024
MEDIA={'pdf':'application/pdf','docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','png':'image/png','jpg':'image/jpeg','jpeg':'image/jpeg'}

def now():return datetime.now(timezone.utc).isoformat()
def encoded(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def uuid(value):return str(UUID(str(value)))
def bounded(value):
    if len(encoded(value).encode('utf-8'))>MAX_RESPONSE:raise ValueError('response_scope_too_large')
    return value

def page(rows,offset=0,limit=50):
    if not 0<=offset<=10000 or not 1<=limit<=100:raise ValueError('pagination_invalid')
    result=[];size=0
    for row in rows[offset:offset+limit]:
        length=len(encoded(row).encode('utf-8'))+1
        if size+length>MAX_RESPONSE:
            if not result:raise ValueError('response_scope_too_large')
            break
        result.append(row);size+=length
    consumed=offset+len(result)
    return dict(items=result,total=len(rows),next_offset=consumed if consumed<len(rows) else None,partial=False)


def filename_type(name):
    if not name or len(name)>180 or name!=name.strip() or any(unicodedata.category(c) in {'Cc','Cf','Cs'} for c in name) or any(c in name for c in '/\\:*?"<>|') or name in {'.','..'} or name.endswith(('.', ' ')):
        raise ValueError('filename_invalid')
    # Exactly one extension prevents disguised executables and ambiguous suffixes.
    if name.count('.')!=1 or not name.rsplit('.',1)[0].strip() or name.split('.',1)[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:raise ValueError('filename_invalid')
    extension=name.rsplit('.',1)[1].lower()
    if extension not in MEDIA:raise ValueError('file_type_unsupported')
    return extension


def validate_office(content,extension):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries=archive.infolist()
            if len(entries)>1000:raise ValueError('file_archive_unsafe')
            names=set();total=0
            for entry in entries:
                name=entry.filename;parts=PurePosixPath(name).parts;fold=name.casefold()
                total+=entry.file_size
                if not name or '\\' in name or name.startswith('/') or ':' in name or '..' in parts or fold in names or entry.compress_type not in {zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED} or entry.flag_bits&1 or stat.S_ISLNK(entry.external_attr>>16) or total>20*1024*1024 or entry.file_size>8*1024*1024 or entry.file_size>max(entry.compress_size,1)*100:
                    raise ValueError('file_archive_unsafe')
                names.add(fold)
                if any(token in fold for token in ('vbaproject','macro','activex','embeddings/','externallinks/')) or fold.endswith(('.exe','.dll','.bin','.js','.vbs','.ps1')):raise ValueError('file_active_content_forbidden')
                data=archive.read(entry)
                if len(data)!=entry.file_size:raise ValueError('file_archive_unsafe')
                if name.endswith(('.xml','.rels')):
                    if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():raise ValueError('file_archive_unsafe')
                    tree=ET.fromstring(data)
                    for node in tree.iter():
                        if node.attrib.get('TargetMode','').lower()=='external' or 'macroenabled' in str(node.attrib).lower():raise ValueError('file_active_content_forbidden')
            main='word/document.xml' if extension=='docx' else 'xl/workbook.xml'
            if '[content_types].xml' not in names or main not in names:raise ValueError('file_signature_invalid')
            content_types=archive.read('[Content_Types].xml').decode('utf-8')
            required='wordprocessingml.document.main+xml' if extension=='docx' else 'spreadsheetml.sheet.main+xml'
            if required not in content_types:raise ValueError('file_signature_invalid')
    except (zipfile.BadZipFile,ET.ParseError,UnicodeError,RuntimeError,KeyError,NotImplementedError) as error:raise ValueError('file_archive_unsafe') from error



def check_image_dimensions(content,extension):
    """Read bounded headers only; this is a resource budget, not a malware scan."""
    if extension=='png':
        if content[8:12]!=b'\x00\x00\x00\x0d':raise ValueError('file_signature_invalid')
        width=int.from_bytes(content[16:20],'big');height=int.from_bytes(content[20:24],'big')
    else:
        position=2;width=height=0
        frames={0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf}
        while position<len(content)-1:
            if content[position]!=0xff:raise ValueError('file_signature_invalid')
            while position<len(content) and content[position]==0xff:position+=1
            if position>=len(content):raise ValueError('file_signature_invalid')
            marker=content[position];position+=1
            if marker in {0xda,0xd9}:break
            if marker in {0x01,*range(0xd0,0xd8)}:continue
            if position+2>len(content):raise ValueError('file_signature_invalid')
            length=int.from_bytes(content[position:position+2],'big')
            if length<2 or position+length>len(content):raise ValueError('file_signature_invalid')
            if marker in frames:
                if length<8:raise ValueError('file_signature_invalid')
                height=int.from_bytes(content[position+3:position+5],'big')
                width=int.from_bytes(content[position+5:position+7],'big');break
            position+=length
    if not 0<width<=10000 or not 0<height<=10000 or width*height>40000000:raise ValueError('image_dimensions_invalid')


def decode_file(value):
    extension=filename_type(value['name'])
    try:content=base64.b64decode(value['content_base64'],validate=True)
    except (ValueError,binascii.Error) as error:raise ValueError('file_encoding_invalid') from error
    if not 1<=len(content)<=MAX_FILE:raise ValueError('file_size_invalid')
    if len(content)!=value['size'] or hashlib.sha256(content).hexdigest()!=value['sha256']:raise ValueError('file_integrity_mismatch')
    if extension=='pdf':
        if not content.startswith(b'%PDF-') or b'%%EOF' not in content[-1024:]:raise ValueError('file_signature_invalid')
        if re.search(rb'/(JavaScript|JS|Launch|EmbeddedFile|OpenAction|AA)\b',content,re.I):raise ValueError('file_active_content_forbidden')
    elif extension=='png':
        if not content.startswith(b'\x89PNG\r\n\x1a\n') or len(content)<33 or content[12:16]!=b'IHDR' or b'IEND' not in content[-16:]:raise ValueError('file_signature_invalid')
    elif extension in {'jpg','jpeg'}:
        if not content.startswith(b'\xff\xd8\xff') or not content.endswith(b'\xff\xd9'):raise ValueError('file_signature_invalid')
    else:validate_office(content,extension)
    if extension in {'png','jpg','jpeg'}:check_image_dimensions(content,extension)
    return content,MEDIA[extension]


class MaterialService:
    def __init__(self,repository,*,employee_directory=None):
        self.repository=repository;self.employee_directory=employee_directory

    @staticmethod
    def _role(actor,write=False):
        if actor.role not in ({'admin','researcher'} if write else {'admin','researcher','readonly'}):raise ValueError('material_forbidden')

    def employees(self,actor):
        self._role(actor)
        if self.employee_directory is None:raise ValueError('employee_directory_unavailable')
        result=[]
        for row in self.employee_directory(actor):
            value=row.get('value',row)
            if value.get('enabled') and value.get('role') in {'admin','researcher'}:
                result.append(dict(id=uuid(row['id']),display_name=value.get('display_name',''),role=value['role']))
        return bounded(dict(items=result,total=len(result),next_offset=None,partial=False))

    def _owner(self,actor,identity):
        if uuid(identity) not in {row['id'] for row in self.employees(actor)['items']}:raise ValueError('owner_invalid')

    def _get(self,con,kind,identity):
        if kind not in MODELS:raise ValueError('kind_invalid')
        row=self.repository.get(con,uuid(identity))
        if row is None or row['kind']!=kind:raise ValueError('not_found')
        return row

    def get(self,actor,kind,identity):
        self._role(actor)
        with self.repository.connect() as con:return bounded(self._get(con,kind,identity))

    def list(self,actor,kind,*,product_id=None,project_id=None,text='',offset=0,limit=50):
        self._role(actor)
        if kind not in MODELS:raise ValueError('kind_invalid')
        if len(text)>300:raise ValueError('text_invalid')
        product_id=uuid(product_id) if product_id else None;project_id=uuid(project_id) if project_id else None
        with self.repository.connect() as con:
            rows=[]
            for row in self.repository.rows(con,kind):
                value=row['value']
                if product_id and (row['id'] if kind=='product' else value.get('product_id'))!=product_id:continue
                if project_id and (row['id'] if kind=='project' else value.get('project_id'))!=project_id:continue
                if text and text.casefold() not in encoded(value).casefold():continue
                rows.append(row)
            return page(rows,offset,limit)

    def history(self,actor,kind,identity,offset=0,limit=50):
        self._role(actor)
        with self.repository.connect() as con:
            self._get(con,kind,identity)
            rows=[]
            for event in con.execute('SELECT h.snapshot,a.actor,a.action,a.at FROM material_history h JOIN material_audit a ON a.target=h.id AND a.revision=h.revision AND a.action!=? WHERE h.id=? ORDER BY h.at,h.revision',('file.download',uuid(identity))):
                rows.append(dict(json.loads(event['snapshot']),actor=event['actor'],action=event['action'],at=event['at']))
            return page(rows,offset,limit)

    def stats(self,actor):
        self._role(actor)
        with self.repository.connect() as con:
            counts={kind:con.execute('SELECT count(*) FROM material_objects WHERE kind=?',(kind,)).fetchone()[0] for kind in MODELS}
            projects=self.repository.rows(con,'project');plans=self.repository.rows(con,'plan');files=self.repository.rows(con,'file')
            return dict(counts=counts,active_projects=sum(r['value']['status']=='active' for r in projects),open_plans=sum(r['value']['status'] in {'active','planned','on_hold'} for r in plans),file_bytes=sum(r['value']['size'] for r in files))

    def _receipt_access(self,con,actor,result):
        self._role(actor)
        self._get(con,'file' if result['kind']=='file_download' else result['kind'],result['id'])

    def operation(self,actor,key):
        self._role(actor);key=uuid(key)
        with self.repository.connect() as con:
            row=con.execute('SELECT result FROM material_receipts WHERE actor=? AND operation_id=?',(actor.employee_id,key)).fetchone()
            if row is None:return None
            result=json.loads(row['result']);self._receipt_access(con,actor,result)
            return dict(status='committed',operation_id=key,result=result)

    def _command(self,actor,key,action,body,work,*,read=False):
        self._role(actor,write=not read);key=uuid(key)
        digest=hashlib.sha256(encoded([action,body]).encode()).hexdigest()
        with self.repository.connect(True) as con:
            previous=con.execute('SELECT digest,result FROM material_receipts WHERE actor=? AND operation_id=?',(actor.employee_id,key)).fetchone()
            if previous:
                if previous['digest']!=digest:raise ValueError('idempotency_conflict')
                result=json.loads(previous['result']);self._receipt_access(con,actor,result);return result
            result=bounded(dict(work(con),operation_id=key))
            con.execute('INSERT INTO material_receipts VALUES(?,?,?,?,?)',(actor.employee_id,key,digest,encoded(result),now()))
            return result

    def _save(self,con,actor,kind,value,old=None,content=None):
        stamp=now();row=dict(id=old['id'] if old else str(uuid4()),kind=kind,revision=str(uuid4()),value=value,created_at=old['created_at'] if old else stamp,updated_at=stamp)
        if content is not None:
            value['blob_revision']=row['revision']
            con.execute('INSERT INTO material_blobs VALUES(?,?,?,?,?)',(row['id'],row['revision'],content,value['sha256'],value['size']))
        bounded(row);self.repository.save(con,row)
        con.execute('INSERT INTO material_audit(actor,target,action,revision,at) VALUES(?,?,?,?,?)',(actor.employee_id,row['id'],kind+('.update' if old else '.create'),row['revision'],stamp))
        return row

    def _references(self,con,actor,kind,value,old=None):
        if value.get('owner_id'):self._owner(actor,value['owner_id'])
        if kind=='product':return
        self._get(con,'product',value['product_id'])
        if old and value['product_id']!=old['value']['product_id']:raise ValueError('product_immutable')
        if old and value.get('project_id')!=old['value'].get('project_id'):raise ValueError('project_immutable')
        if value.get('project_id'):
            project=self._get(con,'project',value['project_id'])
            if project['value']['product_id']!=value['product_id']:raise ValueError('product_reference_mismatch')
        if kind=='folder' and value.get('parent_id'):
            seen={old['id']} if old else set();parent_id=value['parent_id']
            while parent_id:
                if parent_id in seen:raise ValueError('folder_cycle')
                seen.add(parent_id);parent=self._get(con,'folder',parent_id)
                if parent['value']['product_id']!=value['product_id'] or parent['value'].get('project_id')!=value.get('project_id'):raise ValueError('folder_scope_mismatch')
                parent_id=parent['value'].get('parent_id')
        if kind=='plan':
            for task in value['tasks']:
                self._owner(actor,task['owner_id'])
                if not value['start_date']<=task['start_date']<=task['due_date']<=value['due_date']:raise ValueError('task_date_outside_plan')
        if kind=='trial':
            if old:
                for field in ('project_id','template_id','formula_id'):
                    if value[field]!=old['value'][field]:raise ValueError('trial_reference_immutable')
                template=old['value']['template_snapshot'];formula=old['value']['formula_snapshot']
            else:
                template=self._get(con,'template',value['template_id']);formula=self._get(con,'formula',value['formula_id'])
            if any(r['value']['product_id']!=value['product_id'] for r in (template,formula)):raise ValueError('product_reference_mismatch')
            metrics={m['code']:m for m in template['value']['metrics']};measurements=value['measurements']
            if len(measurements)!=len(metrics) or {m['code'] for m in measurements}!=set(metrics):raise ValueError('measurement_contract_mismatch')
            if any(any(m[field]!=metrics[m['code']][field] for field in ('unit','method','standard_version','conditions')) for m in measurements):raise ValueError('measurement_contract_mismatch')
            value.update(template_snapshot=template,formula_snapshot=formula)
        if kind=='result':
            if len(set(value['trial_ids']))!=len(value['trial_ids']) or len(set(value['file_ids']))!=len(value['file_ids']):raise ValueError('reference_duplicate')
            trials=[self._linked(con,'trial',identity,value) for identity in value['trial_ids']]
            files=[self._linked(con,'file',identity,value) for identity in value['file_ids']]
            if value['comparison_requested']:
                if len(trials)<2:raise ValueError('comparison_requires_two_trials')
                contracts=[sorted([{k:v for k,v in m.items() if k!='value'} for m in trial['value']['measurements']],key=lambda m:m['code']) for trial in trials]
                if any(contract!=contracts[0] for contract in contracts[1:]):raise ValueError('comparison_contract_mismatch')
            value['trial_snapshots']=trials
            value['file_snapshots']=files
        if kind=='file':
            for field,reference_kind in [('folder_id','folder'),('trial_id','trial'),('result_id','result')]:
                if value.get(field):self._linked(con,reference_kind,value[field],value)

    def _linked(self,con,kind,identity,value):
        row=self._get(con,kind,identity)
        if row['value']['product_id']!=value['product_id']:raise ValueError('product_reference_mismatch')
        if row['value'].get('project_id')!=value.get('project_id'):raise ValueError('project_reference_mismatch')
        return row

    def write(self,actor,key,kind,body,identity=None,revision=None):
        self._role(actor,True)
        if kind not in MODELS:raise ValueError('kind_invalid')
        model=FileUpload if kind=='file' and identity is None else MODELS[kind]
        value=model.model_validate(body.model_dump(mode='json') if hasattr(body,'model_dump') else body).model_dump(mode='json')
        if identity:identity=uuid(identity)
        def work(con):
            old=self._get(con,kind,identity) if identity else None
            if old and revision!=old['revision']:raise ValueError('revision_conflict')
            v=json.loads(encoded(value));self._references(con,actor,kind,v,old)
            content=None
            if kind=='file':
                if old:
                    if filename_type(v['name'])!=filename_type(old['value']['name']):raise ValueError('file_extension_immutable')
                    v.update({field:old['value'][field] for field in ('size','sha256','media_type','blob_revision')})
                else:
                    content,media=decode_file(v);v.pop('content_base64');v['media_type']=media
            return self._save(con,actor,kind,v,old,content)
        return self._command(actor,key,kind+'.write',[identity,revision,value],work)

    def upload_version(self,actor,key,identity,revision,body):
        self._role(actor,True);identity=uuid(identity)
        value=FileUpload.model_validate(body.model_dump(mode='json') if hasattr(body,'model_dump') else body).model_dump(mode='json')
        def work(con):
            old=self._get(con,'file',identity)
            if revision!=old['revision']:raise ValueError('revision_conflict')
            v=json.loads(encoded(value));self._references(con,actor,'file',v,old)
            if filename_type(v['name'])!=filename_type(old['value']['name']):raise ValueError('file_extension_immutable')
            content,media=decode_file(v);v.pop('content_base64');v['media_type']=media
            return self._save(con,actor,'file',v,old,content)
        return self._command(actor,key,'file.version',[identity,revision,value],work)

    def _download(self,con,identity,revision=None):
        row=self._get(con,'file',identity)
        if revision:
            found=con.execute('SELECT snapshot FROM material_history WHERE id=? AND revision=?',(identity,uuid(revision))).fetchone()
            if found is None:raise ValueError('not_found')
            row=json.loads(found['snapshot'])
        value=row['value'];blob=con.execute('SELECT * FROM material_blobs WHERE file_id=? AND revision=?',(identity,value['blob_revision'])).fetchone()
        if blob is None or len(blob['content'])!=value['size'] or blob['size']!=value['size'] or blob['sha256']!=value['sha256'] or hashlib.sha256(blob['content']).hexdigest()!=value['sha256']:raise ValueError('file_integrity_mismatch')
        return dict(content=bytes(blob['content']),name=value['name'],media_type=value['media_type'],sha256=value['sha256'],size=value['size'],revision=row['revision'])

    def download(self,actor,identity,revision=None,operation_id=None):
        self._role(actor);identity=uuid(identity)
        if operation_id:
            # Capture an exact immutable version; receipt stores only safe metadata.
            if revision is None:raise ValueError('download_revision_required')
            revision=uuid(revision)
            def work(con):
                value=self._download(con,identity,revision)
                con.execute('INSERT INTO material_audit(actor,target,action,revision,at) VALUES(?,?,?,?,?)',(actor.employee_id,identity,'file.download',revision,now()))
                return dict(kind='file_download',id=identity,revision=revision,sha256=value['sha256'],size=value['size'])
            receipt=self._command(actor,operation_id,'file.download',[identity,revision],work,read=True)
        with self.repository.connect() as con:result=self._download(con,identity,revision)
        if operation_id:result['operation_id']=receipt['operation_id']
        return result
