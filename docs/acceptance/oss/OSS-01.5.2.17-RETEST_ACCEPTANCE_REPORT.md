# OSS-01.5.2.17-RETEST｜ACRA C 解析修复与真实闭环复测

**PASS。真实采集、3 条隔离候选入库、1 条 Owner 人工复核及重启读回均通过。** 2026-11-28，北京时间。原有 [BLOCKED 验收](OSS-01.5.2.17_ACCEPTANCE_REPORT.md)保留。见[本轮机器核验](../../oss/evidence/oss_01_5_0217_retest/verification.json)。

## 运行条件与变更

- 实机验证原 RightsGrant 有效、未撤销，审阅到期为 2027-02-26 01:29:31 北京时间。复用原中国本机范围、九字段、留存期限与已验证 Owner 会话。UTC 日期已切换至 2026-11-28，本轮预检读到已用 0 次、共享额度余 6 次。
- 活动 Windows EXE 的 SHA256 与现行启动绑定一致。原生入口使用工作区 `.venv` Python 3.14.5，读取仓库内的修复版解析器和定向 Worker 源码。本轮改动为 Python 诊断，沿用现有 EXE。
- 固定九字段和三个筛选条件保持一致。次要 SSIC 代码和描述同时合法缺失时归一为空字段。未知标记、缺码而描述有内容、非五位数字代码及不合规内容仍拒绝。
- 在原文件调用回执上记录 CSV 编码、表头状态、列数、可确定总行数、物理拒绝行、拒绝字段及字符长度和格式布尔值。遇到结构损坏或行数超限时保留已观察下限，总行数留空。继续记录 CSV SHA256。诊断不保存字段原值，也不改变内容筛查或 DPAPI 留存条件。实现见 [CSV 校验](../../../src/verdantrock_leads/b2b_sources/acra/pinned_csv.py)与 [Worker 捕获](../../../src/verdantrock_leads/worker/observed_acra.py)。
- 82 个定向用例通过，另有 1 个结构计数用例通过。覆盖合法空值、已识别缺失标记、未知格式、BOM、零记录、超限、表头校验、隐私拒绝、文件摘要、次要代码与描述配对，以及合成闭环的非零和合法零记录。首次隔离测试按预期在 `csv_structure` 缺失处失败，随后通过回归。

## 本轮真实结果

旧确认未产生授权或请求。Owner 在新打开的 Windows 原生确认框批准后，Management 于北京时间 14:21:26 写入单次授权。Plan、Operation 和 Execution 均为新标识。定向执行已完成，原 Run 和 Usage 行摘要不变。

| 请求阶段 | HTTP | 响应字节 |
| --- | ---: | ---: |
| 前置 Metadata | 200 | 12,865 |
| Initiate | 201 | 103 |
| Poll | 201 | 1,847 |
| CSV 文件 GET | 200 | 588 |
| 后置 Metadata | 200 | 12,865 |

| 项目 | 本轮记录 |
| --- | --- |
| 实际请求 | 4 次 API（含 1 次 Poll）和 1 次文件 GET。原 UsageLedger 全部结算。本机 UTC 日余 1 次 |
| 真实 CSV 与匹配企业数 | UTF-8，九字段表头和逐值校验通过，真实匹配 3 条 |
| Metadata Before / After | 两次观测一致 |
| 文件检查点、Snapshot、SourceReceipt | 检查点及回执已持久化，快照可信度为 `observed_metadata_stable` |
| CandidateReceipt | 已提交，引用与 Snapshot 和 SourceReceipt 一致 |
| 隔离候选入库与人工复核 | 首次入库 3 条，生成 3 个复核项。原 Owner 在主窗口提交 1 条，复核回执已持久化 |
| 正式企业库与 CRM | 写入 0 |
| 实际费用 | 0 |
| 运行状态 | 定向租约已清除，`external_pending=false`。重开后为 `SAFE_START / WORKER_DISABLED`，Scheduler、全局 Recover 均未启动 |

本轮 CSV SHA256 为 `d2155e7d6db57c15d807b8fe9ab65cdcc7c900c12dd15ef72a0ab3681f809626`，与上轮拒绝记录的摘要一致。同样的字节这次通过了固定投影、筛选和内容校验。入库记录中有 1 条的次要 SSIC 代码与描述都归一为空。企业内容和完整业务回执保存在本机。

实际关闭并重开 Windows 客户端后，核验新 SAFE_START 监听进程。以原 Owner 身份从本机回环 API 读回同次执行的 3 条候选、九字段详情及 1 条复核回执。复核回执、候选修订和当前复核状态一致。正式数据库及受保护的 CRM 库 SHA256 不变，候选和协议库完整性检查通过。
