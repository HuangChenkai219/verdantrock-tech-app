"""Source CLI emits safe statistics only. Google contents have no CSV/log command."""
import json
from pathlib import Path
from .config import load_provider_config
from .google_places import field_mask
from .policy import allowed
from .service import boundary_for, search_source, source_runs, compare_sources, database_path
from .types import SearchRequest, ProviderError
from .usage import UsageLedger
from .odbl_store import ODbLStore


def add_commands(sub):
    parser = sub.add_parser("sources", help="Provider discovery, policy and usage controls")
    commands = parser.add_subparsers(dest="source_command",required=True)
    listing = commands.add_parser("list")
    listing.add_argument("--enabled-only",action="store_true")
    policy = commands.add_parser("policy")
    policy.add_argument("--provider",required=True)
    policy.add_argument("--field",required=True)
    policy.add_argument("--destination",choices=["central","identifiers","odbl","csv","log"],default="central")
    for name in ("search","google-test","details"):
        search = commands.add_parser(name)
        if name == "search": search.add_argument("--provider",required=True)
        search.add_argument("--country",default="MY")
        search.add_argument("--region",default="Kuala Lumpur")
        search.add_argument("--language",default="en")
        search.add_argument("--query",action="append",help="Repeat up to 20 times; defaults to first YAML keyword")
        search.add_argument("--query-count",type=int,default=1)
        search.add_argument("--profile",choices=["ids","discovery","contacts"],default="ids")
        search.add_argument("--geo-mode",choices=["restriction","bias"],default="restriction")
        search.add_argument("--max-records",type=int,default=100)
        search.add_argument("--max-pages",type=int,default=1)
        search.add_argument("--max-requests",type=int,default=1,help="May tighten YAML per-run limit only")
        search.add_argument("--enable-once",action="store_true",help="Explicitly enable a configured disabled provider for this run")
        if name == "details": search.add_argument("--place-id",required=True)
    stats = commands.add_parser("stats")
    stats.add_argument("--provider")
    stats.add_argument("--limit",type=int,default=20)
    usage = commands.add_parser("usage")
    usage.add_argument("--provider")
    estimate = commands.add_parser("estimate",help="Inspect Google Field Mask and conservative cost without making requests")
    estimate.add_argument("--operation",choices=["search","details"],default="search")
    estimate.add_argument("--profile",choices=["ids","discovery","contacts"],default="ids")
    estimate.add_argument("--requests",type=int,default=1)
    commands.add_parser("compare")
    osm = commands.add_parser("osm-review",help="View isolated ODbL evidence; central review queue remains separate")
    osm.add_argument("--id")
    quality = commands.add_parser("osm-quality",help="Independent ODbL data-quality report (never Google content)")
    quality.add_argument("--output")
    quality.add_argument("--overwrite",action="store_true")
    return parser


def handle(args, config) -> int:
    providers = load_provider_config(args.config_dir)
    try:
        if args.source_command == "list":
            result = [{"id":id,**spec.model_dump(),"limits":providers.limits[id].model_dump(mode="json")}
                      for id,spec in providers.providers.items() if spec.enabled or not args.enabled_only]
        elif args.source_command == "policy":
            result = {"provider":args.provider,"field":args.field,"destination":args.destination,
                      "allowed":allowed(args.provider,args.field,args.destination,providers.field_policies)}
        elif args.source_command == "stats":
            if not 1 <= args.limit <= 100:
                raise ProviderError("invalid_stats_limit")
            result = source_runs(config,args.provider,args.limit)
        elif args.source_command == "usage":
            result = UsageLedger(database_path(config),initialize=False).summary(args.provider)
        elif args.source_command == "estimate":
            if not 1 <= args.requests <= 100:
                raise ProviderError("invalid_request_limit")
            mask,sku,cost = field_mask(args.operation,args.profile)
            result = {"provider":"google_places","operation":args.operation,"field_mask":mask,"sku":sku,
                      "requests_planned":args.requests,"estimated_usd":args.requests*cost/1000000,
                      "price_checked":"2026-10-09","basis":"first_paid_tier_no_free_credit_assumed",
                      "reference":"https://developers.google.com/maps/billing-and-pricing/pricing"}
        elif args.source_command == "compare":
            result = compare_sources(config,providers)
        elif args.source_command == "osm-review":
            path = Path(providers.providers["osm"].options["database"])
            result = [row for row in ODbLStore(path).review_list() if not args.id or row["id"]==args.id] if path.exists() else []
        elif args.source_command == "osm-quality":
            path = Path(providers.providers["osm"].options["database"])
            result = ODbLStore(path).quality_report() if path.exists() else {"status":"unavailable","error_code":"no_osm_dataset"}
            if args.output:
                output = Path(args.output)
                if output.exists() and not args.overwrite:
                    raise ProviderError("output_exists")
                output.parent.mkdir(parents=True,exist_ok=True)
                output.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
        else:
            provider = args.provider if args.source_command=="search" else "google_places"
            if provider not in providers.providers:
                raise ProviderError("unknown_provider")
            if not (1 <= args.query_count <= 20 and 1 <= args.max_requests <= providers.limits[provider].max_requests_per_run):
                raise ProviderError("invalid_request_limit")
            config.country(args.country)
            config.region(args.country,args.region)
            boundary, release = boundary_for(config,args.country,args.region)
            providers.limits[provider].max_requests_per_run = args.max_requests
            if provider == "overture" and release:
                providers.providers[provider].options["release"] = release
            if provider == "osm":
                tag_path = Path(args.config_dir)/"osm_tags.yaml"
                if tag_path.exists(): providers.providers[provider].options["tag_config"] = str(tag_path)
            queries = args.query or providers.keywords.get(args.language,[])[:args.query_count]
            if not queries:
                raise ProviderError("missing_language_keywords")
            request = SearchRequest(country_code=args.country,region=args.region,bbox=boundary.bbox,queries=queries,
                language=args.language,geo_mode=args.geo_mode,profile="ids" if args.source_command=="google-test" else args.profile,
                max_pages=args.max_pages,max_records=args.max_records)
            result = search_source(config,providers,provider,request,boundary=boundary,enable_once=args.enable_once,
                                   details_id=getattr(args,"place_id",None))
            if provider == "google_places":
                mask,sku,cost = field_mask("details" if args.source_command=="details" else "search",request.profile)
                result.update(field_mask=mask,sku=sku,estimated_usd_per_attempt=cost/1000000,
                              display_notice="Google Maps logo and response attributions required for any live content display; CLI emits no raw contents")
        # ASCII escaping also works in older PowerShell/GBK terminals (e.g. copyright sign).
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return 0 if not isinstance(result,dict) or result.get("status") not in {"failed","stopped","cancelled"} else 2
    except ProviderError as exc:
        print(json.dumps({"status":"stopped","error_code":exc.code}))
        return 2
    except Exception:
        print(json.dumps({"status":"failed","error_code":"configuration_or_database_error"}))
        return 2
