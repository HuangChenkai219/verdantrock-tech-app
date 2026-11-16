# Task 5.1 数据供应商比较报告

核查日期：2026-10-12。仅查阅官方产品、API 和条款页面；没有开通试用、创建供应商账户、查询企业 API 或购买服务。表中的许可结论仅对应列明产品/目的，不能互换产品合同。所有新来源目前 disabled；任何许可未知、合同待确认或用途被禁止均不能进入正式企业库。

## 选型评分

权重：行业 30%、企业身份/资料 20%、商用与 CRM 权限 20%、目标国家 15%、API 10%、成本 5%。每项 0–5，由官方能力描述和项目需求作人工选型判断；不是实测覆盖率或准确率。unknown 不计作零分：显示已知证据下限及把未知项设为满分的理论上限，不能按区间上限排名。已知权限存在适用边界时同样须字段审核。公开营销材料只支持功能宣称，不支持许可。

| 来源 | 选型分区间 | 未知项 | 证据权重 | 可立即接入 |
| --- | --- | --- | --- | --- |
| ACRA corporate entities / data.gov.sg | 68.0–68.0 | 无（仍有字段/接入审查） | 100% | 否 |
| Kompass EasyBusiness / contracted data API | 46.0–86.0 | rights, countries, cost | 60.0% | 否 |
| OpenCorporates paid corporate API | 39.0–74.0 | rights, countries | 65.0% | 否 |
| Foursquare ordinary Places API PAYG | 28.0–43.0 | countries | 85.0% | 否 |
| Foursquare enterprise Places data authorization | 0–100.0 | industry, identity, rights, countries, api, cost | 0.0% | 否 |
| D&B Hoovers / Direct+ (separate product contracts) | 34.0–84.0 | rights, countries, api, cost | 50.0% | 否 |
| UK Companies House company data / API | 43.0–63.0 | rights | 80.0% | 否 |
| Malaysia CIDB IBS / Orange e-Book official industrial directory | 45.0–70.0 | rights, cost | 75.0% | 否 |

## 最多三个后续调查对象（项目判断）

