# OSS-01.5.2.6｜ACRA C 分片 CSV 留证与失败诊断验收

日期 2026-11-24（Asia/Shanghai）。工作区 DEV_LOCAL，分支 `main`，基线 `da99f8f4b417526aad25c5ca9f50497db986fe94`。本轮修复和验收限定于固定 C 分片 Filtered Download 的隔离回归。

## 1. 上轮 588 字节响应

上轮有一条 HTTP 200 文件 GET，收到了 588 字节。只读对照真实 DEV_LOCAL 协议库、Worker 账本和归档，任务在候选接收前以 `invalid_csv` 失败，协议任务的 `statistics_json` 为空，候选、登记观察、人工复核及正式企业计数均为 0。正式证据目录、上轮运行暂存和当前 DEV_LOCAL 工作区共检查 101 个文件，未发现匹配字节数的副本。原始字节、SHA256、行数、响应类型和实际 CSV 拒绝原因均无法确认，历史诊断为 **NOT EVALUATED**。

上轮的内存响应直接进入接收函数，拒绝前没有耐久留证。旧 `ingest_pinned_csv` 的宽泛 `ValueError` 分支也捕获继承该类的 `FilteredDownloadError`，导致投影、行、过滤、重复和字段类型等错误失去原码。Worker Provider 白名单随后将 `invalid_csv` 映射为 `provider_error`。上轮请求账本、原回执和历史结论保持原样。详见 [上轮验收](OSS-01.5.2.5_ACRA_FILTERED_DOWNLOAD_ACCEPTANCE_REPORT.md) 和 [响应核验](../../oss/evidence/oss_01_5_026/historical-file-investigation.json)。

## 2. 下载留证和候选提交

1. 固定 C 分片 Transport 仍只接受本次 Poll 签发的文件地址，沿用 TLS、账本预留、无代理、无重定向和无重试。HTTP 200 后有界读取完整响应，先校验字节数。2 MiB 整数边界可读取至 EOF，超过 2 MiB、声明长度无效或实际长度不符均终止处理，大文件只记录可证实的已读取或声明字节量。
2. 复用受保护路径检查和 Windows 当前用户 DPAPI。完整原始响应以加密封套独占写入绑定协议库同级的 `acra-c-file-evidence`，写入后 flush/fsync，再计算 SHA256。授权 DEV_LOCAL 路径位于 Git 忽略的 `data/`。文件地址以一次性 Execution ID 命名，无法覆盖原证据。路径、执行、计划、Snapshot、版本绑定、两个 Scope Hash、规范化 HTTP 状态、媒体类型、内容编码、时间、长度及到期时间随留证保存。签名下载 URL、凭据、企业记录均不进入诊断日志。
3. 读回解密核对长度、SHA256 和字节，再把对应安全清单写入任务统计，之后才交给解析器。保存、读回或摘要校验失败会停止候选处理。响应类型错误、格式错误和合法零行仍可留下完整的有界封套。候选提交失败保留诊断与已捕获封套，存在提交不确定性时维持 `needs_reconciliation`。
4. 保留固定九字段顺序、三项 EQ、UEN/SSIC 字符串、20 行和 2 MiB 上限、RightsGrant、候选隔离以及整批事务。复用现有注册观察映射和人工复核服务。合法 Header 加零行会完成零条候选并产生来源回执，零字节响应作为缺失 Header 拒绝。
5. 留存截止取已审范围和字段许可中较早者，封套读取在截止时拒绝。离线维护函数 `prune_expired` 只处理专用目录下的 UUID 封套，已在临时目录验证，真实运行前需将到期清理纳入运行安排。本轮未启用调度、未写真实留证目录、未改变业务库结构。

## 3. 诊断分类

| 错误码 | 判定 |
| --- | --- |
| `invalid_encoding` / `unsupported_encoding` | 正文无法按 UTF-8 严格解码，或 HTTP 内容编码超出当前接受范围 |
| `invalid_csv_syntax` / `invalid_header` | CSV 语法错，或缺失、空白、重复等无效 Header |
| `unsafe_projection` / `invalid_row_shape` | 固定字段集合或顺序不符，或某行列数不符 |
| `filter_unverified` | 三项 EQ 中任一不匹配，定位到具体固定字段 |
| `duplicate_uen` / `invalid_registry_row` | 重复 UEN，或登记标识、名称、文本值不合法 |
| `invalid_ssic` / `invalid_registry_date` | 行业代码格式或登记日期值无效 |
| `row_limit` / `file_size_limit` | 超过行数或文件字节上限 |
| `non_csv_response` / `invalid_content_length` | 响应为 JSON/HTML 等非 CSV 内容，或长度声明不合法 |
| `csv_evidence_unavailable` / `csv_evidence_mismatch` / `csv_evidence_expired` | 留证不可用、读回字节或摘要不符、或已超出留存期限 |
| `local_processing_error` | 本地候选提交或耐久记录失败，保留原有的安全对账边界 |

