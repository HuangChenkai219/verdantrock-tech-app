"""Fixed one-shot Windows host. No renderer route, grant issuer or business write.

Owner approval and Windows egress permission are separate operator evidence.
This module never creates either. Tests place explicit fixtures in temp roots.
"""
from datetime import datetime,timezone,timedelta
from hashlib import sha256
from pathlib import Path
import hmac,http.client,json,os,secrets,ssl,subprocess,sys,threading,time

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'desktop/evidence/d14_trial'
NEXT_OUT=ROOT/'desktop/evidence/d15_trial'
PAYLOAD=ROOT/'data/test_tmp/d14_acra_capture'
PROPOSAL=ROOT/'desktop/evidence/d13/request-proposal.json'
PROPOSAL_SHA='6ef23e67451c15adcb396fb8a09772b84e0cfb454b11c8fff2c1ba71d610a905'
REQUEST_SHA='11abaed12abeac4888a44344a03ba60fae0622041ab80d0a45684a1a9d7a741f'
ENTRYPOINT=ROOT/'scripts/d14_acra_once.py'
MAX_BYTES=262144
PHASES={'intent_committed','attempt_claimed','dns_tcp_connect_started','tcp_connected','tls_started','tls_connected',
    'get_started','get_returned','response_headers_received','response_body_progress','response_body_complete','projection_saved'}


def host_sha():
    files=[Path(__file__),Path(__file__).with_name('acra_datastore.py'),ENTRYPOINT,
        Path(__file__).with_name('acra_datastore_schema.py')]
    return sha256(b''.join(p.read_bytes() for p in files)).hexdigest()


def checked_path(path):
    path=Path(path)
    for p in (path,*path.parents):
        if p.exists() and (p.is_symlink() or getattr(p.stat(),'st_file_attributes',0)&1024):raise ValueError('host_path_denied')
        if p==ROOT:break
    if path.exists() and path.is_file() and path.stat().st_nlink!=1:raise ValueError('host_path_denied')
    return path


def load(path,maximum=16384):
    path=checked_path(path)
    if not path.is_file() or path.stat().st_size>maximum:raise ValueError('host_evidence_unavailable')
    raw=path.read_bytes()
    def unique(pairs):
        value={}
        for k,v in pairs:
            if k in value:raise ValueError('duplicate_json_key')
            value[k]=v
        return value
    try:
        value=json.loads(raw,object_pairs_hook=unique)
        if type(value) is not dict:raise ValueError('host_evidence_format')
        return value
    except (ValueError,UnicodeError,RecursionError):raise ValueError('host_evidence_format') from None


def save(path,value):
    path=checked_path(path)
    with path.open('x',encoding='utf-8') as stream:
        json.dump(value,stream,ensure_ascii=False,sort_keys=True,separators=(',',':'))
        stream.flush();os.fsync(stream.fileno())


def proposal():
    from .acra_datastore import request_plan
    checked_path(PROPOSAL)
    if sha256(PROPOSAL.read_bytes()).hexdigest()!=PROPOSAL_SHA:raise ValueError('proposal_file_changed')
    value=load(PROPOSAL);expected=request_plan()
    if any(value.get(k)!=v for k,v in expected.items()) or value['request_sha256']!=REQUEST_SHA or sha256(value['url'].encode()).hexdigest()!=REQUEST_SHA:
        raise ValueError('proposal_scope_changed')
    return value


def window(value,now):
    try:
        start,end=(datetime.fromisoformat(value[k]) for k in ('valid_from','valid_until'))
        if not start.tzinfo or not end.tzinfo or not start<=now<end or not 0<(end-start).total_seconds()<=3600:raise ValueError
        return end
    except (KeyError,TypeError,ValueError):raise ValueError('approval_window_invalid') from None