1. **ACRA / data.gov.sg**：先验证新加坡法人身份、UEN、SSIC、登记地址。低成本且许可边界较清晰；不能补足联系方式或证明登记地址是工厂。仅使用开放许可覆盖的非个人字段并署名。建议新授权后 1 次、≤20 条的有界身份试点。[企业集](https://data.gov.sg/collections/2/view)、[开放许可](https://data.gov.sg/open-data-licence)、[API](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)。
2. **Kompass 合同数据产品**：调查制造商/产品分类及公司业务联系方式、MY/SG 样本；先取得 API、B2B、内部 CRM、CSV、终止后保留的书面授权。不得用网页机器人替代订阅数据授权。[产品](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/)、[CRM/API](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/crms-apps/)、[条款](https://us.kompass.com/l/terms-of-use)。
3. **Malaysia CIDB IBS / Orange e-Book**：官方预制构件制造商与经销商分类较贴近业务；先询问获许可的小型结构化资料及当前认证状态。公开可浏览不等于批量复用或长期 CRM 权利，当前不采集目录企业/联系方式。[IBS](https://www.cidb.gov.my/eng/ibs/)、[Orange e-Book](https://smart.cidb.gov.my/en-GB/orange-e-book)。

## 关键许可核查

- **OpenCorporates**：自助商业 API 是有期限的内部许可；`restricted_for_marketing` 为 true 的记录不得营销。免费网页个人用途/符合条件的开放 API 不能直接替代专有商业 CRM 授权。公开 Essentials £225/月、500 次/月、200 次/日；MY/SG 数据和终止后保存权仍需确认。合同的 Confidential Information 删除条款不能泛化为全部 API 字段删除规则。[许可](https://opencorporates.com/legal/licence/)、[2026-09-09 自助条款](https://opencorporates.com/legal-information/self-service-api-terms-of-service/)、[价格](https://opencorporates.com/pricing/)。
- **Foursquare 普通 API**：PAYG 条款 §2.5.4 明确禁止利用 Places Data 联系企业作为潜在客户，本项目目的不适合。企业数据合同是另一产品，EULA §4.2 要求订阅明确授权 lead generation；必须重新核实新 API/交付方式所适用合同，不能沿用开放数据产品或旧 API 权利。[PAYG](https://foursquare.com/legal/terms/apilicenseagreement/)、[企业 EULA](https://foursquare.com/legal/terms/eula/)、[当前 API](https://docs.foursquare.com/fsq-developers-places/reference/place-search)。
- **Kompass**：当前条款列有 prospecting、CRM 和合约导出服务，但权限仍随方案、地区、用户、额度变化；批量导出 enriched mobile phones 有限制。订阅账户个人资料保留 6 个月不能解释为客户导出数据的 CRM 保留权。[条款](https://us.kompass.com/l/terms-of-use)。
- **D&B**：Hoovers、Direct+、Hoovers Everywhere 不能混为一种许可。核查到的 Everywhere 条款规定终止时销毁复制/提取信息；不能把该条款直接套用到其他合同，也不能假定其他合同无限保留。[Essentials 产品](https://www.dnb.com/content/dnb-marketing-website/language-masters/en_gb/home/products/hoovers-essentials.html)、[Everywhere 条款](https://hoovers-everywhere.dnb.com/Terms.html)。
- **英国 Companies House**：官方基础月度数据和 API 存在，覆盖英国；本轮未完整核实具体 dataset 的复用许可，保守标 unknown，不因政府公开网站而授予字段保存权。当前 MY/SG 试点不选它。[数据产品](https://www.gov.uk/guidance/companies-house-data-products)、[API](https://developer.company-information.service.gov.uk/)、[限流](https://developer.company-information.service.gov.uk/developer-guidelines/)。
- **工业园官网反例**：JTC 网站条款允许个人非商业下载，商业复用/信息检索存储须事先书面同意；本轮未将其作为开放企业目录接入。[JTC 条款](https://www.jtc.gov.sg/terms-of-use)。

## 统一评估表（逐产品）

每项 unknown 都保留待商务/技术确认状态。以下完整字段与 `config/b2b_providers.yaml` 一致，供后续采购审核使用。

### ACRA corporate entities / data.gov.sg

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://data.gov.sg/ |
| 官方 API 文档 | https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset |
| 国家 | SG only |
| 企业数据类型 | Legal entity, UEN, registration status, registered office, SSIC |
| 制造商 | SSIC activity may include manufacturers; actual production requires independent evidence |
| 工厂/设施 | No physical factory guarantee |
| 混凝土/建材筛选 | SSIC and activity descriptions; map local classification first |
| 官网 | Not in verified 53-column entity dataset |
| 公开业务电话 | Not in verified dataset |
| 通用邮箱 | Not in verified dataset |
| 批量查询 | Monthly CSV; bounded datastore search API |
| 商业内部使用 | permitted |
| B2B 开发 | permitted |
| 长期 CRM | permitted |
| CSV | permitted |
| 保留/删除 | Eligible nonpersonal licensed fields: perpetual licence, attribution/date required; personal data and unlicensed third-party rights excluded |
| 收费/公开价格 | Open data free |
| 试用 | Public API testing possible without key; production key recommended |
| 更新 | Monthly collection; verified dataset September 2026 |
| 当前许可状态 | research_only_disabled |

待确认：Confirm each field is covered; exclude personal data；Validate concrete/precast SSIC mapping and registry-to-facility links；No contact acquisition permission inferred。

官方依据：[资料 1](https://data.gov.sg/collections/2/view), [资料 2](https://data.gov.sg/open-data-licence), [资料 3](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset), [资料 4](https://data.gov.sg/datasets/d_300ddc8da4e8f7bdc1bfc62d0d99e2e7/view)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | 2.0 | Activity classification useful; registration does not prove production [依据](https://data.gov.sg/collections/2/view) |
| identity | 4.0 | Official UEN/name/status/address, no contacts [依据](https://data.gov.sg/collections/2/view) |
| rights | 4.0 | Perpetual commercial reuse for licensed nonpersonal information only [依据](https://data.gov.sg/open-data-licence) |
| countries | 3.0 | SG strong; MY absent [依据](https://data.gov.sg/collections/2/view) |
| api | 5.0 | Official REST search/filter API [依据](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset) |
| cost | 5.0 | Free open data [依据](https://data.gov.sg/open-data-licence) |

### Kompass EasyBusiness / contracted data API

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://www.kompass.com/ |
| 官方 API 文档 | https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/crms-apps/ |
| 国家 | Global product; exact MY/SG subscribed coverage unknown |
| 企业数据类型 | B2B companies, activities, products, professional contacts |
| 制造商 | Yes, manufacturing directory |
| 工厂/设施 | Some industrial company data; facility granularity contract dependent |
| 混凝土/建材筛选 | Detailed activity/product classification |
| 官网 | Product claims company websites |
| 公开业务电话 | Business phones advertised; quality unverified |
| 通用邮箱 | Emails advertised; generic inbox vs named-person unknown |
| 批量查询 | Licensed export credits and CRM options; automated site robots prohibited |
| 商业内部使用 | contract_required |
| B2B 开发 | contract_required |
| 长期 CRM | contract_required |
| CSV | contract_required |
| 保留/删除 | Export and internal use bounded by subscription; post-termination CRM retention unknown; enriched mobiles have bulk-export restriction |
| 收费/公开价格 | Subscription/export credits, quote |
| 试用 | Site advertises 14-day trial; current eligibility and dataset scope require confirmation |
| 更新 | Regular updates advertised; per-record SLA unknown |
| 当前许可状态 | research_only_disabled |

待确认：Written B2B prospecting + API + internal CRM + CSV rights for MY/SG；Retention after cancellation, deletion and derived evidence rights；Generic business email filter and manufacturer/factory distinction；Trial/export costs and overage disabled。

官方依据：[资料 1](https://us.kompass.com/l/terms-of-use), [资料 2](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/), [资料 3](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/crms-apps/)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | 4.0 | Manufacturing/product filters align with demand [依据](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/) |
| identity | 4.0 | Company and professional contact product [依据](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/) |
| rights | unknown | CRM/export offered; exact contract and retention unverified [依据](https://us.kompass.com/l/terms-of-use) |
| countries | unknown | MY/SG coverage not independently measured [依据](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/) |
| api | 3.0 | Official custom CRM/API offering, detailed schema gated [依据](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/crms-apps/) |
| cost | unknown | Quote and credits unknown [依据](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/) |

### OpenCorporates paid corporate API

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://opencorporates.com/ |
| 官方 API 文档 | https://api.opencorporates.com/documentation/API-Reference |
| 国家 | Many jurisdictions; MY/SG current fields and freshness must be checked |
| 企业数据类型 | Legal company, registration number, jurisdiction, address, industry codes, links and provenance |
| 制造商 | Industry codes may include manufacturers |
| 工厂/设施 | Registry address is not factory evidence |
| 混凝土/建材筛选 | Industry code filter where covered |
| 官网 | Not a guaranteed field |
| 公开业务电话 | Not guaranteed |
| 通用邮箱 | Not guaranteed |
| 批量查询 | API quotas by plan; max 5 queries/sec in terms |
| 商业内部使用 | contract_required |
| B2B 开发 | contract_required |
| 长期 CRM | contract_required |
| CSV | contract_required |
| 保留/删除 | Fixed-term internal licence; restricted_for_marketing records prohibited for marketing; post-term retention needs written confirmation |
| 收费/公开价格 | Essentials GBP225/month or GBP2250/year; 500 calls/month and 200/day (public page) |
| 试用 | Free API intended for qualifying open/public-benefit reuse; not assumed valid for proprietary corporate CRM |
| 更新 | Registry/jurisdiction dependent timestamps |
| 当前许可状态 | research_only_disabled |

待确认：MY/SG coverage and industry code completeness；Exclude restricted_for_marketing records；Explicit prospecting, CRM export/retention/derived data grant; disable surge charges。

官方依据：[资料 1](https://opencorporates.com/legal-information/self-service-api-terms-of-service/), [资料 2](https://api.opencorporates.com/documentation/API-Reference), [资料 3](https://opencorporates.com/pricing/), [资料 4](https://opencorporates.com/legal/licence/)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | 2.0 | Registry codes weak physical manufacturing evidence [依据](https://api.opencorporates.com/documentation/API-Reference) |
| identity | 4.0 | Registration identity/provenance rich [依据](https://api.opencorporates.com/documentation/API-Reference) |
| rights | unknown | Subscription and marketing restriction govern use [依据](https://opencorporates.com/legal-information/self-service-api-terms-of-service/) |
| countries | unknown | MY/SG coverage unknown [依据](https://api.opencorporates.com/documentation/API-Reference) |
| api | 5.0 | Official documented REST API [依据](https://api.opencorporates.com/documentation/API-Reference) |
| cost | 1.0 | GBP225 entry subscription exceeds existing experimental budget [依据](https://opencorporates.com/pricing/) |

### Foursquare ordinary Places API PAYG

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://foursquare.com/ |
| 官方 API 文档 | https://docs.foursquare.com/fsq-developers-places/reference/place-search |
| 国家 | Global POI; target manufacturing coverage unverified |
| 企业数据类型 | Place/POI, categories, location; no legal entity identity guarantee |
| 制造商 | May contain manufacturers; unverified |
| 工厂/设施 | POI is not verified facility |
| 混凝土/建材筛选 | Category/query search, no guaranteed concrete precision |
| 官网 | website response field |
| 公开业务电话 | tel response field |
| 通用邮箱 | No generic email field verified |
| 批量查询 | Per-query limit 50, batch services separate |
| 商业内部使用 | contract_required |
| B2B 开发 | denied |
| 长期 CRM | denied |
| CSV | unknown |
| 保留/删除 | Ordinary API clause 2.5.4 prohibits contacting businesses as prospective customers; no B2B CRM authorization inferred |
| 收费/公开价格 | Official June 2026 rate change: 500 free Pro calls; next tier USD15/1000; field/product eligibility to check |
| 试用 | Free calls do not override purpose restrictions |
| 更新 | API current POI; per-field freshness/accuracy unverified |
| 当前许可状态 | research_only_disabled |

待确认：Confirm contract applicable to new API product; ordinary prospecting denied；Alternative enterprise authorization must explicitly allow lead generation。

官方依据：[资料 1](https://foursquare.com/legal/terms/apilicenseagreement/), [资料 2](https://docs.foursquare.com/fsq-developers-places/reference/place-search), [资料 3](https://docs.foursquare.com/developer/reference/upcoming-changes)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | 1.0 | POI fields weak production evidence [依据](https://docs.foursquare.com/fsq-developers-places/reference/place-search) |
| identity | 2.0 | Place fields lack registry identity [依据](https://docs.foursquare.com/fsq-developers-places/reference/place-search) |
| rights | 0.0 | Explicit ordinary prospecting prohibition [依据](https://foursquare.com/legal/terms/apilicenseagreement/) |
| countries | unknown | MY/SG target coverage untested [依据](https://docs.foursquare.com/fsq-developers-places/reference/place-search) |
| api | 5.0 | Official REST parameters documented [依据](https://docs.foursquare.com/fsq-developers-places/reference/place-search) |
| cost | 4.0 | Public low-volume rates; product caveats [依据](https://docs.foursquare.com/developer/reference/upcoming-changes) |

### Foursquare enterprise Places data authorization

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://foursquare.com/ |
| 官方 API 文档 | unknown / 未核实公开规范 |
| 国家 | Contract dependent |
| 企业数据类型 | Enterprise licensed POI dataset |
| 制造商 | Unknown exact target coverage |
| 工厂/设施 | Unknown facility granularity |
| 混凝土/建材筛选 | Contract dependent |
| 官网 | Contract dependent |
| 公开业务电话 | Contract dependent |
| 通用邮箱 | Unknown |
| 批量查询 | Contract dependent API or data delivery |
| 商业内部使用 | contract_required |
| B2B 开发 | contract_required |
| 长期 CRM | contract_required |
| CSV | contract_required |
| 保留/删除 | Enterprise EULA requires express subscription lead-generation grant; continued use after term prohibited unless authorized |
| 收费/公开价格 | Contact sales |
| 试用 | Unknown |
| 更新 | Contract dependent |
| 当前许可状态 | research_only_disabled |

待确认：Written lead-generation authorization, retention, CRM and CSV；MY/SG industrial facility sample, generic contacts and source provenance。

官方依据：[资料 1](https://foursquare.com/legal/terms/eula/)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | unknown | No authorized target sample |
| identity | unknown | Product fields contract dependent |
| rights | unknown | Express authorization required [依据](https://foursquare.com/legal/terms/eula/) |
| countries | unknown | Contract scope unknown |
| api | unknown | Exact delivery API unknown |
| cost | unknown | Quote unknown |

### D&B Hoovers / Direct+ (separate product contracts)

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://www.dnb.com/ |
| 官方 API 文档 | https://developer.dnb.com/ |
| 国家 | Global product advertised; MY/SG coverage and entitlements unknown |
| 企业数据类型 | B2B company/contact, company identifiers; Direct+ distinct from Hoovers |
| 制造商 | Industry filtering advertised |
| 工厂/设施 | Factory identity not guaranteed |
| 混凝土/建材筛选 | Industry filters advertised; exact taxonomy unknown |
| 官网 | Company data product; scope needs sample |
| 公开业务电话 | Direct business phones advertised |
| 通用邮箱 | Emails advertised; role inbox vs personal unknown |
| 批量查询 | CRM integrations/API product separate subscriptions |
| 商业内部使用 | contract_required |
| B2B 开发 | contract_required |
| 长期 CRM | contract_required |
| CSV | contract_required |
| 保留/删除 | Do not conflate products: Hoovers Everywhere terms require copies/extracts destroyed on termination; Direct+ or Essentials retention unknown |
| 收费/公开价格 | Subscription/credits, quote; no reliable current price extracted |
| 试用 | Product/region dependent; not activated |
| 更新 | Commercial updates advertised; individual fields unknown |
| 当前许可状态 | research_only_disabled |

待确认：Specify product: Direct+ vs Essentials vs Everywhere；B2B + CRM + CSV + post-term retention written grant；MY/SG manufacturing sample, generic contacts; no personal enrichment unless separately authorized。

官方依据：[资料 1](https://www.dnb.com/content/dnb-marketing-website/language-masters/en_gb/home/products/hoovers-essentials.html), [资料 2](https://hoovers-everywhere.dnb.com/Terms.html), [资料 3](https://developer.dnb.com/)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | 3.0 | B2B industry search product [依据](https://www.dnb.com/content/dnb-marketing-website/language-masters/en_gb/home/products/hoovers-essentials.html) |
| identity | 4.0 | Company/contact information advertised, not verified [依据](https://www.dnb.com/content/dnb-marketing-website/language-masters/en_gb/home/products/hoovers-essentials.html) |
| rights | unknown | Product-specific contracts and deletion restrictions [依据](https://hoovers-everywhere.dnb.com/Terms.html) |
| countries | unknown | MY/SG measured coverage unavailable [依据](https://www.dnb.com/content/dnb-marketing-website/language-masters/en_gb/home/products/hoovers-essentials.html) |
| api | unknown | Developer page requires JS; exact endpoint/schema unverified |
| cost | unknown | Quote unknown |

### UK Companies House company data / API

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://www.gov.uk/government/organisations/companies-house |
| 官方 API 文档 | https://developer.company-information.service.gov.uk/ |
| 国家 | UK only; not current MY/SG pilot |
| 企业数据类型 | Company number, registered office, SIC, status, accounts metadata |
| 制造商 | SIC registered activity only |
| 工厂/设施 | No factory proof |
| 混凝土/建材筛选 | SIC can filter, physical manufacturing unconfirmed |
| 官网 | Not guaranteed in company profile |
| 公开业务电话 | Not provided in reviewed basic product |
| 通用邮箱 | Not provided in reviewed basic product |
| 批量查询 | Free monthly CSV snapshot; API key, 600 requests/5min |
| 商业内部使用 | unknown |
| B2B 开发 | unknown |
| 长期 CRM | unknown |
| CSV | unknown |
| 保留/删除 | Crown/open data context; verify dataset-specific reuse notice before granting field permissions; personal data exclusion remains |
| 收费/公开价格 | Basic product and API free |
| 试用 | Free developer registration |
| 更新 | API live registry; bulk monthly |
| 当前许可状态 | research_only_disabled |

待确认：Verify applicable exact dataset licence, attribution and personal-field exclusions；UK outside current pilot and configured seed countries。

官方依据：[资料 1](https://www.gov.uk/guidance/companies-house-data-products), [资料 2](https://developer.company-information.service.gov.uk/), [资料 3](https://developer.company-information.service.gov.uk/developer-guidelines/)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | 2.0 | SIC classification indirect [依据](https://www.gov.uk/guidance/companies-house-data-products) |
| identity | 4.0 | Official registry identity, no contacts [依据](https://www.gov.uk/guidance/companies-house-data-products) |
| rights | unknown | Exact dataset licence not verified this pass |
| countries | 0.0 | No MY/SG domestic coverage [依据](https://www.gov.uk/guidance/companies-house-data-products) |
| api | 5.0 | Documented official REST API [依据](https://developer.company-information.service.gov.uk/) |
| cost | 5.0 | Free basic company product [依据](https://www.gov.uk/guidance/companies-house-data-products) |

### Malaysia CIDB IBS / Orange e-Book official industrial directory

| 核查项 | 结果 |
| --- | --- |
| 官方站点 | https://www.cidb.gov.my/ |
| 官方 API 文档 | unknown / 未核实公开规范 |
| 国家 | MY only |
| 企业数据类型 | Certified IBS manufacturer and supplier/distributor/agent categories; precast product groups |
| 制造商 | Explicit certified manufacturer category |
| 工厂/设施 | IBS production certification useful; verify specific plant/location |
| 混凝土/建材筛选 | Precast Concrete and Blockwork groups; not all six target industries |
| 官网 | Unknown as structured field |
| 公开业务电话 | Public directory displays business phones; bulk rights unknown |
| 通用邮箱 | Displayed emails can be named-person; generic inbox unverified |
| 批量查询 | No public licensed bulk/API specification verified |
| 商业内部使用 | unknown |
| B2B 开发 | unknown |
| 长期 CRM | unknown |
| CSV | unknown |
| 保留/删除 | Official publication is not an open-data licence; permission for systematic reuse/CRM/export and update/retention unknown |
| 收费/公开价格 | Public viewing; licensed data access price unknown |
| 试用 | Public directory; no API trial verified |
| 更新 | IBS page references October 2022 lists; current directory per-record updates unknown |
| 当前许可状态 | research_only_disabled |

待确认：Ask CIDB for licensed small structured manufacturer extract and CRM/CSV rights；Current certification expiry, manufacturer vs supplier flag and plant address；Company-owned role contacts only; retention and updates。

官方依据：[资料 1](https://www.cidb.gov.my/eng/ibs/), [资料 2](https://smart.cidb.gov.my/en-GB/orange-e-book), [资料 3](https://www.cidb.gov.my/eng/)。

| 评分项 | 0–5 | 判断依据 |
| --- | --- | --- |
| industry | 4.0 | Official precast manufacturer certification aligns with target [依据](https://www.cidb.gov.my/eng/ibs/) |
| identity | 3.0 | Manufacturer/supplier distinction; no legal/factory crosswalk [依据](https://www.cidb.gov.my/eng/ibs/) |
| rights | unknown | No verified commercial CRM reuse grant |
| countries | 3.0 | MY coverage; no SG [依据](https://www.cidb.gov.my/eng/ibs/) |
| api | 0.0 | No licensed public API verified [依据](https://smart.cidb.gov.my/en-GB/orange-e-book) |
| cost | unknown | Price of permitted reuse unknown |

## 后续实施关口

首先获得用途、字段、国家、实体粒度、期限、署名、CSV、衍生证据与到期删除约定，再审查凭据和预算并提出单独的小试计划。地图发现、法人核实、公司公开角色联系方式、长期 CRM 权利分别验证。供应商提供 named-person 邮箱或手机不代表本项目可以导入；优先公司总机及公司拥有的通用业务邮箱。官网补充沿用任务 4 的站点授权、身份审核、逐字段证据；不默认公开网站可无限采集。没有完整标签不评估全区域召回率。
