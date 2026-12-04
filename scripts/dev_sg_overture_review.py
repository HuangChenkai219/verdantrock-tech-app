"""Owner-attended Singapore Places ranges through the existing native host."""

from datetime import datetime, timedelta, timezone
import json

from pydantic import Field

import d4_workspaces as workspaces
from dev_acra_c_readiness import safe_listener
from dev_acra_c_rights import require_local_target
from dev_local_owner import DevLocalOwner
from windows_dev import ROOT, get_local_api, validate_local
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.models import SafeModel
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.lead_collection.overture_bridge import OvertureMapPermission, REGIONAL_PROFILE, REGIONAL_RELEASE
from verdantrock_leads.lead_collection.service import LeadCollectionService
from verdantrock_leads.lead_collection.sg_overture import PlacesLimits, RegionalPlacesRangeScope, singapore_boundary
from verdantrock_leads.worker.collection_live import _verified_decision
from verdantrock_leads.worker.contracts import OvertureRangeLimits, WorkerError
from verdantrock_leads.worker.overture_range import (
    DECISION_ACTION, DECISION_KIND, PREFIX, NativeRangeApproval, RangeDecision, stage_range_review,
)
from verdantrock_leads.worker.runtime import Worker
from verdantrock_leads.worker.service import WorkerService


MAX_REQUESTS = 24
MIB = 1024**2
MAX_BYTES = 32*MIB
MAX_RANGE = 8*MIB
MAX_PLACES = 100


class PublishedAsset(SafeModel):
    url: str
    release: str
    size: int = Field(ge=12,le=2**40)


# Official 2026-11-18.0 STAC `places` fragment 00012 intersects Singapore.
# The asset identifier is not its ETag. The approved metered HEAD below locks it.
SINGAPORE_ASSET = PublishedAsset(release=REGIONAL_RELEASE,size=732_082_173,
    url='https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/release/2026-11-18.0/'
        'theme=places/type=place/part-00012-70fa83f2-eb35-577f-aac3-b8fa98a46297-c000.zstd.parquet')


def _scope(asset, observed_at):
    return RegionalPlacesRangeScope(release=asset.release,official_url=asset.url,expected_size=asset.size,
        region_bbox=singapore_boundary(ROOT/'config').bounds,
        source_authorization_reference='overture-sg-local-'+asset.release.replace('.', '-'),
        received_at=observed_at,synthetic=False)


def _permission(scope, actor):
    approved = scope.received_at
    return OvertureMapPermission(source_version=scope.release,regional_profile=REGIONAL_PROFILE,
        map_api='permitted',map_display='permitted',geometry='permitted',association='permitted',
        grant=dict(provider_id='overture',product_id='places',dataset_id=scope.release,
            contract_reference=scope.source_authorization_reference,license_url='https://cdla.dev/permissive-2-0/',
            countries=['SG'],identity_kinds=['place'],fields=['company_name','address','industry_category'],
            commercial_internal='permitted',b2b_prospecting='permitted',retention='permitted',
            crm_storage='denied',csv_export='denied',reviewer=actor,reviewed_at=approved,
            retention_note='Internal isolated Places projection, CN local only, no remote backups',
            expires_at=approved+timedelta(days=30)))


def current_permission(owner, connection):
    """Read active map-display rights on every business projection and after restart."""
    now = datetime.now(timezone.utc)
    with owner.service.connect() as con:
        employee = owner._current(con)
        if not owner._reusable(con,employee,connection,now):
            return None
        row = con.execute('SELECT natural_key FROM objects WHERE kind=? ORDER BY rowid DESC LIMIT 1',
                          (DECISION_KIND,)).fetchone()
        if row is None:
            return None
        try:
            value,actor = _verified_decision(con,owner.service,DECISION_KIND,row[0],DECISION_ACTION)
            permission = OvertureMapPermission.model_validate(value['permission'])
            decision = RangeDecision.model_validate(value['execution'])
        except (WorkerError,KeyError,ValueError):
            return None
        if (actor!=employee['id'] or actor!=str(decision.owner_id) or actor!=permission.grant.reviewer
                or permission.regional_profile!=REGIONAL_PROFILE or decision.scope.synthetic or permission.synthetic
                or decision.target!=owner.directory/'leads.sqlite3'
                or fingerprint(value['permission'])!=decision.permission_sha256
                or permission.grant.expires_at is None or not permission.grant.reviewed_at<=now<permission.grant.expires_at):
            return None
        return permission


def _result(worker, execution):
    try:
        run = worker.run(execution)
    except WorkerError as error:
        if error.code!='not_found':raise
        return {'state':'authorized_not_started','requests':0}
    with worker.store.connect() as con:
        row = con.execute('SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key=?',
                          (execution,'places-transfer-metrics')).fetchone()
        requests = con.execute('SELECT count(*) FROM provider_usage WHERE run_id=?',(execution,)).fetchone()[0]
        entity_bytes = sum(json.loads(value[0])['received'] for value in con.execute(
            'SELECT checkpoint_json FROM worker_steps WHERE run_id=? AND step_key LIKE ?',
            (execution,'places-receive:%')))
    result = json.loads(row[0]) if row else {}
    return dict(state=run['status'],error=run.get('error_code') if run['status']!='completed' else None,
        requests=requests,records=result.get('processed_records'),new=result.get('outcomes',{}).get('new'),
        entity_bytes=entity_bytes,elapsed_seconds=result.get('elapsed_seconds'))


