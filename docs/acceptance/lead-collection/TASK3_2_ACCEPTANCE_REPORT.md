# 任务 3.2｜Google Places API HTTP 400 专项排障最终报告

日期：2026-10-11（Asia/Singapore）。阶段：**用户更新并核对凭据后，已获新的独立授权并完成一次IDs-only真实复测；连通性验收通过，已停止请求**。

**最终结论：更新凭据后的本次真实请求返回HTTP200，成功校验20个不同Place ID及下一页标记，Google Places API (New) IDs-only连通性验收通过。本轮恰好1次请求，未翻页、未重试、未调用Details，新增估算费用US$0。只保存允许的Place ID和系统统计，未保存Google企业内容；原有Overture、OSM及人工复核数据保持完整。**

以下第1至第9节保留最初离线阶段记录，第10节保留上一次HTTP400 / `API_KEY_INVALID`的真实复测记录，均为历史阶段。**第11节为更新凭据后本轮真实执行结果及当前最终状态**；历史“未通过”“尚未授权”不代表当前验收结果。

## 1. 根因结论

任务 3.1 的历史结果为 HTTP 400 / `api_http_400`，执行 ID `0da56ea4-1b23-4075-b93a-fe7b11b19331`。当时没有保留完整错误正文，也没有保存标准 status、ErrorInfo 或 BadRequest。因此 **HTTP 400 的确切根因仍为 `unknown`**；不能确认 Key 无效、服务未启用、计费异常、权限异常或某个请求字段错误。

已查到背景描述与代码的差异：实际代码使用 `POST https://places.googleapis.com/v1/places:searchText`，不是 `POST /v1/places`。任务 3.1 脚本沿用该适配器，离线检查也确认当前实际构造这个正确 URL。历史证据没有保存网络层请求正文，本轮序列化检查属于对当前代码的可复现检查，不冒充历史原始抓包。

按官方文档逐项核对，目前没有发现本次吉隆坡请求结构不合规范。**没有依据去更换 Key、删除地域限制或修改原请求参数。** 已修复的确定问题是错误诊断信息不足及诊断信息没有穿过适配器到达服务层的问题；没有宣称已经修复历史400本身。

## 2. 请求参数核对

