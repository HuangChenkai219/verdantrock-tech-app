# SG-ACRA-QUALITY-PILOT-01 新加坡 ACRA 真实线索质量试点准备与证据能力审计

2026-12-11（北京时间），`dev/lead-collection@26ce479`。**准备与证据能力审计完成，真实质量试点 No-Go／NOT RUN。** 截至本次核验，既有 ACRA R21 八个分片有 **4,195 条在期登记观察，分别对应 4,195 个内部候选键**。在 32 条结构抽查中，32 条 UEN 均格式有效且样本内互不重复。36 个预设独立验证单位中，**0 个具备可证明的完整、合法且独立的验证条件**。识别准确率、实际生产覆盖、联系有效率和净新增合格线索均为 NOT RUN。

[机器证据](evidence/sg_acra_quality_pilot_01/audit.json) · [36 单元可用性矩阵](evidence/sg_acra_quality_pilot_01/sample_availability.csv) · [免费来源字段及权利矩阵](evidence/sg_acra_quality_pilot_01/source_field_matrix.csv) · [项目交接](../../HANDOVER.md) · [统一索引](../INDEX.md)

## 一、ACRA 登记信息能提供什么

按 DEV_LOCAL 当前工作区绑定，用原 `RightsRegistry.content_revisions` 验证获准版本、有效期、撤销约束、审计记录与隔离数据库。每片关联原快照和候选回执，查有效内容和复核时限内的案例元数据。逐片选既有案例 ID 排序后的四条，检查原观察摘要、精确九字段、UEN 格式、日期、SSIC 格式和原内容排除规则。读取共 32 条实际观察，未记录或输出企业名称、UEN 或原始单元数据。没有实时登记核对，当前法律或经营状态未得到新的独立验证。

| R21 分片 | 在期候选观察 | 结构抽查通过 |
| --- | ---: | ---: |
| B | 574 | 4/4 |
| E | 534 | 4/4 |
| J | 583 | 4/4 |
| K | 579 | 4/4 |
| M | 819 | 4/4 |
| N | 376 | 4/4 |
| O | 195 | 4/4 |
| P | 535 | 4/4 |
| 合计 | 4,195 | 32/32 |

- **法定身份与登记时间。** UEN、登记名称、实体类型、登记状态、注册日期在抽查中各 32/32 非空。后续先核独立证据所列的运营主体，使用同一新加坡登记管辖和 `SG-ACRA/UEN` 命名空间精确核对。名称、法律后缀及注册日期可支持消歧。已保存的状态仅代表对应快照观察。
- **初步分类。** 主 SSIC 代码及说明各 32/32 非空，次 SSIC 代码及说明各 31/32 非空。SSIC 用于按登记活动筛选及安排复核。角色、在产、实际工厂、设备、产品工艺、联系有效性和采购需求均须另有证据。
- **后续证据匹配。** 独立官网、认证或行业资料明确给出同一 UEN 时，可提出候选并核对 UEN 对应的时间、主体和角色。只有法定名称时需独立消歧，不用名称、地址或地图邻近做自动合并。该九字段没有网站、联系方式、地址或设施键。
- **权限和有效期。** 八片保留权限定中国本机的 `internal_research`、`lead_discovery` 与 `human_review`，禁止 CRM、导出和转交。保留的源 CSV 权限已经到期。最早的候选内容截止为 **2027-01-05 01:12（北京时间，B）**，其余按各自回执从严取早。较晚的 RightsGrant 到期时间不延长内容寿命。快照 ID、原摘要及截至本次查询的时点见机器证据。

以上数量描述当前隔离候选池和受限结构抽查。36 单元中的真实身份核验完成数依旧为 0。  
[原 R21 验收](../oss/OSS-01.5.6-LIVE-R21_ACCEPTANCE_REPORT.md) · [有效权限验证](../../../src/verdantrock_leads/b2b_sources/acra/rights_revisions.py) · [候选观察读回](../../../src/verdantrock_leads/b2b_sources/acra/isolated_candidates.py) · [产业投影结构校验](../../../src/verdantrock_leads/b2b_sources/acra/pinned_csv.py)

