# OSS-01.5.2.12｜ACRA 双阶段观测与文件检查点隔离实施验收

2026-11-26（Asia/Shanghai）。**隔离代码与合成验收 PASS。真实来源、正式候选事务和独立人工复核 NOT EVALUATED。** ADR-0007 已接受，仅覆盖 ACRA C 专用设计及隔离实施，不授予真实执行权限。[Accepted ADR-0007](../../architecture/adr/0007-acra-c-observed-content-binding.md) · [机器验证](../../oss/evidence/oss_01_5_0212/verification.json)

## 实施

| 工作包 | 本轮实现 |
| --- | --- |
| A 快照 | 新增 `acra_c_observed_v1`，默认无装配。只允许明确绑定的 C 分片 OfflineAcraTransport、合成授权及指定临时数据库。新模式的持久 Worker 绑定阻止冷启动回落旧 Provider。四级证据策略区分可接收与仅诊断，双阶段路径只生成 `observed_metadata_stable`。精确 JSON 数值、结构和投影指纹及原始 SHA 分开。快照用执行和文件调用键去重，数据库触发器拒绝覆盖和删除。 |
| B 双观测 | 复用 `fingerprint_metadata` 和 `FilteredDownloadClient`，检验 53 列和固定九字段。先 GET Metadata、锁定初始观测，再 Initiate、最多两次 Poll、一次 CSV GET。在文件检查点结算后单独保留后置 Metadata 才能比较并签出本地回执。有效时间、机构、身份、类型、顺序和未知发布属性变化触发拒绝。可识别 JSON 序列化差异。 |
| C 执行 | 复用 Worker Authority、Lease/Fencing、协议调用和唯一 UsageLedger。CSV 原文先检查大小、字段投影和授权筛选，再存到受控 DPAPI 封套并读回验证。检查点关联原 File Call、Usage、两个 Scope、SHA、状态、授权期限及围栏代次；原账本确认后才能预留后置 GET。跨库失败依原证据和回执对账。已预留或已发送且结果未知，保留 UNKNOWN、原执行键和原额度，禁止重发。 |

实现集中在 [观测与快照契约](../../../src/verdantrock_leads/b2b_sources/acra/observed_binding.py)、[合成 Worker 观测执行](../../../src/verdantrock_leads/worker/observed_acra.py)、[协议计量和阶段](../../../src/verdantrock_leads/b2b_sources/acra/version_binding.py)、[现有 Worker 领取与定向接续](../../../src/verdantrock_leads/worker/service.py)、[DPAPI CSV 留证](../../../src/verdantrock_leads/b2b_sources/acra/pinned_csv_evidence.py) 和 [003 增量迁移](../../../acra_batch_migrations/versions/0003_observed_c.py)。新表为 `observed_c_runs`、`observed_c_metadata`、`observed_c_files`、`observed_c_snapshots`。快照和 SourceReceipt 依据同一不可变绑定关联，候选契约回执明确 `committed=false`。迁移仅在显式选择的临时合成协议库中运行；原 `acra_batch0002` 路径和旧历史摘要保持兼容。

## 实际验证

- 合成成功路径包含六次传输及六个唯一 Usage。两个 Metadata 各自有回执，CSV SHA 对应认证封套，文件 Usage 在后置请求预留之前确认。测试时钟验证请求相邻开始至少 13 秒、全路径至少 65 秒。有效九列、零记录、非法投影及编码分别验证。候选库无写入。[合成验证](../../oss/evidence/oss_01_5_0212/synthetic-end-to-end-verification.json)
- 注入文件封套后崩溃、文件 Usage 未确认、已结算但后置 GET 未开始、后置 GET 已预约、超时、响应未持久化和快照成功但 Worker 回执丢失。过期 Lease 旧持有者不能写入。重新打开 Worker 使用同一 Execution ID，已知步骤仅补本地状态，未决后置请求保留 UNKNOWN。未发生再 Initiate、再下载或再消费原请求。[恢复验证](../../oss/evidence/oss_01_5_0212/checkpoint-recovery-verification.json)
- 三组合计 **151 项通过**，其中 30 项为新增观测测试。覆盖旧严格模式、独立 Metadata 发现、Pinned Download、Provider 账本、历史批次和迁移。首个失败及最终结果分别留存。旧 Windows 夹具使用短临时路径复测，FastAPI 旧用例因沙盒内本机回环初始化挂起，移出沙盒单独使用合成传输及临时库复测通过。真实 ACRA 请求、文件下载、Owner 授权及真实三库写入均为 0，未在真实工作区启动 Worker、Scheduler 或全局 Recover。[JUnit 回归](../../oss/evidence/oss_01_5_0212/regression.xml) · [首次失败](../../oss/evidence/oss_01_5_0212/initial-failure.xml) · [快照验证](../../oss/evidence/oss_01_5_0212/snapshot-contract-verification.json) · [迁移兼容](../../oss/evidence/oss_01_5_0212/migration-compatibility-verification.json)

Git HEAD、index 及预存改变经过前后比对。六项原 Accepted ADR 和 Architecture Baseline v1.0 未修改。ADR-0006 的基线批准 SHA 与工作区开始时不同，历史归档账本记录唯一差异为迁移实施计划链接，前后摘要可对应，本轮保留原状。受保护业务库、原 Owner 与授权文件均未写入。[变更与保护](../../oss/evidence/oss_01_5_0212/file-changes.json) · [归档账本](../platform/evidence/doc_archive_01/task-documents-ledger.json)

## 待续

正式隔离候选事务、真正的零记录接收回执、隔离复核权限与 UI、候选留存生命周期和真实传输尚待实施。公开来源的 API 与文件是否共享频率和每日额度仍 **NOT CONFIRMED**，真实试点需先核验来源额度和独立新授权。已补充英文咨询草稿中的请求计量与 UTC 日额度问题，未发送。[咨询草稿](OSS-01.5.2.11_DATA_GOV_SG_INQUIRY_DRAFT.md)

下一阶段建议 **OSS-01.5.2.13｜隔离候选事务、独立人工复核与真实试点预检**。本轮停止，等待负责人验收。
