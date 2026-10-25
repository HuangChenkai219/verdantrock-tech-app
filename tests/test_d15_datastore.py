"""SYNTHETIC protocol fixtures; not a reconstruction of the D14 response."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import pytest
from test_d13_datastore import packet, receive, publication, environment


def payload():
    return json.loads(packet()[0])


def validate(value):
    from verdantrock_leads.lead_collection.acra_datastore import validate_response
    return validate_response(json.dumps(value).encode(),synthetic=True,
        observed_at=datetime.now(timezone.utc),config_dir='config')


@pytest.mark.parametrize('case',['base','system_id','optional_missing','order','descriptor_metadata','extra_declared','server_clamped_limit'])
def test_documented_protocol_compatibility_projects_only_requested_fields(case):
    from verdantrock_leads.lead_collection.acra_datastore import COLUMNS
    value=payload();result=value['result']
    if case=='system_id':
        result['fields'].insert(0,dict(id='_id',type='int4'));result['records'][0]['_id']=17
    if case=='optional_missing':
        result.pop('limit');result.pop('total')
    if case=='order':
        result['fields'].reverse();result['records'][0]=dict(reversed(list(result['records'][0].items())))
    if case=='descriptor_metadata':
        result['fields'][0].update(type='varchar',label='ignored descriptor extension',info={'notes':'not projected'})
        value['help']='ignored';result['_links']={'next':'https://never-follow.invalid/'}
    if case=='extra_declared':
        result['fields'].append(dict(id='phone',type='text'));result['records'][0]['phone']='UNAPPROVED VALUE'
    if case=='server_clamped_limit':result['limit']=1
    projected,rows,stats,_=validate(value)
    assert len(rows)==1 and stats['returned']==1 and rows[0].synthetic
    assert set(projected['result']['records'][0])==set(COLUMNS.values())
    assert 'UNAPPROVED VALUE' not in json.dumps(projected)
    assert rows[0].identity_kind=='legal_entity' and set(rows[0].facts)=={'company_name'}


@pytest.mark.parametrize('case,check,path',[
    ('success','S002','$.success'),('result','S003','$.result'),('dataset','S004','$.result.resource_id'),
    ('fields_type','S005','$.result.fields'),('field_duplicate','S006','$.result.fields'),
    ('record_type','S007','$.result.records[0]'),('undeclared','S008','$.result.records[0]'),
    ('limit_type','S009','$.result.limit'),('total_type','S010','$.result.total'),
    ('missing','B001','$.result.records[0]'),('entity','B003','$.result.records[0].entity_type_description'),
    ('ssic','B002','$.result.records[0].primary_ssic_code'),('uen','B004','$.result.records[0].uen'),
    ('duplicate','B005','$.result.records[1].uen')])
def test_precise_failure_and_no_row_values(case,check,path):
    value=payload();result=value['result'];row=result['records'][0]
    if case=='success':value['success']=1
    if case=='result':value['result']=[]
    if case=='dataset':result['resource_id']='wrong'
    if case=='fields_type':result['fields']={}
    if case=='field_duplicate':result['fields'].append(result['fields'][0])
    if case=='record_type':result['records']=[[]]
    if case=='undeclared':row['not_declared']='ROW_SECRET'
    if case=='limit_type':result['limit']=True
    if case=='total_type':result['total']='1'
    if case=='missing':row.pop('entity_name')
    if case=='entity':row['entity_type_description']='ROW_SECRET'
    if case=='ssic':row['primary_ssic_code']='99999'
    if case=='uen':row['uen']='ROW_SECRET'
    if case=='duplicate':result['records'].append(dict(row));result['total']=2
    if case=='field_type':result['fields'][0]['type']={'malicious':'ROW_SECRET'}
    with pytest.raises(ValueError) as failure:validate(value)
    error=failure.value
    assert error.check_id==check and error.path==path
    assert error.layer==('business' if check.startswith('B') else 'protocol')
    assert 'ROW_SECRET' not in json.dumps(error.diagnostic)
    assert 'SYNTHETIC D13 CONCRETE' not in json.dumps(error.diagnostic)
    assert '202600001A' not in json.dumps(error.diagnostic)


def test_envelope_is_not_business_eligibility():
    from verdantrock_leads.lead_collection import acra_datastore as d
    value=payload();value['result']['records'][0].pop('entity_name')
    assert d.validate_envelope(json.dumps(value).encode())==value
    with pytest.raises(ValueError):validate(value)


def test_diagnostics_redact_untrusted_metadata_and_bind_wire():
    from verdantrock_leads.lead_collection import acra_datastore as d
    value=payload();value['secret@example.com']='SECRET';value['result']['fields'][0]['type']='SECRET'
    value['result']['fields'].append(dict(id='SECRET',type='text',info={'notes':'SECRET'}))
    value['result']['records'][0]['SECRET']='SECRET';value['success']=False
    raw=json.dumps(value).encode()
    with pytest.raises(ValueError) as failure:d.validate_envelope(raw)
    diagnostic=failure.value.diagnostic
    assert diagnostic['wire_sha256']==sha256(raw).hexdigest()
    assert 'SECRET' not in json.dumps(diagnostic) and 'secret@example.com' not in json.dumps(diagnostic)
    assert diagnostic['top_keys']['unknown_count']==1
    assert len(json.dumps(diagnostic))<16384


@pytest.mark.parametrize('case',['missing','ssic','entity','uen','duplicate','dataset','denied','malformed'])
def test_failed_reception_never_creates_seal(publication,case):
    raw,policy=packet();value=json.loads(raw);result=value['result']
    if case=='missing':result['records'][0].pop('uen')
    if case=='ssic':result['records'][0]['primary_ssic_code']='99999'
    if case=='entity':result['records'][0]['entity_type_description']='Other'
    if case=='uen':result['records'][0]['uen']='bad'
    if case=='duplicate':result['records']*=2;result['total']=2
    if case=='dataset':result['resource_id']='wrong'
    if case=='denied':value={'success':False,'error':{'message':'SECRET'}}
    raw=b'not JSON' if case=='malformed' else json.dumps(value).encode()
    policy['receipts'][0].update(sha256=sha256(raw).hexdigest(),response_bytes=len(raw))
    with pytest.raises(ValueError):receive(publication,raw,policy)
    with publication['m'].connect() as con:
        assert con.execute("SELECT count(*) FROM objects WHERE kind='acra_observation_seal'").fetchone()[0]==0


def test_host_preserves_precise_sanitized_failure_and_saves_no_projection(tmp_path,monkeypatch):
    from test_d14_capture import successful_capture
    value=payload();value['result']['records'][0]['uen']='ROW_SECRET'
    raw=json.dumps(value).encode();h,result,_,_=successful_capture(tmp_path,monkeypatch,raw=raw)
    diagnostic=result['schema_diagnostic']
    assert diagnostic['check_id']=='B004' and diagnostic['official_schema_valid'] is True
    assert diagnostic['request_sha256']==h.REQUEST_SHA and diagnostic['request_id']
    assert diagnostic['wire_sha256']==sha256(raw).hexdigest() and diagnostic['retention_until']
    assert not h.PAYLOAD.exists() and result['committed_count']==result['sealed_count']==0
    assert 'ROW_SECRET' not in (h.OUT/'result.json').read_text()
    with pytest.raises(ValueError,match='attempt_already_consumed'):h.execute()


def test_official_basic_shape_is_distinct_from_wrong_dataset_scope():
    from verdantrock_leads.lead_collection.acra_datastore import validate_envelope
    value=payload();value['result']['resource_id']='wrong'
    with pytest.raises(ValueError) as failure:validate_envelope(json.dumps(value).encode())
    assert failure.value.diagnostic['official_schema_valid'] is True


def test_expired_schema_details_not_returned_by_status(tmp_path,monkeypatch):
    from test_d14_capture import successful_capture
    value=payload();value['success']=False
    h,result,_,_=successful_capture(tmp_path,monkeypatch,raw=json.dumps(value).encode())
    result['schema_diagnostic']['retention_until']='2000-01-01T00:00:00+00:00'
    (h.OUT/'result.json').write_text(json.dumps(result))
    result=h.status()
    assert result['schema_diagnostic']=={'status':'expired_withheld'}
    assert result['result']['schema_diagnostic']=={'status':'expired_withheld'}


def test_pending_handoff_is_hash_bound_not_a_seal_or_business_approval(tmp_path,monkeypatch):
    from test_d14_capture import successful_capture
    h,result,_,_=successful_capture(tmp_path,monkeypatch)
    before={p.name:p.read_bytes() for p in h.OUT.iterdir() if p.is_file()}
    manifest=h.pending_review_manifest()
    assert manifest['wire_sha256']!=manifest['projection_sha256']
    assert manifest['wire_sha256']==result['wire_sha256']
    assert manifest['source_version']=='datastore-observation-sha256:'+result['wire_sha256']
    assert manifest['can_seal'] is False and manifest['business_authority_installed'] is False
    assert manifest['capture_request_id'] and manifest['retention_until']
    assert manifest['requires_new_independent_review'] is True
    assert '202600001A' not in json.dumps(manifest)
    assert before=={p.name:p.read_bytes() for p in h.OUT.iterdir() if p.is_file()}


@pytest.mark.parametrize('limit',[0,-1,11])
def test_unsafe_response_limits_are_not_compatibility_exceptions(limit):
    value=payload();value['result']['limit']=limit
    with pytest.raises(ValueError) as error:validate(value)
    assert error.value.check_id=='S009'


def test_projected_bytes_cannot_pose_as_original_http_receipt(publication,tmp_path,monkeypatch):
    from test_d14_capture import successful_capture
    h,result,raw,_=successful_capture(tmp_path,monkeypatch)
    projection,_=h.verified_projection();_,policy=packet()
    policy['receipts'][0].update(sha256=sha256(raw).hexdigest(),response_bytes=len(raw))
    with pytest.raises(ValueError,match='capture_receipt_mismatch'):
        receive(publication,projection,policy)


def test_invalid_json_also_has_precise_value_free_host_diagnostics(tmp_path,monkeypatch):
    from test_d14_capture import successful_capture
    h,result,_,_=successful_capture(tmp_path,monkeypatch,raw=b'{SECRET malformed')
    assert result['schema_diagnostic']['check_id']=='S001'
    assert not h.PAYLOAD.exists() and 'SECRET' not in (h.OUT/'result.json').read_text()


def test_next_trial_reuses_host_but_requires_fresh_approval(tmp_path,monkeypatch):
    import importlib.util
    from pathlib import Path
    from verdantrock_leads.lead_collection import acra_capture_host as h
    spec=importlib.util.spec_from_file_location('d15_once',Path('scripts/d15_acra_once.py'))
    script=importlib.util.module_from_spec(spec);spec.loader.exec_module(script)
    # Use only temporary bookkeeping. No socket/process double is needed:
    # the absent fresh owner approval must stop BEFORE dispatch.
    monkeypatch.setattr(script,'TRIAL_OUT',tmp_path/'new-trial')
    monkeypatch.setattr(script,'TRIAL_PAYLOAD',tmp_path/'new-projection')
    old=h.OUT
    binding=json.loads(Path('desktop/evidence/d15/execution-binding.json').read_text())
    # Current compatibility work must invalidate historical code approval;
    # preserve the original binding rather than silently refreshing it.
    original_entry=h.ENTRYPOINT
    h.ENTRYPOINT=Path(script.__file__).resolve()
    try:changed=binding['host_sha256']!=h.host_sha()
    finally:h.ENTRYPOINT=original_entry
    if changed:
        with pytest.raises(ValueError,match='reviewed_code_or_proposal_changed'):
            with script.trial_context():pytest.fail('stale code binding must never reach execution')
        assert h.OUT==old and not (tmp_path/'new-trial').exists()
        return
    with script.trial_context():
        assert h.OUT!=old and h.proposal()['maximum_requests']==1
        with pytest.raises(ValueError,match='owner_approval_required'):h.execute()
        assert not h.OUT.exists()
    assert h.OUT==old


def test_protocol_failure_diagnostic_obeys_earlier_grant_expiry(tmp_path,monkeypatch):
    from datetime import timedelta
    from verdantrock_leads.b2b_sources.acra import adapter
    from test_d14_capture import successful_capture
    original=adapter.rights_for;expiry=datetime.now(timezone.utc)+timedelta(minutes=5)
    monkeypatch.setattr(adapter,'rights_for',lambda *a:original(*a).model_copy(update={'expires_at':expiry}))
    value=payload();value['success']=False
    _,result,_,_=successful_capture(tmp_path,monkeypatch,raw=json.dumps(value).encode())
    assert datetime.fromisoformat(result['schema_diagnostic']['retention_until'])<=expiry


@pytest.mark.parametrize('value,kind',[([], 'array'),(123,'integer'),('text','string'),(None,'null')])
def test_nonobject_root_reports_actual_json_type(value,kind):
    from verdantrock_leads.lead_collection.acra_datastore import validate_envelope
    with pytest.raises(ValueError) as error:validate_envelope(json.dumps(value).encode())
    assert error.value.diagnostic['actual_type']==kind
    assert error.value.diagnostic['top_type']==kind


def test_existing_status_includes_next_trial_without_replacing_d14(tmp_path,monkeypatch):
    from test_d14_capture import successful_capture
    h,_,_,_=successful_capture(tmp_path,monkeypatch)
    monkeypatch.setattr(h,'NEXT_OUT',tmp_path/'next-result');h.NEXT_OUT.mkdir()
    h.save(h.NEXT_OUT/'intent.json',{'request_sha256':h.REQUEST_SHA})
    h.save(h.NEXT_OUT/'result.json',dict(status='response_schema_stopped',attempt_consumed=True,request_attempts=1,
        request_sha256=h.REQUEST_SHA,projection_saved=False,schema_diagnostic={'retention_until':'2000-01-01T00:00:00+00:00'}))
    value=h.status()
    assert value['status']=='received_validated_pending_processing'
    assert value['next_trial']['status']=='response_schema_stopped'
    assert value['next_trial']['schema_diagnostic']=={'status':'expired_withheld'}
    assert not value['next_trial']['can_execute']
