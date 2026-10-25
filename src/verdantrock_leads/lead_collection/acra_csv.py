"""Bounded official CSV receipt and independent zero-network processing review.

File integrity is not source authenticity. Unknown values remain transient.
"""
import csv
import codecs
import json
import re
import sqlite3
import tempfile
import time
from contextlib import contextmanager,closing
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from pathlib import Path
from typing import Literal
from uuid import UUID
from pydantic import Field,field_validator
from ..api.auth import ApiError
from ..b2b_sources.models import SafeModel,RightsGrant
from ..b2b_sources.acra.adapter import ACRAAdapter,rights_for,valid_uen
from ..b2b_sources.acra.config import load_acra
from ..b2b_sources.acra.models import DatasetSchema,ACRAEnterprise
from .acra_datastore_schema import DATASET_ID,COLUMNS
from .acra_reception import AcraReception,current_rights
from .contracts import fingerprint

SOURCE_URL=f'https://data.gov.sg/datasets/{DATASET_ID}/view'
LICENSE_URL='https://data.gov.sg/open-data-licence'
MAX_BYTES=128*1024*1024


def registered_asset():
    """Owner-supplied file declaration, not a grant or HTTP provenance claim."""
    return dict(size=45802100,sha256='f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547',
        dataset_id=DATASET_ID,source_url=SOURCE_URL,source_version='2026-10-14',
        downloaded_at='2026-10-25T05:17:00Z',license_url=LICENSE_URL,classification='real_official_csv',
        download_time_precision='minute',basis='owner_confirmed_official_file_D19',
        business_seal_authorized=False,worker_write_authorized=False)


def validate_registered_asset(value):
    """A fresh real receipt must match the independently declared whole file.

    This never reads/promotes an old pending object. Existing legacy receipts
    remain readable, but the legacy unverified classification is not accepted
    for a new real intake.
    """
    meta=value['metadata'];classification=meta['classification']
    if classification=='synthetic_fixture':
        if value['synthetic'] is not True:raise ValueError('csv_origin_mismatch')
        return
    expected=registered_asset()
    if classification!='real_official_csv' or value['synthetic'] is not False:raise ValueError('csv_real_classification_required')
    if value['file_sha256']!=expected['sha256'] or value['bytes']!=expected['size']:raise ValueError('csv_registered_file_mismatch')
    if any(meta[k]!=expected[k] for k in ('dataset_id','source_url','source_version','license_url')):raise ValueError('csv_registered_metadata_mismatch')
    if datetime.fromisoformat(meta['downloaded_at'].replace('Z','+00:00'))!=datetime.fromisoformat(expected['downloaded_at'].replace('Z','+00:00')):
        raise ValueError('csv_registered_metadata_mismatch')


def utcnow():return datetime.now(timezone.utc)


class CsvMetadata(SafeModel):
    dataset_id:Literal[DATASET_ID]=DATASET_ID
    source_url:Literal[SOURCE_URL]=SOURCE_URL
    downloaded_at:datetime
    source_version:str=Field(min_length=1,max_length=200)
    license_url:Literal[LICENSE_URL]=LICENSE_URL
    classification:Literal['synthetic_fixture','user_supplied_official_claim','real_official_csv']

    @field_validator('downloaded_at')
    @classmethod
    def aware(cls,value):
        if value.tzinfo is None or value>utcnow():raise ValueError('csv_download_time')
        return value

    @field_validator('source_version')
    @classmethod
    def version(cls,value):
        if not value.strip() or any(ord(c)<32 for c in value):raise ValueError('csv_declared_version')
        return value


