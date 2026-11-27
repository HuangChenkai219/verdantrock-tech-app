"""Read-only evidence/production baseline; existing dirty work is protected."""
from pathlib import Path
from collections import defaultdict
import datetime,hashlib,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_03'
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
SHARED={'docs/acceptance/INDEX.md','docs/acceptance/catalog.json','docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md','docs/coverage/SOURCE_MAP.json','docs/coverage/check-result.json','docs/coverage/features.json','docs/coverage/inventory.json'}
def main():
    OUT.mkdir(parents=True,exist_ok=True);dest=OUT/'baseline.json'
    if dest.exists():raise FileExistsError(dest)
    git=lambda *a:subprocess.check_output(['git',*a],cwd=ROOT,text=True,encoding='utf-8').strip()
    state={'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),'status':git('status','--porcelain=v1','-uall'),
           'staged':git('diff','--cached','--name-only'),'index_sha256':sha(ROOT/git('rev-parse','--git-path','index'))}
    paths=git('ls-files','--cached','--others','--exclude-standard','-z').split('\0')
    files={f:sha(ROOT/f) for f in paths if f and (ROOT/f).is_file() and not f.startswith('docs/oss/evidence/oss_01_2_r3/r3_03/') and '/.env' not in f and not f.startswith('.env')}
    prior=load(ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02/baseline.json');sys.path.insert(0,str(ROOT/'tools/doc_archive'));import relocate
    errors=[];groups={}
    for group,items in prior['protected_groups'].items():
        groups[group]={}
        for absolute,v in items.items():
            h=hashlib.sha256(relocate.protected_bytes(Path(absolute))).hexdigest();groups[group][absolute]={'before_sha256':h,'historical_sha256':v['historical_sha256']}
            if h!=v['historical_sha256']:errors.append(absolute)
    manifests={}
    for rel in ['docs/oss/evidence/oss_01_2_r2/delivery-manifest.json','docs/oss/evidence/oss_01_2_r3/r3-delivery-manifest.json','docs/oss/evidence/oss_01_2_r3/r3_01/delivery-manifest.json','docs/oss/evidence/oss_01_2_r3/r3_02/delivery-manifest.json']:
        m=load(ROOT/rel);bad=[];shared=[]
        for f,v in m['files'].items():
            if not (ROOT/f).is_file():bad.append(f)
            elif sha(ROOT/f)!=v['sha256']:
                if f in SHARED:shared.append(f)
                else:bad.append(f)
        manifests[rel]={'count':len(m['files']),'immutable_mismatches':bad,'historical_shared_index_changes':shared,'manifest_sha256':sha(ROOT/rel)};errors.extend(bad)
    assets=load(ROOT/'docs/oss/evidence/oss_01_2_r2/noncode-assets.json');site=ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed/Lib/site-packages';content=defaultdict(list)
    for x in assets:
        p=(site/x['path']).resolve();assert p.is_relative_to(site.resolve())
        if sha(p)!=x['sha256'] or p.stat().st_size!=x['bytes']:errors.append(x['path'])
        content[x['sha256']].append(x['path'])
    native=load(ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02/pe-metadata.json')
    for x in native:
        if sha(x['file'])!=x['sha256']:errors.append(x['file'])
    production={f:sha(ROOT/'.venv'/f) for f in prior['production_pyarrow_files']}
    if production!=prior['production_pyarrow_files']:errors.append('production PyArrow drift')
    if len(assets)!=571 or len(content)!=569:errors.append('asset/group baseline mismatch')
    reports=[p for p in (ROOT/'docs/acceptance/oss').glob('*.md') if any(k in p.name for k in ['OSS-01.2-R2','OSS-01.2-R3-00','OSS-01.2-R3-01','OSS-01.2-R3-02','OSS-01.2-R3_GAP','OSS-01.2-R3_BUILD'])]
    review=[{'path':p.relative_to(ROOT).as_posix(),'sha256':sha(p),'lines':len(p.read_text(encoding='utf-8').splitlines()),'title':p.read_text(encoding='utf-8').splitlines()[0]} for p in sorted(reports)]
    bom=load(ROOT/'docs/acceptance/oss/OSS-01.2-R2_SBOM.cdx.json');assert len(bom['components'])==650
    result={'task':'OSS-01.2-R3-03','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'git':state,'files':files,'protected_groups':groups,
       'prior_manifests':manifests,'native68_before':{x['file']:x['sha256'] for x in native},'production_pyarrow_files':production,'production_version':'23.0.1',
       'assets':assets,'content_groups':dict(content),'reviewed_reports':review,'sbom_components':650,'errors':errors,
       'note':'Current R3-01/R3-02 dirty work retained; no database opened, candidate imported, package installed, or Git state mutated.'}
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'files':len(files),'assets':len(assets),'groups':len(content),'reviewed_reports':len(review),'prior_manifests':manifests,'errors':errors},ensure_ascii=False),flush=True)
    raise SystemExit(bool(errors))
if __name__=='__main__':main()
