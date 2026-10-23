"""Read-only original protection and new canonical target verification."""
from pathlib import Path
import hashlib,json,sqlite3,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'desktop/scripts'))
from freeze import SOURCE,manifest
OUT=ROOT/'desktop/evidence/d10'
load=lambda p:json.loads(p.read_text(encoding='utf-8'))
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before=load(OUT/'before.json');workspace=load(OUT/'workspace.json');directory=Path(workspace['directory'])
assert directory.parent==ROOT/'data/test_tmp'
assert {n:digest(ROOT/'data'/n) for n in before['formal']}==before['formal']
assert manifest(SOURCE,{'node_modules'})==before['template']
assert manifest(ROOT/'desktop/evidence/baseline/screenshots',set())==before['screenshots']
for index,(n,value) in enumerate(before['existing_isolated_databases'].items()):
    assert digest(ROOT/n)==value,n
    if index%5000==0:print('protected isolated files checked',index,flush=True)
for n,value in before['artifacts'].items():assert digest(ROOT/'desktop/artifacts/windows'/n)==value,n
def connect(p):
    c=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True);c.execute('PRAGMA query_only=ON');return c
checks={}
for p in [*(ROOT/'data'/n for n in before['formal']),*directory.glob('*.sqlite3')]:
    with connect(p) as c:
        assert c.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
        assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
        checks[str(p.relative_to(ROOT))]='ok'
with connect(directory/'leads.sqlite3') as c:
    counts={t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('acra_candidates','acra_observations','companies')}
    assert counts['acra_candidates']==7
with connect(directory/'osm_leads.sqlite3') as c:
    assert c.execute('SELECT count(*) FROM osm_records').fetchone()[0]==0
with connect(directory/'worker.sqlite3') as c:
    assert c.execute("SELECT count(*) FROM worker_runs WHERE json_extract(spec_json,'$.provider')='osm'").fetchone()[0]==0
assert not (directory/'osm-policy.json').exists() and not (directory/'osm-package.json').exists()
run=load(directory/'d4-run.json');assert run['state']=='stopped'
owned=load(directory/'d4-runs'/run['run_id']/'receipt.json');assert owned['owned_children_stopped']
result=dict(formal_hashes_unchanged=True,previous_isolated_databases_unchanged=len(before['existing_isolated_databases']),historical_exes_unchanged=len(before['artifacts']),original_template_files_unchanged=len(before['template']),screenshot_baselines_unchanged=len(before['screenshots']),integrity=checks,historical_counts=counts,new_osm_records=0,new_osm_worker_executions=0,source_grants_not_issued=True,external_provider_requests=0,owned_processes_stopped=True,new_collection=False,production_authorized=False)
(OUT/'integrity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='integrity'}))
