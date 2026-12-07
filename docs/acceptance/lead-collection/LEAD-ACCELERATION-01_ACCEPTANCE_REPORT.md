# LEAD-ACCELERATION-01｜新加坡线索采集路线裁决与共享部署可行性验收

**PASS（技术路线及可行性评估）；真实规模化采集、员工导出和共享部署待验收。**

评估日期 2026-12-08（北京时间）。环境为 Windows DEV_LOCAL 项目检出，评估基线为本地 `main@f3a9094`，本地相对现有 `origin/main` 跟踪引用领先一个提交。证据来自当前源码、配置、功能登记、原始验收和公开资料。现行六项 Accepted 核心 ADR 及 ACRA 专项 ADR-0007–0009 继续适用。演进计划已归档至 [EVOLUTION_PLAN](../platform/architecture/EVOLUTION_PLAN.md)。部署允许纳入候选，现行中国本机处理及留存边界继续适用于真实数据，云端试点的业务数据、地域、备份副本和迁移需有独立决定。

## 1. 唯一推荐路线

**从生产证据发现企业，以 ACRA 核验法人，通过现有复核、正式线索和 CRM 完成闭环。** 优先使用获准的 BCA 行业范围及认证资料、MOF GeBIZ 开放采购文件发现候选，以站点证书、企业官网生产页或项目技术材料核实生产和运营主体。优先复用现有获权 ACRA 记录按 UEN 核验。OSM 和 Overture 补充位置或帮助人工查证；先用已留存地点。主机内用现有 PyArrow 读取 Parquet，采用受限 DuckDB 处理获准本地 CSV、去重及必要的空间预筛。网页静态正文采用 Trafilatura；代表性页面确认只有浏览器渲染才能取得证据时才接入 Playwright。保留 Python 业务规则、Tauri/React 界面、现有版本化接口、原 Worker/Scheduler 与唯一账本。

**备用路线仅在主要行业资料无法合法取得，或两批获准样本仍达不到发现门槛时启动。** 优先评估 Kompass 的一份固定范围、固定价、在中国本机交付的 SG 行业文件，先审样本和书面用途。若其缺少稳定身份键、生产细分或留存权，则暂停这条路径。Handshakes 定位为身份缺口的优先询价候选，D&B 只在跨国集团归并有可计量收益时再评估。首个闭环无立即采购项；不同时实施任何商业备选。

## 2. 实际现状与代码裁决

以下 PASS 范围来自原验收。R21 的队列状态是 12 月 7 日 21:13 的现场快照。原有限期任务可能随后按旧授权运行，本轮未读回新宿主状态、现场数据库、当前可用额度或活跃权利；这些值为 UNKNOWN。保留原记录与原队列，接管时只读复核。 [R21](../oss/OSS-01.5.6-LIVE-R21_ACCEPTANCE_REPORT.md) · [R20](../oss/OSS-01.5.6-LIVE-R20_ACCEPTANCE_REPORT.md) · [R19](../oss/OSS-01.5.6-LIVE_ACCEPTANCE_REPORT.md) · [R18](../oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md)

