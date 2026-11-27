"""Anonymous bounded official advisory metadata only; no provider/data collection."""
from pathlib import Path
from urllib.parse import urlsplit,urljoin
import datetime,hashlib,json,sys,time
import requests

ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02/public'
HOSTS={'arrow.apache.org','openssl-library.org','www.openssl-library.org','mirror.openssl-library.org',
       'curl.se','www.cisa.gov','services.nvd.nist.gov','nvd.nist.gov','api.osv.dev',
       'learn.microsoft.com','www.python.org'}
session=requests.Session();session.trust_env=False

def fetch(name,url,body=None):
    OUT.mkdir(exist_ok=True);meta=OUT/(name+'.http.json');path=OUT/(name+'.body')
    if meta.exists() or path.exists():raise FileExistsError(name)
    row={'id':name,'url':url,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'method':'POST' if body else 'GET','authentication':'none; trust_env=False','request_json':body}
    current=url
    try:
        for i in range(4):
            if urlsplit(current).scheme!='https' or urlsplit(current).hostname not in HOSTS:raise ValueError('public host boundary')
            r=session.request('POST' if body else 'GET',current,json=body,timeout=(10,30),allow_redirects=False,stream=True)
            if r.is_redirect:current=urljoin(current,r.headers['Location']);r.close();continue
            break
        else:raise ValueError('redirect limit')
        chunks=[];total=0
        for part in r.iter_content(65536):
            total+=len(part)
            if total>8*1024*1024:raise ValueError('metadata 8MiB cap')
            chunks.append(part)
        raw=b''.join(chunks);path.write_bytes(raw)
        row.update(http_status=r.status_code,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                   body=path.relative_to(ROOT).as_posix(),content_type=r.headers.get('Content-Type'));r.close()
    except Exception as e:row['error']=type(e).__name__+': '+str(e)[:220]
    meta.write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(name,row.get('http_status',row.get('error')),flush=True)

def main():
    for name,url in [
      ('arrow-release','https://arrow.apache.org/blog/2026/11/03/26.0.1-release/'),
      ('openssl-36-security','https://openssl-library.org/news/vulnerabilities-3.6/'),
      ('openssl-all-security','https://openssl-library.org/news/vulnerabilities/'),
      ('openssl-roadmap','https://openssl-library.org/roadmap/'),
      ('curl-823-security','https://curl.se/docs/vuln-8.23.0.html'),
      ('cisa-kev','https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json'),
      ('msvc-redistributable','https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170'),
      ('python-3145','https://www.python.org/downloads/release/python-3145/')]:fetch(name,url)
    for identifier in ['CVE-2026-111497','CVE-2026-84782','CVE-2026-31789','CVE-2026-95691']:
        fetch('nvd-'+identifier,'https://services.nvd.nist.gov/rest/json/cves/2.0?cveId='+identifier);time.sleep(0.5)
    fetch('osv-native-version-hints','https://api.osv.dev/v1/querybatch',{'queries':[
       {'package':{'name':'openssl','ecosystem':'OSS-Fuzz'},'version':'3.6.5'},
       {'package':{'name':'curl','ecosystem':'OSS-Fuzz'},'version':'8.23.0'}]})

if __name__=='__main__':main()
