# 企业主数据、字段证据与持久化治理

核心架构原则状态：Accepted；正式批准日期：2026-10-14；依据 [Architecture Baseline v1.0](ARCHITECTURE_BASELINE.md)。公司控制的唯一权威后台管理共享主数据，保留来源语义、字段许可、证据和历史。具体表结构、阈值、迁移时间以及物理部署/服务器OS/服务商为Undecided或待验证；本文模型为目标设计，不表示历史企业被转换或新表已实现。本次不建表或迁移。

## 1. 企业法人、集团、工厂、地点、客户账户

| 对象 | 身份和含义 | 主要关系 |
|---|---|---|
| LegalEntity（法人） | 独立登记主体；internal_id独立于来源，RegistrationIdentifier为国家/登记机关/编号组合 | 可加入集团，可运营多个设施；UEN只在相应登记体系使用 |
| CorporateGroup（集团） | 多主体的组织关系；名称/共同网站不足以证明集团归属 | GroupMembership关联法人，保留关系类型、比例（未知NULL）、生效时间和证据 |
| Branch（分支） | 依附法人或独立登记的分支；不默认等同工厂 | 独立标识/登记性质、parent实体、地点及关系证据 |
| Facility（工厂/设施） | 生产或经营设施；facility_kind、产品和生产状态须独立证据 | FacilityOperation关联运营法人；FacilitySite关联一个或多个地点 |
| BusinessLocation（地点） | 地址/地理位置，不保证为工厂或法人；无坐标也可存在 | 坐标、CRS、几何/精度；登记地址和实际经营地址分别记录用途 |
| CustomerAccount（客户账户） | 绿磐与对方的业务关系、分配和销售状态；不是源数据主体 | 可服务法人/集团/分支，但关联需审核；Facility采购站点属于业务关联 |
| BusinessContact（业务联系渠道） | 公司公用电话/邮箱及经过适当权限处理的联系人 | 关联账户/主体；公开≠任意营销许可，保存用途/时间/核实状态 |
| LeadCandidate（候选） | 来自地图、登记、工业目录或其他来源的观察 | 可未解析法人；人工确认后才关联master对象/客户账户 |

主数据与字段证据是独立共享能力，不属于采集模块私有实现。CRM、市场分析、销售、研发及其他模块通过稳定应用/查询接口和获准事件引用对象，不依赖verdantrock_leads，也不直接读写其他模块表。模块有自己的业务表和repository；共享能力接口的拥有者维护事务、权限和兼容性。研发试验/配方记录可独立运行，按需关联企业/设施，不以已有线索为开户或项目创建条件。

所有对象有稳定内部UUID；法人名称不是主键。工厂编号不由企业名拼接；地点可被不同主体共用；集团更名不改变成员法人ID。注册行业、实际主营产品、生产事实、工厂存在、采购需求和销售准入使用各自状态与证据。