| 部分与裁决 | 代码路径、已有证据与剩余缺口 |
| --- | --- |
| ACRA 采集与解析 · KEEP 原队列，OPTIMIZE 用途，REPLACE 新增大范围登记发现 | `b2b_sources/acra/{filtered_download,content_screening,wide_projection,identity_query,pinned_csv}.py`、`worker/{acra_wide_campaign,acra_wide_projection}.py`、`lead_collection/{retained_acra,acra_csv,owner_csv}.py` 已具传输、校验、历史/本地输入与候选接入分工。R21 核对 27 个分片；8 个回执、4,195 个唯一 UEN 隔离案例（扫描 141,255 行），11 待领取、8 异常，覆盖 UNKNOWN。原流程每成功分片历史通常 5 次请求，额度 30/UTC 日，Q 需要最多 6 次预留。已终结的 4 次 UNKNOWN 保留。宽投影仅服务原任务和可适用的既有身份记录；新路线按目标 UEN 走最小投影。 |
| OSM · KEEP PBF/隔离，OPTIMIZE 位置证据 | `lead_collection/{osm_pbf,osm_ingress,retained_places}.py`、`multi_source/{osm_local,odbl_store}.py` 已有 pyosmium 读取、边界过滤与独立 ODbL 库。真实位置可读取。OSM 标签、坐标或道路只生成线索提示或背景。停止为市场覆盖新增网格扫 Overpass 的日常路径，历史入口保留。 |
| Overture · KEEP 历史/现有读取，REPLACE 新批次低层取数路线 | `worker/{overture_batch,overture_range}.py` 和 `multi_source/overture_controlled/{http,parquet,metadata,local_locator}.py` 的版本、ETag、分段、预算及回执护栏已有证据。原 10/10 行组、203 次结算、费用为零，R19 地图 5 个 Overture 和 3 个 OSM 获准点，旧 UNKNOWN 保留。10/10 是有限任务完成。新增地域优先采用已裁边的受控本地 GeoParquet，复用 `lead_collection/sg_overture.py`；本轮无理由重跑旧范围或继续自研远程行组定位。 |
| BCA · KEEP 四字段校验/留痕，OPTIMIZE 批量候选入口，BLOCKED 当前证据/新用途 | `lead_collection/{sg_bca,bca_history}.py` 与 `worker/sg_bca.py` 为定向 UEN 单次路由，真实回执已保存同一企业 2 条历史登记观察，较早目标零行，描述符标识未独立验证；无该来源新增正式线索或 CRM。历史 CSV 可设计本地批量四字段导入。现行目录与历史开放文件分别审权，登记/资质、现场及现时生产分别验证。 |
| 第三方官网 · REPLACE 通用正文抽取，KEEP 边界，BLOCKED 实网源权 | `enrichment/{extractor,http,resolver,website_retention}.py` 与 `worker/sg_website.py` 已管域名、预算、重定向、证据和清理。自有站历史首次证据处理失败，复测 3 次请求并读回 10 条字段指纹。没有获准第三方真实自动采集证据。只替换通用 HTML 正文抽取，保留企业归属、采购渠道判断及字段复核；本地解析器不负责自由访问网络。 |
| 多源融合/去重、身份 · KEEP 证据决策，OPTIMIZE 候选生成 | `lead_collection/{fusion,cross_source,retained_acra,registration_review}.py` 保留带证据的 UEN、稳定企业 ID 和人工复核，冲突保持待复核。使用 ISO 国家/登记辖区 + 登记号精确去重；名称别名、地址、相邻坐标只排序，按离线批次缩小配对。历史 `dedupe.py` 与 `enrichment/fusion.py` 分别服务旧扫描和资料补全，先列调用方与回执差异，停止扩写平行新入口。 |
| 工厂/经营地点/法人关系及地图 · KEEP，OPTIMIZE 佐证 | `lead_collection/{relationships,fusion}.py` 及 `api/fusion_routes.py` 分开放置、企业关系；同址视觉聚合不产生法人或工厂关系。通过独立证据审阅，支持多工厂、共址、集团分支和跨境生产；新增真实关联与撤销后回读待测。保留现有地图位置、回执、署名和统一窗口。 |
| 双评分 · KEEP，OPTIMIZE 证据明细 | `lead_collection/fusion_scoring.py`、`scoring_settings.py`、`config/lead_fusion_scoring.yaml` 已有价值/置信分与规则修订。R20 同一正式线索追加 1 条可重启读回的快照；原 1,696 条历史记录继续保留。无需第三套评分，详见第 5 节。 |
| 来源权利与留存 · KEEP，BLOCKED 新权利 | `config/{b2b_providers,provider_field_policies,provider_limits,lead_collection}.yaml`、`config/source_admission.disabled.json`、`lead_collection/business_ingress.py`、`enrichment/website_retention.py`，以及当前签发决策共同定义边界。静态配置的 enabled 是特定目录/区域能力，不能代替动态权利。新候选清单默认禁用及零额度；Google 中央/CSV/日志内容关闭，OSM 独立。原 ACRA CSV 不持久化，原候选逐批到期；Overture 原分段不留存，按记录核许可；网站到期取 Grant 与处理期限较早者，清理字段及派生副本。R21 批次原有效期至北京时间 2027-01-05 02:12，已提交候选最早到期 01:12。 [R20 权利表](../oss/OSS-01.5.6-LIVE-R20_ACCEPTANCE_REPORT.md) |
| Worker、配置、计划、预算、暂停/恢复/停止 · KEEP，OPTIMIZE 共享期控制 | `api/{collection_control_routes,app}.py`、`worker/{service,store,schedule,execution_fence,usage_governance}.py` 具现行持久计划、租约/检查点、请求预留、限频、停启及原账本治理；R19 隔离验证多个来源手动/定时、跨日及断点。原 ACRA/Overture 有限定各自运行证据。真实新来源联合、普通用户登录后的冷机恢复、跨员工费用并发仍待验。 |
| 正式线索、CRM 与跟进 · KEEP，OPTIMIZE 补齐闭环 | `lead_collection/formal_leads.py`、`api/{formal_lead_routes,crm_routes}.py`、`verdantrock_crm/service.py` 已有目的地审阅、准入和显式 CRM 转换及读回。既有 P 路径有 1 条真实正式线索、1 次转 CRM、重启后同一客户和有效关联。没有可重复新批量准入证据。真实非空跟进、Sales 导出、权利撤销和角色并发须按各路径进一步验收。 |
| 兼容与淘汰 · REMOVE 经验证后的候选，当前零删除 | 旧 Datastore 广扫试探（`acra_datastore.py` 及一次性诊断调用点）、旧网格逐点采集（`search_planning/executor.py` 与旧 CLI 入口）、旧远程 Parquet 低层扫描扩展、通用自研 HTML 抽正文，以及旧 `results/export` 作为员工通路。保留协议诊断、回执、Fixture、历史命令兼容及现有在用入口。先以调用图、同一权利与历史版本重放、替代链验收和回退证明识别确无独立职责的分支，再移除。 |

瓶颈首先是发现顺序和证据质量。登记分片和地图行组投入解决了接收与可追溯性，却不产出生产设备、工厂运营主体和有权销售的证据。ACRA 异常涉及源字段结构/内容、权限复核、接收超时及 UNKNOWN，成因仍按原报告逐项保留。修完所有异常分片不会补出生产事实。其次是将历史 BCA 文件、当前目录、认证资料和企业网站视为不同来源产品，现有单客户证据尚无法证明批量发现能力。第三是正式去向按字段独立审阅，低完整性 Windows 部署及第三方网站权利尚未完成验证。路线停止继续投入历史宽投影与旧地图路径的覆盖扩张，也不以重写解析、Worker 或打分解决缺证据的问题。

## 3. 数据源与商务裁决

公开资料核验日 2026-12-08。覆盖、更新承诺、真实合格率及商业合同以适用产品与实测为准。下表的公开许可是产品资料评估；内部用途、存储、关联、CRM、员工文件导出逐字段检查实际 RightsGrant。没有已核实条款的产品保持 `disabled` 或 `needs_review`。公开网页与 API 的许可不作相互推定。

