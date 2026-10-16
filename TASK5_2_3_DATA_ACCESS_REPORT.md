# 任务 5.2.3｜ACRA 字段映射与替代数据访问调查

调查日期：2026-10-13（Asia/Singapore）。**本阶段未调用 ACRA 企业数据 API，也未下载 CSV。** 现有证据尚不能确认 Datastore Search 对 C 分片接受的 `fields` / `filters` 标识；Filtered Download 有官方列投影和行过滤接口，但对这个数据集的过滤、响应体及隐私边界还缺少实证。**下一次真实企业采集目前不具备执行条件。**

## 1. 字段映射调查

现有 `data/diagnostics/task5_2_live_result.json` 是 2026-10-13 获授权的真实元数据请求摘要：C 分片 Dataset ID 为 `d_c0650f23e94c42e7a20921f4c5b75c24`，CSV 格式，53 个元数据列标识，数据更新时间 `2026-09-16T10:00:37+08:00`。保存了 `columnMetadata` 的 `c_*` 键与列标题，却**没有保存** `metaMapping.name`、`dataType` 整数原值或原始 CSV 表头。为了避免再次调用数据 API，这些缺失值无法在本阶段恢复。[官方元数据 schema](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata)

| 内部字段 | 已保存的元数据标识 | 已保存的列标题 | 官方 C 页面“Column name”/候选原列名 |
| --- | --- | --- | --- |
| UEN | `c_322p00t869opgquhk4es1e16t` | Uen | `uen`：页面明确列出 |
| 名称 | `c_6teomwettcmj27g70qaoq0srp` | Entity Name | `entity_name`：页面明确列出 |
| 法人类型 | `c_crjobozp0qz4yl77zs7zqt3l0` | Entity Type Description | `entity_type_description`：页面明确列出 |
| 登记状态 | `c_1yr6lbxgepj56ioj2hbmb6rxn` | Entity Status Description | `entity_status_description`：页面明确列出 |
| 成立日期 | `c_4i4rsvlzwpshzto7u5zdibind` | Registration Incorporation Date | `registration_incorporation_date`：页面明确列出 |
| 主 SSIC | `c_7t001n9rq4ae7j4jg7a6mr8eq` | Primary Ssic Code | `primary_ssic_code`：**待证实的候选名称** |
| 主 SSIC 描述 | `c_ahn670c1he79spam4ldmovx54` | Primary Ssic Description | `primary_ssic_description`：**待证实的候选名称** |
| 次 SSIC | `c_nbmsl7mvhhluozkg8faylzxg` | Secondary Ssic Code | `secondary_ssic_code`：**待证实的候选名称** |
| 次 SSIC 描述 | `c_ah4a3pjnq5n589o9em5mmlk8t` | Secondary Ssic Description | `secondary_ssic_description`：**待证实的候选名称** |

[官方 C 分片页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)列出前五个对应的 `Column name`，并在数据浏览器中把 Primary / Secondary SSIC Code 标为 **Text**，成立日期标为 **Date (YYYY-MM-DD)**。该页面的当前可读列名表没有向本次调查提供后四项的完整 `Column name`，所以代码中的后四个 snake_case 名称只是候选；**没有把它们写成已验证的 CSV 表头或 API 列名**。官方页面列名也不能自动等同于 `metaMapping.name`、实际下载文件表头或 Datastore 查询字段名。数据集的 SSIC 版本仍取自项目规则配置；元数据本身未明确证明所有记录均遵循 SSIC 2025。

当前 `ACRAAdapter.search_parameters` 用元数据 `c_*` 键构造 Datastore `fields`、`filters`。任务 5.2.1 在带 `sort` 的有界查询中收到 HTTP 409 / `Validation Error` / 字段路径 `sort`；任务 5.2.2 完全省略 `sort`，其余参数不变，仍收到 HTTP 409，字段路径转为 **`fields`**。服务器没有返回可安全确定的具体无效 ID、接受的替代列名或成功的 `result.fields`。[任务 5.2.2 证据](TASK5_2_2_ACCEPTANCE_REPORT.md)

[Datastore Search 官方规范](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)只定义 `fields` 为字符串、`filters` 为字典形式的字符串，以及 `sort` 可选；没有写明本 C 分片的 `columnMetadata.map` 键、`metaMapping.name`、页面 `Column name` 与 Datastore 实际列标识之间的等价关系。因此：