def preflight():
    p=proposal();now=datetime.now(timezone.utc)
    if not (OUT/'owner-approval.json').is_file():raise ValueError('owner_approval_required')
    owner=load(OUT/'owner-approval.json')
    if not (OUT/'network-permission.json').is_file():raise ValueError('independent_network_permission_required')
    network=load(OUT/'network-permission.json')
    from uuid import UUID
    try:
        UUID(owner['approval_id']);UUID(network['permission_id'])
        for value in (owner,network):
            if (value.get('proposal_sha256')!=PROPOSAL_SHA or value.get('request_sha256')!=REQUEST_SHA
                or value.get('host_sha256')!=host_sha() or not isinstance(value.get('reference'),str) or not 20<=len(value['reference'])<=1000):raise ValueError
        if (owner.get('kind')!='owner_external_request_approval' or owner.get('approved') is not True
            or network.get('kind')!='windows_host_network_permission' or network.get('permitted') is not True
            or network.get('owner_approval_id')!=owner['approval_id']):raise ValueError
    except (KeyError,ValueError,TypeError):raise ValueError('approval_scope_invalid') from None
    end=min(window(owner,now),window(network,now))
    if os.name!='nt':raise ValueError('windows_host_required')
    context=ssl.create_default_context()
    if context.verify_mode!=ssl.CERT_REQUIRED or not context.check_hostname:raise ValueError('tls_verification_required')
    # No DNS, socket, HTTP probe, firewall change, or permission issuer here.
    return p,owner,network,end


def phase(stage,**counts):
    if stage not in PHASES or set(counts)-{'body_bytes','http_status'}:raise ValueError('trace_scope')
    path=checked_path(OUT/'progress.jsonl')
    if path.exists() and path.stat().st_size>32768:raise ValueError('trace_limit')
    with path.open('a',encoding='utf-8') as stream:
        stream.write(json.dumps(dict(stage=stage,at=datetime.now(timezone.utc).isoformat(),**counts))+'\n')
        stream.flush();os.fsync(stream.fileno())


def last_progress():
    path=checked_path(OUT/'progress.jsonl')
    if not path.is_file():return dict(stage='unknown',body_bytes=0,http_status=None)
    if path.stat().st_size>65536:raise ValueError('trace_limit')
    result=dict(stage='unknown',body_bytes=0,http_status=None)
    for line in path.read_text().splitlines():
        try:
            value=json.loads(line)
            if value['stage'] not in PHASES:raise ValueError
            result.update(value)
        except (ValueError,KeyError):break
    return result


def read_bounded(response,deadline,progress=lambda size:None):
    if response.status!=200:raise ValueError('http_'+str(response.status)+'_stopped')
    if response.getheader('Content-Encoding','identity').lower()!='identity':raise ValueError('compressed_response_stopped')
    length=response.getheader('Content-Length')
    if length is not None and (not length.isascii() or not length.isdecimal() or int(length)>MAX_BYTES):raise ValueError('response_limit_stopped')
    content=bytearray()
    while True:
        if time.monotonic()>=deadline:raise TimeoutError('wall_timeout')
        remaining=MAX_BYTES-len(content)
        if not remaining:
            if length is not None and len(content)==int(length):break
            # Cannot prove EOF at the exact unknown-length ceiling without
            # reading past it. Fail closed, never consume a cap+1 probe.
            raise ValueError('response_limit_stopped')
        part=response.read1(min(16384,remaining))
        if not part:break
        if len(part)>remaining:raise ValueError('response_limit_stopped')
        content.extend(part);progress(len(content))
    if length is not None and len(content)!=int(length):raise ValueError('incomplete_response_stopped')
    return bytes(content)


class HTTPS(http.client.HTTPSConnection):
    def connect(self):
        if self._tunnel_host is not None:raise ValueError('proxy_denied')
        phase('dns_tcp_connect_started');http.client.HTTPConnection.connect(self);phase('tcp_connected');phase('tls_started')
        self.sock=self._context.wrap_socket(self.sock,server_hostname=self.host);phase('tls_connected')


