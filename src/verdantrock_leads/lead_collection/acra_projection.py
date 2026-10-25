"""Trusted-host pending projection -> existing immutable observation seal.

No HTTP route, arbitrary path/body upload, grant issuer or Worker dispatch.
Original capture approval attests capture time; NEW zero-network business
approval authorizes processing NOW. Neither time window is extended/backfilled.
"""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
from uuid import UUID

from ..api.auth import ApiError
from ..b2b_sources.acra.adapter import rights_for
from ..b2b_sources.acra.config import load_acra
from .acra_datastore import validate_response,DATASET_ID,COLUMNS,request_plan
from .acra_reception import current_rights
from .contracts import fingerprint

ROOT=Path(__file__).resolve().parents[3]
HASHES=('wire_sha256','projection_sha256','request_sha256','intent_sha256','result_sha256','host_sha256')


def utcnow():return datetime.now(timezone.utc)


def processing_sha():
    files=[Path(__file__),Path(__file__).with_name('acra_reception.py'),Path(__file__).with_name('acra_datastore.py'),
        Path(__file__).with_name('acra_datastore_schema.py'),Path(__file__).with_name('business_ingress.py'),
        ROOT/'src/verdantrock_leads/worker/received_acra_provider.py',ROOT/'src/verdantrock_leads/b2b_sources/models.py',
        ROOT/'src/verdantrock_leads/cleaning.py',
        *(ROOT/'src/verdantrock_leads/b2b_sources/acra'/n for n in ('adapter.py','service.py','config.py','models.py'))]
    return sha256(b''.join(p.read_bytes() for p in files)).hexdigest()