## 二、现有信息补全和证据能力

| 能力 | 已具备的代码路径 | 真实试点中的限制 |
| --- | --- | --- |
| 官网识别 | 已知或人工提供 URL，经身份解析结合名称、国家及已知线索，冲突或歧义转人工。 | 登记投影无 URL，现有 discovery 无自由搜域能力。当前绑定的线索库中，符合新加坡、网站身份已确认或有机器支持并同时具访问与留存允许、审批依据和审核人记录的条目为 0。此为本库行政记录计数。 |
| 发布者与角色 | `website-attribution.v1` 按主语、引文、表格行或 JSON-LD 节点区分发布者、经销商、制造商、供应者、设备供应和使用、设施运营及持有。 | 已验收的是有界表达和离线样本。第三方或未能归属的观察不进入发布企业事实。通用表述、复杂语义和企业真实身份需补证。 |
| 业务、产品与工艺 | 可从明确业务声明抽取描述、产品及有限工艺/设备使用表述。 | 当前无法从登记代码、设备名或采购中标推断实际投产。管桩、普通预制及现场工艺须按原类别分别验证。 |
| 厂址与实际运营 | 可把明确生产地址与联系、注册地址分离，并保留对应厂址及运营声明。地图只提供独立位置观察；跨源关联由原权限和人工复核控制。 | 只有签发方或其他获权独立资料明确同站、同窗及相应运营主体，才可进入真值。地图点、厂址、产权及运营者是独立字段。 |
| 官方联系方式 | 现有网页解析可提取归属明确的公开业务电话、电邮和官网链接，并保留出处。 | 号码或邮箱格式及网站发布声明不足以确认可接通、可投递或可作销售用途。不得联系验证。 |
| 出处、冲突、保留 | 现有离线解析支持来源 URL、页面编号、内容 SHA256、段落／表格行／JSON-LD 路径及适用时的 HTML 行列。现有 EvidenceManager、权限、复核和网站原文到期清理分别执行。 | 逐字段保留获权引用和来源强度。名称冲突、法律后缀、不同 UEN、同址多主体要保留冲突证据。复杂 PDF/OCR 与此试点的原生真实入档未验。信息不足保持 UNKNOWN。 |

没有重新开发或调用真实网页服务。原 Attribution 阶段的 106 项合成回归继续只支持原阶段。当前审计重新用合成夹具验证归属、跨源关联拒绝及零成本来源字段门禁，49 项全部通过，未触发网络或不在测试目录内的 SQLite 审计拒绝。  
[实体归属验收](LEAD-ENTITY-ATTRIBUTION-01_ACCEPTANCE_REPORT.md) · [网页解析](../../../src/verdantrock_leads/enrichment/offline_html.py) · [官网发现](../../../src/verdantrock_leads/enrichment/discovery.py) · [归属规则](../../../src/verdantrock_leads/enrichment/attribution.py) · [补全服务](../../../src/verdantrock_leads/enrichment/service.py) · [证据管理](../../../src/verdantrock_leads/enrichment/evidence.py) · [网站留存](../../../src/verdantrock_leads/enrichment/website_retention.py) · [跨源比较](../../../src/verdantrock_leads/lead_collection/cross_source.py)

## 三、免费证据来源与关联权限

完整字段范围见 [来源矩阵](evidence/sg_acra_quality_pilot_01/source_field_matrix.csv)。矩阵逐项区分登记身份、业务描述、角色、地点、设备、产品/工艺、联系及真实经营状态，并记录来源自身权利、证据局限和拟用去向。

