# LEAD-ZERO-COST-STRATEGY-01｜零采购成本优先与新加坡试验准备验收

2026-12-08（北京时间）。**治理与试验设计 PASS，DuckDB 的生产接入仍为 PARTIAL，真实数据试验 NOT RUN。** 当前路线优先免费获权来源、成熟开源及本机处理。新加坡先以既有获权 ACRA、地图与许可明确的 BCA、GeBIZ 文件搭出身份、候选活动和位置基线，再用独立生产证据核实厂址及运营主体。

## 1. 核对范围与生效修改

起始本地 `main@8be6a5c04160a09c271e3653e4d18d1f6e8ec1fd`。按项目规则核对现行架构与功能台账、历史质量治理、加速路线、P0-02/P0-03 和 SAC RMC 工作。原 OSS-P0-03 已执行且为 PARTIAL，原报告、源码实验和原始机器证据保留，新增一份针对合同上限的独立补测报告。历史市场及商业供应商研究继续作为当期证据。 [原质量治理](LEAD-QUALITY-GOVERNANCE-01_ACCEPTANCE_REPORT.md) · [加速路线](LEAD-ACCELERATION-01_ACCEPTANCE_REPORT.md) · [全球来源策略](LEAD-SOURCE-STRATEGY-01_ACCEPTANCE_REPORT.md) · [SAC RMC](SG-SAC-RMC-EVIDENCE-01_ACCEPTANCE_REPORT.md)

