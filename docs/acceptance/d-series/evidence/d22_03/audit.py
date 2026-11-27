"""D22-03 planning evidence only; reuse prior protection and logging helpers."""
import importlib.util,sys
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[4]
spec=importlib.util.spec_from_file_location('d2202_readonly_helpers',OUT.parent/'d22_02/audit.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.OUT=OUT
sha=m.sha;dump=m.dump;state=m.state;protection=m.protection;ENV=m.ENV;SHARED=m.SHARED
if __name__=='__main__':
    if sys.argv[1]=='baseline':m.baseline()
    elif sys.argv[1]=='run':raise SystemExit(m.run(sys.argv[2],sys.argv[3:]))
