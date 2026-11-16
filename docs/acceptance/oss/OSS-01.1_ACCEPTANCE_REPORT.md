# OSS-01.1 正式验收报告（历史归档）

## 1. 任务基本信息

- 原任务日期：2026-11-15；归档日期：2026-11-15。
- 项目：`D:\Thoma\Codex files\verdantrock-tech-app`。
- 原聊天：`01a14a24-c26f-7992-9aa5-0e7f49220925`。
- 原始 final 消息 ID：`msg_0d0978dc7a03a654016af944f94a808191b0057589e5bcef8b`。
- 性质：原已发送审计结果的 MD 归档，不重新执行原审计、不补造运行证据。
- 第一依据：下面附录完整保留原消息正文。原始文本另存 `../oss/evidence/history/OSS-01.1_original.txt`；SHA256 及交叉核对见 `../oss/evidence/history/verification.json`。

## 2. 任务目标与范围

只读源码、Git 和公开项目研究，判断成熟组件替代价值；不安装、迁移、修改业务代码、删除模块或执行 Git 提交。详细范围、架构、候选清单、许可证、调用位置、清理方案见附录。

## 3. 实际完成工作与技术变化

完成当时的静态盘点和选型分析。没有实际组件接管、生产依赖安装、数据库/API 改造或真实来源准入。建议和后续路线均为规划。

原报告筛选 **33 个候选项目**，未发现能直接、完整、合法接管当前系统的成熟开源平台，推荐成熟组件组合。Arrow/DuckDB 处理通用列式读取，Scrapy 处理通用网页解析，Splink 提供匹配建议；Worker、唯一 UsageLedger、Single Owner、UNKNOWN、BusinessIngress、企业身份和来源证据继续保留。

Google Maps、高德、百度的代码工具许可不能代替数据及服务使用权。所有候选固定构建的传递依赖许可终审当时尚未完成。清理仅为未来清单，不代表删除。

Word 交叉材料位于当前工作区外的本聊天产物目录：`C:\Users\Thoma\.codex\visualizations\2026\10\17\01a14a24-c26f-7992-9aa5-0e7f49220925\OSS-01.1\OSS-01.1_全球线索采集系统开源替代专项审计.docx`。该文档增加了排版封面和图示，并将结尾无文件声明改为历史时态；本归档仍以原聊天正文为准。原报告 OSS-01.2 至 OSS-01.7 路线完整保留。

## 4. 测试与验收核对

| 项目 | 原任务结果及证据 | 结论 |
|---|---|---|
| 静态源码及开源选型审计 | 原消息中的实际源码定位、官方仓库和条款链接 | 原审计完成 |
| Git 与文件保护核对 | 原消息记录的任务前后状态及保护组 | 依原记录保留，未在归档时冒充重测 |
| 候选安装、性能、输出一致性及实际集成 | 原任务未执行 | NOT RUN |
| Windows 原型或生产运行验收 | 原任务未执行 | NOT RUN |
| 真实 Owner / 来源授权 / 正式业务写入 | 原任务未授权、未实施 | NOT_APPLICABLE |
| 无法从原记录证实的传递依赖终审及资源表现 | 原报告明确待验证 | NOT RUN |

静态审计完成不代表候选组件集成通过。原报告列出的限制、首次证据及未知项全部保留。

## 5. 文件、数据库、API、配置及 Git

- 原任务：依原消息，项目文件未修改、数据库/API/配置/依赖未变，无 Git 提交。
- 本次归档：新增本报告、原消息文本及归档核对证据；另建立统一验收规范。这些是本次文件变更，不能算作原任务修改。
- 原任务 Git 状态以附录为准；当前归档任务 Git 状态见 OSS-01.2 报告及本轮 baseline/final 证据。
- 删除文件：无。历史验收记录未覆盖。

## 6. 遗留风险与最终结论

原只读盘点和技术选型审计已完成；安装兼容、完整依赖/安全终审、真实数据许可及实际集成均未因此通过。以下附录为验收依据，保留原始结论及其时间边界。

## 附录：原始 Codex 审计报告正文

<!-- BEGIN ORIGINAL OSS-01.1 -->
# OSS-01.1 全球线索采集系统开源替代专项审计

审计日期：2026年11月15日。  
审计范围：当前本地源码、配置、既有验收证据及公开 GitHub、官方文档。  
本轮未修改项目文件、安装依赖、运行采集、打开数据库进行业务查询或执行 Git 写操作。

## 1. 执行摘要

**本轮没有找到一个能够直接、完整、合法地接管绿磐科技全球线索采集系统的成熟开源平台。**

找到了可以显著减少通用技术开发的成熟组件，也找到了接近完整产品的线索采集平台。但它们普遍存在以下覆盖缺口：

- 地点信息与法律企业身份混用。
- 主要依赖 Google Maps 网页抓取或商业数据 API。
- 不覆盖目标国家的官方登记接入和字段权利。
- 自带任务、重试、存储及计费逻辑，与当前唯一 Worker、UsageLedger 和 UNKNOWN 处理存在冲突。
- 无法直接承接现有来源证据、准入审核及跨库提交绑定。

**推荐采用“成熟组件组合＋现有业务控制核心”的方案。**

| 优先方向 | 推荐技术 | 实际作用 |
|---|---|---|
| 地理数据读取与过滤 | PyArrow、DuckDB、Overture 官方工具 | 减少文件扫描、投影、过滤和格式适配工作 |
| OSM 文件处理 | 现有 Pyosmium；必要时 osmium-tool | 继续复用成熟 PBF 解析及裁剪能力 |
| 网页解析与受控采集 | Scrapy 优先；Crawlee Python 备选 | 减少解析器、中间件和采集工具代码 |
| 企业匹配建议 | Splink＋现有 RapidFuzz | 生成可解释的疑似重复候选 |
| 人工数据整理 | OpenRefine | 辅助离线清洗、聚类和核对 |
| 电话标准化 | python-phonenumbers | 替代自行维护国际号码格式规则 |
| 官方登记接入 | 各国官方文件/API＋薄适配器 | 保留来源差异，避免寻找并不存在的统一免费接口 |
| 权利、预算、执行和准入 | 现有实现 | 保持唯一业务权威 |

**不建议现在整体替换 Worker、UsageLedger、Single Owner 或 BusinessIngress。** 当前这些模块已经承担具体安全契约，换用通用框架不会自动减少对应工作。

---

## 2. 当前工作区及现有系统盘点

### 2.1 本轮重新核验的项目状态

| 项目 | 执行前与执行后结果 |
|---|---|
| 工作区 | `D:\Thoma\Codex files\verdantrock-tech-app` |
| Git 分支 | `main` |
| HEAD | `936696d5d44dfacbc26415bf59d56bc88dce1fad` |
| 远程仓库 | `HuangChenkai219/verdantrock-tech-app` |
| 公开远程 main | 与本地 HEAD 相同 |
| 已修改文件 | 0 |
| 已暂存文件 | 0 |
| 未跟踪文件 | 0 |
| 499 份保护文件 | 摘要无漂移 |
| 39 份路径基线 | 摘要无漂移 |
| 31 份原数据库文件 | 摘要无漂移 |
| 3 份历史数据库副本 | 摘要无漂移 |
| Workbuddy 原模板 74 份文件 | 摘要一致 |
| 历史问题 | 89 项保留，台账无工作区修改 |
| 真实来源候选 | 23 条继续禁用，请求及费用上限为零 |

