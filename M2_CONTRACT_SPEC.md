# M2｜lead-worker.v1 最小应用契约

日期：2026-10-15。Python入口 `verdantrock_leads.worker.service.WorkerService`。独立任务契约名lead-worker.v1，不升级lead-collection.v1、软件版本、架构版本或原业务数据库版本。

## 1. 使用边界

```python
service = WorkerService.create(isolated_db_path)  # 仅显式初始化一个新库
service = WorkerService(isolated_db_path)         # 已初始化库，不自动迁移
plan = service.create_plan(task_spec, enabled=False)
```

TaskSpec：scope沿用CollectionScope；显式单provider与scope.providers一致；handler=offline_fixture/local_query/provider；DailySchedule；PlanLimits；timeout_seconds；fixture_steps/step_delay_seconds；本地只读数据路径。拒绝extra字段，不接收动态Python模块名、URL或API密钥。

provider handler不能启用。offline_fixture仅fixture；local_query仅sg_acra且只读M1服务。真实网络不由配置、授权JSON、scope或CLI开关解除。

## 2. 计划与命令

| 方法 | 输入与结果 | 语义 |
|---|---|---|
| create_plan | TaskSpec、enabled → plan字典 | 默认停用；计划ID自动生成 |
| update_plan | id、spec、expected_revision → plan | 乐观并发，scope_hash重算；不修改旧run快照或旧授权 |
| set_enabled | id、bool → plan | 暂停/启用；暂停阻止新领取，运行中检查到后waiting；真实Provider启用拒绝 |
| plan / plans | id / limit+offset | 当前定义、revision、enabled、授权引用、next_run_at、last_attempt/success |
| trigger | plan_id、operation_id → run | 同一plan+operation幂等；相同命令键但范围改变返回operation_conflict |
| run / history | execution_id / plan_id、limit+offset | 当前运行状态、快照、检查点、安全回执；不返回lease_token |
| cancel | execution_id | 排队/waiting直接取消；running设置cancel_requested，下一安全点取消 |
| resume | execution_id | 仅waiting且无不确定请求；复核授权和范围，保留原执行ID/检查点/绝对期限 |
| logs | execution_id可选、after_id、limit | 游标读取白名单事件，不返回原异常/来源内容 |
| budget | authorization_id可选 | 同库保守请求预留数、费用microusd、authority标识 |
| authorization | authorization_id | 授权范围与撤销状态；隐藏actor/reference正文 |
| install/bind/revoke_authorization | 类型化隔离授权、引用 | 仅隔离授权；不等于M3登录身份/正式管理员准入 |

plans/history每页1–100，offset有界；查询是实时投影，不宣称事务外历史快照分页。计划与运行分离，queued不等于已采集。公开调用不需要访问任务表。

## 3. Scope与常设授权

scope_hash由完整TaskSpec确定，含国家/地区/行业/用途/provider、日历/时区、处理器、限制及本地输入引用。授权精确绑定该hash，不使用含糊通配符。运行冻结spec、scope_hash和authorization_id；之后计划范围变化阻断旧未完成任务，不能重写它们。

StandingAuthorization：m2_fixture_UUID、authority_id、scope_hash、valid_from/until、minimum_interval_seconds、maximum_runs、maximum_requests、maximum_requests_per_run/day、maximum_cost_microusd、license_version、version_policy、pinned_version、synthetic=true、actor/reference。

范围/日历受hash约束；时限与撤销每次领取/安全点/请求前检查；频率及max_runs在原子首次领取中检查，恢复同一run不重复消费运行次数。费用为整数micro-USD，1 USD=1,000,000 micro-USD。当前不存在正式授权签发模式，M3不能把这个fixture接口暴露为公司正式审批。

grant内容不可改写；撤销另存状态，不删除历史。source policy批准状态/许可版本再次检查；业务授权不替代字段RightsGrant，local_query仍通过M1逐字段门禁。pinned只接受指定版本；discover_then_lock允许本次首次锁定，之后版本不同停止。不同运行独立锁定，不自动沿用旧运行版本。

