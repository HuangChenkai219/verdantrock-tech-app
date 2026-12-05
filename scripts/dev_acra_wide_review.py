"""Directed DEV_LOCAL wide candidate intake through the existing native Owner boundary."""

from datetime import timedelta
import json

import psutil

import d4_workspaces as workspaces
from dev_acra_automation import _targets
from dev_acra_c_readiness import idle_or_safe_start
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.collection_plan import INDUSTRIES, IndustryQuery
from verdantrock_leads.b2b_sources.acra.wide_projection import WideDatasetSchema, WideProjectionScope
from verdantrock_leads.lead_collection.contracts import stable_id
from verdantrock_leads.worker import acra_wide_projection as wide
from verdantrock_leads.worker import acra_wide_reconciliation as reconciliation
from verdantrock_leads.worker.acra_quota import AcraCQuota, require_source_available
from verdantrock_leads.worker.collection_live import _verified_decision, approve_collection_rights, policy, standing_datasets
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.observed_live import unfinished_execution
from verdantrock_leads.worker.runtime import Worker


def measurement_scope(shard):
    dataset = next((row for row in standing_datasets() if row.shard == shard), None)
    if dataset is None:
        raise WorkerError('authorization_scope')
    queries = tuple(IndustryQuery(code=code, side=side) for code in INDUSTRIES for side in ('primary', 'secondary'))
    return WideProjectionScope(schema_profile=WideDatasetSchema(dataset=dataset), queries=queries,
        maximum_bytes=64 * 1024 * 1024, maximum_scanned_rows=500_000, maximum_matching_rows=5_000)


def _result(service, execution, registry):
    try:
        run = service.run(execution)
    except WorkerError as error:
        if error.code != 'not_found':
            raise
        return dict(state='authorized_not_started', execution_id=execution, requests=0)
    accounting = service.provider_status(execution)
    with service.store.connect() as con:
        row = con.execute('SELECT result_json FROM worker_provider_runs WHERE run_id=?', (execution,)).fetchone()
        cost, = con.execute('SELECT coalesce(sum(cost_microusd),0) FROM provider_usage WHERE run_id=?',
                           (execution,)).fetchone()
        file_bytes, = con.execute("SELECT sum(response_bytes) FROM worker_provider_calls WHERE run_id=? AND operation='download_file'",
                                 (execution,)).fetchone()
    facts = json.loads(row[0]) if row and row[0] else {}
    if not facts.get('candidate_receipt_id'):
        facts.update(wide.candidate_result_proof(service, registry, execution) or {})
    return dict(state=run['status'], execution_id=execution, requests=accounting['canonical_reservations'],
        error=accounting['last_error'] or run['error_code'], records=facts.get('records_scanned'),
        matches=facts.get('distinct_matching_uen_count'), completeness=facts.get('source_completeness'),
        entity_bytes=file_bytes, elapsed_seconds=facts.get('elapsed_seconds'),
        worker_peak_rss_bytes=facts.get('worker_peak_rss_bytes'), cost_microusd=cost,
        committed_candidates=facts.get('committed_candidates'),
        candidate_receipt_id=facts.get('candidate_receipt_id'))


def candidate_rights_expansion(rights, scope):
    """Return all existing plus newly requested query rights, if a revision is needed."""
    missing = tuple(query for query in scope.queries if not rights.permits(query))
    if not missing:
        return (), ()
    return missing, (*rights.approved_queries, *missing)


