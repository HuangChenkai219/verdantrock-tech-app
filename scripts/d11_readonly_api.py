"""Owned API-only D11 acceptance; never starts/ticks a Worker or capture."""
from pathlib import Path
from uuid import UUID
import argparse,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'scripts')]


def run(command,identity):
    if str(UUID(identity))!=identity:raise ValueError('invalid_run')
    directory=ROOT/'data/test_tmp/d1_3_9bb9baac-ea99-49d5-bf5a-73ed8f400d63'
    from d4_workspaces import validate_workspace,refresh_session,atomic_json,read_run,process_owned
    validate_workspace(directory)
    shared=read_run(directory)
    if shared and process_owned(shared,directory):raise ValueError('shared_workspace_running')
    out=ROOT/'desktop/evidence/d11'/identity
    if command=='prepare':
        out.mkdir(exist_ok=False)
        for role in ('admin','readonly'):
            target=directory.parent/(directory.name+'_d11_'+role);target.mkdir(exist_ok=True)
            config=json.loads((directory/'desktop-connection.json').read_text(encoding='utf-8'))
            config.update(refresh_session(directory,role));atomic_json(target/'desktop-connection.json',config)
        print(json.dumps(dict(port=config['port'],worker_started=False,external_requests=0,stop_file=str(out/'api.stop'))))
    else:
        if not out.is_dir() or (out/'api.stop').exists():raise ValueError('owned_run_unavailable')
        from d1_3_desktop import api_child  # installs the existing non-loopback network deny guard
        api_child(directory,stop_file=out/'api.stop',read_only_mode=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['prepare','serve']);p.add_argument('--run',required=True)
    args=p.parse_args();run(args.command,args.run)
