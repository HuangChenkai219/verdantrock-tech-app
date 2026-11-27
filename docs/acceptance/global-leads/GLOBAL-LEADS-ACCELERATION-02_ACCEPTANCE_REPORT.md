# GLOBAL-LEADS-ACCELERATION-02｜全球线索采集主链路接入验收

2026-11-20（Asia/Shanghai）。**专项结论 CONDITIONAL。** 网页补全的现有服务已将 OSS-01.4 接入有许可的页面处理路径，合成场景的提取、证据落库和人工复核通过。真实网页准确率 **NOT EVALUATED**。当前 Worker 路径缺少网页补全的获准传输接线，真实网页采集、正式入库和生产启用 **BLOCKED**。[机器验证](evidence/global_leads_acceleration_02/verification.json)

## 1. 当前业务链路

```mermaid
flowchart LR
    A[国家、区域、行业、来源用途] --> B[Country Source Router]
    B --> C[Worker 执行围栏和 UsageLedger]
    C --> D[Provider 与来源适配器]
    D --> E[Parser 与 SourceObservation]
    E --> F[登记身份或独立地点]
    F --> G[标准化、来源键防重、质量投影]
    G --> H[BusinessIngress 或来源独立存储]
    H --> I[LeadCollectionService]
    I --> J[线索 API 和地图投影]
    J --> K[桌面线索库和 PlaceMap]
    I --> L[跨来源建议和人工复核]
    L --> M[来源许可及销售确认后人工关联 CRM]
    F -. 有权限的既有企业 .-> N[EnrichmentService 与 SafeWebsiteClient]
    N --> O[旧解析和身份检查]
    O --> P[OSS-01.4 结构化声明及原字节证据]
    P --> Q[FieldEvidence 和现有复核队列]
```

| 环节 | 实际代码及证据范围 |
| --- | --- |
| 计划、运行、停启及调度 | `CountrySourceRouter` 按能力及权限规划。Worker 已有执行围栏、原请求键和预算控制、检查点、计划及运行命令；`worker/schedule.py` 已有每日时隙及补跑限制。真实多国定时运行本轮未评估。 [Router](../../../src/verdantrock_leads/lead_collection/router.py) · [Worker](../../../src/verdantrock_leads/worker/runtime.py) · [调度](../../../src/verdantrock_leads/worker/schedule.py) |
| 解析、身份与标准化 | ACRA 适配解析 UEN 和登记信息。OSM、Overture 保持地点粒度。既有导入防重及质量投影以来源键、许可、身份、字段完整性等为依据。登记地址、行业代码和地图坐标各保留原语义。 [ACRA Adapter](../../../src/verdantrock_leads/b2b_sources/acra/adapter.py) · [防重](../../../src/verdantrock_leads/dedupe.py) · [质量](../../../src/verdantrock_leads/quality.py) |
| 匹配与人工复核 | `LeadCollectionService.suggestions()` 仍提供旧建议。OSS-01.3 已接入 `/v1/experience/cross-source/{id}` 的多来源候选评分和排序，先投影可用字段，登记号冲突进入待审，保持 `automatic_merge=False`。历史 7,500 对合成基准中位数约 131 ms → 727 ms，主要成本是逐字段比对和解释构造。本轮保留旧导入评分和两种既有建议路径。候选池准备和解释对象构造仍是性能待核点。 [当前建议入口](../../../src/verdantrock_leads/api/experience_routes.py) · [候选评分](../../../src/verdantrock_leads/lead_collection/cross_source.py) · [OSS-01.3 历史验收](../oss/OSS-01.3-ENTITY-MATCHING-ACCEPTANCE_REPORT.md) |
| 持久化与查询 | 获准 ACRA 批次经过 Worker 和 BusinessIngress 绑定、作用域、保留权及回执检查。OSM ODbL 独立存储，Overture 通过逐来源投影。线索门面汇集记录，权限投影先于过滤和计数。坐标经 `/v1/map/places` 提供给桌面 `PlaceMap`，在现有页面按国家查询。 [BusinessIngress](../../../src/verdantrock_leads/lead_collection/business_ingress.py) · [来源门面](../../../src/verdantrock_leads/lead_collection/service.py) · [地图 API](../../../src/verdantrock_leads/api/app.py) · [地图界面](../../../desktop/src/api/SourceWorkspace.tsx) |
| 线索转客户 | 桌面已有预览、选择关联或建客户和单独确认入口。当前服务对来源、用途许可、行业、生产、销售批准和非合成状态核验，未证实候选保持待审。 [CRM 投影](../../../src/verdantrock_leads/lead_collection/service.py) · [桌面关联](../../../desktop/src/api/LeadCustomerPanel.tsx) |