def native_wide_measurement(directory, connection, operation, shard, dialog):
    scope = measurement_scope(shard)
    operation = wide._canonical_operation(str(operation))
    with workspaces.file_lock(directory / 'acra-c-pilot-readiness.lock'), idle_or_safe_start(directory, connection):
        owner, _, registry, service = _targets(directory, connection)
        employee = owner.require_existing(connection)
        actor = Principal(employee_id=employee['id'], role='admin', countries=employee['value']['countries'])
        execution = wide.execution_id(service.authority_id, operation)

        def verify(con):
            current = owner._current(con)
            return current if owner._reusable(con, current, connection, registry.clock()) else None

        with registry.management.connect() as con:
            prior = con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?', (wide.KIND, operation)).fetchone()
            if prior:
                value, approver = _verified_decision(con, registry.management, wide.KIND, operation, wide.ACTION)
                registry._verified(con, actor, verify)
                if (approver != actor.employee_id or value['binding'] != registry.binding
                        or WideProjectionScope.model_validate(value['scope']).schema_profile.dataset != scope.schema_profile.dataset):
                    raise WorkerError('authorization_scope')
                return _result(service, execution, registry)
            closure = con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?', (reconciliation.KIND, operation)).fetchone()
            if closure:
                value, approver = _verified_decision(con, registry.management, reconciliation.KIND, operation, reconciliation.ACTION)
        if closure:
            proof, original_owner = reconciliation.preview_closure(registry, service, value['execution_id'])
            if approver != actor.employee_id or original_owner != actor.employee_id or proof['shard'] != shard:
                raise WorkerError('authorization_scope')
            return reconciliation.close_unresolved(registry, service, actor, operation, proof['execution_id'],
                                                   value['revision'], verify_owner=verify)

        with service.store.connect() as con:
            pending = unfinished_execution(con)
            unresolved = con.execute('SELECT id,authorization_id,status FROM worker_runs WHERE id=?', (pending[0],)).fetchone() if pending else None
        if unresolved:
            if not unresolved['authorization_id'].startswith(wide.PREFIX) or unresolved['status'] != 'needs_reconciliation':
                raise WorkerError('unsafe_resume')
            proof, original_owner = reconciliation.preview_closure(registry, service, unresolved['id'])
            if proof['shard'] != shard or original_owner != actor.employee_id:
                raise WorkerError('unsafe_resume')
            with registry.management.connect() as con:
                previous = con.execute("SELECT natural_key FROM objects WHERE kind=? AND json_extract(value,'$.execution_id')=?",
                                      (reconciliation.KIND, proof['execution_id'])).fetchall()
            if len(previous) > 1:
                raise WorkerError('operation_conflict')
            if previous:
                operation = previous[0][0]
            else:
                message = (f"保守结束 {shard} 分片的原宽投影执行。原执行占用 {proof['requests']} 次请求，"
                    f"收到 {proof['entity_bytes']:,} 字节，文件未完整。保留原执行、全部请求预留和诊断，"
                    '最后一次请求仍为结果未知。本次只处理本机对账，不发送新请求，也不重发原请求。')
                if dialog(None, message, 'ACRA · 宽投影定向对账', 0x124) != 6:
                    return dict(state='cancelled')
            return reconciliation.close_unresolved(registry, service, actor, operation, proof['execution_id'],
                                                   proof['revision'], verify_owner=verify)

        rights = wide._rights(registry, scope)
        if shard != 'B':
            raise WorkerError('authorization_scope')
        wide.candidate_target(registry)
        missing, revised_queries = candidate_rights_expansion(rights, scope)
        now = registry.clock()
        latest_end = now + timedelta(seconds=wide.execution_timeout(scope))
        content_deadline = min(rights.review_expires_at, rights.terms.source_content_until or rights.review_expires_at)
        if latest_end >= content_deadline:
            raise WorkerError('authorization_expired')
        if psutil.virtual_memory().available < 4 * scope.maximum_bytes:
            raise WorkerError('resource_limit')
        daily = policy(registry)
        with service.store.connect() as con:
            require_source_available(con, now)
            service._emergency_gate(con, 'sg_acra')
            if service._governed(con) or unfinished_execution(con):
                raise WorkerError('unsafe_resume')
            used, reset = AcraCQuota(daily).day_usage(con, now)
            if used + wide.MAX_REQUESTS > daily or latest_end >= reset:
                raise WorkerError('request_budget')

        query_review = ''
        if missing:
            keys = '、'.join(f"{query.code}（{'主' if query.side == 'primary' else '次'}）" for query in missing)
            query_review = f'本次同时为 {shard} 分片追加以下候选使用权，沿用现有处理地点和留存规则。\n{keys}。\n\n'
        message = (
            f'批准一次 {shard} 分片宽范围候选采集。申请在中国本机临时接收该分片的活跃本地企业九字段，'
            '来源请求不按行业缩小行范围。最大 64 MiB，扫描至多 500,000 行，最多匹配 5,000 个唯一主体。\n\n'
            f'文件读取空闲上限 {scope.file_read_idle_seconds} 秒，响应体时间上限 {scope.receive_timeout_seconds} 秒，'
            f'整次执行上限 {wide.execution_timeout(scope)} 秒。\n\n'
            f'{query_review}'
            '同时检查十个目标行业的主、次登记活动。通过权利、内容、文件与前后来源版本校验后，'
            f'有效的命中记录可提交隔离候选库，最长保留 {rights.terms.retention.candidate_days} 天'
            '且受原权利截止时间约束。保留脱敏统计、消耗记录与内容指纹。原 CSV、非命中行和隔离行不留存。'
            '正式线索及 CRM 权利、常设授权和自动运行设置维持原状。\n\n'
            f'本次最多 {wide.MAX_REQUESTS} 次已计量请求，UTC 日额度当前已用 {used}/{daily}，费用为零。'
        )
        if dialog(None, message, 'ACRA · B 分片宽投影候选采集', 0x124) != 6:
            return dict(state='cancelled')

        if wide._rights(registry, scope).revision_id != rights.revision_id:
            raise WorkerError('authorization_scope')
        wide.candidate_target(registry)
        owner._backup()
        if missing:
            dataset = scope.schema_profile.dataset
            approve_collection_rights(registry, actor, stable_id('acra_wide_candidate_rights', operation), rights.terms,
                (dataset,), verify_owner=verify, standing_scope=True, queries_by_dataset={dataset.dataset_id:revised_queries})
        wide.review(registry, actor, operation, scope, verify_owner=verify, candidate_writes=True,
                    candidate_content_deadline=content_deadline)
        if wide.stage_wide_projection(service, registry, scope, operation) != execution:
            raise WorkerError('authorization_scope')
        Worker(service, lease_seconds=90).run_once(execution_id=execution)
        return _result(service, execution, registry)
