# LEAD-SOURCE-STRATEGY-01｜全球线索数据源质量审计与商业数据源选型

日期为 2026-12-08（北京时间）。**总体结论为 PARTIAL。** 国家与来源盘点、官方资料复核、选型、成本模型和未来对照方案已交付。供应商合同权利、目标产品实收字段、代表性行业覆盖和实际质量仍待验证。未获得同范围、同用途、带独立真值的可比获权样本，真实质量试验统一为 **NOT RUN**。现有批准状态及历史验收按原范围保留。

## 1. 执行摘要与技术裁决

- **新加坡先验证生产证据。** 已有 ACRA 的登记身份、有限 OSM/Overture 地点、BCA 历史登记和一例正式线索到 CRM 的历史链。优先申请一份可合法使用的 **SAC RMC 生产站点认证证据**，用现有证据、身份及入库流程判断真实搅拌站及运营主体。先评审允许字段、证书时效、用途、本机留存和退出条件。首个商业样本优先评估 Kompass EasyBusiness。
- **马来西亚第二。** 它有历史地点与 ID 证据，企业身份及预制工厂关系是主要瓶颈。用 CIDB 的 IMPACT/CCPM 与 RMC 认证核实工厂，以 SSM Package A 作为公司编号与营业地址对照。待获得许可后在一个获准范围做小批试验。
- **中国是重点路线中最大的授权和实厂证据缺口。** 当前高德、百度、登记入口及 Google 对应候选仍为零额度研究。先做企业级最小字段、境内处理、商业存储、导出和退出的合同评审。企查查用于身份，排污许可、行业认证与获权自有资料用于工艺证据。
- **沿用现有架构。** 保留 ACRA 原队列、OSM 分库、Overture 固定版本和范围、BCA 四字段、官网证据框架、既有双评分和审批。Google 仅在既有受限标识场景有价值，新扩展不走广域地图扫点。购买通用联系人库无法解决工厂、设备及实际生产缺口。

## 2. 仓库实际能力审计

起始本地 `main@64772ee6f950d9d46f2b5cfbc602ff75f06214af`，保留既有未提交登记及未跟踪文件。依项目总基线及 Accepted ADR 审阅国家目录、执行契约、数据治理、演进计划、验收索引、功能总台账、`features.json` 和交接，再按批准及业务日期比对 R20/R21、旧真实接入审计与离线 OSS 证据。运行状态以原时点证据说明，本轮没有启动服务或对正式 SQLite 执行查询。

| 控制层 | 实际实现与局限 |
| --- | --- |
| CountryProfile 与地图区域 | 当前通过 `search_planning.catalog.Country/Area/Catalog` 与 `config/global_catalog.yaml` 生成国家和地区规划。v5.0 的 14 国均有目录条目。只有 SG 65、MY 4、ID 2、VN 2 个区域记录，其余为 0 个目录区域。区域条目是规划数据。旧 `countries.yaml` 只有 MY。 [目录源码](../../../src/verdantrock_leads/search_planning/catalog.py) · [当前配置](../../../config/global_catalog.yaml) |
| ProviderManifest 和能力声明 | 现行边界由 `multi_source.config`、ProviderQuery、SourceRights、ProviderRecord、CAPABILITIES 和编译绑定共同提供。静态 Provider 旧配置只启用 MY/Kuala Lumpur 的 OSM、Overture，Google 有实现和历史回执但配置禁用。商业目录 9 项均为研究 disabled。零额度准入候选表共 24 项，`runtime_enabled=false`。原 SG 专用 Worker 或历史签发的真实范围独立。 [Provider 协议](../../../src/verdantrock_leads/lead_collection/provider_protocol.py) · [编译边界](../../../src/verdantrock_leads/management/compilation.py) · [禁用表](../../../config/source_admission.disabled.json) |
| Router、Worker 与计划 | `CountrySourceRouter` 具有目的、范围、层级优先规则及冻结计划，切分 SG map-first / registry-first 路径。当前狭窄 `sg_west_tile8` 配置为 ACRA existing records 和 OSM offline preparation。SG Overture 及 BCA 真实样本另由专用受控路径。所有新执行都依权限及预算。 [Router](../../../src/verdantrock_leads/lead_collection/router.py) · [现行路由配置](../../../config/lead_collection.yaml) · [UsageLedger 控制](../../../src/verdantrock_leads/worker/usage_governance.py) |
| 权利、字段与接入 | `EnterpriseDTO`、`FieldFact`、`RightsGrant`、来源投影和 `BusinessIngress` 保护标识、字段、目的、留存和审计。商业适配器仅有合成样例，未发现已签约的全球商业客户端。 [权利模型](../../../src/verdantrock_leads/b2b_sources/models.py) · [离线商业样例](../../../src/verdantrock_leads/b2b_sources/adapter.py) · [BusinessIngress](../../../src/verdantrock_leads/lead_collection/business_ingress.py) |
| Provider Quality Profile | `provider-quality-profile.v1` 可描述最多 100 条已有获权、非代表性的本地投影。ACRA 与许可范围内的 Overture 有可读字段路径。OSM 与 Google 无同等可读投影。代码无独立总体分母、合法增量对照、实际账单或来源总体可靠性。商业目录六项调研分和企业双评分分属于不同层。 [质量档案](../../../src/verdantrock_leads/api/quality_profiles.py) · [商业目录](../../../src/verdantrock_leads/b2b_sources/catalog.py) |
| 发现、官网与联系渠道 | 通用发现入口读取既有官网或人工提供网址，具提取、格式/域名检查、EvidenceManager、保留和撤权。自有官网历史技术复测有 10 条字段指纹。第三方企业官网访问、许可及合法触达未验。 [发现](../../../src/verdantrock_leads/enrichment/discovery.py) · [联系方式](../../../src/verdantrock_leads/enrichment/contacts.py) · [证据管理](../../../src/verdantrock_leads/enrichment/evidence.py) |
| 身份、去重、双评分与 CRM | 既有稳定来源 ID、国家/登记机关隔离、保守同名/同址规则、证据关联及 Owner 复核。正式线索与 CRM 目的地独立。R20 确认一条历史正式线索、一次 CRM 转换及一条现行双评分快照。现有双评分、八项评价明细、阈值和历史均未改。 [跨来源身份](../../../src/verdantrock_leads/lead_collection/cross_source.py) · [去重](../../../src/verdantrock_leads/dedupe.py) · [融合评分](../../../src/verdantrock_leads/lead_collection/fusion_scoring.py) · [正式线索](../../../src/verdantrock_leads/lead_collection/formal_leads.py) |