- **为何拒绝 `fields`**：仅确认服务器把本次请求归类为 `fields` 参数验证失败；具体名称、组合、顺序或投影能力的问题尚未确认。
- **官方建议的 Datastore 字段名**：目前未找到针对该分片的明确官方说明；不能把页面 snake_case 列名当作已被 Datastore 接受。
- **`filters` 字段名与类型**：真实搜索未取得合法响应，无法断定 `c_*` 或 snake_case 哪一种可用；官方页面显示 SSIC 为文本，使字符串 `"23951"` 有依据，但服务端精确过滤仍未验证。
- **原始 CSV 表头**：没有下载文件，尚未直接观察；页面 `Column name` 不是文件表头的实测证据。

## 2. 官方支持入口与可直接提交的英文咨询

平台 API 支持：[data.gov.sg API rate limits / contact](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)，邮箱 **support@data.gov.sg**。该 [C 数据集页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)另列数据集联系人 **shameem_mustaffa@acra.gov.sg**；查询接口语义优先咨询平台团队。**下列内容仅为草稿，未发送。**

```text
To: support@data.gov.sg
Subject: ACRA C dataset d_c0650f23e94c42e7a20921f4c5b75c24 — Datastore fields validation and filtered access

Hello data.gov.sg API team,

We are developing a bounded, privacy-conscious validation of non-personal
corporate entities in the ACRA Information on Corporate Entities ('C') dataset
(dataset ID d_c0650f23e94c42e7a20921f4c5b75c24).

The dataset metadata call succeeded and exposed 53 columnMetadata keys of the
form c_*. A Datastore Search request with sort returned HTTP 409 / Validation
Error with the safe error field path "sort". A later one-request diagnostic
omitted sort entirely; it returned HTTP 409 / Validation Error with the safe
error field path "fields" (13 October 2026, approximately 07:58:44 UTC).
We do not have a successful search response and are not assuming that any
other parameter has been accepted by the service.

The latter request used resource_id=d_c0650f23e94c42e7a20921f4c5b75c24,
limit=1, offset=0, no sort, and a filters value equivalent to:
{"c_7t001n9rq4ae7j4jg7a6mr8eq":"23951"}
The fields value contained these nine metadata keys, in this order:
c_322p00t869opgquhk4es1e16t,c_6teomwettcmj27g70qaoq0srp,
c_crjobozp0qz4yl77zs7zqt3l0,c_1yr6lbxgepj56ioj2hbmb6rxn,
c_4i4rsvlzwpshzto7u5zdibind,c_7t001n9rq4ae7j4jg7a6mr8eq,
c_ahn670c1he79spam4ldmovx54,c_nbmsl7mvhhluozkg8faylzxg,
c_ah4a3pjnq5n589o9em5mmlk8t

Could you please confirm:
1. Which identifiers should this dataset use in Datastore Search fields:
   columnMetadata map keys, metaMapping.name, dataset-page Column name values,
   or another form? Would the nine-column projection be supported?
2. Should filters use the same identifiers, and does an exact string filter
   on Primary SSIC Code = 23951 work for this dataset?
3. Can the server combine that filter with Entity Type Description = Local
   Company using AND, so no sole-proprietor names are returned?
4. Can either Datastore Search or Filtered Download return only the named
   corporate columns, excluding all address, officer, former-name and audit
   fields before the data is transferred?
5. For this ACRA dataset, do you recommend Datastore Search or Filtered
   Download for a small, filtered and projected pilot? If Filtered Download,
   which column names should columnNames and filters.columnName use? Is the
   documented JSON request body accepted with GET for both initiate and poll?
   What are the poll readiness states and download URL origin? Can file size
   be known before downloading, and is there a server-side row/byte cap?

Please provide a minimal safe example if possible. We are not requesting
unfiltered personal data. No API key, raw response body, enterprise record,
request header or signed URL is included in this message.

Thank you.
```

## 3. 官方 Filtered Download 协议与安全边界