## 2. 按国及来源核对

国家目录的项目状态为 `needs_configuration`。配置按不同层级负责规划、适配器、正式执行准入。历史 Provider 实现和可读取的本地样本分别保留，以下为仓库核对，真实网络均未运行。[国家目录](../../../config/global_catalog.yaml) · [规划配置](../../../config/lead_collection.yaml) · [适配器配置](../../../config/providers.yaml) · [禁用的正式准入模板](../../../config/source_admission.disabled.json)

| 国家 | 可复用的技术路径 | 真实接入状态 |
| --- | --- | --- |
| SG | ACRA 留存数据、CSV、Datastore、Filtered Download 实现。地图有 OSM 与 Overture 本地投影或样本。 | LRI-02 原来源与目标授权仍 **BLOCKED**。地图模板关闭。 [授权验收](../lead-collection/LRI-02_ACCEPTANCE_REPORT.md) |
| MY | 默认 OSM、Overture 适配器配置范围为 Kuala Lumpur。Google Places 有实现，配置关闭。CIDB 有待审来源条目。 | MY 地图正式准入关闭，本轮未获得真实入库证据。|
| ID、VN | 国家及地图候选进入配置，分别有 OSM 及登记研究项，Google 候选配置关闭。 | 实际运行、留存与准入 **BLOCKED**。|
| TH | OSM、DBD 和 Google 有来源条目。 | 来源条目关闭，登记接口生产接入未完成。|
| PH | 有国家目录项。 | 未发现该正式准入模板中的 PH 运行项。真实地图和登记源接入 **BLOCKED**。|
| CN | 高德、百度、登记及地图候选条目关闭。Router 对高德、百度和 Google 执行禁用分支。 | 生产可用性 **BLOCKED**。|
| US | 国家目录项及可复用的通用 Google Places、Overture 代码。 | 当前 Provider 配置未启用 US 范围，未发现 US 正式准入模板项。真实商业链路未评估。|

## 3. 本轮接入及数据边界

- `SafeWebsiteClient` 增加经同一 HTML 权限、响应大小、站点、robots 和限额路径取得原字节及申明字符集的入口。原 `page()` 继续返回旧 UTF-8 兼容文本。页面访问次数由原客户端计数。
- `EnrichmentService.run()` 在现有访问、保存许可及网站身份检查通过后，在其原提取步骤调用 OSS-01.4。每页保存状态和原字节 SHA256，成功匹配的结构化字段沿用原 `FieldEvidence.notes` 记录页编号、方法、提取位置、规则和组件版本。旧解析继续负责链接选择、身份判定、联系人及兼容提案。未知编码、不可解码和空结果按兼容路径处理，部分解析保留诊断。
- 新增待审声明限同一 JSON-LD 节点申报当前国家，且企业名称标准化后和现有名称一致。保留法律后缀。新增嵌套地址、工厂归属、联系方式和集团关系继续由各自证据与人工复核管理。JSON-LD 名称提案通过原 `EvidenceManager` 校验、去重和建立复核条目，已有证据指纹和旧记录保持原行为。字段 API 暂未输出 `notes`，原始定位可从已有证据记录追溯。
- OSS 复用使用仓库既有 `offline_html.py` 及 CPython 3.14.5 `html.parser.HTMLParser`，保留历史 OSS-01.4 的来源、规则、许可证和 CONDITIONAL。没有新增、升级依赖或复制上游文件。继续使用现有 RapidFuzz、PyArrow 和 Overture Reader。 [原 OSS-01.4 验收与来源](../oss/OSS-01.4-HTML-PARSER-ACCEPTANCE_REPORT.md) · [本轮 HTTP 接点](../../../src/verdantrock_leads/enrichment/http.py) · [本轮业务接点](../../../src/verdantrock_leads/enrichment/service.py) · [证据模型](../../../src/verdantrock_leads/enrichment/evidence.py)

