# OSS-01.5.2.1｜DEV_LOCAL Owner 审批及 ACRA C 分片验收

2026-11-24（北京时间）。**真实闭环验收 BLOCKED。** 原真实 DEV_LOCAL 工作区、Owner、有效会话和安全桌面已核验。单 Owner 审阅事务及三条件版本绑定到候选暂存的隔离测试已实施。真实 ACRA Worker 传输和候选专用权利消费尚未接通。[机器核验](../../oss/evidence/oss_01_5_021/verification.json) · [授权包状态](../../oss/evidence/oss_01_5_021/authorization-bundle.json) · [来源回执](../../oss/evidence/oss_01_5_021/source-receipt.json) · [逐字段权利](../../oss/evidence/oss_01_5_021/field-rights.json)

## 真实工作区

登记指针 `data/test_tmp/windows-dev-local.json` 解析到 `data/test_tmp/d1_3_66709c82-9db4-4896-903c-546aa261a430`。`test_tmp` 是现有隔离开发工作区根目录。真实 Management 的 `bound_path` 和 Worker 的 `authority_path` 均指回该目录，原 Worker Authority `c7cc8a61-a438-4d6f-97a0-4fa16f7cfa26`，原 Owner UUID `31d5cc98-770e-4e9d-ae15-114c393627d8`。Windows 绑定匹配且仅一条有效会话。通过现有 DEV_LOCAL 安全入口打开固定桌面 EXE，Windows 返回实际窗口，回环健康信息确认 `SAFE_START / WORKER_DISABLED`，Scheduler 关闭。本机安全 API 和桌面是本轮可验证的实际运行范围，Worker 未启动。[工作区核验背景](../global-leads/GLOBAL-LEADS-ACCELERATION-07_CLOSEOUT_REPORT.md)

## 实施和实际验收范围

| 环节 | 结果 |
| --- | --- |
| 同一 Owner 三项决定 | **隔离通过**。现有 Management command journal 在同一事务分别写来源权利、数据范围和执行范围决定，分别记审计。校验现有 Windows Owner 会话、原库绑定、固定范围摘要和有效期。历史独立审批原样保留。真实工作区仅生成只读范围预览，无已签决定、无已建 Run，发送开关为 false。 |
| RightsGrant 和九字段 | 预览复用既有许可模型，将九列限定为登记观察和人工复核输入。业务事实仍为 `company_name`，试点草案拒绝 CRM 和 CSV 导出。提议观察留存 30 天，执行审阅有效期 30 分钟。字段适用范围和真实写入权须在接收门禁消费经确认的记录，正式权利仍 **NOT RUN**。 |
| 版本和暂存 | **隔离通过**。C 分片精确投影和三项 EQ 进入既有版本绑定、复核 metadata、同一次 Poll 下载、CSV SHA256、UEN 暂存和人工复核。通过注入响应验证，隔离模式的 synthetic 标记保持。原授权摘要和旧默认协议保持兼容。 |
| 实际 Worker 发送 | **BLOCKED**。原 Worker 仍只接 `OfflineAcraTransport`，现有 version_binding 旧直连门禁及 SyntheticTransport 保护继续生效。新增审阅命令只能产生不可执行决定。尚需按原 Worker 的 Authority 和 UsageLedger 消费审批，并在候选接收时验证九字段受限权利。 |
| 真实版本、HTTP、下载、解析、候选、人工复核 | **NOT RUN**。未创建实际执行、未签发 SourceReceipt、未访问数据 API 或下载 CSV。公开页面可确认分片及 2026-11-16 的页面更新日期。该日期未用于伪造 API release/version 或 Schema Hash。 |

[Owner 审阅入口](../../../scripts/dev_acra_c_pilot.py) · [版本绑定](../../../src/verdantrock_leads/b2b_sources/acra/version_binding.py) · [批执行](../../../src/verdantrock_leads/b2b_sources/acra/batch_executor.py) · [候选接收](../../../src/verdantrock_leads/b2b_sources/acra/batch.py)

## 许可、额度与保护

范围固定为新加坡 ACRA C 分片，九列，`primary_ssic_code=23951`、`entity_type_description=Local Company`、`entity_status_description=Live Company`。待审批上限为 7 次 API 请求、3 次 Poll、1 次文件请求、2 MiB、20 行和至少 13 秒间隔。既有版本化夹具执行器当前最多 2 次 Poll。仅含许可覆盖的非个人公司字段，要求署名，禁止背书暗示、第三方再分发或将登记属性作为生产/工厂/客户事实。[C 分片](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view) · [Filtered Download 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [开放数据许可](https://data.gov.sg/open-data-licence)

隔离测试与真实工作区前后指纹见机器记录。保留历史两条 queued Run、待对账 Run、Usage ID 1、原账户与会话、D22 和正式数据库。真实外部数据 API、文件请求及 Worker 执行均为 0。未读取旧 CSV，未改写历史验收、Git HEAD 或暂存区，未提交或推送。[隔离 JUnit](../../oss/evidence/oss_01_5_021/regression.xml)
