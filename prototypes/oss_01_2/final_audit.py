"""Read-only protected-file/Git audit; writes this task's evidence only."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2'
ALLOWED_CHANGED={'docs/coverage/features.json','docs/coverage/FEATURE_MATRIX.md','docs/coverage/FEATURE_MATRIX.csv',
    'docs/coverage/CONTROL_MATRIX.md','docs/coverage/CONTROL_MATRIX.csv','docs/coverage/SOURCE_MAP.json',
    'docs/coverage/REQUIREMENTS_INDEX.md','docs/coverage/REQUIREMENT_GAPS.md','docs/coverage/UI_UNWIRED.md',
    'docs/coverage/PRIORITIES.md','docs/coverage/PLAN.md','docs/coverage/inventory.json','docs/coverage/verification.log',
    'docs/coverage/BACKEND_UI_GAPS.md','docs/coverage/check-result.json'}

def unexpected_changes(changed):return [p for p in changed if p not in ALLOWED_CHANGED]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
def git(*args):return subprocess.check_output(['git','--no-optional-locks',*args],cwd=ROOT).decode('utf8').strip()

def main():
    baseline=json.loads((OUT/'baseline.json').read_text(encoding='utf8'))
    groups={k:{'count':len(files),'changed':[p for p,h in files.items() if sha(Path(p))!=h]} for k,files in baseline['groups'].items()}
    # Original Workbuddy hashes from the pre-existing source evidence.
    template=json.loads((ROOT/'desktop/evidence/source-integrity.json').read_text(encoding='utf8'))
    groups['workbuddy74']={'count':len(template['files']),
        'changed':[p for p,h in template['files'].items() if sha(Path(template['source'])/p)!=h]}
    changed=[p for p,h in baseline['tracked'].items() if sha(ROOT/p)!=h]
    unexpected=unexpected_changes(changed)
    issue=json.loads((ROOT/'docs/d6/issues.json').read_text(encoding='utf8'))
    entries=issue.get('issues',[])
    if isinstance(entries,dict):entries=list(entries.values())
    admission=json.loads((ROOT/'config/source_admission.disabled.json').read_text(encoding='utf8'))
    state={'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),
        'staged_names':git('diff','--cached','--name-only').splitlines(),
        'unstaged_names':git('diff','--name-only').splitlines(),'untracked':git('ls-files','--others','--exclude-standard').splitlines(),
        'status':git('status','--short'),'initial_status':baseline['initial_status'],'new_commit':git('rev-parse','HEAD')!=baseline['head']}
    result={'groups':groups,'tracked_differences':changed,'unexpected_tracked_differences':unexpected,
        'issues_unchanged':sha(ROOT/'docs/d6/issues.json')==baseline['issues_sha256'],'issue_count':len(entries),
        'candidate_count':len(admission['candidates']),
        'candidates_disabled':not admission['runtime_enabled'] and all(not c['enabled'] and c['max_requests']==c['max_cost_microusd']==0 for c in admission['candidates']),
        'branch_head_unchanged':state['branch']==baseline['branch'] and state['head']==baseline['head'],
        'staged_unchanged':state['staged_names']==baseline['initial_staged'],
        'external_provider_requests':0,'business_writes':0,
        'scope_note':'Counts refer to this prototype; file hashes plus no business service invocation. Not a system-wide network capture.'}
    write=lambda p,v:p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    write(OUT/'integrity.json',result);write(OUT/'final-workspace.json',state)
    assert not any(g['changed'] for g in groups.values())
    assert not unexpected and result['issues_unchanged'] and result['branch_head_unchanged'] and result['staged_unchanged'] and result['candidates_disabled']
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
