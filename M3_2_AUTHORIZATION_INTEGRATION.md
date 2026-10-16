# M3.2｜业务审批与执行授权衔接

日期：2026-10-16。仅隔离环境通过；本轮真实可消费授权签发 **0**。

## 1. 唯一权威

业务申请/审批由现有管理应用保存；`approved_non_executable` 只表示业务批准。实际授权、配额预留、消费、撤销、Worker 心跳/租约仍属于 **M2 WorkerService / UsageLedger**。原 ACRA 执行库的关联调用是协议镜像与检查点，不是另一套独立可消费额度。

没有用两个 SQLite 普通事务假装跨库原子提交。新增 `worker/authorization_bridge.py` 通过 WorkerService 的公开方法提供本地原子命令，HTTP 不提交 SQL、账本事务、租约 token 或任意 grant 参数。

## 2. 隔离 handoff

前提：真实可信员工认证的未来入口；本轮以 inert 企业微信身份及现有员工 RBAC 验证。批准的申请、固定业务 scope、计划 scope hash、来源权限 hash、有效期、频率、单次/每日/总请求和费用上限必须一致。

管理库先保存 `authority_link`。一个业务申请只能绑定一个发布；grant ID 由 Worker authority ID＋申请 ID 稳定生成，不能以换任务/发布 ID 重新取得额度。

Worker 的单库事务内完成：原 StandingAuthorization 校验/安装 → 计划绑定 → 计划启用 → 原 worker_commands 回执。当前模型只允许 `synthetic=true`、`m2_fixture_...`，且组合根只接受 OfflineAcraTransport；普通 JSON、管理员角色或 `enabled` 都不能把它转换成真实授权。

管理库后续确认失败时，权威回执仍保留，API 显示 `needs_reconciliation`。以同一命令完成确认，不重新生成 grant，不清理 consumed/claimed。已有授权预算不会因重放恢复。

## 3. 单次、常设和版本

- `one_time` 最多一次运行。
- Standing 按申请期限和执行间隔计算有界运行次数，并受总、每日、单次请求和费用上限共同限制。
- 当前 source permission hash 与批准时一致才可绑定。
- `discover_then_lock` 和 pinned 继续使用原 M2.1 两阶段 ACRA 版本处理；锁定后版本漂移必须停止。
- 配置发布、业务批准、模拟 handoff 与正式联网授权是四个不同事实。

## 4. 撤销及在途状态

管理员撤销优先提交 **Worker 权威撤销**，再确认业务审批状态。若尚未完成 bind，建立不可恢复的 revoked tombstone，防止竞争中的旧 handoff 复活授权。撤销根命令已完成、管理写入失败时，另一位仍有效的管理员可以根据同一回执修复本地确认。

已经发出的请求不能声称被网络层撤回。下一次请求门禁拒绝；本轮测试在首个 Mock 请求中撤销，运行进入 `needs_reconciliation/unsafe_resume`，未发送第二个请求。结果未知不自动重试、换批次或恢复旧库额度。

## 5. 权限与观察

公开查询包括 publication `execution_gate`、既有 Worker run/authorization/budget、安全历史。只读角色不能执行绑定/撤销；自审批拒绝；员工停用/角色变更即时失效。长期公司授权的撤销策略由公司管理员管理，不把“签发员工离职”擅自解释为自动撤销全部公司预算；正式策略须在生产准入时确认。

## 6. 已验证及未验证

隔离验证：5 次模拟 ACRA 请求各经唯一权威预留；canonical/mapped/mirrored/settled 均 5；总消费仍是 **5，不是 10**。限额 4 时只允许四次；重复发布/绑定不新增额度；版本变更、权限变化、取消、未知请求和租约恢复继续调用 M2.1 门禁。

实际员工身份、真实来源许可审批、生产初始化、正式授权签发、真实网络调用和每日正式调度仍未执行。未来生产 issuer 必须绑定经真实验收的企业微信员工及受控审批，不允许直接放开当前 Offline 类型检查或 synthetic 标志。