本机项目 venv 的发行元数据可读 PyArrow 23.0.1、osmium 4.3.1 和 RapidFuzz 3.14.6，未发现 DuckDB 或 Trafilatura 已安装至项目 venv。DuckDB 2.0.1 仅有原 P0-03 选定 Parquet 路径的隔离证据，Trafilatura 原生依赖风险仍受阻。代码或包出现、适配器禁用、受控离线和真实验证分别记录。 [P0-02](../oss/OSS-P0-02_ACCEPTANCE_REPORT.md) · [P0-03](../oss/OSS-P0-03_ACCEPTANCE_REPORT.md)

### 2.1 已有真实来源能证明的内容

| 来源与证据时点 | 已验证结果 | 业务局限和后续动作 |
| --- | --- | --- |
| SG ACRA R21 | 27 个分片目录对账。8 个回执覆盖 141,255 个扫描行、4,195 个去重 UEN 隔离候选，11 个待领取，8 个异常保留。 | 登记主体、存续、SSIC及候选证据。当前没有据此推断全国或三类行业覆盖，也没有得到 4,195 条合格线索。原分片权利、原账本及四条闭合未解 UNKNOWN 均保留。 [R21](../oss/OSS-01.5.6-LIVE-R21_ACCEPTANCE_REPORT.md) |
| SG Overture R19/R20 | 同一获准范围 10/10 行组、203 次结算，原地图读取中 5 个 Overture 地点。 | 采集单位是地点，保留同资产来源及字段许可。在授证之后按版本优先窄范围本地 GeoParquet，停留在地图与证据候选阶段。 [R19](../oss/OSS-01.5.6-LIVE_ACCEPTANCE_REPORT.md) · [R20](../oss/OSS-01.5.6-LIVE-R20_ACCEPTANCE_REPORT.md) |
| SG OSM R19/R20 | 3 个可读地点。原一例 OSM 场所与 ACRA 主体复核后走正式线索及 CRM。 | 分库及 ODbL 许可继续适用。未经项目用途授权的原始地点字段不进入 CRM 或导出。固定边界 PBF 优先于继续扩张公共 Overpass 扫描。 [R20](../oss/OSS-01.5.6-LIVE-R20_ACCEPTANCE_REPORT.md) |
| SG BCA | 定向一主体两条历史登记观察，四字段。原开放数据截至 2026-01-12，描述符标识和当前资质未独立确认，无该来源新增正式线索。 | 保留已验收四字段，补齐现场及当前认证证据。历史文件、实时目录、证书各自许可。 [新加坡路线验收](LEAD-ACCELERATION-01_ACCEPTANCE_REPORT.md) · [R20 权利](../oss/OSS-01.5.6-LIVE-R20_ACCEPTANCE_REPORT.md) |
| MY 旧运行 | 旧 OSM 27 要素、旧 Overture 5 条历史记录和 Google 累计 38 个历史 ID，按原单位、阶段单列。 | 旧地图或标识的观察不证明现时 Worker 授权、正式主体关联、转 CRM 或有效工业覆盖。 [旧接入审计](LEAD-REAL-INGRESS-AUDIT-01_ACCEPTANCE_REPORT.md) |
| 自有网站与第三方 | 自有域名先 3 次失败，批准后复测 3 次，保存 10 个字段指纹。 | 第三方获权实采、公共渠道可达性和代表性样本均未验。本轮未访问企业站点。 [现行交接](../../HANDOVER.md) |

R21 原授权运行现场、余额及槽位数据只引用报告的历史观察。没有校验新回执，也没有将静态研究禁用表用于判定已批准历史权利失效。**暂无有证据可认定在代表性样本上能持续产生合格线索的 Provider 或国家。** [代码证据、原始状态分层与历史计数](evidence/lead_source_strategy_01/quality_baseline.json)

## 3. 国家优先级与组合

评级依据为当前工程/授权成熟度、和三类行业的证据可得性、区域利用价值及取得对照样本的可行性。市场规模和供应商工业覆盖未实测。Tier 表示研究与试验安排。完整表覆盖 14 个配置国家、既有 GB 候选和 JP/IN 下一批研究，共 17 国，逐国记录来源、权利、历史验证和质量档案。 [国家与地区矩阵](evidence/lead_source_strategy_01/country_source_matrix.csv)

