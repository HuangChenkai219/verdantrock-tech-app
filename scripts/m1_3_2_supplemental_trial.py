"""SupplementalDiscovery CLI: offline by default, never the business Execute."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from uuid import uuid4

from m1_3_2_finalize_authorization import private_input, protect_windows_directory, git_ignored, read_json
from verdantrock_leads.b2b_sources.acra.network_environment import network_permission
from verdantrock_leads.multi_source.overture_controlled import TrialError
from verdantrock_leads.multi_source.overture_controlled.budget import ROOT
from verdantrock_leads.multi_source.overture_controlled.supplemental import (
    SupplementalApproval, SupplementalCampaign, preflight, register, execute, verify, public_summary,
)

AUTH_DIR = ROOT/'data/diagnostics/m1_3_2_supplemental_authorization'
RUN_DIR = ROOT/'data/diagnostics/m1_3_2_supplemental_live_approved'


def authorize():
    """Future human-only offline signing. Not invoked in current development task."""
    if not sys.stdin.isatty() or network_permission() == 'prohibited':
        raise TrialError('network_prohibited')
    snapshot = preflight()
    if snapshot['investigation_registered'] or AUTH_DIR.exists():
        raise TrialError('campaign_exists')
    if snapshot['parent_status'] != 'waiting_metadata_admission' or snapshot['snapshot_available'] == 0:
        raise TrialError('phase_conflict')
    actor = private_input('Actual authorized operator (hidden): ').strip()
    basis = input('User themself SELF, or explicitly authorized DELEGATED: ').strip()
    delegation = private_input('Explicit delegation reference (hidden): ').strip() if basis == 'DELEGATED' else None
    reference = private_input('Reference to approval of THREE fixed supplemental GETs (hidden): ').strip()
    network = private_input('Permission reference for this independent Windows HTTPS environment (hidden): ').strip()
    if not actor or not reference or not network or basis not in {'SELF', 'DELEGATED'} or basis == 'DELEGATED' and not delegation:
        raise TrialError('approval_required')
    # Read only the expiry, not the original operator's private identity.
    import sqlite3
    from verdantrock_leads.multi_source.overture_controlled.metadata import MetadataCampaign
    with sqlite3.connect((ROOT/'data/leads.sqlite3').as_uri()+'?mode=ro', uri=True) as con:
        parent = json.loads(con.execute('SELECT parameters_json FROM provider_runs WHERE id=?', (MetadataCampaign.campaign_id,)).fetchone()[0])
    expiry = parent['approval']['expires_at']
    print('Fixed parent expiry:', expiry)
    if input('Accept same-or-earlier expiry and this metadata-only scope: type CONFIRM-SUPPLEMENTAL: ').strip() != 'CONFIRM-SUPPLEMENTAL':
        raise TrialError('approval_required')
    now = datetime.now(timezone.utc)
    approval = SupplementalApproval(authorization_id='m1_3_2_supplemental_'+str(uuid4()),
        actor=actor, reference=reference, approved_at=now, expires_at=datetime.fromisoformat(expiry),
        scope_hash=snapshot['scope_hash'], parent_authorization_id=snapshot['parent_authorization_id'],
        parent_execution_id=snapshot['parent_execution_id'], allow_canonical_audit_writes=True,
        approve_http_entity_body_metric=True, daily_http_limit=24, approve_daily_http_limit_override=True,
        confirm_live_network=True, network_permission_reference=network, synthetic=False)
    SupplementalCampaign.check_approval(approval)
    if not git_ignored(ROOT, AUTH_DIR/'approval.json'):
        raise TrialError('configuration_error')
    AUTH_DIR.mkdir()
    protect_windows_directory(AUTH_DIR)
    with (AUTH_DIR/'operator_receipt.json').open('x', encoding='utf-8') as stream:
        json.dump(dict(authorization_id=approval.authorization_id, recorded_at=now.isoformat(),
            identity_basis=basis, delegation_reference=delegation, actor=actor,
            approval_reference=reference, network_reference=network,
            original_authorization_id=approval.parent_authorization_id,
            metadata_only=True, actual_http_requests=0), stream, ensure_ascii=False, indent=2)
    with (AUTH_DIR/'approval.json').open('x', encoding='utf-8') as stream:
        stream.write(approval.model_dump_json(indent=2))
    return dict(status='local_authorization_file_created_not_registered', actual_http_requests=0,
                authorization_id=approval.authorization_id, scope_hash=approval.scope_hash)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='stage', required=True)
    sub.add_parser('preflight')
    sub.add_parser('authorize')
    reg = sub.add_parser('register'); reg.add_argument('--confirm-new-investigation', action='store_true')
    run = sub.add_parser('execute'); run.add_argument('--network-confirmed', action='store_true')
    sub.add_parser('verify')
    export = sub.add_parser('export'); export.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    from verdantrock_leads.multi_source.types import ProviderError
    if args.stage == 'execute':raise ProviderError('worker_execution_required')
    try:
        if args.stage == 'preflight':
            result = preflight()
        elif args.stage == 'authorize':
            result = authorize()
        elif args.stage == 'register':
            if not args.confirm_new_investigation:
                raise TrialError('approval_required')
            approval = SupplementalApproval.model_validate(read_json(AUTH_DIR/'approval.json'))
            if approval.synthetic:
                raise TrialError('approval_required')
            register(RUN_DIR, approval, protect_directory=protect_windows_directory)
            result = public_summary(verify(SupplementalCampaign(ROOT/'data/leads.sqlite3')))
        else:
            campaign = SupplementalCampaign(ROOT/'data/leads.sqlite3')
            if campaign.approval.synthetic:
                raise TrialError('approval_required')
            result = public_summary(execute(campaign, network_confirmed=args.network_confirmed)
                                    if args.stage == 'execute' else verify(campaign))
            if args.stage == 'export':
                output = args.output.resolve()
                if not output.is_relative_to((ROOT/'data/diagnostics').resolve()) or not git_ignored(ROOT, output):
                    raise TrialError('configuration_error')
                with output.open('x', encoding='utf-8') as stream:
                    json.dump(result, stream, indent=2)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return 0
    except (KeyboardInterrupt, EOFError):
        print(json.dumps(dict(error_code='operator_cancelled', automatic_retry=False)))
        return 2
    except TrialError as error:
        print(json.dumps(dict(error_code=error.code, automatic_retry=False)))
        return 2
    except Exception:
        print(json.dumps(dict(error_code='configuration_error', automatic_retry=False)))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
