"""Supplement unreachable raw hosts with official API/vendor endpoints; no credentials."""
from acquire import OUT,TMP,fetch,save
import json,base64,shutil

def github(repo,path,ref,name):
    p=fetch(f'https://api.github.com/repos/{repo}/contents/{path}?ref={ref}',name+'.api.json')
    j=json.loads(p.read_bytes());assert j['encoding']=='base64'
    raw=base64.b64decode(j['content']);dest=OUT/name
    if dest.exists():
        assert dest.read_bytes()==raw
    else:dest.write_bytes(raw)
    return {'url':j['html_url'],'git_blob_sha':j['sha'],'evidence':name}

def main():
    result=[];fail=[]
    for repo,path,ref,name in [
      ('CVEProject/cvelistV5','cves/2026/92xxx/CVE-2026-92287.json','main','CVE-record-current.json'),
      ('apache/arrow','cpp/thirdparty/versions.txt','apache-arrow-26.0.1','thirdparty-versions-current.txt'),
      ('apache/arrow','dev/tasks/python-wheels/github.windows.yml','apache-arrow-26.0.1','wheel-build-current.yml'),
      ('apache/arrow','python/pyarrow/tests/parquet/test_encryption.py','apache-arrow-26.0.1','upstream-encryption-tests.py'),
      ('CycloneDX/specification','schema/bom-1.6.schema.json','1.6','bom-current.schema.json'),
      ('CycloneDX/specification','schema/spdx.schema.json','1.6','spdx-current.schema.json'),
      ('CycloneDX/specification','schema/jsf-0.82.schema.json','1.6','jsf-current.schema.json')]:
        try:result.append(github(repo,path,ref,name))
        except Exception as e:fail.append({'source':repo+'/'+path,'error':type(e).__name__+': '+str(e)[:180]})
    p=fetch('https://security.apache.org/projects/arrow/CVE-2026-92287.cve.json','apache-cve-current.json')
    shutil.copyfile(p,OUT/p.name)
    closure=json.loads((OUT/'fixed-resolution.json').read_text(encoding='utf-8'))
    queries=[{'package':{'name':k,'ecosystem':'PyPI'},'version':v['version']} for k,v in sorted(closure['packages'].items())]
    p=fetch('https://api.osv.dev/v1/querybatch','osv-fixed-querybatch.json',body={'queries':queries})
    shutil.copyfile(p,OUT/p.name)
    save('osv-fixed-query-input.json',queries)
    save('supplemental-source-results.json',{'success':result,'failures':fail,'reason':'Official raw hostname inaccessible on initial acquisition; API contents preserves source bytes and git blob identity'})
    print(json.dumps({'sources':len(result),'failures':fail,'osv_queries':len(queries)},indent=2))

if __name__=='__main__':main()
