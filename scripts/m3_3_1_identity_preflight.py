"""Read-only company/environment checklist. Does not read Secret values or HTTP."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def preflight():
    from verdantrock_leads.management.wecom_trial import environment_readiness
    from verdantrock_leads.lead_collection.trial_preparation import database_snapshot
    result=environment_readiness()
    result['official_protocol_evidence']='docs/identity/wecom-protocol-2026-10-16.json'
    result['databases']={n:database_snapshot(ROOT/'data'/n) for n in
        ('leads.sqlite3','osm_leads.sqlite3','acra_tasks.sqlite3')}
    result['databases_modified']=False
    return result


if __name__=='__main__':
    try:print(json.dumps(preflight(),indent=2))
    except Exception:
        print(json.dumps(dict(error_code='identity_preflight_failed',real_http_requests=0)))
        raise SystemExit(2)
