"""Bounded anonymous official-evidence reads; never downloads the Wheel or builds."""
from pathlib import Path
from urllib.parse import urlsplit,urljoin
import datetime,hashlib,json
import requests

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_01'
HOSTS={'pypi.org','docs.pypi.org','api.github.com','github.com','arrow.apache.org',
       'downloads.apache.org','archive.apache.org','release-assets.githubusercontent.com'}
SESSION=requests.Session();SESSION.trust_env=False
WHEEL='pyarrow-26.0.1-cp314-cp314-win_amd64.whl'
DIGEST='492dc499097968e51cac46e03e0054c68dd3c5f39d75098343f5ad05ec79f7df'
COMMIT='9e5d6978e9acf372cc989aaaf94e863fe8582c90'

def get(name,url,limit=5*1024*1024):
    dest=OUT/(name+'.body');meta=OUT/(name+'.http.json')
    if dest.exists() or meta.exists():raise FileExistsError(name)
    row={'id':name,'requested_url':url,'authentication':'none; trust_env=False; no credential environment or private token',
         'utc_retrieved':datetime.datetime.now(datetime.timezone.utc).isoformat()}
    current=url;response=None
    try:
        for hop in range(4):
            parsed=urlsplit(current)
            if parsed.scheme!='https' or parsed.hostname not in HOSTS:raise ValueError('Unapproved public host')
            response=SESSION.get(current,headers={'Accept':'application/vnd.github+json' if parsed.hostname=='api.github.com' else '*/*'},
                  timeout=(12,30),stream=True,allow_redirects=False)
            if response.is_redirect:
                current=urljoin(current,response.headers['Location']);response.close();continue
            break
        else:raise ValueError('Redirect bound')
        data=bytearray()
        for chunk in response.iter_content(128*1024):
            data.extend(chunk)
            if len(data)>limit:raise ValueError('Evidence byte limit')
        raw=bytes(data);dest.write_bytes(raw)
        row.update(http_status=response.status_code,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
              content_type=response.headers.get('Content-Type'),final_host=urlsplit(current).hostname,
              body_path=dest.relative_to(ROOT).as_posix(),redirect_query_strings_retained=False)
    except Exception as e:row.update(error=type(e).__name__+': '+str(e)[:220])
    finally:
        if response is not None:response.close()
        meta.write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(name,row.get('http_status',row.get('error')),flush=True)
    return row

def main():
    queries=[
      ('pypi-exact-version','https://pypi.org/pypi/pyarrow/26.0.1/json'),
      ('pypi-file-provenance',f'https://pypi.org/integrity/pyarrow/26.0.1/{WHEEL}/provenance'),
      ('github-file-attestations',f'https://api.github.com/repos/apache/arrow/attestations/sha256:{DIGEST}'),
      ('compare-correct-ref',f'https://api.github.com/repos/apache/arrow/compare/{COMMIT}...apache-arrow-26.0.1'),
      ('wrong-object-as-commit','https://api.github.com/repos/apache/arrow/git/commits/dff77c5d4dced6be5209a6299b7cebe6131125e3'),
      ('release-jobs-public','https://api.github.com/repos/apache/arrow/actions/runs/41605851838/jobs?per_page=30'),
      ('release-workflow-public',f'https://api.github.com/repos/apache/arrow/contents/.github/workflows/release.yml?ref={COMMIT}'),
      ('rc-workflow-public',f'https://api.github.com/repos/apache/arrow/contents/.github/workflows/release_candidate.yml?ref={COMMIT}'),
      ('wheel-signature',f'https://github.com/apache/arrow/releases/download/apache-arrow-26.0.1/{WHEEL}.asc'),
      ('wheel-sha512',f'https://github.com/apache/arrow/releases/download/apache-arrow-26.0.1/{WHEEL}.sha512'),
      ('apache-keys','https://downloads.apache.org/arrow/KEYS'),
      ('source-release-index','https://downloads.apache.org/arrow/arrow-26.0.1/'),
      ('build-windows-doc','https://arrow.apache.org/docs/developers/cpp/windows.html'),
      ('build-python-doc','https://arrow.apache.org/docs/developers/python/building.html'),
      ('integrity-api-doc','https://docs.pypi.org/api/integrity/'),
    ]
    for name,url in queries:get(name,url)

if __name__=='__main__':main()
