"""R1 public artifact acquisition only. Never a business Provider transport.

All response bodies share a conservative 100 MiB cap, including package files.
No redirects, credentials, retries, discovery scans, or arbitrary hosts.
"""
import hashlib,json,sys,time,msvcrt
from pathlib import Path
from urllib.parse import urlsplit
import requests
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r1'
SCRATCH=ROOT/'.pytest-tmp/oss-01-2-r1'
ALLOWED={'pypi.org','files.pythonhosted.org','api.github.com','raw.githubusercontent.com',
    'stac.overturemaps.org','overturemaps-us-west-2.s3.amazonaws.com','docs.overturemaps.org',
    'api.osv.dev','osv-vulnerabilities.storage.googleapis.com'}
CAP=100*1024*1024

def fetch(url,category='metadata',limit=4*1024*1024,byte_range=None,if_match=None):
    SCRATCH.mkdir(parents=True,exist_ok=True)
    # One acquisition budget authority across package/sample preparation processes.
    with (SCRATCH/'acquire.lock').open('a+b') as lock:
        lock.seek(0,2)
        if lock.tell()==0:lock.write(b'0');lock.flush()
        deadline=time.monotonic()+120
        while True:
            try:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1);break
            except OSError:
                if time.monotonic()>deadline:raise RuntimeError('acquisition_lock_timeout')
                time.sleep(.05)
        try:return _fetch(url,category,limit,byte_range,if_match)
        finally:lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

def _fetch(url,category='metadata',limit=4*1024*1024,byte_range=None,if_match=None):
    parts=urlsplit(url)
    if parts.scheme!='https' or parts.hostname not in ALLOWED or parts.username or parts.password or parts.fragment:
        raise ValueError('public_host_scope')
    OUT.mkdir(parents=True,exist_ok=True);SCRATCH.mkdir(parents=True,exist_ok=True)
    ledger=OUT/'acquisition.json';state=json.loads(ledger.read_text(encoding='utf8')) if ledger.exists() else {'cap_bytes':CAP,'received_bytes':0,'requests':[]}
    range_value=list(byte_range) if byte_range is not None else None
    key=hashlib.sha256((url+(str(range_value) if range_value else '')).encode()).hexdigest();dest=SCRATCH/'downloads'/key
    cached=next((x for x in state['requests'] if x['url']==url and x.get('byte_range')==range_value and x.get('status')=='complete'),None)
    if cached:
        assert dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest()==cached['sha256']
        return dest
    entry={'url':url,'category':category,'byte_range':range_value,'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'bytes':0,'status':'started'}
    state['requests'].append(entry)
    save=lambda:ledger.write_text(json.dumps(state,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    save();dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        headers={'User-Agent':'VerdantRock-OSS-01.2-R1-public-offline-validation/1.0','Accept-Encoding':'identity'}
        if byte_range is not None:headers['Range']=f'bytes={byte_range[0]}-{byte_range[1]}'
        if if_match:headers['If-Match']=if_match
        with requests.get(url,stream=True,allow_redirects=False,timeout=(15,45),headers=headers) as response:
            entry['http_status']=response.status_code;response.raise_for_status()
            if response.is_redirect:raise RuntimeError('redirect_refused')
            entry.update(etag=response.headers.get('ETag'),last_modified=response.headers.get('Last-Modified'),content_range=response.headers.get('Content-Range'))
            if byte_range is not None:
                expected=f'bytes {byte_range[0]}-{byte_range[1]}/'
                if response.status_code!=206 or not (entry['content_range'] or '').startswith(expected):raise RuntimeError('range_not_honored')
                if if_match and entry['etag']!=if_match:raise RuntimeError('object_drift')
            length=int(response.headers.get('Content-Length','0'))
            if length>limit or state['received_bytes']+length>CAP:raise RuntimeError('download_cap_preflight')
            digest=hashlib.sha256()
            with dest.open('xb') as f:
                for chunk in response.iter_content(65536):
                    state['received_bytes']+=len(chunk);entry['bytes']+=len(chunk)
                    if entry['bytes']>limit or state['received_bytes']>CAP:raise RuntimeError('download_cap')
                    f.write(chunk);digest.update(chunk)
            entry.update(status='complete',sha256=digest.hexdigest(),content_type=response.headers.get('Content-Type'),local_path=str(dest.relative_to(ROOT)))
    except Exception as exc:
        entry.update(status='failed',error=type(exc).__name__+':'+str(exc));save();raise
    save();return dest

def info(name,version=None):
    url=f'https://pypi.org/pypi/{name}/'+(version+'/' if version else '')+'json'
    return json.loads(fetch(url).read_bytes())

if __name__=='__main__':
    if sys.argv[1]=='metadata':
        for name,version in [('overturemaps',None),('duckdb','1.5.3'),('pyarrow','23.0.1'),('pip-audit',None)]:
            j=info(name,version)
            print(json.dumps({'name':name,'version':j['info']['version'],'python':j['info']['requires_python'],'requirements':j['info'].get('requires_dist'),
                'windows_or_universal':[(x['filename'],x['size']) for x in j['urls'] if ('cp314' in x['filename'] and 'win_amd64' in x['filename']) or 'none-any' in x['filename']]},ensure_ascii=False),flush=True)
    elif sys.argv[1]=='fetch':print(fetch(sys.argv[2],limit=int(sys.argv[3]) if len(sys.argv)>3 else 4*1024*1024))