## 4. 调度与状态

DailySchedule支持timezone、local_time HH:MM:SS、anchor_date、every_days、missed_policy=skip/coalesce、grace_seconds。默认skip，grace默认60秒；coalesce最多补最近一个时隙。DST gap跳日、fold只取第一次。暂停期间不领取，恢复后按原持久化到期时刻及漏跑策略计算。

状态：queued → running → completed / partial / skip_unchanged / waiting / failed / blocked / cancelled / needs_reconciliation。cancel_requested是running上的独立标志，不假装已取消；正常关闭的安全任务可running→queued。waiting恢复必须显式命令；其他失败终态不自动排队。

每plan每日当地日期唯一；执行ID由authority+plan+occurrence确定，随机换Worker ID不产生新业务执行。多Worker共享一个DB；同plan同时最多一个running。不是跨机器分布式SQLite或exactly-once外部HTTP保证。

## 5. Worker内部接口（不对HTTP开放）

claim / recover / heartbeat / commit_step / finish / release / ledger / acknowledge_request / lock_version只供受信Worker调用。claim返回fencing token；公开run/history不返回它。M3不能把internal=True、租约、token或原始SQL做成客户端参数。

ExecutionContext提供execution_id、冻结run、取消检查、协作delay、版本锁定及模拟请求预留。ResultEnvelope仅状态、统计、synthetic和安全错误；终态通过原ExecutionReceipt序列化。当前没有装配真实ACRA/OSM/Google的网络执行回调。

commit_step将step_key唯一业务结果、数量、整数检查点同事务提交；累计数量不超过PlanLimits.max_records。只允许step/offset/observed_count，禁止把任意来源JSON、CSV、签发URL、密钥放入检查点。实际ACRA恢复应继续引用其已有jobs/checkpoint/download身份，未来不能把这些内容复制到任意JSON中。

模拟请求也调用原UsageLedger.reserve；可选守卫在同一个BEGIN IMMEDIATE内检查fencing、当前授权、权利、总/日/单次量及费用，再标记external_pending。失败回滚不会产生额外预算权威。ledger.finish与确认检查点之间如中断，保留不确定；acknowledge_request将已ok的ticket与检查点/结果原子关联才清除此标志。

reserved或external_pending存在时，租约回收进入needs_reconciliation，**禁止自动重试或删除额度**。同Scope Hash的新时隙/新手动键也阻断unsafe_resume，不能通过换运行ID继续。当前不提供清除此状态的通用强制按钮。budget的requests为保守预留/尝试上界，不是证明实际网络已发出的物理次数；演示实际HTTP=0。

## 6. 回执、增量与错误

ExecutionReceipt沿用lead-collection.v1：execution/task/plan ID、scope_hash、authorization_id、status、actual_requests、processed_records、known_total_records、synthetic。Worker另投影locked_hash、source_version、错误、取消、心跳及绝对deadline。needs_reconciliation在旧回执状态投影为blocked，详细状态以Worker run.status为准。

receipt是最近终态/等待回执；恢复后的当前状态看run.status，不能拿旧waiting回执当再次完成。事件和provider_usage保留全过程。不存在可靠总数时known_total_records=null，不假装0结果或全覆盖。

local_query只读已有来源投影，基于对象ID/revision/来源版本计算本地观察指纹；同一plan/hash上次完整观察未变则skip_unchanged。此hash不是新发现的ACRA官方当前版本。processed_records是观察/合成业务步数，不是新增企业、生产企业或客户数。local_query回执synthetic=false表示读取既有真实资料；隔离授权仍synthetic=true。单元测试的合成库仍只算测试，不算真实来源验收。

安全错误包括：authorization_missing/expired/revoked/scope、source_rights、source_version_changed、scope_changed、revision_conflict、frequency_limit、run_budget、request_budget、cost_budget、lease_lost、cancelled、task_timeout、unsafe_resume、real_network_disabled、protected_database、authority_path_mismatch、operation_conflict、resource_limit。未知异常映射handler_failed，CLI未知本地参数错误映射invalid_input，不输出原异常正文。
