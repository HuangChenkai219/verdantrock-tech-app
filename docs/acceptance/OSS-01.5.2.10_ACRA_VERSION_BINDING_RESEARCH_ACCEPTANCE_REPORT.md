# OSS-01.5.2.10｜ACRA C 数据集版本绑定机制调查与替代方案设计

核验日期为 2026-11-25（北京时间）。

**验收结论为 RESEARCH_PARTIAL。** 已定位 OSS-01.5.2.9 的阻塞，完成公开文档调查和四种方案比较。官方可选历史版本、历史 CSV 获取和下载原子绑定仍待确认。推荐将双阶段观测与内容快照提交架构审阅。本报告不签发真实下载授权。

## 1. 现状与阻塞

OSS-01.5.2.9 对 ACRA C 分片 `d_c0650f23e94c42e7a20921f4c5b75c24` 完成一次 HTTP 200 Metadata GET。只读复算确认原始响应为 12,865 字节，SHA256 为 `6f7c89be632c46536c296398458da61c0610b9bb8e32cc8a07183932aaa7e075`。响应的 `lastUpdatedAt` 为 `2026-11-16T10:11:01+08:00`，完整列序为 53 列，正式验收确认九字段投影通过。原文的 `data` 对象没有 `datasetVersion` 或 `version`。历史 Usage ID 7 已消耗一次 Metadata，账本当时余 API 4 次、文件 GET 1 次。版本绑定返回 `metadata_dataset_version_missing`，预览为 `PREVIEW_BLOCKED`，`snapshot_id`、`binding_sha256`、`authorization_id` 均为空，`can_execute=false`。该轮 Initiate、Poll、文件 GET、候选入库及 CRM 写入均为零。[.29 正式验收](oss/OSS-01.5.2.9_ACCEPTANCE_REPORT.md) · [原始响应](../oss/evidence/oss_01_5_029/raw-metadata-response.json) · [历史账本](../oss/evidence/oss_01_5_029/request-ledger.json) · [下载预览](../oss/evidence/oss_01_5_029/download-authorization-preview.json)

## 2. 官方 Metadata 和发布身份

