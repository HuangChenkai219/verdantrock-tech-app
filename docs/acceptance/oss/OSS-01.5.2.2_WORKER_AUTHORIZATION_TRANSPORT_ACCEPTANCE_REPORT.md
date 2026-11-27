# OSS-01.5.2.2｜ACRA C 分片 Worker 授权消费与传输接线

2026-11-24（北京时间）。**本轮验收 CONDITIONAL。** 单 Owner 审阅事务、九字段观察权利、指定 Worker 授权消费与模拟传输已接线。真实 DEV_LOCAL 尚无符合本次范围的试点计划、授权或版本与 Schema 绑定。最终真实执行确认保持禁用。[机器核验](../../oss/evidence/oss_01_5_022/verification.json) · [范围预览](../../oss/evidence/oss_01_5_022/authorization-preview.json) · [传输核验](../../oss/evidence/oss_01_5_022/worker-transport-verification.json) · [字段权利](../../oss/evidence/oss_01_5_022/field-rights-verification.json)

## DEV_LOCAL Owner 审阅

Windows 原生范围审阅入口复用已登记 Owner、当前 Windows 身份、有效会话与原 Management command journal。窗口显示来源和许可、C 分片、九列、三个筛选、用途、预算、留存和有效期。CRM、CSV 导出和第三方分发均拒绝。已有匹配计划及 Worker 授权时可预览唯一 `execution_id`，并由 Owner 主动点击记录范围审阅。三项决定及成功审计在同一事务提交，同一命令重复确认返回原回执，任一项失败回滚。窗口默认选择拒绝。[Owner 审阅入口](../../../scripts/dev_acra_c_pilot.py)

`desktop/scripts/launch-windows-dev.cmd acra-c-preview` 打开只读范围预览。具备匹配计划时，`scripts/dev_acra_c_pilot.py --owner-window --record-review --plan-id <ID>` 打开范围审阅操作。本轮以模拟对话结果验证确认与取消，实际 Windows 对话框和真实 Owner 确认均 **NOT RUN**。当前工作区无符合范围的计划，预览中的正式 `execution_id`、真实版本和 Schema Hash 保持空值。[Windows 启动入口](../../../desktop/scripts/launch-windows-dev.cmd)

## 字段权利及传输

- 在现有 `RightsGrant` 上限定登记观察权限。候选专用范围精确包含 `uen`、`entity_name`、`entity_type_description`、`entity_status_description`、`registration_incorporation_date`、`primary_ssic_code`、`primary_ssic_description`、`secondary_ssic_code`、`secondary_ssic_description`。三个 EQ 条件为 `23951`、`Local Company` 和 `Live Company`。观察用途限内部研发、线索发现和人工复核。范围草案有效期 30 分钟，观察留存上限 30 天。正式企业业务事实权限仍为 `company_name`。[字段权利模型](../../../src/verdantrock_leads/b2b_sources/acra/pilot_rights.py)
- 指定 Worker 在领取前从 Management 读取独立决定，校验命令摘要、Owner 与会话、执行 ID、Worker Authority、计划范围、单次 Worker 授权及隔离协议库和候选库路径。缺项、撤销、过期或范围漂移均拒绝。原 Worker 保有 UsageLedger、租约、fencing 和回执，专用注册表拒绝无 ID 领取及 Scheduler。[授权消费](../../../src/verdantrock_leads/worker/acra_pilot.py) · [Worker 领取](../../../src/verdantrock_leads/worker/service.py)
- `ProviderRegistry.for_acra_c_pilot` 装配现有 Provider 和受限 `FilteredDownloadTransport`，复用原 `FilteredDownloadClient` 与版本绑定。专用传输只接受官方 C 分片固定请求和同次 Poll 返回的文件链接，先核对 Worker 请求预留，使用 TLS 验证并禁止重定向、重试与环境代理。真实适配分支保持关闭。默认 `SAFE_START / WORKER_DISABLED`，普通离线传输继续可用。[Provider 注册](../../../src/verdantrock_leads/worker/acra_provider.py) · [版本绑定](../../../src/verdantrock_leads/b2b_sources/acra/version_binding.py)
- 上限收紧为 5 次 API 请求（含最多 2 次 Poll）、1 次文件请求、合计 6 次，CSV 上限 2 MiB、最多 20 行、真实请求至少间隔 13 秒、零费用、零重试。隔离测试覆盖第二次 Poll 成功及两次均未就绪，后者保留等待状态，禁止自动补跑。首次端到端测试发现 Schema 序列化导致投影顺序不同，修复后按固定顺序验证请求。[原传输协议](../../../src/verdantrock_leads/b2b_sources/acra/filtered_transport.py)

## 验证和数据保护

隔离端到端使用现有 Worker、版本绑定、账本及候选复核模型。普通模拟响应走 5 个请求步骤，双 Poll 就绪走 6 步，双 Poll 未就绪走 4 步且不下载。成功路径生成一条合成候选与复核记录，重复执行无第二次请求。最终回归 **147 项通过**，补充定向测试 14 项通过，覆盖门禁测试 19 项通过。首次广泛回归的失败来自旧测试仅预期旧授权校验，实际由 `worker_execution_required` 更早拒绝。独立复测通过，保留直接联网与旧授权分别拒绝的断言及零传输检查。[最终回归](../../oss/evidence/oss_01_5_022/regression.xml) · [首次回归](../../oss/evidence/oss_01_5_022/regression-first-run.xml) · [补充定向](../../oss/evidence/oss_01_5_022/targeted-final.xml) · [独立复测](../../oss/evidence/oss_01_5_022/independent-retest.xml)

原 DEV_LOCAL Owner `31d5cc98-770e-4e9d-ae15-114c393627d8`、有效会话、Worker Authority、两条 queued Run、待对账 Run 和 Usage ID 1 只读核验一致。D22 与正式库纳入 27 个保护对象的前后指纹比较。真实审批、真实 Run、实际 Worker 执行、外部 HTTP、CSV 下载和真实候选写入均为 0。历史结论及 Git 暂存区保留。[保护核验](../../oss/evidence/oss_01_5_022/verification.json)

## 剩余条件

正式 DEV_LOCAL 缺少经核验的试点计划、候选与协议库装配，以及真实版本和 Schema 指纹。范围审阅入口可以记录三项决定，最终真实执行确认、单次发送部署及原生实机验收仍待完成。完成这些条件后，由负责人在真实 DEV_LOCAL 确认；本轮保持真实发送关闭。OSS-01.5.2.1 和 LRI-02 的历史结论保持原样。
