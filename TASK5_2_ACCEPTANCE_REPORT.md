# 任务 5.2｜ACRA 接入阶段验收报告

日期：2026-10-12。项目：现有 `verdantrock-tech-app`。

**结论：离线功能验收通过；真实数据验收尚未完成，等待新的明确 ACRA 查询授权。**

本轮 ACRA 业务 API 请求 **0 次**，没有真实返回企业或新增客户。官方文档核查、模拟协议测试与真实企业查询分别记录；测试通过不代表已经取得真实 ACRA 企业。

## 1. 已完成的链路

在现有 `b2b_sources` 中新增 ACRA 适配器，沿用 EnterpriseDTO、RightsGrant、SQLAlchemy、Alembic、任务4字段证据及人工复核能力，无新增依赖。

- 集合发现、数据集元数据、单代码筛选、显式 offset/limit 分页接口及响应校验。
- 从元数据的官方显示标签解析真实字段 ID，不猜测 datastore 列名。
- 主、次 SSIC 分别判断；保留原名称、规范化名称、UEN、法人类型、登记状态、登记日期、数据集/发布时间/观察时间、许可及规则版本。
- 版本化 SSIC 2025 / 2020 规则；描述冲突、材料未确定和经销身份分别解释，不能据此确认正在生产。
- UEN 唯一候选、独立观察记录、较旧观察保护、不同 UEN 不自动合并；与历史独立来源的名称相似仅生成复核关联。
- 字段权限及法人/经营状态门控；全部注册地址、个人字段、未知联系方式不请求、不落库。
- 人工准入、拒绝、重新准入、独立行业/生产/工厂/销售判断及撤销审计。进入企业核实流程不等于有效客户。
- 与任务4的企业核实、名称字段证据、官网待发现和联系方式补充接口连通；本轮没有网站抓取。
- CLI 只读预检、预览、候选详情及质量报告；真实执行需独立授权文件并防止重复领取。
- 请求/记录/字节/时间/间隔限制、失败停止、无重试、无自动翻页。统计错误类别和 HTTP 状态，不记录密钥、请求头或原始响应。

## 2. 官方规范核查