数据库检查采用文件摘要，**没有通过业务服务打开原库，也没有执行迁移或测试写入**。

### 2.2 国家配置的真实含义

当前存在多层配置，不能把其中的 `enabled` 统一解释为真实来源已开放：

- [countries.yaml](<../../../config/countries.yaml>)：旧扫描配置只有 MY。
- [global_catalog.yaml](<../../../config/global_catalog.yaml>)：14 个国家、73 个地区条目、15 个行业、247 个关键词条目。
- 14 国为：**SG、MY、ID、VN、TH、PH、CN、AU、AE、US、CA、DE、FR、IT**。
- 全球目录中的国家条目仍有 `needs_configuration` 状态。
- [providers.yaml](<../../../config/providers.yaml>)：保留 MY Overture、OSM 等历史适配配置。
- [lead_collection.yaml](<../../../config/lead_collection.yaml>)：SG 指定区域、已有登记记录及离线准备路径。
- [source_admission.disabled.json](<../../../config/source_admission.disabled.json>)：六国 23 条真实来源候选全部禁用。

因此，**14 国目录、六国候选材料和实际可执行来源是三个不同范围**。

### 2.3 实际功能、调用链和完成程度

以下“已有实现”来自本轮源码检查；历史验收仅说明其原验收范围，本轮没有重新运行。

| 功能 | 实际实现与调用位置 | 当前判断 |
|---|---|---|
| 国家、地区、行业、关键词 | `search_planning/catalog.py`、`geography.py`、全球目录 | 已有目录与边界校验；全球完整可执行覆盖尚未形成 |
| 地理边界与网格 | [geo.py](<../../../src/verdantrock_leads/geo.py>)、`scanning.py` | 已用 Shapely；另有 geoBoundaries 获取路径 |
| Overture 读取 | [providers.py](<../../../src/verdantrock_leads/providers.py:30>) → `OvertureAdapter.iter_places()` | 已用 Arrow Dataset、列投影、BBox 过滤及批读取 |
| Overture 多源桥 | [multi_source/overture.py](<../../../src/verdantrock_leads/multi_source/overture.py>) → 上述 Adapter | 已实现；只计一次逻辑提取，内部 S3 GET 数不可观测 |
| Overture 受控接收 | `multi_source/overture_controlled/` → `lead_collection/overture_bridge.py` | 有受控 HTTP、Parquet、版本和接收规则；不能等同于日常真实采集已开放 |
| OSM Overpass | `multi_source/osm.py` → 原传输与账本 | 有查询、解析和限制；不是全球稳定服务承诺 |
| OSM PBF | [multi_source/osm_local.py](<../../../src/verdantrock_leads/multi_source/osm_local.py>) → Pyosmium → ODbL Store | 已复用成熟解析库；受控包路径另有来源和文件检查 |
| ACRA API/CSV | `b2b_sources/acra/`、`lead_collection/acra_csv.py`、`acra_datastore_schema.py` | 接收、Schema、UEN、SSIC、证据及审核代码存在；当前正式执行仍受门禁约束 |
| 其他国家登记 | 候选配置、资料及通用权利模型 | 未形成八国成熟登记连接器集合 |
| 名称、网站标准化 | [cleaning.py](<../../../src/verdantrock_leads/cleaning.py>) | Unicode、公司后缀、域名处理已有实现；国际地址/电话标准化仍可增强 |
| 企业去重 | [dedupe.py](<../../../src/verdantrock_leads/dedupe.py>) → RapidFuzz、来源 ID、名称/域名/位置证据 | 有保守规则；模糊结果进入复核，不是完整概率实体识别平台 |
| 跨来源企业关系 | [cross_source.py](<../../../src/verdantrock_leads/lead_collection/cross_source.py>)、`relationships.py` | 已有建议、人工确认及版本失效处理；不自动证明工厂关系 |
| 行业与评分 | `classifier.py`、`scoring.py`、分类与角色配置 | 已有多语言关键词、排除词、生产商/经销商区分；评分不等于采购意愿 |
| 网站补充信息 | [enrichment/service.py](<../../../src/verdantrock_leads/enrichment/service.py>) → 权限、HTTP、解析、联系人与证据 | 有受控服务；HTML 提取器较基础，无通用浏览器渲染能力 |
| 质量与人工复核 | `quality.py`、ACRA quality、registration review、关系复核 | 已有多层实现；必须继续保留业务判断 |
| 手动与自动任务 | [collection_control_routes.py](<../../../src/verdantrock_leads/api/collection_control_routes.py>) → `CollectionControlService` → `WorkerService` | DEV_LOCAL 合成路径已装配，已有历史原生验收 |
| 暂停、继续、停止 | `worker/service.py`、`runtime.py`、`autonomy.py` | 原租约、检查点、幂等和回执机制存在 |
| 调度与恢复 | `schedule.py`、`runtime.py`、`store.py` | 已有时隙、DST、漏时隙及恢复机制；不应再加第二套权威调度 |
| 预算与 UNKNOWN | [usage_governance.py](<../../../src/verdantrock_leads/worker/usage_governance.py>)、`usage_policy.py` | 原 `provider_usage` 唯一消费事实；UNKNOWN 保留预算及并发占用 |
| 权利及批准 | `management/single_owner.py`、常设授权、RightsGrant、Publication | 技术实现和合成证据存在；真实 Owner 登记、政策及真实来源授权不能据此认定完成 |
| 受信发送 | [execution_fence.py](<../../../src/verdantrock_leads/worker/execution_fence.py>) | 授权、预算、请求绑定和发送围栏存在；不等于任意第三方 SDK 已纳入围栏 |
| 目标提交与恢复 | [batch_commit.py](<../../../src/verdantrock_leads/worker/batch_commit.py>) → [BusinessIngress](<../../../src/verdantrock_leads/lead_collection/business_ingress.py>) | 目标业务与本地 receipt 原子提交；Worker 完成记录另行持久化 |
| 线索查询、导出、转客户 | `LeadCollectionService.query/detail/export/crm_projection` → CRM 服务 | 已有许可、复核及 Sales 资格检查；来源结果不能直接写客户库 |
| 地图展示 | `desktop/src/api/PlaceMap.tsx` | 当前为受许可过滤的 SVG 点位示意，不是完整底图平台 |

当前目录还保留早期 CLI、扫描及多源导入路径。它们与现代受治理 Worker **不能仅凭同名 Provider 视为同一执行入口**。原账本在安装治理保护后会拒绝旧写入，这是应继续保留的兼容边界。

### 2.4 当前架构

