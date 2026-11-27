# OSS-01.5.2.3｜DEV_LOCAL ACRA C 试点装配与原生审批门禁

2026-11-24（北京时间）。**本轮验收 CONDITIONAL。** 真实 DEV_LOCAL 已装配 C 分片禁用计划和两套专用 SQLite 存储。Owner 在 Windows 原生窗口确认了范围，三条决定和审计记录均已回读。官方 API 版本和 Schema Hash 待首次获准发现。执行授权、真实确认和发送保持关闭。[机器核验](../../oss/evidence/oss_01_5_023/verification.json) · [范围对照](../../oss/evidence/oss_01_5_023/scope-reconciliation.json)

## 计划和存储

- 计划 `77954473-28b2-5b8d-8875-dbf16b5157aa` 已写入原 DEV_LOCAL Worker Authority，计划禁用，未绑定授权。执行 ID `71b00958-bef4-5a08-b557-600c55e11631` 仅用于预览，没有对应 Run。专用计划拒绝普通启用、历史授权绑定及排队。原队列、预留和调度配置没有变更。[计划与完整 Scope Hash](../../oss/evidence/oss_01_5_023/pilot-plan-preview.json)
- 候选登记观察和下载协议分别装配在 DEV_LOCAL 的 `acra-c-pilot-candidates.sqlite3` 和 `acra-c-pilot-protocol.sqlite3`。沿用现有迁移和 UEN 唯一约束，通过 SQLite 完整性和外键检查。候选、复核、企业、协议 Job、请求记录及版本绑定均为空。现有业务 leads 库无写入。目录中的 C 分片条目只标记为 `official_page`，不声明已经完成官方 API 或 Schema 验证。[存储核验](../../oss/evidence/oss_01_5_023/store-provisioning.json) · [上轮范围与许可](OSS-01.5.2.2_WORKER_AUTHORIZATION_TRANSPORT_ACCEPTANCE_REPORT.md)
- 精确锁定新加坡 ACRA C 分片，`primary_ssic_code=23951`、`entity_type_description=Local Company`、`entity_status_description=Live Company`，下载方式为 Filtered Download。保留九字段顺序、原来源许可和候选权利。用途限内部研发、线索发现和人工复核。禁止 CRM 写入、CSV 导出、再分发，以及从登记信息自动确认实际生产或工厂。预算草案为 API 5 次、Poll 2 次、文件 1 次、总请求 6 次、文件 2 MiB、最多 20 行、至少间隔 13 秒、零重试、零费用。

## 原生审批与执行门禁

实际 Windows 对话框显示 C 分片范围、九字段、三个筛选、权利、留存、额度和首次版本发现规则，默认选择「否」。负责人确认后，原 Management 原子提交来源权利、数据范围和执行范围审阅决定，审计编号为 `43`、`44`、`45`。执行范围审阅仅记录限额及意图。取消及同一命令重放已在隔离测试中核验。[Owner 审阅回执](../../oss/evidence/oss_01_5_023/owner-review-receipt.json)

已实际打开并核验 Windows 最终执行预览窗口。预览分别显示范围审批、版本与 Schema 发现、执行授权与最终确认。当前版本与 Schema 均未发现，执行授权未签发，窗口只提供关闭入口。专用发送器通过原 `ProviderRegistry` 装配，保持关闭。当前阶段的发现与执行均不会自动发出请求。[执行门禁预览](../../oss/evidence/oss_01_5_023/execution-gate-preview.json) · [装配入口](../../../scripts/dev_acra_c_readiness.py) · [Worker 计划门禁](../../../src/verdantrock_leads/worker/service.py)

## 验证与保护

保留原 Owner `31d5cc98-770e-4e9d-ae15-114c393627d8`、原会话、历史 Run 和 Usage ID 1。真实桌面继续使用 SAFE_START。首次装配遇到运行锁后，核验同一 Windows 监听进程和本机只读 API 的 Worker、Scheduler 与会话状态，随后只加入禁用计划。27 个既有保护对象中 25 个 SHA256 一致，另外两个变动分别对应 Worker 新增一个禁用计划、Management 新增三条决定、一条幂等命令记录和四条审计。比对的旧记录全部保持原样。阶段内 ACRA HTTP、Initiate、Poll、CSV 下载、真实候选或 CRM 写入、新 Run 均为 0。D22 和正式库无写入。[回归核验](../../oss/evidence/oss_01_5_023/verification.json) · [Git 与保护快照](../../oss/evidence/oss_01_5_023/git-snapshot.json)

关联回归 149 项通过，最终定向验证 4 项通过，覆盖测试 19 项通过。保留首次 Windows SQLite 文件占用测试失败和修正后的结果。[关联回归](../../oss/evidence/oss_01_5_023/regression.xml) · [首次失败](../../oss/evidence/oss_01_5_023/initial-smoke.xml) · [最终定向复测](../../oss/evidence/oss_01_5_023/focused-final.xml)

生效前仍需独立核验首次官方版本和 Schema、签发试点专用执行授权及完成最终确认。若版本或字段结构不兼容，执行须停止。既有 OSS-01.5.2.2 和 LRI-02 结论保留。
