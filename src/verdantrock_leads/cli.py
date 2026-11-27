"""PowerShell-friendly command line interface."""
import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from alembic import command
from alembic.config import Config as AlembicConfig
from .config import load_config
from .evaluation import build_sample, evaluate_sample
from .models import Company, SourceRecord, TaskRun
from .quality import evaluate_company, quality_report
from .review import apply_action, export_reviews, import_reviews, review_detail
from .runner import run
from .scanning import load_coverage, scan_region
from .storage import make_engine


def _csv_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def main(argv: list[str] | None = None) -> int:
    # Windows redirected output may otherwise use GBK and fail on real multilingual names.
    import sys
    if hasattr(sys.stdout, 'reconfigure') and sys.stdout.encoding.lower().replace('-', '') != 'utf8':
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(prog="verdantrock-leads")
    parser.add_argument("--config-dir", default="config")
    sub = parser.add_subparsers(dest="command", required=True)
    from .multi_source.cli import add_commands, handle
    add_commands(sub)
    from .enrichment.cli import add_commands as add_enrichment_commands, handle as handle_enrichment
    add_enrichment_commands(sub)
    from .search_planning.cli import add_commands as add_global_commands, handle as handle_global
    add_global_commands(sub)
    from .b2b_sources.acra.cli import add_commands as add_acra_commands, handle as handle_acra
    add_acra_commands(sub)
    from .lead_collection.cli import add_commands as add_lead_commands, handle as handle_leads
    add_lead_commands(sub)
    sub.add_parser("init-db", help="Apply versioned SQLite migrations")
    collect = sub.add_parser("collect", help="Run a bounded Overture collection")
    collect.add_argument("--country", required=True)
    collect.add_argument("--region", required=True)
    collect.add_argument("--industry-group")
    collect.add_argument("--max-records", type=int)
    collect.add_argument("--max-scan-records", type=int)
    collect.add_argument("--max-read-mb", type=int, help="Cap decoded Arrow data volume")
    collect.add_argument("--dry-run", action="store_true")
    scan = sub.add_parser("scan", help="Resumable administrative-boundary grid scan")
    scan.add_argument("--country", required=True)
    scan.add_argument("--region", required=True)
    scan.add_argument("--grid-size", type=int)
    scan.add_argument("--max-tiles", type=int)
    scan.add_argument("--max-scan-per-tile", type=int, default=60000)
    scan.add_argument("--max-read-mb", type=int)
    scan.add_argument("--resume", action="store_true")
    scan.add_argument("--job-id", help="Resume this pinned release and boundary")
    coverage = sub.add_parser("coverage", help="Report completed and unfinished scan ranges")
    coverage.add_argument("--job-id", required=True)
    coverage.add_argument("--output")
    coverage.add_argument("--overwrite", action="store_true")
    results = sub.add_parser("results", help="Inspect recent task runs")
    results.add_argument("--run-id")
    results.add_argument("--limit", type=int, default=10)
    export = sub.add_parser("export", help="Export current leads to CSV")
    export.add_argument("--output", required=True)
    export.add_argument("--min-score", type=int, default=40)
    export.add_argument("--mode", choices=["review", "sales"], default="review")
    export.add_argument("--overwrite", action="store_true")
    quality = sub.add_parser("quality", help="Report industry and data quality separately")
    quality.add_argument("--output")
    quality.add_argument("--overwrite", action="store_true")
    sample = sub.add_parser("sample", help="Real-sample review and quality metrics")
    sample_sub = sample.add_subparsers(dest="sample_command", required=True)
    sample_build = sample_sub.add_parser("build")
    sample_build.add_argument("--audit-jsonl", default="data/diagnostics/task1_samples.jsonl")
    sample_build.add_argument("--output", default="evaluation/task2_review_sample.csv")
    sample_build.add_argument("--overwrite", action="store_true")
    sample_eval = sample_sub.add_parser("evaluate")
    sample_eval.add_argument("--input", default="evaluation/task2_review_sample.csv")
    review = sub.add_parser("review", help="Audited human review workflow")
    review_sub = review.add_subparsers(dest="review_command", required=True)
    review_list = review_sub.add_parser("list")
    review_list.add_argument("--status", default="open")
    review_list.add_argument("--limit", type=int, default=50)
    review_show = review_sub.add_parser("show")
    review_show.add_argument("--id", required=True)
    for action_name in ("decide", "verify", "note", "undo"):
        action_parser = review_sub.add_parser(action_name)
        action_parser.add_argument("--id", required=True)
        action_parser.add_argument("--actor", required=True)
        action_parser.add_argument("--reason", required=True)
        action_parser.add_argument("--evidence-url")
        action_parser.add_argument("--evidence-note")
        action_parser.add_argument("--expected-status")
        action_parser.add_argument("--operation-id")
        if action_name == "decide":
            action_parser.add_argument("--action", required=True, choices=["relevant", "irrelevant", "defer"])
        if action_name == "verify":
            action_parser.add_argument("--dimension", required=True,
                                       choices=["industry_relevance", "existence", "contact", "purchase_need"])
            action_parser.add_argument("--value", required=True, choices=["confirmed", "rejected", "unknown"])
        if action_name == "undo":
            action_parser.add_argument("--target-action-id")
    review_export = review_sub.add_parser("export")
    review_export.add_argument("--output", required=True)
    review_export.add_argument("--status")
    review_export.add_argument("--overwrite", action="store_true")
    review_import = review_sub.add_parser("import")
    review_import.add_argument("--input", required=True)
    logs = sub.add_parser("logs", help="Print error lines from a run log")
    logs.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    if args.command in {'collect','scan'}:
        print(json.dumps(dict(status='stopped',error_code='worker_execution_required',
            replacement='/v1/worker/plans/{id}/trigger',requires='approved plan, authenticated actor and original Operation ID')))
        return 2
    config = load_config(args.config_dir)
    if args.command == 'leads':
        return handle_leads(args, config)
    if args.command == 'acra':
        return handle_acra(args,config)
    if args.command == 'global':
        return handle_global(args, config)
    if args.command == 'enrich':
        return handle_enrichment(args, config)
    if args.command == "sources":
        return handle(args, config)
    if args.command == "init-db":
        from .multi_source.service import migrate
        print(json.dumps(migrate(config)))
        return 0
    if args.command == "collect":
        run_id, metrics = run(config, args.country, args.region, args.industry_group,
                              args.max_records, args.max_scan_records, args.dry_run,
                              max_read_mb=args.max_read_mb)
        print(json.dumps({"run_id": run_id, "dry_run": args.dry_run, **asdict(metrics)}, ensure_ascii=False))
        return 0
    if args.command == "scan":
        report = scan_region(config, args.country, args.region, grid_size=args.grid_size,
                             max_tiles=args.max_tiles, max_scan_per_tile=args.max_scan_per_tile,
                             max_read_mb=args.max_read_mb, resume=args.resume,
                             resume_job_id=args.job_id)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    if args.command == "coverage":
        payload = json.dumps(load_coverage(config, args.job_id), ensure_ascii=False, indent=2)
        if args.output:
            output = Path(args.output)
            if output.exists() and not args.overwrite:
                parser.error(f"File exists; pass --overwrite: {output}")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(payload, encoding="utf-8")
        print(payload)
        return 0
    if args.command == "sample":
        result = (build_sample(config, Path(args.audit_jsonl), Path(args.output), args.overwrite)
                  if args.sample_command == "build" else evaluate_sample(Path(args.input)))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "logs":
        path = Path(config.app.log_dir) / f"{args.run_id}.log"
        if not path.exists():
            parser.error(f"Log not found: {path}")
        print(path.read_text(encoding="utf-8"), end="")
        return 0
    engine = make_engine(config.app.database_url)
    if args.command == "quality":
        with Session(engine) as session:
            report = quality_report(session)
        payload = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            output = Path(args.output)
            if output.exists() and not args.overwrite:
                parser.error(f"File exists; pass --overwrite: {output}")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(payload, encoding="utf-8")
        print(payload)
        return 0
    if args.command == "review":
        from .models import ReviewItem
        if args.review_command == "list":
            with Session(engine) as session:
                query = select(ReviewItem).order_by(ReviewItem.created_at, ReviewItem.id).limit(args.limit)
                if args.status != "all":
                    query = query.where(ReviewItem.status == args.status)
                for item in session.scalars(query):
                    detail = review_detail(session, item.id)
                    print(json.dumps({"review_id": item.id, "status": item.status,
                                      "company_name": detail["company_name"] or
                                      (detail["original_evidence"].get("company_name")
                                       if isinstance(detail["original_evidence"], dict) else None),
                                      "source_record_id": item.source_record_id, "reason": item.reason},
                                     ensure_ascii=False))
            return 0
        if args.review_command == "show":
            with Session(engine) as session:
                print(json.dumps(review_detail(session, args.id), ensure_ascii=False, indent=2))
            return 0
        if args.review_command == "export":
            output = Path(args.output)
            if config.provider_field_policies is not None:
                from .multi_source.policy import require_fields
                from .models import PlaceRecord
                require_fields("overture",set(PlaceRecord.model_fields)|{"evidence"},"csv",config.provider_field_policies)
            if output.exists() and not args.overwrite:
                parser.error(f"File exists; pass --overwrite: {output}")
            with Session(engine) as session:
                count = export_reviews(session, output, _csv_cell, args.status)
            print(f"Exported {count} review items to {output}")
            return 0
        if args.review_command == "import":
            with Session(engine) as session, session.begin():
                count = import_reviews(session, Path(args.input))
            print(f"Imported {count} review actions")
            return 0
        action = (args.action if args.review_command == "decide" else
                  "verify" if args.review_command == "verify" else args.review_command)
        with Session(engine) as session, session.begin():
            event = apply_action(session, args.id, action, args.actor, args.reason,
                                 evidence_url=args.evidence_url, evidence_note=args.evidence_note,
                                 expected_status=args.expected_status,
                                 operation_id=args.operation_id,
                                 dimension=getattr(args, "dimension", None),
                                 value=getattr(args, "value", None),
                                 target_action_id=getattr(args, "target_action_id", None))
            result = {"review_id": args.id, "action_id": event.id,
                      "operation_id": event.operation_id, "status": event.new_status}
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command == "results":
        with Session(engine) as session:
            query = select(TaskRun).order_by(TaskRun.started_at.desc()).limit(args.limit)
            if args.run_id:
                query = select(TaskRun).where(TaskRun.id == args.run_id)
            rows = session.scalars(query).all()
            for row in rows:
                print(json.dumps({"run_id": row.id, "status": row.status,
                                  "source_version": row.source_version, "started_at": str(row.started_at),
                                  "ended_at": str(row.ended_at), "metrics": json.loads(row.metrics_json)},
                                 ensure_ascii=False))
        return 0
    if args.command == "export":
        output = Path(args.output)
        if output.exists() and not args.overwrite:
            parser.error(f"File exists; pass --overwrite: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
        fields = ["internal_id", "company_name", "country_code", "region", "city", "address",
                  "latitude", "longitude", "website", "phone", "email", "industry_category",
                  "original_category", "lead_priority", "match_score", "verification_status",
                  "source_provider", "source_record_id", "source_version", "source_license",
                  "discovered_at", "last_seen_at", "updated_at", "license_status",
                  "industry_match_confidence", "truth_confidence_index", "industry_review",
                  "existence_review", "contact_review", "purchase_need_review"]
        if config.provider_field_policies is not None:
            from .multi_source.policy import require_fields
            require_fields("overture",set(fields),"csv",config.provider_field_policies)
        with Session(engine) as session, output.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            rows = session.scalars(select(Company).order_by(Company.match_score.desc())).all()
            exported = 0
            for company in rows:
                quality_data = evaluate_company(session, company)
                if quality_data["industry_match_confidence"] < args.min_score:
                    continue
                if args.mode == "sales" and not quality_data["sales_export_eligible"]:
                    continue
                location = company.locations[0] if company.locations else None
                all_sources = session.scalars(select(SourceRecord).where(
                    SourceRecord.company_id == company.internal_id)).all()
                source = max(all_sources, key=lambda row: row.extracted_at) if all_sources else None
                writer.writerow({field: _csv_cell(value) for field, value in {
                    "internal_id": company.internal_id, "company_name": company.company_name,
                    "country_code": company.country_code, "region": company.region, "city": company.city,
                    "address": location.address if location else None,
                    "latitude": location.latitude if location else None,
                    "longitude": location.longitude if location else None,
                    "website": company.website, "phone": company.phone, "email": company.email,
                    "industry_category": company.industry_category, "original_category": company.original_category,
                    "lead_priority": company.lead_priority, "match_score": company.match_score,
                    "verification_status": company.verification_status,
                    "source_provider": source.source_provider if source else None,
                    "source_record_id": source.source_record_id if source else None,
                    "source_version": source.source_version if source else None,
                    "source_license": source.source_license if source else None,
                    "discovered_at": company.discovered_at, "last_seen_at": company.last_seen_at,
                    "updated_at": company.updated_at,
                    "license_status": quality_data["license_status"],
                    "industry_match_confidence": quality_data["industry_match_confidence"],
                    "truth_confidence_index": quality_data["truth_confidence_index"],
                    "industry_review": quality_data["human_review"]["industry_relevance"],
                    "existence_review": quality_data["human_review"]["existence"],
                    "contact_review": quality_data["human_review"]["contact"],
                    "purchase_need_review": quality_data["human_review"]["purchase_need"]}.items()})
                exported += 1
        print(f"Exported {exported} companies to {output} ({args.mode} mode)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
