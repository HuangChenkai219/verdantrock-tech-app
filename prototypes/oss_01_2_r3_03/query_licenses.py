"""Anonymous official licence reads only. No dependency installation or target code."""
from pathlib import Path
from urllib.parse import urlsplit,urljoin
import concurrent.futures,datetime,hashlib,json,requests
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_03/public'
HOSTS={'www.apache.org','www.mozilla.org','www.gnu.org','gcc.gnu.org','learn.microsoft.com','visualstudio.microsoft.com','api.github.com','spdx.org','sourceware.org'}
def fetch(item):
    name,url=item;OUT.mkdir(exist_ok=True);p=OUT/(name+'.body');m=OUT/(name+'.http.json')
    if p.exists() or m.exists():raise FileExistsError(name)
    row={'id':name,'url':url,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'authentication':'none; trust_env=False'}
    s=requests.Session();s.trust_env=False;current=url
    try:
        redirects=[]
        for hop in range(5):
            if urlsplit(current).scheme!='https' or urlsplit(current).hostname not in HOSTS:raise ValueError('public licence host boundary')
            r=s.get(current,timeout=(10,30),stream=True,allow_redirects=False)
            if r.is_redirect:current=urljoin(current,r.headers['Location']);redirects.append(current);r.close();continue
            break
        else:raise ValueError('redirect limit')
        data=bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>3*1024*1024:raise ValueError('3MiB public document bound')
        b=bytes(data);p.write_bytes(b);row.update(http_status=r.status_code,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),redirects=redirects,
            content_type=r.headers.get('Content-Type'),body=p.relative_to(ROOT).as_posix());r.close()
    except Exception as e:row['error']=type(e).__name__+': '+str(e)[:250]
    finally:s.close()
    m.write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(name,row.get('http_status',row.get('error')),flush=True)
def main():
    q=[('apache2','https://www.apache.org/licenses/LICENSE-2.0.txt'),('mpl2','https://www.mozilla.org/media/MPL/2.0/index.txt'),
       ('mpl-faq','https://www.mozilla.org/en-US/MPL/2.0/FAQ/'),('lgpl21','https://www.gnu.org/licenses/old-licenses/lgpl-2.1.txt'),
       ('gpl3','https://www.gnu.org/licenses/gpl-3.0.txt'),('agpl3','https://www.gnu.org/licenses/agpl-3.0.txt'),
       ('gcc-exception31','https://www.gnu.org/licenses/gcc-exception-3.1.html'),
       ('ms-redist-vs2022','https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution'),
       ('ms-runtime-terms-page','https://visualstudio.microsoft.com/license-terms/vs2022-cruntime/'),
       ('ms-runtime-terms-doc','https://visualstudio.microsoft.com/wp-content/uploads/2021/09/Visual-C-Runtime-2015-2022-License-1.docx'),
       ('spdx-x11','https://spdx.org/licenses/X11.html'),('spdx-hpnd','https://spdx.org/licenses/HPND.html'),
       ('wtfpl2-standard','https://api.github.com/repos/spdx/license-list-data/contents/text/WTFPL.txt?ref=main'),
       ('zstd-root-license-direct','https://api.github.com/repositories/29759715/contents/LICENSE?ref=v1.5.7'),
       ('zstd-bsd-direct','https://api.github.com/repositories/29759715/contents/LICENSES/BSD-3-Clause?ref=v1.5.7'),
       ('bzip-source108','https://sourceware.org/pub/bzip2/bzip2-1.0.8.tar.gz')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(fetch,q))
if __name__=='__main__':main()
