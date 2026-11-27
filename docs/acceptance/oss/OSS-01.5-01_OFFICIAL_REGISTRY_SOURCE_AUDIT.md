# OSS-01.5.1 官方企业登记数据源审计与接入设计

核验日期 **2026-11-20**（Asia/Shanghai） · 专项验收 **CONDITIONAL**

## 1. 执行摘要

按 OSS-01.1 原范围核对了 **5 个国家、23 个具体产品或交付渠道、27 个 ACRA 名称分片**。形成 **57 条官方证据**和 **13 条项目内证据**，以及 460 条来源与字段核查、4,600 个用途状态。官方证据包含 35 条可直接核对的公开说明、19 条官方索引摘录及 3 条直接访问返回 403、仅有官方索引摘录的记录。[来源登记](../../oss/evidence/oss_01_5_01/source-register.json) · [证据索引](../../oss/evidence/oss_01_5_01/evidence-index.json) · [权利矩阵](../../oss/evidence/oss_01_5_01/rights-matrix.csv)

ACRA 的 C 分片、27 分片全表及独立 UEN 产品均已定位。SSM 可按订单提供批量 Excel。菲律宾 SEC 公开提供限定额度的编号和付费查询。泰国已定位 DBD 具体登记目录，尚未确认实际资源、交付接口或适用许可。美国 SEC 仅作为申报主体和披露事实的补充来源。本轮真实数据调用、文件下载、企业查询、订阅和费用均为 **0**。各来源运行验证为 **NOT RUN**，所有设计候选保持 `research_only` 或 `disabled`。[验证记录](../../oss/evidence/oss_01_5_01/verification.json)

工作从项目总基线、架构基线、ADR 0004/0005、验收索引与功能覆盖读起，交叉核对了 OSS-01.1、任务 5.1 来源比较和质量报告、OSS 复用规范、LRI-02 及 ACRA 当前代码。历史运行证据的适用范围沿用原报告。[项目总基线](../../../VERDANTROCK_PROJECT_MASTER_PLAN.md) · [架构基线](../../architecture/ARCHITECTURE_BASELINE.md) · [系统架构](../../architecture/SYSTEM_ARCHITECTURE.md) · [数据治理](../../architecture/DATA_GOVERNANCE.md) · [契约](../../architecture/CONTRACTS.md) · [OSS-01.1](OSS-01.1_ACCEPTANCE_REPORT.md) · [OSS 实施规划](OSS-01_IMPLEMENTATION_PLAN.md) · [复用规范](OSS_OPEN_SOURCE_REUSE_POLICY.md) · [来源比较](../lead-collection/TASK5_1_PROVIDER_COMPARISON.md) · [质量报告](../lead-collection/TASK5_1_DATA_QUALITY_REPORT.md)

## 2. P0 新加坡

### 2.1 数据集和字段

