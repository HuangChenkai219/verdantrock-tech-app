# M3.2｜实施报告

日期：2026-10-16。实施范围为身份接入准备、配置发布、管理存储演练和隔离授权衔接。遵守 Architecture Baseline v1.0、六项 Accepted ADR、lead-collection.v1 / lead-worker.v1 / lead-http.v1。

## 1. 交付结论

已实现并实际运行一个完整的**隔离**管理业务闭环。根据本轮追加决策，首版身份选择企业微信自建应用统一登录，复用原员工 UUID/RBAC/会话；OIDC 保留扩展。未完成真实企业微信 SSO，不启用生产访问。

配置可以从持久化草稿生成审批后的固定 Router/Worker 快照，经原 M2 唯一授权权威启动模拟 ACRA 任务，结果可查询并带显著模拟标识导出 Review。未创建新的采集引擎或预算权威。

## 2. 文件及职责

| 新增/修改 | 文件 | 实际作用 |
|---|---|---|
| 新增 | `management/wecom.py`、`api/wecom_routes.py` | 自建应用身份协调、CorpID/UserID 映射、state/浏览器/code 防重、模拟成员失效校验；生产关闭 |
| 新增 | `management/oidc.py`、`api/oidc_routes.py` | OIDC PKCE 扩展及 inert token-verifier seam；无真实 IdP/JWT 实现 |
| 新增 | `management/publication.py`、`api/publication_routes.py` | 配置编译、固定快照、审批、暂停计划发布、隔离 handoff 与确认对账 |
| 新增 | `worker/authorization_bridge.py` | M2 原库内的幂等授权绑定/撤销事务，不建立第二预算库 |
| 新增 | `management/lifecycle.py` | 只读正式初始化计划、隔离初始化/备份/恢复、恢复后撤销会话与对账门禁 |
| 新增 | `lead_collection/simulation_export.py` | 受信隔离组合根的模拟 Review 许可，不放开普通或 Sales 导出 |
| 修改 | `api/app.py`、`api/management_routes.py` | 新应用服务装配、身份验证门禁、发布状态查询、撤销衔接；原路由兼容 |
| 修改 | `management/service.py`、`management/identity.py` | 可信已验证身份复用原会话；更新身份选型说明 |
| 修改 | `worker/service.py` | 公开授权/发布桥方法，HTTP 不直接操作内部表 |
| 修改 | `lead_collection/service.py` | 仅受信模拟环境增加带标识 Review 输出，原字段许可不变 |
| 新增 | `scripts/m3_2_local_trial.py` | loopback API＋独立 Worker 子进程的实际隔离联调 |
| 新增 | `scripts/m3_2_management_lifecycle.py` | 只读 `plan`、仅临时目录 `rehearse`，无正式初始化 Execute |
| 新增 | `tests/test_m3_2_identity_lifecycle.py`、`test_m3_2_publication.py`、`test_m3_2_wecom.py` | 身份/恢复/配置/预算/幂等/撤销/对账回归 |
| 新增 | `docs/api/lead-http.v1.m3_2.openapi.json` | 68 路径、77 操作的当前兼容 API 描述 |

上述源码位于 `src/verdantrock_leads/`。未修改 Python 依赖清单、正式配置 YAML、迁移脚本或架构 ADR。没有新增真实 HTTP Transport；继续使用已有 ACRA/Worker。

## 3. 实际联调证据

执行 `scripts/m3_2_local_trial.py`，实际启动 Uvicorn localhost 服务和独立 Worker 子进程，离线守卫仅允许回环。

最新证据：`data/diagnostics/m3_2_e2e_m3_2_trial_70c483b0-45c0-4dfe-af62-3f5ab0799dae.json`。

- 身份：inert 企业微信网关，管理员和研究员均需事先开通；未认证 401。
- 六种配置通过 HTTP 保存，研究员申请、管理员批准，发布流程再审批并冻结。
- 发布后原计划 paused；handoff 后由 Worker 到期领取。
- 原 ACRA 流程经 Mock Metadata/Initiate/Poll/版本复核/CSV 共 **5 次模拟请求**，运行 completed。
- API 查询 **1 条合成候选**；Review 导出 **1 条**、423 bytes，含 `synthetic=True`、`business_use=simulation_only`。
- canonical/mapped/mirrored/settled 都为 5；源响应模拟字节 4,749，不是外网下载。
- 销售资格新增 0，真实身份请求 0，真实企业 API 请求 0，正式三库前后相同。

较早 OIDC 扩展演练证据保留，但不能替代本轮选择的企业微信真实验收。`known_total_records=null`，不声称覆盖全部企业。

## 4. 正式管理数据库准备

已实际运行隔离 initialization → SQLite backup → checksum/schema 检查 → 新路径 restore。证据：`data/diagnostics/m3_2_lifecycle_m3_2_lifecycle_a51dae70-b487-41e7-a228-9f62df6d53c7.json`。

当前管理版本仍 `management0001`，新增对象使用原通用对象存储，无数据库结构迁移。恢复不会覆盖现有数据库，不恢复 Worker/企业库、不恢复预算；所有旧会话作废，增加 `lifecycle_recovery` 门禁，PublicationService 拒绝启用。

正式初始化仍需：公司部署环境/路径、受信操作者、显式初始化授权、NTFS ACL/其他 OS ACL、敏感存储/备份加密及保留政策、唯一 Worker 权威绑定。Windows 文件模式不被当作 ACL 证明。checksum 是完整性核对，不是签名认证。未知版本拒绝，不自动升级或回滚旧执行库。

PowerShell 隔离验证命令：

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
.\.venv\Scripts\python.exe scripts/m3_2_management_lifecycle.py rehearse
.\.venv\Scripts\python.exe scripts/m3_2_local_trial.py
```

命令创建新的 `data/test_tmp/m3_2_*` 隔离目录，不初始化正式库。联调脚本复用现有测试装配，需项目 test 依赖；它不是生产启动器。

## 5. 认证与外部证据限制

当前企业微信官方文档页面未能提取，费用、当前 QR 接口细节、真实应用权限尚未可靠核实。已准备候选协议和严格失败关闭解析，不通过第三方旧示例宣称官方确认。详见 [身份决策](M3_2_IDENTITY_DECISION.md)。生产认证仍为 unconfigured；没有 Secret，没有真实企业微信成员查询。

## 6. 验证与边界

针对测试、最终全量回归、编译、Schema、数据保护的实际结果见 [验收报告](M3_2_ACCEPTANCE_REPORT.md)。配置/授权的发布桥只在明确隔离装配中启用，普通配置/管理员 API 不能启用真实 Provider。

本阶段停止于隔离实现；没有开始 M4、桌面、正式调度、云部署或真实数据迁移。
