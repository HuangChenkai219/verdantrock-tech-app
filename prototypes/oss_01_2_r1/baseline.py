"""Capture R1 baseline without opening any business database."""
import hashlib,json,subprocess,sys,platform,importlib.metadata as metadata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r1'
OUT.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def git(*args):return subprocess.check_output(['git','--no-optional-locks',*args],cwd=ROOT).decode('utf8').strip()
files=set(git('ls-files').splitlines())|set(git('ls-files','--others','--exclude-standard').splitlines())
files={p:sha(ROOT/p) for p in sorted(files) if p and not p.startswith(('docs/oss/evidence/oss_01_2_r1/','prototypes/oss_01_2_r1/'))}
prior=json.loads((ROOT/'docs/oss/evidence/oss_01_2/baseline.json').read_text(encoding='utf8'))
groups={k:{p:sha(Path(p)) for p in v} for k,v in prior['groups'].items()}
drift={k:[p for p,h in v.items() if sha(Path(p))!=h] for k,v in prior['groups'].items()}
assert not any(drift.values()),drift
result={'root':str(ROOT),'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),
 'status':git('status','--short'),'staged':git('diff','--cached','--name-only').splitlines(),
 'files':files,'protected_groups':groups,'prior_protected_drift':drift,
 'python':sys.version,'machine':platform.platform(),'architecture':platform.machine(),
 'installed_versions':{n:metadata.version(n) for n in ['pyarrow','shapely','numpy','requests','psutil']},
 'production_databases_opened':False}
(OUT/'baseline.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(json.dumps({k:v for k,v in result.items() if k not in {'files','protected_groups'}},ensure_ascii=False,indent=2))