参照[Text Search REST 参考](https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places/searchText)和[Text Search 指南](https://developers.google.com/maps/documentation/places/web-service/text-search)，核查日期为2026-10-11。

| 检查项 | 当前实现及检查结果 |
|---|---|
| Key变量名 | 配置为 `GOOGLE_MAPS_API_KEY`，与读取代码一致 |
| Key来源 | 当前从项目根 `.env` 读取，确认非空；进程变量优先，不覆盖、不展开变量、不执行命令 |
| Key格式检查 | 请求头字符检查通过；这不证明 Key 有效或有权限 |
| URL / 方法 | `https://places.googleapis.com/v1/places:searchText` / POST，符合官方接口 |
| `X-Goog-Api-Key` | 适配器设置该头；离线序列化使用模拟Key，真实Key不进入审计输出 |
| `X-Goog-FieldMask` | 任务3.1 verification组合：`places.id,places.displayName,places.types,places.attributions,nextPageToken`，字段有效，属于Pro档 |
| Content-Type | `requests` 使用 `json=` 自动生成 `application/json`；用 PreparedRequest 离线验证 |
| JSON序列化 | 实际由 `requests.Request.prepare()` 生成，不是仅检查手写字典 |
| `textQuery` | `ready mix concrete Kuala Lumpur`，非空字符串 |
| `pageSize` | 整数20，符合1–20范围；未传已弃用的 `maxResultCount` |
| `languageCode` / `regionCode` | `en` / `MY`；语言与双字符地区格式符合当前示例规范 |
| 地理结构 | `locationRestriction.rectangle.low/high`；low为西南，high为东北，坐标使用数值 |
| 地理模式冲突 | 没有同时传 `locationBias` |
| 分页 | 初始请求没有 `pageToken`；单页，不跟随令牌 |
| 重复字段 / null / 多余参数 | 构造的JSON未出现；未传搜索执行参数 `max_pages`、`max_records` 等内部控制字段 |

本轮离线序列化出的业务正文如下，不包含任何Key或原始请求头：

```json
{
  "textQuery": "ready mix concrete Kuala Lumpur",
  "languageCode": "en",
  "regionCode": "MY",
  "pageSize": 20,
  "locationRestriction": {
    "rectangle": {
      "low": {"latitude": 3.033554200000026, "longitude": 101.6151785},
      "high": {"latitude": 3.2443252, "longitude": 101.7591999}
    }
  }
}
```

范围复用任务3.1保存的 geoBoundaries 吉隆坡行政边界矩形；矩形不等于严格行政区域，可能包含行政区外部分地点。本轮未修改地理配置，也未执行新的地理下载。

## 3. 确定的诊断缺陷与修复

参照[Google AIP-193 错误规范](https://google.aip.dev/193)及[官方 ErrorInfo/BadRequest 定义](https://github.com/googleapis/googleapis/blob/master/google/rpc/error_details.proto)，机器可读错误应优先使用标准 status、ErrorInfo 和字段违规信息，不能仅凭HTTP400推测原因。

改进如下：

1. 新增独立 `google_errors.py`，在内存中解析最多8 KB错误正文。
2. 保留安全HTTP状态、白名单Google标准状态、白名单ErrorInfo reason/domain、已知BadRequest字段路径。
3. 原始 message、metadata、description、未知字符串及任意修复建议均不输出或持久化；未知reason/domain标记 `unknown`，非白名单字段路径省略。
4. 内部分类区分 `api_key`、`service_enablement`、`billing`、`permissions`、`authentication`、`request_parameters`、`quota`、`server`、`unknown`；固定修复提示由程序提供。
5. 格式错误、超长正文及原因冲突保留未知，不把HTTP状态当成Key无效证据。
6. ProviderError → SearchBatch → service → CLI的安全诊断可完整传递；服务层在写运行统计和日志前再次过滤，防止自定义适配器夹带敏感内容。
7. 保持原固定错误码兼容；参数错误补充 `api_invalid_argument`。没有更换URL、修改搜索参数、改写配额或增加重试。

示例映射均由离线fixtures验证，**不是本次服务器实际返回的原因**：

| 机器证据 | 内部错误码 / 类别 | 条件性处理 |
|---|---|---|
| `API_KEY_INVALID` | `api_key_invalid` / api_key | 在正确项目确认Key是否有效、是否复制正确；必要时替换本地凭据 |
| `SERVICE_DISABLED` | `api_service_disabled` / service_enablement | 在Key所属项目启用 Places API (New) |
| `BILLING_DISABLED` | `api_billing_disabled` / billing | 检查项目关联的有效计费账户 |
| `API_KEY_*_BLOCKED` | `api_key_restricted` / permissions | 检查API和应用限制与服务器端请求是否匹配，不删除或放宽限制 |
| `IAM_PERMISSION_DENIED` | `api_access_denied` / permissions | 核查项目权限 |
| `INVALID_ARGUMENT`或已知fieldViolations | `api_invalid_argument` / request_parameters | 按安全字段路径核对官方请求schema；标准状态本身不证明具体字段或Key错误 |
| 没有可靠机器证据 | 保留HTTP错误码 / unknown | 等待新的明确授权后取得安全服务器诊断 |

## 4. Google Cloud设置

没有获得Cloud Console账户状态，不能判断某项配置确实需要修改，也不能将原因排序为“更可能是Key”。建议在对应项目核查以下项，依据后续ErrorInfo再修改：

- Key所属项目是否正确，Key是否仍有效。
- 是否启用 **Places API (New)**，而不仅是旧版Places API。
- 是否关联有效计费账户。
- Key的API限制是否允许 Places API (New)；应用限制是否匹配当前服务器端调用方式及允许的出口地址。
- 如返回权限或配额证据，再检查对应权限或配额；不解除安全限制，不增大预算。

依据[官方项目设置指南](https://developers.google.com/maps/documentation/places/web-service/get-api-key)。本轮没有更改Cloud账户、Key、项目权限或任何限制。

## 5. 自动化与离线检查

最终完整测试：**86 passed，0失败，9.78秒**。原有71项全部通过，新15项覆盖：六类机器reason、BadRequest路径过滤、五种未知/损坏/超长正文、适配器诊断传递、服务层日志及数据库过滤、真实requests序列化（禁止网络send）。

先观察新增诊断测试失败，再实现并验证通过。独立新增测试首先15项通过，全量随后86项通过。依赖检查27个包兼容；`git diff --check`通过。

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp .pytest-tmp/task32-delivery --tb=short --junitxml data/diagnostics/task3_2_pytest_final.xml
uv pip check --python .venv/Scripts/python.exe --cache-dir .uv-cache

# 可复现的离线审计，没有真实执行选项
.\.venv\Scripts\python.exe scripts\diagnose_google_task3_2.py
```

离线审计使用模拟Key及内存账本，拦截真实send；输出中明确标记 `offline_only`、`real_google_requests: 0`，不修改正式调用账本，不将模拟HTTP200当作真实连通成功。

证据：

- [离线序列化审计](../../../data/diagnostics/task3_2_offline_385c1e25-b926-421c-a43c-9ca90cf8f60b.json)，独立诊断任务ID `385c1e25-b926-421c-a43c-9ca90cf8f60b`。
- [最终JUnit结果](../../../data/diagnostics/task3_2_pytest_final.xml)。
- [数据保持检查](../../../data/diagnostics/task3_2_preservation_check.json)。
- [密钥检查布尔结果](../../../data/diagnostics/task3_2_secret_check.json)。

## 6. 授权、真实请求及费用

| 项目 | 当前结果 |
|---|---|
| 新的真实复测授权 | **尚未取得**；本任务明确要求离线诊断后再授权 |
| 本轮真实Google请求 | **0** |
| 历史Google请求 | 保持1次（任务3.1） |
| 本轮真实HTTP响应 / 安全错误码 | 无真实调用，无新响应；不得用fixture替代 |
| 历史响应 | HTTP400 / `api_http_400`，根因unknown |
| 本轮新增费用 | US$0，未调用 |
| 历史账本保守预留 | US$0.032，实际账单费用仍未核实 |
| 月预算 | 保持US$1.00，配置文件字节不变 |
| 是否已满足连通性验收 | **否**；尚未取得真实HTTP200和合法响应 |

## 7. 数据库与秘密保护

只读核对前后文件指纹：正式 `data/leads.sqlite3`、`data/osm_leads.sqlite3`、任务3.1执行标记、任务3.1真实证据、provider配置和预算配置全部字节一致。两份SQLite的 `PRAGMA integrity_check` 均为 `ok`；正式Alembic版本仍为 `0004`。

- 正式企业5个、人工复核动作0条、Google Place ID 0条；未创建、重置或清空任何正式数据。
- 正式账本仍只有1次Google调用和32000 microusd估算，未新增离线fixture调用。
- 没有结构变更，无Alembic迁移；本轮没有对正式数据库写入，因此无需执行迁移备份。
- `.env`仍被Git忽略且未跟踪；没有输出真实Key或更改 `.env`。
- 在日志、导出及两份数据库共29个文件中，只在内存中检查真实Key字节是否出现，结果为未检出；证据仅保存布尔结果，不保存Key、片段或其摘要。
- 新诊断测试确认敏感fixture文本不进入结果、数据库或日志；不持久化Google企业内容。

## 8. 本轮文件变更

新增：

- `src/verdantrock_leads/multi_source/google_errors.py`：有限读取、白名单诊断及分类。
- `scripts/diagnose_google_task3_2.py`：离线序列化审计；没有联网执行选项。
- `tests/test_task3_2.py`：15项专项回归测试。
- 本阶段性报告。

修改：

- `multi_source/http.py`：携带安全诊断，保持原代码接口兼容。
- `multi_source/types.py`：ProviderError与SearchBatch增加可选诊断字段。
- `multi_source/google_places.py`：保留请求失败的安全诊断。
- `multi_source/service.py`：重新过滤诊断后写入运行统计或日志。
- `multi_source/cli.py`：输出安全诊断。
- `README.md`：离线运行方式与授权要求。

没有修改国家、区域、预算配置、原验收标记、数据库结构、旧数据或Key加载行为。

## 9. 复测前提出的一次复测方案（历史记录）

**以下仅为待审批方案，本轮没有执行：**

- 使用新的独立真实诊断任务ID和授权记录；不删除或复用任务3.1执行标记。
- 同一POST端点、同一 `ready mix concrete Kuala Lumpur`、同一矩形；最多20条、1次、1页、零重试，不请求Details或其他API。
- 建议仅将Field Mask从verification组合减少为既有 `ids` profile：`places.id,nextPageToken`。不改JSON其他参数，不连续试探。
- 此变化去掉名称、类型及署名字段，专用于验证认证及请求格式；不提供行业判断。[当前官方计费表](https://developers.google.com/maps/billing-and-pricing/pricing)列Text Search Essentials (IDs Only)为无限免费用量，现有账本估算为US$0；仍须用项目正常API和计费设置，不增加月预算。
- 如果希望复测原Pro掩码而不改变任何字段，须在授权中明确；保守估算仍为US$0.032/次。
- 只有真实HTTP200且响应结构合法才通过。HTTP200空结果仅表示连通，不证明发现企业；非200则只报告安全诊断，单次后停止。
- 成功时仅保存政策允许的Place ID、系统调用统计及授权信息；不写企业内容到正式企业表或CSV。

离线阶段当时按用户任务第5、8节要求停止等待。之后已获得用户新的明确授权，并严格执行下述唯一一次复测；本报告更新后停止，不进行全球搜索、调度、泛微对接或界面开发。

## 10. 上一次获授权的真实IDs-only复测（历史记录，HTTP400）

### 10.1 授权及任务记录

用户明确授权一次 Text Search (New) IDs-only 真实联网复测，固定原关键词、原范围及 `places.id,nextPageToken`；不翻页、不重试、不调用Details、不改变Key、安全限制或US$1月预算。

- 独立诊断任务ID：`35102319-ef47-4a56-9711-ad5fb5c950f2`。
- 实际provider运行ID：`1f2c2b0b-1406-49aa-a250-59a4ef3e8311`，与历史运行ID不同。
- [独立授权记录](../../../data/diagnostics/task3_2_real_authorization.json)：发送前用独占创建保存授权来源、范围、掩码和次数限制，同时作为单次执行标记；不删除或覆盖历史标记。
- [调用前SQLite备份](../../../data/backups/task3_2_pre_retest_35102319-ef47-4a56-9711-ad5fb5c950f2.sqlite3)，备份完整性检查通过。
- [真实结果证据](../../../data/diagnostics/task3_2_real_evidence.json)。
- [实际运行日志](../../../logs/source_1f2c2b0b-1406-49aa-a250-59a4ef3e8311.json)。

实际请求完成时间：2026-10-11 14:13:05 UTC / **2026-10-11 22:13:05 Asia/Singapore**。

### 10.2 唯一一次真实请求

| 项目 | 实际结果 |
|---|---|
| 方法 / URL | POST `https://places.googleapis.com/v1/places:searchText` |
| textQuery | `ready mix concrete Kuala Lumpur` |
| 范围 | 与任务3.1相同的吉隆坡矩形；第2节的原坐标未改动 |
| Field Mask | `places.id,nextPageToken` |
| 请求正文 | 沿用第2节JSON；仅掩码从verification改为ids |
| pageSize / 页数上限 | 20 / 1 |
| 新增真实请求数 | **1** |
| 重试 / 翻页 / Details | **0 / 0 / 0** |
| 实际HTTP状态 | **400** |
| Google标准状态 | `INVALID_ARGUMENT` |
| ErrorInfo.reason | **`API_KEY_INVALID`** |
| ErrorInfo.domain | `googleapis.com` |
| 内部错误码 / 分类 | `api_key_invalid` / `api_key` |
| 安全字段违规路径 | `[]`，服务器没有返回可披露字段路径 |
| 成功解析地点 / 保存ID | 0 / 0；真实匹配总量未知 |
| 分页状态 | 无有效成功响应，未知；没有跟随令牌 |
| 连通性验收 | **未通过**：未获得HTTP200及合法成功响应 |

这次原因来自真实服务器机器可读证据，不是根据HTTP400推测。Google确认本次请求的Key无效；**无效的具体操作原因（例如复制错误、已删除或凭据覆盖）尚未通过Cloud Console核实**。任务3.1的历史错误缺少对应ErrorInfo，不能追溯证明该历史请求也一定具有相同原因。

### 10.3 下一步需要处理的事项

1. 在正确Google Cloud项目的“API和服务 → 凭据”中核对有效的API Key。确认本地填写的是有效Key本身；若当前Key已失效、删除或复制错误，需在用户操作下更正 `.env` 的 `GOOGLE_MAPS_API_KEY`。
2. 检查是否有旧的同名进程环境变量覆盖 `.env`。加载逻辑优先进程变量；不要在终端打印变量值来检查。
3. 保留原有API及应用安全限制。有效Key确认后再核查 Places API (New)启用和计费状态；本次错误不能证明这些项目已通过或存在故障。不自动解除限制、不增加预算。
4. 当前明确授权已使用完；本报告不发起任何进一步请求。凭据处理完成后的另一次联网测试需要新的明确授权。

本轮没有修改真实Key、`.env`、Google Cloud设置或安全限制。

### 10.4 费用账本

- 本次SKU：`text_search_ids`，状态 `http_error`，估算 **US$0.00**，与既有IDs-only定价配置一致。
- 历史总请求数：由1变为**2**（任务3.1的一次Pro请求，以及本次的一次IDs-only请求）。
- 本程序总保守费用预留仍为**US$0.032**；未增加原US$1月预算，实际Google账单未取得。
- 费用预留来自系统自身账本，不将其冒充实际发票。

### 10.5 数据安全及最终本地验证

[复测后检查证据](../../../data/diagnostics/task3_2_post_retest_check.json)确认：

- 本次运行账本请求数恰为1；历史Google总数恰为2。
- Overture业务数据、非Google运行记录及OSM各表与调用前一致。
- 历史Google运行记录、费用账本记录和已存ID记录均保持原内容；只是新增本次运行及调用统计。
- `.env`、provider配置、预算配置、任务3.1执行标记与真实证据文件全部保持不变。
- 正式SQLite及OSM SQLite的完整性检查均为 `ok`；Google Place ID总数仍为0。
- 仅保存允许的固定诊断状态、错误类型、授权和调用统计；没有输出Key、原始请求头、完整错误正文或受限制地点内容。

请求后的全量自动化测试：**86 passed，0失败，9.77秒**。这些是离线fixtures，未新增真实请求；[最终JUnit结果](../../../data/diagnostics/task3_2_authorized_pytest_final.xml)。

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp .pytest-tmp/task32-authorized-final --tb=short --junitxml data/diagnostics/task3_2_authorized_pytest_final.xml
```

本轮新增操作脚本 `scripts/retest_google_task3_2.py`：独立授权标记、调用前备份、硬性单请求保护、IDs及分页结构校验、调用后安全证据。生产业务模块未再修改。默认运行仅做预检；本次真实执行标记已经存在，不可删除标记重复调用。

**该历史轮次结论：400专项排障获得了确定的服务器错误类别 `API_KEY_INVALID`；当时连通性验收未通过。该授权已经使用完毕，执行标记及证据完整保留。**

## 11. 更新凭据后的最终连通性复测（当前验收结果）

### 11.1 凭据确认、独立授权及请求范围

用户此前明确确认已检查并更新Google Cloud API Key及项目根目录 `.env`，本轮又明确授权一次真实IDs-only连通性测试。发送前再次离线确认：

- 实际变量为 `GOOGLE_MAPS_API_KEY`，来源为项目根 `.env`；当前进程没有同名变量，没有覆盖或凭据冲突。
- 密钥非空，符合常见格式检查；检查只输出布尔状态，不输出密钥原文、片段或摘要。格式检查本身不等同于Google身份验证。
- [发送前凭据检查](../../../data/diagnostics/task3_2_final_credential_preflight.json)。
- 本轮独立诊断任务ID：`29dbf8ce-0339-482e-9373-0e7496a4accb`。
- 本轮provider运行ID：`454eb286-6348-4eb1-b228-414726cd6cfc`。
- [新的独立授权记录及单次执行标记](../../../data/diagnostics/task3_2_final_real_authorization.json)，发送前独占创建；未删除、覆盖或复用任务3.1、上一次任务3.2的标记。
- [调用前SQLite备份](../../../data/backups/task3_2_pre_retest_29dbf8ce-0339-482e-9373-0e7496a4accb.sqlite3)，备份完整性检查通过。

### 11.2 真实联网结果（不是模拟测试）

完成时间：**2026-10-11 14:37:42 UTC / 2026-10-11 22:37:42 Asia/Singapore**。

| 项目 | 本轮真实结果 |
|---|---|
| 方法 / URL | POST `https://places.googleapis.com/v1/places:searchText` |
| textQuery | `ready mix concrete Kuala Lumpur` |
| 地理范围 | 第2节原吉隆坡矩形，未修改坐标；仍可能包含行政边界外部分地点 |
| Field Mask | `places.id,nextPageToken` |
| JSON参数 | 沿用第2节正文，`pageSize=20`、`languageCode=en`、`regionCode=MY`、`locationRestriction.rectangle` |
| 本轮真实HTTP请求数 | **1** |
| HTTP状态 | **200** |
| 成功响应结构 | 合法JSON对象；places为数组，每条id为合法非空字符串，nextPageToken为字符串 |
| 返回Place ID数量 / 不同ID数量 | **20 / 20** |
| 保存的许可允许Place ID数量 | **20**，仅进入provider_identifiers，不写入企业主体表 |
| 下一页标记 | **存在**；只记录存在状态，不保存令牌内容、不跟随令牌 |
| 翻页 / 重试 / Details | **0 / 0 / 0** |
| 错误码 / ErrorInfo.reason | 无错误，`error_code=null`；没有错误响应可分类 |
| 运行状态 | `limited`、`truncated=true`：授权仅单页，存在未读取下一页；这不表示连接失败 |
| Google Places连通性 | **通过**，`connectivity_passed=true` |

证据：[真实结果](../../../data/diagnostics/task3_2_final_real_evidence.json)、[实际运行统计日志](../../../logs/source_454eb286-6348-4eb1-b228-414726cd6cfc.json)。日志与报告不包含Google企业名称、地址、电话等地点内容。

本次HTTP200证明当前凭据及该IDs-only Text Search请求能够被服务接受。此前的 `API_KEY_INVALID`是历史结果，当前请求未再出现。没有进一步测试其他字段档次或Details权限，没有全面审计Cloud项目设置。

**20个搜索ID不等于20个已确认目标客户。** IDs-only没有返回名称或行业字段，本轮不做行业确认、企业间疑似重复比较或召回率评价。下一页存在，结果不完整，不代表全吉隆坡覆盖。

### 11.3 费用及原有限制

- 本轮SKU为 `text_search_ids`，调用账本状态 `ok`，现有定价配置估算 **US$0.00**；未取得Google实际发票，不将估算冒充实际扣费。
- 历史Google总请求数从2变为**3**：任务3.1一次Pro失败、上一次任务3.2一次IDs-only失败、本轮一次IDs-only成功。
- 系统历史累计保守估算仍为 **US$0.032**，US$1.00月预算、每日限制及配置文件不变；单次试验运行时收紧为1请求、0重试。
- 本轮授权已消耗完毕；没有第二次请求，也不开始其他关键词或后续阶段。

### 11.4 数据完整性、安全与离线回归

[复测后只读检查](../../../data/diagnostics/task3_2_final_postcheck.json)及[历史文件保持检查](../../../data/diagnostics/task3_2_final_history_preservation.json)确认：

- 本轮账本恰好1次请求，Google历史总数3次；成功保存20个许可允许的Place ID。
- 原有企业、地点、来源、人工复核及非Google运行数据一致；OSM各表保持一致。
- 历史Google运行、调用账本及ID记录保持原内容，仅新增本次运行、调用统计及20个ID；没有重建、清空或迁移数据库。
- 正式SQLite、OSM SQLite的 `PRAGMA integrity_check` 均为 `ok`。
- 本轮执行期间 `.env`、provider配置、预算配置及所有历史真实调用标记、证据均保持不变。
- 内存检查未在当前正式数据库、OSM数据库、JSON日志及诊断JSON中检出当前密钥；只保存检查布尔结果，不保存密钥、片段或摘要。
- 没有将受限制Google地点内容写入企业库、日志或CSV；没有新增正式企业或修改人工复核结果。

真实调用后执行完整离线回归：**86 passed，0失败、0错误、0跳过，9.80秒**。运行时额外阻断socket连接、DNS及requests网络send，测试仅使用离线fixtures，没有额外真实HTTP调用。[本轮JUnit结果](../../../data/diagnostics/task3_2_final_connectivity_pytest.xml)。

测试的模拟HTTP200仅验证代码行为；**连通性通过依据是第11.2节的实际Google HTTP200，不是pytest模拟响应**。

### 11.5 本轮文件与最终结论

- 新增 `scripts/retest_google_task3_2_final.py`：复用既有单次执行器，增加当前凭据预检，为新的明确授权使用新的独立标记和证据文件；历史标记继续有效。本轮标记已存在，不可删除后再次调用。
- 更新本 `TASK3_2_ACCEPTANCE_REPORT.md`，保留原阶段记录，当前结论以第11节为准。
- 新增上述授权、预检、真实证据、完整性检查、SQLite备份、运行统计日志及JUnit测试证据；未修改生产业务模块、Key、配额或预算。

**最终验收：Google Places API (New) IDs-only连通性通过。唯一一次新授权请求已完成，20个不同Place ID成功解析并合规保存，下一页未读取。86项离线测试通过，原有Overture、OSM及人工复核数据完整。本轮已停止，不自动开展后续关键词、调度、桌面软件或其他阶段开发。**
