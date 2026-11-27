# 全球线索采集模块真实来源接入与生产入库遗留问题总审计报告

- 任务：LEAD-REAL-INGRESS-AUDIT-01；日期：2026-11-17；分类：lead-collection。
- 审计方式：本地静态源码、白名单配置、历史JSON/XML/报告与只读SQLite结构/聚合核对。没有实时API、网络探测、下载、服务启动或业务执行。
- 审计交付结论：**完成专项只读审计；真实来源持续自动采集及正式生产闭环仍为 BLOCKED / 未验收，不能宣布业务可用。** 本结论不改写任何历史验收状态。
- 本文与附件中的“已实现”表示源码能力，“历史实测”仅对应指定旧批次，“当前运行”须有当前宿主/授权/真实结果证据。本次未测当前凭据、Owner登记、端点健康和进程存活。

## 第一章：审计结论

### 1.1 用不同分母回答“有多少来源”

| 口径 | 本轮可证明数量 | 含义 |
| --- | ---: | --- |
| 已登记的配置出现项 | 36 | 3旧Provider、8供应商研究、23禁用候选、2路由项，包含重复来源与产品 |
| 归并的业务来源族 | 16 | ACRA多接收渠道、OSM Overpass/PBF、Foursquare两产品各归同一族；辅助边界/官网另列 |
| 有真实获取实现且存在历史真实成功数据的主来源族 | 4 | Overture、OSM、Google Places、ACRA；绝非4个当前生产可用来源 |
| 其余仅研究/禁用、未找到完整执行Adapter的来源族 | 12 | 见第三章逐项；配置不代替接口/授权/Worker |
| 当前取得“持续真实获取→原Worker→获准正式目标→Windows回读”证据的来源族 | **0个已验证** | 不表示永久不可实现，也不表示当前凭据一定无效；本次没有授权实时验证 |
| 当前国家目录 | 14 | SG/MY/ID/VN/TH/PH/CN/AU/AE/US/CA/DE/FR/IT，非14国业务覆盖 |
| 全球候选产品 | 23 | 全部disabled、runtime_enabled=false、请求/费用上限0，保持不变 |

发现范围为仓库当前受版本管理及既存本地资料。没有访问浏览器历史、外部账户或私人凭据；无法证明仓库以外曾试过的服务。别名及辅助源单列，避免用产品数冒充Provider数。

### 1.2 最大的三个技术缺口

1. **真实执行能力尚未接管原治理链。** 旧Provider会发真实请求，但当前ExecutionFence只接受合成传输；受控CSV/保留包适配器不能自动变成真实网络调度器。旧CLI/planning和现代Worker/账本之间仍需逐入口接管证明。[worker-gate · _provider_gate:38](../../../src/verdantrock_leads/worker/service.py)；[fence · ExecutionFence:102](../../../src/verdantrock_leads/worker/execution_fence.py)；[legacy-service · search_source:82](../../../src/verdantrock_leads/multi_source/service.py)；[legacy-usage · _require_legacy_writer:23](../../../src/verdantrock_leads/multi_source/usage.py)
2. **目标权威及正式入库边界未闭合。** BusinessIngress已有原子目标事务与receipt，但当前真实接收路径限定ACRA/隔离新空库，回执明确production_authorized=false。历史非空主库、隔离目标与日常桌面工作区不是同一目标。不得抹掉5主体/7候选满足空库条件。[business · BusinessIngress:20](../../../src/verdantrock_leads/lead_collection/business_ingress.py)；[osm-ingress · OsmIngress:11](../../../src/verdantrock_leads/lead_collection/osm_ingress.py)；[read · LeadCollectionService:19](../../../src/verdantrock_leads/lead_collection/service.py)
3. **真实业务结果没有跨来源贯通到当前页面与日常自动采集。** 已有合成控制、历史真实重放、候选暂存不能代替当前批准批次的Run/Usage/receipt/页面一致性和跨时隙净新增证据。[runtime · Worker:48](../../../src/verdantrock_leads/worker/runtime.py)；[desktop-control · export:17](../../../desktop/src/api/CollectionControlPanel.tsx)；[desktop-db · operation:"leads":33](../../../desktop/src/api/ConnectedDatabasePage.tsx)

### 1.3 最大的三个外部条件

1. 唯一真实Owner本人身份/当前政策/精确来源及写入范围必须通过原可信宿主；历史未登记状态不由本轮替其激活。本轮未核验私密身份当前状态。
2. 当前产品、数据集版本、字段、用途、保留/导出/署名权利和合格数据包必须可核验。内部使用不取消来源服务条款；不能把候选目录当准入许可。
3. 当前API凭据、Billing/额度、外部服务健康与合格区域文件可得性缺少新实测。历史成功和失败均保留，统一标记 **NEEDS_AUTHORIZED_REAL_VALIDATION**，不得猜成Key失效、供应商故障或零企业。

### 1.4 目前数据实际在哪里

本次对23个现存数据库执行immutable只读元数据/计数/quick_check，未初始化Store、未运行迁移，所有库读取前后SHA相同。无非空WAL导致的过时视图；仍仅代表本次快照，不证明运行进程当前存活。详见 [database-schema-audit.json](evidence/lead_real_ingress_audit_01/database-schema-audit.json)。

| 物理库/范围 | 当前可核验记录 | 不得扩大解释 |
| --- | --- | --- |
| data/leads.sqlite3，0007历史主库 | companies5、business_locations5、Overture source_records5；ACRA候选7/观察7，均staged；Place ID38；provider_runs18、旧Usage24、review_queue46 | 有历史物理落盘，不等于今天新的生产授权、公司身份已核实或现代Worker完整接管 |
| data/osm_leads.sqlite3，osm0001 | osm_records27、osm_assessments27 | 独立ODbL地图要素，不是27家企业 |
| data/acra_tasks.sqlite3，acra_batch0002 | calls23、jobs8、version_calls16、version_batches2等原任务/版本事实 | 不能与现代Usage简单相加，不能把jobs完成当新Worker目标receipt |
| 当前DEV_LOCAL 66709c82… | leads业务计数全0；Worker计划10、Run13（completed8、cancelled2、queued2、needs_reconciliation1），旧status reserved账本1条fixture | 不是当前无Worker实现；是合成环境，未决预留原样保留，不释放、不认作真实费用 |
| D8 250104c4…历史隔离目标 | ACRA候选2/观察2、目标receipt1/links2；synthetic=false、new_collection=false、production_authorized=false | 证明RETAINED_REAL经原Worker入隔离业务候选；不证明新抓取或生产接管 |
| D20/D22 d5cf0d0c… | leads当前0；历史接收真实CSV不等于已封存/Worker入库 | 不能把“收到真实文件”写成“已完成正式线索入库” |