- **OSM。** 复核两项原 ODbL 独立留存的权利和回执，当前查到三条保留地点关联于其中一包。原 PBF 执行窗口已结束，保留窗口为各包原授权的 2026-12-29 UTC。按分库、署名及原用途仅核位置。无新法人、工厂或运营关系认定。
- **Overture。** 固定 `2026-11-18.0`，10 个原行组和既有 5 条地点记录，核对原地图授权、footer 摘要及批次审批。有效期为 2027-01-03 13:06:06 UTC。仅限原地图和有界关系范围，名称、POI 类别及地址不自动确认企业或生产设施。
- **企业官网、政府与行业资料。** 本轮未找到可绑定到 36 单元的获权独立资料。原 BA Contracts 案例继续 BLOCKED。SAC/RMC 和 SCI/PAS 的历史研究只支持证书与站点/产品范围设计。CAST 直供仍需当期明确内用权及同站同窗证明。个人非商业条款范围、仅公开可读或目录名称均不授予本机业务关联与留存权。
- **BCA／GeBIZ。** BCA 四列静态仍 BLOCKED，旧定向查询的两条历史观察只支持原范围内的历史资质时点。GeBIZ 七列仍 NOT RUN，无本次获权输入。不能借用其他数据产品的权利，也不在线执行。
- **关联与业务去向。** 本轮跨源关联为 BLOCKED。逐项须核两侧准确来源、字段、主体关系、时间、用途、允许的保留和可撤销范围。原 Provider、Router、RightsGrant、Worker、UsageLedger、BusinessIngress 继续作为各自的门禁。没有新启来源、外传、同步、生产数据库或 CRM 写入。