```mermaid
flowchart TD
    UI["Tauri / React 桌面"]
    API["FastAPI 固定接口"]
    CC["CollectionControlService"]
    M["Management<br/>Owner、RightsGrant、授权、Publication"]
    W["原 Worker<br/>计划、Run、租约、检查点"]
    L["唯一 UsageLedger<br/>provider_usage"]
    F["执行与发送围栏"]
    S["来源适配器 / 本地文件解析"]
    R["来源接收、清洗、分类、去重、复核"]
    T["原 Target / BusinessIngress<br/>业务行＋本地 Receipt"]
    C["线索查询与受控 CRM 转换"]

    UI --> API --> CC
    CC --> M
    CC --> W
    W --> L
    W --> F --> S --> R
    R --> T --> C
    M --> F
    M --> T
    T -->|"原 Key 查询及完成检查点恢复"| W
```

### 2.5 真正值得优先替换的部分

按源码复杂度和外部变化敏感度判断，优先级是：

1. **地理文件发现、扫描、过滤和格式变化处理。**
2. **网页 HTML/结构化数据解析，以及未来 JavaScript 页面渲染。**
3. **国际电话、地址和企业匹配建议。**
4. **各国来源薄适配器的重复分页、字段映射代码。**

这属于技术判断。本项目没有可用于核算历史模块耗时的工时记录，不能据代码量断言某模块已经消耗多少人月。

---

## 3. GitHub 候选项目及维护情况

本轮筛选了 **33 个项目**。

下表为本轮公开查询快照。`开放项`是 GitHub API 的 **Issue＋PR 合计**，不是单独 Issue 数。源码日期优先查询核心源码目录；日期为该目录最近提交，不冒充整个仓库所有实现文件的最终变更日。

“未确认 Release”表示本轮未取得可用的正式 Release 证据，不能据此推断项目没有发布过包。

### 3.1 完整平台与采集框架

