# 任务 5.2.4｜ACRA 真实数据接入验收

验收日期：2026-10-13，Asia/Singapore。

**结论：官方 Filtered Download 路线成功获取真实企业登记数据，并完成合规暂存、UEN 幂等导入及待人工复核链路。** 共执行 6 次获授权 HTTP 请求（上限 8），其中 poll 3 次（已达上限）。文件 HTTP 200，完整接收 1,066 字节、9 列、6 条记录。6 条均满足 Primary SSIC `23951` 和 `Local Company`；4 条因非活跃登记状态被排除，2 条进入 ACRA 暂存候选。重复导入这 2 条未新增候选或观察记录。没有确认实际混凝土生产业务、工厂或销售资格。

## 1. 分层验收

| 验收层次 | 真实证据 | 结论 |
| --- | --- | --- |
| 官方企业数据获取 | GET 文件返回 HTTP 200；九列 CSV、6 条登记记录、文件完整读至 EOF | 通过，限本次 C 分片有界条件 |
| 结构、来源和权利校验 | 九列表头、文本 SSIC、法人类型、UEN、名称、来源版本、许可；活跃候选两条 | 通过结构及权限校验；业务含义仍待复核 |
| 系统接入 | 标准化、SSIC 规则、RightsGrant、ACRAService.stage、两条待复核事项 | 通过暂存链路；未进入正式企业主体库 |
| 重复导入 | 同一两条真实 DTO 再导入，返回两次 duplicate；候选/观察仍为 2/2 | 通过 |
| 有效销售客户确认 | 独立行业、生产、工厂和销售审批证据尚未补充 | 未通过；确认数量为 0 |

登记 SSIC 命中不是实际工厂证明。两条候选分别为 `description_conflict` 和 `description_missing`，均保持 `industry/production/factory=unknown`、`sales=pending`，详见数据质量报告。

## 2. 已确认的九个字段及证据范围

[官方 C 分片页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)的 Column legend 分页明确列出下表名称；四个 SSIC 名称在第三页。本次重新获授权取得的真实元数据同时确认九个 `metaMapping.name`，文件实际 CSV 表头也与之相同。

| 业务字段 | 元数据 c_* 标识 | metaMapping.name / 页面 Column name / 本次 CSV 表头 |
| --- | --- | --- |
| UEN | c_322p00t869opgquhk4es1e16t | uen |
| 企业名称 | c_6teomwettcmj27g70qaoq0srp | entity_name |
| 法人类型 | c_crjobozp0qz4yl77zs7zqt3l0 | entity_type_description |
| 登记状态 | c_1yr6lbxgepj56ioj2hbmb6rxn | entity_status_description |
| 成立日期 | c_4i4rsvlzwpshzto7u5zdibind | registration_incorporation_date |
| 主 SSIC | c_7t001n9rq4ae7j4jg7a6mr8eq | primary_ssic_code |
| 主 SSIC 描述 | c_ahn670c1he79spam4ldmovx54 | primary_ssic_description |
| 次 SSIC | c_nbmsl7mvhhluozkg8faylzxg | secondary_ssic_code |
| 次 SSIC 描述 | c_ah4a3pjnq5n589o9em5mmlk8t | secondary_ssic_description |

页面把 SSIC 两列列为 Text、成立日期列为 Date (YYYY-MM-DD)。本次 CSV 行业代码以字符串 `23951` 校验。安全元数据摘要中的 `data_type_code=null` 是摘要未收录类型整数原值，不能解读为数据集缺少类型信息。

**这些名称已在 Filtered Download 中得到实际验证；Datastore 实际接受的字段标识仍未验证。** 既往 `sort` / `fields` 的 HTTP 409 不能据此追溯为已经确定的具体根因，本次没有再调用 Datastore。

## 3. 请求协议、许可及安全规则

采用 [官方 Filtered Download 协议](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)：GET `https://api-open.data.gov.sg/v1/public/api/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/initiate-download`，随后同一数据集的 `poll-download`。这两个 GET 按官方 OpenAPI 携带相同 JSON body，Content-Type 为 application/json：

