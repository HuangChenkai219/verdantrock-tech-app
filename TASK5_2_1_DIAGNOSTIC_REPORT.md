# 任务 5.2.1｜ACRA Datastore Search HTTP 409 诊断报告

检查日期：2026-10-12。阶段：离线诊断及修复。真实 API 请求授权：**未取得，也未执行**。

## 1. 当前结论与证据边界

**历史 HTTP 409 的确切原因仍为 `unknown`。已修复错误响应未被读取的问题，尚未证明原查询能成功。**

历史任务 `94e1dd48-4178-411e-a24a-5276805eb30d` 的真实证据：

| 项目 | 已确认事实 |
| --- | --- |
| 元数据 | HTTP 200；C 分片；53 个列 ID；9 个业务字段映射成功 |
| 数据更新时间 | `2026-09-16T10:00:37+08:00` |
| 主行业查询 | HTTP 409；原内部错误码 `api_http_error` |
| 次行业查询 | 未执行 |
| 请求次数 | 历史 2 次；本轮新增 0 次 |
| 企业结果 | 未取得合法搜索响应，解析/暂存 0 条；不能据此认定匹配企业为 0 |
| 根因证据 | 原 Transport 在非 200 时直接关闭响应；没有服务器 JSON 错误码、类型、字段说明 |