| 权威文件 | 本轮同步 |
| --- | --- |
| [根规则](../../../AGENTS.md#线索质量优先的技术治理原则) | 确立 Zero-Cost-First。免费路线须先获得授权并用真实、可比样本验证；只有重大覆盖或质量缺口才向 Single Owner 提交付费备选。 |
| [OSS 复用规范](../oss/OSS_OPEN_SOURCE_REUSE_POLICY.md#1-使用场景与优先级) | 已验收能力、最小可维护源码单元、固定本机依赖、公司 Fork、有独立价值的自托管。开源项目的许可、依赖、安全、维护和数据源使用权分别核验。 |
| [项目总基线](../../../VERDANTROCK_PROJECT_MASTER_PLAN.md) · [架构基线](../../architecture/ARCHITECTURE_BASELINE.md) · [演进计划](../platform/architecture/EVOLUTION_PLAN.md) | 同步来源和组件选择顺序。保留原 Accepted ADR 内容和指纹，保留 Single Owner、Windows DEV_LOCAL、Provider、Country Source Router、Worker、UsageLedger、预算和审计。 |
| [数据治理](../../architecture/DATA_GOVERNANCE.md#41-多来源质量评价的证据与使用权限) | 维持身份、覆盖、客户匹配、联系方式、时效、完整性及去重门槛。明确厂址、设备及生产运营独立核证，补充零采购的算力、存储、网络、开发及人力计价。 |
| [交接](../../HANDOVER.md) · [验收索引](../INDEX.md) · [功能登记](../../coverage/features.json) | 同步治理和研究追溯，保留前序工作、原功能状态以及原业务验收依据。 |

原规则中的并行评估商业服务及“具备质量优势即优先考虑接入”已更新为触发式例外。采购成本为零时仍计算本机处理、存储、流量、开发维护与人工复核成本。**单条合格线索综合成本**用同范围、同时间归属成本除以可合法使用、去重的合格线索数。原始观察、有效企业、站点和合格线索分别计数。无有效分母保留 `not_evaluated`。真实性、实际生产、行业匹配、信息完整度、时效及准入门槛继续执行。

## 2. DuckDB 最小整合结论

沿用 OSS-P0-02 固定哈希和原 OSS-P0-03 许可边界。在原本机 Locator 上新增 10,000 行合成负载，稀疏和较宽窗口的输出分别为 50 和 1,000 行，完整输出、缺失值、双精度、重复键及同一后置 JOIN 结果一致。较宽窗口热中位数 PyArrow 2.710 秒、DuckDB 0.744 秒，缩短 72.5%。稀疏窗口 PyArrow 0.191 秒、DuckDB 0.355 秒，增加 85.5%。进程热峰值约从 104.4 MiB 增至 139.0 MiB，并增加逻辑读写。

**保留默认 PyArrow 和现有本地实验入口。** 仅在能以获权代表性负载证明端到端节省时，继续评估 DuckDB 承担密集的本地扫描、三字段投影和区域筛选。原 Locator 10,000 行/2 MiB 合同不能承载 50 万行应用准入试验。原有的 JOIN、身份匹配、业务去重、择胜、来源及审计职责继续按现有实现。 [原 P0-03](../oss/OSS-P0-03_ACCEPTANCE_REPORT.md) · [10,000 行补充实测](../oss/OSS-P0-03-ZCF-01_ACCEPTANCE_REPORT.md)

## 3. SG-ZERO-COST-SOURCE-01 免费来源

| 来源 | 适合职责 | 版本与使用限制 |
| --- | --- | --- |
| ACRA 政府开放文件 | UEN、法定名称、登记状态、SSIC、获准登记地址 | 27 个 CSV，按月版本。原 ACRA 专项授权和有效期沿用。新静态批次、关联及保存另审，计划零新增 API。 [产品目录](https://data.gov.sg/collections/2/view) · [开放许可](https://data.gov.sg/open-data-licence) |
| BCA 开放文件 | 历史登记工种、等级、到期与 UEN | 2026-01-12 历史快照，预案只取四字段。生产与当前资质另证，实时目录不用历史文件权利替代。 [产品和许可](https://data.gov.sg/datasets/d_dcda79be4aded5f9e769b8e23ff69b47/view) |
| MOF GeBIZ | 公开采购标的、授标对象和时点，为候选活动排序 | 核实旧 collections/462 指向财政预算。正确数据截至 2026-03，2026-04-26 更新，年度刷新。当前 7 列没有 UEN，名称只作复核候选，采购授标不能推出生产能力。 [正确数据页](https://data.gov.sg/collections/460/datasets/d_acde1106003906a75c3fa052592f2fcb/view) |
| OSM / Overture Places | 有限已有地点辅助核验，可从获权区域 PBF 或 GeoParquet 本机处理 | OSM 保留 ODbL 分库与署名。Overture 2026-11-18.0 版 Places 官方注明无 OSM 上游，使用 CDLA Permissive 2.0 / Apache 2.0；仍审实际版次、上游及字段。建筑等主题不可套用 Places 条款。首批优先保留投影，无新地图下载。 [OSM 许可](https://www.openstreetmap.org/copyright) · [Overture Places](https://docs.overturemaps.org/guides/places/) |
| GLEIF | 选用的 LEI 法人、登记机关及集团关系辅助 | Golden Copy 标称每日三次，Access Service 的 LEI 数据为 CC0。私营厂无 LEI 不表示企业不存在，未验证对 SG 工业覆盖。 [发布与更新](https://www.gleif.org/en/lei-data/gleif-golden-copy) · [条款](https://www.gleif.org/en/meta/lei-data-terms-of-use/) |
| SAC、SCI、企业技术资料 | 核实 RMC 站点、预制和管桩生产、粉磨设备和现场运营 | SAC 认可发证机构，CAST 默认只准个人非商业。SCI PAS 等级不证明特定管桩线。未知的合法批量、内部复用和 CRM 权保持关闭。只有书面获权且零采购的证据才能进入本试验，网站读取权限逐域名定。 [CAST 条款](https://www.castlab.com.sg/terms-and-conditions/) · [SCI PAS](https://scinst.org.sg/precaster-accreditation-scheme/) |

BCA、GeBIZ 及适用的 ACRA 开放文件公开许可允许相应非个人、不涉及第三方权利的字段商用，并要求适用署名和许可条件。项目还要审查具体用途、留存、员工看见和导出、CRM、跨源匹配及地域传输。查看产品页未下载企业名单、证书、地图资产或调用真实系统。本轮没有当期粉磨设备和厂址的获权参考总体。纯贸易与代工企业、普通承包商及同址多运营主体继续单列。 [十项来源/使用权/成本矩阵](evidence/lead_zero_cost_strategy_01/sg_source_matrix.json)

### 开源选择

复用现有 PyArrow 和 pyosmium。继续使用当前静态 HTML 解析与已有 JSON-LD 提取。Trafilatura 2.4.0 的原生 libxml2 2.11.9 高危准入仍为 BLOCKED，extruct 0.18.0 也需要处理 lxml 闭包与较长的发行间隔。tldextract 5.4.0 仅在域名判定出现可测缺口时做本地固定 Public Suffix List 的小测，脚本依赖与 PSL 许可分别审计，关闭默认外取。Playwright Python 1.65.3 和 Scrapy 2.20.0 留为后续候选，首批不引入浏览器、独立爬虫或其依赖。Windows 平台、许可证、维护、闭包及资源按官方资料和实际已验收边界分开记录，未执行的运行指标保持 NOT RUN。 [OSS 候选矩阵](evidence/lead_zero_cost_strategy_01/oss_candidate_matrix.json) · [P0-02 原验收](../oss/OSS-P0-02_ACCEPTANCE_REPORT.md)

## 4. 首批真实样本的开发顺序

1. **先完成审批输入。** 提交逐字段来源许可、拟用的 BCA/GeBIZ 文件版本、归属日期、哈希、地区、字节和行预算。优先读取仍有效的本机 ACRA 和地图保留投影。未来最多一份 BCA 与一份 GeBIZ 文件，零采购、零新增真实 API、零自动爬取、零 CRM。固定留存和审阅范围前不开始。
2. **先写离线兼容验证。** 复用 Provider、RightsGrant 和受控文件逻辑，验证 BCA 工种/到期和 GeBIZ 日期/状态/供应商文字列的最小投影、版本冲突、拒绝回执、重复和撤回。若适用中文/英文产品词分层，粉磨须由获权证据证明设备和实际运营。OSM 和 Overture 独立保留原出处。
3. **用盲评验证和复核权利。** 设计 36 个固定核验单位，每类 12 个，含正例、反例和边界例，实际分母按获权真值报告。三类分别为 RMC、具有矿粉立磨机或掺合料球磨机的工厂、PHC/PC 及预制工厂。使用 `OBSERVED`、`VERIFIED`、`CONFLICT`、`UNKNOWN` 保留状态和版本。验证真实主体、厂址、产品、运营关系、去重、生产证据完整性、获准通用有效联系方式、合格线索量和综合成本。无独立总体不报全国覆盖。企业无生产事实、权利或有效身份时不能自动晋级。
4. **根据实测决定下一项接入。** 只有真实免费路线出现重大覆盖或质量缺口，才把付费补充呈交 Single Owner。生产入口、持久化、权限方案及正式执行准入仍由现有业务权威批准。 [试验参数、分母、回退和开发分工](evidence/lead_zero_cost_strategy_01/sg_pilot_plan.json)

## 5. 验收与保护

正式归档只增加本报告和新的 P0-03 边界补测。已通过的阶段仍按原证据与范围认定。本轮修改治理、交接、目录、机器证据和一项可复现的隔离试验脚本，未修改生产源码、正式依赖、源配置或数据。功能覆盖与文档一致性按现有门禁执行。 [功能覆盖检查](../../coverage/check-result.json)
