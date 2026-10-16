"""python -m verdantrock_leads.worker --database <isolated-path> <command>."""
import argparse
import json
from pathlib import Path
import signal
import sqlite3
from pydantic import ValidationError
from .contracts import TaskSpec,StandingAuthorization,WorkerError
from .service import WorkerService
from .runtime import Worker


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',type=Path,required=True)
    sub=p.add_subparsers(dest='command',required=True)
    for name in ('init','plans','history','budget','logs'):sub.add_parser(name)
    create=sub.add_parser('create');create.add_argument('--json',type=Path,required=True);create.add_argument('--enabled',action='store_true')
    update=sub.add_parser('update');update.add_argument('--json',type=Path,required=True);update.add_argument('--id',required=True);update.add_argument('--revision',type=int,required=True)
    grant=sub.add_parser('authorize-fixture');grant.add_argument('--json',type=Path,required=True)
    bind=sub.add_parser('bind');bind.add_argument('--plan',required=True);bind.add_argument('--authorization',required=True)
    for name in ('enable','pause','run','cancel','resume','revoke','authorization'):
        q=sub.add_parser(name);q.add_argument('--id',required=True)
    trigger=sub.add_parser('trigger');trigger.add_argument('--plan',required=True);trigger.add_argument('--operation',required=True)
    sub.add_parser('once')
    serve=sub.add_parser('serve');serve.add_argument('--poll-seconds',type=float,default=.5);serve.add_argument('--max-seconds',type=float)
    serve.add_argument('--lease-seconds',type=int,default=15);serve.add_argument('--heartbeat-seconds',type=float,default=2)
    args=p.parse_args(argv)
    try:
        s=WorkerService.create(args.database) if args.command=='init' else WorkerService(args.database)
        if args.command=='init':out=dict(authority_id=s.authority_id,mode='isolated_only',real_network_enabled=False)
        elif args.command=='create':out=s.create_plan(TaskSpec.model_validate_json(args.json.read_text(encoding='utf-8')),enabled=args.enabled)
        elif args.command=='update':out=s.update_plan(args.id,TaskSpec.model_validate_json(args.json.read_text(encoding='utf-8')),expected_revision=args.revision)
        elif args.command=='authorize-fixture':out=s.install_authorization(StandingAuthorization.model_validate_json(args.json.read_text(encoding='utf-8')))
        elif args.command=='bind':s.bind_authorization(args.plan,args.authorization);out={'bound':True}
        elif args.command=='enable':out=s.set_enabled(args.id,True)
        elif args.command=='pause':out=s.set_enabled(args.id,False)
        elif args.command=='trigger':out=s.trigger(args.plan,args.operation)
        elif args.command=='run':out=s.run(args.id)
        elif args.command=='cancel':s.cancel(args.id);out=s.run(args.id)
        elif args.command=='resume':s.resume(args.id);out=s.run(args.id)
        elif args.command=='revoke':s.revoke_authorization(args.id);out=s.authorization(args.id)
        elif args.command=='authorization':out=s.authorization(args.id)
        elif args.command in {'plans','history','budget','logs'}:out=getattr(s,args.command)()
        else:
            worker=Worker(s,lease_seconds=args.lease_seconds if args.command=='serve' else 15,
                heartbeat_seconds=args.heartbeat_seconds if args.command=='serve' else 2)
            signal.signal(signal.SIGINT,lambda *a:worker.stop.set())
            signal.signal(signal.SIGTERM,lambda *a:worker.stop.set())
            out=worker.serve(poll_seconds=args.poll_seconds,max_seconds=args.max_seconds) if args.command=='serve' else {'claimed':worker.run_once()}
        # No provider contents, credentials or original exception text cross this CLI.
        print(json.dumps(out,ensure_ascii=True,indent=2));return 0
    except Exception as e:
        code=e.code if isinstance(e,WorkerError) else 'invalid_input'
        print(json.dumps({'error_code':code,'real_network_enabled':False}));return 2


if __name__=='__main__':raise SystemExit(main())
