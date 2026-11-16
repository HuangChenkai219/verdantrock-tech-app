"""Prepare DuckDB from a pre-existing, pinned local cache. Never downloads.

Run with the project Python. An explicit Python 3.12 executable is required.
No production dependency file or .venv is changed.
"""
import argparse
import base64
import csv
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2'
ENV=ROOT/'.pytest-tmp/oss-01-2/duckdb-env'

def audit_distribution(root,name):
    dist=next(d for d in metadata.distributions(path=[str(root)]) if d.metadata['Name'].lower()==name)
    licenses=[];mismatches=[];checked=0
    for item in dist.files or []:
        path=Path(dist.locate_file(item))
        if item.hash and item.hash.mode=='sha256':
            if not path.is_file() or base64.urlsafe_b64encode(hashlib.sha256(path.read_bytes()).digest()).decode().rstrip('=')!=item.hash.value:
                mismatches.append(str(item))
            checked+=1
        if ('license' in str(item).lower() or 'notice' in str(item).lower()) and path.is_file():
            # Preserve relative paths: Spark's Apache LICENSE != DuckDB core MIT.
            target=OUT/'licenses'/name/Path(item)
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
            licenses.append({'path':target.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'source':str(path)})
    return {'name':dist.metadata['Name'],'version':dist.version,'python':dist.metadata.get('Requires-Python'),
        'license_expression':dist.metadata.get('License-Expression') or dist.metadata.get('License'),
        'requirements':dist.requires or [],'license_files':licenses,'record_checked':checked,'record_mismatches':mismatches,
        'scope':'Base distributions and supplied LICENSE/NOTICE reviewed. No optional extras installed; not a full native binary SBOM, vulnerability scan or production redistribution clearance.'}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--python312',required=True);parser.add_argument('--cached-duckdb',required=True)
    args=parser.parse_args();cache=Path(args.cached_duckdb).resolve()
    record=cache/'duckdb-1.5.3.dist-info/RECORD'
    assert record.is_file() and (cache/'_duckdb.cp312-win_amd64.pyd').is_file(),'Need existing cached Windows cp312 DuckDB 1.5.3'
    for filename,expected,_ in csv.reader(record.read_text(encoding='utf8').splitlines()):
        if expected.startswith('sha256='):
            source=(cache/filename).resolve();assert source.is_relative_to(cache)
            assert base64.urlsafe_b64encode(hashlib.sha256(source.read_bytes()).digest()).decode().rstrip('=')==expected.split('=',1)[1]
    subprocess.run([args.python312,'-B','-m','venv','--without-pip',str(ENV)],check=True)
    site=ENV/'Lib/site-packages'
    for path in cache.iterdir():
        if path.is_dir():shutil.copytree(path,site/path.name,dirs_exist_ok=True)
        else:shutil.copy2(path,site/path.name)
    result=[audit_distribution(ROOT/'.venv/Lib/site-packages','pyarrow'),audit_distribution(site,'duckdb')]
    assert all(not r['record_mismatches'] for r in result)
    (OUT/'dependency-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (OUT/'environment.json').write_text(json.dumps({'python312':args.python312,'cached_duckdb':str(cache),'cache_is_local_not_a_fresh_upstream_provenance_check':True,
        'cache_binary_sha256':hashlib.sha256((cache/'_duckdb.cp312-win_amd64.pyd').read_bytes()).hexdigest(),
        'project_python':sys.version,'isolated_env':str(ENV),'network_downloads':0,'production_dependency_changes':0},indent=2)+'\n',encoding='utf8')
    print('Offline environment copied and RECORD-verified; dependency-audit.json written.')

if __name__=='__main__':main()
