"""Read-only before/after file checks; never opens original databases."""
import hashlib,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[4]
out=Path(__file__).parent
baseline=json.loads((out/'baseline.json').read_text(encoding='utf-8'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
groups={name:dict(count=len(files),changed=[p for p,h in files.items() if sha(Path(p))!=h]) for name,files in baseline['groups'].items()}
template=json.loads((root/'desktop/evidence/source-integrity.json').read_text())
groups['template']=dict(count=len(template['files']),changed=[p for p,h in template['files'].items() if sha(Path(template['source'])/p)!=h])
changed=[p for p,h in baseline['files'].items() if sha(root/p)!=h]
index=hashlib.sha256(subprocess.check_output(['git','ls-files','--stage','-z'],cwd=root)).hexdigest()
issues=json.loads((root/'docs/d6/issues.json').read_text(encoding='utf-8'))
sources=json.loads((root/'config/source_admission.disabled.json').read_text(encoding='utf-8'))
result=dict(groups=groups,changed_existing_files=changed,
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
    branch=subprocess.check_output(['git','branch','--show-current'],cwd=root,text=True).strip(),
    index_unchanged=index==baseline['index'],
    issues_unchanged='docs/d6/issues.json' not in changed,
    issue_count=len(issues['issues']),
    candidates=len(sources['candidates']),
    all_candidates_disabled=sources['runtime_enabled'] is False and all(c['enabled'] is False and c['max_requests']==c['max_cost_microusd']==0 for c in sources['candidates']),
    status=subprocess.check_output(['git','status','--short'],cwd=root,text=True),
    original_databases_opened=False)
(out/'integrity.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='status'},ensure_ascii=True,indent=2))
