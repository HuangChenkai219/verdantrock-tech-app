# M3.1 实施报告

日期：2026-10-16。遵循 Architecture Baseline v1.0、ADR-0001–0006（Accepted）。

## 实际实现

在 M3 的 `lead-http.v1` 上增加员工、会话、配置、导出、审批及本地通知接口。当前 OpenAPI 为 **55 个路径、63 项操作**；原 27 个路径、29 项操作均保留。未更换技术栈、未增加依赖、未实现新的采集器。

| 能力 | 当前实现与边界 |
|---|---|
| 员工 | 唯一 issuer + subject、自动 UUID、启停、固定四角色、国家权限范围、最后一个管理员保护 |
| 认证 | 可信已验证身份适配边界；隔离的一次性凭证联调；服务端不透明会话、哈希保存、到期、登出及全会话撤销 |
| 权限 | 每次请求读取当前员工状态；变更角色/国家范围或停用撤销已有会话；客户端不能自报角色 |
| 配置 | 七类严格校验配置、持久化、创建/更新/查询/启停、20 项以内原子新增批次、自然键防重、版本和幂等检查 |
| 导出 | M1 Review/Sales 导出包装成有状态、有限时效的作业；创建时执行有界投影，下载时重验当前权限及结果摘要 |
| 审批 | 申请、管理员批准/拒绝/撤销、历史；批准为 `approved_non_executable`，从不签发执行授权 |
| 通知/偏好 | 个人资料、语言/主题/时区；任务完成、失败、授权将到期及预算预警的本地通知写入钩子、个人列表和已读操作 |
| Worker | 继续使用 M2 计划、暂停/启用、触发、恢复、历史、预算、日志接口；新增只读授权目录应用接口 |

通知钩子供应用服务调用，本阶段没有实现持续事件订阅、外部消息推送或全量自动通知扫描。

## 持久化及模块边界

新增 `management` 模块仅保存员工、配置、会话、审批、导出元数据和审计；没有企业主数据表、Provider 调用额度表或费用扣款表。

管理库显式初始化为 `management0001`，通过独占创建、版本检查和绝对路径绑定防止误初始化/误复用。仅允许隔离根目录，拒绝正式三库及其别名。不自动升级已有库。本轮没有对正式数据库执行 Alembic 迁移；未来正式初始化和运维迁移需另行审批。

管理命令通过一个 `BEGIN IMMEDIATE` 事务保存修改、幂等回执和成功审计；并发过期版本拒绝，失败业务事务回滚后另行保存安全失败码。这里不涉及跨库预算原子提交。Worker 账本仍由 M2 唯一管理；M1/M2 各自的事务语义未变。

## 文件清单

新增代码：

- `src/verdantrock_leads/management/__init__.py`
- `src/verdantrock_leads/management/contracts.py`
- `src/verdantrock_leads/management/identity.py`
- `src/verdantrock_leads/management/service.py`
- `src/verdantrock_leads/api/management_routes.py`
- `scripts/m3_1_local.py`
- `tests/test_m3_1_management.py`

修改现有代码：

- `api/app.py`：可选管理服务组合、受管身份验证、增加路由及正确的写入前置条件文档。
- `api/auth.py`：管理员管理权限及研究人员申请权限；既有角色业务权限保留。
- `worker/service.py`：增加只读、有界 `authorizations()`，API 无须查询内部表。

新增 OpenAPI：`docs/api/lead-http.v1.m3_1.openapi.json`。原有 Schema 快照全部保留。

## 配置与授权的区别

配置 API 保存的是**待发布业务定义**，`effective=false`。不会自动改写现有 YAML、Country Source Router、Worker 计划、来源准入或常设授权。`enabled=true` 只表示该配置的期望状态，不是启用真实 Provider。

已有 Worker 计划仍通过原 M3/M2 应用命令管理，实际 Scope Hash、授权、频率和预算校验不变。新的规则、每日额度和费用配置不能扩大旧授权。生产配置发布到 Router/计划快照的流程尚未启用，必须在正式身份、来源授权和执行准入明确后做受控联调。

## 实际运行证据

`data/diagnostics/m3_1_isolated_e2e_1975a4d9-bee8-4628-98b4-ac51c3e7ce82.json`：最终代码的独立 Uvicorn 进程在 localhost 启动，完成 31 次已记录业务调用；24 次 200、2 次 201、2 次 202、2 次预期 401、1 次预期 403。健康等待与 OpenAPI 读取另行发生于本机回环，不计作外部请求。

在隔离副本只读使用历史 7 条 ACRA 候选，Review 导出 7 条（CSV 1737 字节），Sales 导出 0 条。身份为 fixture，管理写入仅发生于隔离库。这不是新增真实采集，也不是七家企业生产业务或销售资格验收。

全量批次 742 项通过；新增登出边界后最终管理回归 26 项通过。按用例 ID 去重覆盖当前收集的全部 743 项，无遗漏；不是将两批简单相加。见 `data/diagnostics/m3_1_regression_summary.json`。历史完整性以 [验收报告](M3_1_ACCEPTANCE_REPORT.md) 为准。

本轮外部请求 0、正式授权签发 0、正式调度启动 0；未开始 M4 或桌面开发。