```json
{
  "columnNames": [
    "uen", "entity_name", "entity_type_description", "entity_status_description",
    "registration_incorporation_date", "primary_ssic_code", "primary_ssic_description",
    "secondary_ssic_code", "secondary_ssic_description"
  ],
  "filters": [
    {"columnName": "primary_ssic_code", "type": "EQ", "value": "23951"},
    {"columnName": "entity_type_description", "type": "EQ", "value": "Local Company"}
  ]
}
```

Initiate / Poll 均返回 HTTP 201，符合文档成功状态；文件 GET 返回 HTTP 200。实际文件只有所请求九列，所有六条行同时满足两个 EQ 条件，支持**本次过滤结果**采用交集的判断；不是对所有数据集、所有条件组合的普遍 AND 语义证明。

文件 URL 来自通过正常 TLS 验证的官方 Poll 响应，实际来源属于官方签发的 S3 链接。最初本地验证器只考虑指定 bucket / 虚拟主机形式，阻断两次文件入口；随后依据 [AWS 官方 S3 URL 规范](https://docs.aws.amazon.com/AmazonS3/latest/userguide/VirtualHosting.html)补齐路径式与虚拟主机式解析。云存储 URL 必须与当前官方 Poll 签发的内存值完全一致；禁止 HTTP、自定义端口、URL 用户凭据、跳转和转发 API Key。没有保存签名 URL、原始请求头或响应体。先检查 Content-Length，再读取并核对表头，最后有界流式接收；客户端最高 2 MiB，只处理前 20 行。

现有 RightsGrant 和 [Singapore Open Data Licence](https://data.gov.sg/open-data-licence)继续适用：商业使用需署名，许可不授予个人数据或未经授权的第三方权利。本次未请求地址、负责人、个人字段、曾用名、审计信息、联系方式。暂存只保留已校验的 Local Company 登记资料，附 Dataset ID、查询时间、来源更新时间及现有 SSIC 规则版本。署名：Contains information from ACRA Information on Corporate Entities ('C'), accessed on 13 October 2026 from data.gov.sg, made available under the Singapore Open Data Licence version 1.0（许可链接见上）。

## 4. 实际 HTTP 与资源账本

| 次序 | 请求 | HTTP | 读取响应字节 | 请求执行耗时（秒） |
| --- | --- | --- | ---: | ---: |
| 1 | C 分片 metadata | 200 | 12,846 | 0.886 |
| 2 | 有过滤及投影的 initiate-download | 201 | 103 | 0.438 |
| 3 | poll-download #1 | 201 | 1,883 | 0.043 |
| 4 | poll-download #2 | 201 | 1,879 | 0.490 |
| 5 | poll-download #3 | 201 | 1,873 | 0.427 |
| 6 | 官方 Poll 签发文件 GET | 200 | 1,066 | 0.484 |

累计响应体 **19,650 字节**，HTTP 执行耗时合计 **2.768 秒**，不含限流等待、本地修复和测试。CSV 下载仅 1,066 字节，未下载 43.6 MB 完整分片。请求间隔至少 12.1 秒，以兼顾 [公共 API 限额](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)及 Download 文档中较保守的频率说明。官方免费 API 费用估算 **US$0**，没有账单确认值；Google 和商业服务请求为 0，既有 Google 月度 US$1 配置未改变。

前三次 HTTP 均成功，后两次 poll 用于继续同一个已创建任务并在本地 URL 校验修复后取得新的短期链接。没有重复 Initiate、重新查询元数据、重试失败 HTTP、换字段或取消过滤。首次入口还曾在连接数据库阶段发生本地路径/URL 类型错误，**该次 HTTP 为 0**，已补回归测试。全部旧标记保留。

本阶段独立记录：

- 本地中止 slot1：guard 执行 ID `c03c3f39-3d2c-42c8-b1dd-48466de83811`，HTTP 0；文件标记保留，没有虚构数据库调用。
- slot2：run `b71f2fd3-6ccb-44d5-8214-5e816d208de7`，authorization `task5_2_4_2d059b26-8ac5-427a-9174-b46d44532faa`，3 次 HTTP。
- slot3：run `043ea4b6-25cb-4968-b8ed-f4ec6f659ca1`，authorization `task5_2_4_377cf399-b817-481f-a956-257a4e1d9b3a`，1 次 HTTP。
- slot4：run `85d1b551-b99b-455c-9623-f736cbcff5bc`，authorization `task5_2_4_c066a019-aa8b-4f7c-9d39-096a08713456`，2 次 HTTP，真实暂存成功。

每个 HTTP 调用另有唯一 call_id、时间、操作和状态。原有 4 条 ACRA 调用加本阶段 6 条，当前累计 10 条；当前 3 次 poll 已到授权上限，未使用剩余 HTTP 额度。安全结果文件：`data/diagnostics/task5_2_4_slot2_result.json`、`task5_2_4_slot3_result.json`、`task5_2_4_slot4_result.json`。

## 5. 代码、测试及数据保护

新增 `src/verdantrock_leads/b2b_sources/acra/filtered_transport.py`，独立于 Datastore 和任务 5.2.3 离线模块；新增 `scripts/task5_2_4_filtered_trial.py`，包含独立授权、不可重执行标记、跨 continuation 累计请求/poll 限制、备份与历史行哈希检查、事务暂存和重复导入。没有新增数据库迁移。

修改 `src/verdantrock_leads/b2b_sources/acra/quality.py`：识别 Filtered Download 账本计数，并兼容旧失败任务的 NULL 计数；NULL 仍表示未测量，没有修改旧记录。CSV 桥接器曾在本次成功执行统计中用本地六行数填入 `server_total=6`，该值不是服务端返回总数。后续代码已将 CSV 的 `server_total/next_offset/has_more` 置 NULL；原始执行记录保留，报告只把六行称为本次完整文件的实际行数。

新增 `tests/test_task5_2_4_filtered_transport.py` 和 `tests/test_task5_2_4_runner.py`，共 19 项离线协议/安全用例：GET JSON、元数据 ID 区分、失败停止、poll 限额、URL 伪装及签名 URL 隔离、S3 两种标准 URL、大小和额外表头拒绝、法人/行业过滤、20 行样本边界、真实入口使用临时数据库、一次性保护、历史 NULL 质量计数兼容。模拟响应仅在临时测试库使用。

最终全量回归在阻断 socket 连接和 Requests 真实发送的条件下执行：**418 项通过，失败0、错误0、跳过0，220.43秒**。证据为 `data/diagnostics/task5_2_4_verified.xml`，包含原有399项及新增19项。历史 NULL 的 CLI 兼容问题修复后已包含在本次回归中。真实 CLI `acra candidates`、两个 `candidate-detail` 和 `quality-report` 均返回成功，网络请求0。模拟协议测试与本报告第4节的6次真实HTTP明确分开。

所有历史行逐行哈希与原始 baseline 比对通过；两库 integrity_check=ok、外键错误 0，版本仍为 `0007` / `osm0001`。正式 companies=5、business_locations=5、source_records=5、Google Place ID=38、字段证据=33、OSM 要素=27 均保持；旧 39 条复核事项完全保留，增加两条 ACRA 复核后为 41。ACRA 候选=2、观察=2、人工操作=0，历史调用与授权未丢失。配置、原报告、旧授权与执行标记哈希保持。每个执行入口前有独立 SQLite 备份，最近暂存前备份为 `data/backups/task5_2_4_before_cb331e5f-1131-4779-8879-079a66feaf14_leads.sqlite3` 及同前缀 `osm_leads.sqlite3`。

## 6. 后续路线与完整 CSV 备选评估

**推荐继续使用已实测成功的 Filtered Download；无需继续逐个试探 Datastore。** 当前传输与暂存路径可用于另行授权的 C 分片有界试点。应先人工核实两条候选的真实经营业务，解释登记描述差异，再考虑新增字段、分片或行业；本阶段不执行这些操作。

Datastore 的优势是 limit 可控制行数，但它的查询列名和 filters 仍没有成功响应证明，可在官方答复后再评估。完整 CSV 的官方方式是数据集页面 Download CSV，或不带过滤的官方 Initiate → Poll → 文件 GET；当前全文件约 43.6 MB、14.06 万行、53 列。完整 CSV **本阶段未下载**，也没有作为失败兜底。

完整文件将包括非公司实体和其他非必要字段。流式读取或 pandas usecols 只能减少本地保留/解析，不能保证服务器没有传输个人资料。因此需单独的数据处理授权、个人数据处理依据与资源额度，或先由官方提供纯公司字段导出；本次授权不覆盖这些条件。若未来确有必要，接收与保存策略先经审查，逐行先检查 Entity Type，仅把 Local Company 的许可字段送入本地 SSIC 精确筛选、活跃状态校验和 UEN 幂等暂存；禁止保存地址/负责人。每月更新仅为方案：按官方页面版本做新快照、记录版本和来源、仅在变化时有界重新获取、用 UEN 更新 last_seen 和增加来源观察；不因旧快照缺行而认定企业消失。本阶段没有建立定时任务。

## 7. 可直接提交的英文支持咨询（未发送）

官方 API 支持：**support@data.gov.sg**（[官方联系说明](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)）；[官方反馈入口](https://go.gov.sg/datagov-supportform)。数据集联系人见 [C 分片页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)。当前获取路线已经成功，以下咨询用于确认未明确的长期接口语义，不阻碍本次验收。

```text
To: support@data.gov.sg
Subject: ACRA C dataset: filtered download verified; clarification on column identifiers and filter semantics

Hello data.gov.sg API team,

We are validating a bounded, non-personal corporate registry integration for
dataset d_c0650f23e94c42e7a20921f4c5b75c24.

Previous Datastore Search tests returned HTTP 409 / Validation Error. With
sort present, the reported field path was sort. After omitting sort, the
reported field path was fields. Those requests used columnMetadata c_* keys.
No valid Datastore search response has been obtained.

On 13 October 2026 we confirmed the nine metaMapping.name values below
against the dataset Column legend. Filtered Download then succeeded using
the documented GET JSON request bodies for initiate-download and poll-download:
uen, entity_name, entity_type_description, entity_status_description,
registration_incorporation_date, primary_ssic_code, primary_ssic_description,
secondary_ssic_code, secondary_ssic_description.

The two EQ conditions were primary_ssic_code = "23951" and
entity_type_description = "Local Company". The projected file returned HTTP
200 and contained exactly nine columns and six rows (1,066 bytes). All six
rows satisfied both conditions. We did not retrieve the full dataset,
addresses, officers, former names or audit information. No company records,
API keys, raw responses or signed download URLs are attached.

Could you please confirm:
1. Which identifiers should Datastore fields and filters use for this dataset?
   Are the metaMapping.name values supported, and are there any known limits
   on field projection or query indexing for ACRA datasets?
2. Does Filtered Download formally combine multiple EQ filters using AND?
   Are columnNames and filters.columnName always metaMapping.name values?
3. What are the official poll readiness/failure states, URL host families,
   and retention/expiry period of a generated filtered file? Can size or a
   server-side row/byte limit be requested before file transfer?
4. Do you recommend Filtered Download for projected SSIC-filtered ACRA
   corporate records, and are there dataset-specific privacy or API limits?
5. Is primary_ssic_description canonical classification text or registrant-
   supplied description? Which SSIC version is asserted by this release?

Thank you.
```

## 8. PowerShell 本地查看

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidates --limit 20
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidate-detail --id 3cbe65b4-d686-48e1-a110-364bb5cf2fd7
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidate-detail --id 4c89b4b6-1a96-4a7d-b1da-44a7fdb07599
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra quality-report
```

上述命令不联网、不自动批准候选。真实执行标记已经消费，不能再次执行本任务的 execute 来重复采集。后续企业资料核实走现有任务 4 的独立证据与权限流程，需要新的具体指令。本阶段到此停止。