def supervise(process,deadline):
    try:process.wait(timeout=max(0,deadline-time.monotonic()));return 'finished'
    except subprocess.TimeoutExpired:
        process.kill();process.wait(timeout=3)
        return 'wall_timeout_stopped'


def start_watchdog(deadline):
    remaining=deadline-time.monotonic()
    if remaining<=0:raise ValueError('dispatch_expired')
    watchdog=threading.Timer(remaining,lambda:os._exit(124));watchdog.daemon=True;watchdog.start()
    return watchdog


def base_result(status):
    progress=last_progress()
    return dict(status=status,attempt_consumed=True,request_attempts=1,request_sent='unknown',http_status=progress.get('http_status'),
        http_response_received=progress.get('http_status') is not None,
        response_bytes=progress.get('body_bytes',0),response_complete=False,wire_sha256=None,returned_records=None,valid_candidates=None,
        duplicate_source_rows=None,business_duplicate_count=None,projection_saved=False,sealed_count=0,committed_count=0,
        business_ingested=False,production_authorized=False,automatic_retry=False,request_sha256=REQUEST_SHA,last_proven_stage=progress['stage'])


def execute():
    from ..multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    if (OUT/'intent.json').exists():raise ValueError('attempt_already_consumed')
    p,owner,network,end=preflight()
    if PAYLOAD.exists():raise ValueError('capture_target_not_fresh')
    token=secrets.token_urlsafe(48);start=time.monotonic();deadline=min(start+35,start+(end-datetime.now(timezone.utc)).total_seconds())
    intent=dict(version=1,approval_id=owner['approval_id'],network_permission_id=network['permission_id'],proposal_sha256=PROPOSAL_SHA,
        request_sha256=REQUEST_SHA,host_sha256=host_sha(),owner_sha256=sha256((OUT/'owner-approval.json').read_bytes()).hexdigest(),
        network_sha256=sha256((OUT/'network-permission.json').read_bytes()).hexdigest(),nonce_sha256=sha256(token.encode()).hexdigest(),
        created_at=datetime.now(timezone.utc).isoformat(),valid_until=end.isoformat(),monotonic_deadline=deadline,maximum_requests=1,
        maximum_response_bytes=MAX_BYTES,maximum_records=10,maximum_cost_usd='0',retry_allowed=False)
    save(OUT/'intent.json',intent);phase('intent_committed')
    command=[sys._base_executable,'-B',str(ENTRYPOINT),'--child']
    env={k:v for k,v in os.environ.items() if k.upper() not in {'PYTHONPATH','PYTHONHOME','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','REQUESTS_CA_BUNDLE','SSL_CERT_FILE','SSL_CERT_DIR'}}
    env['PYTHONPATH']=os.pathsep.join([str(ROOT/'src'),str(ROOT/'.venv/Lib/site-packages')])
    process=None
    try:
        process=subprocess.Popen(command,cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        process.stdin.write(token.encode());process.stdin.close()
        outcome=supervise(process,deadline)
        if not (OUT/'result.json').exists():save(OUT/'result.json',base_result(outcome if outcome!='finished' else 'child_failed_stopped'))
    except BaseException:
        if process is not None and process.poll() is None:process.kill();process.wait(timeout=3)
        if not (OUT/'result.json').exists():save(OUT/'result.json',base_result('spawn_failed_stopped' if process is None else 'interrupted_unknown_stopped'))
        # An intent exists even if dispatch failed. Do not retry this key.
    return status()


def child(token):
    from ..multi_source.types import ProviderError
    raise ProviderError('worker_execution_required')
    p,owner,network,end=preflight();intent=load(OUT/'intent.json')
    if (not isinstance(token,str) or len(token)>128 or not hmac.compare_digest(intent['nonce_sha256'],sha256(token.encode()).hexdigest())
        or intent['owner_sha256']!=sha256((OUT/'owner-approval.json').read_bytes()).hexdigest()
        or intent['network_sha256']!=sha256((OUT/'network-permission.json').read_bytes()).hexdigest()
        or intent['host_sha256']!=host_sha()):raise ValueError('dispatch_evidence_changed')
    remaining=intent['monotonic_deadline']-time.monotonic()
    if remaining<=0:raise ValueError('dispatch_expired')
    save(OUT/'attempt-consumed.json',dict(attempts=1,request_sha256=REQUEST_SHA,at=datetime.now(timezone.utc).isoformat(),retry_allowed=False))
    # Independent child watchdog remains effective if the supervisor dies.
    watchdog=start_watchdog(intent['monotonic_deadline'])
    phase('attempt_claimed');connection=None;raw=None;captured=None;result=base_result('network_error_stopped')
    try:
        connection=HTTPS('data.gov.sg',443,timeout=30,context=ssl.create_default_context())
        phase('get_started');connection.request('GET',p['url'].split('https://data.gov.sg',1)[1],body=None,
            headers={**p['headers'],'Accept-Encoding':'identity','Connection':'close'})
        result['request_sent']=True;phase('get_returned')
        response=connection.getresponse();result.update(http_status=response.status,http_response_received=True);phase('response_headers_received',http_status=response.status)
        raw=read_bounded(response,intent['monotonic_deadline'],lambda count:phase('response_body_progress',body_bytes=count))
        phase('response_body_complete',body_bytes=len(raw));captured=datetime.now(timezone.utc)
        result.update(response_bytes=len(raw),response_complete=True,wire_sha256=sha256(raw).hexdigest(),captured_at=captured.isoformat())
        from .acra_datastore import validate_response,validate_envelope,DatastoreValidationError,DATASET_ID
        try:
            parsed=validate_envelope(raw);returned=parsed['result']['records']
            identities=[r['uen'] for r in returned if isinstance(r.get('uen'),str)]
            result.update(returned_records=len(returned),duplicate_source_rows=len(identities)-len(set(identities)))
            data,rows,stats,grant=validate_response(raw,synthetic=False,observed_at=captured,config_dir=ROOT/'config',allow_empty=True)
        except DatastoreValidationError as error:
            from ..b2b_sources.acra.adapter import rights_for
            from ..b2b_sources.acra.config import load_acra
            until=captured+timedelta(days=30)
            try:
                expiry=rights_for(load_acra(ROOT/'config'),DATASET_ID).expires_at
                if expiry:until=min(until,expiry)
            except ValueError:until=captured
            result['schema_diagnostic']=dict(error.diagnostic,request_id=owner['approval_id'],request_sha256=REQUEST_SHA,
                captured_at=captured.isoformat(),retention_until=until.isoformat(),
                access_scope='existing_host_status_rbac; no row values',host_sha256=intent['host_sha256'])
            raise
        result.update(returned_records=stats['returned'],valid_candidates=len(rows),duplicate_source_rows=0,filter_validated=True,
            inactive_excluded=stats['inactive_excluded'],source_version='datastore-observation-sha256:'+result['wire_sha256'])
        if not stats['returned']:result['status']='empty_stopped';result['filter_validated']=None
        elif not rows:result['status']='no_eligible_candidates_stopped'
        else:
            # Keep only requested, validated six fields, never the raw response,
            # pagination URLs, response headers, cookies or credentials.
            from .acra_datastore import COLUMNS
            projected=dict(success=True,result=dict(resource_id=data['result']['resource_id'],fields=[dict(id=v) for v in COLUMNS.values()],
                records=[{k:r[k] for k in COLUMNS.values()} for r in data['result']['records']],limit=10))
            body=json.dumps(projected,sort_keys=True,separators=(',',':')).encode()
            checked_path(PAYLOAD);PAYLOAD.mkdir()
            with checked_path(PAYLOAD/'received-projection.json').open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
            result.update(status='received_validated_pending_processing',projection_saved=True,projection_sha256=sha256(body).hexdigest(),
                retention_until=min(captured+timedelta(days=30),grant.expires_at or captured+timedelta(days=30)).isoformat())
            phase('projection_saved')
    except TimeoutError:result['status']='socket_timeout_stopped'
    except ValueError as error:
        # Only controlled internal codes, never arbitrary remote exception text.
        code=str(error)
        categories={'datastore_schema_or_limit':'response_schema_stopped','datastore_filter_or_identity':'response_filter_or_identity_stopped',
            'datastore_invalid_record':'invalid_identity_stopped','response_format':'response_format_stopped','datastore_response_format':'response_format_stopped',
            'current_rights_changed':'received_rights_blocked','current_rights_denied':'received_rights_blocked','acra_rights_denied':'received_rights_blocked',
            'ssic_version_changed':'configuration_changed_stopped'}
        result['status']=categories.get(code,code if code in {'compressed_response_stopped','response_limit_stopped','incomplete_response_stopped'} or (code.startswith('http_') and code.endswith('_stopped') and code[5:-8].isdigit()) else 'response_validation_stopped')
    except ssl.SSLError:result['status']='tls_error_stopped'
    except (OSError,http.client.HTTPException):result['status']='network_error_stopped'
    except Exception:result['status']='internal_error_stopped'
    finally:
        if connection:connection.close()
    progress=last_progress();result.update(last_proven_stage=progress['stage'],response_bytes=max(result['response_bytes'],progress.get('body_bytes',0)),
        completed_at=datetime.now(timezone.utc).isoformat())
    save(OUT/'result.json',result);watchdog.cancel()


def verified_projection():
    """Recover the original successful capture without dispatch or business write.

    Expired network windows cannot send again. They can attest a capture that
    occurred inside their window. Current field rights/retention still apply.
    """
    proposal();intent=load(OUT/'intent.json');result=load(OUT/'result.json',65536)
    owner=load(OUT/'owner-approval.json');network=load(OUT/'network-permission.json');consumed=load(OUT/'attempt-consumed.json')
    captured=datetime.fromisoformat(result['captured_at']);now=datetime.now(timezone.utc)
    if (result.get('status')!='received_validated_pending_processing' or result.get('response_complete') is not True
        or result.get('request_sent') is not True or result.get('http_status')!=200 or not 0<result['response_bytes']<=MAX_BYTES
        or result.get('request_sha256')!=REQUEST_SHA or intent.get('request_sha256')!=REQUEST_SHA or intent.get('proposal_sha256')!=PROPOSAL_SHA
        or intent.get('host_sha256')!=host_sha() or intent.get('approval_id')!=owner.get('approval_id')
        or intent.get('network_permission_id')!=network.get('permission_id') or network.get('owner_approval_id')!=owner.get('approval_id')
        or consumed.get('attempts')!=1 or consumed.get('request_sha256')!=REQUEST_SHA
        or intent.get('owner_sha256')!=sha256((OUT/'owner-approval.json').read_bytes()).hexdigest()
        or intent.get('network_sha256')!=sha256((OUT/'network-permission.json').read_bytes()).hexdigest()
        or not datetime.fromisoformat(intent['created_at'])<=captured<datetime.fromisoformat(intent['valid_until'])
        or not captured<=now<datetime.fromisoformat(result['retention_until'])):raise ValueError('capture_evidence_invalid')
    window(owner,captured);window(network,captured)
    import re
    if not isinstance(result['wire_sha256'],str) or not re.fullmatch('[a-f0-9]{64}',result['wire_sha256']):raise ValueError('capture_evidence_invalid')
    path=checked_path(PAYLOAD/'received-projection.json')
    if not path.is_file() or not 0<path.stat().st_size<=MAX_BYTES:raise ValueError('capture_projection_unavailable')
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=result.get('projection_sha256'):raise ValueError('capture_projection_changed')
    from .acra_datastore import validate_response
    _,rows,stats,_=validate_response(raw,synthetic=False,observed_at=captured,config_dir=ROOT/'config')
    if stats['returned']!=result['returned_records'] or len(rows)!=result['valid_candidates']:raise ValueError('capture_projection_changed')
    return raw,dict(wire_sha256=result['wire_sha256'],projection_sha256=result['projection_sha256'],response_bytes=result['response_bytes'],
        owner_approval_id=owner['approval_id'],intent_sha256=sha256((OUT/'intent.json').read_bytes()).hexdigest(),request_sha256=REQUEST_SHA)


def pending_review_manifest():
    """Read-only evidence handoff, NOT a capture receipt or a seal authorization.

    Raw-to-projection linkage is the trusted host's attestation; the two hashes
    are not interchangeable and cannot reconstruct the discarded raw response.
    A future seal contract must bind this subject with a NEW independent review.
    The current raw-response receiver must NOT accept a projected-body receipt.
    """
    _,proof=verified_projection();result=load(OUT/'result.json',65536)
    return dict(version=1,kind='pending_acra_projection_review_subject',**proof,dataset_id=proposal()['parameters']['resource_id'],
        capture_request_id=proof['owner_approval_id'],source_version='datastore-observation-sha256:'+proof['wire_sha256'],
        captured_at=result['captured_at'],retention_until=result['retention_until'],host_sha256=host_sha(),
        result_sha256=sha256((OUT/'result.json').read_bytes()).hexdigest(),
        allowed_fields=['company_name'],internal_registry_identity=list(proposal()['internal_registry_identity']),
        can_seal=False,business_authority_installed=False,requires_new_independent_review=True,
        production_authorized=False,original_raw_response_available=False)


def visible_result(result):
    """Do not expose detailed schema metadata after the approved retention."""
    if 'schema_diagnostic' in result:
        try:active=datetime.now(timezone.utc)<datetime.fromisoformat(result['schema_diagnostic']['retention_until'])
        except (KeyError,TypeError,ValueError):active=False
        if not active:result['schema_diagnostic']={'status':'expired_withheld'}
    return result


def next_trial_status():
    """Fixed read-only D15 journal via the EXISTING tasks_read + SG endpoint.

    Does not change the process-wide execution context, load a CLI, or dispatch.
    D14 stays the top-level historical receipt, including its consumed intent.
    """
    intent=(NEXT_OUT/'intent.json').exists()
    result=visible_result(load(NEXT_OUT/'result.json',65536)) if (NEXT_OUT/'result.json').exists() else None
    return dict(result or dict(status='interrupted_unknown_stopped' if intent else 'READY_PENDING_OWNER_AND_NETWORK_APPROVAL'),
        can_execute=False,attempt_consumed=intent,request_sha256=REQUEST_SHA,production_authorized=False)


def status():
    p=proposal();intent=(OUT/'intent.json').exists();result=None
    if (OUT/'result.json').exists():
        result=visible_result(load(OUT/'result.json',65536))
    state=result['status'] if result else 'interrupted_unknown_stopped' if intent else 'READY_PENDING_OWNER_AND_NETWORK_APPROVAL'
    return dict(status=state,can_execute=False,attempt_consumed=intent,owner_approval_installed=(OUT/'owner-approval.json').is_file(),
        network_permission_installed=(OUT/'network-permission.json').is_file(),proposal_sha256=PROPOSAL_SHA,request_sha256=REQUEST_SHA,
        host_sha256=host_sha(),result=result,production_authorized=False,maximum_requests=p['maximum_requests'],next_trial=next_trial_status()) if result is None else dict(result,
            can_execute=False,attempt_consumed=intent,proposal_sha256=PROPOSAL_SHA,host_sha256=host_sha(),result=result,
            owner_approval_installed=(OUT/'owner-approval.json').is_file(),network_permission_installed=(OUT/'network-permission.json').is_file(),next_trial=next_trial_status())
