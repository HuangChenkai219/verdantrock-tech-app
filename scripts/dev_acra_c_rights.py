"""One native Owner review for local ACRA C rights. No execution authority."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import d4_workspaces as workspaces
from dev_acra_c_review import actual_stores, inspect, read_db, rights_status
from dev_acra_c_environment import assess_region
from dev_local_owner import DevLocalOwner
from verdantrock_leads.api.auth import ApiError, Principal
from verdantrock_leads.b2b_sources.acra.content_screening import POLICY_REVISION
from verdantrock_leads.b2b_sources.acra.filtered_transport import DATASET_ID, download_body
from verdantrock_leads.b2b_sources.acra.rights_revisions import EVIDENCE, RetentionTerms, ReviewTerms, RightsError, RightsRegistry
from verdantrock_leads.worker.acra_pilot import LIMITS, LIVE_ACRA_C_ENABLED
from verdantrock_leads.worker.acra_quota import AcraCQuota, INTERVAL_SECONDS, WINDOWS
from windows_dev import check_artifact, local_workspace, validate_local


def review_preview(binding, terms=None):
    return dict(state='pending_owner', reviewed=False, execution_authorized=False, dataset_id=DATASET_ID,
        country='SG', shard='C', **download_body(live_company_only=True), binding=binding,
        licence_version='Singapore Open Data Licence 1.0', evidence=EVIDENCE,
        purposes=['internal_research','lead_discovery','human_review'], screening_policy=POLICY_REVISION,
        terms=terms.model_dump(mode='json') if terms else None, proposed_review_days=90,
        proposed_retention=RetentionTerms().model_dump(),
        attribution='ACRA / data.gov.sg, dataset name, acquisition date, current licence link',
        content_backup='disabled', cloud_sync=False, remote_processing=False,
        official_inquiry_sent=False, live_acra_enabled=LIVE_ACRA_C_ENABLED, scheduler=False,
        master_data=False, crm=False, export=False)


def native_confirm(preview, revision_id=None, *, dialog):
    if revision_id:
        message=f'撤销 ACRA C 数据使用权修订 {revision_id}？\n撤销后内容访问立即受阻，保留原审计及独立清理流程。'
    else:
        if not preview['terms']:
            return False
        terms=preview['terms']
        message=(f"来源：ACRA / data.gov.sg · C 分片 · {preview['licence_version']}\n"
                 f"Dataset {DATASET_ID} · Primary SSIC 23951 · Local Company · Live Company\n\n"
                 '固定字段：'+'、'.join(preview['columnNames'])+'\n\n'
                 '用途：公司内部商业线索发现、人工复核和内部研究。显示 ACRA、数据集、取得日期及许可。\n'
                 f"物理处理与存储国家：{terms['processing_country']}。仅此 DEV_LOCAL 本机，未配置内容备份、云同步或外部处理。\n"
                 '建议上限受更早期限约束：原 Metadata 30 日、投影原 CSV 72 小时、候选和复核理由 30 日、最小对账审计 365 日。\n'
                 '审阅有效期最多 90 日。来源或用途变化可立即追加撤销。\n'
                 f'筛查 {POLICY_REVISION}：先校验固定字段、个人识别信息及描述异常，明确越界和存疑的整批不得留存。\n'
                 '审批仅绑定已验证的候选和协议库。CRM、导出、对外分发和真实执行保持关闭。\n\n'
                 '是否确认以上事实，并批准这一版数据使用权？')
    return dialog(None,message,'ACRA C · 数据使用权',0x124)==6


def require_local_target(binding):
    assessment = assess_region()
    if (assessment['workspace_id'] != binding['workspace_id'] or assessment['drive_type'] != 'fixed'
            or assessment['sync_root_overlaps']):
        raise RightsError('acra_review_local_storage_unverified')


def pilot_preflight(directory, stores):
    registry = stores['rights_registry']
    rights = rights_status(directory, registry)
    quota = AcraCQuota()
    now = datetime.now(timezone.utc)
    with read_db(directory/'worker.sqlite3') as connection:
        count, reset = quota.day_usage(connection, now)
    blockers = ['live_transport_disabled','new_directed_execution_authorization_required']
    if not rights['current_revision']:
        blockers.append('current_rights_and_retention_pending_owner_review')
    if quota.daily_attempts-count < 6:
        blockers.append('internal_utc_budget_insufficient_for_worst_case')
    return dict(status='BLOCKED',checked_at=now.isoformat(),read_only=True,scope=review_preview(registry.binding),
                session_verified=True,rights=rights,budget=LIMITS,request_spacing_seconds=INTERVAL_SECONDS,
                local_rolling_windows=WINDOWS,local_utc_day=dict(reserved_attempts=count,
                    maximum=quota.daily_attempts,remaining=max(0,quota.daily_attempts-count),reset_at=reset.isoformat()),
                source_cross_endpoint_and_utc_daily_quota='UNKNOWN',
                sidecars={key:inspect(stores[key]) for key in ('candidate','protocol')},blockers=blockers,
                safe_start='WORKER_DISABLED',scheduler=False,external_requests=0,execution_authorization_issued=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--preflight',action='store_true')
    action.add_argument('--approve',action='store_true')
    action.add_argument('--revoke',type=UUID,metavar='REVISION_ID')
    parser.add_argument('--country',help='Actual physical processing and local storage country (ISO alpha-2)')
    parser.add_argument('--attest-local-only',action='store_true',help='No cloud sync, content backups or external processing')
    parser.add_argument('--desktop-parent',type=int,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.approve and not (args.country and args.attest_local_only):
        parser.error('approval requires actual --country and --attest-local-only')
    try:
        check_artifact()
        directory=local_workspace(create=False)
        if args.desktop_parent is not None and (args.desktop_parent<=0 or
                Path(os.environ.get('VERDANTROCK_D13_CONFIG','')) != directory/'desktop-connection.json'):
            raise RightsError('acra_rights_desktop_workspace_mismatch')
        connection=validate_local(directory)
        stores=actual_stores(directory,connection)
        if stores is None or LIVE_ACRA_C_ENABLED:
            raise RightsError('acra_review_workspace_mismatch')
        registry=stores['rights_registry']
        terms=ReviewTerms(processing_country=args.country,storage_country=args.country,
                          local_only_attested=args.attest_local_only) if args.country else None
        preview=review_preview(registry.binding,terms)
        if args.preflight:
            print(json.dumps(pilot_preflight(directory,stores),ensure_ascii=False,indent=2))
            return 0
        if not args.approve and not args.revoke:
            print(json.dumps(preview,ensure_ascii=False,indent=2))
            return 0
        from ctypes import c_void_p, windll

        # A modal opened by this local process is the only approving entry point.
        with workspaces.file_lock(directory/'acra-c-pilot-readiness.lock'):
            if args.approve:
                require_local_target(registry.binding)
            def dialog(_window,message,title,flags):
                return windll.user32.MessageBoxW(c_void_p(args.desktop_parent),message,title,flags)
            if not native_confirm(preview,str(args.revoke) if args.revoke else None,dialog=dialog):
                return 0
            current=validate_local(directory)
            refreshed=actual_stores(directory,current)['rights_registry']
            if refreshed.binding!=registry.binding:
                raise RightsError('acra_rights_target_mismatch')
            owner=DevLocalOwner(directory)
            employee=owner.require_existing(current)
            actor=Principal(employee_id=employee['id'],role='admin',countries=employee['value']['countries'])

            def verify(con):
                found=owner._current(con)
                return found if owner._reusable(con,found,current,datetime.now(timezone.utc)) else None

            # Back up Management consistently before the optional guard migration.
            if args.approve:
                require_local_target(registry.binding)
                owner._backup()
            registry=RightsRegistry(owner.service,registry.binding)
            key=str(uuid4())
            result=(registry.revoke(actor,key,str(args.revoke),verify_owner=verify) if args.revoke
                    else registry.approve(actor,key,terms,verify_owner=verify))
            print(json.dumps(result,ensure_ascii=False,indent=2))
            return 0
    except (ApiError,ValueError,OSError,workspaces.WorkspaceError) as error:
        parser.exit(2,f'ACRA C rights operation stopped: {getattr(error,"code",str(error))}\n')


if __name__=='__main__':
    raise SystemExit(main())