协议任务统计保留阶段、适用的物理行号、固定字段名、实际与预期列数、响应字节数和已知 SHA256。完整正文不可用时摘要留空。固定 C 分片 Worker 回执继续显示终态，同时将已知 CSV 拒绝码传到运行状态。

## 4. Scope Hash 与预算对账

| 值 | 定义和来源 |
| --- | --- |
| `ec937f7d0699fa006d327c8e8cd31645fa2b2adedf3de43524209a10e9546a19` | Owner 审阅范围，使用规范 UTF-8 JSON 对完整已审计划、身份、权限、字段、预算、路径及存储边界计算 |
| `813aa460eccdfd3e4e61a401a4fa13cdba8066c57f87e8250eeeacd73c2beeff` | Worker `TaskSpec` 的运行范围，历史回执的 `scope_hash`，按 `task_hash` 规则排除未提供的可选字段 |
| `b565702dce38d367dad4135d58f6a268eda66cfe330f5017e5345b995c3dd193` | 原 Snapshot 的版本绑定摘要，独立于上述两个范围摘要 |

三者分别重算或读取验证了真实 Management、Worker 和协议库中的对应值。两个范围摘要在授权验证时绑定一致。新固定 C 分片回执将两种 Scope Hash 分别标记；旧 `scope_hash` 和 `actual_requests` 语义与历史保留。[摘要核验](../../oss/evidence/oss_01_5_026/scope-hash-reconciliation.json)

唯一扣费计数来自 `canonical_usage` ID 2–6。首次 Metadata 是 ID 2。上轮下载执行的 1 次 Initiate、1 次 Poll、1 次下载前 Metadata 和 1 次文件 GET 分别对应 ID 3–6。镜像的四条 Worker 调用与四条协议调用一一对应，无额外额度消耗。累计 API 4/5、文件 1/1，余额 API 1、文件 0。历史收据的 `actual_requests=5` 表示累计预留量；新收据另列首次发现、执行 API 和文件预留、收到 HTTP 响应次数及余额。没有 HTTP 响应的预留仍消耗额度。原授权审计 48 已过期，原 Run 仍是终态。现有先预留、去重、防重发与不确定状态保护继续适用。[账本核验](../../oss/evidence/oss_01_5_026/request-count-reconciliation.json)

## 5. 测试、保护与结论

定向隔离回归 135 项通过，包含原 16 项冒烟用例，按独立用例计数。测试使用本地合成响应和临时数据库，断开测试进程的外部网络访问。覆盖 UTF-8/BOM、CRLF/LF、合法引号、缺失和错序 Header、三项过滤、编码、CSV 语法、非法字段、UEN 重复、20/21 行、2 MiB/超限、JSON/HTML、合法零行、空响应、留证和 SHA256 失败、事务回滚、Run 重放、版本漂移、预算及 Worker 回执。详见 [机器核验](../../oss/evidence/oss_01_5_026/verification.json) 与 [隔离回归](../../oss/evidence/oss_01_5_026/regression.xml)。

代码变更集中在 ACRA 文件传输、固定 C 分片 CSV 校验和留证、批处理接收，以及 Worker 的错误传递和回执计数。没有依赖或配置变更，没有新的公开路由，也没有改写历史回执、授权或版本快照。相关功能 `ACRA-FILTERED`、`ACRA-BATCH`、`SOURCE-ACRA`、`SOURCE-ACRA-RECEPTION`、`WORKER-AUTHORITY` 与 `WORKER-HISTORY` 仅追加本轮证据，正式权限及真实闭环状态保持。前后快照和文件清单见 [Git 与 DB 核验](../../oss/evidence/oss_01_5_026/git-snapshot.json)。

**本轮离线修复 PASS。** 上轮 588 字节内容和实际拒绝触发条件为 **NOT EVALUATED**。真实再次采集为 **BLOCKED**，旧授权已过期且文件额度为 0。本轮真实 API 请求、文件 GET、真实 Worker 启动、Scheduler、全局 Recover、真实 Run 和新真实候选均为 0，未签发新授权。

## 6. 下一阶段一次性授权建议

新执行须使用新 Execution ID 和独立 Owner 授权。当前阶段入口要求同一执行存在可验证的首次发现账本，禁止把旧快照或旧额度复制成新执行的消耗记录。按现有绑定契约核发新的首次发现和下载范围时，上限是 5 次 API（首次 Metadata 1、Initiate 1、Poll 最多 2、下载前 Metadata 1），文件 GET 最多 1 次，费用 0，间隔至少 13 秒。下载阶段本身最多 4 次 API。版本或 Schema 漂移、第二次 Poll 未就绪、账本异常或响应拒绝均停止，自动重试为 0。

维持 SG ACRA C 分片、Primary SSIC 23951、Local Company、Live Company、固定九字段、2 MiB、20 行、仅内部研究和人工复核。留证及观察不得超过现有上限 2026-12-24 13:55:39（Asia/Shanghai），或批准范围给出的更早日期。先验证新计划、真实 Owner 决定、版本绑定与到期清理，业务状态等待实际合法采集后验收。
