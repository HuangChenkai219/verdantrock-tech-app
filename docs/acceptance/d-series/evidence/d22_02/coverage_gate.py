"""Unchanged original coverage gate commands; no execution-policy adjustment."""
import os,subprocess,sys
from audit import ROOT,ENV
render='--render' in sys.argv
name='coverage-render-01' if render else 'coverage-check-01'
commands=[['tools/doc_archive/archive.py','check-location','--summary'],['tools/doc_archive/task_documents.py','check'],
    ['-m','pytest','tests/test_feature_coverage.py','-q','--basetemp=.pytest-tmp/coverage-gate','-p','no:cacheprovider',
     '--junitxml=docs/acceptance/d-series/evidence/d22_02/'+name+'.xml'],['scripts/feature_coverage.py']+(['--render'] if render else [])]
for args in commands:
    print('ORIGINAL GATE COMMAND:',args,flush=True)
    code=subprocess.call([sys.executable,'-B',*args],cwd=ROOT,env=ENV|{'PYTEST_ADDOPTS':''})
    if code:raise SystemExit(code)