def native_review(directory, connection, action, operation, dialog, binding):
    require_local_target(binding)
    owner = DevLocalOwner(directory)
    employee = owner.require_existing(connection)
    worker = WorkerService(directory/'worker.sqlite3')
    asset = SINGAPORE_ASSET
    listener = safe_listener(connection['port'])
    if (listener[2]!='DEV_LOCAL_NORMAL' or
            get_local_api(connection['port'],'/v1/health')['data'].get('startup_profile')!=listener[2]):
        return dict(state='normal_mode_required')
    with worker.store.connect() as con:
        prior = con.execute('''SELECT id,status,external_pending FROM worker_runs
            WHERE substr(authorization_id,1,?)=? ORDER BY created_at DESC LIMIT 1''',(len(PREFIX),PREFIX)).fetchone()
    if prior and (prior['external_pending'] or prior['status'] in {'queued','running','needs_reconciliation','completed'}):
        return _result(worker,prior['id'])
    if action=='status':
        _permission(_scope(asset, datetime.now(timezone.utc)), employee['id'])
        return dict(state='ready',release=asset.release,published_bytes=asset.size,**{
            'last':_result(worker,prior['id']) if prior else None})
    operation_id = str(operation)
    execution = stable_id(PREFIX,worker.authority_id,operation_id,'execution')
    principal = Principal(employee_id=employee['id'],role='admin',countries=employee['value']['countries'])
    with workspaces.file_lock(directory/'sg-overture-review.lock'):
        with owner.service.connect() as con:
            if con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',(DECISION_KIND,operation_id)).fetchone():
                _verified_decision(con,owner.service,DECISION_KIND,operation_id,DECISION_ACTION)
                return _result(worker,execution)
        existing_permission = current_permission(owner,connection)
        rights = ('沿用有效的中国本机隔离展示及人工关联权利。' if existing_permission else
                  '本次建立中国本机隔离展示及人工关联权利，候选内容最多保留 30 日。')
        details = (f'版本 {asset.release}，发布文件全长 {asset.size:,} 字节。先用 1 次 HEAD 核验长度、Range 和 ETag，'
            '再读取受控分段。\n'
            '新加坡目标行业场所。必要的 Parquet 结构页和交界行组可能含境外记录或结构统计，'
            '只允许流经进程内存。按国界裁剪，发现未授权字段统计即停止。'
            '保存的地点仅包含获准名称、经营地址、行业、坐标和署名。\n'
            f'仅允许已核验的 CDLA 来源。{rights}'
            '本次不批准正式线索字段复制、CRM 写入或导出。\n'
            f'单次最多 {MAX_REQUESTS} 次请求、{MAX_BYTES//MIB} MiB，最多 {MAX_PLACES} 个场所，零费用，无自动重试。')
        if dialog(None,details,'Overture · 新加坡 Places 分段采集',0x124)!=6:
            return dict(state='cancelled')
        current = validate_local(directory)
        if (current!=connection or owner.require_existing(current)['id']!=employee['id']
                or safe_listener(current['port'])!=listener or current_permission(owner,current)!=existing_permission):
            raise WorkerError('authorization_scope')
        now = datetime.now(timezone.utc)
        scope = _scope(asset,now)
        permission = existing_permission or _permission(scope,employee['id'])
        decision = RangeDecision(operation_id=operation,owner_id=employee['id'],worker_authority=worker.authority_id,
            target=directory/'leads.sqlite3',scope=scope,permission_sha256=fingerprint(permission.model_dump(mode='json')),
            limits=OvertureRangeLimits(max_requests=MAX_REQUESTS,max_bytes=MAX_BYTES,max_records=MAX_PLACES),
            places_limits=PlacesLimits(max_records=MAX_PLACES),source_daily_requests=MAX_REQUESTS,max_range_bytes=MAX_RANGE,
            allow_structural_footer_receive=True,issued_at=now,
            valid_until=min(now+timedelta(minutes=14),permission.grant.expires_at))
        review = dict(execution=decision.model_dump(mode='json'),permission=permission.model_dump(mode='json'))

        def save(con,_):
            active=owner._current(con)
            if active is None or active['id']!=employee['id'] or not owner._reusable(con,active,current,now):
                raise WorkerError('authorization_scope')
            for event in ('UPDATE','DELETE'):
                con.execute(f'''CREATE TRIGGER IF NOT EXISTS overture_range_no_{event.lower()} BEFORE {event} ON objects
                    WHEN OLD.kind='{DECISION_KIND}' BEGIN SELECT RAISE(ABORT,'immutable Overture decision'); END''')
            row=owner.service._insert(con,DECISION_KIND,employee['id'],review,operation_id)
            return {'id':row['id'],**review}

        owner.service._command(principal,operation_id,None,DECISION_ACTION,None,review,save,admin=True)
        app = LeadCollectionService(decision.target,directory/'osm_leads.sqlite3',config_dir=ROOT/'config',
                                    allow_writes=True,overture_permission=permission)
        if stage_range_review(worker,app,decision,NativeRangeApproval(owner,current))!=execution:
            raise WorkerError('authorization_scope')
        Worker(worker,lease_seconds=90).run_once(execution_id=execution)
        return _result(worker,execution)
