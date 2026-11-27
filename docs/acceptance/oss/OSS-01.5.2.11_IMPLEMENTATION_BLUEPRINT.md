# OSS-01.5.2.11｜ACRA C 双阶段版本绑定实施蓝图

2026-11-26。本文为实施设计。模式、表、字段和错误分类中标为“建议”的部分尚未落地。[Proposed ADR-0007](../../architecture/adr/0007-acra-c-observed-content-binding.md) · [架构基线](../../architecture/ARCHITECTURE_BASELINE.md) · [契约](../../architecture/CONTRACTS.md) · [数据治理](../../architecture/DATA_GOVERNANCE.md)

## 1. 当前代码和复用边界

| 路径 | 已核对的行为与实施接点 |
| --- | --- |
| [Metadata](../../../src/verdantrock_leads/worker/acra_metadata.py#L36) | `fingerprint_metadata` 验证数据集、CSV、53 列、九字段、列类型和映射，计算原文及结构 SHA。严格入口 `lock_metadata_snapshot` 在官方版本缺失时失败。当前 `discover` 独立预留一次 GET 并保存原文，保留这条旧路径。新模式复用解析与原始证据逻辑，前置观测由本次指定 Worker 执行，不复用旧发现回执。 |
| [版本授权](../../../src/verdantrock_leads/b2b_sources/acra/version_binding.py#L140) · [acra_batch0002](../../../acra_batch_migrations/versions/0002_versions.py) | `VersionAuthorization`、`fixed_hash`、`bind_versions`、`reserve_version_call` 绑定授权、阶段和调用。`version_calls` 可追到 `calls`，同阶段 Metadata 有去重。新模式增加 ACRA 专用阶段和记录，不能把后置观测伪装成同阶段重试或改写旧 `locked_hash`。 |
| [Provider](../../../src/verdantrock_leads/worker/acra_provider.py#L102) · [试点授权](../../../src/verdantrock_leads/worker/acra_pilot.py#L77) · [Worker 服务](../../../src/verdantrock_leads/worker/service.py#L184) · [执行循环](../../../src/verdantrock_leads/worker/runtime.py#L55) | `PilotAuthority.validate` 校验 Owner、审阅、两库、权利、范围；`PinnedPilotAuthority.validate` 和 `stage_pinned_acra_download` 现要求旧快照及同 Execution 已用一次 Metadata。增加新模式专用准入，保留旧前置条件。已有 `run_once(execution_id=...)` 不走全局 Recover，`claim` 领取指定键，`_checked` 和心跳绑定 Lease/Fencing。`lock_version` 一次写入，后续最终绑定另存。 |
| [批处理](../../../src/verdantrock_leads/b2b_sources/acra/batch_executor.py#L122) · [传输](../../../src/verdantrock_leads/b2b_sources/acra/filtered_transport.py#L196) · [证据](../../../src/verdantrock_leads/b2b_sources/acra/pinned_csv_evidence.py#L141) | 当前 pinned 顺序是 Initiate、Poll、文件前 Metadata 复核、GET、留证及接收。新路径把两次观测安排在 Initiate 前和文件检查点之后，复用请求体、状态处理和同一 Poll 短期 URL 围栏。现有 `validate_capture_projection` 先筛查允许留存的原文，`retain_response` 负责 DPAPI 和读回哈希校验，`prune_expired` 负责到期处理。 |
| [计量](../../../src/verdantrock_leads/multi_source/usage.py#L46) · [结算](../../../src/verdantrock_leads/worker/provider_accounting.py#L66) | `UsageLedger.reserve` 用 SQLite immediate 事务原子控制额度和时隙。`RequestAuthority.reserve` 先 `settle` 上一步；`finish` 记录 HTTP 结果，`_durable` 当前拒绝在非终态确认成功文件 GET，直接插入后置 GET 会触发 `unsafe_resume`。Worker 当前下载 Grant 对本次运行只允许一次 `acra_metadata`，首次 Metadata 走独立发现。新模式须在同一个 Run 的原子预留内分别约束前、后两个一次性阶段，并同时执行聚合上限。旧 Grant 继续保留原次数。 |
| [候选接收](../../../src/verdantrock_leads/b2b_sources/acra/batch.py#L290) · [复核服务](../../../src/verdantrock_leads/b2b_sources/acra/service.py#L149) · [登记复核门面](../../../src/verdantrock_leads/lead_collection/registration_review.py) | `ingest_pinned_csv` 校验同一原文，事务内调用 `RegisteredCodeService.stage`，后者沿用 UEN 去重、观察、`ReviewItem` 和 `ACRAAction`。旧 `registration_review` 写入口要求 CRM 权利，且 `promote` 可创建 Company。新模式应复用队列、命令幂等和审计数据模型，添加隔离候选专用、仅复核结果的窄入口，不转发旧权利判断或提升命令。正式 UI 接线和权限仍待实施验证。 |

历史证据分开使用。.24 证实响应及结构类型，.25 文件 GET 588 字节但 `invalid_csv` 且无当时原文，.26 确立留证和回执口径，.27 接入到期维护，.28 确认一次性范围及九字段留存，.29 新事实为官方字段缺失及历史用量。历史验收不随新模式改写。[.24](OSS-01.5.2.4_ACRA_METADATA_DISCOVERY_ACCEPTANCE_REPORT.md) · [.25](OSS-01.5.2.5_ACRA_FILTERED_DOWNLOAD_ACCEPTANCE_REPORT.md) · [.26](OSS-01.5.2.6_ACCEPTANCE_REPORT.md) · [.27](OSS-01.5.2.7_ACCEPTANCE_REPORT.md) · [.28](OSS-01.5.2.8_ACCEPTANCE_REPORT.md) · [.29](OSS-01.5.2.9_ACCEPTANCE_REPORT.md)

## 2. 授权、请求时序和指纹

1. **准备。** 单一 Windows Owner 通过现有身份审阅来源权利及许可版本、数据范围和字段、Worker 范围及预算，分别写三条决定。真实发送另受明确的新一次性执行授权约束，绑定 Operation ID、Plan ID、Execution ID、模式修订、Owner/Worker/库、权限与证据截止、固定投影和条件、准入目标、成本和状态限制。Owner Scope 摘要涵盖批准内容及被批准的 Worker TaskSpec Hash，后者用现有 `task_hash` 复算。核对真实运行计划与 Scope，禁止把两个摘要互换。原会话可用时复用，不重复登记或逐阶段弹窗。禁止常设授权、Scheduler、全局 Recover、D22、跨任务转移额度。
2. **前置 GET。** 申请前置唯一阶段票据，预留后发送。记录原始响应的 SHA、长度、HTTP 状态、接收 UTC、Dataset ID、名称、管理机构、CSV 格式、`lastUpdatedAt` 原值和 UTC、完整 53 列及九字段映射与指纹。有效视图落盘后锁住初始观测摘要。此锁保留至终点。
3. **交付。** 原 Initiate 一次、同作业 Poll 最多两次，使用本次就绪链接下载一次，延续 HTTPS/no proxy/no redirect。实际文件字节限长计数并算 SHA；先投影、权限及响应边界筛查，再加密留证、读回核验和完整 CSV 校验。严禁保存临时链接。通过后建立独立文件检查点，账本结算才放行后置 GET。
4. **后置 GET。** 预留单独阶段票据，同源取回 Metadata 并独立保存证据。比较身份、机构、格式、UTC 更新时间、结构、投影和发布指纹；通过后创建快照。每次发送前再核对当前 Owner 会话授权状态、Worker Authority、Lease、Fencing、许可、计量和限速。如果收到文件后授权到期则停止后置 GET 和接收。最坏 5 API + 1 文件，13 秒起始间隔，六次首尾至少 65 秒。旧 Poll 后复核只留旧模式，今后若增加第三次 Metadata 需要 6 API + 1 文件及新批准。

规范采用固定修订的 UTF-8 JSON。递归拒绝重复键、非有限数、非法编码和时区缺失或非法时间。对象键确定排序，数组顺序保持，使用精确标量语义和确定的数字表示，避免浮点舍入令不等值碰撞。在保存和哈希时均绑定规范修订；不得改变旧 `signature` 序列化。完整结构保留 `columnMetadata.order/map/metaMapping` 与其未知字段；投影保留原顺序、源列位置、映射、类型和元数据标识。动态更新时间独立于结构指纹。发布指纹覆盖数据集身份、机构、格式、更新时间 UTC、完整和投影哈希、可证的官方版本值，以及审核确认参与发布判断的属性。

| 分类 | 判定与行为 |
| --- | --- |
| 身份或机构漂移 | Dataset ID、名称、管理机构或格式不符时拒绝并记录差异类别 |
| 发布时间及其他相关属性 | UTC 时间变化，或同时间下版本、覆盖、弃用状态及其他相关属性有变化，阻断。不接受本地重绑定 |
| 完整 Schema 或业务投影 | 列数、顺序、类型、字段名、列映射或元数据 ID 变化，分别输出安全分类；任一影响结构即拒绝 |
| 未知属性 | 未被明确归类的新增、删除或变化默认阻断；已知描述性展示字段可按版本化分类允许，记录变化而非静默忽略 |
| 仅序列化差异 | 原文 SHA 变动但已审查语义相同、无其他变化，可以继续；保留两个原文 SHA 和比较证明 |

有效的前后观测只能提供窗口证据。相同 `lastUpdatedAt`、代理缓存、同秒发布、回退及服务端下载生成滞后均不能用本地散列消除。可选择保存合规响应中的 ETag（保留强弱标记）或 Last-Modified 作为辅助证据，无额外请求。协议未证明同发布绑定。

## 3. 快照模型及库边界

建议在现有 ACRA 协议库、`acra_batch0002` 之后增加 ACRA 专用增量存储，复用 `version_batches`／`version_calls` 键，避免重存原账本记录。Worker 库保持唯一权威，证据仍在绑定目录。候选库单独保存业务接收回执或复用经核实的事务表。实现前核对候选库回执原语；当前 `ingest_pinned_csv` 在函数返回时构造结果，不足以证明崩溃后甚至零记录时已提交。如现有表无等价唯一终态回执，仅在隔离候选库增加必要的接收回执记录，禁止借用正式库或创建第二数据权威。

| 类别 | 字段、来源和存放 |
| --- | --- |
| 原始响应 | 两次 Metadata 安全引用和各自 `metadata_before_sha256`／`metadata_after_sha256`，以及长度、状态、接收时间；受许可的原始字节单独保存。CSV 封套只存合规的响应原文，记录 `csv_sha256`、`csv_size_bytes`、`downloaded_at`、`evidence_expiry_at`。Meta 与 CSV 的有效期独立，CSV 期限取生效授权和字段权利中较早截止；摘要、回执和历史审计也按各自许可保留。 |
| 内容和计算 | 新 `snapshot_id`、`schema_revision`、`version_confidence`、`official_dataset_version`（可空）、`dataset_id`、`last_updated_at`（原始和 UTC）、`release_observation_sha256`、`full_schema_sha256`、`projection_schema_sha256`、`row_count`、原预观测锁引用、`binding_sha256`。两次指纹完整值随观测记录保留，对齐后的公共值可在快照按引用读取。 |
| 授权及调用 | `execution_id`、`operation_id`、Plan ID、`owner_scope_sha256`、`worker_scope_sha256`、`rights_grant_revision`、执行授权及三项审阅引用、Worker Authority、文件 `usage_id`，及前后 Metadata 与其余调用的有序 Use/Call ID 引用。Worker Lease Token 为内部执行验证，不进入普通审计。 |
| 收据 | `source_receipt` 按快照、版本绑定和账本生成。候选事务同期写入独立 `candidate_receipt` 并引用 SourceReceipt。最终回执聚合这两个链接；候选收据不回填不可变快照。用绑定库权限读取，禁止把企业原文、URL 签名或凭据写进普通日志或 Git。 |

快照键建议使用 ACRA 专用命名空间的不可混淆 ID，并强制 `(execution_id, file_call_id)` 和执行内快照唯一。幂等重放在原键下比较规范内容，相同只返回原记录，冲突冻结。绑定摘要以模式和修订分域，覆盖快照 ID、批准规则和授权引用、前后观测、文件身份、证据时效及原收据身份所需的调用引用；排除自身、由此派生的收据及可变展示、结算和清理状态，规避循环。源回执以绑定摘要为输入；候选回执仅追加关系。不得用内容哈希跨权限域共享原始证据。

## 4. 文件检查点与 UNKNOWN

### 正常顺序

1. 现有 `RequestAuthority`／`UsageLedger` 在发送前预留。按唯一 `(execution_id, phase, ordinal)` 关联原协议 Call ID 与唯一 Usage ID。若协议、账本或映射只提交了一边，停止并对账；禁止补建另一个票据重发。确认时隙和 Fencing 后才发送。
2. 文件成功返回后标记 HTTP 状态和字节数，原文先通过大小、字段／筛选权限和投影检查，限量算 SHA，使用现有 DPAPI 加密并安全读回验证。按受许可有效期校验封套路径和绑定。禁止根据 HTTP 成功直接确认业务成功。
3. 在 ACRA 协议库持久化一次性文件完成检查点，键为执行和文件 Call ID。内容包含原 Operation、Scope、唯一 Usage、响应结果、长度、SHA、封套引用、到期、验证状态及 Fencing 代次。协议库与 Worker 库不可跨库原子，阶段写入前后验证同一工作租约，旧代次残留记录只能被标记待核对，不能单独放行。
4. Worker 在自身受围栏事务内校验同一原 Call 和有效检查点、权限、Lease、Fencing，并幂等确认 `worker_provider_calls.acknowledged`；只有无其它未决请求才清除 `external_pending`。将 `_durable` 新分支限制于本模式，将“文件字节已受控取得”与“候选已提交”分开。
5. 以已结算的文件检查点为前置，单次预留并发出后置 GET。将两次证据和比较状态先安全落盘，再结算调用。候选接收采用 Worker Authority → 隔离候选库的固定锁序，复用 Worker 写门禁将原键的最终提交授权和 Fencing 固定在短时临界区。保证并发 Lease 接管与此接收授权互斥。候选事务内按 `(execution_id, binding_sha256)` 和唯一执行键读取或写入回执，提交前复核有效时间及代次，原子提交观察、候选、复核和回执。限时或无法保持此互斥时回滚候选事务并冻结，临界区内不做网络或证据文件 I/O。候选库与 Worker 库的提交仍是两个事务；Worker 确认失败后沿用既有 Target Receipt／UNKNOWN 原则和原键对账，无第二次 `persist`。

### 崩溃、恢复和并发

自动运行不中断时走正常顺序。冷启动仅允许对指定 Execution ID 只读核对已持久回执，禁止全局 Recover 或自动续发。若需要继续一个可证明**从未预留或发出**的后置阶段，必须使用原运行、有效原授权、通过接续门禁和新 Lease/Fencing，以及经人工对账明确放行的定向操作。授权过期、证据不可读或不能证明未发送时维持阻断。这个异常接续政策不增加正常执行的逐次确认。

| 中断位置 | 恢复依据及约束 |
| --- | --- |
| 文件成功，尚无检查点 | 只认原 Call、响应和可验封套。缺少持久证据进 UNKNOWN，保留原 Usage 与并发锁。没有封套不得从内存结果推断重发资格 |
| 封套已存，账本未结算 | 以原键核验封套、权限、响应、会话和哈希。能完整证明时，在定向对账中补写或确认原检查点并结算原 Usage；不能关联时保留 UNKNOWN |
| 检查点完成，后置 GET 未请求 | 查协议票据、唯一 Usage 映射及状态。明确没有票据且授权有效才可按上述规则定向接续，查询空缺或跨库落盘状态不明时不能直接发送 |
| 后置 GET 已发送，未收到响应 | UNKNOWN，原预留和账本锁保持。不重新 Initiate、Poll、GET 或换 Execution ID |
| 后置 GET 已返回，结果未落盘 | 可证明原响应已持久化并与同一 Call 对应时，只补本地比较及结算。缺少完整响应进入 UNKNOWN，不用历史 Metadata 替代 |
| 候选可能已提交，终态缺失 | 查询隔离候选库的原事务回执，包括零记录结果。确认后补终态，状态未知保留 UNKNOWN；绝不因查不到回执自动二次提交 |
| Lease 过期或旧 Worker 再写 | 拒绝旧代次确认、候选、终态。晚到 HTTP 可以记录在原调用，但不可确认检查点或恢复发送。跨库不可证明代次时冻结请求 |
| Worker 重启或重复 Execution ID | 同键同回执只返回已知状态；冲突拒绝。保留原 Operation、Execution、Usage、Lease/Fencing 语义和回执，不创建新 Run 替代 |

## 5. 候选与独立人工复核

流程为 Worker → 前置 Metadata → 原 Filtered Download → 文件检查点 → 后置 Metadata → Snapshot → 隔离候选 → 人工复核。在有效 Owner、Worker、RightsGrant、账本、证据期限及首尾指纹均验证后才进入候选事务。校验 53 列、固定九字段、UTF-8、长度、表头、行宽、三项过滤、日期、UEN 和不超过 20 行。CSV SHA 与读回字节严格相等。同批重复 UEN 拒绝，候选按现有关联和去重；合法零记录必须有九字段表头、快照和零行事务回执，空文件拒绝。禁止部分入库。

只复用隔离候选库及 `ReviewItem`／`ACRAAction`，复核结果只标记此登记观察的证据可用、拒绝或待补充，附人工操作者、证据、理由、修订和命令回执。读写绑定隔离候选库、来源目的权利和有效期，显式拒绝提升、CRM 或销售指令。复核通过也不触发正式公司、CRM、工厂、产品、产能、制造能力、销售及导出迁移。库内的数据和封套需要分别处理到期拒读与清理；现有封套清理不能视为候选留存已达标。候选读、复核和到期退出均纳入未来验收。[.28 留存范围](OSS-01.5.2.8_ACCEPTANCE_REPORT.md) · [现有 RightsGrant 和审批契约](../../architecture/DATA_GOVERNANCE.md)

## 6. 分段实施与验收

以下为五个中型工作包。只有 Phase A 的技术条件明确后推进 B/C，D 在 B/C 证据齐备后集成，E 做闭环，官方回复并行。

| 阶段 | 目标、文件与复用 | 实施、测试与验收 | 回滚、运行界限 |
| --- | --- | --- | --- |
| A 架构与数据模型 | 审阅 ADR，拟新增 ACRA 专用模型模块和在 `acra_batch0002` 后的独立增量迁移；调整 `version_binding.py` 专用模式，复用固定范围与规范序列化 | 立模式与可信度、预锁／最终绑定、唯一键和组合授权契约；跑规范向量、幂等冲突、严格旧版拒绝及历史读回。验收旧摘要、旧读路径不变 | 禁用新模式，保留增量记录；只迁移测试副本，不联网、不签发真实授权、不启动真实 Worker |
| B 双阶段观测 | `acra_metadata.py`、`version_binding.py`、`batch_executor.py`，复用 `FilteredDownloadClient`、现有 Metadata 结构校验和原文 SHA | 增加有序的前后阶段、差异分类、已有版本可空、配额和不降级。按 Metadata 矩阵与请求顺序验证，任何漂移时不产生快照成功回执 | 禁用专用阶段入口，旧下载前复核原样；模拟传输及临时协议库，合成授权和 Worker |
| C 持久检查点 | `provider_accounting.py`、`acra_pilot.py`、`acra_provider.py`、Worker `service.py/runtime.py` 的最小专用接线，复用原 `usage.py`、证据与 Lease/Fencing | 加入唯一文件检查点、原 Usage 确认、定向恢复；按故障窗口注入崩溃并冷启动。每次物理发送有唯一账本号，UNKNOWN 无重发，旧 Worker 拒绝 | 关闭定向发送，冻结未决键，保留证据和原账，按回执只读对账；测试版 DB、Worker 与模拟权限，不启用真实入口 |
| D 隔离候选和复核 | `batch.py`、ACRA `service.py/db.py`、隔离接收回执和窄 Review 门面，复用队列、事务写入及审核审计；候选库如需要才加增量迁移 | 先落实收据原子写与读取，再把快照和审计分别接入。覆盖合法空结果、重复、权限、过期、复核仅影响内部分级。候选正式业务表零写入 | 禁用接收及复核入口、保留历史回执和过期待处理状态；只写测试隔离候选库，不开 CRM 权利或真实 Worker |
| E 隔离集成及试点准备 | 扩展现有 Metadata、Pinned Download、Task5.2.4/5.2.9、Worker 与治理测试，检查受批准的 DEV_LOCAL 预检 | 回归覆盖预算、TTL、权限、Fencing、崩溃与重复；保留合成测试及历史真实证据分组；仅在 ADR、配额、真实授权、隔离和留存全通过后形成独立试点申请 | 默认关闭。无真实网络、操作授权、正式库或执行；未来真实试点单独批准，并有关闭入口和只读对账 |

下一阶段建议 **OSS-01.5.2.12｜快照契约与文件检查点隔离实施**。以 A、B、C 的模型及故障验证为首个可验收工作包，输出可在合成 Worker 中驱动的单次双阶段执行，暂不开通真实网络。后续 D/E 按接收回执和复核权限收口。已有解析、DPAPI、UsageLedger 和复核能力优先复用。如果遇到经验证的持续阻塞，优先评估成熟开放源码的本地复用，不引入无必要依赖或第三方远程服务。

## 7. 测试矩阵（计划）

| 域 | 用例 | 预期证据 |
| --- | --- | --- |
| Metadata | 前后完全一致；原文 SHA 变但结构语义不变 | 原文留证、比较结论可追，合法形成观测稳定状态 |
| Metadata | 时间变化；相同时间其他发布属性变；Dataset ID、机构、格式变化 | 安全分类，停止候选、不自动重绑 |
| Metadata | 列数、顺序、类型、业务投影变化；未知属性变化 | 精确差异分类，拒绝候选；旧严格版本保持 |
| Metadata | 重复键；无时区／非法时间；非法编码 | 在指纹或接受阶段前拒绝，保留合规诊断 |
| CSV | 合法、合法零记录；非法编码、错误 Header／列数；空文件 | 成功和零行事务独立收据，非法整批拒绝 |
| CSV | 超过 2 MiB、超过 20 行、UEN 重复、条件不符、摘要不符 | 无部分提交，不留无权原文 |
| Worker/账本 | 文件后崩溃、检查点失败、Usage 结算失败、DPAPI 读回失败 | 只有证据完备时确认原请求，无后续请求或重复预留 |
| Worker/账本 | 后置 Metadata 超时／UNKNOWN、HTTP 429、额度耗尽、授权过期 | 原预留和并发控制保留，停在对应边界，自动重试 0 |
| Worker/账本 | Worker 重启、重复 Execution ID、Lease 过期、旧 Worker Fencing | 仅定向只读恢复。同键幂等、旧围栏拒绝，无全局恢复 |
| 候选事务 | 重复提交、提交结果 UNKNOWN、零行崩溃恢复 | 原回执唯一，未知保持，无重复写入 |
| 数据治理 | 未授权字段、RightsGrant 过期、证据到期、CSV 日志泄露 | 拒绝字段／访问和过期读，日志仅安全摘要 |
| 数据治理 | 候选及人工复核通过后的正式主库、CRM、工厂和销售路径 | 正式库不写，复核无自动提升，审计独立，隔离存储到期行为可验 |
| 兼容性与真实闸口 | 旧严格版本缺失、其他 Provider、旧 Scope 和已结算账本；真实发送默认关闭 | 原有预期状态、文件和历史授权保持，当前阶段无真实请求 |

可复用的测试入口为 [Metadata](../../../tests/test_acra_c_metadata.py)、[试点下载](../../../tests/test_acra_c_pinned_download.py)、[传输](../../../tests/test_task5_2_4_filtered_transport.py)、[版本绑定](../../../tests/test_task5_2_9_versions.py)。本轮仅检查测试定义。异常注入与成功的合成执行仅证明本地机制。历史真实 Metadata 和一次被拒绝的文件 GET 单独归档，未来真实采集、候选质量和复核结果均待实测。

## 8. 风险及启动前置

- **官方语义**为 NOT CONFIRMED。无源端原子或历史版本证明，公开额度是否共享也待核验；保留严格模式和试点围栏。当日来源级上限若覆盖不了最坏 6 次外部请求，停止，不拆分规避。
- **跨库状态与回执**待实施。新增模式在证明文件和终态幂等、不确定状态和过期保护之前不可用，禁止自动回退旧下载。
- **留存及复核权限**待验证。校验候选库到期拒读和独立复核权限，再申请真实执行；不赋予 CRM 权利作为权限捷径。
- **真实试点**为 NOT EVALUATED。须先经过 Proposed ADR 审阅、合成回归、配置校验和独立新 Owner 授权。官方咨询未回复不阻碍蓝图审阅。不得从本文件自动启动任务。[正式验收](OSS-01.5.2.11_ACCEPTANCE_REPORT.md)