[来源权利与现行状态](SG-ZERO-COST-SOURCE-01_PREPARATION_REPORT.md#七负责人确认与既有投影结构复核) · [来源适配验收](SG-ZERO-COST-SOURCE-02_ACCEPTANCE_REPORT.md) · [站点证书研究](SG-SAC-RMC-EVIDENCE-01_ACCEPTANCE_REPORT.md) · [BA 权利结论](LEAD-INTELLIGENCE-RESEARCH-02_ACCEPTANCE_REPORT.md#ba-contracts-独立补测) · [数据治理](../../architecture/DATA_GOVERNANCE.md)

## 四、36 个单位的可用性与唯一裁决

[36 单元矩阵](evidence/sg_acra_quality_pilot_01/sample_availability.csv) 从[原机器试点计划](evidence/sg_zero_cost_source_01/pilot_36_sample_plan.json)逐行继承原 ID、顺序、RMC／GRINDING／PHC_PC 三组和每组 6 正、4 反、2 边界预设。未分配企业、时间窗、场所、真值或标签。32 条 ACRA 抽查使用的是另一项结构审计，不进入矩阵分母。

| 判定 | 按单元的当前证据 |
| --- | --- |
| ACRA 身份可用性 | 36 个 NOT RUN。登记渠道在其原用途可用，单元没有独立来源冻结的主体或 UEN。 |
| 角色、厂址／运营者、设备、产品／工艺、联系方式与经营 | 各 36 个 UNKNOWN。没有逐单元已获权且独立的证据。 |
| 独立来源使用权限与关联 | 36 个 UNKNOWN（单元未分配到具体来源产品和字段），36 个 BLOCKED（试点关联暂不可开）。 |
| 冲突 | 36 个 NOT RUN。未将未审查的冲突数填为零。 |
| 可进入真实验证 | **0/36；36/36 暂不可入样。** 全部保留原占位，未打开系统对照结果。 |

**No-Go。** 当前最严重的瓶颈是缺少带合法用途、独立可追溯且能把运营主体、物理厂址和实际业务绑定到同一时间窗的证据。已有解析器和 4,195 条登记候选可提供身份验证基础，未产生符合试点条件的真值。RMC 可先寻找签发方独立许可的站点证书或生产方获权运营凭证。粉磨优先明确设备、实际使用者、工厂和时间。PHC/PC 优先能区分实际产品线、运营主体及地点的权利明确材料。

## 五、下一步最小开发任务和开跑条件

**优先打一条 RMC 的本机证据接收与冻结通路用于首个可审计输入。** 先拿到适用现有范围的获权完整站点材料，加上独立的运营者/UEN 证明和可核时点。先使用现存受控材料或零采购获权文件。获取、保存、同源判定和跨源关联分别核权。输入不足时暂停该分组，保留剩余预设编号及原标准。

如果现有证据表单不能独立记录下列条件，仅补一个本机接收/冻结适配层，复用既有 RightsGrant、文件摘要、EvidenceManager 与撤权清理。每条字段证据储存原单元键、源版本、网址及定位、SHA256、作用日期、获权用途、有效期、上游独立性和反证。给出权限失效、同源转载、证书与运营主体不一致、到期清理、先看预测结果的拒绝或复核结果。本轮没有实现或授权该开发任务。

1. 沿用原 36 单元、行业分层与既有指标/阈值，冻结观察日、样本有效口径、产品权利、许可及允许去向。不能把名称命中、地图点或受限目录用作独立真值。
2. Single Owner 先用获权原文独立记录具体企业和站点、字段引文、出处、证据日期与反证。确定引用权、字段许可和关联权，防止复制第三方内容。
3. 记录批次、真值版本及 SHA256、冻结时间和首次查看系统预测时间。冻结在先才可用相同口径开展 A/B。预测已暴露或无法证明冻结顺序的单元单列并排除。新证据用修订追溯，原主对照分母不变。
4. 发布评估时明示人工核验者为 **一位 Single Owner**。同一人在两阶段可能受选样、记忆、先验判断及来源同质性影响。保留原文引用、冻结时序、不同上游交叉验证和审计；不计算评审者间一致性。

## 六、交付和保护

本任务只做数据与代码审计及文档追溯。19 项受保护资料的大小和 SHA256 前后一致，覆盖正式 SQLite、当前 DEV_LOCAL 关键库、审批包、历史计划和验收证据。历史 36 个盲测样本没有读入或参与分母。源码、模板、权限、功能状态、Worker、来源配置、正式线索与 CRM 均无改动。没有新文件接收、真实 API、付费采购、网站访问或部署。既有功能登记通过文档追溯关联 `SOURCE-ACRA`、`SOURCE-OSM-LOCAL`、`SOURCE-OVERTURE`、`SOURCE-COMPARE`、`ENRICH-EXTRACT`、`LEAD-FUSION`、`LEAD-EVIDENCE`、`QUALITY-PROFILE`。Obsidian 继续沿用原有总体规划与运行交接，保留与本报告的双向引用。  
[质量战略](LEAD-INTELLIGENCE-STRATEGY-01_ACCEPTANCE_REPORT.md) · [单人审核修订](SG-ZERO-COST-SOURCE-01-SINGLE-OWNER_ACCEPTANCE_REPORT.md) · [验收索引](../INDEX.md)

[Obsidian 总体规划](obsidian://open?vault=%E4%B8%AA%E4%BA%BA%E7%9F%A5%E8%AF%86%E5%BA%93&file=%E8%BD%AF%E4%BB%B6%E9%A1%B9%E7%9B%AE%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%2F01-%E9%9C%80%E6%B1%82%E4%B8%8E%E8%A7%84%E5%88%92%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%E6%80%BB%E4%BD%93%E8%A7%84%E5%88%92%E4%B8%8E%E5%BC%80%E5%8F%91%E8%B7%AF%E7%BA%BF) · [Obsidian 运行交接](obsidian://open?vault=%E4%B8%AA%E4%BA%BA%E7%9F%A5%E8%AF%86%E5%BA%93&file=%E8%BD%AF%E4%BB%B6%E9%A1%B9%E7%9B%AE%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%2F05-%E7%89%88%E6%9C%AC%E4%B8%8E%E9%83%A8%E7%BD%B2%2F%E5%BD%93%E5%89%8D%E5%BC%80%E5%8F%91%E4%BA%A4%E6%8E%A5%E4%B8%8E%E8%BF%90%E8%A1%8C%E6%A3%80%E6%9F%A5%E7%82%B9)