~~~mermaid
erDiagram
  LEGAL_ENTITY ||--o{ REGISTRATION_IDENTIFIER : identified_by
  CORPORATE_GROUP ||--o{ GROUP_MEMBERSHIP : contains
  LEGAL_ENTITY ||--o{ GROUP_MEMBERSHIP : joins
  LEGAL_ENTITY ||--o{ BRANCH : has
  LEGAL_ENTITY ||--o{ FACILITY_OPERATION : operates
  FACILITY ||--o{ FACILITY_OPERATION : operated_by
  FACILITY ||--o{ FACILITY_SITE : located_at
  BUSINESS_LOCATION ||--o{ FACILITY_SITE : hosts
  CUSTOMER_ACCOUNT ||--o{ ACCOUNT_ENTITY_LINK : targets
  LEGAL_ENTITY ||--o{ ACCOUNT_ENTITY_LINK : associated_with
  CUSTOMER_ACCOUNT ||--o{ ACCOUNT_ASSIGNMENT : allocated_to
  EMPLOYEE ||--o{ ACCOUNT_ASSIGNMENT : manages
  SOURCE_RECORD ||--o{ SOURCE_OBSERVATION : observed_as
  SOURCE_OBSERVATION ||--o{ FIELD_EVIDENCE : supports
  RIGHTS_GRANT ||--o{ FIELD_EVIDENCE : governs
  FIELD_EVIDENCE ||--o{ FACT_SELECTION : selected_for
~~~

图示最小关联；集团/分支账户目标通过显式AccountGroupLink/AccountBranchLink补充，避免无外键的任意target_id。AccountEntityLink带role（contracting/billing/end_user）、有效期、批准状态，集团账户仍需实际合同法人。Facility操作关系允许未知法人，不强行生成法人占位。

## 2. 观察、字段证据与主档选择

SourceRecord是稳定来源身份；SourceObservation是不可变发布/提取观察；FieldEvidence是具体字段及使用依据；FactSelection是经审核选择的当前主档值。所有事实至少可追溯provider/product/dataset、record ID、版本/时间、源字段、证据kind、rights_ref、处理规则、actor/review状态。

来源身份唯一键按提供商身份规范选择(provider,product,record_namespace,external_id)。ACRA的namespace按登记机关/UEN，不按分片创建新主体；OSM保留node/way/relation前缀，Google仅标识不创建法人。dataset/version/query属于观察上下文。提供商只保证dataset内唯一时，namespace必须含dataset。跨Provider只能建立证据支持的实体关联，不能假定record ID相同。

字段保留原值（仅许可允许时）、标准化值、语言/字符处理、有效时间/观察时间、范围和unknown/rejected/confirmed状态。统一UTC时间，保留国家时区展示；注册日期用date，版本可为不透明字符串，不套用Overture版本正则。WGS84、GCJ-02、BD-09等坐标体系显式标记；禁止混用距离，未经确认不转坐标或推测行政边界。地图bbox代表点和真实厂址精度分开。

当前主档选择优先依据适用字段的独立证据、许可、有效期和人工决定，不统一按“最新/分数高”覆盖。商业名称、登记名称、别名可并存。人工核实只对明确维度/字段有效；状态或主营行业变化时触发重新复核，保留旧判断及其适用版本。

不存在/未发现/未授权获取分开；未知字段为NULL并附status。不因缺官网就判定企业无价值，不把match_score变成采购能力。业务价值指标未来属于CRM/销售，身份真实性、行业置信度、联系方式完整度和来源可靠性分别展示，不以单一总分替代。

## 3. 去重、身份关联及可撤销合并

1. 同一来源稳定标识：幂等写观察和来源链接。
2. 有效登记标识 + 登记机关/国家一致：可关联同法人；编号验证必须通过，冲突状态进入复核。
3. 名称规范化、地址、坐标、域名等只产生候选关系及理由；同集团域名、同址、同名不能单独触发法人合并。
4. 公司可多工厂/地点；工厂相似仅合并设施候选，不把多个厂址压成一个地点。
5. 受限来源字段禁止参与未授权的长期匹配或衍生行业数据。

MergeProposal保留两对象ID、证据、规则/阈值版本、各字段冲突和审核人。批准后建立redirect/canonical linkage，保留旧ID与来源记录，不删除历史主体。合并动作记录字段选择/关系变更与受影响引用；撤销追加inverse action，恢复关联，检查新引用冲突。两个不同已确认登记编号默认不能自动合并；集团与法人也不能合并为同一种对象。

撤销后保留旧动作与来源观察，不自动撤销其他员工后续独立审批。CRM客户归属或销售商机合并另行批准，主数据合并不自动改变客户所有者。准确率需独立完整样本标签；没有标签不计算真实召回率。

Multi-Provider Planning保留每个来源/职责的观察、发布版本、字段证据及命中规则；多个来源可关联同一法人或设施，不重复创建主体，也不把关联当新的独立确认。同一企业登记、地点发现、设备/设施和联系人证据保持不同语义。跨来源匹配只在各自许可允许时进行；不能用禁止持久化的名称/类别为企业身份或客户评分提供长期派生证据。

## 4. 来源许可与数据流控制

RightsGrant扩展现有模型，逐provider/product/dataset/字段/身份粒度/用途/去向检查：商业内部使用、B2B发现、主数据/CRM存储、导出、衍生分析、展示、留存/到期、转授权、地域传输、署名。unknown、denied、contract_required在相应动作处失败关闭。原政策硬上限保持，YAML/路由优先级不能放宽。Standing Execution Authorization只是预批有限业务操作，不能替代或扩张RightsGrant。来源权限/合同变化时暂停受影响常设任务，在重新核查字段/用途/去向及重新审批后才恢复；过期、撤销或超限时不发新请求，旧合法资料仍按其原许可和人工判断治理。

| 来源 | 架构存储策略 | 未获得的权利/业务结论 |
|---|---|---|
| Overture Places | 按具体源记录、许可和NOTICE保存可用字段；保留版本和来源链 | 不推广为所有Overture主题统一许可；地图分类不能确认工厂 |
| OSM | 继续ODbL隔离和署名，分析/导出/共享审查衍生数据库义务 | 物理隔离本身不能免除许可要求；地图要素不是法人 |
| Google Places | 长期仅Place ID和本系统安全运行统计；其他内容按允许的即时展示路径隔离 | Pro付费不增加CRM权利；不保存受限名称/类别/衍生标签或向公司主库复制 |
| ACRA/data.gov.sg | 已获准九个非个人登记字段、SSIC/UEN候选；来源/时间/许可及人工准入 | 排除注册地址等未授权范围；登记匹配不能确认生产、联系方式或客户资格 |
| 高德/百度 | 研究、官方接口/商务许可核验；未核验默认disabled | 标准地图接口可调用不能证明允许导出名录或永久CRM |
| 授权商业/工业数据 | 按书面合同具体产品字段准入，保留期限/地域/用途和审核 | 供应商名称或购买API套餐不等于拥有营销/再分发权 |
| 官方企业资料/人工核实 | 保存适当使用依据、公开业务联系声明和身份关系证据 | 公开网页、robots允许、人工抄写均不能单独证明无限保存与自动营销许可 |

官方依据（查阅2026-10-14）：[Overture署名与许可](https://docs.overturemaps.org/attribution/)、[OSM版权许可](https://www.openstreetmap.org/copyright)、[Google Places政策](https://developers.google.com/maps/documentation/places/web-service/policies)、[Singapore Open Data Licence](https://data.gov.sg/open-data-licence)。前者区分各主题/来源许可；Google允许长期保存place ID，其他内容存储和展示有约束；ACRA开放许可不授予个人数据及未获授权第三方权利。这里是工程准入设计，具体新产品合同仍需公司核查。

所有写入、API输出、事件、CSV、日志、BI投影、客户端缓存、备份和云传输均是数据去向；不能只在SQL入库检查许可。派生字段继承来源限制，禁止复制/改写受限内容后冒充独立证据。日志默认资源ID、安全分类及统计，企业字段只在合法详情通道访问。CSV防公式注入、行/字段白名单和权限审核；记录导出目的/操作者而非将导出正文写入审计。

公司专属部署不是许可豁免。员工/业务联系信息有独立个人数据治理，按用途、最小权限和留存控制；ACRA非个人投影不能混入个人信息。合同到期后停止获取、取消待执行任务并按合同清理受影响内容/缓存/备份周期；保留允许的审计元信息，主数据字段回退到仍有效的独立证据，不能删除无关企业。

### 4.1 多来源质量评价的证据与使用权限

Provider Quality Profile引用合法真实样本、范围、版本、抽样方法、时间、实体粒度和独立标签；覆盖、可合法确认的增量、字段完整度、新鲜度、费用和权限分别评价。未知/无权评价保留unknown或not_evaluated，不能按低质量零分处理，不能把模拟样本计入真实覆盖或增量。权限为硬门槛；国家/地区/行业优先级只在准入来源中生效。具体口径见 [CONTRACTS](CONTRACTS.md)。

来源样本及派生Profile也受许可约束，只保留允许统计和证据引用。Google标识计数不能变成“新增合法企业”指标；没有跨源匹配权利不执行该指标。主档选值由字段证据、许可与人工审核决定，Provider质量排名或常设执行成功不能自动批准生产事实、联系方式或销售资格。

## 5. SQLite → PostgreSQL 迁移策略

当前阶段三库不变。未来先抽Repository、UnitOfWork、BudgetStore和TaskStore端口，保留SQLite实现；业务模块不直接依赖sqlite3或PRAGMA。PostgreSQL不是替换URL即可：现有make_engine拒绝非SQLite，ACRA侧库原生SQL、布尔/时间/JSON/upsert/锁和多套迁移均须检查。

目标：公司控制的唯一权威后台以PostgreSQL作为未来共享持久化方向，保存可许可主数据、CRM、权限、单次/常设授权及任务账本；物理托管位置、服务器OS和服务商保持Undecided，不因迁移选择而固定云或内网。按治理边界使用Schema/访问角色，必要来源保持独立实例或对象存储。Google仍只标识，OSM仍隔离；不能因迁移到同一数据库解除来源限制。SQLite可继续作为开发/测试/离线缓存端口，业务语义一致但并发策略不同。

迁移步骤：

1. 在隔离副本运行PostgreSQL契约测试；审计所有SQL方言、约束、UTC/NULL、JSON、索引、稳定排序和事务重试。
2. 按实际运行需求批准迁移窗口；用SQLite backup API生成一致快照，记录revision、表/行计数、外键、行哈希及预算已耗值。
3. 用版本化Alembic创建目标结构，迁移许可允许数据；旧UUID、UEN、来源ID、review/action、Scope Hash、authorization/execution/call ID不变。
4. 历史单次/常设授权原文、累计调用/费用、日/月窗口、计划时隙与撤销/到期状态不可改写或重置；创建映射表和接入回执；企业新模型中旧Company先为unresolved legacy identity，不自动生成确认法人。
5. 校验跨库关联、三类来源隔离、旧标记、余额、复核、同批重放、权限与导出；迁移校验不得真实调用API。
6. 先只读对照；切换时停止所有写入和新HTTP，确认没有活动租约后单次切换权威后台。禁用旧写入口，避免双主。
7. 切换后备份/恢复演练、用户验收。回滚先停Worker和写入；若目标已产生新业务动作，需导回允许的新数据并核对账本后回切，不能简单恢复旧快照丢掉已耗额度或人工动作。

本次未执行其中任何迁移步骤。不给出未经测量的迁移时长、吞吐量或规模上限。

## 6. 集中治理、备份与混合部署

业务主档由公司控制的唯一权威后台维护；这是逻辑写入及治理权威，可有受控高可用节点，不限定物理机器数量。实际本地/内网/云/混合部署、服务器OS、服务商和地域均Undecided，另行决策。客户端仅授权缓存，不通过同步SQLite文件共享；无论未来Worker位于何处，单次和常设执行共用一个配额控制面。无法联网到控制面时不发新外部请求；已经生成文件/完成接入的状态通过幂等回执修复，不重复Initiate。

备份涵盖数据库、配置revision、授权/执行标记和允许保留的证据；密钥独立安全保管，受限响应不进入通用备份。公司确定恢复目标和备份周期后实测；目前没有可靠RPO/RTO实测，不能承诺。灾难恢复须核查外部调用是否已发生及最新预留账本，旧快照恢复后默认停止收费调用等待对账，防止额度被重新使用。常设授权恢复还须检查有效期/撤销、已运行时隙、累计调用费用及来源权限；恢复数据库不代表重新获得执行授权或可重复已完成每日任务。

### 6.1 DEV_LOCAL ACRA C 数据使用权

本补充仅适用于 SG、ACRA C 分片、Primary SSIC `23951`、`Local Company`、`Live Company` 的九字段隔离观察。源许可、公司 RightsGrant、Windows 会话和任务执行授权分别判定。已覆盖的非个人登记观察可按批准用途用于内部研究、商业线索发现和人工复核。来源许可的个人数据、未获授权第三方内容及署名条件继续适用。批准后仍需逐值筛查，存在疑义的批次只保留准许的诊断摘要。候选和复核不触发主数据、CRM、导出或外部处理。[许可及字段依据](../acceptance/oss/OSS-01.5.2.15_ACCEPTANCE_REPORT.md)

Owner 以追加决定绑定协议库与候选库、处理和存储地点、字段、用途、内部审阅期及分层留存。附带的 30 日 Metadata、72 小时投影 CSV、30 日候选及复核理由和 365 日最小审计是待审阅的内部上限，按适用的更早限制计算。本机政策禁止内容备份、云同步及外部处理。撤销或到期立即关闭服务端内容访问，内容按相应期限处置。原始文件期限单独计算，文件到期后仍可显示有独立有效权利的候选并提示无法重验原文件。逻辑拒读、应用清理、文件删除、备份处置和物理擦除分别取证。[OSS-01.5.2.16 验收](../acceptance/oss/OSS-01.5.2.16_ACCEPTANCE_REPORT.md)