历史凭据检查及本轮离线 preflight 均为 **keyless public testing**，未配置可选 `DATA_GOV_SG_API_KEY`。官方说明公开接口允许无 Key 测试，不能将 409 归因于缺少 Key。[官方 API 概述](https://guide.data.gov.sg/developer-guide/api-overview)

官方 Datastore Search 文档定义通用 CKAN 错误 envelope，没有给出 409 的专属含义。CKAN 自身文档说明格式问题可能返回 409，但这只能作为协议背景，不能证明 data.gov.sg 本次错误的原因或后端实现版本。[data.gov.sg 搜索规范](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)、[CKAN 错误响应说明](https://docs.ckan.org/en/latest/api/index.html#making-an-api-request)

**尚缺的可靠证据：**一次新授权请求返回的受限大小 JSON 错误 envelope；或官方对本 Dataset 的搜索列名、列类型、查询服务状态的说明。历史正文无法从现有 SQLite/日志恢复，不能补造。

## 2. 请求结构逐项核对

核对依据为官方 OpenAPI。离线通过 `requests.Request.prepare()` 创建请求并解码 query string，未发送请求；结果保存在 `data/diagnostics/task5_2_1_request_audit.json`。[官方搜索接口参数](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)

| 检查项 | 历史实际实现 | 判定 |
| --- | --- | --- |
| URL | `https://data.gov.sg/api/action/datastore_search` | 与官方生产端点一致 |
| 方法 | GET，`params` query string | 一致；无 POST/JSON 正文 |
| resource_id | `d_c0650f23e94c42e7a20921f4c5b75c24` | 正确 C 分片；历史元数据 datasetId 已核对 |
| fields | 9 个元数据 ID，以逗号拼成一个字符串 | 符合官方 string 参数类型；实际列 ID 可用性未验证 |
| filters | JSON 字符串，单个精确条件，SSIC 值为字符串 `"23951"` | 序列化正确；搜索列实际类型未知 |
| sort | `c_322p00t869opgquhk4es1e16t asc` | 语法符合字段名加排序方向；字段是否可用未知 |
| limit / offset | 整数 10 / 0 | 与文档类型一致；线上未获得合法分页响应 |
| 重复参数、null | 未发现；每个 query key 只有一个值 | 离线检查通过 |
| JSON / URL 编码 | filters 先 JSON 编码，再由 requests URL 编码；解码一次即可还原 JSON | 无双重 JSON 编码或意外重复字段 |
| Headers | 固定 User-Agent；有可选凭据时添加 `x-api-key` | 无 Google Header、Field Mask 或其他 Provider 正文格式 |
| Content-Type | GET 无正文，不设置 JSON Content-Type | 官方未要求此请求携带 JSON 正文 |
| 跳转、重试 | `allow_redirects=False`；默认 Session 不自动重试 | 保留；失败停止整个 pilot |
| 资源约束 | 每任务最多 3 请求 / 20 条，单页 10，20 秒 timeout，90 秒任务上限，2 MiB 响应上限，间隔至少 3.5 秒 | 配置及历史授权绑定未变 |

data.gov.sg 官方示范使用 `x-api-key` Header；本轮未添加、改变或显示任何密钥。[官方 Key 使用说明](https://guide.data.gov.sg/developer-guide/api-overview/how-to-use-your-api-key)

fields 的逗号字符串方式也符合 CKAN 的参数说明；该说明要求 filters 的键和数值类型与实际 Datastore 列一致。它没有证明另一套 metadata API 的 ID 可以跨接口使用。[CKAN DataStore fields / filters](https://docs.ckan.org/en/2.11/maintaining/datastore.html#ckanext.datastore.logic.action.datastore_search)

## 3. 字段映射与数据类型

已保存的元数据安全证据只证明这些 ID 属于 metadata 的 `columnMetadata`，**未证明它们是 Datastore Search 返回的 `result.fields[].id`**。

| 内部字段 | C 分片真实元数据 ID |
| --- | --- |
| uen | `c_322p00t869opgquhk4es1e16t` |
| company_name | `c_6teomwettcmj27g70qaoq0srp` |
| entity_type | `c_crjobozp0qz4yl77zs7zqt3l0` |
| registration_status | `c_1yr6lbxgepj56ioj2hbmb6rxn` |
| incorporation_date | `c_4i4rsvlzwpshzto7u5zdibind` |
| primary_ssic_code | `c_7t001n9rq4ae7j4jg7a6mr8eq` |
| primary_ssic_description | `c_ahn670c1he79spam4ldmovx54` |
| secondary_ssic_code | `c_nbmsl7mvhhluozkg8faylzxg` |
| secondary_ssic_description | `c_ah4a3pjnq5n589o9em5mmlk8t` |

官方 metadata schema 同时存在 map key、`metaMapping.name`、`columnTitle`、`dataType`、`index`；文档没有说明它们与 CKAN 搜索字段的对应关系，也没有解释 `dataType` 整数枚举。历史安全摘要没有保留 `name` 和 `dataType` 的实际值，不能离线恢复。元数据成功不等于搜索表已可用或索引正常。[官方元数据结构](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata)

当前 SSIC 使用文本值，名称映射、fields 投影及 UEN sort 均维持原行为。没有改成猜测的 `primary_ssic_code`、显示标题或整数 23951，没有加入备用字段或失败重试。修正了 `parse_metadata` 的说明，明确“解析元数据 ID”和“确认搜索字段兼容”是两个步骤。

尚不能确认：是否应改用原始列名、某个 c_* 字段是否无效、SSIC 是否为数值列、sort 是否被服务端支持、Dataset 是否存在查询服务/导入/索引限制。官方文档未提供该 C 分片的专门要求，本轮没有调用状态或数据 API。

## 4. 已实现的安全诊断

新增 `b2b_sources/acra/errors.py`，ACRA 独立解析，不使用 Google RPC 错误结构。

- 非 200 响应在内存中读取：最多保留 8 KiB，错误读取等待最多 3 秒，且受剩余任务时间约束；超限/超时即停止解析并关闭响应。
- 错误读取使用原响应的单个 daemon reader，无新增 HTTP 请求。超时后不再交付正文或回调；底层 socket 清理可能稍后结束。
- 严格 UTF-8、JSON 对象结构检查；拒绝 NaN/Infinity 等非 JSON 常量。重复 JSON key、错误编码、非 JSON、空响应、过长响应或读取异常保留安全状态及 `unknown` 原因。
- 仅识别 `success:false/error` 的 CKAN envelope，或 `code/name/errorMsg` 的 data.gov.sg envelope；不复制 data/result/records。
- 保留有效 HTTP 状态、范围受限的数字 API code、白名单错误类型、分类、原因、参数路径及固定修复建议。
- 参数路径仅限 `resource_id/fields/filters/sort/limit/offset/q`；不输出服务器返回的任意对象 key 或敏感字段值。
- 服务端说明只匹配短且无控制字符的白名单消息，再转换为固定说明。没有使用“删除几个敏感词后输出全文”的策略；未知自由文本直接丢弃。
- 异常 `str/repr` 仍为原固定内部错误码；诊断在异常输出边界再次白名单校验，CLI 和 `acra_runs.statistics_json` 可读取安全摘要。
- HTTP 200 中的 `success:false` 或 error envelope 也不会作为企业数据入库；401/403/429 保留旧内部码，409 单独出现仍是 `unknown`。
- 不解析、记录或存储请求头、密钥、原始错误正文、企业名称/个人资料；保留原 `finish(ticket, code, status, size)` 接口。

可用分类：`request_parameters`、`access_denied`、`quota`、`not_found`、`query_error`、`unknown`。数字 code 与 HTTP status 分开显示，不将 API 数值或 HTTP 409 解释为服务器内部状态。

错误读取的字节统计表示本程序读取/观察到的正文量，**不是完整网络传输账单**；流式传输和底层缓冲不能证明总线上字节数。错误内容不会进入候选、观察、正式企业、字段证据或 CSV。

## 5. 修改清单与兼容性

| 文件 | 变更 |
| --- | --- |
| `src/verdantrock_leads/b2b_sources/acra/errors.py` | 新增安全 JSON 诊断与输出白名单 |
| `src/verdantrock_leads/b2b_sources/acra/transport.py` | 非 200 有界读取；附带诊断；成功响应超限前不扩展正文缓冲 |
| `src/verdantrock_leads/b2b_sources/acra/adapter.py` | ACRAError 可选 diagnostics，输出复检；明确元数据兼容性边界 |
| `src/verdantrock_leads/b2b_sources/acra/service.py` | 失败运行保存安全诊断摘要；继续停止剩余请求 |
| `src/verdantrock_leads/b2b_sources/acra/cli.py` | 错误 CLI 输出可选安全诊断；原参数不变 |
| `tests/test_task5_2_1_acra_diagnostics.py` | 新增离线错误、资源、持久化及授权保护回归测试 |
| `scripts/task5_2_1_offline_audit.py` | 只读快照、独立备份、历史逐行哈希与文件完整性核验；没有 execute 入口 |
| 本报告 | 官方规范、根因证据边界、替代接口及下一次请求方案 |

没有修改 YAML、SSIC 2025 规则、正式数据库 schema、RightsGrant、UEN 去重、人工准入、Google 配置或预算。使用已有 JSON 统计列，无 Alembic 迁移，无正式运行/调用记录新增。已确定并修复的是**错误信息丢失及诊断安全性问题**，未确认存在足以解释历史 409 的查询参数错误。

## 6. 官方替代接口可行性（仅文档调查）

| 方案 | 行业过滤 / 选列 | 控制与风险 | 本阶段判断 |
| --- | --- | --- | --- |
| Dataset List Rows | 官方 OpenAPI 只列 datasetId path 参数，没有 filters、fields、limit、offset query 参数 | 返回 rows/limit/next link，但请求大小、默认行数不能据文档保证；可能包含全部列和个人字段 | 可以作为未来字段结构证据，但尚无可靠服务端 SSIC 过滤/投影保证，不建议直接拿来行业采集 |
| Filtered Download | `columnNames` 数组及 filters 数组；filter 含 columnName/type/value，EQ/LIKE/ILIKE | GET initiate-download → GET poll-download → 返回 URL 后下载文件；没有文档化 limit/offset；筛选结果也可能很大 | 有条件可行；需先确认原始列名、同一过滤正文传递及下载 URL 安全，再独立授权 |
| 官方 CSV 下载后本地过滤 | 本地可按 SSIC、状态、法人类型过滤，流式解析 | 若未服务端投影会接收整份 C 分片及地址/个人敏感字段，不能以“稍后删除”代替授权和许可审查 | 需要独立资源/隐私授权；本轮没有下载，不能作为当前 3 次 / 20 条方案的自动兜底 |

List Rows 未出现在当前 Dataset APIs 总索引中，但其官方独立文档仍可访问；当前项目未实现该 transport。[官方 List Rows 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/list-rows-of-dataset)、[Dataset APIs 索引](https://guide.data.gov.sg/developer-guide/dataset-apis)

Filtered Download 的官方规范把过滤配置放在 **GET requestBody**，不是 Datastore 的 filters query JSON；不能复用当前请求格式。initiate 和 poll 均需同一过滤配置；通常至少 2 次 API 调用加 1 次文件 HTTP 下载，若未就绪会需要额外 poll。只有在新授权明确包括这些次数/字节上限时才能实施；不自动轮询。[官方下载与过滤规范](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)

官方公开 API 免费，未登录额度较低；Datastore 无 Key 4 次/10 秒。下载文档中的 5 次/分钟提示与当前 rate-limit 总表不一致，后续应按更保守约束并向官方核实，不据此扩大额度。[官方速率及免费说明](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)、[下载端点提示](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)

替代接口不会改变字段权利。Singapore Open Data Licence 允许符合条件的商业复用，要求署名，并明确不授予个人数据及无权转授的第三方权利；仍须限非个人企业字段、保留来源/版本、进入 ACRA 暂存与人工准入，不能自动认定工厂或销售客户。[Singapore Open Data Licence](https://data.gov.sg/open-data-licence)

## 7. 离线测试与可复现命令

所有新响应、凭据、企业 fixture 均为模拟测试数据，使用临时测试库。全量回归执行时阻断 socket connect 和实际 Requests HTTPAdapter.send，避免误发真实请求。

最终结果：**371 项通过，失败 0、错误 0、跳过 0，134.41 秒，进程退出码 0**。既有 336 项继续通过，新增 35 项。JUnit 与终端日志相互核对，正式库未用于模拟 fixture。

| 实际执行 | 结果 |
| --- | --- |
| 新测试首次运行（旧实现） | 30 项预期失败、1 项已有行为通过；失败指向缺少 diagnostics/读取 deadline |
| 首轮相关回归 | 89 项通过，38.89 秒 |
| 首轮全量回归 | 367 项通过，193.91 秒 |
| JSON 非有限值与异常 chunk 计数复现 | 4 项预期失败；修复后纳入最终测试 |
| 最终新增诊断测试 | 35 项通过，3.19 秒 |
| 最终全量离线回归（禁真实网络） | 371 项通过，134.41 秒 |
| CLI preflight / search-preview | 启动成功，network_requests=0，正式库 0007、offline_ready=true |
| 实际 PreparedRequest 参数解码 | 9 个检查通过；与历史主查询参数完全一致 |

最终证据：`data/diagnostics/task5_2_1_final_regression.log`、`task5_2_1_final_regression.xml`、`task5_2_1_final_target.xml`、`task5_2_1_request_audit.json`。测试中故意失败的 RED 阶段与最终通过结果明确区分，不作为真实联网证据。

环境仍提示 `Failed to find real location of D:\Python\python.exe`，本次使用现有 `.venv` 实际执行成功；未改动运行时安装。额外 `git diff --check` 提示现有 README.md:273 尾部空行及 CRLF 提示，本轮没有修改 README 或宣称该额外检查通过。

覆盖：CKAN/data.gov.sg envelope、未知 409、已知 HTTP fallback、字段路径、敏感消息丢弃、二次白名单、空/HTML/错误 UTF-8/重复 key/超长 JSON、阻塞读取 deadline、流异常、200 业务错误、失败停止、错误内容阻断入库、同授权禁止重用、c_* 与 metadata.name 不同的模拟结构。

PowerShell 离线操作（不执行 `acra search --execute`）：

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
& .\.venv\Scripts\python.exe -m verdantrock_leads.cli acra preflight
& .\.venv\Scripts\python.exe -m verdantrock_leads.cli acra search-preview
& .\.venv\Scripts\python.exe -m pytest -q --basetemp "data/test_tmp/task5_2_1_$([guid]::NewGuid().ToString('N'))"
```

`search-preview` 显示既有三步 pilot，不执行请求；它不是下节“单请求诊断”的授权。全量测试日志将与真实历史证据分开保存。

## 8. 历史数据完整性

预检：正式库 revision 0007、OSM revision osm0001；两库 `integrity_check=ok`、foreign_key_check=0。独立备份：

- `data/backups/task5_2_1_before_1f7ef391e5cc409a943b33e4eb7d9dad_leads.sqlite3`
- `data/backups/task5_2_1_before_1f7ef391e5cc409a943b33e4eb7d9dad_osm_leads.sqlite3`

基线：`data/diagnostics/task5_2_1_offline_baseline.json`。逐表逐行哈希包含旧 ACRA failed run 和两条调用记录，除此还对数据库文件、全部现有授权/diagnostic JSON/YAML 和旧报告做哈希对比。没有改写历史失败原因或补记推测诊断。

| 保留对象 | 预检数量 |
| --- | ---: |
| 企业 / business_locations / source_records | 5 / 5 / 5 |
| OSM 要素 | 27 |
| Google Place ID | 38 |
| 原复核事项 / 字段证据 | 39 / 33 |
| ACRA runs / calls | 1 / 2 |
| ACRA candidates / observations / actions | 0 / 0 / 0 |

最终回归后再次执行只读核验，保存为 `data/diagnostics/task5_2_1_final_integrity.json`：正式库与 OSM 库全部历史行逐项一致，**两份数据库文件整体哈希一致**；两库 integrity=ok、外键错误 0、revision 0007 / osm0001。上表数量全部不变，包括 ACRA run=1/calls=2。

所有已存在的授权、diagnostic JSON、配置 YAML、旧验收报告整体哈希一致。原 Google US$1 月预算及所有请求保护不变，历史授权 `acra_task5_2_e16edfc463eb41a383e2a2fa1632f4c3` 和 `task5_2_live_execution_claimed.json` 保留。

## 9. 下一次真实联网的最小方案（未授权、未执行）

建议 **仅 1 次** GET `https://data.gov.sg/api/action/datastore_search`，不重新获取 metadata，不查询 secondary，不切换接口，不重试、不翻页：

```json
{
  "resource_id": "d_c0650f23e94c42e7a20921f4c5b75c24",
  "limit": 1,
  "offset": 0,
  "fields": "c_322p00t869opgquhk4es1e16t,c_6teomwettcmj27g70qaoq0srp,c_crjobozp0qz4yl77zs7zqt3l0,c_1yr6lbxgepj56ioj2hbmb6rxn,c_4i4rsvlzwpshzto7u5zdibind,c_7t001n9rq4ae7j4jg7a6mr8eq,c_ahn670c1he79spam4ldmovx54,c_nbmsl7mvhhluozkg8faylzxg,c_ah4a3pjnq5n589o9em5mmlk8t",
  "filters": "{\"c_7t001n9rq4ae7j4jg7a6mr8eq\":\"23951\"}",
  "sort": "c_322p00t869opgquhk4es1e16t asc"
}
```

相对历史查询：**只把 limit 10 降为 1，并使用新的安全错误读取**；fields/filter/sort 不变，避免未经证实的列名替换。计划 JSON 已离线生成在 `data/diagnostics/task5_2_1_request_audit.json`，`authorized=false`。

- 可能返回 0–1 条企业记录或错误响应；limit 本身不保证服务器正确执行，超量或筛选错误时拒绝处理，立即停止。
- 使用既有元数据证据进行验证；若新响应显示 schema 不一致则停止，不自动换字段。
- 预计公开接口费用 US$0，实际账单未核实；单次 timeout ≤20 秒、整体任务≤90 秒、成功响应≤2 MiB，错误解析≤8 KiB/等待≤3 秒。不能估算数据库端查询工作量。
- 获得新授权后创建独立 authorization ID、run ID、单次调用 ledger 和不可复用标记；最大请求数=1。没有提前创建可执行授权，没有消耗旧任务剩余额度。
- **不要使用旧 `acra search --execute` / Task5.2 runner 直接执行此方案**，它们仍按 metadata + primary + secondary 三步 pilot 校验。单请求需在新授权后接入专用一次性诊断入口及对应单次 ledger；不降低旧授权检查。
- 成功：HTTP 200、success=true、resource_id/fields/records 合法、数据类型和精确 SSIC/数量上限验证通过。合法空结果只能证明查询协议可用，不证明 C 分片无目标企业。
- 失败：非 200、业务 error、字段/类型不一致、过滤不可信或超量；只保存安全诊断，随后停止。若仍 unknown，需要官方进一步解释，不能连续试探参数。
- 本次建议为诊断读取；若返回合法企业数据，其任何持久化仍需新授权明确包含，并遵守既有 RightsGrant/ACRA 暂存/人工审核规则。

## 10. 阶段验收与停止条件

本轮范围为离线排障与准备。未宣称 409 已解决、查询连通或发现企业成功；未执行替代数据请求、Google/Overpass/商业请求、官网爬取。当前新增 API 成本 US$0（0 次请求）。

实际使用 Skills：systematic-debugging（证据与假设分离）、test-driven-development（先复现失败，再实现安全诊断）、verification-before-completion（以新测试及历史完整性核验作为交付依据）。完成本轮后停止，等待新联网授权。

## 11. 2026-10-13｜已授权的单次真实诊断验收

本节为最新结果；前面 2026-10-12 的离线阶段记录完整保留。本次用户已明确授权 1 次 C 分片主行业查询，不包含其他接口或任何重试。

### 11.1 真实结果与结论

**实际发送 1 次 GET，仍返回 HTTP 409；服务器安全诊断为 `Validation Error`，字段路径明确指向 `sort`。**

现在可以确认：本次服务器拒绝了 sort 参数验证。仍不能确认：具体是 sort 列名、排序表达式、列类型或服务端支持限制。内部细分 `reason` 保持 `unknown`，没有猜测数据集索引状态，也没有把 fields/filters 认定为已通过。

| 实际指标 | 本次真实结果 |
| --- | --- |
| ACRA / data.gov.sg HTTP 请求数 | **1**，已用完本次授权 |
| HTTP 状态 / 内部错误码 | **409** / `api_http_error` |
| API 错误类型 / 类别 | `Validation Error` / `request_parameters` |
| 允许披露的字段路径 | **`sort`** |
| 数字 API 错误码 | NULL；此 CKAN 错误 envelope 未提供可保留的数字 code |
| 细分原因 / 服务器说明 | `unknown` / NULL；没有匹配可输出的固定说明 |
| 错误正文读取状态 | `parsed`，正文读取 116 bytes，仅在内存解析 |
| 运行耗时 | 0.704 秒，含本次运行账本开销；不等于纯网络 RTT |
| 合法企业搜索响应 | **未取得**；连通性验收 **未通过** |
| 企业记录 / 不同 UEN / 分页 | 未能确认，保留 NULL；未解析企业记录，不表示匹配数量为 0 |
| 长期企业内容写入 | **0**；无暂存、候选、观察、正式客户或 CSV 写入 |
| 元数据 / 次行业 / 翻页 / 重试 / 其他 API | 全部 **0 次** |
| API 费用估算 | **US$0**；公开接口免费，未查账单 |

请求范围继续是 `resource_id=d_c0650f23e94c42e7a20921f4c5b75c24`，Primary SSIC 23951、offset 0、limit 1，fields/filters/sort 与第 9 节完全一致，特别是 `sort=c_322p00t869opgquhk4es1e16t asc`。此错误并不证明该 c_* ID 在其他参数中不可用。[官方查询参数规范](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)

安全诊断原样列出如下，**这不是原始服务器正文**：

```json
{
  "http_status": 409,
  "api_error_code": null,
  "api_error_type": "Validation Error",
  "category": "request_parameters",
  "reason": "unknown",
  "response_kind": "ckan_error",
  "field_paths": ["sort"],
  "body_state": "parsed",
  "server_explanation": null
}
```

请求时间：2026-10-13 15:25:34.951803–15:25:35.636719，Asia/Singapore（UTC+08:00）。

- 新授权 ID：`acra_task5_2_1_2e0c6b66d19947eeb2d801d8830c2970`。
- 新执行 ID：`b415d717-179c-4a0c-af45-ffccdde082a3`。
- 新调用 ID：`7e399760-9c1c-4642-8758-3201f95ff6e2`，本运行 sequence=1。
- 新授权文件：`data/authorizations/acra_task5_2_1_2e0c6b66d19947eeb2d801d8830c2970.json`。
- 一次性执行保护：`data/diagnostics/task5_2_1_live_claimed.json`，保留，不删除、不复用。
- 真实安全结果：`data/diagnostics/task5_2_1_live_result.json`，并同步至新 ACRA run 的统计 JSON。

### 11.2 专用入口与离线预检

新增文件：

| 文件 | 实际用途 |
| --- | --- |
| `src/verdantrock_leads/b2b_sources/acra/diagnostic.py` | 专用单次搜索；独立授权模型，绑定 config/request hash；固定 C/23951/1/0 及历史 9 个字段；只执行一次 search，不调用 metadata 或企业暂存 |
| `scripts/task5_2_1_single_diagnostic.py` | prepare/execute/verify 入口；独立备份与新授权；独占标记在请求前写入，任何失败保留该标记；只输出安全统计 |
| `tests/test_task5_2_1_single_request.py` | 新增 13 项离线验收，覆盖单次调用、空结果、错误停止、授权重用拒绝、参数/字段/过滤/数量/权限验证及不持久化企业内容 |
| 本报告第 11 节 | 追加真实结果，保留之前的阶段记录 |

原三步 `execute_pilot` 与 `acra search --execute` 没有被修改或用于此次联网。新单次授权不会绕过原三步流程的授权校验，也不会修改 YAML 限额。

预检使用已获授权的历史元数据（未联网重取），同时核对现有计划和实际 PreparedRequest。方法 GET、正文为空、无重复参数、filters 一次解码为精确字典、limit=1/offset=0。配置 hash 与前阶段一致；可选 data.gov.sg Key 未配置，保持 keyless public testing。

正式库 revision 0007、OSM revision osm0001，integrity=ok、foreign_key_check=0；RightsGrant 配置通过。企业格式、UEN、SSIC、法人类型、状态及字段许可验证只在内存进行；若服务器额外返回非允许字段，则判定 schema_changed，不接受为有效投影。

预检相关测试实际 **106 项通过，39.11 秒**。其中 HTTP 200、空结果等案例均为模拟响应，不能代替本次真实 HTTP 409 结果。

本次联网后，在阻断真实 socket connect / Requests HTTPAdapter.send 的条件下执行全量离线回归：**384 项通过，失败 0、错误 0、跳过 0，144.96 秒，退出码 0**；原 371 项与本次新增 13 项全部通过。证据：`data/diagnostics/task5_2_1_live_full_regression.log`、`task5_2_1_live_full_regression.xml`。回归里的模拟成功响应不改变本次真实联网未通过的结论。

### 11.3 数据与授权完整性

本次请求前另行备份：

- `data/backups/task5_2_1_before_2e0c6b66d19947eeb2d801d8830c2970_leads.sqlite3`。
- `data/backups/task5_2_1_before_2e0c6b66d19947eeb2d801d8830c2970_osm_leads.sqlite3`。

本次核验基线：`data/diagnostics/task5_2_1_live_baseline.json`。请求后核验：`task5_2_1_live_integrity.json`；最终测试及报告更新后再次核验：`task5_2_1_live_final_integrity.json`。

| 对象 | 请求前 → 请求后 |
| --- | --- |
| 原企业 / 地点 / source_records | 5 / 5 / 5 → **5 / 5 / 5** |
| OSM 要素 / Google Place ID | 27 / 38 → **27 / 38** |
| 原复核事项 / 字段证据 | 39 / 33 → **39 / 33** |
| ACRA runs / calls | 1 / 2 → **2 / 3**，仅新增本次各 1 条 |
| ACRA candidates / observations / actions | 0 / 0 / 0 → **0 / 0 / 0** |
| 旧授权、旧执行标记、旧运行/调用记录、旧配置 | 全部原有内容保持一致 |
| OSM 数据库 | 全部行及整文件哈希一致 |
| 正式企业及人工核实数据 | 所有旧行哈希保留，非账本表整体完全一致 |

两库完整性为 ok，外键错误 0，版本不变。正式 SQLite 文件因新增本次账本而变化，**不宣称整文件哈希相同**；原 ACRA failed run 与两条调用记录未改写。新旧授权和一次性标记均保留。SSIC 2025、RightsGrant、Google US$1 月预算及原请求限制未修改。

未输出或保存密钥、原始错误响应、企业名称/UEN/地址/联系方式、原始请求头；只新增授权、请求计划、安全摘要与系统统计。未调用 Google、Overpass、商业数据服务或官网，未下载整份 ACRA 数据集。

### 11.4 下一步最小修复建议（未执行）

**优先围绕 sort 排查，不更换 fields/filters、不扩大行业或分片。**

1. 根据服务器明确的 `Validation Error + sort`，建议下一次仅验证省略可选 sort 的同范围请求；保持 resource_id、fields、filters、limit=1、offset=0 完全一致。官方规范将 sort 列为可选，但不能保证删掉 sort 后其他参数就通过。此处只提出修改建议，**没有修改当前已授权请求或发送第二次请求**。[官方 sort 定义](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)
   代码改动应局限于 `ACRAAdapter.search_parameters` 的显式可选 sort 参数和诊断计划的 request hash 绑定：关闭时完全省略 query 中的 sort 键，原三步采集的默认行为保留；增加“无 sort 仍精确过滤且仅 1 请求”的离线测试。不得将“关闭 sort”自动作为失败重试或分页采集方案。本轮没有实施这项待授权修改。
2. 若需要稳定遍历或确定真实列名，应先向 data.gov.sg 官方确认：该 C 分片 Datastore 的排序列标识应使用 metadata 的 c_* map key、metaMapping.name 还是其他名称；允许的 sort 格式/排序字段是什么；是否存在该 Dataset 的查询能力限制。可以提供 Dataset ID、sort 值、时间、HTTP 409、安全类型和路径，不提供 Key、企业内容或原始错误正文。官方 rate-limit 文档列出支持联系方式，本轮没有发送任何邮件或支持请求。[官方支持信息](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)
3. 暂不推断 fields/filter 正确，或认为“所有 c_* ID 都不能用于 Datastore”；尚未取得搜索 `result.fields`，字段映射和 SSIC 列类型仍待确认。
4. 官方 Filtered Download 可作为后续候选方案，但不作为本次自动兜底：它使用 GET requestBody 的 columnNames/filters，通常需 initiate、poll、文件下载；没有明确行数上限。必须另行授权次数、字节量、投影及非个人数据处理，不能复用本次剩余额度（本次已无余额）。[官方下载规范](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)

建议先向官方确认 sort 列标识；若用户希望再做单次验证，可独立授权“省略 sort，其余不变”的一次请求。没有保证此方案能成功，也没有自动建立下一次授权。

### 11.5 最终验收结论

单次真实诊断执行完成，遵守 **1 次请求、0 次重试、0 次翻页、0 条企业长期写入**。相比前阶段，问题已由“仅知道 HTTP 409”定位到“服务器 sort 参数 Validation Error”。具体无效原因仍需官方字段/排序规范或新的独立授权验证。

**ACRA 企业搜索连通性验收仍未通过**；不存在可认定为真实企业搜索成功的 HTTP 200 响应。费用估算 US$0，不新增收费服务或 Google 预算。[公开 API 免费说明](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)

真实结果、模拟测试及尚未确认的原因已分别标注。完成此次诊断后停止，不发第二次联网请求，不进入后续阶段。
