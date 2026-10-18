"""Offline metadata-only preparation. Never reads Secret values or sends HTTP."""
import json,os,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def preflight():
    from verdantrock_leads.management.wecom import WecomSettings
    from verdantrock_leads.b2b_sources.acra.network_environment import network_permission
    variables=dict(corp_id='VERDANTROCK_WECOM_CORP_ID',agent_id='VERDANTROCK_WECOM_AGENT_ID',
        redirect_uri='VERDANTROCK_WECOM_REDIRECT_URI')
    missing=[v for v in variables.values() if not os.environ.get(v)]
    valid=False
    if not missing:
        try:WecomSettings(**{k:os.environ[v] for k,v in variables.items()});valid=True
        except Exception:pass
    evidence=json.loads((ROOT/'docs/identity/wecom-protocol-2026-10-16.json').read_text(encoding='utf-8'))
    return dict(stage='offline_only',official_public_documents=len(evidence['documents']),
        config_valid=valid,missing_configuration_names=missing,
        secret_variable_present='VERDANTROCK_WECOM_APP_SECRET' in os.environ,
        secret_value_read=False,network_permission=network_permission(),actual_http_requests=0,
        production_identity_enabled=False,live_execution_ready=False,
        blockers=['company_app_and_domain_review','trusted_https_runtime','server_secret_custody',
            'separate_live_login_authorization','trusted_live_api_composition','real_member_and_revocation_acceptance'])


if __name__=='__main__':
    try:print(json.dumps(preflight(),indent=2))
    except Exception:
        print(json.dumps(dict(error_code='identity_preflight_failed',actual_http_requests=0)))
        raise SystemExit(2)
