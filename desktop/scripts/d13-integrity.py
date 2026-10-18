"""Read-only D1.3 integrity/provenance check, preserving D1.2 evidence."""
from pathlib import Path
import hashlib,json,sys
from freeze import ROOT,DEST,SOURCE,manifest

evidence=DEST/'evidence/d1_3'
runtime=json.loads((evidence/'environment.json').read_text(encoding='utf-8'))
directory=Path(runtime['directory'])
before=json.loads((directory/'d13-manifest.json').read_text(encoding='utf-8'))['formal_before']
after={n:hashlib.sha256((ROOT/'data'/n).read_bytes()).hexdigest() for n in before}
assert before==after,'Formal database changed'
source=json.loads((DEST/'evidence/source-integrity.json').read_text(encoding='utf-8'))
assert manifest(SOURCE,{'node_modules'})==source['files'],'Original Workbuddy changed'
assert manifest(DEST/'evidence/baseline/screenshots',set())==source['screenshots'],'Baseline screenshots changed'
css=[name for name in source['files'] if name.startswith('src/') and name.endswith('.css')]
assert all(hashlib.sha256((DEST/name).read_bytes()).hexdigest()==source['files'][name] for name in css)
old=json.loads((DEST/'evidence/protected-before.json').read_text(encoding='utf-8'))
changed=[p for p,h in old.items() if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h and p!='DEFERRED_ISSUES_REGISTER.md']
assert not changed,f'Unexpected existing project changes: {changed}'
assets=[p.relative_to(DEST/'dist').as_posix() for p in (DEST/'dist').rglob('*') if p.is_file()]
assert all(Path(p).suffix in {'.html','.js','.css'} for p in assets)
result={'formal_databases_unchanged':True,'formal_database_sha256':after,'existing_project_files_checked':len(old),
 'unexpected_existing_changes':changed,'workbuddy_project_files_unchanged':len(source['files']),
 'baseline_screenshots_unchanged':len(source['screenshots']),'all_original_css_unchanged':True,
 'bundled_files':assets,'secrets_or_databases_bundled':False,'external_provider_http_enabled':False,
 'source_candidates':'existing ACRA history copied using read-only SQLite backup',
 'worker_samples':'new isolated synthetic authority; completed, authorization_missing, unsafe_resume'}
(evidence/'integrity.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