class _Lines:
    def __init__(self,stream):
        self.stream=stream;self.digest=sha256();self.size=0;self.buffer=b'';self.eof=False;self.logical=0
        self.decoder=codecs.getincrementaldecoder('utf-8-sig')('strict')
    def __iter__(self):return self
    def __next__(self):
        while b'\n' not in self.buffer and not self.eof:
            chunk=self.stream.read(65536)
            if type(chunk) is not bytes:raise ValueError('csv_binary_required')
            self.digest.update(chunk);self.size+=len(chunk)
            if self.size>MAX_BYTES:raise ValueError('csv_file_limit')
            if not chunk:self.eof=True
            self.buffer+=chunk
            if len(self.buffer)>131072:raise ValueError('csv_logical_row_limit')
        if not self.buffer:raise StopIteration
        if b'\n' in self.buffer:raw,self.buffer=self.buffer.split(b'\n',1);raw+=b'\n'
        else:raw,self.buffer=self.buffer,b''
        self.logical+=len(raw)
        if self.logical>65536:raise ValueError('csv_logical_row_limit')
        try:return self.decoder.decode(raw,final=self.eof and not self.buffer)
        except UnicodeError:raise ValueError('csv_utf8_required') from None


def inspect_csv(binary_file,metadata,config_dir):
    meta=CsvMetadata.model_validate(metadata);now=utcnow();synthetic=meta.classification=='synthetic_fixture'
    config=load_acra(config_dir);grant=rights_for(config,DATASET_ID)
    if config.ssic_version!='2025':raise ValueError('csv_ssic_version')
    lines=_Lines(binary_file);reader=csv.reader(lines,strict=True)
    stats=dict(scanned=0,valid_candidates=0,invalid=0,inactive_excluded=0,personal_scope_excluded=0,
        out_of_scope=0,duplicates=0,conflicts=0,unknown_columns=0,selected=0,sample_truncated=False,server_total=None)
    selected={};deadline=time.monotonic()+120
    try:
        header=next(reader);lines.logical=0
        if not 1<=len(header)<=128 or len(set(header))!=len(header) or not set(COLUMNS.values())<=set(header):
            raise ValueError('csv_header_invalid')
        indices={k:header.index(k) for k in COLUMNS.values()};stats['unknown_columns']=len(header)-len(indices)
        schema=DatasetSchema(dataset_id=DATASET_ID,name="ACRA Information on Corporate Entities ('C')",columns=COLUMNS)
        adapter=ACRAAdapter(config,synthetic=synthetic)
        # Disk-backed transient identity hashes keep duplicate/conflict tracking bounded.
        with tempfile.TemporaryDirectory(prefix='acra-csv-',dir=Path(config_dir).resolve().parent) as directory:
            with closing(sqlite3.connect(str(Path(directory)/'seen.sqlite3'))) as seen:
                seen.execute('CREATE TABLE seen(uen TEXT PRIMARY KEY,digest TEXT NOT NULL,conflict INTEGER NOT NULL DEFAULT 0,eligible INTEGER NOT NULL DEFAULT 0)')
                for cells in reader:
                    lines.logical=0;stats['scanned']+=1
                    if time.monotonic()>deadline:raise ValueError('csv_time_limit')
                    if stats['scanned']>1000000:raise ValueError('csv_row_limit')
                    if len(cells)>128:raise ValueError('csv_column_limit')
                    if len(cells)!=len(header):stats['invalid']+=1;continue
                    raw={k:cells[i] for k,i in indices.items()}
                    uen=raw['uen'];identity_sha=sha256(uen.encode()).hexdigest();digest=fingerprint(raw)
                    if valid_uen(uen):
                        old=seen.execute('SELECT digest,conflict,eligible FROM seen WHERE uen=?',(identity_sha,)).fetchone()
                        if old:
                            stats['duplicates']+=1
                            if old[0]!=digest:
                                if not old[1]:
                                    stats['conflicts']+=1
                                    stats['valid_candidates']-=old[2]
                                seen.execute('UPDATE seen SET conflict=1 WHERE uen=?',(identity_sha,));selected.pop(uen,None)
                            continue
                        seen.execute('INSERT INTO seen(uen,digest) VALUES(?,?)',(identity_sha,digest))
                    if raw['primary_ssic_code']!='23951' or raw['entity_type_description']!='Local Company':
                        stats['out_of_scope']+=1;continue
                    rows,counts=adapter.parse_page(dict(success=True,result=dict(resource_id=DATASET_ID,
                        fields=[dict(id=k) for k in COLUMNS.values()],records=[raw])),schema,
                        side='primary',code='23951',limit=1,offset=0,observed_at=now)
                    for k in ('invalid','inactive_excluded','personal_scope_excluded'):stats[k]+=counts[k]
                    if not rows:continue
                    record=rows[0];current_rights(record,grant,config);stats['valid_candidates']+=1
                    seen.execute('UPDATE seen SET eligible=1 WHERE uen=?',(identity_sha,))
                    if len(selected)<10:selected[uen]=raw
                    else:stats['sample_truncated']=True
                seen.commit()
        stats['selected']=len(selected)
        rows=sorted(selected.values(),key=lambda r:r['uen'])
        return dict(protocol='official_csv_file',synthetic=synthetic,source_version='csv-observation-sha256:'+lines.digest.hexdigest(),
            declared_source_version=meta.source_version,file_sha256=lines.digest.hexdigest(),projection_sha256=fingerprint(rows),
            bytes=lines.size,statistics=stats,rows=rows,metadata=meta.model_dump(mode='json'),observed_at=now.isoformat(),
            retention_until=min(now+timedelta(days=30),grant.expires_at or now+timedelta(days=30)).isoformat(),
            grant=grant.model_dump(mode='json'),source_authenticity='synthetic_fixture' if synthetic else 'pending_independent_review',
            external_requests=0,production_authorized=False)
    except (csv.Error,StopIteration,UnicodeError):raise ValueError('csv_format_invalid') from None