## 第二章：实际架构与调用边界

```mermaid
flowchart TD
  UI[Windows React 页面] --> Bridge[固定 Tauri Rust 桥]
  Bridge --> API[FastAPI RBAC / 国家 / If-Match / Operation]
  API --> Mgmt[Management Owner决策 与 Publication固定Key]
  Mgmt --> W[原 Worker Store / Run / 租约 / 检查点]
  W --> F[原授权围栏与 provider_usage 唯一现代账本]
  F --> Syn[当前 SyntheticTransport]
  W --> Pack[已接收CSV / 保留数据 / 许可OSM包适配器]
  Pack --> AC[BusinessIngress ACRA隔离目标与本地receipt]
  Pack --> OD[OsmIngress 独立ODbL目标与本地receipt]
  AC --> Rec[原Key回执恢复和完成检查点]
  OD --> Rec
  AC --> Read[LeadCollectionService许可投影]
  OD --> Read
  Read --> API
  Legacy[旧CLI / planning] --> Net[Overture / Overpass / Google / ACRA真实协议]
  Net --> Old[旧主库 / ODbL / ACRA候选与旧调用账本]
  Old -.既有只读桥.-> Read
  Net -.尚需受控接管，不能旁路.-> W
```

前端真实渲染入口DatabasePage重导出ConnectedDatabasePage，不把同文件DemoDatabasePage当真实页面。客户端经固定Rust指令调用/v1/leads、/v1/leads/{id}、evidence、/v1/map/places及受控Worker/Owner接口；国家、字段权利投影在服务端执行。SourceWorkspace的连接测试明确禁用，配置草稿不是已授权启用。CLI已有受控导出函数，当前每来源桌面导出/真实采集原生操作仍须独立证据。[desktop-page · export { default }:2](../../../desktop/src/pages/leads/DatabasePage.tsx)；[desktop-db · operation:"leads":33](../../../desktop/src/api/ConnectedDatabasePage.tsx)；[desktop-source · export:17](../../../desktop/src/api/SourceWorkspace.tsx)；[bridge-client · export const api:49](../../../desktop/src/api/client.ts)；[rust · 文件:1](../../../desktop/src-tauri/src/main.rs)；[api · create_app:137](../../../src/verdantrock_leads/api/app.py)；[source-api · install:9](../../../src/verdantrock_leads/api/source_routes.py)；[read · LeadCollectionService:19](../../../src/verdantrock_leads/lead_collection/service.py)

真实业务表包括companies、business_locations、source_records、acra_candidates/acra_observations、review_queue/review_actions、field_evidence/company_facts等，不存在本次凭概念新建的第二套enterprise表。身份/地点关系复核使用既有机制，不能将同名公司与地图工厂自动合并。Management与Worker/Target不是同一SQLite事务；目标行与本地receipt才在同一目标事务提交。完成回执恢复保持Worker→Management→Target锁顺序，只补原Run checkpoint，不再次target.persist，也不新建Usage。[models · 文件:1](../../../src/verdantrock_leads/models.py)；[relations · 文件:1](../../../src/verdantrock_leads/lead_collection/relationships.py)；[commit · commit_batch:6](../../../src/verdantrock_leads/worker/batch_commit.py)；[recover · recover_committed_batch:40](../../../src/verdantrock_leads/worker/batch_commit.py)；[publication · 文件:1](../../../src/verdantrock_leads/management/publication.py)

已有RequestAuthority在ACRA协议Worker路径先预留原Worker Usage，acra_tasks.calls只是镜像并需语义检查点后才解除external_pending；孤立预留不释放、不重试。AcraProvider已有协议执行与预算接线，但只接受OfflineAcraTransport。后续应复用该机制，不能重建账本，也不能把镜像calls算第二次消费。缺口是旧直接CLI/planning的接管及真实传输准入，而非完全没有统一计量。[accounting · RequestAuthority:32](../../../src/verdantrock_leads/worker/provider_accounting.py)；[acra-provider · AcraProvider:56](../../../src/verdantrock_leads/worker/acra_provider.py)

## 第三章：全球数据源总表

| 来源族 | 获取与历史事实 | Worker/正式目标现状 | 当前结论 |
| --- | --- | --- | --- |
| Overture Maps | 真实 STAC/S3 代码；受控本地/Range 代码；RETAINED_REAL：MY 5主体/5来源/5地点；公开 division 非 Places | 离线 compiled fixture；通用真实网络没有被当前 ExecutionFence 接纳；旧路径已有5行；当前 BusinessIngress 不接真实 Overture；需受控地点写入权威 | NEEDS_AUTHORIZED_REAL_VALIDATION |
| OpenStreetMap（Overpass / PBF / BBBike） | 真实 Overpass POST；本地 OSM/PBF 接收/解析；RETAINED_REAL：MY 27要素；SG504，D10另一次超时结果未知 | OsmPackageRegistry 已接原 Worker；合格真实 SG 包尚缺；旧独立 ODbL 库27；OsmIngress 合成/隔离许可包事务已实现 | NEEDS_AUTHORIZED_REAL_VALIDATION |
| Google Places API (New) | Text Search POST + Details GET；Field Mask/分页/上限；RETAINED_REAL：Task3.2一次HTTP200/20个ID；历史库累计38个ID | 未发现当前治理真实 Google transport/registry 完整接线；IDs-only；无已获证据的通用CRM内容入库权利 | NEEDS_AUTHORIZED_REAL_VALIDATION |
| ACRA（Filtered / Datastore / 人工CSV / 既有重放） | Filtered真实链路；Datastore真实GET但严格Schema失败；CSV为人工提供；RETAINED_REAL：Filtered6行→2暂存；历史库7候选；D14 HTTP200/7未校验；USER_PROVIDED_REAL：D20 CSV | Retained/Received/Csv/OwnerCsvRegistry 已有；实际批准的当前CSV闭环未完成；D8真实保留数据2候选、1目标receipt；isolated_business且production_authorized=false | NEEDS_AUTHORIZED_REAL_VALIDATION |
| 高德地图 | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| 百度地图 | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| 中国企业登记候选 | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| 马来西亚 CIDB | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| 印尼 AHU | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| 越南企业登记 | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| 泰国 DBD | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| Kompass | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| OpenCorporates | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| Foursquare API / Enterprise | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| D&B | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |
| Companies House | 仅研究目录/禁用候选；未发现该来源可执行 Provider；UNKNOWN：未找到本仓库可信真实成功批次 | 无该来源运行适配器证据；无端到端入库证据 | NOT_IMPLEMENTED_OR_DISABLED |

