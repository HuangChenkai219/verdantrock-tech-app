"""Bounded Datastore envelope validation and value-free diagnostics.

data.gov.sg's CkanDatastoreSearch requires success/result/resource_id/fields/
records. Field dictionary extensions and extra columns are NOT business rights.
Never log remote values (including arbitrary keys or type labels).
"""
from hashlib import sha256
import json

DATASET_ID='d_c0650f23e94c42e7a20921f4c5b75c24'
COLUMNS=dict(uen='uen',company_name='entity_name',entity_type='entity_type_description',
    registration_status='entity_status_description',incorporation_date='registration_incorporation_date',primary_ssic_code='primary_ssic_code')
KNOWN_KEYS=set(COLUMNS.values())|{'_id','success','result','help','error','resource_id','fields','records','limit','offset','total','_links',
    'total_was_estimated','include_total','filters','q','sort','id','type','info'}
KNOWN_TYPES={'text','varchar','bpchar','int','int2','int4','int8','integer','bigint','numeric','float','float4','float8','bool',
    'boolean','date','timestamp','timestamptz','time','json','jsonb'}


def json_type(value):
    return {dict:'object',list:'array',str:'string',int:'integer',float:'number',bool:'boolean',type(None):'null'}.get(type(value),'invalid')


def names(keys):
    keys=list(keys)
    return dict(known=sorted(k for k in keys if k in KNOWN_KEYS),unknown_count=sum(k not in KNOWN_KEYS for k in keys))


def structure(value):
    """Only fixed known vocabulary survives; unknown names/types become counts.

    Even a column NAME or type label can contain a credential or personal data.
    Deliberately omit unknown labels rather than hashing low-entropy identifiers.
    """
    output=dict(top_type=json_type(value),top_keys=names(value) if type(value) is dict else names([]))
    result=value.get('result') if type(value) is dict else None
    output.update(result_type=json_type(result),result_keys=names(result) if type(result) is dict else names([]))
    if type(result) is not dict:return output
    output['optional_presence']={k:k in result for k in ('limit','total','_links','offset')}
    fields=result.get('fields');records=result.get('records')
    output.update(fields_type=json_type(fields),records_type=json_type(records))
    if type(fields) is list:
        output['field_descriptors']=[dict(position=i,shape=json_type(f),
            id=f.get('id') if type(f) is dict and type(f.get('id')) is str and f['id'] in KNOWN_KEYS else 'redacted_or_invalid',
            declared_type=f.get('type') if type(f) is dict and type(f.get('type')) is str and f['type'] in KNOWN_TYPES else 'absent_or_redacted',
            type_shape=json_type(f.get('type')) if type(f) is dict else 'absent') for i,f in enumerate(fields[:64])]
        output['field_count']=len(fields)
    if type(records) is list:
        output['record_count']=len(records)
        output['record_shapes']=[dict(position=i,shape=json_type(r),keys=names(r) if type(r) is dict else names([])) for i,r in enumerate(records[:10])]
    return output


class DatastoreValidationError(ValueError):
    def __init__(self,code,check_id,path,actual,*,raw,value=None,layer='protocol',official_schema_valid=False):
        super().__init__(code)
        self.check_id=check_id;self.path=path;self.layer=layer
        self.diagnostic=dict(version=1,check_id=check_id,path=path,layer=layer,actual_type=json_type(actual),
            official_schema_valid=official_schema_valid,wire_sha256=sha256(raw).hexdigest(),response_bytes=len(raw),**structure(value))


def official_base_schema(value):
    """The published OpenAPI required shapes, separately from local scope rules."""
    if type(value) is not dict or type(value.get('success')) is not bool:return False
    result=value.get('result')
    if type(result) is not dict or type(result.get('resource_id')) is not str:return False
    if any(type(result.get(k)) is not list or any(type(x) is not dict for x in result[k]) for k in ('fields','records')):return False
    if any(k in result and type(result[k]) is not int for k in ('limit','total')):return False
    if '_links' in result:
        links=result['_links']
        if type(links) is not dict or any(k in links and type(links[k]) is not str for k in ('start','next')):return False
    return True


def validate_envelope(raw):
    """No business projection or qualification; no network or persistence."""
    def fail(check,path,actual,value=None,code='datastore_schema_or_limit'):
        raise DatastoreValidationError(code,check,path,actual,raw=raw if type(raw) is bytes else b'',value=value,
            official_schema_valid=official_base_schema(value))
    if type(raw) is not bytes or not 0<len(raw)<=262144:fail('S000','$',raw,code='capture_limit')
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise ValueError
            result[k]=v
        return result
    def reject_constant(_):raise ValueError
    try:value=json.loads(raw.decode('utf-8'),object_pairs_hook=unique,parse_constant=reject_constant)
    except (ValueError,UnicodeError,RecursionError):
        invalid=object();fail('S001','$',invalid,value=invalid,code='datastore_response_format')
    if type(value) is not dict:fail('S001','$',value,value=value,code='datastore_response_format')
    if type(value.get('success')) is not bool or value['success'] is not True:fail('S002','$.success',value.get('success'),value)
    result=value.get('result')
    if type(result) is not dict:fail('S003','$.result',result,value,code='datastore_response_format')
    if type(result.get('resource_id')) is not str or result['resource_id']!=DATASET_ID:
        fail('S004','$.result.resource_id',result.get('resource_id'),value)
    fields=result.get('fields')
    if type(fields) is not list or len(fields)>64:fail('S005','$.result.fields',fields,value)
    ids=[]
    for i,field in enumerate(fields):
        if type(field) is not dict or type(field.get('id')) is not str or not 0<len(field['id'])<=128:
            fail('S006',f'$.result.fields[{i}]',field,value)
        # Published fields items are open objects. A descriptor's optional type
        # metadata is not a row value or an authorization input; ignore it even
        # when its representation changes. id and business row types stay strict.
        ids.append(field['id'])
    if len(set(ids))!=len(ids):fail('S006','$.result.fields',fields,value)
    records=result.get('records')
    if type(records) is not list or len(records)>10:fail('S007','$.result.records',records,value)
    for i,row in enumerate(records):
        if type(row) is not dict:fail('S007',f'$.result.records[{i}]',row,value)
        if set(row)-set(ids):fail('S008',f'$.result.records[{i}]',row,value,code='datastore_filter_or_identity')
    if 'limit' in result and (type(result['limit']) is not int or not len(records)<=result['limit']<=10):
        fail('S009','$.result.limit',result['limit'],value)
    if 'total' in result and (type(result['total']) is not int or result['total']<len(records)):
        fail('S010','$.result.total',result['total'],value)
    if '_links' in result:
        links=result['_links']
        if type(links) is not dict:fail('S011','$.result._links',links,value)
        if any(k in links and type(links[k]) is not str for k in ('start','next')):fail('S011','$.result._links',links,value)
    return value


def requested_projection(value):
    """Caller MUST finish business validation first; only six allowed fields."""
    return dict(success=True,result=dict(resource_id=DATASET_ID,fields=[dict(id=k) for k in COLUMNS.values()],
        records=[{k:r[k] for k in COLUMNS.values()} for r in value['result']['records']],limit=10,
        **({'total':value['result']['total']} if 'total' in value['result'] else {})))