官方[ACRA 集合](https://data.gov.sg/collections/2/view)按名称首字母提供 A–Z / Others 共 27 个分片、按月更新。本轮配置经页面核对的两个 ID：

| 分片 | Dataset ID | 页面更新时间 | 本轮用途 |
|---|---|---|---|
| C | `d_c0650f23e94c42e7a20921f4c5b75c24` | 2026-09-16 | 拟授权试点 |
| Others | `d_300ddc8da4e8f7bdc1bfc62d0d99e2e7` | 2026-09-16 | 配置核对，未拟查询 |

依据：[C 页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)、[Others 页面](https://data.gov.sg/datasets/d_300ddc8da4e8f7bdc1bfc62d0d99e2e7/view)。其余 25 个分片 ID 未擅自补写；发现接口可在另获授权的预算中使用。

按官方[搜索/筛选文档](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)，使用 GET `https://data.gov.sg/api/action/datastore_search`，参数为 `resource_id`、`fields`、`filters`、`limit`、`offset`、`sort`。一次只按一个行业字段的一个精确代码过滤，不假设多代码 OR。每条返回记录必须满足本次筛选，否则报 `filter_unverified` 并停止。

按[元数据文档](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata)，先读取 GET `https://api-production.data.gov.sg/v2/public/api/datasets/{datasetId}/metadata`，解析 `data.columnMetadata`。按[集合 API 文档](https://guide.data.gov.sg/developer-guide/collection-apis)实现 discovery，当前试点不调用 discovery。响应中的下一页 URL 不会被跟随，分页仅通过受控 offset 实现。

官方[限额说明](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)列出 datastore 无 Key / 开发 Key / 生产 Key 每 10 秒分别 4 / 8 / 20 次。当前程序间隔 3.5 秒。公开测试可无 Key；可选 `DATA_GOV_SG_API_KEY` 使用原有环境变量/.env 安全读取器，经 `x-api-key` 请求头发送。本轮未配置该可选凭据，不影响离线预检；Google Key 未修改或披露。

[SSIC 现行规范](https://www.singstat.gov.sg/standard-classifications/national-classifications/singapore-standard-industrial-classification-ssic)和 ACRA 更新材料已核查，默认 2025，并保留 2020 映射。实际 API schema、过滤行为、分页、实时行描述和版本一致性**尚未联网验证**。详细映射及误判/遗漏见 [SSIC 报告](TASK5_2_SSIC_MAPPING_REPORT.md)。

## 3. 离线预检与真实结果

| 项目 | 本轮证据 / 结论 |
|---|---|
| 程序启动、YAML 与作用范围校验 | 通过 |
| 正式数据库 revision | 0007 |
| 正式 SQLite / OSM integrity | 两者 `ok`，外键错误 0 |
| CLI `preflight` | `offline_ready=true`，`network_requests=0` |
| `search --dry-run` | 0 请求，仅输出受限计划 |
| 未带授权执行 | 返回 `authorization_required`，0 请求 |
| 有效真实 ACRA 授权 | 尚未取得；未生成有效授权文件 |
| 实际业务 API 请求 / HTTP 状态 | 0 / 不适用 |
| ACRA 正式候选、执行、调用、观察、动作记录 | 全部为 0 |
| 真实返回数、SSIC 命中、生产及客户数量 | 未验证；质量业务指标为 NULL |
| 实际费用 | US$0，无请求 |
| 真实数据验收 | 待授权，未通过真实验收 |

正式空库不说明目标行业没有企业。没有真实样本及独立标签，不计算精确率或召回率。登记主体、行业候选、工厂和确认客户分别记录，未将登记身份作为实际工厂证明。详细指标见 [数据质量报告](TASK5_2_ACRA_DATA_QUALITY_REPORT.md)。

## 4. 自动化测试及修复

实际执行环境：Windows PowerShell，现有虚拟环境 Python **3.14.5**。沿用项目依赖，没有重建环境。Python 启动有 `D:\Python\python.exe` 路径定位提示，但 CLI 和测试正常结束。

| 验证 | 结果 |
|---|---|
| 最终 ACRA 专项测试 | **53 passed**，21.26 秒 |
| 最终完整回归 | **331 passed**，126.10 秒；失败 0、错误 0、跳过 0，退出码 0 |
| 原任务1–5.1 测试 | 原 278 项包含在完整回归中；仅两处 Alembic 最新 revision 断言由 0006 更新为 0007 |
| Mock HTTP / 临时库 | 协议、限额、分页提示、筛选冲突、429/504 停止、授权防复用、UEN 去重、权限、复核撤销、补充接口和隔离通过 |
| 正式库真实采集 | 未执行；Mock 返回不可计入业务数量 |

一次最终独立代码审查提出的 5 个问题均已修复，并以 7 个新增用例先失败、修复后通过验证：

1. **来源审批绕过**：来源身份依据 ACRA 登记关联，增加地点不能变成 Overture 或跳过生产/销售审批；被拒绝关联仍受门控。
2. **收到行数少报**：筛选校验失败前计数接收行数，错误统计保留实际数量，被拒绝内容不入库。
3. **销售质量过报**：质量报告采用任务4实际导出门槛，候选、行业或存在核实撤回后不继续计为合格。
4. **撤回后无法恢复**：拒绝不能直接重复准入；纠正拒绝后显式重新准入，权限重检、同一企业 ID 和独立审计。
5. **限时边界**：等待频率间隔后重新检查期限，期限已到不领取或发送新请求。

Task4 人工存在核实以及 ACRA 行业复核/撤销还增加了关联回归，确保改变的是对应企业的独立核实维度。上述全部离线用例使用 pytest 临时库，不更改正式人工结果。

日志与证据：

- `data/diagnostics/task5_2_review_red.log`：7 个修复前失败用例；这是开发阶段证据，非当前失败。
- `data/diagnostics/task5_2_review_green.log`：53 项专项通过。
- `data/diagnostics/task5_2_full_final.log` / `.xml`：331 项最终回归。
- `data/diagnostics/task5_2_final_preflight.json`、`task5_2_final_dry_run.json`、`task5_2_final_quality.json`：实际 CLI 输出。

## 5. 迁移与历史保持

迁移前使用 SQLite backup API 备份正式库和独立 OSM 库，并记录全量旧表每行哈希、旧执行标记和配置哈希。Alembic **0006 → 0007** 只增加：`acra_runs`、`acra_calls`、`acra_candidates`、`acra_observations`、`acra_actions`，包含唯一 UEN、唯一授权、调用序号、观察指纹、关联外键及索引。没有重建或清空旧表。

自动迁移备份：`data/backups/pre_migrate_20261012_204348_9e1372fe.sqlite3`。另外两个迁移前快照路径保存在基线 JSON 的 `backups` 中。

全套测试结束后重新校验：

| 历史内容 | 前 / 后 |
|---|---|
| 企业 | 5 / 5 |
| OSM 要素 | 27 / 27 |
| Google Place ID | 38 / 38 |
| 原有复核事项 | 39 / 39 |
| 原有字段证据 | 33 / 33 |
| 全部旧表行 | 内容和行数完全相同 |
| 历史授权、执行账本、预算配置 | 完全相同 |
| 独立 OSM 数据库文件 | 哈希相同，revision `osm0001` |

正式企业库 revision 的预期变化单独记录；不要求迁移后的整个正式 SQLite 文件与原文件同哈希。Google US$1 月预算、历史请求限制和标记保持原样。

最终核对证据：`data/diagnostics/task5_2_verification_faf659debea64045a95e25121d04a0c4.json`，备份基线 `task5_2_preservation_baseline.json`，迁移记录 `task5_2_migration.json`。`scripts/task5_2_acceptance.py` 只有离线 prepare / verify；已有基线拒绝覆盖。

## 6. 许可与信息质量

[Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence)在授权范围内允许商用复用，排除个人数据和未授权第三方权利，要求来源署名且不能暗示政府背书。当前只接纳活跃公司/法人类型，所有注册地址暂缓，不能直接当成工厂地址。每个名称事实和登记观察保留数据集、许可、来源字段、观察时间及字段权限。

OSM 仍为独立 ODbL 库；相似关联只保存候选标识和原因，不把内容搬入 ACRA 企业。Google 的受限内容没有被查询、复制、改写或用作企业/行业推导。测试样本明确标注模拟，默认正式暂存拒绝 synthetic。官网、电话、邮箱、工厂和采购需求保持未知；不会生成联系方式。

## 7. 新增及修改文件

| 文件 / 目录 | 用途 |
|---|---|
| `config/acra.yaml` | 数据集、法人/状态、试点、资源与权利配置 |
| `config/acra_ssic.yaml` | 版本化行业代码、描述锚点和解释 |
| `src/verdantrock_leads/b2b_sources/acra/config.py`、`models.py` | 配置校验、登记 DTO 和元数据模型 |
| 同目录 `adapter.py`、`transport.py` | 官方 discovery/metadata/search、字段投影、受限 HTTP 和分页 |
| 同目录 `ssic.py`、`db.py`、`service.py` | 行业评估、暂存表、去重、观察、授权、准入和人工审计 |
| 同目录 `quality.py`、`cli.py`、`__init__.py` | 只读质量统计和 CLI 接口 |
| `migrations/versions/0007_acra_staging.py`、`migrations/env.py` | 新表迁移和模型注册 |
| `src/verdantrock_leads/cli.py` | 注册 ACRA 命令 |
| `src/verdantrock_leads/enrichment/service.py`、`evidence.py` | 受权 ACRA 企业、来源门控和名称证据接入任务4 |
| `src/verdantrock_leads/review.py` | ACRA 企业与已有人工核实审计关联 |
| `tests/test_task5_2_acra_adapter.py`、`tests/test_task5_2_acra_service.py`、`tests/test_task5_2_acra_cli.py` | 53 项新增离线测试 |
| `tests/test_task5_planner.py`、`tests/test_enrichment_storage.py` | 最新迁移 revision 断言更新 |
| `scripts/task5_2_acceptance.py` | 正式库备份和无联网完整性证据 |
| `docs/TASK5_2_OPERATIONS.md`、`README.md` | PowerShell 操作与阶段入口 |
| 三份 `TASK5_2_*REPORT.md` | 验收、质量和 SSIC 映射交付 |
| `docs/superpowers/plans/2026-10-12-acra-enterprise-integration.md` | 实施计划、判断及验证记录 |

开始时已存在的其他未提交工作保留。本轮没有修改 Google Key/预算，没有提交或推送 Git。

## 8. PowerShell 重运行

在项目根目录最简单的离线测试：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra preflight
```

然后检查计划、候选和质量：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra search-preview
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra search --dry-run
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidates
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra quality-report
.\.venv\Scripts\python.exe -m pytest -q --basetemp=data/test_tmp/acra_manual_new_run
```

重复测试使用新的 basetemp 名称。完整审核、撤销、重新准入和后续任务4命令见 [操作说明](docs/TASK5_2_OPERATIONS.md)。

## 9. 等待授权的具体试点

当前计划哈希：`746b5165aa8676f95bba72d187baeb084649fa938c0a9472f928a21b6e7108a3`（配置哈希，不是密钥指纹）。

| 顺序 | 请求 | 最大接收企业行 |
|---|---|---|
| 1 | C 分片元数据，验证真实字段与版本 | 0 |
| 2 | C 分片 Primary SSIC = 23951，offset 0，limit 10 | 10 |
| 3 | C 分片 Secondary SSIC = 23951，offset 0，limit 10 | 10 |

总计最多 **3 次 API 请求（含元数据）/20 条接收记录**，无重试、无自动翻页、失败立即停批次，按实际返回计数且来源内 UEN 幂等去重。不下载整个国家数据、不切换其他来源。公开 API 预计费用 US$0；现有 Google 预算完全不参与此试点。

此范围只查 C 和 23951 主次行业，其他 26 个分片、其他行业及第二页未覆盖，不能声称完整新加坡市场。若服务端筛选或 schema 不支持预定方案，只报告实际限制，不试探额外参数、不下载大 CSV。

## 10. 局限与后续建议

- 首批真实企业成果尚未取得；应在明确授权后验证元数据和筛选，更新三份报告。若命中为空如实报告。
- SSIC 是登记声明，包含自定义描述和较宽分类；不能证明当前生产、管桩专长、矿渣粉或具体粉磨工艺。实际材料及设施需独立核实。
- UEN 校验为格式校验，不是校验位或实时登记证明。不同 UEN 的集团法人不能自动归并。
- 地址全部暂缓；没有官网/联系方式保证，缺失不代表不存在或无商业价值。
- 合法登记候选获人工准入后，任务4可接受业务人员独立获得的官网或授权企业服务信息；先核实网站身份与访问/保存权限，再用已有受限补充流程取得公司总机、通用业务邮箱和设施证据。每字段保留来源和核实状态，不能从 Google 受限内容反推或批量抓取企业名录。
- 有独立人工标签后才评估行业精确率；只有完整标注样本才能计算样本召回率。

实际使用 Skills：brainstorming / writing-plans 用于明确范围和接口；executing-plans 执行与单次独立终审；test-driven-development / systematic-debugging 复现并修复问题；requesting-code-review 与 verification-before-completion 用于审查和最终证据。using-superpowers 用于技能选择。

**现停止等待新的真实 ACRA 试点授权；未开始全球扫描、调度、界面、云端部署或泛微接入。**

---

## 11. 真实联网最终验收（2026-10-12）

**本节为最新结果；第1–10节保留为此前离线阶段历史。用户已在本会话明确授权本轮最多3次请求。实际执行2次，主行业查询失败后停止，未使用第三次额度。**

### 11.1 授权、预检及备份

执行前重新核对 C / `d_c0650f23e94c42e7a20921f4c5b75c24` / SSIC 2025 / 23951 / 主次行业各 offset 0、limit 10。配置哈希与离线方案一致，数据库 revision 0007，字段权限仅允许非个人公司登记属性，注册地址和个人字段不请求。程序启动、资源限制、失败停止与只读预检通过；执行前相关离线测试 **56 passed，22.76秒**。

新授权 ID：`acra_task5_2_e16edfc463eb41a383e2a2fa1632f4c3`。独立执行 ID：`94e1dd48-4178-411e-a24a-5276805eb30d`。授权文件和一次性执行标记分别位于：

- `data/authorizations/acra_task5_2_e16edfc463eb41a383e2a2fa1632f4c3.json`
- `data/diagnostics/task5_2_live_execution_claimed.json`

执行前使用 SQLite backup API 创建并验证两份新备份：

- `data/backups/task5_before_acra_live_e16edfc463eb41a383e2a2fa1632f4c3_leads.sqlite3`
- `data/backups/task5_before_acra_live_e16edfc463eb41a383e2a2fa1632f4c3_osm_leads.sqlite3`

历史授权和执行标记未复用、删除或覆盖。本次独立授权已领取并记录失败，脚本禁止再执行此批次。

### 11.2 实际请求

| 顺序 | 请求 | UTC开始时间 | HTTP / 处理结果 | 调用耗时 |
|---|---|---|---|---|
| 1 | C 分片元数据 | 14:23:52.635887 | **200**；真实 schema 解析成功 | 约0.663秒 |
| 2 | Primary SSIC=23951，offset=0，limit=10 | 14:23:56.148039 | **409**；`api_http_error`，立即停止 | 约0.504秒 |
| 3 | Secondary SSIC=23951，offset=0，limit=10 | 未执行 | 主查询失败后跳过 | 不适用 |

整个服务执行耗时 **4.061秒**（含频率等待和记账）。共 **2次实际HTTP请求**，未重试、翻页或请求其他分片/代码。元数据已读取正文 **12,846字节**；409错误正文未读取，不能将正文计数0解释成完整网络流量为0。估算公开接口费用 **US$0**，没有付费商业API请求；未查询账单，因此不是账单核验金额。Google US$1月预算和请求记录未改变。

实际主查询使用元数据解析的字段 ID，其中筛选为 `{"c_7t001n9rq4ae7j4jg7a6mr8eq":"23951"}`，排序为 `c_322p00t869opgquhk4es1e16t asc`，只投影9个必要登记字段。完整非敏感参数保存在调用账本及结果JSON，无密钥或请求头。

### 11.3 已获得的真实元数据

来源：Accounting and Corporate Regulatory Authority。数据集：`ACRA Information on Corporate Entities ('C')`，格式CSV，**53列**，实际 `lastUpdatedAt=2026-09-16T10:00:37+08:00`。实际列标识为不透明的 `c_*` ID，动态标签映射成功：

| 内部字段 | 真实元数据 ID |
|---|---|
| UEN | `c_322p00t869opgquhk4es1e16t` |
| 企业名称 | `c_6teomwettcmj27g70qaoq0srp` |
| 法人类型 | `c_crjobozp0qz4yl77zs7zqt3l0` |
| 登记状态 | `c_1yr6lbxgepj56ioj2hbmb6rxn` |
| 注册日期 | `c_4i4rsvlzwpshzto7u5zdibind` |
| Primary SSIC | `c_7t001n9rq4ae7j4jg7a6mr8eq` |
| Primary描述 | `c_ahn670c1he79spam4ldmovx54` |
| Secondary SSIC | `c_nbmsl7mvhhluozkg8faylzxg` |
| Secondary描述 | `c_ah4a3pjnq5n589o9em5mmlk8t` |

这是**元数据字段可解析**的真实证据，不证明这些ID已经可以用于 datastore 筛选；主查询未成功。元数据没有明确声明 SSIC 版本，尚未获得企业行来核对实际行业描述。2025仍为既有官方转换依据下的配置选择，详见 SSIC 报告追加章节。

### 11.4 真实企业指标与未知项

| 指标 | 本轮实际结果 |
|---|---|
| 实际请求 | 2 |
| 成功解析的企业记录 | **0**；未取得合法企业搜索响应 |
| 服务端行业查询的命中总数 | **未知**，不能把HTTP409当作0命中 |
| 不同UEN、主行业命中、次行业命中、主次重复 | **未验证 / NULL**；次查询未执行 |
| 符合登记状态/法人条件、UEN结构、描述一致性的数量 | **未验证 / NULL** |
| 处理过程中因权限、字段或状态排除的企业行 | 0（没有企业行进入处理，不代表所有企业权限通过） |
| 新暂存登记候选 / 来源内重复操作 / 疑似历史关联 | **0 / 0 / 0** |
| 新增待人工复核 | **0**，原有39项保持原样 |
| 新确认实际生产 / 工厂 / 有效客户 | **0 / 0 / 0** |
| 新获得官网 / 电话 / 邮箱 | **0 / 0 / 0** |
| 新具备正式销售开发资格 | **0** |
| 企业查询分页 / 单页截断情况 | **未验证**，没有成功搜索页 |
| 真实幂等入库与主次去重验收 | **未完成**；离线覆盖仍通过 |

没有建立虚构企业或以模拟样本补足数量。已有名称标准化、UEN去重、RightsGrant和复核流程本轮未接收到可处理企业，不能宣称其真实入库验收已经通过，也不能将本次结果归因于C分片中没有混凝土企业。

### 11.5 HTTP409的证据与局限

已确认失败发生在官方域名的 datastore 主行业查询；元数据HTTP200。安全分类为 **`api_http_error`**，具体根因 **unknown**。现有传输器在非200状态立即关闭响应，本轮没有读取服务器结构化错误码、字段路径或消息，官方[搜索文档](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)也未给出足以识别此次409根因的专门说明。

因此不能断言某个字段、排序、凭据或服务设置就是根因；没有擅自修改参数再试。下一步应在另获指令后先增加有界、白名单化的错误响应诊断，并向官方确认元数据 `c_*` 与 datastore 的 fields/filters/sort命名空间关系。获得可靠错误证据后再决定修复；任何新真实请求都需要新的明确授权，不能使用本批次剩余一次额度。

### 11.6 数据安全、代码补充及最终回归

只增加 **1条ACRA执行记录和2条调用记录**。暂存候选、观察、ACRA动作仍为0。原5家企业、27条OSM、38个Google ID、39条复核、33条字段证据，以及全部旧表行、人工结果、预算和历史授权保持一致。正式库/OSM均 `integrity_check=ok`、外键错误0，revision分别0007/osm0001，OSM整文件哈希相同。

使用[Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence)及既有产品/国家/法人范围 RightsGrant；本轮没有企业内容写入，无个人字段、地址、虚构坐标或联系方式。保存的元数据列名称属于schema，不含企业地址或人员姓名值。没有Google、商业企业API或官网请求。

本轮文件补充：

- `scripts/task5_2_live_acceptance.py`：离线备份和哈希、有界一次性执行、临时UEN集合转成统计、实际调用证据和只读完整性核对。
- `tests/test_task5_2_live_acceptance.py`：3个离线用例，核对统计、主次重叠、敏感内容不进入统计、筛选异常及范围限制。
- `src/verdantrock_leads/b2b_sources/acra/quality.py`、`tests/test_task5_2_acra_cli.py`：修正“有API尝试但没有合法搜索页”被误表示为已观察0行业企业的报告问题。新增2个用例先失败、修复后通过；失败业务指标为NULL，成功空页仍可以报告观察到0。
- 三份本报告追加真实证据，保留离线历史；ACRA请求结构、SSIC规则、Google配置未改。

最终完整回归：**336 passed，139.82秒，失败0、错误0、跳过0，退出码0**。包含原331项及5项新增用例；真实HTTP409与Mock测试明确区分，336项通过不代表企业查询通过。

主要证据：

- `data/diagnostics/task5_2_live_baseline.json`、`task5_2_live_result.json`：备份基线、两次真实调用及元数据；不含原始企业响应。
- `task5_2_live_execution.log`、`task5_2_live_execution_claimed.json`：执行证据与防复用标记。
- `task5_2_live_final_verification.json`：完整回归后的最终只读保持检查。
- `task5_2_live_current_quality.json`：`attempted_no_valid_search_response`、`business_metrics_available=false`。
- `task5_2_live_offline_precheck.log`：56项执行前检查。
- `task5_2_live_quality_red.log` / `task5_2_live_quality_green.log`：报告修正的离线RED→GREEN；后者37项通过。
- `task5_2_live_complete_final.log` / `.xml`：336项最终回归。

本轮实际使用 using-superpowers、verification-before-completion、systematic-debugging、test-driven-development（含writing-good-tests），用于技能选择、证据验收及质量报告的离线修正。

**最终结论：元数据连通验收通过；企业筛选、真实去重和合规暂存业务验收未通过，受HTTP409中断。已停止真实调用，不开始任务5.3或其他搜索。**