来源登记的完整产品/别名/文件证据见能力矩阵JSON/CSV；12个候选的“未实现”是当前检索/调用链结论，不是外部服务不存在。高德/百度/商业目录代码许可与数据使用权分开；本轮未对外查新条款或使用商业API。

辅助源：BBBike是OSM文件交付渠道；geoBoundaries提供行政边界；当前未找到可核验的Nominatim企业Provider，不计为已实现；官网补充代码具备HTTPS/DNS/robots/权利/身份核对，但TASK4程序实际官网提取HTTP为0，不能宣称已有全球官网采集成功。辅助来源不扩大为新增企业Provider。

### 国家与来源优先级

| 国家 | 现有基础 / 下一步限制 |
| --- | --- |
| SG | ACRA身份+OSM/Overture地点；Google可选 |
| MY | 已有MY地图历史；CIDB仅研究 |
| ID | OSM/Google候选，AHU研究 |
| VN | OSM/Google候选，registry研究 |
| TH | OSM/Google候选，DBD研究 |
| PH | 国家配置；无已实现菲律宾登记连接器证据 |
| CN | 高德/百度/登记均禁用研究；Google不可用性不在本轮联网判断 |
| AU | 国家配置；仅按来源许可逐项评估，不推断官方登记API可用 |
| AE | 国家配置；仅按来源许可逐项评估，不推断官方登记API可用 |
| US | 国家配置；没有实现统一美国登记连接器证据 |
| CA | 国家配置；仅按来源许可逐项评估，不推断官方登记API可用 |
| DE | 国家配置；仅按来源许可逐项评估，不推断官方登记API可用 |
| FR | 国家配置；仅按来源许可逐项评估，不推断官方登记API可用 |
| IT | 国家配置；仅按来源许可逐项评估，不推断官方登记API可用 |

SG优先，先ACRA主体身份和原Worker目标/原生回读，再补OSM/Overture地点及独立证据关联。MY已有历史地图证据可随后接管；ID/VN/TH/PH/CN/US按许可、可获取性和维护成本推进，不以国家数为验收目标。Google只有在字段/保留/计费条件满足且确有净价值时接入。

## 第四章：每个实际来源的完整链路

### 4.1 ACRA：四条路径必须分开

**Filtered Download（真实历史成功）**：原授权与限额→metadata→initiate→poll→官方签发文件→九列CSV→Local Company/SSIC/活跃状态/UEN→ACRAService.stage→候选/观察/待人工复核。Task5.2.4六次HTTP/1066字节6行中4非活跃被排除、2暂存；后续批次累计到当前7候选。此路径不是“只有离线Adapter没有真实代码”；真实实现为filtered_transport.py与batch_executor.py。[filtered · FilteredDownloadClient:184](../../../src/verdantrock_leads/b2b_sources/acra/filtered_transport.py)；[batch · execute_batch:107](../../../src/verdantrock_leads/b2b_sources/acra/batch_executor.py)；[task524 · 文件:1](TASK5_2_4_ACCEPTANCE_REPORT.md)；[acra-stage · stage:140](../../../src/verdantrock_leads/b2b_sources/acra/service.py)

**Datastore（真实响应但Schema未过）**：D14单次GET→HTTP200/2527字节/7 records→response_schema_stopped→未保存合格投影/未封存/未Worker提交。早期409、D14成功HTTP与D17未再请求是不同阶段。原文未保留，无法定位strict schema具体失败条件；不能再写“从未取得Datastore真实响应”，也不能把7行补成7家有效企业。[d14 · 文件:1](../d-series/D14_ACCEPTANCE.md)；[d17 · 文件:1](../d-series/D17_ACCEPTANCE.md)；[datastore · 文件:1](../../../src/verdantrock_leads/lead_collection/acra_datastore.py)

**人工CSV（USER_PROVIDED_REAL）**：D20 receipt 7a19d2d5-013a-4d61-9885-bc42ddd7bda4/revision0，文件45802100字节，SHA f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547，声明更新2026-10-14；3接受观察，2历史见过UEN+1未见。接收文件不证明当前官方API持续可用，也不证明CSV当前仍有合法保留/执行权。OwnerCsvReception→OwnerBusiness→Publication→OwnerCsvProvider→commit_batch→BusinessIngress的代码已存在，但当前真实批准/封存/执行/正式目标链尚未完整验收。CSV是本地零网络，maximum_requests=0，Usage=N/A，不得为其制造Usage或Filtered六HTTP回执。[csv · 文件:1](../../../src/verdantrock_leads/lead_collection/acra_csv.py)；[owner-csv · OwnerCsvReception:15](../../../src/verdantrock_leads/lead_collection/owner_csv.py)；[owner-business · recover:204](../../../src/verdantrock_leads/management/owner_business.py)；[owner-provider · 文件:1](../../../src/verdantrock_leads/worker/owner_csv_provider.py)；[business · BusinessIngress:20](../../../src/verdantrock_leads/lead_collection/business_ingress.py)