| 项目 | Star / Fork | 已核源码提交 | 正式 Release／日期 | 开放项 | 许可证与初步结论 |
|---|---:|---|---|---:|---|
| [gosom/google-maps-scraper](https://github.com/gosom/google-maps-scraper) | 8,083 / 1,281 | `gmaps`：2026-09-20 | 1.18.2／11-08 | 67 | MIT；最接近完整地点线索产品，数据条款阻断生产推荐 |
| [omkarcloud/google-maps-scraper](https://github.com/omkarcloud/google-maps-scraper) | 3,928 / 562 | 当前树未见运行源码 | 未确认 | 4 | 仓库 MIT；不能认定下载产品完整开源 |
| [ProspectFinder](https://github.com/pluggedspace/ProspectFinder) | 2 / 0 | `apps`：2026-08-18 | 未确认 | 0 | Apache-2.0；成熟度证据不足 |
| [OutreachIQ](https://github.com/jqaisystems/outreachiq) | 5 / 1 | `server.py`：2026-07-17 | 未确认 | 0 | MIT；依赖 Google Places 等 API |
| [BlitzProspector](https://github.com/malharlakdawala/blitzapi-opensource) | 2 / 1 | 后端：2026-08-01 | 未确认 | 3 | MIT 前端/服务；数据依赖商业 Blitz API |
| [Crawlab](https://github.com/crawlab-team/crawlab) | 12,299 / 1,885 | 2024-10-09 | 0.6.3／2023-07-26 | 166 | BSD-3-Clause；维护及第二任务体系成本不利 |
| [Scrapy](https://github.com/scrapy/scrapy) | 65,404 / 12,142 | 2026-11-13 | 2.20.0／11-06 | 172 | BSD-3-Clause；优先研究 |
| [Crawlee JS](https://github.com/apify/crawlee) | 26,449 / 1,765 | 包目录：2026-11-13 | 3.18.2／09-29 | 141 | Apache-2.0；需要 Node 运行时 |
| [Crawlee Python](https://github.com/apify/crawlee-python) | 9,674 / 832 | 2026-11-13 | 1.11.2／11-10 | 85 | Apache-2.0；Python 备选 |
| [Playwright](https://github.com/microsoft/playwright) | 100,200 / 6,882 | 2026-11-14 | 1.65.1／11-13 | 41 | Apache-2.0；浏览器能力组件 |
| [Crawl4AI](https://github.com/unclecode/crawl4ai) | 87,371 / 9,116 | `crawl4ai`：2026-10-20 | 0.9.5／10-14 | 349 | Apache 文本另附署名要求；条件候选 |
| [Firecrawl](https://github.com/firecrawl/firecrawl) | 201,856 / 10,586 | API：2026-11-13 | latest API 返回 2.11.0／06-19¹ | 801 | 主体 AGPL；服务较重，暂不优先 |
| [Botasaurus](https://github.com/omkarcloud/botasaurus) | 5,843 / 508 | 最新提交 11-13 为发布相关；未精确确认最新运行代码日 | 未确认；setup 为 4.0.97 | 59 | MIT；维护集中、依赖多，非首选 |
| [Portia](https://github.com/scrapinghub/portia) | 9,499 / 1,378 | `slybot`：2019-06-18 | 未确认 | 129 | BSD-3-Clause；仓库已归档，不采用 |

¹ Firecrawl 官方自托管指南指定 **v2.11.162**，与 `releases/latest` 返回结果不同。必须按实际固定版本、标签和安全补丁核对，不能机械安装 API 所谓“latest”。[官方自托管说明](https://docs.firecrawl.dev/contributing/self-host)

### 3.2 地理数据、实体识别与字段处理

| 项目 | Star / Fork | 已核源码提交 | 正式 Release／日期 | 开放项 | 许可证 |
|---|---:|---|---|---:|---|
| [Overture Python](https://github.com/OvertureMaps/overturemaps-py) | 280 / 48 | 2026-11-10 | 2.1.1／11-10 | 4 | MIT |
| [DuckDB](https://github.com/duckdb/duckdb) | 43,077 / 4,202 | 2026-11-13 | 2.0.0／10-21 | 1,221 | MIT |
| [Apache Arrow](https://github.com/apache/arrow) | 17,298 / 4,451 | 2026-11-13 | 26.0.1／11-03 | 2,183 | Apache-2.0，另有第三方许可清单 |
| [Pyosmium](https://github.com/osmcode/pyosmium) | 402 / 78 | `src`：2026-10-26 | 4.3.2／10-18 | 14 | BSD-2-Clause |
| [osmium-tool](https://github.com/osmcode/osmium-tool) | 715 / 121 | `src`：2026-10-18 | 1.19.0／01-18 | 14 | GPL-3.0 |
| [AllThePlaces](https://github.com/alltheplaces/alltheplaces) | 852 / 307 | spiders：2026-11-14 | 未确认 | 788 | 爬虫 MIT；发布数据 CC0 |
| [Dedupe](https://github.com/dedupeio/dedupe) | 4,530 / 580 | `dedupe`：2024-08-10 | GitHub Release 未确认；项目声明 3.0.3 | 93 | MIT |
| [Splink](https://github.com/moj-analytical-services/splink) | 2,583 / 286 | `splink`：2026-11-04 | 5.0.0／09-18 | 221 | MIT；可选 GPL 依赖需区分 |
| [OpenRefine](https://github.com/OpenRefine/OpenRefine) | 12,107 / 2,204 | `main/src`：2026-11-05 | 3.10.1／03-04 | 737 | BSD-3-Clause |
| [libpostal](https://github.com/openvenues/libpostal) | 4,925 / 474 | `src`：2025-10-18 | 1.1／2018-05-09 | 300 | MIT；训练数据另有许可 |
| [python-phonenumbers](https://github.com/daviddrysdale/python-phonenumbers) | 3,780 / 446 | 2026-11-06 | 发布准备提交为 9.0.43；正式 Release 未确认 | 11 | Apache-2.0 |
| [python-stdnum](https://github.com/arthurdejong/python-stdnum) | 610 / 245 | `stdnum`：2026-08-15 | 2.2／01-04 | 136 | LGPL-2.1-or-later |

### 3.3 调度、ETL 与登记辅助

| 项目 | Star / Fork | 已核源码提交 | 正式 Release／日期 | 开放项 | 许可证与判断 |
|---|---:|---|---|---:|---|
| [APScheduler](https://github.com/agronholm/apscheduler) | 7,702 / 829 | `src`：2026-10-12 | 3.11.3／06-28 | 93 | MIT；只考虑触发时间算法 |
| [Prefect](https://github.com/PrefectHQ/prefect) | 24,158 / 2,663 | 2026-11-15 | 3.9.3／11-13 | 862 | Apache-2.0；当前不替换 Worker |
| [Dagster](https://github.com/dagster-io/dagster) | 16,425 / 2,421 | 2026-11-13 | 1.13.30／11-12 | 2,631 | Apache-2.0；当前运维收益不足 |
| [dlt](https://github.com/dlt-hub/dlt) | 6,095 / 656 | 2026-11-13 | 1.32.0／10-29 | 493 | Apache-2.0；受控读取/映射候选 |
| [ckanapi](https://github.com/ckan/ckanapi) | 211 / 81 | 2026-05-23 | 4.11／03-20 | 44 | MIT；仅适用于 CKAN 接口 |
| [EdgarTools](https://github.com/dgunning/edgartools) | 2,854 / 529 | 2026-11-15 | 6.2.0／11-15 | 33 | MIT；美国 SEC 范围辅助 |
| [Airbyte](https://github.com/airbytehq/airbyte) | 22,379 / 5,463 | 连接器：2026-11-13 | latest API 返回 2.0.0／2025-10-15 | 2,731 | 根目录 ELv2；部分组件 MIT，不能统一当作宽松开源 |

---

## 4. 成熟度、部署与安全评价

### 4.1 完整平台整体接管的研究结果

**最高优先级完整平台候选是 gosom，但最终不推荐其整体接管。**

它已经提供网页/API、任务队列、Worker、管理界面及中断恢复资料，功能完整程度明显高于零散抓取脚本。分布式模式还使用 PostgreSQL。[项目说明](https://github.com/gosom/google-maps-scraper)、[自托管平台说明](https://github.com/gosom/google-maps-scraper/blob/main/docs/saas.md)

阻止整体接管的原因：

1. 核心数据路径是 Google Maps 抓取，条款不支持直接推定可构建长期企业线索库。
2. 不提供八国官方登记、UEN 等身份验证闭环。
3. 自带队列、运行和重试，必须与当前 Worker 重新划定唯一执行权威。
4. 没有证据证明其能保留当前 UNKNOWN、预算锁、原 Key 及目标事务绑定。
5. 存在长期开放的完整性与网页适配问题，例如结果不全、页面结构异常。[问题 #50](https://github.com/gosom/google-maps-scraper/issues/50)、[问题 #56](https://github.com/gosom/google-maps-scraper/issues/56)

其他完整平台的结论：

- **Omkar Google Maps Scraper**：当前递归仓库树 99 个条目，未发现 `.py/.js/.ts/.go/.rs/.exe` 运行实现。文档说明下载产品基于 Botasaurus Desktop。这证明存在产品，不证明下载程序的全部实现由此 MIT 仓库交付。
- **ProspectFinder**：有 Django、Celery、Redis、SQLite/PostgreSQL 设计，但维护样本集中且正式发布证据不足。
- **OutreachIQ**：Flask、JSON 文件及外部 API，偏小团队营销流程，不适合作为现有事务系统的底座。
- **BlitzProspector**：提供商业 API 的自托管 UI，数据成本和权利仍由 Blitz 合同决定。
- **Crawlab**：是爬虫管理平台，无法直接解决业务身份、许可和准入；引入后会增加一套控制面。
- **Portia**：已归档，排除。

### 4.2 框架的适配程度

| 项目 | Windows 与运行条件 | 能复用什么 | 主要限制 |
|---|---|---|---|
| Scrapy | 原生 Python；当前源码要求 Python ≥3.11 | HTTP 采集、选择器、解析、中间件、导出、任务内恢复 | JOBDIR 不能替代原 Worker 回执；重试和下载必须受发送围栏控制 |
| Crawlee Python | Python ≥3.10；浏览器模式另装浏览器 | HTTP/浏览器统一抽象、存储、错误处理、并发 | 自有 RequestQueue、缓存和重试需要适配 |
| Crawlee JS | 当前分支要求 Node ≥22.13 | TypeScript 浏览器及 HTTP 采集 | 增加 Node 后台运行时，Python 项目适配成本更高 |
| Playwright | 官方支持 Windows；Node/Python API | JavaScript 渲染、页面操作 | 不具备企业登记、线索准入或可靠业务提交语义 |
| Crawl4AI | Python ≥3.10；可进程内或 Docker API | HTML/Markdown/结构提取、部分浏览器处理 | 额外署名条款、浏览器资源、LLM 结果验证与安全面 |
| Firecrawl | Docker 多服务；API、数据库、缓存、浏览器 | 统一抓取 API 与文档提取 | 运维、AGPL、版本和服务功能差异；非单机首选 |
| Botasaurus | Python＋浏览器/配套包，提供桌面工具链 | 通用抓取及工具界面 | 维护集中、依赖链较长；其规避检测能力不属于推荐用途 |

Scrapy 的 JOBDIR 支持任务内持久化，但不能证明业务 exactly-once。[Scrapy 持久化说明](https://docs.scrapy.org/en/latest/topics/jobs.html)

Crawlee 的未命名存储默认可能在启动时清理；会话轮换、重试也有独立语义，直接使用默认配置会与本项目恢复要求冲突。[存储文档](https://crawlee.dev/python/docs/concepts/storages)、[错误处理文档](https://crawlee.dev/python/docs/next/concepts/error-handling)

### 4.3 地理、实体识别与 ETL 的适配程度

| 项目 | 部署及资源特征 | 本项目适合的用途 |
|---|---|---|
| Overture 官方工具 | Python ≥3.11；无强制数据库服务 | 离线文件提取、格式及版本适配参考 |
| DuckDB | 进程内数据库；可限制内存、线程及临时磁盘 | 对隔离文件做批量 SQL 过滤、连接、统计 |
| PyArrow | 现有依赖，无额外服务器 | 继续作为 Parquet/Arrow 数据基础 |
| Pyosmium | 现有可选依赖，64位 Windows 有支持路径 | 继续解析 PBF，不重写底层解析 |
| osmium-tool | C++ 命令行；Windows 构建/运行需单独核验 | 大文件预裁剪、标签过滤；不直接嵌入桌面业务 |
| AllThePlaces | 当前分支要求 Python ≥3.11、<3.12 | 优先评估合法发布文件或独立隔离工具，避免直接塞入当前 Python ≥3.12 环境 |
| Splink | Python＋DuckDB；无需 PostgreSQL | 批量匹配建议、概率证据、阈值分析 |
| Dedupe | Python/Cython及多个科学计算依赖 | 需要人工标注的主动学习匹配备选 |
| OpenRefine | Windows 本地 Java 服务，提供打包版本 | 独立人工清洗工具，通过受控文件交换 |
| libpostal | C 库、模型文件占数 GB；Windows 配置较复杂 | 地址处理远期候选，不优先装配 |
| phonenumbers/stdnum | 本地库，无独立服务 | 格式检查和标准化；不能证明联系人归属或企业真实存在 |
| dlt/ckanapi | 可进程内，目标和源能力各不相同 | 分页、类型处理、CKAN 元数据读取；限制为薄适配层 |
| EdgarTools | Python ≥3.11，带缓存、网络访问 | 美国 SEC 披露主体的受控读取 |
| APScheduler | 可进程内；3.x 与开发中 4.x 有差异 | 时间触发算法参考 |
| Prefect/Dagster | 自有运行状态和服务；生产部署可能引入更多基础设施 | 未来复杂离线分析编排，当前不接管业务 Worker |
| Airbyte | 平台及连接器运行环境较重 | 当前 Windows 单机收益不足 |

**CPU、峰值内存和吞吐本轮均未实测。** 浏览器并发通常比静态 HTTP 和本地列式扫描占用更高，这是架构判断，不能写成现有电脑上的性能结果。

### 4.4 维护集中度和长期问题

本轮查询了最近提交作者及开放 PR 样本，没有把机器人数量当作维护团队规模：

- Scrapy、Playwright、Arrow、DuckDB、Prefect、Dagster：有多作者活动及持续发布。
- gosom、Crawl4AI、Botasaurus、EdgarTools：近期样本相对集中，应考虑关键维护者风险。
- Dedupe：最近仓库提交主要是 CI，核心目录最近提交较早；存在持续开放的依赖兼容问题。[Dedupe Issues](https://github.com/dedupeio/dedupe/issues)
- Crawlab：不能用较新的 `pushed_at` 替代默认分支实际实现提交；版本间隔较长。
- AllThePlaces：维护活跃，但大量网站适配意味着持续变更成本，不能承诺某行业或国家覆盖完整。
- Splink：仍有匹配参数、性能和依赖问题，需要针对企业数据验证。[Splink Issues](https://github.com/moj-analytical-services/splink/issues)

完整维护者人数、所有重要 Issue 的处置周期及服务 SLA 本轮没有获得充分证据，保留为未验证。

### 4.5 已查到的安全事项

| 项目 | 本轮证据 | 选型影响 |
|---|---|---|
| Scrapy | 2026-11-06 公告涉及非 HTTP 链接、跨域凭据、解压等；其中非 HTTP URL 问题修复于 2.20.0 | 必须固定已修复版本，限制下载协议和跳转 |
| Firecrawl | 严重 RCE 公告影响 `<2.11.31`，另有文件读取及 SSRF 公告 | 不能采用较旧 Release 作为安全基线 |
| Crawl4AI | 0.9.5 修复多项 SSRF、配置注入、模型选择及 TLS 检查问题 | 自托管必须核对安全版本及所有出站路径 |
| OpenRefine | 有公开安全公告和安全版本维护机制 | 仅绑定本机，导入文件与外部 reconciliation 受控 |
| 浏览器类项目 | 依赖浏览器本身及多种子进程 | 框架升级与浏览器安全更新都要纳入维护 |

来源：[Scrapy 公告](https://github.com/scrapy/scrapy/security/advisories)、[Firecrawl RCE 公告](https://github.com/firecrawl/firecrawl/security/advisories/GHSA-7843-ffpq-5f9p)、[Crawl4AI 安全政策](https://github.com/unclecode/crawl4ai/security/policy)、[OpenRefine 安全公告](https://github.com/OpenRefine/OpenRefine/security/advisories)。

没有查到公告不能解释为没有漏洞。本轮没有安装候选项目，也没有生成固定构建的漏洞扫描或完整 SBOM。

---

## 5. 各国数据源方案与合法性

### 5.1 共用的地点来源

**Overture Places 是当前最适合优先评估的全球地点基础数据。**

其优势是批量文件、结构化字段、开放许可和现有适配基础。它仍然不能保证混凝土工厂召回率、法律身份或联系方式准确性。

Overture 必须按主题及来源审核：Places 包含 CDLA、Apache、CC0 等来源；Transportation 等主题另有 ODbL。不能对整个 Overture 数据统一标注一种许可证。[许可与署名](https://docs.overturemaps.org/attribution/)、[Places 说明](https://docs.overturemaps.org/guides/places/)

**OSM 是独立的补充来源。** 保留 ODbL 数据边界、署名和派生数据库分析；加入 OSM 数据后的组合不能仅凭原始非 OSM 数据较宽松就认定没有共享义务。[OSMF 许可指南](https://osmfoundation.org/wiki/Licence/Community_Guidelines)

**AllThePlaces 值得列入补充候选。** 它复用品牌官网门店定位页面，发布标准化 POI。已核实代码 MIT、发布数据 CC0；本轮发现 Bunnings 适配，但没有证据证明其完整覆盖混凝土生产企业。爬虫中存在代理要求也不构成规避限制的许可。[项目及许可证](https://github.com/alltheplaces/alltheplaces)

### 5.2 八国登记与地图方案

| 国家 | 官方登记及身份来源 | 推荐技术路径 | 商业/地点补充及限制 |
|---|---|---|---|
| **SG** | ACRA / Data.gov.sg，UEN、名称、状态、SSIC | 保留现有 CSV/API 接收和字段适配；通用读取可用 Arrow/DuckDB | Overture、OSM 独立补充地点；登记数据不保证网站、电话、生产活动 |
| **MY** | SSM、SSM e-Info、MyDATA；CIDB 为行业资料候选 | 优先审核获许的官方批量文件或合同接口；没有确认可替代现有治理的成熟免费 SDK | SSM Company Listing 有收费与产品范围；CIDB 登记不等于全部混凝土制造商 |
| **ID** | AHU 企业资料；OSS/NIB 可作身份材料候选 | 官方获许文件/接口薄适配；PT、个人企业等类型分别处理 | AHU 公告有单条/批量资料服务；公开查询不代表免费无限 API |
| **VN** | National Business Registration Portal、Information Services | 先核实官方交付、字段、费用和复用权，再做适配 | 本轮确认门户服务入口；未确认开放批量 API 或生产存储许可 |
| **TH** | DBD DataWarehouse、Open-DBD | CKAN 元数据可研究 ckanapi；实际法人数据资源逐项核验 | 目录有 JSON/CSV 与许可标签；不能把目录 API 等同完整法人业务 API |
| **US** | 各州登记机构；SEC EDGAR 为披露主体补充 | SEC 可研究 EdgarTools；各州登记独立适配 | CIK 不等于所有美国企业登记；私营混凝土企业不能依赖 SEC 完整发现 |
| **PH** | SEC API Marketplace、CompanyInformationLookup、SEC Number | 官方订阅接口＋原受控 HTTP/DTO | 有免费限额与收费套餐；注册号查询不等于全库批量搜索 |
| **CN** | 国家企业信用信息公示系统；合法企业信息产品 | 优先合法合同 API/交付文件；保留统一社会信用代码与来源证据 | 企查查等商业产品、高德、百度分别审核；公示网页可见不等于允许批量抓取入库 |

官方依据：

- SG：ACRA 明确为按字母划分的 **27 份月度 CSV**；不是按混凝土行业分片。开放许可排除个人数据和未经许可的第三方权利，并要求署名。[ACRA 数据集集合](https://data.gov.sg/collections/2/view)、[Singapore Open Data Licence](https://data.gov.sg/open-data-licence)
- MY：官方列有按条件提供企业资料的批量 Excel 产品及费用，不能标为免费开源数据 API。[SSM Company Information](https://www.ssm.com.my/Pages/Product/Company-Information.aspx)
- ID：AHU 当前公告说明资料下载服务及不同企业类型的处理入口。[AHU 官方资料查询说明](https://www.ahu.go.id/pencarian/profil-pt)
- VN：[官方门户](https://dangkykinhdoanh.gov.vn/en/Pages/default.aspx)
- TH：[Open-DBD 目录](https://opendata.dbd.go.th/en/dataset/)
- US：公开读取 API 不需 API Key，但要求合规访问，当前官方上限为每秒10次；这与 EDGAR 报送账户/API 不是同一产品。[读取 API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)、[访问规则](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data)
- PH：当前门户列出 SEC Number 免费10次/日，以及不同付费 Company Information Lookup 套餐。实际启用前仍需确认合同、字段及费用版本。[SEC API Marketplace](https://portal.sec.gov.ph/home/)、[官方 API 文档](https://portal.sec.gov.ph/home/guides/API_DOCUMENTATION.pdf)
- CN：[国家企业信用信息公示系统](https://www.gsxt.gov.cn/)、[企查查开放平台](https://openapi.qcc.com/)。本轮公示系统返回403，未验证其批量接入条款，不建议尝试绕过。

OpenCorporates 可以作为跨国商业登记聚合候选，但 API、开放项目条件和商业使用合同必须区分，不能把客户端代码开源解释为数据免费。[官方 API 文档](https://api.opencorporates.com/documentation/API-Reference)

GLEIF 的 LEI 数据适合辅助实体身份核对，其主体覆盖范围也不能替代全部工商登记。[GLEIF 数据使用说明](https://www.gleif.org/en/lei-data/access-and-use-lei-data)

### 5.3 Google、高德、百度的明确结论

**Google Maps 网页抓取不进入推荐生产方案。**

Google Maps 用户条款限制批量下载；Platform 条款还明确限制抓取、缓存以及将企业名称、地址等复制保存到服务之外。抓取程序采用 MIT 不会改变这些限制。[用户条款](https://www.google.com/help/terms_maps/)、[Platform 条款](https://cloud.google.com/maps-platform/terms)

Google Places 官方 API 需要单独审核字段掩码、SKU、账户、费用、存储和展示规则。Place ID 有缓存例外，不能据此扩大为所有企业内容可长期存库。[Place ID 政策](https://developers.google.com/maps/documentation/places/web-service/place-id)

高德标准协议对存储、缓存、技术抓取及脱离服务使用内容有明确限制；百度协议区分商业用途和免费配额。**公司内部业务软件不能自动认定为免费非商业使用。**[高德协议](https://lbs.amap.com/pages/terms/)、[百度协议](https://lbsyun.baidu.com/index.php?title=open/law)

---

## 6. 推荐的开源组合架构

```mermaid
flowchart TD
    A["现有桌面/API/原 Worker"]
    B["现有授权＋唯一账本＋发送围栏"]
    C["受控来源获取<br/>获准文件或单次受控请求"]
    D["成熟通用处理组件"]
    E["标准化来源观察 DTO"]
    F["绿磐行业、身份、权利、去重与人工复核"]
    G["原 BusinessIngress＋Target Receipt"]
    H["原线索库与受控 CRM 转换"]

    A --> B --> C --> D --> E --> F --> G --> H

    P["PyArrow / DuckDB<br/>Overture / Pyosmium"]
    Q["Scrapy / 可选 Playwright"]
    R["RapidFuzz / Splink / phonenumbers"]

    P --> D
    Q --> D
    R --> F
```

推荐分两层接入：

**第一层先做纯本地处理。**

- 读取已获准、已登记摘要的文件。
- 第三方组件不获得联网、Owner 或正式库写入能力。
- 输出原 DTO，继续经过原质量、许可和准入检查。

**第二层才评估网络工具。**

每次实际外部请求仍须经过原授权与预留。框架内部的自动重试、重定向、robots 请求、浏览器子资源、代理访问、缓存更新也必须纳入边界。

如果做不到完整拦截和归属，相关组件只能继续用于离线解析，不能宣布已纳入受信发送围栏。

---

## 7. 现有功能替代矩阵

每个子模块给出一个主要分类：

- A：直接采用成熟实现。
- B：API或独立服务。
- C：复用部分组件。
- D：保留现有实现。
- E：继续研究。

| 现有子模块 | 分类 | 结论 |
|---|---|---|
| 全球国家、地区及行业范围配置 | **D** | 是公司业务范围及权限对象 |
| 地理边界与网格处理 | **C** | 继续 Shapely，减少自写算法；保留边界证据与授权范围 |
| Overture 文件读取、筛选 | **C** | 评估官方工具/DuckDB；保留版本、证据和 DTO |
| OSM PBF 解析 | **C** | 继续 Pyosmium；必要时增加离线 osmium-tool |
| OSM 许可隔离和来源接收 | **D** | 通用库不承担 ODbL 分离与准入 |
| ACRA 接收、UEN、SSIC 与准入 | **D** | 已有专项契约，不整体替换 |
| 其他国家官方登记接入 | **E** | 先确定官方交付和使用权，再决定薄适配 |
| CSV、Parquet 通用读取 | **A** | 使用标准 csv/Arrow/DuckDB，不再自研格式引擎 |
| HTML/JSON-LD 提取 | **C** | 优先 Scrapy/Parsel；保留证据和安全字段规则 |
| JavaScript 网页渲染 | **C** | 有明确必要且获许可时才采用 Playwright |
| 电话标准化 | **A** | 采用 phonenumbers；号码归属和可联系性仍由业务判断 |
| 复杂国际地址解析 | **E** | libpostal 的 Windows、模型资源及数据许可需进一步验证 |
| 企业疑似重复发现 | **C** | Splink/RapidFuzz 生成建议；不自动覆盖企业身份 |
| 企业身份和跨来源确认 | **D** | UEN、来源版本、人工关系确认必须保留 |
| 行业分类与评分 | **D** | 现有代码较小且业务特定，替换收益低 |
| 离线人工清洗工具 | **B** | OpenRefine 独立使用，结果重新进入原审核 |
| 质量和人工复核 | **D** | 通用异常检测可辅助，准入决定仍归原服务 |
| 任务、Worker、暂停恢复停止 | **D** | 不新增第二队列或运行权威 |
| 日历触发时间计算 | **C** | APScheduler 仅作算法候选，不接管时隙派发 |
| 来源授权与 Single Owner | **D** | 自主控制核心 |
| UsageLedger、UNKNOWN、发送围栏 | **D** | 唯一账本和原 Key 安全边界 |
| 目标提交、回执与跨库恢复 | **D** | 不交给第三方 ETL 自动提交 |
| 线索转客户 | **D** | 保留来源、复核、Sales 资格和关联审计 |

---

## 8. 业务治理兼容性

第三方项目不能持有正式数据库写入能力，也不能直接决定“已授权”“已入库”或“净新增”。

建议所有替代试验必须满足以下契约：

1. **外部组件只输出来源观察或匹配建议。**
2. 原 Worker 分配任务、Run、Operation，外部组件不能自行替换这些 ID。
3. 网络调用使用原 Usage ID；第三方统计只作为查询投影。
4. 框架自动重试默认关闭，UNKNOWN 只能查询原 Key。
5. 接收数据绑定来源、版本、文件/响应摘要及允许字段。
6. 企业匹配输出证据和置信度，原注册号规则、复核与误合并保护继续有效。
7. 原 BusinessIngress 独占正式目标提交，目标 receipt 与业务行保持原子性。
8. CSV 零网络路径继续保持 Usage 不适用，不能人为补造请求消费。
9. 管理、封存、Worker 执行和 Sales 分别审批。
10. Windows SID、DPAPI、挑战及真实 Owner 状态不交给外部采集平台管理。

当前 ACRA 路径已经可以追踪为：

`Owner CSV → ReceivedAcraProvider → commit_batch → BusinessIngress → 原本地 receipt → Worker 完成检查点`

该链路必须保留。[ReceivedAcraProvider](<../../../src/verdantrock_leads/worker/received_acra_provider.py>)、[恢复与提交实现](<../../../src/verdantrock_leads/worker/batch_commit.py>)

---

## 9. 实际开发和长期维护成本

### 9.1 当前可以量化的事实

与采集直接相关的源码目录规模如下，包含通用逻辑、业务规则及治理代码，不能全部计为可删除代码：

| 目录 | Python 文件 | 文本行数 |
|---|---:|---:|
| `multi_source` | 31 | 3,976 |
| `lead_collection` | 31 | 4,893 |
| `b2b_sources` | 28 | 3,913 |
| `search_planning` | 8 | 1,128 |
| `worker` | 28 | 4,139 |
| `management` | 18 | 3,815 |
| `enrichment` | 16 | 1,422 |

而几个看起来适合“替换”的现有组件实际很小：

- `OvertureSource`：34行。
- `OvertureAdapter` 所在文件：141行。
- `dedupe.py`：38行。
- `cleaning.py`：40行。
- `classifier.py`：98行。
- `scoring.py`：29行。
- HTML extractor：72行。

**用大型平台替换这些小文件，往往会增加适配、部署和权限工作。** 真正的收益主要来自今后不用继续扩张底层能力，而非立即删除大部分现有代码。

### 9.2 替代价值与适配工作

以下为规划估算，未经原型计时，不是工期承诺。

| 方案 | 适配工作量 | 数据库/API/UI影响 | 长期收益 |
|---|---|---|---|
| Arrow/DuckDB 本地读取组合 | 小至中：约1–2个中型任务 | 可保持原库、API和UI；增加文件→DTO适配 | 较高，减少复杂扫描和批处理代码 |
| Overture 官方 SDK | 小至中 | 离线接入可不迁移；网络围栏另算 | 中等，减少版本/格式适配；不会自动解决请求计量 |
| 继续 Pyosmium | 很小 | 无需架构变更 | 已经取得主要收益 |
| Scrapy 解析组件 | 中：约1个中型任务 | 保留 DTO/API，替换部分解析函数 | 中至高，降低网页结构维护成本 |
| Scrapy/Crawlee 完整网络执行 | 大：至少独立发送适配与故障验收 | 原 Worker 保留；不得直接使用第二队列 | 有条件，治理适配可能抵消部分收益 |
| Playwright 浏览器 | 中至大 | 增加浏览器进程、资源限制和出站控制 | 只对确需 JS 的网站有价值 |
| Splink 匹配建议 | 中：数据映射、阈值和复核接口 | 初期无需改变实体主键或正式表 | 中至高，但依赖真实标注与误合并评估 |
| OpenRefine | 小：文件交换和结果审核 | 独立服务，不连接正式库写入 | 对一次性数据整理收益高 |
| phonenumbers | 小 | 字段适配即可 | 高，避免维护国际号码规则 |
| dlt/ckanapi | 小至中，取决于具体来源 | 限制为读取及映射；关闭自动目标写入 | 具体来源确定后才有收益 |
| Prefect/Dagster/Crawlab 整体替换 | 很大 | 第二控制面、存储、身份、恢复映射 | 当前不划算 |
| 完整 Maps 抓取平台接管 | 很大 | API、队列、来源权利和历史映射均需重做 | 数据条款未满足，无法成立 |

### 9.3 能减少多少工作

**可以确认减少的是通用技术能力的未来研发范围，不能确认整个系统可节省一个可靠百分比。**

适合停止自主扩张的内容包括：

- 通用文件格式读取。
- 通用列式查询引擎。
- PBF 解码。
- HTML 选择器、解析与浏览器控制。
- 国际电话号码格式。
- 通用概率匹配算法。
- 独立人工清洗工具。

来源许可、行业质量、身份确认、预算、未知结果和业务提交仍然需要维护。没有基准项目和接管原型，不应承诺“减少70%开发量”或“几周完整替代”。

---

## 10. 许可证与未来旧模块清理清单

### 10.1 许可证结论

必须分别审查：

**代码许可证 → 工具依赖许可证 → 网站/API条款 → 数据使用权。**

本轮发现的重点：

- MIT/BSD/Apache 项目通常仍需保留版权、许可及 NOTICE。
- **Crawl4AI 当前 LICENSE 在 Apache 文本后附有额外署名要求**，不能只根据 GitHub 标签按标准 Apache 处理。[LICENSE](https://github.com/unclecode/crawl4ai/blob/main/LICENSE)
- Firecrawl 主体 AGPL，部分 SDK/UI 为 MIT；不能用 SDK 许可覆盖整个服务。[LICENSE](https://github.com/firecrawl/firecrawl/blob/main/LICENSE)
- osmium-tool 是 GPL，未来分发其二进制需履行相应义务；使用 Pyosmium 不等于必须把整个工具一起打包。
- python-stdnum 为 LGPL-2.1-or-later，分发及可替换性需要专项核对。
- Airbyte 根目录 ELv2 有使用限制，不能统一认定为 OSI 宽松开源；连接器逐个审核。[LICENSE](https://github.com/airbytehq/airbyte/blob/master/LICENSE)
- AllThePlaces 的代码 MIT 与发布数据 CC0 分开记录。
- Splink 存在 `igraph` GPL 依赖历史争议。本轮核对 **v5.0.0** 的实际 manifest，基础依赖为 DuckDB、PyArrow、sqlglot，`igraph` 为可选 extra。应按固定版本及所用 extra 审核，不能根据旧 Issue 直接判定当前基础安装必然包含它。[v5.0.0 manifest](https://github.com/moj-analytical-services/splink/blob/v5.0.0/pyproject.toml)

关键依赖链还包括浏览器及其第三方组件、Arrow 的内嵌库、Shapely/GEOS、科学计算库和模型数据。**本轮没有完成所有候选固定构建的传递依赖逐项许可终审。** 这属于进入分发或生产前的独立条件，不能标为已通过。

### 10.2 未来清理范围

以下仅为候选清理清单，**本轮未删除任何内容**。

| 拟替代部分 | 可能退役的运行代码 | 必须保留的内容 | 关联影响 |
|---|---|---|---|
| Overture 通用读取 | `providers.py` 中扫描实现、`multi_source/overture.py` 中提取胶水 | `adapt_overture` 业务映射、来源字段、许可和版本校验；受控 HTTP/证据职责 | `scanning.py`、多源 service、Provider 配置、相关 CLI 和测试逐调用点核对 |
| Parquet 低层操作 | `overture_controlled/parquet.py` 内可被标准库覆盖的部分 | 文件范围、摘要、批准资源及版本约束 | 不整体删除 `overture_controlled/` |
| HTML 通用解析 | `enrichment/extractor.py` 的通用解析实现 | `Page`/DTO、字段证据、联系人限制、身份和来源审核 | 保留 `enrichment/service.py`、`http.py` 安全职责及原 API |
| 电话格式规则 | `enrichment/contacts.py` 中可被库覆盖的格式判断 | 通用公司电话/个人号码区分、字段许可及证据 | 不删除联系人业务过滤 |
| 模糊候选生成 | `dedupe.py` 中相似度搜索部分 | 来源 ID、注册号、国家范围、确认/复核决定 | 保留 `companies`、`source_records`、关系和复核历史 |
| 通用数据清洗工具 | 未来为人工清洗另造的工具页面/脚本 | 正式复核入口、权利、审计 | OpenRefine 只做受控文件交换 |
| 时间触发算法 | `schedule.py` 中确被验证覆盖的计算片段 | occurrence_key、漏时隙政策、原 Worker tick、计划状态 | 原 task/run/command/events 不删 |
| 来源分页/映射 | 具体国家适配器内重复技术部分 | 数据集身份、字段权利、证据、预算和原传输绑定 | 只能逐来源替换，不能删除整个 `b2b_sources/` |

具体保护清单：

- **API**：保留 `/v1/leads`、`/v1/map/places`、`/v1/reviews`、`/v1/collection-control/*`、`/v1/worker/*`、原证据及回执查询。
- **前端/Rust**：以上组件替换原则上不要求删除 React 页面或固定 Rust 桥。
- **数据库**：`provider_usage`、`worker_*`、Management `objects/commands/audit`、`business_ingress_receipts/links`、ACRA observations、reviews 和 CRM links 均不能作为“旧模块垃圾”删除。
- **配置**：来源策略、字段许可、来源准入、分类、评分保留；只有已退役适配器的技术配置可清理。
- **依赖**：PyArrow、Shapely、RapidFuzz 等被多处使用，不能因为替换一个函数就删除；新增候选若最终不使用，应清理其专用依赖。
- **测试**：原安全、幂等、UNKNOWN、租约、准入与历史回读测试保留；实现专属测试在等价验收后才能调整。
- **历史证据**：保留原报告、失败记录、回执和数据库历史；清理运行代码不等于删除证据。

未来必须执行：

`隔离接管验收 → ID/字段/权限映射核对 → 历史证据完整性 → 切换唯一写入权威 → 关闭旧入口 → 静态及运行调用检查 → 删除失效运行代码和依赖 → 回归 → 清理确认`

---

## 11. 推荐实施顺序

本轮不启动以下任务。

| 顺序 | 建议任务 | 验收重点 |
|---|---|---|
| **OSS-01.2** | 地理数据离线读取替代原型：Arrow、DuckDB、Overture 官方工具对照 | 同一文件、同一范围输出一致；版本、来源字段和内存上限明确；无网络、无正式库写入 |
| **OSS-01.3** | 企业匹配与字段标准化评测：Splink、RapidFuzz、phonenumbers | 误合并率、候选召回、人工工作量；注册号冲突绝不自动合并 |
| **OSS-01.4** | 受控网页解析组件验证：Scrapy 优先 | 用已有获准离线页面对比解析；保留字段证据和联系人规则 |
| **OSS-01.5** | 官方登记来源按国接入设计 | SG 优先；MY/PH/TH 依据合法交付推进；US SEC 仅作补充 |
| **OSS-01.6** | 网络组件发送围栏兼容专项 | 所有出站、重试、重定向、缓存和 UNKNOWN 均能归属原账本 |
| **OSS-01.7** | 已批准替代模块接管与旧代码清理 | 单一写入权威、历史连续、无残留调用 |

OpenRefine 可作为独立辅助工具另行批准；Prefect、Dagster、Crawlab 暂不安排整体替换任务。

---

## 12. 最终决策与完成结论

**推荐方案：**

- 以 **Overture＋OSM＋各国合法官方登记**构成来源组合。
- 以 **PyArrow/DuckDB/Pyosmium**承担通用地理处理。
- 以 **Scrapy**作为后续网页解析及受控采集首选，Crawlee Python 作为备选。
- 以 **RapidFuzz＋Splink**辅助匹配，原业务规则和人工复核决定最终身份。
- 以 **phonenumbers**处理国际电话格式，OpenRefine 辅助离线整理。
- 继续使用原 **Management、Worker、UsageLedger、执行围栏、BusinessIngress 和 CRM 准入**。

**不建议采用：**

- Google Maps 网页抓取平台作为长期正式线索库基础。
- 当前 Omkar 文档仓库作为已交付完整开源产品。
- 已归档 Portia。
- 为替代现有 Worker 直接引入 Prefect、Dagster 或 Crawlab。
- 在没有固定版本、许可和安全审查时引入 Firecrawl/Crawl4AI 完整服务。

**仍需验证：**

1. 固定候选版本的完整依赖许可及安全扫描。
2. Windows 实际资源、构建及运行兼容性。
3. 合法样本上的读取一致性、企业匹配准确性。
4. 第三方网络工具能否完全纳入原发送围栏。
5. 各国实际字段、批量使用权、存储期限和商业费用。
6. 未来旧运行代码的逐调用点退役范围。

**OSS-01.1 的只读盘点和选型报告已完成。** 这不代表候选组件已通过集成验收，也不代表真实来源或生产授权完成。

本轮项目状态保持不变，未创建报告文件，未进入 OSS-01.2。


<!-- END ORIGINAL OSS-01.1 -->

