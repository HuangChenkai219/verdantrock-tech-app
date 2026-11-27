"""Original PS gate commands, without changing Windows execution policy."""
import os,subprocess,sys
from audit import ROOT
render='--render' in sys.argv
attempt='coverage-render-02' if render else 'coverage-check-01'
commands=[['tools/doc_archive/archive.py','check-location','--summary'],
          ['tools/doc_archive/task_documents.py','check'],
          ['-m','pytest','tests/test_feature_coverage.py','-q','--basetemp=.pytest-tmp/coverage-gate','-p','no:cacheprovider',
           '--junitxml=docs/acceptance/d-series/evidence/d22_01/'+attempt+'.xml'],
          ['scripts/feature_coverage.py']+(['--render'] if render else [])]
for args in commands:
    print('ORIGINAL GATE:',args,flush=True)
    code=subprocess.call([sys.executable,'-B',*args],cwd=ROOT,env=os.environ|{'PYTHONDONTWRITEBYTECODE':'1','PYTEST_ADDOPTS':''})
    if code:raise SystemExit(code)
