# 任务 3.1｜Google Places API 真实联网验收报告

日期：2026-10-10；真实请求时间：05:37:11 UTC（13:37:11 Asia/Singapore）。

## 1. 验收结论

**真实联网已执行，但搜索业务验收未通过：收到 HTTP 400，固定错误码 `api_http_400`。** 不能将此次请求说成成功连接、Key 验证通过或成功采集。只执行一次真实 Text Search；未请求 Place Details，未跟随分页，未重试，未扩大预算。

本轮授权额度已用完。下面的自动化测试是独立的 synthetic fixtures，不代替真实结果。

## 2. 实际请求与结果

| 项目 | 实际结果 |
|---|---|
| 国家 / 地区 | MY / Kuala Lumpur |
| 配置关键词 | `ready mix concrete`（`provider_keywords.yaml` 英文第一项） |
| 实际 textQuery | `ready mix concrete Kuala Lumpur` |
| 接口 | POST `https://places.googleapis.com/v1/places:searchText` |
| 执行 ID | `0da56ea4-1b23-4075-b93a-fe7b11b19331` |
| 语言 / 地区格式参数 | `en` / `MY` |
| 范围模式 | `locationRestriction.rectangle` |
| 请求 / 页数上限 | 1 / 1；最多20条；零重试 |
| 请求头 Field Mask | `places.id,places.displayName,places.types,places.attributions,nextPageToken` |
| 计费档 | Text Search Pro |
| HTTP 结果 | 400；搜索失败 |
| 成功解析的地点数量 | 0；没有成功响应，真实匹配总量未知 |
| 保存 Place ID 数量 | 0 |
| 分页情况 | 未获得成功页，无法判断是否存在后续页；未发第二次请求 |
| 截断标记 | `true`，表示因请求错误中断，不表示确有下一页 |
| 行业初步匹配 | 未执行，未知，不记为0个相关企业 |
| 与原来源疑似重复 | 未执行，未知，不记为0个重复企业 |
| 新增客户判断 | 无有效结果可判断 |

范围来自已保存的 geoBoundaries 吉隆坡边界，不使用猜测坐标：

