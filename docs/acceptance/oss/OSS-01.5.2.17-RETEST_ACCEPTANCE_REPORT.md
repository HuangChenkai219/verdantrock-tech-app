# OSS-01.5.2.17-RETEST｜ACRA C 解析修复与真实闭环复测

**解析及脱敏诊断通过定向测试。真实复测待本轮 Owner 执行授权。** 2026-11-28，北京时间。原有 [BLOCKED 验收](OSS-01.5.2.17_ACCEPTANCE_REPORT.md)保留。见[本轮机器核验](../../oss/evidence/oss_01_5_0217_retest/verification.json)。

## 运行条件与变更

- 实机验证原 RightsGrant 有效、未撤销，审阅到期为 2027-02-26 01:29:31 北京时间。复用原中国本机范围、九字段、留存期限与已验证 Owner 会话。UTC 日期已切换至 2026-11-28，本轮预检读到已用 0 次、共享额度余 6 次。
- 活动 Windows EXE 的 SHA256 与现行启动绑定一致。原生入口使用工作区 `.venv` Python 3.14.5，读取仓库内的修复版解析器和定向 Worker 源码。本轮改动为 Python 诊断，沿用现有 EXE。
- 固定九字段和三个筛选条件保持一致。次要 SSIC 代码和描述同时合法缺失时归一为空字段。未知标记、缺码而描述有内容、非五位数字代码及不合规内容仍拒绝。
- 在原文件调用回执上记录 CSV 编码、表头状态、列数、可确定总行数、物理拒绝行、拒绝字段及字符长度和格式布尔值。遇到结构损坏或行数超限时保留已观察下限，总行数留空。继续记录 CSV SHA256。诊断不保存字段原值，也不改变内容筛查或 DPAPI 留存条件。实现见 [CSV 校验](../../../src/verdantrock_leads/b2b_sources/acra/pinned_csv.py)与 [Worker 捕获](../../../src/verdantrock_leads/worker/observed_acra.py)。
- 82 个定向用例通过，另有 1 个结构计数用例通过。覆盖合法空值、已识别缺失标记、未知格式、BOM、空行、超限、表头校验、隐私拒绝、文件摘要、次要代码与描述配对，以及合成闭环的非零和合法零记录。首次隔离测试按预期在 `csv_structure` 缺失处失败，随后通过回归。

## 本轮真实结果

已打开现有主窗口的单次真实执行确认。截至本次记录，Management 尚无本轮授权，未启动新的定向 Worker。

| 项目 | 本轮记录 |
| --- | --- |
| 实际请求 | API 0，Poll 0，文件 GET 0 |
| 真实 CSV 与匹配企业数 | 未执行，企业数未知 |
| Metadata Before / After | 均未执行 |
| 文件检查点、Snapshot、SourceReceipt | 未生成 |
| CandidateReceipt | 未生成。无合法零记录回执 |
| 隔离候选入库与人工复核 | 新增 0，真实业务闭环未验收 |
| 正式企业库与 CRM | 写入 0 |
| 实际费用 | 0 |
| 运行状态 | `SAFE_START / WORKER_DISABLED`。Scheduler、全局 Recover 均未启动 |

本轮仍需原 Owner 在 Windows 主窗口批准一项新的单次执行。原生确认过期时可从同一入口重新打开。旧执行、历史账本和旧文件 GET 额度保留原样。授权后的真实结果及人工复核需要单独按实际记录追加。
