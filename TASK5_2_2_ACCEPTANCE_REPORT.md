# 任务 5.2.2｜ACRA 省略 sort 的单次真实搜索验收

验收日期：2026-10-13（Asia/Singapore）。结论：**已按授权执行且仅执行 1 次真实 Datastore Search；HTTP 409，企业搜索连通性仍未通过。** 服务端安全诊断从上一轮的 `sort` 转为本轮的 `fields`。没有取得可解析的企业搜索结果，尚不能进入正式 ACRA 企业数据采集。

## 1. 范围与实际改动

| 文件 | 改动 |
| --- | --- |
| `src/verdantrock_leads/b2b_sources/acra/adapter.py` | `search_parameters(..., sort_enabled=True)` 默认保留原排序；传入 `False` 时完全不生成 `sort` 键。原三步采集仍走默认值。 |
| `src/verdantrock_leads/b2b_sources/acra/diagnostic.py` | 单次诊断支持关闭排序；新增任务 5.2.2 专用授权 scope。新请求和诊断配置各有独立哈希，历史任务 5.2.1 授权不可复用。 |
| `scripts/task5_2_2_single_no_sort.py` | 独立的 `prepare`、`execute`、`verify` 入口；只使用已取得的 C 分片元数据，事前备份两库、保存新授权、执行前独占写入一次性标记，事后核验旧数据。 |
| `tests/test_task5_2_2_no_sort.py` | 新增 5 项测试：URL 真正省略排序、其余参数不变、独立授权、成功响应仅内存验证、重复授权及 HTTP 错误后均不发送第二次请求。 |

没有修改 SSIC 规则、RightsGrant、YAML 请求限额、Google 预算或数据库迁移。没有执行 ACRA 元数据、次行业、其他分片、翻页、重试、Filtered Download 或其他数据源请求。

## 2. 离线预检与请求差异

官方 [Datastore Search 规范](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)列出 GET `/api/action/datastore_search`，`sort` 为可选的字符串查询参数。离线 PreparedRequest 检查确认请求正文为空、URL 中不存在 `sort`，其余每个查询键恰好出现一次，且无空值或 `null`。

| 参数 | 任务 5.2.1 | 本次 5.2.2 |
| --- | --- | --- |
| 方法、接口 | GET `https://data.gov.sg/api/action/datastore_search` | 完全相同 |
| `resource_id` | C 分片 `d_c0650f23e94c42e7a20921f4c5b75c24` | 完全相同 |
| `fields` | 历史真实元数据映射的 9 个 `c_*` 字段 ID | 完全相同且顺序相同 |
| `filters` | `{"c_7t001n9rq4ae7j4jg7a6mr8eq":"23951"}` | 完全相同；Primary SSIC 精确过滤 |
| `limit` / `offset` | `1` / `0` | 完全相同 |
| `sort` | `c_322p00t869opgquhk4es1e16t asc` | **完全省略** |

独立请求哈希：`4f606860d38c7fc24acc7af156ca7a365912e948d54b8bc84f0a98ecbc2c284a`；独立诊断配置哈希：`b760c7edad26eb24f09771ac5019cf3b433a41a4fcaae3c81afb0ad9feca79b9`。原任务 5.2.1 的请求哈希 `098e47325ff63ebf0dfbccae681710d5f588c28560ff9a32dc452ae6be47eba5` 未复用。底层 `config/acra.yaml` 的配置哈希保持不变，新哈希仅为本次“无 sort”诊断范围绑定。

预检时两库的 `PRAGMA integrity_check=ok`、`foreign_key_check=0`；正式库 revision `0007`，OSM 库 revision `osm0001`。正式库和 OSM 库分别保存独立 SQLite 备份：

- `data/backups/task5_2_2_before_04979977da7245f48503827b8eccb3a7_leads.sqlite3`
- `data/backups/task5_2_2_before_04979977da7245f48503827b8eccb3a7_osm_leads.sqlite3`

事前历史行哈希及受保护配置、授权、诊断文件哈希见 `data/diagnostics/task5_2_2_live_baseline.json`。以上步骤均未联网。

## 3. 唯一一次真实请求

| 指标 | 实际结果 |
| --- | --- |
| 数据源 / 范围 | ACRA / data.gov.sg，C 分片，Primary SSIC 23951，limit 1，offset 0 |
| 实际 HTTP 请求 | **1 次 GET**；无重试、翻页或备用接口 |
| HTTP 状态 | **409** |
| 安全错误类型 | `Validation Error` |
| 内部错误类别 / 代码 | `request_parameters` / `api_http_error` |
| 可披露字段路径 | **`fields`** |
| 细分原因 / API 数字码 | `unknown` / `null`；服务器未提供可安全确认的具体字段原因 |
| 有界错误响应读取 | 114 字节，JSON 安全解析；未保存原始响应 |
| 程序耗时 | 0.511 秒 |
| 合法搜索响应 / `success=true` | 未取得 / 无法验证 |
| 实际成功解析企业记录 | 0 条；**服务器本应匹配多少条未知**，`returned_records` 保持 `null` |
| Primary SSIC、UEN、法人类型、登记状态 | 无企业行，无法进行真实行级验证 |
| 可合规暂存候选 / 实际写入 | 0 / 0；正式销售客户新增 0 |
| API 费用 | 官方说明公共 API 免费，估算 **US$0**；没有实际账单记录可核对 |

