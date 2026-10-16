# M1｜最小应用契约 lead-collection.v1

日期：2026-10-15。类型定义位于 `src/verdantrock_leads/lead_collection/contracts.py`。这是已经实现的 Python 应用契约版本；不是 HTTP/API、数据库、架构基线或软件发布版本。新增字段应保持兼容；破坏语义改变先影响评估。

## 1. 公共入口与对象粒度

```python
app = LeadCollectionService(database, osm_database, config_dir="config")
page = app.query(LeadQuery(country_code="SG", provider="sg_acra"))
plan = CountrySourceRouter("config", database).plan(CollectionScope(
    country_code="SG", region="sg_west_tile8",
    industries=["ready_mix_concrete_manufacturer"]))
```

| 方法 | 输入/输出 | 副作用 |
|---|---|---|
| query | LeadQuery → QueryPage | 只读、无网络 |
| evidence | 对象 id → 白名单来源/字段/状态投影 | 不返回原始 DTO/OSM tags/受限联系方式 |
| suggestions | legacy ACRA candidate_id → 关系建议列表 | 仅内存，不建关系/企业/工厂 |
| relationships | → 关系引用/许可/历史 | 只读，不修改旧状态 |
| propose_relationship | candidate_id、place_id、RelationshipPermission → 关系视图 | 仅允许隔离副本；幂等创建独立复核行 |
| review_relationship | RelationshipCommand → 决策回执 | 隔离副本、并发/幂等检查、原审计 note/undo |
| review_registration | RegistrationReviewCommand → 分维度状态回执 | 隔离副本，委托原 ACRA review/undo；不自动准入主体 |
| export | LeadQuery、路径、review/sales → 导出统计 | 新建CSV、绝不覆盖、禁止OSM内容/关系及未经授权字段 |
| CountrySourceRouter.plan | CollectionScope、PlanLimits → PlanSnapshot | 纯计划；不创建授权/执行记录、不预留或消费调用额度 |

地图结果使用 `kind=map_place` 或标签指示的 `suspected_facility`；后者不等于已确认工厂。`confirmed_facility` / `sales_customer` 作为可识别查询类型，本阶段不会凭地图标签或登记代码生成它们；实际业务准入仍按独立确认状态及既有服务管理。

## 2. 稳定 ID

内部 ID 由 `stable_id(kind, *parts)` 生成 UUIDv5，输入为JSON序列化的契约版本、对象类型和以下稳定身份；不受名称、排序或随机执行ID影响。

| ID | 输入 | 语义 |
|---|---|---|
| 登记候选 id | registry_candidate + 旧 candidate_id | 兼容旧候选，未自动创建Company |
| entity_id | registered_entity + SG-ACRA + UEN | 登记法人身份引用，不确认实际生产或经营存在 |
| company_id | 既有ACRA人工准入关联 | 可空；不自动填充，不冒充已确认法人 |
| 地点 id | map_place + osm + node/way/relation ID | 地点标识，与企业和疑似工厂分类独立 |
| relationship_id | operates_place + candidate_id + place_id | 一个登记候选经营某地点的待审关系，不是主体合并 |
| plan_id / task_id | Scope Hash / Scope Hash + provider | 确定性规划标识，不能通过随机换ID规避历史保护 |
| execution_id / authorization_id | 实际执行时由既有授权执行器产生 | 本轮不生成；计划内均为null/未创建 |
| review_id / action_id | 原ReviewItem / ReviewAction或ACRAAction ID | 保留原审计与撤销链 |

M1 Scope Hash覆盖业务选择、资源限制、M1/Provider配置和已校验边界。`source_snapshot_versions`仅表示本地已有观察版本，**不是新的官方版本发现或下载锁定**。未来真实执行仍须复用两阶段发现/锁定及独立执行Scope Hash，不信任旧preview当授权。

## 3. 查询 Schema

LeadQuery：country_code、region、industry、provider、kind、review_status、text、bbox可选；limit=1–100，offset=0–10000。bbox顺序为西/南/东/北，经纬度WGS84。没有坐标的登记候选不能匹配bbox；没有地区信息的法人不能通过地理推断进入某工厂区域。

QueryPage：schema_version、items、total、next_offset、partial、network_requests=0。按稳定id排序；每来源最多读取1000条并检测额外一条，触发时total=null、partial=true，不能声称完整覆盖。跨请求不是数据库历史快照分页，源更新后应重新查询。

total是当前筛选的来源对象投影数量，不是跨来源去重后的法人或客户总数。登记主体和它的地图地点可以同时出现在列表中，关系确认也不会把不同对象类型压成一行。

LeadView：id/revision、entity_id/company_id/candidate_id、kind、provider、source_record_id/version、country/region、fields、registration、industries、geometry/coordinate_kind、review_status、confirmations、source_url/license、attribution、permitted_destinations、synthetic。

- registration仅为ACRA专用登记投影，包含UEN、登记状态/法人类型及主次SSIC；不是通用CRM事实集合。facts/name权限不通过时不显示名称、登记投影或行业。
- fields目前只暴露许可允许的company_name；不把地图电话、邮箱和任意标签默认带入统一视图。
- geometry可以null。OSM way/relation代表点的coordinate_kind保留，不能解释为精确厂区坐标。
- confirmations中的industry/existence/production/factory/contact/purchase_need/sales分别判断；unknown不等于false或0。
- revision为最后ACRA动作ID，无动作时"0"；关系revision为最后ReviewAction ID，无动作时"0"。
- permitted_destinations是硬边界提示，M3不能直接把ODbL review视图序列化成无限制API/CSV/缓存。当前没有实现HTTP去向授权。
- 读取/导出同时受原记录绑定RightsGrant与当前配置权限上限约束；新的服务实例载入当前配置，M3长期进程需在政策版本变化时重建/刷新，不能缓存旧permitted判断。