| 核验项 | 官方公开文档及现有证据 |
| --- | --- |
| Metadata v2 | `GET /v2/public/api/datasets/{datasetId}/metadata` 的公开 200 结构列出 `code`、`data`、`errorMsg`，数据字段包括 `datasetId`、`createdAt`、`name`、`format`、`lastUpdatedAt`、`managedBy`、`coverageStart`、`coverageEnd` 和 `columnMetadata` 的 `order`、`map`、`metaMapping`。列描述包括名称、标题、类型、索引。规范及 .29 留存样本均没有独立数据集版本；实响应可含规范示例未枚举的属性。公开目录的 `datasetId` 标识数据集，路径 `v2` 和下载路径 `v1` 标识接口。OpenAPI 规范 `3.0.3` 及文档 `info.version` `1.0.11` 属于文档和接口描述。[Metadata 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata) · [公开数据集目录 API](https://guide.data.gov.sg/developer-guide/dataset-apis/list-all-datasets) · [.24 规范核验](oss/OSS-01.5.2.4_ACRA_METADATA_DISCOVERY_ACCEPTANCE_REPORT.md) |
| 文件导入时间 | 官方说明文件型数据集的 Last updated 反映平台实际导入时间，单改标题或描述不刷新该时间。数据覆盖日期另有含义。现有 `lastUpdatedAt` 可作为观测发布状态的一项证据。API 值与历史条目的强一致性、时间唯一性、单调性、回退和变更可见延迟均为 **NOT CONFIRMED**。[更新时间说明](https://guide.data.gov.sg/user-guide/for-data-consumers/understanding-a-datasets-update-information) |
| 其他版本信息 | 官方数据所有者 Write APIs 的最新导入状态示例含 `version`，接口需要数据管理机构的管理员凭据。公开消费者能否获得等价标识、该值是否不可变、能否用于 Filtered Download 绑定均为 **NOT CONFIRMED**。本轮只读文档。[数据所有者 Write APIs](https://guide.data.gov.sg/user-guide/for-data-owners/write-apis) |

## 3. See history

官方说明表格和地理空间数据集的网页历史功能可以展示导入时间。本次查阅的公开消费者 API 目录没有列出历史查询或下载接口。是否存在正式支持的公开 History API、可下载历史文件、历史条目或文件的唯一标识、历史条目到某次过滤 CSV 的确定性关联，以及可按历史条目锁定下载，均为 **NOT CONFIRMED**。网页历史可作为发布轨迹的补充证据。未访问实际数据集页面、网页内部请求或任何数据 API。[更新时间及 See history 指南](https://guide.data.gov.sg/user-guide/for-data-consumers/understanding-a-datasets-update-information) · [历史功能发布说明](https://guide.data.gov.sg/whats-new/release-notes-september-2025) · [消费者 Dataset APIs 目录](https://guide.data.gov.sg/developer-guide/dataset-apis)

## 4. Initiate、Poll 与文件标识

公开 v1 下载协议定义 Initiate 和 Poll 两个 GET。两者使用数据集 ID，过滤下载请求体传入 `columnNames` 和 `filters`。文档给出的 Initiate 结果为消息，Poll 给出状态及就绪时的 URL。已审阅的公开契约没有公布按历史版本、导入时间、Metadata Token 或摘要指定下载的参数，也没有公布可跨步骤核对的作业 ID、发布 ID 或文件校验和。先 Initiate、再 Poll 取得链接是文档支持的步骤；调用间同一物理作业的强关联、同一发布的一致性、临时 URL 的稳定文件身份及可复用性、文件 GET 上 `ETag` 或 `Last-Modified` 的可用性均为 **NOT CONFIRMED**。历史 .25 留存只确认文件 HTTP 200、588 字节及 `invalid_csv`，缺少原始字节和可核对的文件标识。[官方下载协议](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [.25 真实下载验收](oss/OSS-01.5.2.5_ACRA_FILTERED_DOWNLOAD_ACCEPTANCE_REPORT.md) · [.26 原响应调查](oss/OSS-01.5.2.6_ACCEPTANCE_REPORT.md)

未来可将同一次 GET 已返回的 `ETag` 和 `Last-Modified` 记录为可选表示验证信息，附来源和表征范围。ETag 是不透明值，应保留强弱标记，不推断其为内容哈希。Last-Modified 描述选定表示的修改时间，无法替代数据集发布标识。只保留经审查的响应头字段，不留签发 URL、查询签名或凭据。预算之外不探测 HEAD，也不借条件 GET 重试。[RFC 9110 §8.8](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8)

## 5. 当前实现与影响范围

| 环节 | 实际行为及约束 |
| --- | --- |
| Owner、TaskSpec、Worker | `PilotAuthority.validate` 核验 DEV_LOCAL Owner、有效会话、三项审阅、工作区、用途和范围。`PinnedPilotAuthority.validate` 另外核对下载授权、精确快照和限额。`stage_pinned_acra_download` 要求匹配既有发现与额度；`Worker.run_once(execution_id=...)` 定向领取，按原 Lease、Fencing 和回执运行。Owner Scope 对业务审阅内容取指纹，Worker Scope 对 TaskSpec 取哈希；两者需通过计划、执行、授权和目标关联核验，不能相互代换。[acra_pilot.py](../../src/verdantrock_leads/worker/acra_pilot.py#L77) · [service.py](../../src/verdantrock_leads/worker/service.py#L184) · [runtime.py](../../src/verdantrock_leads/worker/runtime.py#L55) · [历史双范围核验](../oss/evidence/oss_01_5_029/scope-verification.json) |
| Discovery 与阻塞点 | `discover` 在 GET 前核验授权及原子预留，留存响应后交给 `fingerprint_metadata` 和 `lock_metadata_snapshot`。前者计算原文与 Schema 指纹，分别读可选 Dataset Version 和更新时间。后者在 `require_dataset_version=True` 且官方字段为空时抛出 `metadata_dataset_version_missing`，早于成功绑定事务。身份、格式、列数、列类型、顺序或映射不合、时间不合法、授权／账本匹配失败、响应不合格、阶段不合或已锁定也会阻止成功绑定。保留原文和已耗账本，不能用原文文件存在推断快照已提交。[acra_metadata.py](../../src/verdantrock_leads/worker/acra_metadata.py#L36) · [锁定入口](../../src/verdantrock_leads/worker/acra_metadata.py#L115) · [调用入口](../../scripts/dev_acra_c_metadata.py) |
| 版本模型与存储 | `VersionAuthorization` 的 `acra_versions_v1` 契约会锁定范围和版本，`fixed_hash`、`bind_versions` 和 `reserve_version_call` 约束选集、阶段、额度、调用及后续复核。`acra_batch0002` 以 `version_batches` 保存授权、阶段、锁定摘要与计划，`version_selections` 保存首个与复核 Schema，`version_calls` 关联协议调用。严格 Metadata 路径把 `dataset_version`、时间、Schema 和本地绑定摘要分开。旧 `source_version` 在历史路径可承载从更新时间归一化的值或内部锁值，不能据命名将其当成官方发布 ID。现有授权与阶段校验可扩展，但未提供通用的可信度类型或下载后独立证明接口。[version_binding.py](../../src/verdantrock_leads/b2b_sources/acra/version_binding.py) · [0002_versions.py](../../acra_batch_migrations/versions/0002_versions.py) |
| 下载、证据和暂存 | `execute_batch` 依次完成 Initiate、Poll、下载前 Metadata 复核、文件 GET、受控留证、解析和候选事务，复核项含身份、53 列结构、九字段、更新时间及已绑定版本。后续试点使用 `validate_capture_projection` 先核对拟留存响应，拒绝时仅记录获准诊断与实际摘要。可留存的响应通过绑定协议库的专用目录加密保存，`ingest_pinned_csv` 负责候选接收。复用 `FilteredDownloadClient` 和同一次 Poll 委派的短期链接。当前没有下载后 Metadata 步骤。[batch_executor.py](../../src/verdantrock_leads/b2b_sources/acra/batch_executor.py#L122) · [filtered_transport.py](../../src/verdantrock_leads/b2b_sources/acra/filtered_transport.py#L196) · [pinned_csv_evidence.py](../../src/verdantrock_leads/b2b_sources/acra/pinned_csv_evidence.py#L141) · [batch.py](../../src/verdantrock_leads/b2b_sources/acra/batch.py#L290) |
| 账本和恢复 | `RequestAuthority.reserve` 每次发送前调用 `settle`，上一请求需有持久协议检查点。现行 `_durable` 对成功文件 GET 的非终态返回否；简单追加下载后 Metadata 会触发 `unsafe_resume`。增加经 Fencing 校验的“已完成文件暂存”检查点后，才有依据结算文件请求并预留最后一次 GET；业务写入仍需独立终态回执。Worker 的 `lock_version` 需继续维持单次锁定。原 UsageLedger 保持唯一，镜像协议调用不可再算为新的物理请求。[provider_accounting.py](../../src/verdantrock_leads/worker/provider_accounting.py#L66) · [usage.py](../../src/verdantrock_leads/multi_source/usage.py#L46) · [Worker 版本锁](../../src/verdantrock_leads/worker/service.py#L586) |

源码审阅覆盖 `test_schema_hashes_keep_unknown_structure_and_exclude_data_timestamps`、`test_worker_metadata_get_is_reserved_once_and_never_creates_run`、`test_documented_get_body_and_independent_call_ledger`、`test_poll_limit_and_request_budget_are_claimed_before_http`、`test_locked_version_drift_stops_before_csv_and_never_rebinds` 及定向执行与到期留证测试。它们覆盖现有契约；本轮未执行这些测试。[Metadata 测试](../../tests/test_acra_c_metadata.py) · [传输测试](../../tests/test_task5_2_4_filtered_transport.py) · [历史版本测试](../../tests/test_task5_2_9_versions.py) · [试点下载测试](../../tests/test_acra_c_pinned_download.py)

## 6. 四种方案比较

| 维度 | A 官方独立版本标识 | B 历史导入与存档 | C 本地双阶段校验 | D 官方确认 |
| --- | --- | --- | --- | --- |
| 版本可靠性 | 需官方证明版本值可锁定下载，目前 NOT CONFIRMED | 时间可佐证发布，历史文件身份 NOT CONFIRMED | 证明观测和交付内容，可声明观测窗口稳定 | 可取得权威契约，答复与能力均待确认 |
| 文件完整性 | 以官方摘要／强验证器（如提供）及本地 SHA256 核对 | 需要可验证的历史文件，再算实际 SHA256 | 实际交付字节 SHA256、长度和内部绑定 | 咨询能否提供发布关联和文件验证器 |
| 竞态风险 | 官方保证同版时可消除跨发布竞态 | 只有历史精确寻址与固定交付才可消除竞态 | 能发现已可见漂移；缓存、回滚、同时间更新、生成滞后仍可能漏检 | 可确认缓存、时序和原子性承诺 |
| 可重复性 | 取决于版本保留期和版本化下载 | 取决于存档可查与下载权限 | 留存期内可重算；到期只留授权范围内的安全回执和摘要 | 取决于官方答复及文档可得性 |
| 审计能力 | 官方发布引用、请求及实际文件证据 | 历史条目、存档和内容须三方可追 | 前后观测、文件、权限、账本、解析和候选回执全链关联 | 保存可引用答复，可推动 A 或 B |
| 额度成本 | 随接口设计，未知 | 存档查询和下载额度未知 | 最坏 5 次 API 加 1 次文件 GET | 咨询不消耗采集额度 |
| 开发复杂度 | 小到中，取决于令牌与下载约束 | 中，需处理历史枚举、分页或归档回溯 | 中，增加双阶段指纹、非终态持久检查点和提交门禁，复用协议核心 | 无产品修改，处理答复后再评估 |
| 历史兼容 | 新模式启用，旧执行原样保留 | 单独接入，保留旧批次 | 追加契约和记录，旧严格模式、CLI 和摘要保持原义 | 无影响 |
| 数据安全 | 保留九字段、用途及留存 | 另核历史下载及保留许可 | 受控暂存，维持九字段、文件上限、隔离和到期清理 | 只提交公开技术问题 |

## 7. 方案 C 详细设计（待批准）

1. **前置观测。** 新 Owner 一次审阅三项独立决定，单次执行授权绑定 DEV_LOCAL、Plan ID、Execution ID、Owner Scope、Worker Scope、Worker Authority、隔离目标、RightsGrant 修订、源码／政策摘要、有效期及预算。请求前逐条预留并核验执行上下文。首个 Metadata GET 保存原始响应及原文 SHA256，校验官方数据集身份、ACRA 管理方、CSV、时区明确的 `lastUpdatedAt`、53 列完整 Schema、九字段顺序及类型。另算可比较的发布状态指纹。前序历史证据可供比对，当前预绑定只使用本次观测。
2. **受限下载。** 预绑定后通过原 Initiate、最多两次 Poll 和同一 Poll 委派的文件 GET。仅一个 C 分片，固定 Primary SSIC `23951`、`Local Company`、`Live Company`。保持 HTTPS、无代理、无跳转、无重发、无全局 Recover，且不得持久化临时链接。文件最多 2 MiB，最多 20 条。对响应原始字节先算 SHA256，继续执行持久化前的权限和投影筛查，获准的内容按现行政策加密留证。CSV Header、编码、行形、三项 EQ、日期和 UEN 唯一性全部通过才可进入待提交状态。零记录须有合法 Header 和可核对回执。凭据和企业记录不得进入诊断日志。
3. **文件检查点与后置观测。** 按现有 Lease／Fencing 将协议调用、Usage ID、执行、文件 SHA256、长度和受保护证据引用写入一次性持久检查点，候选暂时不可见。仅在文件调用可结算且授权仍有效时预留一次下载后 Metadata GET。逐项比较 Dataset ID、官方更新时间、53 列和九字段指纹，以及纳入规则的发布状态属性。两次原始哈希可因空白、键序或独立的描述变化不同，保存差异分类并核对规范指纹。身份、时间、结构或影响发布判断的未知字段漂移时拒绝整批候选提交，保存失败证明，不自行重绑定或再下载。
4. **最终证明和候选提交。** 文件校验、后置观测、权限、到期和账本全通过后，创建不可变内部快照，并在现有候选事务中使用唯一接收键和终态回执。隔离协议库和候选库之间采用现有检查点和回执对账；不得宣称跨库原子提交。可能已发请求或可能已提交时保持 UNKNOWN、原 Operation、Usage 与预留和并发控制，先按已有回执核验。文件暂存、加密读回、后置核验或候选事务失败均不得重发。允许按现有规则离线核验已知回执，禁止从 UNKNOWN 自动转换成新的操作。

**证据强度上限。** CSV SHA256 证明下载内容的字节身份。两次 Metadata 一致仅表示在所见观测窗口没有发现 Metadata 变化。缓存、同一时间戳的多次导入、发布后回退以及下载生成队列仍可能使文件与观察到的发布状态不同；在没有服务器版本绑定时，客户端无法防止这种竞态。遇到必须确认官方发布身份的用途，应等待方案 A 或 B 提供可验证的锁定条件。

## 8. 未来快照结构

| 对象 | 建议字段与规则 |
| --- | --- |
| 身份和可信度 | `snapshot_id`、`schema_revision`、`version_confidence`、`official_dataset_version`（可空）、Dataset ID、来源、数据集名称、端点版本、`lastUpdatedAt` 原值与 UTC 解析值。可信度仅允许 `official_version`（官方承诺且实际文件可验）、`observed_metadata_stable`（前后观测一致且文件可验）、`content_snapshot_only`（仅有文件完整性证明）、`unavailable`（缺证或冲突）。后两类仅保留允许的诊断数据，默认阻止候选提交。禁止自动降低可信度后继续。 |
| 两次观测 | 前后各保留实际响应字节、SHA256、接收时间、状态、Usage／协议 Call ID，及 `release_observation_sha256`、`full_schema_sha256`、`projection_schema_sha256`。原始哈希对实际字节；结构用固定修订的确定性 UTF-8 JSON，对象键排序、数组顺序保留，拒绝重复键及不可比较的输入。Schema 排除动态更新时间，保留完整结构及未知结构属性；发布指纹纳入经过明确审阅的身份、更新时间、结构指纹和适用的官方版本值，未识别的相关差异导致阻断。 |
| 文件和接收 | `csv_sha256`、字节数、下载时间、允许的响应头、加密封套引用及到期日、行数、验证结果、SourceReceipt、候选事务回执。实际字节缺失或 SHA 不符时拒绝成功证明。分开记录接收到的字节、解析输入表示和任何派生转换；规范化 CSV 不代替原文。 |
| 授权与绑定 | `plan_id`、`execution_id`、`operation_id`、`owner_scope_sha256`、`worker_scope_sha256`、Grant／RightsGrant 修订及审计引用、Worker Authority、预绑定摘要和最终 `binding_sha256`。最终摘要对带修订和用途标记的不可变规范化清单计算，排除摘要本身、展示状态和清理时间等可变字段。内容哈希用作文件身份，快照 ID 绑定执行、文件回执和本次证明。以数据库唯一约束保留每次执行和文件回执的唯一最终快照；同一键同一清单幂等，不同字节或绑定冲突拒绝，可单独记录拒绝。跨权利范围不复用证据读取权限。 |

原始 Metadata 字节用于复算、区分原始字段与规范化逻辑及调查差异。原始 CSV 在授权留存期间用于复算和解析复核，沿用绑定路径、DPAPI、读回校验、先到期拒读和 `prune_expired`。仅当快照的内容、权利与接收证明都可追溯时才提交候选；过期后的摘要证明和回执有明确保留权限时继续保存，同时记录原字节已不可重新核验。禁止通过应用日志、Git 或报表形成第二份原始文件。

## 9. 未来授权、预算及剩余额度

| 阶段 | API 次数上限 | 文件 GET 上限 |
| --- | ---: | ---: |
| 下载前 Metadata（作为本次唯一初始观测，先于 Initiate） | 1 | 0 |
| Initiate | 1 | 0 |
| Poll | 2 | 0 |
| CSV GET | 0 | 1 |
| 下载后 Metadata（候选提交前） | 1 | 0 |
| 合计 | **5** | **1** |

总上限 6 次外部请求，两个实际请求至少间隔 13 秒，六次路径首尾至少相隔 65 秒，另计响应和处理时间。第二次 Poll 仍未就绪即结束，失败、超时及 429 保留请求尝试与原账本，自动重试 0 次。应分别约束 API、文件、免费额度与来源级 UTC 日额度，并核对两者是否共享总请求限制；若共享上限仅为 5，不足以启动本方案的最坏情形。按现有 `UsageLedger` 聚合所有同来源用量，不因镜像账本重复扣减，亦不漏算未知结果。官方文档中的限流和本机账本约束均需在未来执行前核验。[官方 API Rate Limits](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)

此预算以两次 Metadata 观测为前提。当前锁定下载有 Poll 后、文件前的 Metadata 复核。如果未来要求同时保留该检查并增加 Initiate 前观测和下载后复核，最坏需 6 次 API 加 1 次文件 GET，须另行批准。两次观测时点及其竞态取舍应在 Proposed ADR 中审批。历史 .29 余 API 4 次和文件 1 次既不能覆盖五次 API 的最坏路径，也不构成授权。新路径要求新 Operation、Execution ID、范围摘要和独立授权，沿用唯一 DEV_LOCAL Owner，并核验有效会话。三项决定可单次操作完成，彼此独立审计。保留费用 0、请求间隔、时效和上限。

## 10. 数据许可、暂存和提交边界

固定原九字段 `uen`、`entity_name`、`entity_type_description`、`entity_status_description`、`registration_incorporation_date`、`primary_ssic_code`、`primary_ssic_description`、`secondary_ssic_code`、`secondary_ssic_description`，保持官方列序关系、UEN／SSIC 字符串和日期语义。新授权须逐列明确暂处理与持久化许可。沿用登记观察隔离、经核准的保留字段和到期上限，取业务授权和字段许可中的较早截止日。候选须经人工复核。登记行业不支持直接确认工厂、实际产品或制造事实。流程不扩大通用业务事实权限，不进入正式企业主库或 CRM，不导出 CSV 或外部分发。SourceReceipt 记录官方来源、署名、许可引用及审阅修订。[数据治理](../architecture/DATA_GOVERNANCE.md) · [.28 字段存储复核](oss/OSS-01.5.2.8_ACCEPTANCE_REPORT.md)

## 11. 架构治理和兼容性

**建议先新增 Proposed ADR 并获得批准。** 方案 C 将 Provider 层“官方版本可锁”扩展到“用户批准的本地双阶段观测”。它还改变请求管线的不可逆边界和文件后账本结算接点，涉及版本语义及写入门禁。按 Architecture Baseline v1.0 §7，先议定 ACRA C 专用启用条件、最低证据强度、配额、回滚及 UNKNOWN。既有模式 default 仍严格拒绝缺失版本。保留 `acra_versions_v1`、`acra_batch0002`、旧 CLI、数据库、既有 UUID／UEN、Scope Hash、历史快照、授权、执行 ID、失败与审计。若后续需要增量迁移，需单独审阅，新记录携带模式修订，原历史摘要不重算或回填。方案不启用 D22，不增加 Worker、账本、调度或第二业务写入权威。首选复用当前协议核心，增量改动限于 Metadata/版本绑定、试点授权、Worker 持久检查点和候选提交前置核验。[架构变更流程](../architecture/ARCHITECTURE_BASELINE.md) · [系统架构](../architecture/SYSTEM_ARCHITECTURE.md) · [契约](../architecture/CONTRACTS.md)

审查覆盖 ADR-0001 至 ADR-0006 的模块边界、桌面与 API、Worker 与受控执行、国家 Router 和 Provider 契约、企业主数据与权利及存储演进，亦核对演进、审计、验证材料。本轮不修改 Accepted ADR 或架构基线。[ADR-0001](../architecture/adr/0001-single-company-modular-backend.md) · [ADR-0002](../architecture/adr/0002-desktop-and-shared-api.md) · [ADR-0003](../architecture/adr/0003-worker-and-controlled-execution.md) · [ADR-0004](../architecture/adr/0004-country-router-and-provider-contract.md) · [ADR-0005](../architecture/adr/0005-enterprise-master-and-rights.md) · [ADR-0006](../architecture/adr/0006-storage-and-deployment-evolution.md) · [演进计划](platform/architecture/EVOLUTION_PLAN.md) · [审计](platform/architecture/AUDIT.md) · [验证](platform/architecture/VALIDATION.md)

## 12. 推荐与未决事项

推荐 **C 作为待批准的 DEV_LOCAL 方案**。它可从已验证的官方接口与本地证据出发，锁定真实交付字节，并将时序不确定性纳入声明、审计和拒绝策略。A 有最高发布证明价值，当前缺少公开版本及下载关联证据。B 仅在官方可按历史条目取到确定的档案且许可明确时适用。D 用于补齐官方承诺，可另经授权咨询。当前无法消除缓存、同时间更新、发布回退及队列延迟带来的竞态，也无法保证到期后能独立重算。负责人需决定是否接受 `observed_metadata_stable` 用于人工复核候选、两次观测的时点、留存和回滚策略，以及是否就 A／B 向官方咨询。

官方咨询草案仅列问题。

- 公共消费者能否取得每次导入的不可变发布标识？管理端示例中的 `version` 与公共 Metadata、历史条目、过滤下载分别有何关系？
- 是否提供正式的 History API 或按历史唯一标识下载的能力？历史文件与时间的绑定、可见性及保留期如何定义？
- Initiate 与 Poll 是否固定同一作业及同一发布？有无版本前置条件、数据发布校验和、强 ETag、Last-Modified 或其他可验证的文件标识？
- `lastUpdatedAt` 的精度、唯一性、回退和缓存一致性是否有公开承诺？Metadata 与文件生成队列的可见性窗口如何界定？

## 13. 后续实施建议

1. 负责人审阅 Proposed ADR 范围、可信度、请求顺序与停机条件。取得正式支持材料后再比较 A／B，保持 C 的内部身份命名。
2. 先以隔离实现验证双阶段协议、规范化与旧模式兼容。覆盖前后漂移、缓存不可证明、UNKNOWN、文件检查点失败、重放、同键内容冲突、过期拒读、配额耗尽、失败回滚和候选不可见。旧严格版本分支与历史摘要须继续通过回归。
3. 在以后独立验收中，仅在新一次性 Owner 审阅、有效权限及最坏情况额度全部满足时执行有界试点。提交源前后观测、文件和人工复核回执，以实际可信度归档。

## 14. 检查范围与执行保护

本轮仅查看官方公共技术文档、只读检查源码、迁移定义、测试定义及本地验收证据，并登记本报告。历史 .24–.29 与原 TASK5_2_4–TASK5_2_9 证据用于追溯，未重跑脚本。真实 ACRA Metadata、Initiate、Poll、文件 GET、Datastore Search 均为 0 次。真实 Run、Worker、Scheduler、全局 Recover 及任何授权或账本操作均为 0。未打开 SQLite 连接，未执行项目业务测试，未联系官方。本次验收以文档、源码和字节核验为依据。

本次保护以开始时 `main`、HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`、Git index SHA256 `c36e12c34c4ee071851202b15110e2db04204c5b21599c8f26ccf89be81fe84c`、1,818 个现有工作区文件摘要及 .29 所列 29 个保护对象的实际摘要为基线。正式交付范围为本报告和项目要求的文档登记及派生覆盖索引。没有源代码、配置、测试、历史报告、数据库、身份或授权变更。没有 Git 提交或推送。