**历史重放（RETAINED_REAL）**：D8保留真实候选经原Worker→同一隔离Target原子候选/receipt→Windows列表/复核/重开，已存在真实非synthetic结果；但new_collection=false、production_authorized=false。这条已完成能力必须保留，不重复实现，也不能扩大为实时/生产通过。

Filtered接收的六回执、Datastore单响应、人工CSV接收/Single Owner协议各有不同证据要求，绝不能互造。原企业登记行业代码仅是候选依据，ACRA登记主体≠实际工厂或已授权销售客户。

### 4.2 OSM

```mermaid
flowchart LR
  A[新批准 Overpass 或合法PBF] --> B[完整性/范围/ODbL/版本/原始ID]
  B --> C[OSMSource或本地解析]
  C --> D[Candidate与质量评估]
  D --> E[许可包与OsmPackageRegistry 原Worker]
  E --> F[OsmIngress 独立ODbL事务和receipt]
  F --> G[MapBridge许可投影与Windows地点页]
  G --> H[与ACRA主体独立人工关联]
```

上图是目标链路；B之前SG合格当前包尚缺。MY历史27要素的旧直接落盘已存在。Task5/5.1 SG HTTP504确认的是网关超时类别，不证明端点内部根因；D10另一次超时是否交接未知且一次批准已消耗。不存在本轮“修好504”的证据。BBBike全SG文件大小超过原cap，不能自动提高cap或换端点。OSM node/way/relation、bbox中心/坐标代表点不是实际生产厂房证明。[legacy-osm · OSMSource:55](../../../src/verdantrock_leads/multi_source/osm.py)；[osm-pbf · 文件:1](../../../src/verdantrock_leads/lead_collection/osm_pbf.py)；[osm-ingress · OsmIngress:11](../../../src/verdantrock_leads/lead_collection/osm_ingress.py)；[task51 · 文件:1](TASK5_1_ACCEPTANCE_REPORT.md)；[d10 · 文件:1](../d-series/D10_REAL_TRIAL_RESULT.md)

### 4.3 Overture

旧路径：release/STAC→Arrow S3 Dataset→bbox/列投影→adapt_overture→分类/去重→旧主库5条主体/地点/来源→OvertureMapBridge。新受控路径已有区域资产/元数据/hash/Range/解码预算→本地筛选，但尚缺被批准的真实Places资产到原治理Worker与来源特定目标的完整闭环。多来源wrapper的一次arrow_extraction不是底层GET次数。[providers · OvertureAdapter:30](../../../src/verdantrock_leads/providers.py)；[adapt · adapt_overture:101](../../../src/verdantrock_leads/providers.py)；[legacy-overture · OvertureSource:11](../../../src/verdantrock_leads/multi_source/overture.py)；[locator · select_local_records:54](../../../src/verdantrock_leads/multi_source/overture_controlled/local_locator.py)；[parquet · batches:114](../../../src/verdantrock_leads/multi_source/overture_controlled/parquet.py)；[overture-read · OvertureMapBridge:44](../../../src/verdantrock_leads/lead_collection/overture_bridge.py)

R3-04-02固定OvertureMaps2.1.1 commit 3e693010468962c7cac6246904117fd2b42f6a0e；移植4函数约56行，32个唯一原型检查历史通过。可信公开division样本11553行不是企业Places；全文件超过原A的2MiB约束，公平比较使用派生512行；strict/inclusive、NULL及解码限制存在差异。原型实测未证明C优于A，已可退役生产LOC为0。因此目前不建议为替换Reader启动生产接管，资产/权利/真实Worker/Target比Reader重写优先。[prototype · 文件:1](../oss/OSS-01.2-R3-04-02_ACCEPTANCE_REPORT.md)

### 4.4 Google Places

配置/单次授权→Text Search New POST / Field Mask / paging→内存Candidate→只保存Place ID与统计→来源诊断/历史账本。Details GET有实现，不等于已有对应真实Details成功证据。Task3.1 HTTP400原因当时未知，Task3.2后续诊断与更新凭据复测成功为不同阶段；成功一次20ID不应与累计38ID混为同批。

当前配置关闭；本次不检查Key值、Billing或账户。现有政策明确IDs-only且禁止把Google内容直接写CRM，这是数据权利边界，不能作为解析bug去除。应取得当前条款/许可/字段保留与计费证据后再决定是否值得接入Worker。开源Google抓取器不能解决这类数据权利条件。[google · GooglePlaces:48](../../../src/verdantrock_leads/multi_source/google_places.py)；[legacy-service · search_source:82](../../../src/verdantrock_leads/multi_source/service.py)；[task32 · 文件:1](TASK3_2_ACCEPTANCE_REPORT.md)

### 4.5 其他来源

其余12来源族均为“研究/禁用配置→（没有完整真实Adapter/字段合同证据）→（没有该来源Worker绑定）→（没有正式目标receipt）→目录/草稿”。每个来源独立列在full-chain-matrix，不把这类空链路表述为已经接通。Companies House在研究目录中，不能因为国家目录没GB就遗漏；PH/US在国家目录中，也不能反推已有当地企业注册接口。

## 第五章：遗留问题清单

本轮共登记22个审计观察：{'P0': 13, 'P1': 6, 'P2': 2, 'P3': 1}。**LRI-F是本轮观察键，不是第二套唯一问题台账**；历史ID/状态/89条记录原样保留。跨链路观察可关联同一历史问题，但不重复创建其历史ID。P0包含“来源选中时必须满足的外部准入条件”，并不全部属于代码缺陷；Google和未实施国家的P0不会自动成为ACRA离线试点的依赖。

