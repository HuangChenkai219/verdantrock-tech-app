"""Freeze current files and existing isolated tools. No target imports or DB access."""
from pathlib import Path
import hashlib, json, subprocess, sys, datetime

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02'
PREV=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_01'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    target=OUT/'baseline.json'
    if target.exists():raise FileExistsError(target)
    git=lambda *a:subprocess.check_output(['git',*a],cwd=ROOT,text=True,encoding='utf-8').strip()
    state={'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),
           'status':git('status','--porcelain=v1','-uall'),'staged':git('diff','--cached','--name-only'),
           'index_sha256':sha(ROOT/git('rev-parse','--git-path','index'))}
    paths=git('ls-files','--cached','--others','--exclude-standard','-z').split('\0')
    files={p:sha(ROOT/p) for p in paths if p and (ROOT/p).is_file() and not p.startswith('docs/oss/evidence/oss_01_2_r3/r3_02/') and '/.env' not in p and not p.startswith('.env')}
    prior=load(PREV/'baseline.json');sys.path.insert(0,str(ROOT/'tools/doc_archive'));import relocate
    groups={};errors=[]
    for name,items in prior['protected_groups'].items():
        groups[name]={}
        for absolute,item in items.items():
            h=hashlib.sha256(relocate.protected_bytes(Path(absolute))).hexdigest()
            groups[name][absolute]={'before_sha256':h,'historical_sha256':item['historical_sha256']}
            if h!=item['historical_sha256']:errors.append('protected:'+absolute)
    manifests={}
    for rel in ['docs/oss/evidence/oss_01_2_r2/delivery-manifest.json','docs/oss/evidence/oss_01_2_r3/r3-delivery-manifest.json','docs/oss/evidence/oss_01_2_r3/r3_01/delivery-manifest.json']:
        doc=load(ROOT/rel);bad=[f for f,v in doc['files'].items() if not (ROOT/f).is_file() or sha(ROOT/f)!=v['sha256']]
        manifests[rel]={'count':len(doc['files']),'mismatches':bad,'manifest_sha256':sha(ROOT/rel)};errors.extend(bad)
    env=ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed';site=env/'Lib/site-packages'
    native=load(ROOT/'docs/oss/evidence/oss_01_2_r2/native-assets.json');native_before={}
    for row in native:
        p=(site/row['path']).resolve()
        if not p.is_relative_to(env.resolve()):raise ValueError('Unbounded old native path')
        h=sha(p);native_before[row['owner']+':'+row['path']]={'path':str(p),'sha256':h,'bytes':p.stat().st_size}
        if h!=row['sha256'] or p.stat().st_size!=row['bytes']:errors.append('native:'+str(p))
    production={f:sha(ROOT/'.venv'/f) for f in prior['production_pyarrow_files']}
    if production!=prior['production_pyarrow_files']:errors.append('production PyArrow drift')
    result={'task':'OSS-01.2-R3-02','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'git':state,'files':files,'protected_groups':groups,'prior_manifests':manifests,'native68_before':native_before,
            'production_pyarrow_files':production,'production_version':'23.0.1','errors':errors,
            'note':'Existing R3-01 dirty files protected. Fixed candidate native files read as data only. No DB opened, no target loaded.'}
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'files':len(files),'native':len(native_before),'manifests':manifests,'groups':{n:len(i) for n,i in groups.items()},'errors':errors},ensure_ascii=False),flush=True)
    raise SystemExit(bool(errors))

if __name__=='__main__':main()
