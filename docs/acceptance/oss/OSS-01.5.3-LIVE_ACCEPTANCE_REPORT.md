# OSS-01.5.3-LIVE｜ACRA 多分片真实启用与批量采集验收

核验日期为 2026-11-28 至 2026-11-29（北京时间）。[脱敏核验记录](../../oss/evidence/oss_01_5_03_live/verification.json)保存分片结果、请求及历史保护检查。

**结论为 CONDITIONAL。** A 分片真实候选和 Owner 复核已落盘。Others 复测通过实际 Schema，文件请求读超时，保留原执行待对账。

## 实施与部署

- [ADR-0008](../../architecture/adr/0008-acra-collection-observed-binding.md) 按 D01 正式标记 Accepted。原 ADR-0007 及 C 分片权利沿用。
- 全部 27 项继续登记。实际试点只开放 A 和 Others，限 Primary SSIC 23951、Local Company、Live Company 和原九字段。其余分片可规划，真实 Schema 及准入按来源逐项待验证。[ACRA 官方集合](https://data.gov.sg/collections/2/view)
- 现有统一 Windows 主窗口新增真实批次入口、独立权利状态、内部额度、批次和子任务进度。应用在 SAFE_START 运行，通过现有 Owner 入口启动有界定向 Worker。批次控制仅在子任务边界停止后续调度。真实运行中的暂停、恢复和停止未主动触发，相关结果单独记录。
- 新增分片使用现有隔离候选库 `acra_candidate0001` 和协议库 `acra_batch0003`。两库 `quick_check` 均通过。按 `sg_acra` 和 UEN 共用候选身份，保留分片观察、权利和历史人工复核。仅在通过实际存储校验后追加登记项。
- Owner 集中确认中国本机处理、九字段和既有留存政策。实际审阅写入 A 与 Others 各自的权利修订、内部额度决定和一次性批次授权。内部日预算从 6 调整到 30，旧账本和预留保留。实际采用同一账本、并发 1、自动重试 0、请求间隔至少 13 秒、10 秒 2 次、60 秒 5 次。官方跨端点计数及 UTC 日额度仍未知。[Open Data Licence](https://data.gov.sg/open-data-licence) · [官方 API 限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits) · [下载协议](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)

## 实际执行

首次原生确认遇到只读 Management 连接。核验当时八项受保护数据库及 16 条历史 Usage 未变，未生成批次或发送来源请求。修复后由同一 Owner 在统一窗口重新确认，签发实际 A 和 Others 批次。

| 分片 | 首批实际请求及结算 | 实际 Schema | 实际隔离候选 |
| --- | --- | --- | --- |
| A | 4 次 API + 1 次文件 GET，全部结算，费用 0 | 前后 53 列及九字段校验通过，生成 `observed_metadata_stable` 快照和来源回执 | 提交 1 条新增候选，CandidateReceipt 落盘 |
| Others | 前置 Metadata HTTP 200，1 次 API 已结算，费用 0 | 首批以 `metadata_projected_types_missing` 停止 | 首批无下载、快照或候选事务 |

首批正式状态为 `PARTIAL`。A 的查询结果完整性为 `UNKNOWN`，因为来源未提供充分的总量或覆盖证据。A 的观测快照证明前后 Metadata 一致和文件内容已固定。全国覆盖与全国召回率保持 `NOT EVALUATED`。

Others 官方列说明将 `registration_incorporation_date` 标为 `Text`，与 A 的 `Date (YYYY-MM-DD)` 不同。适配固定在 Others Dataset ID 的 Metadata 类型契约，CSV 日期内容仍走既有检查。首次拒绝证据只保留许可内摘要，该响应的具体字段值无法回读。[A 官方列说明](https://data.gov.sg/datasets/d_8575e84912df3c28995b8e6e0e05205a/view) · [Others 官方列说明](https://data.gov.sg/datasets/d_300ddc8da4e8f7bdc1bfc62d0d99e2e7/view)

修复后，Owner 单独授权 Others 复测（上限 5 API + 1 文件 GET），原 A 未重跑。Others 实际前置 Metadata HTTP 200，通过 53 列和九字段校验。Initiate 和 Poll 各一次，均 HTTP 201。文件 GET 已预留并交付传输，错误分类为 `read_timeout`，未收到 HTTP 状态。原执行为 `needs_reconciliation`，保留预留、三次已结算的 API 调用和脱敏传输证据。未重试，未发送后置 Metadata，未生成观察快照、零记录回执或候选回执。超时的服务端原因未知。

两次授权合计预留 **8 次 API 和 2 次文件 GET**，9 次调用已结算，1 次文件尝试待对账，合计费用 0。核验当时该账本 UTC 日共 15 次预留，30 次内部上限剩余 15 次。Owner 在主窗口实际复核 A 的 1 条新增候选，复核回执已落盘。真实批次没有观察到新的跨分片同 UEN，去重由隔离双分片用例验证。

## 验证和保护

隔离测试使用临时数据库和替代 HTTP 响应，覆盖真实入口使用的定向 Worker、共享账本、跨分片 UEN、独立撤销、候选回执和 HTTP 429 后未调度下一分片。Windows DEV_LOCAL 编译、启动和实际批次均通过统一主窗口验证。原 C 回执和复核、历史 Usage 和运行记录、正式企业库、CRM、OSM 和历史 ACRA 库保持一致。

通过既有启动器重开后，主窗口以原 Owner 帐号读回 Others 待对账批次和 A 分片的已复核候选。原 Windows 开发版保留作为回退。正式企业库及 CRM 自动写入为 0。Scheduler 和全局 Recover 均未启用。除 C、A 和已确认实际 Schema 的 Others 外，剩余 24 个分片可规划，权利、实际格式及执行预算通过同一准入流程逐批确认。Others 原文件调用须在定向对账后再决定后续动作。

批量完整 CSV 路径保留为后续优化。既有合成流式测试和官方文件规模记录见 [OSS-01.5.3](OSS-01.5.3_ACCEPTANCE_REPORT.md)。当前九字段许可下只启用 Filtered Download。