| 编号 | 等级 / 根因类别 | 问题 / 业务影响 | 证据 |
| --- | --- | --- | --- |
| LRI-F01 | P0 / WORKER | 真实 Provider 尚未组成当前治理 Worker 的完整执行能力；阻止获准后的持续真实执行；已有离线成功不弥补该缺口。 | [worker-gate · _provider_gate:38](../../../src/verdantrock_leads/worker/service.py)；[fence · ExecutionFence:102](../../../src/verdantrock_leads/worker/execution_fence.py)；[dev · services:30](../../../scripts/d24_environment.py) |
| LRI-F02 | P0 / BUDGET | 旧来源执行与现代统一预算权威尚未取得完整接管证明；阻止真实执行统一预算和安全接管；不是已证明当前API正在绕过权限，也不否定P0-07旧Worker修复。 | [legacy-cli · 文件:1](../../../src/verdantrock_leads/multi_source/cli.py)；[legacy-service · search_source:82](../../../src/verdantrock_leads/multi_source/service.py)；[legacy-usage · _require_legacy_writer:23](../../../src/verdantrock_leads/multi_source/usage.py) |
| LRI-F03 | P0 / BUSINESS_INGRESS | 已有 BusinessIngress 不代表正式非空业务库已接管；阻止正式入库；已完成的D8真实隔离入库仍有效。 | [business · BusinessIngress:20](../../../src/verdantrock_leads/lead_collection/business_ingress.py)；[osm-ingress · OsmIngress:11](../../../src/verdantrock_leads/lead_collection/osm_ingress.py)；[commit · commit_batch:6](../../../src/verdantrock_leads/worker/batch_commit.py) |
| LRI-F04 | P0 / STORAGE | 历史数据与当前桌面工作区、目标路径未形成同一业务闭环；阻止当前页面看到已获准正式入库的真实线索；不能据此认定历史记录丢失或列表API坏了。 | [read · LeadCollectionService:19](../../../src/verdantrock_leads/lead_collection/service.py)；[api · create_app:137](../../../src/verdantrock_leads/api/app.py)；[desktop-db · operation:"leads":33](../../../desktop/src/api/ConnectedDatabasePage.tsx) |
| LRI-F05 | P0 / AUTHORIZATION | 真实 Owner 与执行/写入授权不能由 DEV_LOCAL 代替；阻止真实执行和正式入库，是必要授权边界，不是应删除的代码缺陷。 | [owner-csv · OwnerCsvReception:15](../../../src/verdantrock_leads/lead_collection/owner_csv.py)；[owner-business · recover:204](../../../src/verdantrock_leads/management/owner_business.py)；[api · create_app:137](../../../src/verdantrock_leads/api/app.py) |
| LRI-F06 | P0 / DATA_RIGHTS | 候选来源准入与当前数据权利未取得可执行证据；阻止获准范围以外真实获取与正式入库；不把这23条改为“已启用”。 | [catalog · Supplier:21](../../../src/verdantrock_leads/b2b_sources/catalog.py)；[router · 文件:1](../../../src/verdantrock_leads/lead_collection/router.py)；[business · BusinessIngress:20](../../../src/verdantrock_leads/lead_collection/business_ingress.py) |
| LRI-F07 | P0 / SCHEMA | ACRA Datastore 曾响应但严格协议未形成可接收包；阻止该Datastore批次获取后标准化及正式入库；不阻止另选合法人工CSV/Filtered试点。 | [d14 · 文件:1](../d-series/D14_ACCEPTANCE.md)；[d17 · 文件:1](../d-series/D17_ACCEPTANCE.md)；[datastore · 文件:1](../../../src/verdantrock_leads/lead_collection/acra_datastore.py) |
| LRI-F08 | P0 / AUTHORIZATION | 真实用户 CSV 尚未完成当前 Single Owner→原Worker闭环；阻止该真实文件正式入库；CSV解析与原Worker适配代码已存在，不应重写。 | [csv · 文件:1](../../../src/verdantrock_leads/lead_collection/acra_csv.py)；[owner-csv · OwnerCsvReception:15](../../../src/verdantrock_leads/lead_collection/owner_csv.py)；[owner-provider · 文件:1](../../../src/verdantrock_leads/worker/owner_csv_provider.py) |
| LRI-F09 | P0 / PROVIDER_INTEGRATION | 新加坡 OSM 缺少当前合格有界来源包；阻止SG真实获取/真实ODbL正式闭环；MY27要素不代表SG成功。 | [task51 · 文件:1](TASK5_1_ACCEPTANCE_REPORT.md)；[d10 · 文件:1](../d-series/D10_REAL_TRIAL_RESULT.md)；[osm-pbf · 文件:1](../../../src/verdantrock_leads/lead_collection/osm_pbf.py) |
| LRI-F10 | P0 / PROVIDER_INTEGRATION | Overture Places 实际资产接收和受控执行仍比Reader替换优先；阻止当前受控真实获取和自动正式入库；移植四函数不能解决资产/权利/治理。 | [providers · OvertureAdapter:30](../../../src/verdantrock_leads/providers.py)；[legacy-overture · OvertureSource:11](../../../src/verdantrock_leads/multi_source/overture.py)；[locator · select_local_records:54](../../../src/verdantrock_leads/multi_source/overture_controlled/local_locator.py) |
| LRI-F11 | P0 / DATA_RIGHTS | Google 当前可用性和企业内容持久化不等于历史IDs成功；阻止Google真实获取及企业内容正式入库；Google不是SG首闭环必选依赖。 | [google · GooglePlaces:48](../../../src/verdantrock_leads/multi_source/google_places.py)；[legacy-service · search_source:82](../../../src/verdantrock_leads/multi_source/service.py)；[task32 · 文件:1](TASK3_2_ACCEPTANCE_REPORT.md) |
| LRI-F12 | P0 / PROVIDER_INTEGRATION | 其他12来源族是研究/候选，不是已有全球运行能力；阻止这些来源真实获取和正式入库；不作为已实现4来源的统一故障。 | [catalog · Supplier:21](../../../src/verdantrock_leads/b2b_sources/catalog.py)；[router · 文件:1](../../../src/verdantrock_leads/lead_collection/router.py) |
| LRI-F13 | P0 / SCHEDULER | 自动调度合成闭环不能证明每日真实净新增；阻止持续自动采集验收；不能再重做已通过Worker架构。 | [runtime · Worker:48](../../../src/verdantrock_leads/worker/runtime.py)；[fence · ExecutionFence:102](../../../src/verdantrock_leads/worker/execution_fence.py)；[desktop-control · export:17](../../../desktop/src/api/CollectionControlPanel.tsx) |
| LRI-F14 | P1 / RECOVERY | 旧 ACRA batch 与新跨库恢复不能混认同一完成事实；影响失败后重复提交/重复计量判断；当前未运行重现或证明旧路径发生重复。 | [batch · execute_batch:107](../../../src/verdantrock_leads/b2b_sources/acra/batch_executor.py)；[commit · commit_batch:6](../../../src/verdantrock_leads/worker/batch_commit.py)；[recover · recover_committed_batch:40](../../../src/verdantrock_leads/worker/batch_commit.py) |
| LRI-F15 | P1 / IDENTITY_MATCHING | 企业、注册主体、地点与工厂仍需独立证据关联；影响真实线索质量和去重净新增，不允许地点数量冒充企业数。 | [models · 文件:1](../../../src/verdantrock_leads/models.py)；[relations · 文件:1](../../../src/verdantrock_leads/lead_collection/relationships.py)；[acra-stage · stage:140](../../../src/verdantrock_leads/b2b_sources/acra/service.py) |
| LRI-F16 | P1 / NORMALIZATION | ACRA SSIC命中不证明混凝土生产经营或有效客户；影响准入及销售用途；自动提升会制造虚假“有效线索”。 | [acra-stage · stage:140](../../../src/verdantrock_leads/b2b_sources/acra/service.py)；[task524 · 文件:1](TASK5_2_4_ACCEPTANCE_REPORT.md)；[enrich · EnrichmentService:22](../../../src/verdantrock_leads/enrichment/service.py) |
| LRI-F17 | P1 / FRONTEND | 真实结果的当前Windows展示/导出验收仍缺独立证据；影响负责人确认实际业务可用；静态路由/HTTP200不能代替原生回读。 | [desktop-page · export { default }:2](../../../desktop/src/pages/leads/DatabasePage.tsx)；[desktop-db · operation:"leads":33](../../../desktop/src/api/ConnectedDatabasePage.tsx)；[desktop-source · export:17](../../../desktop/src/api/SourceWorkspace.tsx) |
| LRI-F18 | P2 / INTERNAL_CODE | 读取端先投影再Python筛选，有规模上限；影响大规模读取效率/完整计数；现阶段不证明数据丢失。 | [read · LeadCollectionService:19](../../../src/verdantrock_leads/lead_collection/service.py)；[bridges · 文件:1](../../../src/verdantrock_leads/lead_collection/bridges.py)；[overture-read · OvertureMapBridge:44](../../../src/verdantrock_leads/lead_collection/overture_bridge.py) |
| LRI-F19 | P1 / NORMALIZATION | 跨来源契约存在多代模型，生产字段映射尚未全覆盖；影响字段版本/许可传递、真实来源交接与正式入库完整性。 | [adapt · adapt_overture:101](../../../src/verdantrock_leads/providers.py)；[google · GooglePlaces:48](../../../src/verdantrock_leads/multi_source/google_places.py)；[legacy-osm · OSMSource:55](../../../src/verdantrock_leads/multi_source/osm.py) |
| LRI-F20 | P3 / INTERNAL_CODE | Reader开源替换暂无已证明净维护收益；不阻塞真实闭环；强行替换反而增加语义风险。 | [prototype · 文件:1](../oss/OSS-01.2-R3-04-02_ACCEPTANCE_REPORT.md)；[locator · select_local_records:54](../../../src/verdantrock_leads/multi_source/overture_controlled/local_locator.py)；[parquet · batches:114](../../../src/verdantrock_leads/multi_source/overture_controlled/parquet.py) |
| LRI-F21 | P1 / INTERNAL_CODE | 生产Arrow安全遗留不能用候选原型通过代替整改；影响未来不可信真实Parquet处理准入，不是本轮修改依赖许可。 | [r2 · 文件:1](../oss/OSS-01.2-R2_SECURITY_SUPPLY_CHAIN_REPORT.md)；[prototype · 文件:1](../oss/OSS-01.2-R3-04-02_ACCEPTANCE_REPORT.md) |
| LRI-F22 | P2 / UNKNOWN | 历史外部失败根因仍不能补猜；影响诊断效率，不能靠无授权重试获得“修复”。 | [d10 · 文件:1](../d-series/D10_REAL_TRIAL_RESULT.md)；[d14 · 文件:1](../d-series/D14_ACCEPTANCE.md)；[task51 · 文件:1](TASK5_1_ACCEPTANCE_REPORT.md) |