- 边界 ID：`MYS-ADM1-15666254`。
- 边界来源：[geoBoundaries 固定版本](https://github.com/wmgeolab/geoBoundaries/raw/9469f09/releaseData/gbOpen/MYS/ADM1/geoBoundaries-MYS-ADM1_simplified.geojson)。
- 许可：Open Data Commons Open Database License 1.0。
- Bounding Box（西、南、东、北）：`101.6151785, 3.033554200000026, 101.7591999, 3.2443252`。

矩形可能包括行政区外地点。Google Places 排序搜索不是行政区域穷尽扫描；本次也没有进行 Google 坐标的点在多边形判断。

## 3. Key、认证与错误诊断

程序确认 Key 已配置；优先读取 `GOOGLE_MAPS_API_KEY` 进程环境变量，否则安全读取项目根目录 `.env`。不显示、记录或保存密钥；没有修改 `.env`。

HTTP 400 只能证明这次 HTTPS 请求收到错误响应，不能证明 Key 有效、Places API (New) 已启用、计费已启用或账户权限正确。首次请求时原有传输层不保留错误正文，证据仅有 HTTP 状态；**无法追溯具体 Google ErrorInfo reason**，不把失败原因猜测为某一种账户或请求配置错误。

之后补充了诊断：对 Google 错误正文仅在内存中读取最多8 KB，识别白名单 ErrorInfo reason，输出程序固定码 `api_key_invalid`、`api_service_disabled`、`api_billing_disabled`、`api_key_restricted`。未知 reason 仍只输出 HTTP 错误码；Google message、metadata、正文和请求头均不持久化。**此改进没有再次联网，不能据此宣称已修复本次400的具体原因。**

## 4. 费用及限制

依据[官方计费表](https://developers.google.com/maps/billing-and-pricing/pricing)，Text Search Pro 首档付费价为 US$32/1,000次，有月度免费用量；实际费用依账户其他用量、合同和折扣而定。本地账本不假定免费额度可用。

- 本次账本：1次，`text_search_pro`，`http_error`，保守费用估算 **US$0.032**。
- 月预算：保持 **US$1.00**；账本预留 US$0.032 后剩余 US$0.968（仅涵盖本程序账本）。
- YAML 单任务最大3次未扩大；本次在内存中进一步限制到1次。每日上限10次未改动；重试保持0。
- 实际发票费用：**未取得，未知**。失败请求的预留额不退还；这不表示 Google 必然收取 US$0.032。
- 本次使用 `verification` profile，不请求地址、坐标、联系方式、评分、评论或其他 Enterprise 字段。

Google 服务保持默认关闭，仅用 `enable_once` 授权本次任务。验收脚本的持久化标记防止误重复执行；不删除标记绕过额度。

## 5. 官方规范与许可核查

核查日期：2026-10-10。

- [Text Search (New)](https://developers.google.com/maps/documentation/places/web-service/text-search)：POST JSON；Field Mask 必填，`displayName` 和 `types` 为 Pro 字段；`pageSize` 为1–20，后续页使用 `pageToken`。当前文档跨页最多60个结果，注明该限额可能改变；无下一页也不能证明区域已全覆盖。
- [Place Details (New)](https://developers.google.com/maps/documentation/places/web-service/place-details)：GET `/v1/places/{id}`，掩码不用 `places.` 前缀；名称为 `displayName`，资源名 `name` 不等于企业名称。现有实现符合这些要求，但本轮没有真实验证 Details。
- [Places 政策](https://developers.google.com/maps/documentation/places/web-service/policies)：Place ID 可长期保存；其他内容的保存和展示受限制，展示时需要 Google Maps 和必要的第三方署名。
- [平台条款](https://cloud.google.com/maps-platform/terms)及[服务专用条款](https://cloud.google.com/maps-platform/terms/maps-service-terms)：标准条款限制目录用途和衍生内容，并列出 Places 坐标点在多边形分析限制。仅在内存中处理不等于获得任意 CRM 分析许可。账户特殊合同或 EEA 条款尚未核实。

因此保留现有许可护栏：Google 地点名称、分类、地址和联系方式不写企业表、CSV、日志或长期复核库；仅允许独立保存 Place ID 和系统调用统计。**Google 行业分析、跨来源企业实体匹配和客户增量统计未实施**，属于当前许可与此次失败响应共同造成的验收局限。

## 6. 与 Overture、OSM 的有限对比

本轮不追加 Overture 或 OSM 网络查询，仅使用已有数据及来源对比模块。

| 指标 | Overture 现有保留数据 | OSM 现有保留数据 | Google 本轮 |
|---|---|---|---|
| 保留主体 / 地点记录 | 5个企业、5条来源记录 | 27个元素 | 0个成功解析地点、0个ID |
| 当前行业候选 | 保留企业不等于人工确认客户 | 原验收离线规则重放为1条 | 未评估 |
| Google 是否发现新增目标企业 | 无法比较 | 无法比较 | 未取得有效结果 |
| Google 疑似重复 | 未评估 | 未评估 | NULL |
| 召回率 | 无完整可靠标签 | 无完整可靠标签 | 无有效结果与完整标签 |

现有 `compare_sources` 对 OSM 与保留 Overture 企业的结果：名称标准化一致且域名一致的保守重合数0，模糊名称对0，没有自动合并。OSM元素与Overture保留企业数量和粒度不同，**不能据此推断27条都是新增企业，也不能证明任何来源召回率更高**。Google 对比仍返回 `not_performed_standard_terms_no_derivative_crm_analysis`。

## 7. 数据安全、证据及数据库

- 实际调用前执行 SQLite backup：[备份](../../../data/backups/task3_1_pre_validation_1ac9fe4de8dd.sqlite3)。备份完整性检查为 `ok`。
- 原业务表及非Google来源的调用记录，通过逐表只读行指纹比较，前后完全一致；OSM各表也一致。
- 正式数据库只新增本次 Google 调用运行记录与费用账本；未新增或更新任何企业、地点、原始企业来源或复核动作。
- 数据库最终 `PRAGMA integrity_check = ok`；Alembic revision 保持 `0004`，本轮无结构迁移。
- 真实证据：[task3_1_real_evidence.json](../../../data/diagnostics/task3_1_real_evidence.json)。
- 运行日志：[source_0da56ea4-1b23-4075-b93a-fe7b11b19331.json](../../../logs/source_0da56ea4-1b23-4075-b93a-fe7b11b19331.json)。
- 单次执行标记：[task3_1_request_claimed.json](../../../data/diagnostics/task3_1_request_claimed.json)。
- 本地验证再次调用脚本时立即返回 `acceptance_trial_already_claimed`、`requests: 0`；不是第二次 Google 请求。共享账本仍为1次。

## 8. 实际自动化测试

最终完整测试：**71 passed，0失败，耗时8.95秒**。依赖检查：27个包兼容。

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp .pytest-tmp/task31-final --tb=short --junitxml data/diagnostics/task3_1_pytest_final.xml
uv pip check --python .venv/Scripts/python.exe --cache-dir .uv-cache
```

[JUnit结果](../../../data/diagnostics/task3_1_pytest_final.xml)。先观察新增功能测试失败，再实现并全量通过；新测试覆盖最小Pro掩码、单页不会追加请求、分页令牌不进入DTO、错误码白名单、异常信息不进账本或输出；原有来源入库、配额、去重、复核、许可和 `.env` 测试继续通过。

## 9. 新增及修改文件

本轮新增：

- `scripts/validate_google_task3_1.py`：默认离线预检；显式单次真实执行、执行标记、SQLite备份、数据不变证据。
- `tests/test_task3_1.py`：8项离线测试（含参数化）。
- `docs/superpowers/plans/2026-10-10-google-real-validation.md`：执行计划。
- 本验收报告。

本轮修改：

- `multi_source/google_places.py`：search/details 的 `verification` 最小字段组合及分页布尔状态。
- `multi_source/types.py`：新增profile、`has_next_page`、固定诊断错误码。
- `multi_source/service.py`：报告分页状态；Google疑似重复保留NULL。
- `multi_source/cli.py`：支持新profile（默认仍为ids）。
- `multi_source/http.py`：有上限、无敏感内容输出的Google错误诊断。
- `tests/test_task3.py`：补充原服务保护测试断言。
- `README.md`：离线检查、账本查询、单次标记与许可限制说明。

上一轮已完成的 `environment.py`、`test_environment.py` 和 `python-dotenv` 依赖继续复用，本轮没有修改其行为；未更改provider配置和预算配置。

## 10. 查看结果及下一轮建议

以下命令只读本地结果，不发Google请求：

```powershell
.\.venv\Scripts\python.exe scripts\validate_google_task3_1.py
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources stats --provider google_places
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources usage --provider google_places
```

下一步先在 Google Cloud Console 检查：Key 属于正确项目、Places API (New) 已启用、计费已关联、Key 的 API 和应用限制适用于当前服务器端请求。参见[官方设置指南](https://developers.google.com/maps/documentation/places/web-service/get-api-key)。不提交或展示密钥。

**建议下一轮先明确授权再执行一次同关键词、同限制的诊断复测，仍保持US$1预算，先解决HTTP400。** 成功后再单独考虑是否授权其他关键词或Details；行业对比需先核实适用许可，并通过独立合法来源及人工标签验证。当前不推荐批量扩大搜索。

本阶段停止，不继续真实请求、发布、云部署或界面开发。