| Tier | 国家 | 推荐组合与主要缺口 |
| --- | --- | --- |
| 1 | SG | ACRA UEN + 获准 OSM/Overture 地点 + SAC RMC、SCI PAS/BCA 生产证据。公共 GeBIZ 仅补活动，官网和采购联系方式独立审权。 |
| 1 | MY | 旧地图作为有限基线，获准 Johor 地点与 CIDB IBS/CCPM 工厂线索 + SSM Package A 身份；对照 Kompass 或 Handshakes。 |
| 2 | CN | 高德/百度合规地点＋QCC/TYC 适用企业身份＋获权排污许可/环评、工业协会和官网证据。受合同、坐标参考系统和数据境内处理要求约束。 |
| 2 | ID、VN、TH、PH | 分别以 AHU、国家登记门户、DBD、SEC 公司查询作为身份产品候选，配获权 OSM/Overture 地点。Bekasi、Da Nang、Chon Buri 是规划或禁用范围。菲律宾无本地连接器。权限和工厂真值先审。 [AHU](<https://ahu.go.id/profil-pt>) · [越南登记](<https://dangkykinhdoanh.gov.vn/en/Pages/QA.aspx>) · [DBD 手册](<https://www.dbd.go.th/storage/manual/328ae223-5d4f-4b33-8b66-05b0e5265008.pdf#page=41>) · [SEC API 产品](<https://portal.sec.gov.ph/home/>) |
| 2 | FR、GB | 法国 Sirene 的 SIREN/SIRET 有利于建立法人—机构样本，CERIB 补生产。英国用 Companies House 月度 CSV/REST 验证主体，再独立核厂；GB 当前仅 B2B 研究。SIRET、登记地址和活动代码仍需有效生产证据。 [Sirene 数据产品](<https://www.insee.fr/fr/information/3591226>) · [扩散状态](<https://www.insee.fr/fr/information/6790269?question=copie-qu-est-ce-que-le-statut-de-diffusion-d-une-entreprise>) · [CERIB 工厂认证规则](<https://www.cerib.com/wp-content/uploads/2026/07/Partie-2-Referentiel-NF-Elements-de-structure-lineaires-en-beton-arme-et-precontraint_rev6.pdf#page=28>) · [Companies House 数据产品](<https://www.gov.uk/guidance/companies-house-data-products>) |
| 3 | US、CA、AU、AE、DE、IT | US 州登记需按州调研，EDGAR 仅申报者，NRMCA 补厂证，Thomasnet 补供应商。CA 分联邦和省，AU 先核 ABN，AE 按酋长国/自由区，DE/IT 分别核登记和 Telemaco。无本国已实现链。 [EDGAR](<https://www.sec.gov/search-filings/edgar-application-programming-interfaces>) · [NRMCA 厂证](<https://www.nrmca.org/certifications/plant-and-truck-certification-program/>) · [加拿大联邦数据](<https://ised-isde.canada.ca/site/corporations-canada/en/data-services>) · [ABN 批量产品](<https://abr.business.gov.au/Tools/BulkExtract>) · [AE NER](<https://u.ae/en/information-and-services/business/important-digital-services/national-economic-register>) · [德国登记](<https://www.unternehmensregister.de/en/howto/costs>) · [Telemaco](<https://www.registroimprese.it/it/telemaco>) |
| 3 | JP、IN（新增研究） | 日本 NTA 法人番号、印度 MCA CIN 数据仅为身份核验候选；区域商业价值与工业生产样本仍未知。 [日本法人番号](<https://www.houjin-bangou.nta.go.jp/en/setsumei/>) · [印度 Company Master Data](<https://data.gov.in/catalog/company-master-data>) |

## 4. 三类客户的发现与核实

| 客户画像及产品适配 | 发现信号及来源 | 合格证据与排除项 |
| --- | --- | --- |
| 商品混凝土生产商。超级粉煤灰、超级掺合料 | SG SAC CT05/CT06、BCA SY01B 和有权地点。MY CIDB CIS21、CCPM 与获权行业样本。Kompass 活动/细分产品可引入增量候选。 | 独立证实运营主体、登记号、实际搅拌站地址、状态和产品。逐址核验站点数。生产规模、厂点数、官网、企业总机和通用邮箱均保留证据日期，采购和技术联系方式按合法来源。经销商、预制承包商和搅拌设备销售公司独立标注。 [RMC 认证规范](<https://www.sac-accreditation.gov.sg/resources/sac-documents/certification-body-accreditation/>) · [CIDB CIS21](<https://www.cidb.gov.my/eng/construction-industry-standard-cis/>) |
| 矿粉与掺合料粉磨。超级掺合料、超级粉煤灰 | 使用 Slag Grinding Plant、GGBS Manufacturer、Vertical Roller Mill、Ball Mill、SCM、Blending Plant 等词，对照本地语。 CN 有权环评/排污许可及专业协会、公司官网与合法业务资料，MY/SG 对照工业名录和已核运营址。 | 现场有效生产资料、产线/设备型号或工艺文本需明确运营方、厂址、观察时点和来源权。区分设备商、矿粉贸易、代加工与水泥厂的自有运营工艺。产能、利用率、采购量与意愿保持 UNKNOWN，除非有独立证据。 [排污许可规则](<https://www.mee.gov.cn/xxgk2018/xxgk/xxgk02/202404/t20240408_1070139.html>) · [Kompass EasyBusiness](<https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/>) |
| PHC/PC 管桩、预应力与预制制品。管桩免压蒸掺合料、低热矿粉，按工艺考察其他两项 | 新加坡 SCI PAS、BCA CR10A/CR10B、MY CIDB IMPACT/CCPM、FR CERIB；CN 合法协会与环境材料。叠加注册与企业自述证据。 | 工厂、实际经营方及地址、产品确属 PHC/PC 需核。压蒸、蒸养、免压蒸及规模等分别按有效工艺证据确认；普通预制贸易、施工分包和真实桩厂分开。 [SCI PAS](<https://scinst.org.sg/precaster-accreditation-scheme/>) · [BCA CR 工种要求](<https://www1.bca.gov.sg/docs/default-source/docs-corp-procurement/registration_cr.pdf#page=1>) · [CIDB IMPACT](<https://www.cidb.gov.my/eng/ibs/>) |

共同证据链依次记录登记行业、实际经营、实际生产、工厂/设备、产品可能适配及采购需求和意愿。供应商行业代码、地址、营销评级以及产品关键词只能帮助选择核实对象。现有评分、业务事实及去向授权保持独立。

## 5. 官方、开放与商业产品复核

已公开文档证明产品表列能力，未证明供应商能按具体合同交付同样字段或提供代表性行业覆盖。公网研究仅浏览官方元数据、产品、定价、政策和法规说明。搜索摘要偶尔命中公开目录页，未作企业名单保存、处理或质量证据。所有来源标题、原 URL、查阅日和证据类型均见 [官方来源登记](evidence/lead_source_strategy_01/research_sources.json)。产品字段、交付、适用地、现有实现及未知分别记录在 [55 个产品与来源矩阵](evidence/lead_source_strategy_01/provider_candidate_matrix.csv)。

### 5.1 本地优先研究

- **新加坡。** ACRA 月度开放档案可配 UEN 核验。Bizfile S$5.50 是单件 Business Profile。Marketplace EIQ、FIQ、TVQ 是独立产品，评估时核查数据与自动充值的配额条件。BCA 开放历史字段与实时目录分开。SAC RMC 强于一般目录的现场指示力依赖产点证书和适用日期。SCI PAS 可能涵盖境外制造场所。GeBIZ 只证明公开采购活动，招标或授标供应方仍可能是贸易商。旧路线所引 collections/462 当前实际为财政预算，请使用 GeBIZ 2026 的正确元数据。 [ACRA 开放档案](<https://data.gov.sg/collections/2/view>) · [Bizfile 价及单件规格](<https://www.acra.gov.sg/resources/guides-forms/buying-a-business-profile/>) · [EIQ Marketplace](<https://www.acra.gov.sg/resources/eservice-tools-portals/api-marketplace/>) · [BCA 历史数据说明](<https://data.gov.sg/datasets/d_dcda79be4aded5f9e769b8e23ff69b47/view>) · [2026 GeBIZ 元数据](<https://data.gov.sg/collections/460/datasets/d_acde1106003906a75c3fa052592f2fcb/view>) · [旧链接当前标题](<https://data.gov.sg/collections/462/view>)
- **马来西亚。** SSM Package A 官方明确基本公司、登记/营业地址和 business code 按条件批量交付 Excel，身份标识、范围和衍生用途需按渠道确认。公司报告、监测、批量 A 至 D 各自计费、字段和许可独立。CIDB 的 IBS IMPACT 和 CCPM 可以产生较强的产品与工厂核验线索，前提是产品、厂址、制造/进口角色及有效期匹配。公开旧 IBS PDF 和会员分类受日期/覆盖限制。未核实另有更全、已合法可用的全国工业厂数据产品。 [SSM Company Listing Package A](<https://www.ssm.com.my/Pages/Product/Company-Information.aspx>) · [SSM 信息产品全表](<https://www.ssm.com.my/Pages/Product/Company-Information.aspx>) · [CIDB IBS](<https://www.cidb.gov.my/eng/ibs/>) · [CCPM 方案](<https://ccpm.cidb.gov.my/>)
- **中国。** 高德、百度均提供地点检索，企业商业许可、配额、数据出口及允许目的分层核查；当前 CN 的高德/百度及登记候选禁用。企查查拟评估 410/735 企业级 API，经营范围和分支数据公开可核；行业批量下载、稳定字段历史、工厂数据和本地 CRM 存续权均需合同。天眼查的公开协议说明有不同服务形态，API 入口公开内容未完整取得，不能认可网站会员作为批量权。优先当地合法产品和生产证据，严禁从公示系统抓名单绕过验证。 [高德地点规格](<https://lbs.amap.com/api/web-service/guide/searchs>) · [高德条款](<https://lbs.amap.com/pages/terms>) · [百度 Place 文档](<https://lbsyun.baidu.com/docs/webapi?title=placev3%2Fguide%2Fwebservice-placeapiV3%2FinterfaceDocumentV2>) · [百度商用条款](<https://lbsyun.baidu.com/docs/pcsa?title=law%2Fopen%2Flaw>) · [企查查官方 API](<https://openapi.qcc.com/>) · [天眼查协议](<https://static.tianyancha.com/webview/useragreement_v1.html>) · [公示系统管理文件](<https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/xyjgs/art/2023/art_348c836206aa45a4b9a9b128fdc9db3b.html>)

### 5.2 全球产品的角色

| 类别 | 可评估能力 | 关键边界 |
| --- | --- | --- |
| Overture / OSM / FSQ OS Places | 固定版 GeoParquet、本地 PBF 和 OS Places 解码可补地点。OS Places 公开 Apache-2.0/NOTICE，现行交付文档转 Portal/Iceberg。 | OSM 仍执行 ODbL 及衍生数据库规则。Overture 按具体上游归属，和 FSQ OS/商业地点可能同源，不能算独立证据。 [Overture 许可](<https://docs.overturemaps.org/attribution/>) · [OSM 许可](<https://www.openstreetmap.org/copyright>) · [FSQ OS NOTICE](<https://opensource.foursquare.com/places-notice-txt/>) · [FSQ 交付说明](<https://docs.foursquare.com/data-products/docs/access-fsq-os-places>) |
| Google / HERE / TomTom / Mapbox / Foursquare 付费产品 | Google Places New 可查询 ID。HERE GS、TomTom Orbis Discover/Details、Mapbox Search Box、Foursquare Places API/Flat File 适合特定有限地图用途。 | Google 项目侧继续 ID＋安全统计，禁止 POI 内容建库、CRM、批量导出及受限混合。HERE 按合同地域和缓存限制。Mapbox Search Box 临时使用与 Permanent Geocoding 分开。Foursquare API 与企业 Flat File 及开放版数据许可独立。 [Google Places 政策](<https://developers.google.com/maps/documentation/places/web-service/policies>) · [HERE 平台条款](<https://legal.here.com/us-en/terms/here-platform-terms>) · [TomTom Orbis 产品](<https://docs.tomtom.com/tomtom-orbis-maps/documentation/tomtom-orbis-maps-apis>) · [Mapbox Search Box](<https://docs.mapbox.com/api/search/search-box/>) · [Foursquare 企业交付](<https://docs.foursquare.com/data-products/docs/places-delivery-overview>) |
| 企业登记与集团 | GLEIF LEI 及关系文件补全球集团键，OpenCorporates enterprise REST 划分辖区 ID，D&B Direct+、Creditsafe Connect 提供按合同的企业搜索、关系与监测。 | LEI、D-U-N-S、供应商内部 ID 各自来源保留。LEI 不能推全国私营厂覆盖。OpenCorporates 开放模式有归属及分享条件，内部私库审企业合同。当地公司注册号、字段时效与站点覆盖要按地区核验。 [GLEIF Golden Copy](<https://www.gleif.org/media/pages/lei-data/gleif-golden-copy/15bf17f4f6-1794319000/2026-11-03_gleif-golden-copy-and-delta-files_v2.3_final.pdf#page=13>) · [LEI 数据条款](<https://www.gleif.org/en/meta/lei-data-terms-of-use/>) · [OpenCorporates API](<https://api.opencorporates.com/documentation/API-Reference>) · [企业 API 条款](<https://opencorporates.com/legal-information/enterprise-api-terms-of-service/>) · [D&B 字段字典](<https://directplus.documentation.dnb.com/>) · [Creditsafe Connect](<https://doc.creditsafe.com/connect-apis-catalog/product-catalog/connect-api-full/connectapi>) |
| 工业供应商目录 | Kompass 以产品、活动、规模和可订阅导出优先试验。IndustryStock、Thomasnet、Europages、GlobalSpec 各能提供工业或工程产品线索。 | UI 检索不授予采集权。Thomasnet 侧重北美。行业名录混有设备商和分销商，GlobalSpec 适合术语/供应端核验，未提供目标企业经营工厂真值。 [Kompass 产品/交付 FAQ](<https://www.solutions.kompass.com/faqs/>) · [IndustryStock 产品](<https://contentstock.industrystock.com/en>) · [Thomasnet Supplier Discovery](<https://www.thomasnet.com/procurement/>) · [Europages](<https://www.visable.com/en_uk/b2b-marketplaces/europages>) · [GlobalSpec Help](<https://www.globalspec.com/Help>) |
| 联系方式与资料补齐 | Hoovers、Experian OnTarget、Apollo、ZoomInfo、Cognism 提供企业或联系信息、细分或导出。 | OnTarget 与 SG ACRA 有重叠。后面三项主要面向外联和联系人，对现场及设备的作用未知。本阶段暂不采用为工业采集主源，亦不使用个人手机或邮件探测。 [Hoovers 使用指南](<https://www.dnb.com/content/dam/english/dnb-solutions/DNB_Hoovers_User_Guide.pdf#page=21>) · [Experian OnTarget](<https://www.experian.com.sg/credit-information-services/business-information/lead-generation/>) · [Apollo API credits](<https://docs.apollo.io/docs/api-pricing?trk=article-ssr-frontend-pulse_little-text-block>) · [ZoomInfo 价目](<https://www.zoominfo.com/pricing>) · [Cognism 套餐](<https://www.cognism.com/pricing>) |

## 6. 优先商业产品及准入优先级

| 顺序 | 具体产品与首选范围 | 技术可行性 | 最可能的业务贡献 | 权利及价格现状 |
| --- | --- | --- | --- | --- |
| 1 | **Kompass EasyBusiness 企业级工业 CSV**，SG 商品混凝土，随后 MY 预制/粉磨 | 官网支持筛选与 CSV/XLS/credits，先用固定文件，API 为独立评审 | 五项中最值得先验证真实工业企业增量，预计能减少粗行业筛选。厂/设备与当地编号完整度仍须测试 | 公开称内部查阅，落地持久化、多员工导出与本机 CRM 需订单列明。QUOTE_REQUIRED。 [产品与导出](<https://www.solutions.kompass.com/faqs/>) · [服务条款](<https://www.solutions.kompass.com/terms-of-use/>) |
| 2 | **Handshakes DATAMART**，SG 预制企业主体和集团，MY 备选 | 官方自助筛选、CSV，另有企业 Bulk/Custom API。历史资料提 30 日可下载 | 提高已发现企业的注册与集团核验，补公开投影字段，预期主要改善真实性 | 下载窗口与合同留存分别判断。QUOTE_REQUIRED。 [DATAMART](<https://www.handshakes.ai/products-overview/datamart/>) · [产品事实表](<https://www.handshakes.ai/wp-content/uploads/2023/04/Handshakes-Datamart-Factsheet-Aug2024.pdf>) · [Bulk/API](<https://www.handshakes.ai/products-overview/api/>) |
| 3 | **SSM Company Listing Package A**，MY Johor 预制/管桩 | 官方可按条件批量提供 Excel，获权后固定字段投影 | 解决已发现工厂与合法企业编号/经营分类的重复确认，可与 CIDB 互补 | MYR 20 处理＋3/公司公开，渠道费税及 CRM、导出权待核。 [Package A 及价目](<https://www.ssm.com.my/Pages/Product/Company-Information.aspx>) |
| 4 | **企查查 410/735**，CN 粉磨业合规试点 | 官方接口已列出；本项目尚无 Connector。先只审可授权的本机固定样本 | 提高统一社会信用代码及经营主体的核验率；设备证据取独立资料 | 书面核对字段、许可、存储、缓存、导出、境内处理、最低量及退出。QUOTE_REQUIRED。 [字段及接口目录](<https://openapi.qcc.com/>) · [开放平台购买说明](<https://openapi.qcc.com/services/pre/guide>) |
| 5 | **D&B Direct+ Identity Resolution / Corporate Linkage**，FR/GB 或 SG 身份困难样本 | 官方 REST/数据块及监控模式。国家、匹配和版块预算按签约范围 | 在跨国、同名多主体或厂属多分支时，可能改善误匹配；非设备库，与 Handshakes 有作用重叠 | 本地 ID、集团追溯、跨境与 CRM 合同未得。QUOTE_REQUIRED。 [Direct+字典](<https://directplus.documentation.dnb.com/>) · [API 与配额](<https://www.dnb.com/content/dam/english/dnb-solutions/DNB_Using_DirectPlus_APIs.pdf#page=1>) |

A 为上表五项及获权 SAC RMC。B 为 CIDB、SCI、GeBIZ、Creditsafe、OpenCorporates、FSQ、替代中国地图或登记及其他国家身份工具。C 为依赖联系名单或地图来当核心工业生产来源的 Apollo/ZoomInfo/Cognism、Mapbox Search Box 或 GlobalSpec 路线。D 为已获权和本地已有价值的 ACRA、BCA、OSM、Overture、现行官网证据处理及受限 Google ID 功能。商业候选中 Kompass 最可能直接带来合格企业增量。SSM 和企查查以提高已发现企业的真实性为主，可能通过减少假企业和错链增加合格留存。所有这些均为待验证假设。

## 7. 质量框架与证据

沿用 [现有数据治理 §4.1](../../architecture/DATA_GOVERNANCE.md#41-多来源质量评价的证据与使用权限) 及 [Provider 契约](../../architecture/CONTRACTS.md)。**采集记录**按源观察计数。**有效企业**以独立证据确认真实存在的唯一企业计数。**合格线索**需有效企业、目标画像、足够可信信息、实际跟进价值与适用权利，以法人与指定业务用途去重。集团、法人、分支、场所和 CRM 账户分别保留 ID 与证据。研究质量结果和业务双评分使用不同报告，后者沿原配置。

| 指标 | 统一计算口径 |
| --- | --- |
| 覆盖 | 获权独立参考总体中的命中有效主体 / 该范围总主体。无完整参考时只报告确认值和净新增，不推国家召回率。 |
| 真实性 | 同一时间窗口经独立证据确认的主体 / 拟认定为企业的唯一样本。单列已裁决分母、未知和冲突。 |
| 客户匹配 | 已确认生产及适配的企业 / 完成对应 ICP 核验的有效企业，分三行业及制造/贸易/设备商。 |
| 联系有效率 | 有权复核且确属该主体的现时渠道 / 可评价的该渠道，分别报告官网、公司电话、通邮、合法业务岗位。格式校验不计可达。 |
| 完整度 | 十类业务字段逐字段统计获权可追溯值 / 该字段获权且适用行，缺失、未请求、无权、未知分开。 |
| 时效 | 发布、业务变化、观察及渠道核验日期分开，报告观察龄分布及有证据的过期率。 |
| 重复及误匹配 | 同源重复 / 原始可比行，跨源重复 / 获准比较的实体，错误关联或合并 / 独立裁决的关联。跨源权限不足为 NOT_EVALUATED。 |

记录国家、地域、行业、Provider/Product ID、来源版次、样本范围/时间/数量/抽样、实体粒度、独立真值和许可版本、方法、分母及误差。只在相同用途及字段可比时做对照。供应商准确率、市场覆盖宣传和 GitHub 性能作为初筛资料。所有实际比较值为空并标 `NOT RUN`，历史数值保留原证据。 [完整质量口径和证明范围](evidence/lead_source_strategy_01/quality_baseline.json)

## 8. 费用、商业使用权与三种预算情景

查阅日期 2026-12-08。已确认的是公开价或起价，正式金额需确定地域、币种、计费档、合同期、最低用量、席位、超额、导出或更新、税费、续约与到期清理等。未取得可比数字统一标记 `QUOTE_REQUIRED`。公开提供免费档不自动增加公司配额。 [逐 SKU 定价矩阵](evidence/lead_source_strategy_01/commercial_pricing_matrix.csv)

| 已核公开价格 | 单位、范围及限制 |
| --- | --- |
| ACRA Bizfile S$5.50 | 单份 Business Profile，错购不退。Marketplace EIQ 独立，已公示订阅管理但未取得本方案的明确套餐金额。 [Bizfile 单件价](<https://www.acra.gov.sg/resources/guides-forms/buying-a-business-profile/>) · [Marketplace](<https://www.acra.gov.sg/resources/eservice-tools-portals/api-marketplace/>) |
| SSM Package A MYR 20 + MYR 3/公司 | 处理费对应一次购买中 24 小时五次搜索。服务费及服务费税费另列。 [官方 Company Listing 费表](<https://www.ssm.com.my/Pages/Product/Company-Information.aspx>) |
| Google Places New | IDs-only 两 SKU 公示免费。Text Search Pro USD 32/千次与 Details Pro USD 17/千次，均为各 SKU 公示月免费 5,000 后至首档量阶。公司继续受原额度/字段策略。 [Google 定价](<https://developers.google.com/maps/billing-and-pricing/pricing>) |
| Foursquare Places / Mapbox | Foursquare Pro 501–100,000 档 USD 15/千次，0–500 公示免费，Premium 首档 USD 18.75/千次。Mapbox Search Box 预览价为每千会话 USD 3（501–100,000），按请求首超额档 USD 1/千，免费档各异。 [Foursquare 官方价](<https://foursquare.com/pricing/>) · [Mapbox 官方价](<https://www.mapbox.com/pricing>) |
| ZoomInfo Teams、TomTom Orbis、其他销售工具 | ZoomInfo 美国官网 Teams 起价 USD 3,000/年，本任务所需产品准确价仍待确认。TomTom Discover 公示 5,000/月档，超出报价及合同权未核。Apollo、Cognism 公开套餐和 credits 文档存在，本轮未取得可用、稳定且可比的涉华采购价。 [Teams 起价](<https://www.zoominfo.com/pricing>) · [Orbis 定价](<https://docs.tomtom.com/pricing>) · [Apollo 价页](<https://www.apollo.io/pricing>) · [Cognism 价页](<https://www.cognism.com/pricing>) |

期间可归属总成本包含订阅摊销、API 及获准重试、记录/Credits、批量文件、导出、更新、软件接入维护、清洗去重、人工核验、设备/存储/流量、税费汇率及最低合同承诺。避免重复计入已含在订阅的项目。分别用总成本除以采集记录、有效企业、合格线索和**净新增、合规可用的合格线索**。增量成本需与同范围 A 对照，仅当净新增差值为正才计算。零或未知分母为不可计算。账单、公开价和内部人时按证据类型分别记录。

| 示例月情景 | 已知产品小计（原币种） | 变量与依据 |
| --- | --- | --- |
| 经济型 · SG | **SGD 55**（10 份 Bizfile） | ACRA 及获权开放地图/证据的许可费按已知计，假设无付费地图 API。人时 12–24 小时加本机分摊。 |
| 均衡型 · SG/MY | **SGD 110 ＋ MYR 170**（20 份 Bizfile ＋ SSM 处理 20＋50×3） | 另有 SSM 服务费和税、Kompass 报价、人时 30–60 小时和本机分摊。先文件，不假设付费地图流量。 |
| 高质量优先型 · SG/MY/CN | **SGD 165 ＋ MYR 470**（30 份 Bizfile ＋ SSM 处理 20＋150×3） | 另有渠道费税、证明有效的 Kompass、企查查及仅一种经证明必要的集团补充报价，人时 60–100 小时和本机分摊。 |

以上是规划示例，公开价只用于对应 SKU，未设置预算上限。人工成本用实际内部费率乘人时；未知订阅价、汇率、税费、服务器费用保留变量。完整预算不能在未报价时写成总金额。没有实际净新增合格线索分母，本轮也没有实测单条成本。 [成本公式、费用分摊和审批假设](evidence/lead_source_strategy_01/cost_model.json)

对每个商业产品由 Owner 逐项确认内部商业使用、本地存储、CRM、关联/去重、导出、多员工、缓存、衍生统计、期限、终止清理、地域、跨境、联系人、营销及退出迁移。已公布 CSV 按实际 License 和投影开通，SaaS 接入需要技术与数据流合规单独批准，现行中国本机、禁止外部数据上传及远程备份边界保持。Google 的付费额度不扩大既有存储用途。中国个人信息和出境义务、新加坡 PDPA、欧盟 GDPR 按适用场景审核，先采用公司通用渠道。 [个人信息保护法](<https://www.miit.gov.cn/jgsj/zfs/fl/art/2022/art_515a4b20c12f430eab54bb4f56d89f56.html>) · [数据出境规则](<https://www.cac.gov.cn/2024-03/22/c_1712776611775634.htm>) · [新加坡传输指引](<https://www.pdpc.gov.sg/-/media/Files/PDPC/PDF-Files/Advisory-Guidelines/AG-on-Key-Concepts/Advisory-Guidelines-on-Key-Concepts-in-the-PDPA-17-May-2022.pdf#page=122>) · [欧盟法规正文](<https://eur-lex.europa.eu/eli/reg/2016/679>) · [产品级权利矩阵](evidence/lead_source_strategy_01/rights_capability_matrix.csv)

## 9. 未来小批验收与接入边界

同国家、行业、范围、时间、实体粒度与最小字段集合进行 A 已授权现行方案、B 候选商业、C 官方/开放对照。以获权独立登记、认证及运营证据作盲审，保留贸易商、设备供应商、同名异企、多工厂及无对照权利的例外。只对有独立完整真值的范围计算召回。预先冻结样本抽样分层、投影、采集计量、实质收益及错误合并、电访/邮件权限等判据。禁止用实际电话、SMTP 探测或促销试验填补证据。

| 顺序 | 小批预案 | 对照主指标 |
| --- | --- | --- |
| SG-1 | Kompass 60 行以内，商品混凝土生产者，SAC RMC/ACRA 对照 | 净增可验证厂和运营主体、三类误判、单条增量成本 |
| SG-2 | Handshakes 40 行以内，SG 管桩/预制企业，原 ACRA 和 SCI PAS 对照 | UEN、集团/法人误配及身份增量 |
| MY | SSM A 50 行以内，Johor 预制，CIDB/原地图对照 | 有效主体、站点关联精度及费用 |
| CN | QCC 40 行以内，上海粉磨，合法生产证据对照 | 统一登记键、真实运营与本机许可。无既有 A 时留 NOT_EVALUATED |
| FR | D&B Direct+ 40 行以内，单一区域预制厂，Sirene/CERIB 对照 | SIREN/SIRET 去重、层级和实际厂址。无既有 A 时留 NOT_EVALUATED |

每个预案建议最多 1 份授权本机文件、0 次产品 API 请求、14 天或更早到期清理。实际费用的固定上限由 Owner 在正式报价和授权都确认后独立锁定；无已批金额则不执行。任何确需 API 对照、扩大范围或新增传输均由下一任务另行申请。目前所有真实试验 `NOT RUN`。衍生证据受原许可连带管控，可立即回退到当前基本来源。 [逐源字段、可执行前置、请求和回退计划](evidence/lead_source_strategy_01/pilot_design.json)

接入时沿唯一后台链路开展。按国家、用途及产品在 ProviderManifest 现有能力配置和 Provider Adapter 登记功能，固定 Provider/Product ID、数据版本、字段、语义、合同定价、许可修订、使用期、地区和退出。Country Source Router/Multi-Provider Planning 编译有界任务。Owner 确认 RightsGrant 和执行范围，由现有 Worker、Scheduler 及 UsageLedger 在请求前校验、预留并按实际收据结算。固定本机文件与允许 API 通道都复用版本、幂等、异常、回执及审计规则。字段按 EvidenceManager 证据及审阅进入 BusinessIngress，本地三库和 CRM 去向各自守门。密钥只经原安全凭据入口配置，未获许可时失败关闭。无需要重构 Accepted ADR、切换数据库、重写评分或启动新服务。

## 10. 验收与下一阶段

| 验收维度 | 结论 |
| --- | --- |
| 14 配置国家、其余研究国、源与本机模式分层，三类目标画像和工程审计 | PASS（只读审计） |
| 官方候选按产品、字段、交付和公开价复核，A/B/C/D 优先级及适用范围确定 | PASS（研究交付） |
| 商用合同、全球/目标 ICP 覆盖和实际客户质量 | PARTIAL。公开条款已登记。多数产品合同、实际字段、代表性真值及实得价 UNKNOWN 或 CONTRACT_REQUIRED。真实实测 NOT RUN。 |
| 成本模型、试验方案、架构与风险 | PASS（设计）。实际费用和新增数据均未发生。 [风险登记](evidence/lead_source_strategy_01/risk_register.json) |
| 正式归档、矩阵和一致性 | PASS（17 国、55 产品、60 价目、55 项许可与 106 条官方资料，产品与来源键、仓库相对路径、价格状态及试验状态均经核对）。归档与任务文档位置门禁通过，功能覆盖生成与回读各通过 21 项测试。见 [功能覆盖检查](../../coverage/check-result.json)。 |

下一阶段仅建议准备 SG SAC RMC 的单一、精确本地证据接入范围。先确认具体认证机构字段、证书时效、来源许可和可导入样本，再与已获准 ACRA 身份、地图和历史 BCA 对照。首次付费只准备 Kompass 工业企业盲样及书面权利评审。MY 局部工厂验证随后，CN 商用、本地留存和跨境边界清晰后，再做一次域内身份补证；法英适合作为法人/机构证据对照。未取得合同或来源权利的供应商和新 API 保持 disabled 或 needs_review。历史、适配路径、评分和来源状态没有因此升级。

验证命令包括 `tools/doc_archive/archive.py path LEAD-SOURCE-STRATEGY-01 --module lead-collection`、`tools/doc_archive/archive.py index`、`scripts/feature_coverage.py --inventory`、`scripts/check-feature-coverage.ps1 -Render` 及无参数同名门禁。针对本次附件的 CSV/JSON、产品/资料/地域键、内部路径、价格状态和试验边界做了只读对账。46 项受保护路径以 SHA256 和字节数复核，含三份正式 SQLite、配置、锁及历史报告/证据。业务运行、实时授权与历史数据内容无新验证。

功能登记只补需求追溯。正式报告和九份机器附件为本任务独立交付。验收目录与索引、交接和功能总台账同步在当前工作区，保留前序未提交修改。