每项20余字段（当前状态、历史ID、国家、函数/行、证据、原因、3类阻断、代码/外部/供应商需求、解决方式、依赖、验收）见 [findings.json](evidence/lead_real_ingress_audit_01/findings.json) 与CSV。不是所有P0都应立刻改代码；安全拒绝是正确行为。未经批准不得移除Owner、空库、source rights、queue_guard或admission_guard来使测试通过。

## 第六章：根本原因与历史差异

过去难以稳定获得真实线索，不是一个Parquet解码器问题：**旧一次性真实试验、现代常设治理、隔离目标、日常桌面读库与业务身份准入分别成立，却尚未对同一当前来源/批准/Run/目标形成完整组合。** 外部响应可能失败，成功响应也可能Schema不合格；合格记录进入暂存也不自动满足企业/工厂/客户准入。

历史D6两项尚未解决；D10真实SG ODbL闭环仍缺合格来源包；D11消费授权显示已修好但旧超时根因仍未知；D13接收/PBF技术实现不代表外部资产已获；D14实际响应失败在Schema；D17只是新批准前准备；D19接收界面与D20人工文件不等于D22真实Owner执行；D23旧fixture装配问题已被D24/D25关闭，不能沿用其旧审计结论误报当前缺失。D26.5/D26.6的控制、旧Worker围栏和跨库恢复合成成果保留为既有能力，不再重造Worker。

本轮未发现可依据现有只读证据断言的“当前外部服务已经修好/凭据有效/某字段肯定错误”。D14失败原文不可恢复、D10远端交接不可证实，都保持UNKNOWN。当前文件计数不是授权有效性测试；当前库读取成功不是Windows原生验收。

## 第七章：开源复用建议

