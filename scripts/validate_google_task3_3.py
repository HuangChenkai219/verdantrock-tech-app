"""Run this newly authorised three-query Pro trial once; default is offline."""
import argparse
from decimal import Decimal
import hashlib
import json
import logging
from pathlib import Path
import sqlite3
from unittest.mock import patch

from verdantrock_leads.config import load_config
from verdantrock_leads.multi_source.config import load_provider_config
from verdantrock_leads.multi_source.google_places import GooglePlaces, field_mask
from verdantrock_leads.multi_source.google_pro_trial import CheckedProTransport, execute_batch
from verdantrock_leads.multi_source.google_validation import load_validation_plan, pinned_bbox, preflight
from verdantrock_leads.multi_source.service import search_source
from verdantrock_leads.multi_source.types import ProviderError
from verdantrock_leads.multi_source.usage import UsageLedger, timestamp
from validate_google_task3_1 import independent_snapshot

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/diagnostics"


def ro(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-authorized-batch", action="store_true")
    args = parser.parse_args()
    from verdantrock_leads.multi_source.types import ProviderError
    if args.execute_authorized_batch:raise ProviderError('worker_execution_required')
    logging.disable(logging.CRITICAL)
    config = load_config(ROOT / "config")
    database = ROOT / "data/leads.sqlite3"
    config.app.database_url = f"sqlite:///{database.as_posix()}"
    config.app.log_dir = str(ROOT / "logs")
    providers = load_provider_config(ROOT / "config")
    osm = ROOT / providers.providers["osm"].options["database"]
    plan = load_validation_plan(ROOT / "config")
    bbox = pinned_bbox(database)
    audit = preflight(plan, providers, database, osm, bbox)
    if not args.execute_authorized_batch:
        print(json.dumps({"stage":"offline_only","real_requests":0,"preflight":audit},indent=2))
        return 0 if audit["checks_passed"] else 2
    if (FOLDER / "task3_3_pro_batch_authorization.json").exists():
        raise ProviderError("run_quota")
    if not audit["checks_passed"] or providers.limits["google_places"].monthly_budget_usd != Decimal("1.00"):
        print(json.dumps({"status":"stopped","real_requests":0,"preflight":audit},indent=2))
        return 2
    before, osm_before = independent_snapshot(database), independent_snapshot(osm)
    with ro(database) as con:
        previous_ids = dict(con.execute("SELECT source_record_id,first_seen_at FROM provider_identifiers WHERE provider='google_places'"))
        historical_rows = {table:set(con.execute("SELECT * FROM " + table + " WHERE provider='google_places'").fetchall())
                           for table in ("provider_runs","provider_usage")}
    protected = [ROOT / ".env", ROOT / "config/providers.yaml", ROOT / "config/provider_limits.yaml",
                 ROOT / "config/provider_field_policies.yaml", ROOT / "config/google_validation.yaml"]
    protected += list(FOLDER.glob("*authorization*.json")) + list(FOLDER.glob("*real*json")) + list(FOLDER.glob("*claimed*json"))
    digests = {p:hashlib.sha256(p.read_bytes()).digest() for p in protected}
    mask, sku, cost = field_mask("search", "pro_validation")
    usage_before = UsageLedger(database, initialize=False).summary("google_places")

    def check(index):
        limits = providers.limits["google_places"]
        now = timestamp()
        with ro(database) as con:
            spent = con.execute("SELECT coalesce(sum(cost_microusd),0) FROM provider_usage WHERE provider='google_places' AND substr(created_at,1,7)=?",(now[:7],)).fetchone()[0]
            daily = con.execute("SELECT count(*) FROM provider_usage WHERE provider='google_places' AND substr(created_at,1,10)=?",(now[:10],)).fetchone()[0]
            attempts = con.execute("SELECT count(*) FROM provider_usage WHERE provider='google_places'").fetchone()[0]
        allowed = (attempts - usage_before["requests"] == index and daily < limits.max_requests_per_day
            and Decimal(spent + cost) <= limits.monthly_budget_usd * 1000000
            and cost == 32000 and all(hashlib.sha256(p.read_bytes()).digest()==v for p,v in digests.items()))
        return {"checked_at":now,"allowed":allowed,"cost_microusd":cost,
            "monthly_budget_usd":str(limits.monthly_budget_usd),
            "monthly_remaining_usd":str(limits.monthly_budget_usd - Decimal(spent)/1000000),
            "daily_remaining_requests":max(0,limits.max_requests_per_day-daily),
            "error_code":None if allowed else ("daily_quota" if daily>=limits.max_requests_per_day else "monthly_budget")}

    def run(request, authorization):
        task_id = authorization["diagnostic_task_id"]
        backup = ROOT / "data/backups" / f"task3_3_pro_before_{task_id}.sqlite3"
        backup.parent.mkdir(parents=True,exist_ok=True)
        with ro(database) as source, sqlite3.connect(backup) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ProviderError("backup_integrity_failed")
        local = providers.model_copy(deep=True)
        local.limits["google_places"].max_requests_per_run = 1
        local.limits["google_places"].retries = 0
        observed = {"http_status":None,"response_structure_valid":False,"returned_id_count":None,
                    "unique_id_count":None,"has_next_page":None,"page_size_reached":None,"first_page_only":True}
        def factory(settings, provider, transport):
            if provider != "google_places":
                raise ProviderError("unknown_provider")
            return GooglePlaces(CheckedProTransport(transport,request,observed),settings.providers[provider].options)
        with patch("verdantrock_leads.multi_source.service.create_adapter",factory):
            result = search_source(config,local,"google_places",request,enable_once=True)
        return {**result,**observed,"backup":str(backup)}

    result = execute_batch(plan,bbox,FOLDER,check,run)
    with ro(database) as con:
        current_ids = dict(con.execute("SELECT source_record_id,first_seen_at FROM provider_identifiers WHERE provider='google_places'"))
        history_retained = {table:rows.issubset(set(con.execute("SELECT * FROM " + table + " WHERE provider='google_places'").fetchall()))
                            for table,rows in historical_rows.items()}
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    with ro(osm) as con:
        osm_integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    preservation = {"batch_id":result["batch_id"],"independent_business_data_unchanged":before==independent_snapshot(database),
        "osm_data_unchanged":osm_before==independent_snapshot(osm),"database_integrity":integrity,"osm_integrity":osm_integrity,
        "historical_google_runs_and_usage_retained":history_retained,
        "historical_google_ids_and_first_seen_retained":all(current_ids.get(k)==v for k,v in previous_ids.items()),
        "previous_id_count":len(previous_ids),"current_id_count":len(current_ids),"new_unique_ids":len(set(current_ids)-set(previous_ids)),
        "key_configs_and_historical_authorizations_unchanged":all(hashlib.sha256(p.read_bytes()).digest()==v for p,v in digests.items()),
        "usage_before":usage_before,"usage_after":UsageLedger(database,initialize=False).summary("google_places")}
    with (FOLDER / "task3_3_pro_preservation.json").open("x",encoding="utf-8") as handle:
        json.dump(preservation,handle,indent=2)
    print(json.dumps({"batch":result,"preservation":preservation},indent=2))
    safe = (preservation["independent_business_data_unchanged"] and preservation["osm_data_unchanged"]
        and preservation["historical_google_ids_and_first_seen_retained"] and integrity==osm_integrity=="ok")
    return 0 if result["all_requests_passed"] and safe else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print(json.dumps({"status":"stopped","error_code":"local_pro_trial_error",
                          "retry_forbidden":(FOLDER/'task3_3_pro_batch_authorization.json').exists()}))
        raise SystemExit(2) from None
