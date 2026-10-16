"""Production preparation is read-only; only an explicit isolated rehearsal runs."""
import argparse,json
from pathlib import Path
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from verdantrock_leads.management.lifecycle import ManagementLifecycle


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['plan','rehearse'])
    parser.add_argument('--path',type=Path)
    args=parser.parse_args()
    directory=ROOT/'data/test_tmp'/('m3_2_lifecycle_'+str(uuid4()))
    life=ManagementLifecycle(directory)
    if args.command=='plan':
        if args.path is None:parser.error('--path required')
        print(json.dumps(life.plan(args.path),indent=2));return
    directory.mkdir(parents=True,exist_ok=False)
    result=life.initialize_rehearsal(directory/'management.sqlite3',actor='ISOLATED OPERATOR',reference='M3.2 local initialization rehearsal only')
    backup=life.backup(directory/'management.sqlite3',directory/'backup.sqlite3',actor='ISOLATED OPERATOR')
    restored=life.restore(backup,directory/'restored.sqlite3',actor='ISOLATED OPERATOR')
    with (ROOT/'data/diagnostics'/('m3_2_lifecycle_'+directory.name+'.json')).open('x',encoding='utf-8') as stream:
        json.dump(dict(initialization=result,restore=restored,directory=str(directory)),stream,indent=2)
    print(json.dumps(dict(initialization=result,restore=restored,directory=str(directory)),indent=2))


if __name__=='__main__':
    try:main()
    except Exception:
        print(json.dumps(dict(error_code='management_lifecycle_blocked',production_initialized=False)))
        raise SystemExit(2)