def _admin(management,actor,con):
    management._actor(con,actor,admin=True)
    if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)


def _receive_csv(management,actor,key,*,stream,metadata,config_dir):
    with management.connect() as con:_admin(management,actor,con)
    value=inspect_csv(stream,metadata,config_dir)
    validate_registered_asset(value)
    natural='acra-csv:'+fingerprint(dict(file=value['file_sha256'],classification=value['metadata']['classification'],
        dataset_id=value['metadata']['dataset_id'],declared_source_version=value['declared_source_version']))
    # Server observation time is excluded from command identity, preserving retry receipts.
    command=dict(file_sha256=value['file_sha256'],metadata=value['metadata'])
    def work(con,row):
        _admin(management,actor,con);_pending_records(value,config_dir)
        return management._insert(con,'acra_csv_pending',actor.employee_id,dict(payload=value,sha256=fingerprint(value)),natural=natural)
    return management._command(actor,key,None,'acra_csv_pending',None,command,work,admin=True)


def receive_csv(management,actor,key,*,stream,metadata,config_dir):
    try:return _receive_csv(management,actor,key,stream=stream,metadata=metadata,config_dir=config_dir)
    except ValueError:
        with management.connect(True) as con:
            _admin(management,actor,con)
            management._audit(con,actor.employee_id,None,'acra_csv_validation','invalid_csv')
        raise


