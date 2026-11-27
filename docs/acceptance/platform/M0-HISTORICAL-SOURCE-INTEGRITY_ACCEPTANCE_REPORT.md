# M0-HISTORICAL-SOURCE-INTEGRITY-RECONCILIATION 历史源码指纹专项对账验收

**验收结论：CONDITIONAL。** 78/78份源码逐一核验，全部归入A类，确认在前序治理任务开始前已偏离历史指纹。专项起止摘要一致。4份当前版本仅能追溯到归档快照，直接修改来源未确定。5份历史预期指纹未在本地可达Git对象中复现。前序治理及业务验收沿用各自原结论。

## 范围与历史保护基线

范围由前序历史完整性结果的78条业务源码失败项确定，并逐一关联旧清单的209份业务源码指纹。78份含Python 48、TSX 28、TypeScript 2，全部受Git跟踪且存在HEAD版本。历史清单首见于2026-10-18 19:31:28（+08:00）的D1.4-B提交 `36d566a27d36eb3e06f6a2b8e8c5758c246dd353`。提交时间是清单可验证的记录点，独立生成时间未取得。清单映射与首见提交一致。逐个读取该提交的源码对象，71份精确复现预期字节，2份经CRLF重建精确复现预期摘要，另5份在当前8个可达提交内均未找到对应对象或CRLF重建。CRLF匹配仅证明特定字节表示与指纹一致。详见[历史清单](../../coverage/protection-baseline.json)及[同代验收](../d-series/D1_4B_ACCEPTANCE.md)。

## 前序与本专项的摘要

78份历史预期值均与前序治理开始快照不同。前序核验扫描4518份对象，变化清单无上述78条路径，缺失清单为空，因此以已存开始摘要和结束差异清单推导前序结束摘要。没有独立的前序结束逐文件摘要表。专项开始和结束均重新计算实际字节SHA256。A 78，B/C/D/E各0。A表示已经确认是治理任务之前的差异，仍可有具体来源不明的条目。详细结果见[逐文件CSV](evidence/m0_historical_source_integrity/source-reconciliation.csv)、[机器可读记录](evidence/m0_historical_source_integrity/source-reconciliation.json)及[验证记录](evidence/m0_historical_source_integrity/verification.json)。

前序证据为[M0治理验收](M0-BASELINE-GOVERNANCE_ACCEPTANCE_REPORT.md)、[前序开始快照](evidence/m0_baseline_governance/before.json)、[前序末次差异清单](evidence/m0_baseline_governance/verification.json)及[历史检查失败记录](evidence/m0_baseline_governance/historical-integrity.json)。保留原文件，按各自检查范围使用。

## Git与归档溯源

- 48份当前摘要在本地Git历史可复现，均对应HEAD，30份匹配原始blob字节，18份匹配CRLF重建。首次可见的对应版本分布于2026-10-23（31份）、10-25（3份）、11-11（8份）、11-15（6份）的提交。提交记录提供可见时间，实际编辑时刻未知。
- 26份当前摘要与HEAD不符且未在可达Git对象中匹配。逐路径与LRI-01开始及结束记录对应，当前摘要等于明确记录的结束摘要，起始摘要不同。形成窗口为2026-11-17 14:59:07至11-18 04:19:51 UTC，精确修改时刻未知。见[LRI-01开始快照](../lead-collection/evidence/lri_01/baseline.json)和[末次核验](../lead-collection/evidence/lri_01/final-integrity.json)。
- 4份当前摘要与HEAD不符，已在DOC-ARCHIVE-01开始快照出现，直接修改来源与产生时间未确定。路径为 `CustOverviewPage.tsx`、`AccountPage.tsx`、`LeadsSettingsPage.tsx`、`NotificationsPage.tsx`。见[归档开始快照](evidence/doc_archive_01/baseline.json)。
- 5份旧预期值未复现，涉及 `ConnectedDatabasePage.tsx`、`connection.tsx`、`desktop/src/api/contracts.ts`、`lead_collection/service.py`、`management/service.py`。保留旧预期值和本地对象核验结果，无法确认由哪份当时工作区版本生成。可达提交范围不保证包含历史未提交内容。

## 专项保护与归档

专项开始记录工作区与索引摘要、已有文件路径和字节摘要，末次逐项复核。业务源码、测试、数据库、配置、历史证据、总基线1.3与功能目录按原摘要保留。现有文件授权差异限于统一catalog及生成INDEX的本任务登记。新增本报告及独立CSV、JSON和验证证据。报告文件名采用负责人指定名称，目录沿用平台分类，索引保留完整任务ID。由于专项只读范围，功能覆盖映射与生成快照维持原样，新增报告和INDEX的新摘要未登记到功能覆盖目录，全量动态覆盖门禁未运行。分支、HEAD、暂存、路径摘要和检查命令见[专项起始快照](evidence/m0_historical_source_integrity/audit-start.json)及[最终完整性核验](evidence/m0_historical_source_integrity/verification.json)。完成后停止，等待负责人审阅。
