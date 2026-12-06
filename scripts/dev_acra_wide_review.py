"""Directed DEV_LOCAL wide candidate intake through the existing native Owner boundary."""

from datetime import datetime, timedelta
import json

import psutil

import d4_workspaces as workspaces
from dev_acra_automation import _targets
from dev_acra_c_readiness import idle_or_safe_start
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.worker import acra_wide_campaign as campaign
from verdantrock_leads.worker import acra_wide_projection as wide
from verdantrock_leads.worker import acra_wide_reconciliation as reconciliation
from verdantrock_leads.worker.acra_wide_campaign import measurement_scope
from verdantrock_leads.worker.acra_quota import AcraCQuota, require_source_available
from verdantrock_leads.worker.collection_live import _verified_decision, approve_collection_rights, policy
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.observed_live import unfinished_execution
from verdantrock_leads.worker.runtime import Worker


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


def _campaign_retry(service, registry, actor, scope):
    """Authorize review of a separate execution from a proved original terminal state."""
    shard = scope.schema_profile.dataset.shard
    progress = campaign.status(service, registry)
    original = next((item for item in progress['shards'] if item['shard'] == shard), None)
    if not original or original['state'] not in {'blocked', 'closed_unresolved'} or original['candidate_receipt_id']:
        raise WorkerError('authorization_scope')
    execution = original['execution_id']
    grant, _ = campaign.current(registry)
    item = next(item for item in grant['children'] if item['shard'] == shard)
    decision, approver = wide.require_decision(registry, scope, item['decision']['operation_id'])
    if approver != actor.employee_id or not decision['candidate_writes']:
        raise WorkerError('authorization_scope')
    if original['state'] == 'closed_unresolved':
        proof, closer = reconciliation.preview_closure(registry, service, execution)
        if (closer != approver or proof['shard'] != shard or proof['outcome'] != 'UNKNOWN'
                or proof['state'] != 'closed_unresolved'):
            raise WorkerError('unsafe_resume')
        with registry.management.connect() as con:
            rows = con.execute("SELECT natural_key FROM objects WHERE kind=? AND json_extract(value,'$.execution_id')=?",
                               (reconciliation.KIND, execution)).fetchall()
            if len(rows) != 1:
                raise WorkerError('unsafe_resume')
            operation = rows[0][0]
            closure, approved_by = _verified_decision(con, registry.management, reconciliation.KIND,
                                                       operation, reconciliation.ACTION)
        if approved_by != approver or closure != dict(execution_id=execution, revision=proof['revision']):
            raise WorkerError('unsafe_resume')
        with service.store.connect() as con:
            command = con.execute('SELECT actor,command,target_id,payload_hash FROM worker_commands WHERE operation_id=?',
                                  (operation,)).fetchone()
        if not command or tuple(command) != (approver, reconciliation.ACTION, execution, fingerprint(closure)):
            raise WorkerError('unsafe_resume')
    else:
        if (original['error'] != 'authorization_scope' or original['committed_candidates'] != 0
                or not original['matches'] or original['requests'] not in {5, 6}):
            raise WorkerError('authorization_scope')
        with service.store.connect() as con:
            evidence = con.execute('SELECT 1 FROM worker_steps WHERE run_id=? AND step_key=?',
                                   (execution, wide.SOURCE_PROOF)).fetchone()
            usages = con.execute('SELECT status FROM provider_usage WHERE run_id=?', (execution,)).fetchall()
        if not evidence or [row[0] for row in usages] != ['ok'] * original['requests']:
            raise WorkerError('unsafe_resume')
    if wide.candidate_result_proof(service, registry, execution):
        raise WorkerError('unsafe_resume')
    return execution, datetime.fromisoformat(decision['candidate_scope']['content_until'])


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

        source = None
        if shard != 'B':
            source = _campaign_retry(service, registry, actor, scope)
            operation = stable_id('acra_wide_campaign_retry.v1', source[0])
            execution = wide.execution_id(service.authority_id, operation)
            with registry.management.connect() as con:
                prior = con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?', (wide.KIND, operation)).fetchone()
                if prior:
                    saved, approver = _verified_decision(con, registry.management, wide.KIND, operation, wide.ACTION)
                    registry._verified(con, actor, verify)
                    if (approver != actor.employee_id or saved['binding'] != registry.binding
                            or saved['scope'] != scope.model_dump(mode='json') or not saved['candidate_writes']):
                        raise WorkerError('authorization_scope')
                    return _result(service, execution, registry)
        rights = wide._rights(registry, scope)
        wide.candidate_target(registry)
        missing, revised_queries = candidate_rights_expansion(rights, scope)
        if source and missing:
            raise WorkerError('source_rights')
        now = registry.clock()
        latest_end = now + timedelta(seconds=wide.execution_timeout(scope))
        content_deadline = min(rights.review_expires_at, rights.terms.source_content_until or rights.review_expires_at)
        if source:
            content_deadline = min(content_deadline, source[1])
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
        retry_note = '本次使用新的采集执行。保留原执行、请求历史和结果未知记录。\n\n' if source else ''
        message = (
            f'{retry_note}批准一次 {shard} 分片宽范围候选采集。申请在中国本机临时接收该分片的活跃本地企业九字段，'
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
        if dialog(None, message, f'ACRA · {shard} 分片宽投影候选采集', 0x124) != 6:
            return dict(state='cancelled')

        if source and _campaign_retry(service, registry, actor, scope) != source:
            raise WorkerError('revision_conflict')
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


def native_wide_campaign_status(directory, connection):
    _, _, registry, service = _targets(directory, connection, background=True, check_region=False)
    return campaign.status(service, registry)


def native_wide_campaign_review(directory, connection, operation, dialog):
    operation = wide._canonical_operation(str(operation))
    with workspaces.file_lock(directory / 'acra-c-pilot-readiness.lock'), idle_or_safe_start(directory, connection):
        owner, _, registry, service = _targets(directory, connection)
        employee = owner.require_existing(connection)
        actor = Principal(employee_id=employee['id'], role='admin', countries=employee['value']['countries'])

        def verify(con):
            current = owner._current(con)
            return current if owner._reusable(con, current, connection, registry.clock()) else None

        prior, _ = campaign.current(registry)
        if prior:
            return campaign.review(service, registry, actor, operation, verify_owner=verify)
        progress = campaign.status(service, registry)
        if progress['daily_requests'] != campaign.DAILY_REQUESTS:
            raise WorkerError('request_budget')
        intent = campaign.review_intent(service, registry)
        message = (
            '批准 ACRA 27 分片九字段宽投影队列。B 已有核验回执，保留原结果且不重采。其余 26 个分片按顺序分别执行一次。\n\n'
            '在中国本机临时接收每个分片的活跃本地企业九字段，源端不按行业缩小行范围。'
            '每分片最多 64 MiB、扫描 500,000 行、匹配 5,000 个唯一主体。检查十个目标行业的主、次登记活动。'
            '本次同时补齐缺失的分片候选使用权，沿用已有处理与留存条款。通过检查的记录仅提交隔离候选库，'
            '原 CSV、未命中行和隔离行不留存。\n\n'
            f'授权最长 {campaign.LIFETIME.days} 天，受各分片权利截止时间约束。只在正常开发模式由统一启动器调度。'
            '每日 UTC 共享上限 30 次计量请求，每个新分片须预留最多 6 次，余额不足自动等待下一 UTC 日。'
            '费用为零。已发送且结果未知的请求暂停队列等待对账。'
            '本批准覆盖隔离候选，不授予正式线索或 CRM 写入权。\n\n'
            f"当前 UTC 日已用 {progress['used_requests']}/{progress['daily_requests']} 次。"
        )
        if dialog(None, message, 'ACRA · 27 分片宽投影常设授权', 0x124) != 6:
            return dict(state='cancelled')
        owner._backup()
        return campaign.review(service, registry, actor, operation, verify_owner=verify, expected_intent=intent)


def native_wide_campaign_revoke(directory, connection, operation, dialog):
    owner, _, registry, service = _targets(directory, connection)
    employee = owner.require_existing(connection)
    actor = Principal(employee_id=employee['id'], role='admin', countries=employee['value']['countries'])

    def verify(con):
        current = owner._current(con)
        return current if owner._reusable(con, current, connection, registry.clock()) else None

    if dialog(None, '停止宽投影队列后续发送。已留存的执行、请求和候选回执继续保留。',
              'ACRA · 撤销宽投影常设授权', 0x124) != 6:
        return dict(state='cancelled')
    campaign.revoke(registry, actor, str(operation), verify_owner=verify)
    return campaign.status(service, registry)


def wide_campaign_tick(directory, connection, *, allow_dispatch=None, stop_event=None):
    """Called by the existing DEV_LOCAL launcher under its normal-mode lifetime."""
    if (stop_event is not None and stop_event.is_set()) or (allow_dispatch is not None and not allow_dispatch()):
        return None
    current = native_wide_campaign_status(directory, connection)
    if current['state'] not in {'queued', 'running', 'needs_reconciliation'}:
        return current
    with workspaces.file_lock(directory / 'acra-c-pilot-readiness.lock'), idle_or_safe_start(directory, connection, background=True):
        if allow_dispatch is not None and not allow_dispatch():
            return None
        _, _, registry, service = _targets(directory, connection, background=True)
        return campaign.dispatch_once(service, registry, stop_event=stop_event, allow_dispatch=allow_dispatch)