def csv_receipt(management,actor,key):
    if not isinstance(key,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',key):raise ApiError('invalid_input',422)
    with management.connect() as con:
        _admin(management,actor,con)
        old=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',(actor.employee_id,key)).fetchone()
        if old is None:return dict(state='not_found',operation_id=key)
        row=json.loads(old[0])
        if row.get('kind') not in {'acra_csv_pending','acra_observation_seal'} or row.get('owner')!=actor.employee_id:raise ApiError('not_found',404)
        v=row['value'];p=v['payload']
        return dict(state='completed',operation_id=key,pending_id=row['id'] if row['kind']=='acra_csv_pending' else None,
            capture_id=row['id'] if row['kind']=='acra_observation_seal' else None,sha256=v['sha256'],synthetic=p['synthetic'],
            file_sha256=p.get('file_sha256',p.get('csv_evidence',{}).get('file_sha256')))


def _pending(management,identity,con=None):
    row=management.get(str(UUID(str(identity))),con=con);value=row['value']
    if row['kind']!='acra_csv_pending' or row['revision']!='0' or fingerprint(value['payload'])!=value['sha256']:raise ValueError('csv_pending_changed')
    return row,value['payload']


def _pending_records(value,config_dir):
    config=load_acra(config_dir);grant=RightsGrant.model_validate(value['grant']);now=utcnow()
    if now>=datetime.fromisoformat(value['retention_until']):raise ValueError('csv_retention_expired')
    if value['projection_sha256']!=fingerprint(value['rows']):raise ValueError('csv_projection_changed')
    schema=DatasetSchema(dataset_id=DATASET_ID,name="ACRA Information on Corporate Entities ('C')",columns=COLUMNS)
    adapter=ACRAAdapter(config,synthetic=value['synthetic']);records=[]
    for raw in value['rows']:
        if set(raw)!=set(COLUMNS.values()):raise ValueError('csv_projection_fields')
        rows,_=adapter.parse_page(dict(success=True,result=dict(resource_id=DATASET_ID,
            fields=[dict(id=k) for k in COLUMNS.values()],records=[raw])),schema,side='primary',code='23951',limit=1,offset=0,
            observed_at=datetime.fromisoformat(value['observed_at']))
        if len(rows)!=1 or raw['entity_type_description']!='Local Company':raise ValueError('csv_projection_invalid')
        r=rows[0];r.source_version=value['source_version'];current_rights(r,grant,config);records.append(r)
    return records,grant,config


def processing_sha():
    from .acra_projection import processing_sha as existing_sha
    return sha256((existing_sha()+Path(__file__).read_text(encoding='utf-8')+
        ''.join(Path(__file__).parents[1].joinpath(name).read_text(encoding='utf-8') for name in
            ('worker/csv_acra_provider.py','worker/batch_commit.py','worker/service.py','lead_collection/provider_protocol.py'))).encode()).hexdigest()


def _subject(row,value,config_dir):
    records,grant,config=_pending_records(value,config_dir)
    return dict(version=1,kind='acra_csv_business_review',pending_id=row['id'],pending_sha256=row['value']['sha256'],
        synthetic=value['synthetic'],source_version=value['source_version'],file_sha256=value['file_sha256'],
        projection_sha256=value['projection_sha256'],metadata=value['metadata'],received_at=value['observed_at'],
        retention_until=value['retention_until'],rights_sha256=fingerprint(grant.model_dump(mode='json')),
        processing_code_sha256=processing_sha(),configuration_sha256=fingerprint(config.model_dump(mode='json')))


def csv_review_subject(management,actor,pending_id,config_dir):
    with management.connect() as con:
        _admin(management,actor,con);row,value=_pending(management,pending_id,con)
        subject=_subject(row,value,config_dir)
    return dict(subject=subject,sha256=fingerprint(subject),source_version=subject['source_version'],can_seal=False,
        approval_installed=False,worker_authorized=False)


def csv_authority(management,sealed_by,subject,authorization_id,revision,*,con,config_dir):
    row,value=_pending(management,subject['pending_id'],con)
    if subject!=_subject(row,value,config_dir):raise ValueError('csv_review_subject_changed')
    approval=management.get(str(UUID(str(authorization_id))),con=con);v=approval['value'];request=v.get('request',{});now=utcnow()
    if approval['revision']!=str(revision):raise ApiError('revision_conflict',409)
    try:
        scope=request['scope'];start=datetime.fromisoformat(request['valid_from']);end=datetime.fromisoformat(request['valid_until'])
        received=datetime.fromisoformat(subject['received_at']);created=datetime.fromisoformat(approval['created_at']);decided=datetime.fromisoformat(v['decided_at'])
        if (approval['kind']!='authorization_request' or v.get('status')!='approved_non_executable' or v.get('reviewer')!=sealed_by
            or approval['owner']==sealed_by or request.get('kind')!='one_time' or scope.get('country_code')!='SG'
            or scope.get('providers')!=['sg_acra'] or scope.get('purposes')!=['registry_identity']
            or scope.get('industries')!=['ready_mix_concrete_manufacturer'] or request.get('source_version')!=subject['source_version']
            or request.get('license_reference')!='acra-csv-review-sha256:'+fingerprint(subject)
            or any(type(request.get(k)) is not int or request[k]!=0 for k in ('maximum_requests','maximum_daily_requests','maximum_cost_microusd'))
            or not received<=created<=decided<=now or not received<=start<=now<end or end>start+timedelta(hours=1)):
            raise ValueError('csv_review_required')
        for identity in (approval['owner'],sealed_by):
            e=management.get(identity,con=con)
            if (e['kind']!='employee' or not e['value']['enabled'] or 'SG' not in e['value']['countries']
                or identity==sealed_by and e['value']['role']!='admin'):raise ValueError('csv_reviewer_invalid')
    except (KeyError,TypeError):raise ValueError('csv_review_required') from None


def _receive_reviewed_csv(management,actor,key,*,pending_id,authorization_id,authorization_revision,config_dir):
    with management.connect() as con:
        _admin(management,actor,con)
    def work(con,_):
        _admin(management,actor,con)
        row,value=_pending(management,pending_id,con);subject=_subject(row,value,config_dir)
        csv_authority(management,actor.employee_id,subject,authorization_id,authorization_revision,con=con,config_dir=config_dir)
        records,grant,_config=_pending_records(value,config_dir)
        if not records:raise ValueError('csv_no_candidates')
        payload=dict(version=1,protocol='official_csv_reviewed',origin='synthetic_reviewed_csv' if value['synthetic'] else 'reviewed_user_supplied_official_csv',
            synthetic=value['synthetic'],source_version=value['source_version'],dataset_id=DATASET_ID,source_request_id=row['id'],
            captured_at=value['observed_at'],retention_until=value['retention_until'],review_subject=subject,
            csv_review=dict(authorization_id=str(authorization_id),revision=str(authorization_revision),subject_sha256=fingerprint(subject)),
            csv_evidence={k:value[k] for k in ('file_sha256','projection_sha256','bytes','metadata','source_authenticity')},
            sealed_by=actor.employee_id,rows=[dict(registry=r.model_dump(mode='json'),grant=grant.model_dump(mode='json')) for r in records],
            statistics=value['statistics'],new_real_collection=not value['synthetic'],external_requests_by_reception=0,production_authorized=False)
        return management._insert(con,'acra_observation_seal',actor.employee_id,dict(payload=payload,sha256=fingerprint(payload)),natural='acra-reviewed-csv:'+row['id'])
    return management._command(actor,key,None,'acra_csv_reviewed',None,dict(pending_id=str(pending_id),authorization_id=str(authorization_id),
        authorization_revision=str(authorization_revision)),work,admin=True)


def receive_reviewed_csv(management,actor,key,*,pending_id,authorization_id,authorization_revision,config_dir):
    try:return _receive_reviewed_csv(management,actor,key,pending_id=pending_id,authorization_id=authorization_id,
        authorization_revision=authorization_revision,config_dir=config_dir)
    except ValueError:
        with management.connect(True) as con:
            _admin(management,actor,con)
            management._audit(con,actor.employee_id,None,'acra_csv_review_validation','invalid_csv_review')
        raise


class CsvReception(AcraReception):
    def _payload(self):
        value=super()._payload()
        if value['payload'].get('protocol')!='official_csv_reviewed':raise ValueError('csv_protocol_required')
        return value

    def _validate(self,con):
        p=self._payload()['payload'];review=p['csv_review']
        if fingerprint(p['review_subject'])!=review['subject_sha256']:raise ValueError('csv_subject_changed')
        csv_authority(self.management,p['sealed_by'],p['review_subject'],review['authorization_id'],review['revision'],con=con,config_dir=self.config_dir)
        config=load_acra(self.config_dir)
        for row in p['rows']:
            r,g=ACRAEnterprise.model_validate(row['registry']),RightsGrant.model_validate(row['grant'])
            if r.synthetic!=p['synthetic']:raise ValueError('csv_source_changed')
            current_rights(r,g,config)
        return p

    @contextmanager
    def admission_guard(self):
        with self.management.connect(True) as con:
            self._validate(con);self._admission_con=con
            try:yield
            finally:self._admission_con=None

    def _rows(self):
        try:
            if getattr(self,'_admission_con',None) is not None:p=self._validate(self._admission_con)
            else:
                with self.management.connect() as con:p=self._validate(con)
        except ApiError:raise ValueError('csv_approval_changed') from None
        for row in p['rows']:yield ACRAEnterprise.model_validate(row['registry']),RightsGrant.model_validate(row['grant'])