## 4. 验证、质量及工作区保护

| 核验 | 证据 |
| --- | --- |
| 定向验证 | Windows Python 3.14.5，合成 `.test` 页面和临时 SQLite。两项集成测试先出现预期缺口。网页补全套件 59 项通过，扩展回归 78 项通过、1 项失败、3 项排除。扩展回归故障为 D7 的跨来源拒绝用例预期 `IngressError`，现有 DTO 更早返回 `batch_origin_mismatch`。以内存载入本轮开始前的两个业务源码，并核对 SHA256，复现同一故障。 [测试源码](../../../tests/test_enrichment_service.py) · [扩展回归](evidence/global_leads_acceleration_02/regression.xml) · [基线复现](evidence/global_leads_acceleration_02/preexisting-ingress.xml) |
| 数据质量对照 | 原入口和当前入口使用相同合成字节、同一 SQLite 保存点及网络拦截。记录结构化证据、已保留联系人、未知字段、解析状态及人审身份行数。真实准确率、覆盖率和真实漏合并率 **NOT EVALUATED**。 [对照结果](evidence/global_leads_acceleration_02/performance-and-quality.json) |
| 性能 | 5 类合成输入，首页 224–64,261 B。每轮 15 次完整补全调用，交替测量 5 轮，中位耗时由 1,333.561 ms 增至 1,545.726 ms（约 15.9%）。另测单轮 5 次调用，Python 分配峰值由 427,471 B 增至 439,843 B（约 2.9%）。保留兼容解析会增加一次有界解析。先前的 64 KB 可见正文尝试因既有行业文本标准化耗时而中止，正式量测的大页改用约 64 KB HTML 注释填充。长可见正文、进程 RSS 和真实页性能 **NOT EVALUATED**。 [基准脚本](evidence/global_leads_acceleration_02/benchmark.py) · [原始数值](evidence/global_leads_acceleration_02/performance-and-quality.json) |
| 数据库变更 | 新 Schema、迁移、正式库写入均为零。测试仅在进程内或独立临时 SQLite 写入既有 `enrichment_runs`、`field_evidence` 和 `review_items`，测试夹具预先登记站点许可。保护库及文件前后摘要详见机器记录。 |
| 网络及权限 | 合成传输仅返回固定页面和 robots 内容。由项目离线测试工具拦截外部 DNS、socket 和 Provider HTTP。实际官网、Provider、费用、正式入库和原生桌面均未运行。测试覆盖中的来源拒绝与旧执行边界继续有效。 |
| Git | `main`，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`，暂存区为空。工作区范围、预先修改和保护对象前后摘要见机器记录。 |

## 5. 交付及遗留问题

实际业务源码改动为 `enrichment/http.py` 和 `enrichment/service.py`，测试改动为 `tests/test_enrichment_service.py`。本次验收按负责人指定路径归档 `global-leads`，通过 catalog 登记真实路径，沿用现有生成和检查工具。覆盖登记关联 `ENRICH-EXTRACT`，保留原授权、桌面接线和真实验收等级。派生矩阵由现有工具生成。

| 待处理 | 状态 |
| --- | --- |
| 授权 HTML 页进入现有补全与待审证据 | **PASS（合成集成）** |
| 真实获准网页样本、真实精度和性能、Worker 的获准网页传输链路、生产执行 | 样本和执行 **BLOCKED**，真实准确率和性能 **NOT EVALUATED**。已有网站许可和源字段用途继续单独核验。 |
| OSS-01.3 跨来源评分成本与真实准确率 | 保留历史 **CONDITIONAL**。后续可单独量化分源候选预选和解释构造成本，在同样候选召回率下评估优化。|
| D7 跨来源拒绝用例 | 原测试期待的异常类型与当前 DTO 拒绝类型存在差异。基线和当前实现都拒绝该批次，保留失败证据及现有入库契约。 |
| 正式多国覆盖、真实入库、地图与 CRM 使用、周期采集 | 本轮 **NOT EVALUATED**，依赖每国有效来源授权和对应正式执行链。LRI-02 状态独立。 |

本轮结束，等待负责人验收。
