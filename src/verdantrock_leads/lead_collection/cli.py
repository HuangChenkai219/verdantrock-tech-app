"""Offline application entry; no execute, scheduler, implicit init or migration."""
import json
from pathlib import Path
import sqlite3

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from . import CONTRACT_VERSION
from .contracts import CollectionScope, LeadQuery, RelationshipCommand, RelationshipPermission, RegistrationReviewCommand
from .errors import LeadError
from .router import CountrySourceRouter
from .service import LeadCollectionService


def add_commands(sub):
    parser = sub.add_parser('leads', help='M1 offline plans, queries, reference reviews and lawful exports')
    parser.add_argument('--database', default=None)
    parser.add_argument('--osm-database', default='data/osm_leads.sqlite3')
    parser.add_argument('--write-isolated', action='store_true', help='Enable reviews only on an isolated database copy')
    parser.add_argument('--overture-permission-json', help='Reviewed server-owned map-use supplement; never enables network')
    commands = parser.add_subparsers(dest='leads_command', required=True)
    plan = commands.add_parser('plan')
    plan.add_argument('--country', default='SG')
    plan.add_argument('--region', default='sg_west_tile8')
    plan.add_argument('--industry', action='append', default=None)
    for name in ('query', 'export'):
        p = commands.add_parser(name)
        p.add_argument('--country', default=None)
        p.add_argument('--region')
        p.add_argument('--industry')
        p.add_argument('--provider')
        p.add_argument('--kind', choices=['registry_candidate','map_place','suspected_facility','confirmed_facility','sales_customer'])
        p.add_argument('--review-status')
        p.add_argument('--text')
        p.add_argument('--limit', type=int, default=50)
        p.add_argument('--offset', type=int, default=0)
        if name == 'export':
            p.add_argument('--output', required=True)
            p.add_argument('--mode', choices=['review','sales'], default='review')
    p = commands.add_parser('evidence'); p.add_argument('--id', required=True)
    p = commands.add_parser('suggest'); p.add_argument('--candidate-id', required=True)
    commands.add_parser('relationships')
    p = commands.add_parser('propose')
    p.add_argument('--candidate-id', required=True); p.add_argument('--place-id', required=True)
    p.add_argument('--permission-json', required=True)
    p = commands.add_parser('review'); p.add_argument('--command-json', required=True)
    p = commands.add_parser('review-registration'); p.add_argument('--command-json', required=True)
    p = commands.add_parser('import-map-sample',help='Offline projected Overture sample into an isolated store only')
    p.add_argument('--input',required=True);p.add_argument('--manifest-json',required=True)
    p.add_argument('--regional-parquet',action='store_true', help='Use an approved local Singapore Places GeoParquet projection')


def _document(path):
    file = Path(path)
    if not file.is_file() or file.stat().st_size > 65536:
        raise LeadError('invalid_input')
    return json.loads(file.read_text(encoding='utf-8-sig'))


def handle(args, config):
    try:
        database = Path(args.database or str(config.app.database_url).removeprefix('sqlite:///'))
        if args.leads_command == 'plan':
            result = CountrySourceRouter(args.config_dir, database).plan(CollectionScope(
                country_code=args.country, region=args.region,
                industries=args.industry or ['ready_mix_concrete_manufacturer'])).model_dump(mode='json')
        else:
            app = LeadCollectionService(database, Path(args.osm_database), config_dir=args.config_dir,
                allow_writes=args.write_isolated,
                overture_permission=_map_permission(args.overture_permission_json))
            if args.leads_command in {'query', 'export'}:
                query = LeadQuery(country_code=args.country, region=args.region, industry=args.industry,
                    provider=args.provider, kind=args.kind, review_status=args.review_status,
                    text=args.text, limit=args.limit, offset=args.offset)
                result = (app.query(query).model_dump(mode='json') if args.leads_command == 'query' else
                          app.export(query, Path(args.output), mode=args.mode))
            elif args.leads_command == 'evidence':
                result = app.evidence(args.id)
            elif args.leads_command == 'suggest':
                result = dict(suggestions=app.suggestions(args.candidate_id), network_requests=0, persisted=False)
            elif args.leads_command == 'relationships':
                result = dict(relationships=app.relationships(), network_requests=0)
            elif args.leads_command == 'propose':
                result = app.propose_relationship(args.candidate_id, args.place_id,
                    RelationshipPermission.model_validate(_document(args.permission_json)))
            elif args.leads_command == 'review-registration':
                result = app.review_registration(RegistrationReviewCommand.model_validate(_document(args.command_json)))
            elif args.leads_command == 'import-map-sample':
                manifest = _document(args.manifest_json)
                if args.regional_parquet:
                    from .sg_overture import RegionalPlacesAsset, import_sg_parquet
                    result = import_sg_parquet(app, Path(args.input), RegionalPlacesAsset.model_validate(manifest))
                else:
                    from .map_sample import MapSampleManifest
                    result = app.import_map_sample(Path(args.input), MapSampleManifest.model_validate(manifest))
            else:
                result = app.review_relationship(RelationshipCommand.model_validate(_document(args.command_json)))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except LeadError as error:
        code = error.code
    except (ValidationError, ValueError, TypeError, KeyError):
        code = 'invalid_input'
    except (OSError, sqlite3.DatabaseError, SQLAlchemyError):
        code = 'database_unavailable'
    print(json.dumps(dict(schema_version=CONTRACT_VERSION, error_code=code, network_requests=0)))
    return 2


def _map_permission(path):
    if not path:
        return None
    from .overture_bridge import OvertureMapPermission
    return OvertureMapPermission.model_validate(_document(path))