ACRA Information on Corporate Entities 为 data.gov.sg 集合 2。名称分片为 A–Z 和 Others，每个分片有独立 dataset ID。历史授权使用的 `d_c0650f23e94c42e7a20921f4c5b75c24` 精确对应 **C**。逐项记录的 27 个官方目录 ID 与项目历史清单的 ID 集合一致。目录给出月度发布，说明部分字段因 Companies Act 第 12(2A) 条相关情形移除。C 和 Others 的 2026-11-16 目录条目分别约 43.8 MB / 141.5K 行及 6.9 MB / 22.4K 行。其余分片仅填写页面可证实的大小与时间，目录数值亦未通过下载实测。[ACRA 集合](https://data.gov.sg/collections/2/view) · [C 分片](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view) · [Others 分片](https://data.gov.sg/datasets/d_300ddc8da4e8f7bdc1bfc62d0d99e2e7/view) · [27 分片 ID 与元数据](../../oss/evidence/oss_01_5_01/source-register.json)

企业登记列说明列出 UEN、名称、类型、状态、登记或成立日期、地址构件、主副 SSIC 代码和描述、主副申报活动。字段标识分为公开列名、元数据列 ID、传输别名三类，现有映射须绑定分片和版本。地址只保留可证实的类型，独立处理境外地址和可能涉及个人信息的地址。旧名称、人员、审计机构等字段在项目范围外；公开列说明没有给出工厂地址、官网或通用企业电话和邮箱。主副 SSIC 字符串及各自描述和分类版本分开保存。申报活动和行业代码只能作为复核线索。[列说明](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view) · [历史实测列名](../lead-collection/TASK5_2_4_ACCEPTANCE_REPORT.md)

独立的 **Entities Registered with ACRA** 数据集为 `d_3f960c10fed6145404ca7b821f263b87`。最新可见目录显示 8 列，约 224.1 MB、约 2.1M 行。覆盖 UEN、签发机构、类型、名称、UEN 状态及签发日、街道与邮编。UEN 签发日只能映射到来源事件日期；这个产品没有 SSIC，也没有能把地址直接定性为注册地址或工厂的字段。[独立 UEN 数据集](https://data.gov.sg/datasets/d_3f960c10fed6145404ca7b821f263b87/view)

### 2.2 可交付协议与历史链路

| 层次 | 已证实范围 | 限制 |
| --- | --- | --- |
| 官方 CSV / 元数据 | 集合列分片 CSV。Dataset Metadata 为 v2 说明，能结合资产时间与列映射进行版本绑定。 | 真实 CSV、内容摘要、每分片列类型和行数都未获取。页面最新时间只能作为发现信号。 |
| Datastore Search | 文档为 JSON；`resource_id` 取正式 dataset ID，列投影 `fields`、精确 `filters`、`q`、`sort`、`limit`（默认 100）、`offset` 及 `_links.next`。 | 既往 409 的确切根因仍未知。Filtered Download 成功的列名不能直接用来证明 Datastore 匹配。 |
| Filtered Download | v1 公开说明列出同一分片的 initiate/poll GET 及 JSON body，包含 `columnNames` 和 EQ/LIKE/ILIKE。文件 URL 由 poll 后给出。 | 服务端接受的列和条件组合逐分片核对。项目内须验证短期 URL 来源、版本、投影、请求上限和大小限制。 |
| Key、限流与费用 | GovTech 公布无 Key、Dev、Prod 对应的每 10 秒 Datastore 4/8/20 次、下载 2/4/10 次；公开 API 免费。 | 细分类别限制与维护状态可能变化；保守限流须复核，并独立受项目授权和预算约束。未创建 Key。 |

[Datastore 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset) · [Filtered Download 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [元数据文档](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata) · [官方限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)

历史任务 5.2.4 的有界实测是 **初始分片元数据 → initiate → poll 三次 → 文件 GET**，合计 6 次 HTTP。Initiate/poll 为 201，文件 200，1,066 字节、9 列、6 行，仅证明当时 C 分片的特定投影和筛选。LRI-02 的六回执候选另有固定顺序 **许可页 → 初始分片元数据 → initiate → poll 一次 → 下载前元数据重核 → 同一 poll 签发的文件 GET**，并自带请求、投影、字节和批准边界。两条历史证据的 HTTP 数量相同，调用构成和权限不同。当前批量执行器代码把集合发现作为可选的独立请求；绑定路径可读取已固定初始 schema，poll 有上限，下载前复核版本与 schema，传输校验同一签发链接及大小。以上分别是历史实测、项目拟议回执和当前静态代码查证。[历史实测](../lead-collection/TASK5_2_4_ACCEPTANCE_REPORT.md) · [六回执范围草案](../lead-collection/LRI-02_AUTHORIZATION_SCOPE.json) · [现有传输](../../../src/verdantrock_leads/b2b_sources/acra/filtered_transport.py) · [批执行器](../../../src/verdantrock_leads/b2b_sources/acra/batch_executor.py)

### 2.3 许可与当前授权

Singapore Open Data Licence v1.0 对获许可的非个人、且有权许可的资料，在履约条件下允许商用、复制、分发及衍生利用。保留可见署名、发布方、数据集名称、访问日期和许可链接；遵守不背书及第三方权利限制。长期保存、内部 CRM、内部共享和受控导出在矩阵中标为 **conditional**，仅说明许可证的可用途径。个人信息不在该许可授予范围；即使许可表述为永久，实际终止后可否保留也不假定。项目当前的本地字段允许清单只有 `company_name`，试点配置列 C/Others、批计划列 A/C，均不扩大实际批准。LRI-02 可信 Owner 签署、来源权利复核与真实执行仍 **BLOCKED**；被保留的原三条投影仅作为原准备范围。历史六回执网络入口仍存在旧双人审批适配限制，不能套用 Single Owner CSV 流程。[SODL v1.0](https://data.gov.sg/open-data-licence) · [ACRA 产品配置](../../../config/acra.yaml) · [批计划](../../../config/acra_batch_catalog.yaml) · [LRI-02](../lead-collection/LRI-02_ACCEPTANCE_REPORT.md) · [授权准备](../lead-collection/LRI-02_OWNER_AUTHORIZATION_REPORT.md)

## 3. P1 马来西亚

| 来源 | 正式交付和字段 | 权利、质量与限制 |
| --- | --- | --- |
| SSM Company Profile | 付费逐企业档案，说明包括名称、注册号、成立日、类型、状态、注册及营业地址和业务性质。 | 公司登记身份来源。个人、财务和股东等额外信息排除。交付渠道、每项价格、发布节奏及合同条款仍待核验。 |
| Company Listing A–D | 定制 Excel，A 提供基本公司资料、注册和营业地址及业务代码，B 包含负责人/股东等信息，C 为财务扩展，D 为抵押等信息。公开标价 RM20 处理费（24 小时内最多 5 次搜索）及 RM3/家公司，另计服务费和服务费的 8% 服务税。 | A 的逐列布局、具体编号/状态/日期、规模、更新、确切 API/Pagination 均待确认。只有 A 进入最小采购需求比较；B–D disabled。 |
| CBID | SSM 官方索引说明可申请并包括营销场景类型；本轮未能直接取得完整页。 | 报价、精确字段、交付、CRM 留存及导出合同条件未知。 |
| e-Info、MYDATA-SSM、SSM SAFEDATA、SSM Search | SSM 明示的商业交付渠道，底层产品可来自 SSM。 | 渠道不是新增法人登记权威；未确认各渠道 API、转授权、产品费、更新 SLA 或批量条款。 |
| CIDB IBS、Orange e-Book | 官方行业计划与目录，列示承包商及供应商/制造商类别。SSM BizCodEX 提供官方代码对照线索。 | 未读取实际名录；无实测工厂字段、API、合法批量方式或再利用授权。IBS 生产亦可能在现场，目录角色和代码均不能确认具体地址、法人或预制混凝土实际产能。 |

SSM 法人身份与 CIDB 行业/认证观察分开处理。产品可以按订单购买，仅能说明有交付机制；内部线索、长期留存、员工共享、衍生评分、CSV 和 CRM 必须审阅实际合同。CIDB 门户条款没有为这些用途提供足够授权依据。[SSM 公司资料和批量产品](https://www.ssm.com.my/Pages/Product/Company-Information.aspx) · [CBID 索引](https://www.ssm.com.my/Pages/Product/Corporate-and-Business-Information-Data-%28CBID%29.aspx) · [IBS](https://www.cidb.gov.my/eng/ibs/) · [Orange e-Book](https://smart.cidb.gov.my/orange-e-book) · [CIDB 条款](https://smart.cidb.gov.my/terms)

## 4. P1 菲律宾

SEC API Marketplace 的免费 **SEC Number** 产品按已知编号核验，每日 10 次。官方索引技术说明显示编号、名称、批准日期、执照和注册状态；不支持把该额度用作全库发现。付费 **Company Information Lookup** 有 9 项 API，PHP 10,000/100 次/年、PHP 50,000/1,000 次/年；到额度后按订阅条款续约。官方索引可见按 `sec_no`、公司类型和状态，以及 Company Name 的 `company_name` 包含式查询和页参数；地址只做未定型观察。实际页长、结束标记、数据范围、并发限制、字段合同及批量能力均待核实。eSECURE、订阅协议及访问令牌只作为官方文档信息，本轮未开通。AFS/GIS 材料可能含个人和受限内容，排除处理。[SEC API Marketplace](https://portal.sec.gov.ph/home/) · [官方证据 PH-DOC、PH-NAME、PH-SUB](../../oss/evidence/oss_01_5_01/evidence-index.json)

两份 API PDF 和 Request for Company Listing/Registration 官方页面直接访问均返回 **403**；仅使用已看到的官方索引，停止进一步读取。企业名单/登记资料申请的交付格式、价格和留存合同不能确认。没有将订阅人隐私说明视为企业数据 CRM、CSV 或长期保存授权。免费编号适合核验已知 ID；付费名称查询是受限候选发现，名单交付研究 **BLOCKED**。[公司名单服务](https://www.sec.gov.ph/other-services/request-for-company-listing-registration/) · [权利矩阵](../../oss/evidence/oss_01_5_01/rights-matrix.csv)

## 5. P1 泰国

Open-DBD 发布侧目录 `dataset_11_03` 与 DGA 的 `dataset_11_0313` （Data Key `3960314e-eef5-4be6-b63e-8f3e982460e4`）同为 DBD 登记摘要的相关目录证据。DGA 条目列 JSON、实时更新声明、BDEX 链接和 Open Data Common 标签。八项摘要包含法人登记号、状态、类型、资本、泰/英名称、总部地址、设立日和登记宗旨。公开摘要没有行业代码，登记宗旨和实际主营业务、总部和工厂分别保留。当前直接页面无法显示资源预览；真实 REST 数据接口、鉴权、分页、过滤、文件版本和大小、批量方式及适用许可证条款 **UNKNOWN**。[Open-DBD](https://opendata.dbd.go.th/sv/dataset/dataset_11_03) · [DGA 目录](https://data.go.th/en/dataset/dataset_11_0313)

旧 `juristic` 条目 Data Key 为 `401baf4b-20eb-4381-9af9-86258747050a`，2021 年元数据写日更、标 Creative Commons Attributions，未确认版本及当前可交付资源。DBD DataWarehouse+ 提供登记和财务查询界面，批量 API 未证实。CKAN 目录、旧条目、DGA 一般许可，以及 BDEX 实际资源四者需分别核验。TH 具备继续核验的官方身份材料，运行验证和内部 CRM 权利均未取得。[旧 juristic 条目](https://data.go.th/th/dataset/juristic) · [DGA 一般许可](https://data.go.th/en/pages/dga-open-government-license) · [DBD DataWarehouse+](https://datawarehouse2.dbd.go.th/)

## 6. P2 美国 SEC

EDGAR Company Submissions 与 XBRL 为 SEC 披露产品，官方公开 REST JSON 无需 API Key。Submissions 使用十位含前导零的 CIK、当前和历史名称、交易所/代码、申报历史；近期历史覆盖至少一年或 1,000 件（取较多），较早数据按链接文件与日期范围交付。XBRL 支持公司事实、概念和期间帧。官方说明通常分别在一秒内和一分钟内更新，批量 ZIP 通常美东约凌晨 3 时生成。未请求任何结果或 ZIP。Fair Access 要求识别性 User-Agent 和联系信息，整体访问上限 10 次/秒。SEC 官方 FAQ 说明政府创建资料与 EDGAR 公开申报可复用，针对拟用字段仍须检查第三方权利、个人信息、用途及员工共享。CIK 作为披露来源标识保留；各州法人身份、美国全国企业覆盖及工厂能力均需独立来源。[EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) · [Fair Access](https://www.sec.gov/about/developer-resources) · [SEC 再利用说明](https://www.sec.gov/about/webmaster-frequently-asked-questions)

## 7. 权利、质量与字段对照

| 来源组合 | 商业、CRM 和衍生使用的审查结果 | 数据质量的文档级判断 |
| --- | --- | --- |
| ACRA | 获许可非个人字段的商业利用、内部留存/共享、CRM、CSV 及衍生分析可按 SODL 条件取得；个人信息在 SODL 下 `denied`，终止后保留 `unknown`。项目生产门禁仍关闭。 | UEN 是强身份线索。月更和名称分片明确；当前有效率、重复率、生产关联及各列完整率未测。 |
| SSM / CIDB | 付费字段查看 `conditional`，所列再利用用途及终止后保留 `unknown`。CIDB 公开页面只能支持目录存在判断。 | SSM 母机构证明登记来源，CIDB 只给行业目录/认证线索；厂址、准确率、重叠率未知。 |
| SEC 菲律宾 | 订阅查看取决于实际协议。企业响应的 CRM/长期保存、导出和衍生权利 `unknown`；名单交付核验 `blocked`。 | 已知编号为点核验；名称搜索、全部覆盖、重复和更新质量未实测。 |
| DBD 泰国 | 资源级许可和实际交付链尚缺，全部商业/留存相关用途 `unknown`。 | 官方登记摘要支持身份设计，实时只为目录陈述；字段、覆盖范围、更新及重复均未实测。 |
| SEC 美国 | 对合格公共披露信息的复用为 `conditional`；其他受限字段、个人数据处理和终止后保留按具体来源验证。 | CIK 稳定指向申报主体，行业/设施及全国身份覆盖不可从其推出。 |

权利矩阵逐来源逐字段逐用途区分 `permitted`、`denied`、`conditional`、`unknown`、`blocked`。本轮审慎记录 177 个 `conditional`、34 个 `denied`、3,809 个 `unknown`、580 个 `blocked`，无无条件许可结论。`blocked` 包括文档访问阻断和该产品无此字段导致的不可适用；行内列明原因。字段列另区分已说明、未提供、付费交付、需授权和未知。没有数据样本，因此填充率、重率、匹配准确率、业务转化和生产 SLA 均为 **NOT RUN** 或 **UNKNOWN**，未打分。[权利矩阵](../../oss/evidence/oss_01_5_01/rights-matrix.csv) · [字段映射](../../oss/evidence/oss_01_5_01/field-mapping.json)

## 8. 现有架构内的按国接入设计

1. **Country Source Router / Multi-Provider Planning** 按国家、用途、发布机关、发行产品及实体粒度选择候选。每候选的 `ProviderManifest` 草案有 15 项必要属性，区分上游 API 版本与本项目 `adapter_api_version`。ACRA 27 个分片各自绑定精确 `dataset_id`；其他尚缺精确资产 ID 的候选保留空值、禁止排队。按 `DatasetProfile` 固定发行时间、schema、输入摘要、字段契约及版本；发行变化、权限过期或未识别分页状态应要求重新规划，不自动拓宽范围。泰国发布端和镜像只追溯为同一潜在研判对象，不创建两个路由入口。
2. **QueryScope / ExecutionContext** 使用现有 `registry_filter` 和 `industrial_filter` 能力；已知 ID 核验与行业发现分开，SEC 披露在有相应契约和正式授权之前仅作为研究记录。现有 Worker 经审批绑定授权范围、允许字段、预算、费率、收集目的和入库目标。预算前置预留、每次发送围栏、回执和 UNKNOWN 原 Key 均走原有路径。当前 Python `ExecutionContext`/ `ResultEnvelope` 的可用范围按实际接线确认，架构契约名不等同于所有候选都已实现。现有离线 reservation 不能证明真实发送权限。
3. **SourceObservation / ResultEnvelope / SafeReceipt** 按源保存国家、发布机关、产品、资产及来源记录、自原始列/JSON 路径、带时区的观察时间、发布版本、许可和用途依据。采集计划、索引与普通回执使用安全摘要，不打印或保存凭证、签发的下载 URL、查询串、实际行或个人字段。发送失败和未知回执沿用现有审计；禁止直接重试形成第二套执行入口。
4. **EnterpriseDTO、RightsGrant 与质量** 现有实体枚举仅 `legal_entity`、`branch`、`facility`、`place`。公司集团保留为经证据支持的关系，登记事实优先保留在来源观察；现有 facts 允许清单中的名称、地址、行业等经用途审核后才投影。注册号和行业代码按字符串，保留前导零、发布机构、代码体系和主副位。设计矩阵的 `conditional`/`blocked` 不映射为运行 `permitted`，未解决时用当前模型 `unknown` 或 `contract_required` 并禁止执行。质量续验复用 `ProviderQualityProfile`；实体识别、人工复核和 BusinessIngress 维持正式权威。

注册地址、营业地址、总部、生产设施及地图地点各有来源语义。集团/分支/厂址必须具备明确的对象和关系证据；同名、同代码、同地址、工业目录角色与 POI 均只作候选线索。企业联系人需符合独立批准的字段与用途，完全不从本轮研究导入正式客户库。[ADR 0004](../../architecture/adr/0004-country-router-and-provider-contract.md) · [ADR 0005](../../architecture/adr/0005-enterprise-master-and-rights.md) · [实际 DTO 和 RightsGrant](../../../src/verdantrock_leads/b2b_sources/models.py) · [Worker 执行上下文](../../../src/verdantrock_leads/worker/runtime.py) · [质量配置](../../../src/verdantrock_leads/api/quality_profiles.py)

## 9. 接入顺序与验收

| 优先级 | 可推进的下一步设计条件 | 本轮状态 |
| --- | --- | --- |
| P0 SG | 用 C 的精确版本、最小投影、许可证据和已存在的管控确认作为样板；在 LRI-02 可信批准及目标/写入范围解决后才考虑受控验证。其他 26 分片逐一从元数据和独立范围开始。 | 目录/设计核验完成，实际权限 **BLOCKED**，新运行 **NOT RUN** |
| P1 MY | 向 SSM 确认 A 包交付字典、税费及用途、保存和导出条件；CIDB 单独核对工业目录权利。 | 条件与交付文档已查，合同和字段 layout **UNKNOWN** |
| P1 PH | 用负责人批准的后续官方支持渠道澄清协议、名称分页和名单交付；当前先限定已知 SEC Number 用例。 | 三处资料直接访问 **BLOCKED**，其余同本表范围 **NOT RUN** |
| P1 TH | 核实精确 BDEX/资源标识、允许访问的技术说明、字段和许可版本，同步确认目录关系。 | 目录核验完成，交付和权利 **UNKNOWN** |
| P2 US | 将 SEC 披露纳入身份补充设计，待单用途许可复核后再决定软件接线；各州登记独立研究。 | 公开文档定位完成，实际验证 **NOT RUN** |

**验收结论为 CONDITIONAL。** 五国官方来源、技术能力、适用权利和架构设计完成文档层核对；外部条款/接口限制详见上表。提供保守设计与独立证据，后续运行和上线必须具备现有项目正式授权。

## 10. 工作区与交付验证

起始分支 `main`，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`，3041 tracked、1507 untracked，暂存区为空。仅新增本报告和独立证据。使用字节摘要核对原有工作区与已列入基线的数据库文件完整性；未连接数据库。正式报告保留负责人指定文件名及 `docs/acceptance/oss/` 唯一正文，本轮只允许新增文件，目录维护源、索引和覆盖数据保持原字节。验收位置、文档分类、JSON/CSV 关系、相对链接和最终 Git 状态见验证文件。[工作区起始快照](../../oss/evidence/oss_01_5_01/before.json) · [最终验证](../../oss/evidence/oss_01_5_01/verification.json)