本轮响应字段路径由 `sort` 转到 `fields`，说明“省略 sort”请求确实到达服务端并得到新的参数校验结果。它**不证明** 9 个字段全部无效，也不证明 `filters`、SSIC 列的数据类型或筛选语义已通过验证；字段校验可能在其他参数校验之前执行。真实 409 无 `result.fields`、`records` 或 `total`，不能推断 C 分片企业数量或生产企业数量。[搜索成功响应结构](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)

执行授权 ID：`acra_task5_2_2_04979977da7245f48503827b8eccb3a7`。执行 ID：`a5807438-7b83-4e6d-b618-15624507b1ad`。调用 ID：`cbfa998e-d36f-4e3d-b2a3-3b26335efd77`，sequence 1。数据库中的调用时间为 2026-10-13 07:58:44 UTC；新授权文件在 `data/authorizations/`，执行前独占标记 `data/diagnostics/task5_2_2_live_claimed.json` 和安全结果 `task5_2_2_live_result.json` 均保留。标记不会删除或重置。

官方[公开 API 限额](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)说明 Datastore Search 免费且 keyless 限额为每 10 秒 4 次；本次仅一次，未更改配置的间隔、时限或请求总量。US$0 是官方价格基础上的估算，并非账单结算证明。

## 4. 测试与数据完整性

执行前在阻断 socket 与 Requests 真实发送的条件下运行全量离线回归：**389 项通过，失败 0，退出码 0，137.63 秒**；其中原 384 项和新增 5 项全部通过。JUnit 证据：`data/diagnostics/task5_2_2_offline_full.xml`。请求后又运行 53 项 ACRA 诊断相关测试：**53 项通过，失败 0，14.80 秒**；证据：`data/diagnostics/task5_2_2_post_targeted.xml`。测试中的 HTTP 200 与企业行均为临时测试数据库和模拟响应，不能代替本次真实 409。

请求后的只读核验结果见 `data/diagnostics/task5_2_2_live_integrity.json`：

| 数据 | 请求前 → 请求后 |
| --- | --- |
| 正式企业 / 地点 / source_records | 5 / 5 / 5 → **5 / 5 / 5** |
| OSM 要素 / Google Place ID | 27 / 38 → **27 / 38** |
| 原复核事项 / 字段证据 | 39 / 33 → **39 / 33** |
| ACRA runs / calls | 2 / 3 → **3 / 4**，仅新增本次各 1 条 |
| ACRA candidates / observations / actions | 0 / 0 / 0 → **0 / 0 / 0** |
| 旧记录与受保护文件 | 所有旧行哈希保留；非 ACRA 执行账本表完全一致；旧授权、执行标记、配置和验收报告文件哈希一致 |
| 两份数据库 | `integrity_check=ok`、外键错误 0、迁移版本不变；OSM 整文件哈希一致 |

Google 月预算从现有配置读取为 **US$1.00**，未修改；没有 Google API 请求。正式 SQLite 因新增本次 ACRA 执行和调用账本发生预期变化，不宣称其整文件哈希未变。没有修改人工复核判断，也没有保存企业名称、UEN、地址、联系方式、原始错误正文或密钥。ACRA 开放数据许可允许一定范围的商业利用，但不授予个人数据或第三方权利；项目继续只允许符合 RightsGrant 的非个人法人字段进入后续审核，并要求来源署名。[Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence)

## 5. 验收判断与下一步最小方案

**本次受控排障执行验收完成；真实企业搜索业务验收未通过。** 省略可选 `sort` 后，服务器仍返回 409，错误焦点是 `fields`。因此目前不能宣称 Datastore 的 `c_*` 元数据键就是可用的搜索投影字段，也不能开始正式 ACRA 企业数据采集或入库。

下一步应先向 data.gov.sg 官方支持确认：此 Dataset 的 Datastore Search `fields` 应使用元数据 `columnMetadata.map` 的 `c_*` 键、`metaMapping.name`、原始列名，还是其他标识；是否允许以逗号分隔选择这些列；以及这个 C 分片的 Datastore 查询限制。可提供 Dataset ID、请求时间、9 个字段 ID、HTTP 409、`Validation Error` 和安全字段路径 `fields`；不提供 API Key、企业内容或原始错误正文。[元数据字段结构](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata)、[官方支持渠道](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)

官方 [Filtered Download](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)允许列和行过滤，但通常需要 initiate、poll 以及文件读取，并未提供本任务所需的单行接收上限保证。若 Datastore 投影无法得到可靠答案，应另立有请求数、字节量、隐私过滤和许可边界的方案再评估；本次**未调用**该接口。任何新的真实查询、参数试探或正式入库都需要新的独立范围与授权。