| 能力 / 当前位置 | 建议 | 新依赖/二进制及限制 | 对真实阻塞的作用 |
| --- | --- | --- | --- |
| PyArrow Dataset / providers、locator、parquet | 保留成熟解码、列投影、batch扫描；安全版本单独任务 | 已有二进制；生产23与候选26边界、<24约束不改；历史安全问题仍需处理 | 可减少通用读取重复，不能取得来源许可/生产授权 |
| OvertureMaps Reader/Writer四函数 | 仅小型GeoParquet schema/output助手条件复用；暂不替换Reader | 固定Commit/文件SHA/版权/许可证；纯函数不引入CLI/字体 | 已证明的净维护收益不足；不解决资产和Worker接管 |
| DuckDB | 复杂聚合/多文件离线分析有明确需求再原型 | 当前未纳入生产；新增原生二进制/许可/安全/Windows成本 | 不解决Owner、来源或目标receipt，不为本闭环新增 |
| OSM/PBF解析 | 复用已有Pyosmium/现有PBF适配，补合格包 | 已有原生处理、Windows兼容需保留既有证据；ODbL单独 | 主要缺口是合法有界SG包与真实闭环，不是重新造解析器 |
| Shapely地理计算 | 保留现有成熟组件和真实bbox/边界语义 | 已有GEOS原生；坐标/CRS/点与工厂概念不混 | 改善空间准确性，不能证明企业运营关系 |
| CSV/JSON | 保留标准库和既有有界解析/Schema | 无需pandas/dlt/新数据库；大文件/NULL/文本SSIC约束 | 首先用已完成解析打通批准与Worker，避免重复实现 |
| 名称/实体匹配 | 保留RapidFuzz为建议工具、UEN精确身份与人工复核 | Dedupe/Splink/OpenRefine未在本轮实测，不引入训练/服务依赖 | 字符串相似度不能取代法律主体与工厂关联 |
| 质量规则 | 复用既有验证/证据/unknown分层 | 未发现需要新质量平台的证据 | 优先补实际来源字段合同与真实结果核对 |

许可证按内部使用方式和实际来源登记；技术能力、软件许可证和数据服务条款分开。当前不把无关字体商业分发审计放在真实接入关键路径，也不宣布供应链未决项通过。Worker、UsageLedger、Single Owner、UNKNOWN、发送围栏、BusinessIngress、UEN及人工准入继续自主控制。

## 第八章：后续开发路线

完整中型任务定义、输入/输出、修改/禁止范围、依赖和验收在 [LEAD-REAL-INGRESS-AUDIT-01_IMPLEMENTATION_ROADMAP.md](LEAD-REAL-INGRESS-AUDIT-01_IMPLEMENTATION_ROADMAP.md)；机器表在roadmap.json。本轮仅规划，未启动任何修复/来源接入/生产升级，也不启动R3-04-03。

```mermaid
flowchart TD
  T1[LRI-01 原权威接管旧入口] --> T4[LRI-04 原Worker与唯一目标]
  T2[LRI-02 Owner及来源目标范围] --> T3[LRI-03 合格ACRA包]
  T3 --> T4
  T2 --> T4
  T4 --> T5[LRI-05 Windows真实回读与准入]
  T5 --> T6[LRI-06 OSM ODbL闭环]
  T5 --> T7[LRI-07 Overture Places闭环]
  T5 --> T8[LRI-08 实际自动时隙与恢复]
  T6 --> T8
  T7 --> T8
  T8 --> T9[LRI-09 可选Google与下一国家]
```

LRI-08只依赖最终纳入自动计划的来源，不强制先接所有地图；CSV/历史包的零网络业务链可在真实网络路径尚未获准时先完成。生产Arrow安全整改为独立明确任务，不能在本审计或原型内偷偷升级。

## 第九章：最终真实业务验收标准

| 层次 | 必须具有的证据 | 不能代替它的证据 |
| --- | --- | --- |
| 真实获取 | 新且有效授权、原请求Key/额度/来源/版本/完整响应或合法人工包；来源性质明确 | 历史文件、HTTP200、合成Transport |
| 标准化 | 原始字段→DTO→许可/身份/版本/证据映射，异常/NULL/范围/CRS解释 | 行数相同或只解析名称 |
| 原Worker | 原Run/Operation，租约/权限/预算正确；零网络Usage N/A | 直接CLI导入、fixture运行成功 |
| 正式目标 | 唯一批准路径/写入权威，目标行+receipt原子，旧数据完整 | isolated_business/production_authorized=false |
| 恢复与计量 | 原Key幂等、崩溃/并发/撤销/租约；UNKNOWN保留原预算和锁 | 换任务重发、只看completed、把SETTLED业务状态当费用结算 |
| 原生读取 | 同一批准目标Windows列表/详情/国家/来源/复核/重开；许可导出 | 路由存在、Toast、旧D8截图或编译成功 |
| 持续自动 | 实际到期时隙、每日预算/急停、跨重启真实净新增逐条回执 | 打开开关、配置14国、累计fixture处理数 |
| 业务资格 | 主体/地点/工厂/行业/销售分别有合法证据和人工准入 | UEN存在、SSIC命中、地图同名/标签 |

每个试点用一张同批次证据表串联上述层次；缺层就明确部分通过/未验证。已通过的独立合成控制不重复计为新的真实通过。未取得合格响应，候选数量保持未知，不报告当地零企业。

## 第十章：需要负责人决定的事项

1. 是否批准下一中型任务，并选择SG首批采用当前可核验人工CSV/既有真实重放还是新Filtered请求。建议先零网络合法包闭环；历史授权不重用。
2. 指定唯一业务目标及本轮只验隔离业务还是申请后续正式接管；非空历史库不能清空或复制后更改authority_path冒充新权威。
3. 唯一Owner本人通过原可信Windows入口完成需要的当前身份/政策和范围批准。工程师不请求/读取密码、PIN或私人Token，不增加第二管理员。
4. 如需新真实请求，集中批准准确产品/端点/方法/国家/字段/条件/版本/时间/请求次数/字节/费用/重试/保存范围及失败停止规则。Google另需Billing和内容使用条件；不由本审计授权。

不需要负责人逐条批准普通只读排查；也不需要为未选中的12来源、字体商业分发或Reader替换重复审批。

## 第十一章：本轮执行、测试与保护

### 实际执行

