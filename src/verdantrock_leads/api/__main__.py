"""python -m verdantrock_leads.api schema|serve. Production defaults fail closed."""
import argparse
import json
from pathlib import Path

from .app import create_app
from .auth import DevelopmentIdentity
from .contracts import ApiSettings


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    schema=commands.add_parser('schema');schema.add_argument('--output',required=True,type=Path)
    serve=commands.add_parser('serve');serve.add_argument('--settings',type=Path)
    serve.add_argument('--identities',type=Path)
    args=parser.parse_args(argv)
    try:
        if args.command=='schema':
            value=create_app().openapi()
            args.output.parent.mkdir(parents=True,exist_ok=True)
            with args.output.open('x',encoding='utf-8') as stream:
                json.dump(value,stream,ensure_ascii=False,indent=2)
            print(json.dumps(dict(status='schema_exported',api_version='lead-http.v1')))
            return 0
        settings=ApiSettings()
        if args.settings:
            if args.settings.stat().st_size>32768:
                raise ValueError('settings_too_large')
            settings=ApiSettings.model_validate_json(args.settings.read_text(encoding='utf-8'))
        identities=[]
        if args.identities:
            if settings.mode!='development' or not settings.isolated_root:
                raise ValueError('development_only')
            if not args.identities.resolve().is_relative_to(settings.isolated_root.resolve()) or args.identities.stat().st_size>65536:
                raise ValueError('identity_file_denied')
            identities=[DevelopmentIdentity.model_validate(v) for v in json.loads(args.identities.read_text(encoding='utf-8'))]
        app=create_app(settings,identities=identities)
        import uvicorn
        uvicorn.run(app,host=settings.host,port=settings.port,access_log=False,log_level='warning',
            proxy_headers=False,server_header=False,timeout_keep_alive=5,limit_concurrency=32,
            h11_max_incomplete_event_size=65536)
        return 0
    except Exception:
        # No config contents, paths, bearer credentials or raw exception in CLI output.
        print(json.dumps(dict(error_code='api_configuration_error',real_network_enabled=False)))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