[官方 Download Dataset 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)提供 CSV 数据集的 `GET /v1/public/api/datasets/{datasetId}/initiate-download`，随后 `GET .../poll-download`。两者的 OpenAPI 均列出可选 JSON `requestBody`：`columnNames` 字符串数组，以及包含 `columnName`、`type`、`value` 的 `filters` 数组；`EQ` 是区分大小写的精确比较。Poll 成功响应中的 `data.status` 与 `data.url` 用于判断下载是否就绪。文档没有给出这个 C 分片的真实列别名、多个过滤条件是否作 AND、状态枚举、生成时间、预计文件字节数或返回文件的服务端上限；GET 携带请求体的客户端/中间层行为也还需官方确认。

在**上述事项获确认后**，最小的 Filtered Download 设计是：

1. 限 C 分片；请求体仅投影 UEN、名称、法人类型、登记状态、成立日期、主/次 SSIC 及描述九列；不投影注册地址、负责人、曾用名、审计机构或联系方式。
2. 服务器端使用 `Primary SSIC Code EQ "23951"`，同时以 `Entity Type Description EQ "Local Company"` 限定法人；多条件 AND 语义必须先获确认。`columnNames` 和 `filters.columnName` 使用同一套经官方确认的列名。
3. `initiate` 一次、`poll` 一次；若未就绪，记录状态并停止，不自动连续轮询。Poll 返回的 URL 视作不可信且可能含签名参数：将来只允许经核实的 HTTPS 主机、禁止跳转，不把完整 URL 写入日志。
4. 取得文件 URL 后单独一次流式 GET；若有 `Content-Length`，先与本地 2 MiB 上限比较；无长度时逐块计数，超限立即中止。严格检查 UTF-8、CSV 表头必须恰好是九个获授权列、单行 64 Ki 字符、最多处理 10 行；过滤结果不符即停止。若文件不是所请求的投影，立即丢弃，不做“下载全量再删除”。
5. 只有在真实请求证实投影、过滤和文件结构后，才可把合法且非个人的行交给现有 `ACRAAdapter` → `RightsGrant` → `ACRAService.stage`；由 UEN 唯一约束、SSIC 规则及 review_queue 保守处理。登记行业匹配仍不等于实际工厂或销售资格。正式企业库提升仍走原人工准入与任务 4 独立证据流程。