def fixed_capture():
    """Only the original fixed D15 host can supply a REAL projection.

    Called by a trusted offline host, never renderer/server upload code. The
    existing wrapper verifies its fixed proposal/code binding and restores its
    process context. It does not dispatch, install or generate any approval.
    """
    path=ROOT/'scripts/d15_acra_once.py'
    spec=importlib.util.spec_from_file_location('_acra_projection_fixed_host',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    with module.trial_context() as host:
        raw,_=host.verified_projection();manifest=host.pending_review_manifest()
        proof={k:manifest[k] for k in (*HASHES,'dataset_id','owner_approval_id','captured_at','retention_until')}
    return raw,proof


def _materials(raw,proof,synthetic,config_dir):
    if type(proof) is not dict or set(proof)!=set(HASHES)|{'dataset_id','owner_approval_id','captured_at','retention_until'}:
        raise ValueError('projection_evidence_format')
    if any(type(proof[k]) is not str or not re.fullmatch('[a-f0-9]{64}',proof[k]) for k in HASHES):raise ValueError('projection_evidence_format')
    UUID(proof['owner_approval_id'])
    if (proof['dataset_id']!=DATASET_ID or proof['request_sha256']!=sha256(request_plan()['url'].encode()).hexdigest()
            or type(raw) is not bytes or not 0<len(raw)<=262144 or sha256(raw).hexdigest()!=proof['projection_sha256']):
        raise ValueError('projection_evidence_mismatch')
    captured=datetime.fromisoformat(proof['captured_at']);until=datetime.fromisoformat(proof['retention_until']);now=utcnow()
    if not captured.tzinfo or not until.tzinfo or not captured<=now<until or until>captured+timedelta(days=30):
        raise ValueError('projection_retention_expired')
    value,rows,stats,grant=validate_response(raw,synthetic=synthetic,observed_at=captured,config_dir=config_dir)
    # The persisted projection must itself be minimal, not just projectable.
    original=json.loads(raw);result=original['result']
    if (set(original)!={'success','result'} or set(result)-{'resource_id','fields','records','limit','total'}
        or len(result['fields'])!=6 or any(set(f)!={'id'} for f in result['fields'])
        or any(set(r)!=set(COLUMNS.values()) for r in result['records'])):raise ValueError('projection_fields_denied')
    config=load_acra(config_dir);current=rights_for(config,DATASET_ID)
    if current.model_dump()!=grant.model_dump():raise ValueError('current_rights_changed')
    for r in rows:current_rights(r,current,config)
    until=min(until,grant.expires_at or until)
    if now>=until:raise ValueError('projection_retention_expired')
    source_version='datastore-observation-sha256:'+proof['wire_sha256']
    subject=dict(version=1,kind='acra_projection_business_review',synthetic=synthetic,evidence=proof,
        source_version=source_version,dataset_id=DATASET_ID,allowed_fields=['company_name'],
        internal_registry_identity=[k for k in COLUMNS.values() if k!='entity_name'],
        purpose='registry_identity',retention_until=until.isoformat(),rights_sha256=fingerprint(current.model_dump(mode='json')),
        processing_code_sha256=processing_sha(),configuration_sha256=fingerprint(config.model_dump(mode='json')))
    return subject,rows,stats,grant


def synthetic_review_subject(projection,proof,*,config_dir):
    """Explicit SYNTHETIC fixture subject, cannot issue a real source identity."""
    subject,*_=_materials(projection,proof,True,config_dir)
    return dict(subject=subject,sha256=fingerprint(subject),source_version=subject['source_version'])


def pending_review_subject(*,config_dir):
    raw,proof=fixed_capture();subject,*_=_materials(raw,proof,False,config_dir)
    return dict(subject=subject,sha256=fingerprint(subject),source_version=subject['source_version'],
        can_seal=False,approval_installed=False,worker_authorized=False)


def projection_authority(management,sealed_by,subject,authorization_id,revision,*,con=None,config_dir=None):
    """Fresh processing authority, not a reinterpretation of capture_authority."""
    approval=management.get(str(UUID(str(authorization_id))),con=con);value=approval['value'];request=value.get('request',{})
    if approval['revision']!=str(revision):raise ApiError('revision_conflict',409)
    scope=request.get('scope',{});now=utcnow();captured=datetime.fromisoformat(subject['evidence']['captured_at'])
    if subject.get('processing_code_sha256')!=processing_sha():raise ValueError('projection_processing_code_changed')
    if subject.get('configuration_sha256')!=fingerprint(load_acra(config_dir or ROOT/'config').model_dump(mode='json')):
        raise ValueError('projection_configuration_changed')
    try:
        start=datetime.fromisoformat(request['valid_from']);end=datetime.fromisoformat(request['valid_until'])
        created=datetime.fromisoformat(approval['created_at']);decided=datetime.fromisoformat(value['decided_at'])
        if (approval['kind']!='authorization_request' or value.get('status')!='approved_non_executable'
            or value.get('reviewer')!=sealed_by or approval['owner']==sealed_by or request.get('kind')!='one_time'
            or not scope.get('country_code')=='SG' or scope.get('providers')!=['sg_acra']
            or scope.get('purposes')!=['registry_identity'] or scope.get('industries')!=['ready_mix_concrete_manufacturer']
            or request.get('source_version')!=subject['source_version']
            or request.get('license_reference')!='acra-projection-review-sha256:'+fingerprint(subject)
            or any(type(request.get(k)) is not int or request[k]!=0 for k in ('maximum_requests','maximum_daily_requests','maximum_cost_microusd'))
            or not captured<=created<=decided<=now or not captured<=start<=now<end
            or end>start+timedelta(hours=1) or now>=datetime.fromisoformat(subject['retention_until'])):
            raise ValueError('projection_review_required')
        for identity in (approval['owner'],sealed_by):
            employee=management.get(identity,con=con)
            if (employee['kind']!='employee' or not employee['value']['enabled'] or 'SG' not in employee['value']['countries']
                or identity==sealed_by and employee['value']['role']!='admin'):raise ValueError('projection_reviewer_invalid')
    except (KeyError,TypeError):raise ValueError('projection_review_required') from None
    return approval['revision']


def _receive_validated(management,actor,key,raw,proof,synthetic,authorization_id,authorization_revision,config_dir):
    with management.connect() as con:management._actor(con,actor,admin=True)
    if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)
    subject,rows,stats,grant=_materials(raw,proof,synthetic,config_dir);subject_hash=fingerprint(subject)
    def work(con,row):
        projection_authority(management,actor.employee_id,subject,authorization_id,authorization_revision,con=con,config_dir=config_dir)
        # Recheck current rights at transaction time; a stored field grant is not
        # permission to ignore revocation between preview and commit.
        config=load_acra(config_dir)
        for r in rows:current_rights(r,grant,config);r.source_version=subject['source_version']
        payload=dict(version=1,protocol='datastore_reviewed_projection',origin='synthetic_reviewed_projection' if synthetic else 'reviewed_acra_host_projection',
            synthetic=synthetic,source_version=subject['source_version'],dataset_id=DATASET_ID,
            source_request_id=proof['owner_approval_id'],captured_at=proof['captured_at'],retention_until=subject['retention_until'],
            projection_evidence=proof,review_subject=subject,
            projection_review=dict(authorization_id=str(authorization_id),revision=str(authorization_revision),subject_sha256=subject_hash),
            sealed_by=actor.employee_id,rows=[dict(registry=r.model_dump(mode='json'),grant=grant.model_dump(mode='json')) for r in rows],
            statistics=dict(fetched=stats['returned'],valid_candidates=len(rows),inactive_excluded=stats['inactive_excluded'],committed=0),
            new_real_collection=not synthetic,external_requests_by_reception=0,production_authorized=False)
        return management._insert(con,'acra_observation_seal',actor.employee_id,dict(payload=payload,sha256=fingerprint(payload)),
            natural='acra-reviewed-projection:'+('synthetic:' if synthetic else 'real:')+proof['intent_sha256'])
    return management._command(actor,key,None,'acra_observation_seal',None,
        dict(subject_sha256=subject_hash,authorization_id=str(authorization_id),authorization_revision=str(authorization_revision)),work,admin=True)


def _receive(management,actor,key,raw,proof,synthetic,authorization_id,authorization_revision,config_dir):
    try:return _receive_validated(management,actor,key,raw,proof,synthetic,authorization_id,authorization_revision,config_dir)
    except ValueError:
        with management.connect(True) as con:
            management._actor(con,actor,admin=True)
            management._audit(con,actor.employee_id,None,'acra_projection_validation','invalid_projection_or_review')
        raise


def receive_synthetic_projection(management,actor,key,*,projection,proof,authorization_id,authorization_revision,config_dir):
    """Isolated test-only namespace. Every row is synthetic; no real flag exists."""
    return _receive(management,actor,key,projection,proof,True,authorization_id,authorization_revision,config_dir)


def receive_pending_projection(management,actor,key,*,authorization_id,authorization_revision,config_dir):
    """Trusted host only; ALWAYS reads real evidence from the fixed D15 host."""
    with management.connect() as con:management._actor(con,actor,admin=True)
    if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)
    try:raw,proof=fixed_capture()
    except ValueError:
        with management.connect(True) as con:
            management._actor(con,actor,admin=True)
            management._audit(con,actor.employee_id,None,'acra_projection_validation','invalid_host_evidence')
        raise
    return _receive(management,actor,key,raw,proof,False,authorization_id,authorization_revision,config_dir)