## 4. 计划与回执分离

CollectionScope固定国家、区域、行业、用途及可选Provider集合。用途包括registry_identity/place_discovery/facility_discovery/contact_evidence；不支持的能力显示capability_unavailable，不能伪造字段补齐。

优先级依次为国家默认 → 地区 → 行业 → 地区+行业；同等具体命中不同优先值则priority_conflict，记录priority_rule；不能用高优先级越过能力、许可、enabled或额度限制。执行顺序有界，不自动切换失败来源。

PlanLimits默认最多1请求、100记录、1MiB、US$0；只是拟执行上限，不是已授权额度。现有来源日/月账本只读检查，无新预留。多任务合计请求不能超过该限制；真实调用前仍必须由既有持久化执行账本重新检查并预留。

PlanSnapshot包含mode=dry_run、tasks、scope/hash、limits、actual_requests=0、authorization_created=false、execution_state=null、automatic_fallback=false。Task分别包含mode、职责、优先级、边界资源、blocked_reasons、local_read_ready、source_snapshot_versions。execution_ready本阶段始终false；本地只读复用可local_read_ready=true。

ExecutionReceipt单独建模：execution/task/plan/authorization ID、Scope Hash、状态、actual_requests、processed_records、known_total_records、synthetic。支持blocked/running/waiting/partial/completed/failed/cancelled/skip_unchanged；未知总数用null。不得把计划中的dry_run或enabled快照当作真实执行结果。此类型通过离线测试，但本轮没有新真实执行回执。

## 5. 关系与复核命令

### 关系提案

RelationshipPermission包含country_code=SG、place_provider=osm、persistence/review/csv_export、basis_url/reference、reviewer、reviewed_at/expires_at。前三项默认unknown；只有有效期内且持久化/复核明确permitted才允许提案/确认。它是附加的用途审查记录，不改变原Provider字段硬上限，也不自动证明法律授权。

提案只保存对象引用、来源版本和评审依据，无地图内容。重复同一对对象返回同一relationship_id，不重复建复核。提案重放不会静默替换旧许可或旧版本。

### 关系操作

RelationshipCommand字段：relationship_id、operation_id、expected_revision、action（confirm/reject/defer/undo）、actor、reason、可选evidence。

确认必须有RelationshipEvidence：kind为shared_registration_identifier或independent_business_statement、url、rights_status=permitted、rights_basis、具体uen/place_id/country、assertion=operates_place。不接受name_similarity；Google、OSM原页、登记数据原页都不能充当这里的独立经营关系证据。URL仅离线校验，没有自动访问/证实其内容。

这是操作人对可靠独立证据的审查声明，程序校验绑定/许可/结构，不声称能自动判断声明真实性。生产/工厂/销售仍未知，关系确认不触发Company合并。

状态为proposed/confirmed/rejected/deferred。确认前复核双方版本和当前权利；发生变化阻止确认。撤销仅允许撤销最新可逆动作，追加历史，不删除；过期权限可进行拒绝/撤回，不得继续确认。历史已确认关系不被源更新静默改写，使用前必须重新核实当前版本/许可，M1不自动作为身份或销售事实应用。

### 登记维度操作

RegistrationReviewCommand：candidate_id、operation_id、expected_revision、action、dimension（industry/production/factory/sales）、actor/reason、evidence_url、rights_status、rights_basis。confirm要求独立、适当权利证据；委托原ACRA门禁，不能绕过销售所需生产/身份等前置条件。undo委托原ACRA撤销引擎。该入口不自动promote候选或确认企业存在。

同一operation_id和相同完整命令重放返回原回执并标replayed=true；同键不同命令或碰撞旧操作返回operation_conflict。expected_revision过期返回revision_conflict。写入采用BEGIN IMMEDIATE串行检查并提交，旧动作与幂等记录同事务，不依赖内存去重。

## 6. 导出与错误

review出口只允许ACRA公司名称、系统候选ID/状态、国家及必要来源元数据。再次检查RightsGrant的CSV权利，不默认导出UEN/SSIC/地址/OSM内容/关系。sales另调用EnrichmentService.sales_rows的原准入和字段审批，并再次校验来源CSV权利；返回0不等于企业无价值。

默认不覆盖、UTF-8 BOM、公式注入防护；混入OSM或未知来源整批拒绝。超出有界结果、读取截断或非零offset不静默导出部分名单，返回resource_limit。

LeadError仅返回：invalid_input、not_found、read_only、protected_database、database_unavailable、rights_denied、export_denied、output_exists、scope_not_configured、revision_conflict、operation_conflict、independent_evidence_required、source_version_changed、country_conflict、invalid_relationship、no_reversible_action、resource_limit、internal_error。任意未知错误文字不能当业务码输出。CLI错误退出码2，正常0。

## 7. M2/M3复用与未实现部分

M2复用CollectionScope、SourceTask、计划ID、来源版本引用和ExecutionReceipt，但必须接入现有持久化账本/版本绑定，另实现常设授权和Worker；本轮没有调度能力。

M3复用应用方法与Pydantic JSON Schema，负责员工认证、资源权限、HTTP映射、幂等键和错误码到状态码、地图/API字段去向审查。当前无HTTP服务，不能把CLI actor当身份验证或把ODbL终端审阅等同任意API分发权利。