当前 [官方 C 分片页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)显示全文件约 **43.6 MB、14.06 万行**；这只是页面当前全量文件大小，**不是**筛选文件的预计大小，也不能当作服务端容量上限。文档说明列/行过滤可选，理论上不必下载完整分片，但尚未证明该分片能按拟定字段与条件正确生成安全的部分文件。文件 URL 返回后可能有 HTTP `Content-Length`，文档并未保证；本地 2 MiB 截断也不能证明服务端不会先发送个人数据。因此，未确认服务器投影/过滤前**不能保证只获取非个人资料**。[开放数据许可](https://data.gov.sg/open-data-licence)允许一定商业使用，要求署名，但不授予个人数据或第三方权利。

## 4. 已实现的离线代码与验证

新增独立模块 `src/verdantrock_leads/b2b_sources/acra/filtered_download.py`，**没有 HTTP、文件落盘或数据库写入方法**。其 `preview()` 只生成 `network_ready=false` 的候选请求体：九个暂定 snake_case 列名、Primary SSIC 23951 和 Local Company 两个 `EQ` 条件；明确标记服务器投影和多条件过滤均未经确认。`validate_csv_chunks()` 对合成字节流做 2 MiB、10 行、64 Ki 字符/行、UTF-8、严格表头及 SSIC 校验，然后复用现有 ACRA DTO 和 RightsGrant 规则；输出记录标为 `synthetic=True`，正式暂存服务会拒绝它们。额外个人字段会在读取下一块之前被拒绝，下载方案不会改动原 Datastore 适配器。后四个候选列名和服务端过滤规则在此模块中**不是生产可用声明**。

新增 `tests/test_task5_2_3_filtered_download.py` **10 项**，覆盖协议预览、合成记录解析、个人列拒绝、SSIC 过滤、UTF-8、2 MiB 与 10 行限制、非公司实体排除、已知全分片大小的事前拒绝，以及在**临时测试数据库**调用现有 `ACRAService.stage` 后按 UEN 幂等去重并生成一条复核事项。该最后一步仅使用 `allow_synthetic=True` 的测试模式，没有真实企业资料。未来正式适配需在官方确认和另行授权后实现有界 HTTP、服务器响应验证、真实投影证据及独立账本，才能考虑 `synthetic=False`。

全量回归在阻断 socket 与 Requests 真实发送的条件下执行：**399 项通过、失败 0、错误 0、跳过 0，142.48 秒**。证据：`data/diagnostics/task5_2_3_final.xml`。离线测试证明本地协议约束和历史模块兼容性，**不证明** Filtered Download 对 C 分片真实可用。

两库只读核验：正式库 revision `0007`、OSM 库 `osm0001`；`integrity_check=ok`、外键错误 0。旧行与旧授权、执行标记、报告及配置哈希均保持一致；正式库仍有企业 5、地点 5、source_records 5、人工复核 39、Google Place ID 38、字段证据 33，OSM 要素 27；ACRA runs/calls 3/4、候选/观察/操作 0/0/0。本阶段**新增真实 API 调用 0、正式数据库写入 0、迁移 0**。核验复用了任务 5.2.2 的历史基线与只读校验逻辑。

## 5. Datastore 与 Filtered Download 比较及下一次试点

| 问题 | 方案 A：官方确认后的 Datastore | 方案 B：官方确认后的 Filtered Download |
| --- | --- | --- |
| 当前接口证据 | 真实元数据 HTTP 200；两次有界搜索 HTTP 409，最后一次指向 `fields`；列名未确认 | 官方文档定义投影和过滤协议；**本数据集未实测** |
| 最小网络动作 | 一次有界 GET，`limit=1`、`offset=0`，只请求获确认的非个人列及获确认的法人+SSIC过滤 | 最少一次 initiate、一次 poll、若已就绪再一次文件 GET；未就绪则停，可能还需以后另行授权的 poll |
| 最大可能数据量 | 通过 `limit=1` 约束返回行数；客户端仍限现有 2 MiB 响应 | 服务端筛选文件大小未知、文档无行/字节上限；当前全分片约 43.6 MB；未来客户端最多接受 2 MiB、10 行，超限中止 |
| 个人数据隔离 | 必须先确认服务器可同时执行合法实体过滤和字段投影；目前无法保证 | 必须先确认 `columnNames`、AND 过滤和实际 CSV 表头；目前无法保证 |
| API 费用 | 官方公共 API 免费，估算 US$0；仍受配额限制 | 官方公共 API 免费，估算 US$0；额外文件传输与等待资源需评估 |
| 成功标准 | HTTP 200、`success=true`、`result.fields` 恰为授权范围、最多 1 行、过滤值和法人类型正确、UEN/权利校验通过 | initiate/poll 合法且文件就绪；只返回获授权列、SSIC 与法人过滤正确、文件大小/行数合规、UEN/权利校验通过 |
| 失败即停 | 409/403/429、额外列、错误过滤、超资源上限或未知许可，均停且不换参重试 | 请求体不被接受、未就绪、URL 来源不明、额外列、超资源上限或个人数据混入，均停；无全量兜底 |
| 后续暂存 | 仅合法企业行可经现有 UEN 幂等暂存及人工复核；不得自动成为销售客户 | 同左；需先把经验证文件接入独立传输层，当前离线模块不能写正式库 |

**推荐路线：先向官方取得字段标识、SSIC 文本过滤、法人类型过滤与投影能力的明确答复；确认后优先选方案 A 做单次 `limit=1` 试点。** 它天然限制行数和请求数。只有当官方确认 Datastore 不适用，且证明 Filtered Download 的列投影与多条件过滤能在服务器端生效、文件体积可安全约束时，才选 B。官方文档**没有给出针对 ACRA C 分片的 A/B 推荐**，因此本报告的选择是基于项目隐私与资源约束的工程判断，不代表官方推荐。[Datastore 规范](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)、[Filtered Download 规范](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)

**下一次真实试点：目前暂停。** 待官方答复后，另建独立授权 ID、执行 ID、一次性标记与请求哈希；只执行获确认参数的 1 次 Datastore GET，或明确定额的 Filtered Download 1+1+1 请求链；执行前备份、比对配置和历史数据。若官方仍不能确认列名、过滤语义或个人数据隔离，则继续暂停 ACRA 接入，不作猜测式试探，也不进入正式企业候选入库。
