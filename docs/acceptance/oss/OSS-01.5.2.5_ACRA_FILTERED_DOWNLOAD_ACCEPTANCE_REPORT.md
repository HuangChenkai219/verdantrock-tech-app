# OSS-01.5.2.5｜ACRA C 分片真实下载与候选入库验收

2026-11-24（北京时间）。**真实闭环 BLOCKED。** 经 DEV_LOCAL Owner 在 Windows 原生窗口批准，原 Worker 定向领取执行 `71b00958-bef4-5a08-b557-600c55e11631`。真实 Filtered Download 已收到 HTTP 200 和完整的 588 字节响应，整批 CSV 在候选提交前因 `invalid_csv` 被拒绝。真实候选和人工复核写入均为 0。[机器核验](../../oss/evidence/oss_01_5_025/verification.json) · [真实请求账本](../../oss/evidence/oss_01_5_025/request-ledger.json)

## 真实执行与预算

DEV_LOCAL 重新核验原 Owner 会话、审阅 43、44、45、原计划 `77954473-28b2-5b8d-8875-dbf16b5157aa`、Scope SHA256、先前 Metadata Usage ID 2 与锁定快照 `b3fa1c06-c09f-569b-9b4b-ae976a3ca739`。单次下载授权使用新 Owner 审计 `48`，原 Metadata 授权只作历史证据。只有指定 Run 被领取，普通计划仍停用，未启动 Scheduler 或全局 Recover。[上轮快照](OSS-01.5.2.4_ACRA_METADATA_DISCOVERY_ACCEPTANCE_REPORT.md)

| 本轮操作 | 次数 | HTTP | 响应字节 |
| --- | ---: | ---: | ---: |
| Initiate | 1 | 201 | 103 |
| Poll | 1 | 201 | 1,897 |
| 下载前 Metadata 复核 | 1 | 200 | 12,865 |
| 文件 GET | 1 | 200 | 588 |

下载前的 C 分片身份、53 列及九字段指纹、官方更新时间全部匹配，原版本绑定未改，官方独立 Dataset Version 仍未提供。加上先前 Metadata，累计用掉 4 次 API、1 次文件请求，剩余 1 次 API、0 次文件请求。发生拒绝后即停止。没有再次 Initiate、Poll 或下载。

## CSV 拒绝与写入边界

阻塞位于 [严格候选接收校验](../../../src/verdantrock_leads/b2b_sources/acra/batch.py) 的 `ingest_pinned_csv`。实机版本将字段顺序、行值和其他 CSV 校验错误归一为 `invalid_csv`。现有回执不足以区分实际违反了哪一个规则。本次响应只在内存中处理，拒绝发生在 CSV 哈希与行数回执写入之前，因此实际 CSV SHA256、实际行数均为 **NOT EVALUATED**，SourceReceipt 未签发。真实库只读回查确认候选、观察、复核及正式企业行均为 0。[CSV 核验](../../oss/evidence/oss_01_5_025/csv-verification.json) · [SourceReceipt 状态](../../oss/evidence/oss_01_5_025/source-receipt.json) · [候选及复核核验](../../oss/evidence/oss_01_5_025/candidate-and-review-verification.json)

最小修正已加入源码。完整文件返回后先记录字节数和 SHA256，再解析；保留 `unsafe_projection`、`filter_unverified`、`duplicate_uen`、`row_limit` 等具体拒绝码。规则与事务边界继续生效。该修正仅作隔离验证，未用已消费的授权重试。若未来获准另做试点，应先使用这版拒绝诊断定位原始分歧，保留固定投影、筛选、权限和整批回滚。

## 隔离验证和工作区保护

定向回归 50 项、Worker 回归 54 项、诊断修正回归 7 项均通过，套件包含重叠用例。覆盖合法下载、Metadata 身份与 Schema 漂移、头部、筛选、字节和行数、UEN 重复、授权过期、额度不足、双 Poll 等待、重放、网络失败及候选事务回滚。首次隔离失败源于 Worker 将绑定指纹与发布时间直接比较，已在真实执行前修正。[首次隔离结果](../../oss/evidence/oss_01_5_025/focus.xml) · [定向回归](../../oss/evidence/oss_01_5_025/final.xml) · [Worker 回归](../../oss/evidence/oss_01_5_025/worker-verified.xml) · [诊断回归](../../oss/evidence/oss_01_5_025/diagnostics-final.xml)

D22、正式库、原 Owner 与 Session、已有 queued Run、待对账 Run 和 Usage ID 1 保持原样。旧计划的例行运行时间戳变化仅限本试点。Git HEAD、暂存区和既有未提交成果保持；无提交或推送。[保护证据](../../oss/evidence/oss_01_5_025/git-snapshot.json)
