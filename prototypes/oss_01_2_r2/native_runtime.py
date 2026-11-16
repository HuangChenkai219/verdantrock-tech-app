"""Read-only direct PE dependency resolution, never LoadLibrary or execute assets."""
from pathlib import Path
import os,sys,json,hashlib
from supply_chain import pe
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r2'
SITE=ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed/Lib/site-packages'

def main():
    files=[p for p in SITE.rglob('*') if p.is_file() and p.suffix.lower() in {'.dll','.pyd','.exe'}]
    native=json.loads((OUT/'native-assets.json').read_text(encoding='utf-8'))
    names=sorted(set(n for item in native for k in ['imports','delay_imports'] for n in item[k]))
    result=[]
    for name in names:
        packaged=[p for p in files if p.name.lower()==name.lower()]
        physical=[]
        if not packaged:
            for base in [Path(sys.base_prefix),Path(sys.base_prefix)/'DLLs',Path(os.environ['SystemRoot'])/'System32']:
                p=base/name
                if p.is_file():physical.append(p)
        candidates=packaged or physical
        row={'import_name':name,'scope':'static direct import name lookup only; not Windows loader runtime trace'}
        if name.lower().startswith(('api-ms-win-','ext-ms-win-')) and not candidates:
            row['state']='WINDOWS_API_SET_CONTRACT';row['version']='OS servicing identity required, not an independently versioned package'
        elif candidates:
            row['state']='IDENTIFIED_FILE' if len(candidates)==1 else 'MULTIPLE_CANDIDATES'
            row['candidates']=[{'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size,'pe':pe(p)} for p in candidates]
        else:row.update(state='BLOCKED',reason='No corresponding packaged/Python/System32 file found; cannot infer runtime target')
        result.append(row)
    p=OUT/'windows-direct-runtime-dependencies.json';assert not p.exists();p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'direct_import_names':len(result),'states':{s:sum(r['state']==s for r in result) for s in sorted({r['state'] for r in result})},'complete_transitive_runtime_closure':'BLOCKED','loaded_or_executed_dlls':False},indent=2))

if __name__=='__main__':main()
