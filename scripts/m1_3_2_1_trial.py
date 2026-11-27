"""One release-catalog GET; default offline preflight; no business Prepare."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

from m1_3_2_finalize_authorization import private_input, protect_windows_directory, git_ignored, read_json
from verdantrock_leads.b2b_sources.acra.network_environment import network_permission
from verdantrock_leads.multi_source.overture_controlled import TrialError
from verdantrock_leads.multi_source.overture_controlled.budget import ROOT
from verdantrock_leads.multi_source.overture_controlled.metadata import MetadataCampaign
from verdantrock_leads.multi_source.overture_controlled import release_discovery as trial

AUTH_DIR = ROOT/'data/diagnostics/m1_3_2_1_authorization'
RUN_DIR = ROOT/'data/diagnostics/m1_3_2_1_live_approved'


def authorize():
    """Future explicitly approved human completion; not run in this task."""
    if not sys.stdin.isatty() or network_permission() == 'prohibited':
        raise TrialError('network_prohibited')
    snapshot = trial.preflight()
    if snapshot['investigation_registered'] or AUTH_DIR.exists():
        raise TrialError('campaign_exists')
    if (snapshot['parent_status'] != 'waiting_metadata_admission' or snapshot['snapshot_available'] == 0 or
        any(x['integrity'] != 'ok' or x['foreign_key_errors'] for x in snapshot['databases'].values())):
        raise TrialError('source_not_ready')
    actor = private_input('Actual authorized operator (hidden): ').strip()
    basis = input('SELF or explicitly authorized DELEGATED: ').strip()
    delegation = private_input('Explicit delegation reference (hidden): ').strip() if basis == 'DELEGATED' else None
    reference = private_input('Explicit approval for ONE exact release GET (hidden): ').strip()
    review = private_input('Approved limited catalog-use and license review reference (hidden): ').strip()
    network = private_input('Independent Windows outbound HTTPS permission reference (hidden): ').strip()
    if not actor or not reference or not review or not network or basis not in {'SELF', 'DELEGATED'} or basis == 'DELEGATED' and not delegation:
        raise TrialError('approval_required')
    if input('Only if fees confirmed zero: type ZERO-COST: ').strip() != 'ZERO-COST':
        raise TrialError('approval_required')
    with sqlite3.connect((ROOT/'data/leads.sqlite3').as_uri()+'?mode=ro', uri=True) as con:
        parent = json.loads(con.execute('SELECT parameters_json FROM provider_runs WHERE id=?', (MetadataCampaign.campaign_id,)).fetchone()[0])
    expiry = parent['approval']['expires_at']
    print('Exact URL:', trial.URL)
    print('Unextended parent deadline:', expiry)
    if input('Approve this one request and unextended deadline: CONFIRM-RELEASE-GET: ').strip() != 'CONFIRM-RELEASE-GET':
        raise TrialError('approval_required')
    now = datetime.now(timezone.utc)
    approval = trial.ReleaseApproval(authorization_id='m1_3_2_1_'+str(uuid4()), actor=actor,
        reference=reference, approved_at=now, expires_at=datetime.fromisoformat(expiry),
        scope_hash=snapshot['scope_hash'], parent_authorization_id=snapshot['parent_authorization_id'],
        parent_execution_id=snapshot['parent_execution_id'], daily_http_limit=24,
        approve_daily_http_limit_override=True, allow_canonical_audit_writes=True,
        approve_http_entity_body_metric=True, confirm_live_network=True,
        network_permission_reference=network, technical_use_approved=True,
        technical_review_reference=review, cost_confirmed_zero=True, synthetic=False)
    trial.ReleaseCampaign.check_approval(approval)
    if not git_ignored(ROOT, AUTH_DIR/'approval.json'):
        raise TrialError('configuration_error')
    AUTH_DIR.mkdir(); protect_windows_directory(AUTH_DIR)
    with (AUTH_DIR/'operator_receipt.json').open('x', encoding='utf-8') as stream:
        json.dump(dict(authorization_id=approval.authorization_id, actual_confirmation_time=now.isoformat(),
            identity_basis=basis, delegation_reference=delegation, actor=actor, approval_reference=reference,
            technical_review_reference=review, network_permission_reference=network,
            actual_http_requests=0, metadata_only=True), stream, ensure_ascii=False, indent=2)
    with (AUTH_DIR/'approval.json').open('x', encoding='utf-8') as stream:
        stream.write(approval.model_dump_json(indent=2))
    return dict(status='authorization_file_created_not_registered', authorization_id=approval.authorization_id,
        scope_hash=approval.scope_hash, actual_http_requests=0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='stage', required=True)
    sub.add_parser('preflight'); sub.add_parser('authorize')
    prep = sub.add_parser('prepare'); prep.add_argument('--confirm-new-investigation', action='store_true')
    run = sub.add_parser('execute'); run.add_argument('--network-confirmed', action='store_true')
    sub.add_parser('verify')
    export = sub.add_parser('export'); export.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    from verdantrock_leads.multi_source.types import ProviderError
    if args.stage == 'execute':raise ProviderError('worker_execution_required')
    try:
        if args.stage == 'preflight':
            result = trial.preflight()
        elif args.stage == 'authorize':
            result = authorize()
        elif args.stage == 'prepare':
            if not args.confirm_new_investigation:
                raise TrialError('approval_required')
            approval = trial.ReleaseApproval.model_validate(read_json(AUTH_DIR/'approval.json'))
            if approval.synthetic: raise TrialError('approval_required')
            trial.prepare(RUN_DIR, approval, protect_directory=protect_windows_directory)
            result = trial.public_summary(trial.verify(trial.ReleaseCampaign(ROOT/'data/leads.sqlite3')))
        else:
            campaign = trial.ReleaseCampaign(ROOT/'data/leads.sqlite3')
            if campaign.approval.synthetic: raise TrialError('approval_required')
            result = trial.public_summary(trial.execute(campaign, network_confirmed=args.network_confirmed)
                if args.stage == 'execute' else trial.verify(campaign))
            if args.stage == 'export':
                path = args.output.resolve()
                if not path.is_relative_to((ROOT/'data/diagnostics').resolve()) or not git_ignored(ROOT, path):
                    raise TrialError('configuration_error')
                with path.open('x', encoding='utf-8') as stream: json.dump(result, stream, indent=2)
        print(json.dumps(result, ensure_ascii=True, indent=2)); return 0
    except (KeyboardInterrupt, EOFError):
        print(json.dumps(dict(error_code='operator_cancelled', automatic_retry=False))); return 2
    except TrialError as error:
        print(json.dumps(dict(error_code=error.code, automatic_retry=False))); return 2
    except Exception:
        print(json.dumps(dict(error_code='configuration_error', automatic_retry=False))); return 2


if __name__ == '__main__':
    raise SystemExit(main())