| 来源与角色 | 批量、新加坡、筛选与主键 | 生产、更新及完整度 | 中国本机、商业使用、CRM/导出及成本 |
| --- | --- | --- | --- |
| ACRA data.gov.sg · 身份主源 | SG，27 份按名称分片 CSV，支持官方文件与有额度的 API；UEN、登记状态、SSIC 等 | 官网称 150 万以上登记记录；按月发布的文件校验每片实际版本。SSIC、登记地址仅提供登记信息 | 开放许可允许适用非个人、无冲突第三方权利数据商用与下载，须署名及日期；本机只取获准字段和期限，CRM/导出分别审。API 文档列公共限流，原队列按更严格额度。文件免费，本轮不调用 API。 [ACRA 开放数据](https://www.acra.gov.sg/resources/open-data-initiative/) · [27 分片](https://data.gov.sg/collections/2/view) · [下载与限流](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [许可](https://data.gov.sg/open-data-licence) |
| ACRA Bizfile / API Marketplace · 例外核验 | SG，官方单件 Business Profile 与另外的 EIQ API；UEN，登记/人员字段 | 日期以查询报告为准；仍缺工厂、设备和需求事实 | Business Profile 官方 S$5.50/件；EIQ 费率、限额、本地数据库与二次用途待合同。首批无需采购，报告个人字段排除。 [官方价及产品](https://www.acra.gov.sg/resources/buying-business-information/types-of-acra-information-products/) · [API Marketplace](https://www.acra.gov.sg/resources/eservice-tools-portals/api-marketplace/) |
| BCA 开放 CSV · 历史行业主源 | SG，官方 2.9 MB CSV 与 Datastore，先用 `uen_no/workhead/grade/expiry_date` | 当前元数据覆盖 2025-07 至 2026-01，最后更新 2026-01-12。匹配工种但实厂和当前状态需补证 | 开放许可适用字段可本地内部使用，已授权观察与新批次/CRM/导出权限分开。源价零，原单次观察不扩展为批量授权。 [数据集](https://data.gov.sg/datasets/d_dcda79be4aded5f9e769b8e23ff69b47/view) |
| BCA 实时目录 · 行业定向入口 | SG，可按 SY01B、CR10A、CR10B、UEN/等级浏览；未验证有同样范围的开放批量文件 | 页面标注 2026-12-07 更新，目录含分支及注册地址，未完整覆盖厂址和活动；SY01A/C 仅扩充候选 | 人工查阅公开；自动化、字段存储、商业关联、CRM 与导出保持待核，不能沿用开放 CSV 的授权。 [登记范围](https://www1.bca.gov.sg/growth-and-transformation/procurement/registration-of-built-environment-firms/list-of-firms-registered-in-pspc-crs-fmsy-registries/) · [供应分类](https://www.bca.gov.sg/eBACS/BCA_DIRECTORY/Filter/FilterWorkHeadType?contractorType=suppliers-registry&tradeType=supply) · [条款](https://www1.bca.gov.sg/terms-of-use/) |
| MOF GeBIZ · 近期经营线索主源 | SG，官方年度文件，按标的、供应商、授标日期筛选；UEN 覆盖先查 schema，名称歧义人工确认 | 授标证明某主体获标；可能是经销/施工、合作方或交付方，不能推出自有厂、产量；只覆盖公开授标范围，按版本更新 | 开放许可适用字段免费，本地派生及去向仍需登记。只取标的、日期、公司键及证据引用；不采个人联系人。 [MOF 采购数据](https://data.gov.sg/collections/462/view) |
| SAC RMC 与 SCI PAS · 生产证据优先 | RMC 工厂认证体系涵盖结构用搅拌站；SCI/BCA PAS 含类别、主体、有效期。按许可证书/场所核验；UEN 不保证、名单可能含境外工厂或境外总部 | 在有效期内、主体/厂址/产品对齐时提供强证据。覆盖限参与范围，产能、设备仍可能未知。厂址与联系地址需独立校验 | 公开可查；批量、本地字段长期存储、CRM/导出及再利用未证实。先审证书或权利明确的少量材料，排除个人联系方式。没有具同等覆盖的官方粉磨设备或 PHC 桩机器清册获核实。 [SAC CT06](https://www.sac-accreditation.gov.sg/files/Documents/Management%20system%20and%20products%20certification/ct06_10feb2026.pdf) · [SCI PAS](https://scinst.org.sg/precaster-accreditation-scheme/) · [BCA CR 工种要求](https://www1.bca.gov.sg/docs/default-source/docs-corp-procurement/registration_cr.pdf) |
| 企业自有站、有效技术资料 · 生产补证主源 | 单站点检索；优先工厂、设备、生产工艺、产品与项目页面，域名须绑定主体 | 原文、版本、页面日期、实际主体和工厂须核验。宣传话术、集团案例及经销目录分开标注 | 自动访问、内部提取、留存及销售/导出按站点与字段审批。现阶段没有获权的第三方目标批次；无云解析。 |
| Kompass EasyBusiness · 备用行业文件首选 | SG 有目录，活动及产品细分类，CSV/XLS 等功能按套餐；UEN、工厂明细及企业类型核实率需样本 | 提供产品活动线索；来源更新时间 SLA、实际生产/设备完整度 UNKNOWN | 固定导出量/账号、报价/超额、不续费留存、CRM 与员工导出需书面确认；不抓公众网站。 [EasyBusiness](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/) · [条款](https://us.kompass.com/l/terms-of-use) |
| Handshakes DATAMART · 身份与集团补缺 | 官方材料明示 SG/MY 注册来源、UEN、定制/批量数据；行业投影、API 权益随产品 | 身份、股权和关联比工厂证据强，单行更新周期、设备与现场活动覆盖未知 | 本地交付格式、CRM 关联、下载、员工导出、到期处置、额度和报价全部写入订单。只在公开身份缺口影响可量化产出时考虑。 [DATAMART 产品资料](https://www.handshakes.ai/wp-content/uploads/2023/04/Handshakes-Datamart-Factsheet-Aug2024.pdf) |
| D&B Direct+ / Hoovers · 暂不采购 | 全球有搜索、批量、身份解析及不同订阅，SG 可用性随 Data Block，D-U-N-S 优先，UEN 命中须实测 | 适合集团层级、企业匹配，设备、当地工厂及实际产能需独立证据；更新和完整性按套餐 | API 和 Hoovers 分开；保留、导出、跨地区及到期删除条款不可混用。订阅/信用额度报价未知。 [Direct+](https://directplus.documentation.dnb.com/) · [Hoovers Everywhere 条款](https://hoovers-everywhere.dnb.com/Terms.html) |
| Experian OnTarget · 暂不采购 | 官网宣传 SG 活跃企业与 ACRA 数据营销名单，行业筛选；可交付 UEN、文件/API 须核实 | 较适合登记及营销补充；产线、设备字段与更新 SLA 未证实 | 报价、留存、CRM 和导出需合同；当前与 ACRA 身份覆盖重叠。 [Experian SG](https://www.experian.com.sg/credit-information-services/business-information/lead-generation/) |

| 地图 / 空间方案 | 选择及边界 |
| --- | --- |
| OSM | 复用已保存 SG 要素及独立库。以后用有许可的区域 PBF，在本机裁边；ODbL 署名与衍生数据库义务按用途核，禁止将 OSM 原地址/分类默认混入 CRM 或导出。大众标签与位置更新不均衡。 [OSM 许可](https://www.openstreetmap.org/copyright) · [区域文件目录](https://download.geofabrik.de/asia.html) |
| Overture | 复用已持久点。新增批次申请有界区域文件，按固定发行版及记录来源识别许可与署名。Places 提供地点分类坐标，CDLA Permissive 或其他适用来源条款逐项执行。点更新时间和企业归属待核。 [Places](https://docs.overturemaps.org/guides/places/) · [许可](https://docs.overturemaps.org/attribution/) |
| DuckDB spatial | 本地 GeoParquet 按 bbox/CRS 筛选和近邻预选。保存地区、坐标来源、不确定性与证据日期。经营地址可能是办公室；生产设施需主体、生产类型与具体场址的一致证据。 [扩展说明](https://duckdb.org/docs/current/core_extensions/spatial/overview) |
| OneMap | SG 官方地址核验补充，需注册并按具体 API 权利、归属和额度执行，未启用；无工厂身份推定。 [API 文档](https://www.onemap.gov.sg/apidocs/) · [条款](https://www.onemap.gov.sg/legal/apitermsofservice.html) |
| Google Places | 正式备用的按需人工定位评估，须业务目的、覆盖、可达性与放置政策均获准。本项目仅允相应标识与安全计数，显示按归属规范；内容不入企业库、CRM、训练、批量导出或混合底图。中国大陆实际覆盖/可达性和合同主体待验证。低价或免费阈值不解锁使用权。 [Places 政策](https://developers.google.com/maps/documentation/places/web-service/policies) |

## 4. 成熟开源方案

按官方仓与发行记录评估。下列资源级别为相对预估。第三方站提取准确率、耗时、工作集、CPU 与 Windows 安装的真实对比尚未运行。固定 Windows x64 构建时核对实际 Python/轮子、版本及 Commit、上游来源、签名/哈希、依赖漏洞、许可证与 NOTICE。采用可复现离线安装及受限运行。库能处理数据不授予采集权。

| 方案 | 维护、许可证与依赖 | Windows、本机资源与替换范围 |
| --- | --- | --- |
| **Trafilatura · 采用** | 上游有公开发行，Apache-2.0；Python、lxml 及文本/日期辅助依赖 | 通常可用 Windows wheel，安装轻于浏览器。保留现有 HTTP/证据链，在获准 HTML 内提取正文。预期提升模板去噪，对动态页、表格、设备参数和 PDF 需保留可回指证据或人工复核，不能承诺准确率。 [官方仓与发行](https://github.com/adbar/trafilatura/releases) |
| **Playwright Python · 条件接入** | 官方持续发行，Apache-2.0；Python 包外需固定浏览器版本和二进制 | Windows 支持，安装及 RAM 高于静态解析。仅经授权静态页失败后按指定页面启用，拦截其他域、禁自动下载并逐请求核预算。只补 DOM 渲染，不替代正文和业务验证。 [官方仓与发行](https://github.com/microsoft/playwright-python/releases) |
| Scrapy · 延后 | BSD-3-Clause，持续发行；Twisted、lxml、加密/网络依赖 | Windows 可用，安装和事件循环兼容需实测；中负担。适于以后大量已批准的静态页面和同域调度。现有小批受控 HTTP 已具足够能力，另加 Spider 会重复执行控制。 [官方仓与发行](https://github.com/scrapy/scrapy/releases) |
| Crawl4AI · 延后 | 官方开源仓 Apache-2.0，核对归属说明和锁定版本；Playwright、解析及可选模型依赖，发行/变更活跃 | 本机 Python 或容器，Windows 浏览器依赖较多，资源中高。动态提取需与 Playwright 静态降级方案对照；云功能和外部模型不进入路线。 [官方仓及变更](https://github.com/unclecode/crawl4ai/blob/main/CHANGELOG.md) |
| Firecrawl 自托管 · 首期不采用 | 开源服务 AGPL-3.0 路线，核对实际部署组件及其条款；服务涉及 Node、Docker、浏览器与队列/缓存等，仍有持续发布 | Windows 可借助 WSL2/Docker 评估，部署维护和资源较高，云端同名服务及依赖特性不可套用为离线能力。少量页面没有理由额外部署服务。 [官方仓与发行](https://github.com/firecrawl/firecrawl/releases) |
| **DuckDB · 采用本地批处理职责** | 核心 MIT，官方发行活跃；Python 平台 wheel，spatial 扩展有独立二进制及传递依赖 | 用受控本地文件做 CSV 类型声明、列裁剪、reject 计数、排序及 join 去重，空间查询按需装入固定签名扩展。禁自动下载、远程路径与 UNC。内存、线程和允许时的临时盘受限，权利、原始指纹和业务库仍由原体系管理。 [官方仓与发行](https://github.com/duckdb/duckdb/releases) · [扩展](https://duckdb.org/docs/current/extensions/overview) |
| **PyArrow · 继续采用** | Apache-2.0、Arrow C++ 原生依赖，已有项目约束 `>=18,<24`，官方继续维护 | Windows wheel 和现行环境已经用于 Parquet 投影、row group 与 schema；保留原路径，尽量不增加 DLL。Python 规则负责拒绝码、权利、稳定证据与原产物。 [官方仓与发行](https://github.com/apache/arrow/releases) · [原型报告](../oss/OSS-01.2_ACCEPTANCE_REPORT.md) |
| Polars · 延后；现有 Python · 保留业务语义 | Polars MIT、Rust 本机 wheel，持续发布，Python 表达式及惰性执行成熟 | Polars 本机可用，当前与 DuckDB/PyArrow 职责重叠。若等量任务的本机基准证实明显收益再比较替换。保留 RapidFuzz 名称建议、Pydantic 契约、许可证/留存和业务关卡。 [官方仓与发行](https://github.com/pola-rs/polars/releases) |

发行活动取样包括 Trafilatura 2.4.0、Scrapy 2.20.0、Playwright 1.65.3、Crawl4AI 0.9.6（2026-11-20）、Firecrawl 2.11.0、DuckDB 2.0.1 和 Arrow 26.0.1。Polars 官方页含 2.0.0-rc1 相关更新，预发行不列入采用版本。此处记录维护证据，现有 Arrow 上限继续适用，最终固定构建还需测兼容性。

已有 OSS-01.2 的 8,000 行合成样本按同一 bbox 输出 250 行，原 Locator、Arrow、DuckDB 的扫描中位数分别约 1.37、0.56、0.64 秒，峰值工作集分别约 103、109、65 MiB。入口承担的校验职责并不完全一致，结论限于当时的离线样本。下一阶段用获权样本及固定人工真值对照生产段落/表格、来源引用有效性、误归属率、扫描时间、私有提交/工作集峰值、CPU、磁盘及离线启动，建议三轮冷/热分别记录；超额应有明确中止和原回执。 [原始资源基线](../oss/OSS-01.2_ACCEPTANCE_REPORT.md)

## 5. 三类客户与双评分

| 客户画像 | 发现与最终证据 | 产品匹配 |
| --- | --- | --- |
| 商品混凝土生产 | SY01B、结构 RMC 厂证书、近期拌合/供货授标及官网批次厂页；核对运营主体、地址、有效期及搅拌生产，贸易商/施工方单列 | 超级粉煤灰、超级掺合料为优先验证项。须有配合比、可用性或企业明确应用作进一步证据，是否采购为 UNKNOWN。 |
| 有矿粉立磨/掺合料球磨的实际经营企业 | 按 `slag grinding`、`vertical roller mill`、`ball mill`、`blending plant` 发现，优先厂站技术页、有效设备项目、生产记录；材料上市或进口资质只算线索，粉磨设备制造商与使用者区分 | 超级掺合料为主要匹配，超级粉煤灰仅在当地用途和配方证据支持时进入复核。代磨、合作生产、供料和直接采购分别确认。 |
| 管桩及预制混凝土制品生产 | CR10A/B、SCI 有效分类、工程标书及厂页，区分经销与制造、PHC/PC 管桩与一般预制，确认成型、养护及具体生产地点 | 有 PHC/PC 管桩与工艺证据的企业优先适配管桩免压蒸掺合料，需试验和验证。一般预制根据产品及工艺评估超级粉煤灰/超级掺合料。 |

八个独立维度作为现有分数的证据明细。身份真实性和来源可信度归于置信分；行业维度同时记录登记或观察类别，价值分取实际行业契合，置信分取其证据强度。经营/生产进入价值 operations，置信侧保留来源与相互一致性；工厂/地点分别映射 location 的商业相关程度及关联证据强度。产品适配映射 products，有证的合作潜力映射 operations 与 information；合法联系渠道只在获权、主体归属及可用性均成立时进入信息明细及联系操作许可。保留现有配置权重、等级阈值、规则修订与快照语义，完成标注样本校准后再决定权重变动。

每条明细记录 `OBSERVED / VERIFIED / CONFLICT / UNKNOWN`、来源产品/字段、引用或允许留存的最小证据、主体/场址、采集与资料日期、权限修订、证据指纹、复核人和规则修订。UNKNOWN 显示为未知，评分覆盖度单列；缺证时不给已确认状态，法人与产品或采购匹配仍需明确证据。公共总机、通用业务邮箱或采购页须分别复核主体归属、现时可用性与联系用途。员工可见性、营销触达、CRM 和导出为分离的权限，分数无法越权。AI 只可在未来获准的本机环境提示复核，确认事实落在既有证据手续。

## 6. 新加坡数据流与一次性实施包

```mermaid
flowchart LR
  A[获权 BCA与GeBIZ 和认证资料] --> B[现有受控接收及本地批量筛选]
  I[现有 ACRA 身份记录 或另审窄文件] --> C[候选复核及 UEN 核验]
  B --> C
  D[获权官网与已有地图地点] --> E[企业 场址 生产证据]
  C --> E
  E --> F[既有双评分与 Owner 去向审阅]
  F --> G[正式线索与回执]
  G --> H[员工显式转换 CRM 与读回]
```

同一 Windows 正常入口和业务 API。原 Worker 预留、版本绑定、来源配置/权利、`ResponseFingerprint` 及 `ResponseRejection` 贯穿获准下载/接收。完整文件先记录指纹再解码，分段按已接受范围标识。只读取固定版本并保留结构、字段类型、计数及脱敏拒绝码。跨源证据以原产品、辖区、UEN、来源版本/场址独立挂接；业务提交前重核当前权利、时限、用途及幂等键。

下一阶段建议统一为 **SG 生产证据发现与 CRM 闭环**。估算合计约 9–15 工程人日，假设一名开发人员、既有接口复用并可得到有权样本，外部许可和响应等待时间另计。

1. **本地接收与字段适配，2–3 日。** 复用允许的 ACRA、OSM/Overture 和 BCA 历史证据；合成样本验证 BCA/GeBIZ 本地文件小批导入、行拒绝和无覆盖写入。固定 DuckDB/Trafilatura 构建。新增生产证据先接现有证据投影，并保留真实审批前关闭。
2. **身份/场址/产业证据复核，3–5 日。** 应用三类匹配规则、可追溯明细、UEN 去重和场址人工确认；现场回放同名不同 UEN、集团与子公司、共址多厂、办公室/工厂、重复/失效证据、撤权及跨日。SG 覆盖、精确率、服务资源和单位成本有独立基线。
3. **真实业务与操作闭环，3–5 日。** 在适用授权下由桌面发现、复核、准入、显式 CRM 转换，检查回执、唯一客户/关联、重复提交、超时后回执查询、历史跟进、导出权限及重启读回。两次有界运行各自重算去重合格产出；无获权证据即保持待复核。此处导出验证限当前获权路径，员工 XLSX/多人导出在共享阶段单独验收。
4. **故障与 Windows 收尾，1–2 日。** 统一入口在原设备可信普通用户下验证关窗/重开，使用隔离且等价的账本验证冷启动、预算窗口切换、失败退避、暂停和恢复，再由 Owner 决定已有有效范围是否可验证真实时段。首次真实验证建议人工；有效常设范围获准后才开联合定时。取消、暂停和 UNKNOWN 并发不得额外扣账。

**建议验收样本**为两批总计最多 30 个去重候选，每组争取 10 个供人工标注，重合企业只计一次，两批各至少 1 条真实、独立、获权并完成转换的线索。确认样本包含至少一家真正的商品混凝土生产企业及一家管桩/预制生产企业。粉磨厂如实记录已核验、排除、缺证或覆盖不足；缺真实有效粉磨证据时，粉磨画像与三类总体覆盖保持待验。目标 ≥90% 的人工抽样身份匹配准确率、零误合并、零违规写入或导出。不能达到产出门槛时复核哪一证据阶段掉量。补交证据前不启动全面商业采购。

**一次集中 Owner 执行申请建议**。优先复用现有记录，拟定新增上限为 MOF CSV 1 份、历史 BCA CSV 1 份、每个文件产品硬上限 5 个 HTTP 交换共 10 次，含合法定向重定向、轮询及文件获取；认证/现行 BCA 仅人工阅览获准样本，自动化上限 0。获明确域名和访问/存储权的最多 6 家企业，每家最多 3 个指定页面，含跳转与任何浏览器网络请求，总上限 18 次；默认静态、无自动重试，初批单 Worker。外部费用预估 USD 0，未获权项不执行。ACRA 新请求、OSM/Overture 新请求及 Google 均为 0；若本地获准 ACRA 记录无法核验目标，先考虑 Owner 提供有权的最小文件，仅用于限定名单，无法提供再单独评估定向例外，永不借用原队列配额。建议临时加密工作区原始文件处理完即清除，最长不超过权利与执行批次约定，四字段/证据引用按 Owner 设定且不延长既有期限。预计需逐项明确字段、执行权限、证据和 CRM 用途、到期删除、地域及授权签发；供应商不需收取公司候选名单作为评估样本。

扩国家只新增国家/辖区键、登记和产业词表、目录/文件适配及许可，重用验证链。MY 先评估 CIDB IBS 与 SSM，UK 可用 Companies House 开放快照搭配独立工业证据。任何国家先通过小批业务纯度和单条转化成本检查，再启用常设计划。 [CIDB IBS](https://www.cidb.gov.my/eng/ibs/) · [SSM 公司信息](https://www.ssm.com.my/Pages/Product/Company-Information.aspx) · [Companies House](https://www.gov.uk/guidance/companies-house-data-products)

## 7. 多国采集成本与统一账本

补充要求将付费纳入未来选项。下列金额是场景测算，预算上限、财务币种、供应商承诺、税费与价格变更由负责人随后决定。采集账单含数据订阅、记录/积分/API 消费及退款调整。共享部署账单单列计算、数据库、文件/流量、备份与监控。工程/人工核验单列，衡量「每条已核实并合规可交付的净新线索成本」时计入。

| 未税、每月场景 | 公共批量与补查量假设 | Google Places Pro 成本敏感度 | 登记、商业名单与其他费用 |
| --- | --- | --- | --- |
| 低成本 · 1 国 SG | 1 国 1–2 轮文件，最多 1,000 搜索、1,000 详情的假设对照；主线实物为公开有权文件与本机证据 | 假设账单聚合中两个 SKU 全额免费用量可用，USD 0；不依赖免费量的保守对照 USD 0–49。建议首批关闭付费调用 | 免费文件源价为 0；若另审 0–5 件 Bizfile，SGD 0–27.50，非本期必需。证据人工耗时另测 |
| 中等规模 · SG 加 MY 或 UK，2–3 国 | 每国 1–2 轮文件；公司合计搜索与详情各 6,000–10,000，涵盖分页。按来源角色加入部分补查 | USD 49–245；未计免费量时 USD 294–490 | SG 例外 5–20 件 SGD 27.50–110；UK 公司快照源价 0；MY SSM Company Profile 官方 RM 10/件，假设 5–20 件为 MYR 50–200，服务费与适用税另计。当地目录与商业供应商报价记 UNKNOWN。 |
| 较高规模 · 5–10 国 | 每国 1–4 轮文件；合计 Pro 搜索 25,000–50,000、详情 25,000–40,000，重复查询共享预留 | USD 980–2,035；未计免费量 USD 1,225–2,280 | 各国定制企业数据按固定 SKU、最小采购量、导出/使用席位和版次更新单独报价。以同一公司尽量采购一个经过验证的缺口渠道。合同未知部分不加入已知区间。 |

以 Google 全球公开价为对照，Text Search Pro 和 Place Details Pro 每 SKU 每月前 5,000 计费事件免费，首个付费档分别 USD 32 和 17 每千次。两个免费池分别扣减且以账单聚合口径为准；共用同一账单的其他项目会影响余额。不同 SKU、税费、汇率和协议另算。FieldMask 升档会提高成本，例如 Details Enterprise 为 1,000 免费、USD 20/千次首档；电话号码、网站等字段须按官方计费表核，默认不取。地图及地址核验只有在用途、权利和在中国的体验验证都成立时才预算，Google 成本示例没有充当可下载 CRM 名单报价。 [Google 价格](https://developers.google.com/maps/billing-and-pricing/pricing) · [字段与 SKU](https://developers.google.com/maps/documentation/places/web-service/data-fields) · [ACRA 单件价格](https://www.acra.gov.sg/resources/buying-business-information/types-of-acra-information-products/) · [SSM 产品](https://www.ssm.com.my/Pages/Product/Company-Information.aspx)

现有 UsageLedger、Provider 限额、Owner 预批准、紧急门禁、Worker 租约与发送围栏继续为执行权威。共享阶段扩展现有配置及事务，统一管理以下信息和动作。

1. 每个 Provider/产品/SKU 登记者维护地区、计价币种、单价/最小承诺/税、免费阶梯、计价字段、计数口径、并发/QPS、频率和数据量、更新/出口/储存费用、合同/费率版本及生效期。未知费用保持待审，缺价不能当免费。报价、申报和审批分别存档。旧账保持原价，不按新价重算。
2. 单事务按公司日/月、来源日/月、任务上限、单次调用及源额度同时预留最坏成本，取任一已达上限即拒绝或持久等待。跨日用明确预算时区与源窗口分别计算，ACRA 保持原 UTC 规则。使用整数最小费用单位记录金额；按版本化汇率另存统一预算币种及舍入余量。预付订阅承诺占用月预算，使用费单列，避免重复计价。
3. 客户端无源密钥且无直连；多进程仅同一账本结算，事务与幂等键防重复。已发送后状态不明保留占用，原键对账，禁自动重发。回退仅计划内已批准来源、明确成本和有限次数。重复名单只使用有法定缓存权的键去重。
4. 预警阈值可配置，例如 50%、80% 和满额提示，初始建议值供审阅。同时核对实际供应商计量与本地费用，差异上升则停止新请求并审计。紧急停止可按公司/来源停止领取和实际发送，已发送保留对账。费用面板分别显示预留、已结算、UNKNOWN、供应商账单差异及每条合规净新线索成本。共享预算并发、价格变更和旧请求回放须单独验收。参考 `worker/usage_governance.py`、`worker/execution_fence.py`、`config/provider_limits.yaml`；文件列有旧 Provider 上限，当前签发与账本仍以实机权威为准。

## 8. 中国员工的共享部署

**候选首选为中国大陆同地域托管 PostgreSQL 与私有对象存储，加一套模块化 API 和独立 Worker。** 以阿里云中国大陆为报价基准，具体地域按员工办公室到达时延、恢复要求、数据出站规则与合法来源连通性确定。初始应用/API 和 Worker 可同机独立进程，在内网或 VPN/ZTNA 接入。Worker 同应用仓库和控制平面；长作业和 XLSX 导出使用不同队列资源配额。PostgreSQL 私网访问和连接池，桌面只访问版本化 API。员工复用管理目录和国家/归属范围，正式身份拟采用公司已获准的身份服务对接 OIDC/MFA，服务账户独立。当前已有开发登录/部分 OIDC 接线，正式身份供应商、离职撤权和跨设备会话待验证。Owner 继续是公司高风险业务决策权威，DEV_LOCAL Windows DPAPI/本机身份材料不直接搬到 Linux。部署需独立验证正式可信审批、密钥与恢复。

| 选项 | 构成与适用性 | 主要取舍 |
| --- | --- | --- |
| 低成本云 VM | 单台大陆 Linux VM，建议起步 2–4 vCPU / 8 GiB 做合成、API 和独立 Worker，自管 PG、本地加密数据盘，获准后同地域备份及私有桶 | 月费低、快速，主机故障影响全服务，补丁、数据库恢复、快照及监控需自管；隔离试点优先，不承担未演练的正式恢复承诺。 |
| 托管云服务 · 推荐 | 4–8 vCPU 应用起步，私网 RDS PostgreSQL、私有对象桶、授权同地域备份/PITR、内网运维和告警；大流量时拆同后台的独立 Worker 进程至第二台主机 | 可独立扩容和恢复，降低数据库维护；需要明确访问和授权地域、备份、网络和合约，收费高于单 VM。按可恢复性选择单域试点或高可用，先测中国办公室网络。 |
| 公司内网 | 公司批准的内网宿主部署同一 API、PG 和 Worker，文件用受控内网存储，远程员工走公司 VPN，备份在授权的本地介质或隔离内网设备 | 对严格禁止云留存的数据类别可用，对外部访问、供电、VPN、容灾和巡检有运维要求。保留单一权威；同批权威不在云/内网同时写。 |

研发资料和导出使用独立私有目录/存储策略及最小权限。记录数据库中的权限、摘要、修订、过期时间和对象 ID。对象下载通过服务端当前权限再次核验。导出短期产物优先单独加密、限期清除且不纳入常规备份；业务资料及备份按不同有效去向和保存权批准，恢复时重放撤权和到期，日志只含安全元数据。禁用公开桶和第三方遥测正文，不复制持有禁云权利的原始记录。备份需同地域、独立密钥、批准的恢复范围，每季验证恢复，目标建议 RPO ≤1 小时、RTO ≤4 小时，由恢复实测修订。覆盖租约和 UNKNOWN 的恢复验证包括旧主失效、防双 Worker、权利复核及从原回执恢复。

中国大陆、香港、新加坡与跨境远程访问按不同数据区处理。默认仅以大陆员工、同地域存储及备份演练。只有获准数据类别可以迁移；已有文件可能只获中国本机权。评估个人联系人、员工账号、来源合同、重要数据、备份复制地域及域外远程访问，必要时单独确认出境手续和适用豁免。大陆公网对外服务适用时做备案评估，内部应用优先私网。中国大陆网络到各外部合法源、员工到候选地域分别测 RTT、失包、下载吞吐及工作日 p95，无证据前不写服务承诺。 [个人信息保护法](https://www.samr.gov.cn/wljys/gzzd/art/2023/art_3ef1e889c1e644d4b65b5f5c7f432386.html) · [网信办跨境规定](https://www.cac.gov.cn/2024-03/22/c_1712776611775634.htm) · [备案说明](https://help.aliyun.com/zh/icp-filing/basic-icp-service/support/for-the-record-process-faq)

### 基础设施月费模型

2026-12-08 核价及估算，单位人民币 CNY/月。大陆候选均按 Linux、730 小时/月、单地域、按月续费预算；20–200 GB 文件，30–600 GB 下行，30–300 GB 快照/备份。费用为规划区间，正式 ECS/RDS 地域版本、VPC/VPN、PITR、请求、跨区、归档恢复、税及优惠需服务商账单计算器。云计算、RDS 与备份下列区间为估算。对象存储按官方 OSS 标准 LRS 示例 ¥0.12/GB/月估算；下行按约 ¥0.50/GB 做忙时规划参数。VM 绑定固定带宽或在合约内流量抵扣时对应部分不重复计费。 [ECS 公开价格](https://ecs-buy.aliyun.com/price) · [大陆轻量 VM](https://www.aliyun.com/product/swas) · [RDS PostgreSQL](https://www.aliyun.com/product/rds/postgresql) · [OSS 计费](https://help.aliyun.com/zh/oss/billing-overview) · [OSS 产品定价](https://www.aliyun.com/price/product#/oss/detail)

| 费用项 | 低成本 VM，5–10 人 | 推荐托管，10–30 人 | 托管扩容，30–80 人 |
| --- | ---: | ---: | ---: |
| API + Worker 实例及系统盘 | ¥120–300 | ¥220–600 | ¥500–1,400 |
| PostgreSQL（自管或托管，含数据库盘估算） | 自管，盘 ¥20–80 | 入门托管 ¥250–800 | 高可用/更大实例 ¥600–1,800 |
| 私有文件 20 / 50 / 200 GB | ¥2.40 | ¥6 | ¥24 |
| 下载 30 / 150 / 600 GB 外网折算 | ¥0–15 | ¥0–75 | ¥0–300 |
| 快照、备份与基础监控估算 | ¥10–60 | ¥30–150 | ¥100–450 |
| 合计（取整，未含另购 VPN、计量请求及税） | **¥152–457** | **¥506–1,631** | **¥1,224–3,974** |

公司内网加购设备时，以一台 ¥4,000–10,000 的设备 36 月摊销 ¥111–278/月，存储、UPS、电费、网络与备份介质暂以 ¥100–450/月估算，合计约 ¥211–728/月另加运维工时；复用已有主机则重算增量。两类方案均另测域名/接入、身份订阅、日志留存和容量超出。新加坡区域的官方低成本云参照可使用 AWS Lightsail 公开包价，附带流量、快照和数据库服务各有约束；对中国员工的跨境链路、数据权、备份、流量超额核验前不作为默认选址。 [AWS Lightsail 公开价](https://aws.amazon.com/lightsail/pricing/)

并发是测试目标。试点 10 人、5 同时查询、1 采集、2 排队导出；共享 30 人、15 同时活跃、2 个有权采集及 4 排队导出；扩容 80 人、30 同时活跃、4 采集及 8 排队导出。分别以 10 万/50 万/100 万合成记录负载演练，查询 p95 目标 800 ms，导出排队回执 p95 2 秒，50 万行 CSV 或 XLSX 按基准 10 分钟内完成或显示可查询状态。先调索引、连接池、每员工公平队列、行/字节上限、Worker CPU/内存、临时盘及下载速率，再扩 CPU 或独立 Worker；隔离出口限速和交互资源。扩 Worker 仍在统一租约、唯一预算及唯一权威 PG 下工作。

### 从 DEV_LOCAL 演进

1. 原 Windows 启动器、SQLite、本地权限和历史保留。建立合成数据、Unix/Windows 各一套测试的持久层契约，定位 `sqlite3`、`BEGIN IMMEDIATE`、SQLite 触发器/PRAGMA 和跨库绑定。以等价 PostgreSQL 事务、唯一约束与锁保证预算、租约、幂等、审计；SQLite 仍供本机开发。
2. 仅用合成材料在隔离候选环境验证员工/角色、切换 API、Worker 常驻、负载、导出、备份、故障恢复与源出口；验证多员工使用同一数据库 API，无任何客户端直接网络写 SQLite。
3. 待批准地域、数据、留存、备份和费用后，在本机获权副本上演练迁移，按表和稳定 ID 对齐哈希/记录数、未完成任务、权利修订、状态及费用余额；真实受限数据仍留在原位置。正式切换在一次停写窗口停领取、结算或保存原在途状态，冻结旧写入，确认单主及回退路径再切换；切换后以回执与抽样双核验，不允许双主或重复派发旧请求。
4. 工期粗估 15–26 工程人日，其中持久层/迁移 5–9，身份/网络/运维与恢复 4–7，导出复用 4–7，负载/切换演练 2–3。数据量、权限部署差异和真实审批等待另计。此阶段为独立后续，不成为 SG 本机闭环的前置。

## 9. 每位员工的受控导出

现有 `api/management_routes.py`、`management/service.py` 管 `/v1/exports*`，有创建、本人所有权、国家筛选、Review/Sales 独立角色、幂等、历史与下载复验。当前虽返回 202，`service.export` 仍在请求内生成临时 CSV，删除临时文件，下载重新投影核摘要。Review 仅 admin/researcher，Sales 仅 admin/sales。CRM `/v1/crm/exports*` 当前有限行/字节 CSV，由 `verdantrock_crm/service.py` 按角色、归属及销售许可控制；生成和下载为写角色范围。即使各页面可查询，所有员工都可在授权范围内导出、XLSX、大批量后台、并发下载仍缺实证和功能。D1.4B 的历史 Windows 正向限隔离 ACRA Review，不能用来验收所有角色。 [导出功能台账](../../coverage/FEATURE_REGISTER.md) · [D1.4B](../d-series/D1_4B_ACCEPTANCE.md)

**实施原则**为同一个导出授权、作业和下载契约，扩展现有 `EXPORT-*` 与 `CRM-EXPORT`；旧 `results/export`、CRM 路由和任何桌面保存适配须经同一服务，未迁移旧路径继续只允许适用的隔离诊断或禁止员工业务访问。保留 Review、Sales、CRM 的目的权限；给每个正式员工角色开放其 **当前获权的可导出视图**，包括只读员工有资格的字段。导出权限为有效员工与会话、可读行（国家/部门/客户归属）、目的、字段及来源许可证的交集。作者可查询本人历史与状态，管理员按审计权限看必要元数据。

1. 重用现有筛选、幂等、工单和原生下载能力。结合授权编译规范化查询，申请回执记录版本、行范围、过滤器及字段清单。提交返回可查询作业 ID，由现有 Worker 领取。每个工单有队列、处理中进度、已完成、失败、取消、撤权和到期状态；采用一致快照和分块输出，不持长写锁。配额受行数、字节、并发和下载速率约束，异步作业重复领取不得重复生成或向员工显示假成功。
2. CSV 继续维护公式注入防护、UTF-8/Excel 打开体验及转义；XLSX 采用 BSD-2-Clause XlsxWriter 常量内存写法，用户文本显式按字符串、关闭自动公式/链接，UEN、电话及前导零保持文本。达到工作表上限做分卷或请求缩小范围并给出反馈。通过受控私有临时产物和清理机制处理失败和孤立文件。 [XlsxWriter 官方仓](https://github.com/jmcnamara/XlsxWriter)
3. 作业读取和文件交付阶段分别重核员工、行范围、来源、保留期限、用途及字段权限。许可证允许短暂交付时可保留加密短期文件，权限变更后吊销并清除；不允许缓存的产品沿用受控重算或拒绝。下载由已认证 API 传输或按当前权利发短时凭证，下载、内容摘要、字节/行数、操作员工、时间、范围、字段、状态和失败原因记审计，不落业务原文或签名 URL。
4. 验收包含两个普通员工和一个管理员，验证同一筛选在两格式的结果一致、授权与无权字段隔离、越权下载与旧入口阻断、并发查询/采集/导出、重复提交、到期、撤权、进程重开继续读回、大文件断流、Excel 公式与前导零、原生保存与历史。确认 Windows 桌面不因云部署而失去合法下载能力。并发和大文件目标以第 8 节为准。

## 10. 验收记录及范围

| 检查 | 结果与依据 |
| --- | --- |
| LA01-E01 项目审查及裁决 | PASS。按 AGENTS、交接、正式验收、架构导航、契约/治理、Accepted 基线、已归档演进、唯一功能源及现行配置比对。功能 ID 由 `features.json` 关联。 |
| LA01-E02 公开资料核实 | PASS（资料层）。公开数据许可、产品、目录与价格均列出处；第三方合同项保持 UNKNOWN。直接访问 GitHub API 的 PowerShell 请求出现 TLS/认证错误，改由网页读取官方仓、发布页及文档。未锁定最终依赖构建，也未下载真实数据文件或测试数据 API。 |
| LA01-E03 文档归档、登记和覆盖 | 工作区首次检查受历史临时目录和模板的读取限制，Node 子进程返回 3221225794。使用批准的项目检查环境重新运行 `scripts/check-feature-coverage.ps1 -Render`，归档及任务位置检查通过，21 项覆盖测试通过，登记校验零错误。覆盖工具记录 166 个功能、2,035 个控件、247 个 API 操作、440 份需求文档，`business_acceptance=false`。只登记路线和需求追溯，原功能状态沿用。 |
| LA01-E04 真实联合运行、授权去向与例行 CRM | BLOCKED / NOT RUN，缺新增来源/字段/去向权限与真实两批证据。本轮仅保留原始 R18–R21 证据。 |
| LA01-E05 Windows 真机、员工导出、共享部署 | NOT RUN。无本轮产品变更，无新版本或数据迁移；报表范围、备份并发与恢复为后续验收。 |

变更限于本报告、`docs/HANDOVER.md`、验收 catalog/派生索引以及功能登记和派生文档。未编辑业务源码、运行配置、依赖、API、数据库、Owner、权限、Scheduler 或账本。未新增 ACRA 真实调用、触发原队列、下载真实采集样本、购买产品、注册第三方帐号、发送咨询、上传业务数据或部署云资源。原各库及用户未跟踪工作成果未操作。技术评估以可实施路线为结束条件，正式来源启用、业务写入、云迁移、预算额度与 Release 保持独立决定。