检查实际src/config/tests/docs/migrations/worker_migrations/acra_batch_migrations/scripts/desktop；根目录multi_source、worker、b2b_sources不存在，相应实现位于src/verdantrock_leads。AST索引1997个符号/209个路由装饰器是定义统计，不是209个接口实测。阅读89问题历史/最新scoped状态、关键验收和JSON原始证据，未修改台账。

本轮新增只读辅助脚本/附件与两份MD；只更新现有catalog、INDEX及功能目录的文档关联/派生输出，**不提升任何业务feature状态或历史验收结论**。AGENTS与既有未提交成果均保护。没有新的业务能力，受影响的SOURCE-ACRA/ACRA-FILTERED/SOURCE-OSM/SOURCE-OVERTURE/SOURCE-GOOGLE/WORKER-RUNTIME/WORKER-BUDGET/WORKER-RETAINED-INGRESS等仅作为文档证据索引关联。

### 测试状态和证据范围

| 项目 | 本轮状态 | 证明边界 |
| --- | --- | --- |
| 23库immutable只读Schema/聚合/quick_check | PASS | 不表示正式写入或迁移验收 |
| 四来源及12候选逐链路静态审查 | PASS（审计覆盖） | 来源持续真实业务仍未通过 |
| P0证据/影响/建议/验收字段自检 | 见validation.json最终结果 | 不解决P0本身 |
| 文档归档/链接/目录覆盖及定向门禁 | 见validation.json/command-results.json实际结果 | 只表示文档及映射完整 |
| 当前真实API/凭据/Billing/数据下载/正式入库/Windows真实操作 | NOT RUN | 本轮明确禁止；需要NEEDS_AUTHORIZED_REAL_VALIDATION |
| 无关业务回归、构建、性能和真实来源重测 | NOT RUN | 未修改业务代码，不重复历史用例 |

历史Task3/5/D8/D26/OSS测试数字只作为既有证据，没有重复计入本轮新测试。静态源码审计不是行为PASS，P0仍按findings中现状等待实施。本轮没有业务失败复测；若文档检查首次失败则保留日志和独立复核，不覆盖历史失败。

定向目录验证实际运行19项，19 PASS、0 FAIL；这些是本轮新的文档/覆盖检查，不是19项真实来源业务验收。索引生成首次出现OSError 22（index-01.txt），原命令第二次成功（index-02.txt），未更改生成器、文件权限或业务代码，具体瞬时原因UNKNOWN，首次日志保留。外部请求与生产写入测试全部NOT RUN。

### Git与完整性

开始main / da99f8f4b417526aad25c5ca9f50497db986fe94；开始前8个tracked修改、834个untracked、暂存0。baseline.json在首个本轮helper后记录835个untracked，因此835不是全由本任务新增。冻结3874个既存非敏感文件摘要，保护499逻辑文件/39路径基线/31原数据库保护组/3历史迁移副本/68原PE/756生产Arrow文件/571字体；31是历史保护库集合，不等于31个生产库。本次23只读库另作SHA前后与最终核对。旧文档经已批准迁移的逻辑路径按原迁移证明核验，不重签基线。

不读取.env、desktop-connection/token、Owner SID/私密会话、DPAPI或凭据值。未运行抓取/业务API/Worker/Store初始化/迁移；无本轮网络采集与费用。准确最终Git计数、七个可变目录文件前后摘要、数据库与保护检查在final-integrity.json；新增与修改文件准确路径/SHA在delivery-manifest.json。若有漂移，先记录，不能以本文静态描述掩盖失败。

## 附件入口

- [数据源能力矩阵](evidence/lead_real_ingress_audit_01/source-capability-matrix.json)
- [能力矩阵CSV](evidence/lead_real_ingress_audit_01/source-capability-matrix.csv)
- [逐来源完整链路与首个未证实断点](evidence/lead_real_ingress_audit_01/full-chain-matrix.json)
- [链路CSV](evidence/lead_real_ingress_audit_01/full-chain-matrix.csv)
- [16来源逐个六阶段有向链路图数据](evidence/lead_real_ingress_audit_01/source-chain-graphs.json)
- [36项配置到16来源族逐项映射](evidence/lead_real_ingress_audit_01/config-family-map.json)
- [完整遗留问题与解决/验收字段](evidence/lead_real_ingress_audit_01/findings.json)
- [问题CSV](evidence/lead_real_ingress_audit_01/findings.csv)
- [实际文件/函数/行号/SHA索引](evidence/lead_real_ingress_audit_01/code-evidence-index.json)
- [阅读资料与4份历史XML边界](evidence/lead_real_ingress_audit_01/reading-record.json)
- [后续中型任务依赖与边界](evidence/lead_real_ingress_audit_01/roadmap.json)
- [14国家范围与优先级](evidence/lead_real_ingress_audit_01/country-matrix.json)
- [真实数据证据与不可证明范围](evidence/lead_real_ingress_audit_01/real-data-evidence.json)
- [真实/保留/人工/公开/合成/未知六类定义](evidence/lead_real_ingress_audit_01/evidence-classification-definitions.json)
- [辅助来源与计数边界](evidence/lead_real_ingress_audit_01/auxiliary-sources.json)
- [89条历史问题只读快照](evidence/lead_real_ingress_audit_01/historical-issue-snapshot.json)
- [23库结构与聚合只读核验](evidence/lead_real_ingress_audit_01/database-schema-audit.json)
- [本轮独立基线](evidence/lead_real_ingress_audit_01/baseline.json)
- [审计/检查执行记录](evidence/lead_real_ingress_audit_01/command-results.json)
- [交付自检](evidence/lead_real_ingress_audit_01/validation.json)
- [最终保护/Git/数据库核验](evidence/lead_real_ingress_audit_01/final-integrity.json)
- [准确交付清单](evidence/lead_real_ingress_audit_01/delivery-manifest.json)

最终结论：**审计资料可供负责人审阅；当前全球持续真实采集与正式生产入库不具备统一通过证据。应先完成SG单一来源的授权、原Worker、唯一目标和Windows真实回读，再接地图互补和自动时隙。** 本任务不启动修复、R3-04-03或真实采集。
