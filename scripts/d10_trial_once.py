"""One owner-approved SG capture. Fixed endpoint/query; durable no-retry fence."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from hashlib import sha256
import http.client,json,os,ssl,subprocess,sys,time
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'desktop/evidence/d10_trial'
QUERY_SHA='c78a0e401a21b98bc4a852b075a47043760477c7105ab417645ed043110d5b0b'
BBOX=[103.72613079999996,1.3299808999999998,103.75632602499996,1.3475897624999997]
WORKSPACE=ROOT/'data/test_tmp/d1_3_9bb9baac-ea99-49d5-bf5a-73ed8f400d63'
PHASES={'dns_tcp_connect_started','tcp_connected','tls_started','tls_connected','post_started',
    'post_returned','response_headers_received','response_body_progress','response_body_complete','projection_validated'}


def record_phase(stage):
    if stage not in PHASES:raise ValueError('invalid_trace_stage')
    path=OUT/'progress.jsonl'
    if path.is_symlink() or path.exists() and (path.stat().st_nlink!=1 or path.stat().st_size>32768):raise ValueError('trace_denied')
    with path.open('a',encoding='utf-8') as stream:
        stream.write(json.dumps(dict(stage=stage,at=datetime.now(timezone.utc).isoformat()))+'\n');stream.flush();os.fsync(stream.fileno())


def last_phase(path=None):
    path=Path(path) if path is not None else OUT/'progress.jsonl'
    try:
        if path.is_symlink() or path.stat().st_size>65536:return 'unknown'
        rows=path.read_text(encoding='utf-8').splitlines();value=json.loads(rows[-1])['stage']
        return value if value in PHASES else 'unknown'
    except (OSError,ValueError,KeyError,IndexError):return 'unknown'


class PhaseHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self,*args,on_phase=record_phase,**kwargs):
        super().__init__(*args,**kwargs);self.on_phase=on_phase
    def connect(self):
        if self._tunnel_host is not None:raise ValueError('proxy_tunnel_denied')
        self.on_phase('dns_tcp_connect_started')
        http.client.HTTPConnection.connect(self)
        self.on_phase('tcp_connected');self.on_phase('tls_started')
        self.sock=self._context.wrap_socket(self.sock,server_hostname=self.host)
        self.on_phase('tls_connected')


def save(path,value):
    with path.open('x',encoding='utf-8') as f:
        json.dump(value,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())


def proposal():
    value=json.loads((ROOT/'desktop/evidence/d10/request-proposal.json').read_text(encoding='utf-8'))
    if (value['endpoint']!='https://overpass-api.de/api/interpreter' or value['method']!='POST'
        or value['scope']['bbox']!=BBOX or value['country_code']!='SG'
        or value['query_sha256']!=QUERY_SHA or sha256(value['query'].encode()).hexdigest()!=QUERY_SHA
        or value['maximum_requests']!=1 or value['maximum_response_bytes']!=1048576
        or value['maximum_records']!=20 or value['maximum_cost_usd']!='0'):raise ValueError('approval_scope_changed')
    return value


def read_bounded(response,deadline,progress=lambda size:None):
    if response.status!=200:raise ValueError('http_status_'+str(response.status))
    if response.getheader('Content-Encoding','identity').lower()!='identity':raise ValueError('encoding_denied')
    length=response.getheader('Content-Length')
    if length is not None and (not length.isdecimal() or int(length)>1048576):raise ValueError('response_limit')
    content=bytearray()
    while True:
        if time.monotonic()>=deadline:raise TimeoutError('wall_timeout')
        remaining=1048576-len(content)
        if not remaining:
            if length is not None and len(content)==int(length):break
            raise ValueError('response_limit')
        chunk=response.read1(min(16384,remaining))
        if not chunk:break
        content.extend(chunk)
        progress(len(content))
    if length is not None and len(content)!=int(length):raise ValueError('incomplete_response')
    return bytes(content)


def child():
    sys.path.insert(0,str(ROOT/'src'))
    from verdantrock_leads.lead_collection.osm_package import project_wire
    p=proposal();intent=json.loads((OUT/'intent.json').read_text(encoding='utf-8'))
    now=datetime.now(timezone.utc)
    if not datetime.fromisoformat(intent['valid_from'])<=now<datetime.fromisoformat(intent['valid_until']):raise ValueError('approval_expired')
    save(OUT/'attempt-consumed.json',dict(attempts=1,query_sha256=QUERY_SHA,started=now.isoformat(),retry_allowed=False))
    start=time.monotonic();connection=None;sent=False;received=0;status=None
    try:
        connection=PhaseHTTPSConnection('overpass-api.de',443,timeout=34,context=ssl.create_default_context())
        # HTTPSConnection neither redirects nor retries a failed POST. No proxy,
        # endpoint fallback, status probe, cookies, credentials or key involved.
        body=urlencode({'data':p['query']}).encode()
        sent='unknown_or_partial'
        record_phase('post_started')
        connection.request('POST','/api/interpreter',body=body,headers={'User-Agent':'VerdantRock-D10/1.0 (one manually approved SG trial)',
            'Content-Type':'application/x-www-form-urlencoded','Accept':'application/json','Accept-Encoding':'identity','Connection':'close'})
        sent=True;record_phase('post_returned');response=connection.getresponse();status=response.status
        record_phase('response_headers_received')
        def progress(size):
            nonlocal received
            received=size
            record_phase('response_body_progress')
        raw=read_bounded(response,start+35,progress);received=len(raw)
        record_phase('response_body_complete')
        wire_hash=sha256(raw).hexdigest();projected=project_wire(raw);data=json.loads(projected)
        if data.get('synthetic') is True:raise ValueError('synthetic_response_denied')
        record_phase('projection_validated')
        count=len(data['elements'])
        # Empty results stop here: do not mint a source grant or publish a plan.
        if count:
            with (WORKSPACE/'osm-package.json').open('xb') as f:f.write(projected);f.flush();os.fsync(f.fileno())
        result=dict(status='received' if count else 'empty_stopped',http_status=status,request_sent=sent,request_attempts=1,
            response_bytes=received,wire_sha256=wire_hash,objects=count,projected_sha256=sha256(projected).hexdigest(),
            snapshot_base=data['osm3s']['timestamp_osm_base'],package_saved=bool(count),business_ingested=False)
    except Exception as exc:
        result=dict(status='failed_stopped',http_status=status,request_sent=sent,request_attempts=1,response_bytes=received,
            error_type=type(exc).__name__,error_code=str(exc) if isinstance(exc,ValueError) else 'network_or_tls_or_timeout',objects=None,
            package_saved=False,business_ingested=False)
    finally:
        if connection:connection.close()
    result.update(elapsed_seconds=round(time.monotonic()-start,3),completed=datetime.now(timezone.utc).isoformat(),
        automatic_retry=False,production_authorized=False,query_sha256=QUERY_SHA,last_recorded_phase=last_phase())
    save(OUT/'request-result.json',result)


def execute():
    p=proposal();OUT.mkdir(exist_ok=True)
    if not WORKSPACE.is_dir() or (WORKSPACE/'osm-package.json').exists() or (WORKSPACE/'osm-policy.json').exists():raise ValueError('isolated_workspace_not_fresh')
    marker=json.loads((WORKSPACE/'d13-manifest.json').read_text(encoding='utf-8'))
    if marker.get('d10_mode')!='approved_osm_package' or marker.get('real_network_enabled') is not False:raise ValueError('workspace_scope')
    now=datetime.now(timezone.utc)
    save(OUT/'intent.json',dict(owner_authorization='User: D10首次新加坡OSM真实采集试运行——一次性有限授权, 2026-10-23',
        valid_from=now.isoformat(),valid_until=(now+timedelta(hours=1)).isoformat(),query_sha256=QUERY_SHA,bbox=BBOX,
        maximum_requests=1,maximum_response_bytes=1048576,maximum_cost_usd='0',production_authorized=False))
    # Use the real interpreter, not Windows' venv redirector, so killing the
    # owned Popen handle terminates the HTTP process itself, without psutil.
    command=[sys._base_executable,'-B',str(Path(__file__).resolve()),'--child']
    env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(ROOT/'src'),str(ROOT/'.venv/Lib/site-packages')]))
    # Only this owned child is terminated on the hard wall deadline, including
    # blocking DNS/TLS/read. A timeout consumes the one attempt; never rerun.
    start=time.monotonic()
    process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:process.wait(timeout=max(0,35-(time.monotonic()-start)))
    except subprocess.TimeoutExpired:
        process.kill();process.wait(timeout=5)
        if not (OUT/'request-result.json').exists():save(OUT/'request-result.json',dict(status='wall_timeout_stopped',request_attempts=1,request_sent='unknown',objects=None,business_ingested=False,automatic_retry=False,production_authorized=False,last_recorded_phase=last_phase()))
    if not (OUT/'request-result.json').exists():save(OUT/'request-result.json',dict(status='child_failed_stopped',exit_code=process.returncode,request_attempts=1,objects=None,business_ingested=False,automatic_retry=False))
    print((OUT/'request-result.json').read_text(encoding='utf-8'))


if __name__=='__main__':
    if sys.argv[1:]==['--child']:child()
    elif not sys.argv[1:]:execute()
    else:raise SystemExit('fixed_operation_only')
