# M3.2｜阶段验收报告

日期：2026-10-16。阶段性质：**业务集成代码＋隔离验收**。首版身份方案已按负责人确认选为企业微信自建应用统一登录；生产 SSO 尚未验收。

## 1. 实施目标核对

| 要求 | 实际结果 |
|---|---|
| 员工身份适配 | 企业微信身份协调、CorpID/UserID 稳定映射、现有 UUID/RBAC/session；inert 网关，production 503 |
| 标准 OIDC 扩展 | PKCE/state/nonce/issuer/audience/期限协调已离线验证，无真实 JWT verifier/IdP |
| 配置发布 | 草稿、revision/差异、范围/能力/许可/预算检查、双人审批、固定 Router/Worker 快照 |
| 正式初始化准备 | 只读计划、隔离 init/backup/restore；未知版本拒绝，生产执行仍关闭 |
| 业务审批衔接 | 调用原 M2 权威；仅 synthetic 授权，撤销及跨库确认对账完成隔离验证 |
| 实际集成链路 | 企业微信模拟身份→HTTP 配置/审批/发布→独立 Worker 到期→模拟 ACRA→API 查询→标识明确的 Review 导出 |
| 历史保护 | 真实三库、旧配置/许可/授权/预算/人工判断/ADR 最终指纹核对通过，见第 5 节 |

配置发布支持当前已具备可信区域证据的 SG ACRA 范围；新国家/地区可保存，但不能因此跳过来源准入。没有泛化成任意 Provider 的真实发布或正式签发器。

## 2. 独立运行证据

`data/diagnostics/m3_2_e2e_m3_2_trial_70c483b0-45c0-4dfe-af62-3f5ab0799dae.json`：

- 实际 localhost API 24 项调用，独立 Worker 子进程。
- Worker completed；Mock ACRA 请求 5，唯一预算预留/映射/结算各 5。
- 处理、API 查询、Review 导出各 **1 条 synthetic 记录**；CSV 423 bytes，强制 simulation_only。
- external_http_requests=0，production_identity_passed=false。
- 正式三库前后相同，真实销售资格和生产确认新增均 0。

不将模拟企业微信身份视为真实员工认证；不将 Mock CSV、费用和记录数量列为新加坡真实采集成果。

隔离生命周期演练另有 JSON 证据，初始化 management0001、备份/新路径恢复完整性正常、旧 session revoked、budget_restored=false、requires_authority_reconciliation=true。

## 3. 自动化与静态检查

采用 `scripts/m3_offline_tests.py`，拒绝外部 DNS/socket/requests，仅允许 localhost。所有新增身份/采集响应来自 Mock，所有变更数据写入临时数据库。

已完成：

- 最终企业微信专项 **13 passed**：浏览器绑定、一次性 state/code、未开通/外部联系人/失效/状态未知拒绝、成员失效持久撤销、员工停用、角色变更、登出、GET 回调、production fail-closed。
- M3/M3.1/M2.1/M1.3 兼容针对回归 **102 passed**，证据 `data/diagnostics/m3_2_compat.xml`。
- 发布/身份/生命周期专项验证、预算不足、撤销竞争、根提交后确认失败、不同管理员对账、多语言快照、重复批准不可另造额度、未知请求不重发、取消等。
- `compileall` 检查完成，退出 0；本次修改的已跟踪源码 `git diff --check` 完成，退出 0。
- 当前 Schema 导出 68 paths / 77 operations，旧 Schema 保留。

**最终全量回归：780 passed，0 failed / errors / skipped，耗时 666.06 秒（11 分 06 秒）。** XML 含 780 个不同测试用例，743 个原用例加本轮 37 个新增用例；不是多次运行数量相加。证据 `data/diagnostics/m3_2_full.xml`。

命令：

```powershell
.\.venv\Scripts\python.exe scripts/m3_offline_tests.py -q --basetemp=data/test_tmp/m3_2_full --junitxml=data/diagnostics/m3_2_full.xml
```

开发时出现过缺少新模块、首次数据为空时 Router 诊断误阻断、OIDC 会话 readiness 未接受新 flow、联调命令 key 复用等失败；已针对原因修复或更正测试输入，保留红/绿和中间 XML，不把中间失败隐藏成最终结果。

## 4. 官方身份核查限制

已尝试官方文档浏览/检索；企业微信官方页面正文未能提取，当前扫码参数、接口权限、回调管理设置和费用不能判定已完成官方核验。没有用第三方转载替代可靠证据。详细候选协议、官方入口、企业参数清单见 [身份决策](M3_2_IDENTITY_DECISION.md)。

首版方案选择已确定；待定的是公司应用/HTTPS/Secret/权限配置与实际协议证据。没有真实身份 API 请求、Secret 录入或生产访问放行。

## 5. 数据安全核对

基线 `data/diagnostics/m3_2_before.json` 包含 581 个既存受保护文件指纹及三库完整快照。最终差异核对记录于 `data/diagnostics/m3_2_integrity.json`，不读取 `.env` 凭据。

预期保留：正式企业 5、OSM 27、Google Place ID 38、ACRA 候选 7、review_queue **46**、字段证据 33；21 项历史核实计划不变。46 是当前真实库口径，不能沿用更早任务的 42。主库 0007、OSM osm0001、ACRA acra_batch0002 不变。

未重置 claimed、未消费旧授权、未修改企业身份/生产/销售确认；未迁移正式数据库。仅隔离管理对象表新增发布/身份事务等对象，复用 management0001。

**最终完整性结果：三库 integrity_check=ok，foreign_key_errors=0，文件 SHA256、迁移版本及全部表计数与本轮开始时完全相同。**

581 个原文件中 575 个完全相同，6 个为本轮预期源码修改（API app/management_routes、management identity/service、Worker service、LeadCollection service）；缺失 0、未预期修改 0。旧 YAML、架构及六份 ADR、历史验收、授权/预算/执行 JSON 和迁移脚本未改变。新代码、测试、报告及新 Schema 另行新增，不归入旧文件数量。

## 6. 结论与交接

**M3.2 已批准范围内的代码及隔离集成验收通过。** 已取得可运行的隔离业务链路；生产接入仍有明确门禁。正式企业微信登录、受控管理库初始化、正式执行签发、已准入来源真实采集和真实双来源核实需独立验证，不能宣称已完成生产业务验收。

详见 [实施报告](M3_2_IMPLEMENTATION_REPORT.md)、[发布契约](../../../M3_2_CONFIG_PUBLICATION_SPEC.md)、[授权衔接](../../../M3_2_AUTHORIZATION_INTEGRATION.md)、[M4 交接](M3_2_M4_HANDOFF.md)。本轮不启动 M4、桌面、正式调度或部署。
