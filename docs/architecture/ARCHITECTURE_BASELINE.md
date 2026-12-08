# Architecture Baseline v1.0｜绿磐科技企业软件长期架构基线

基线名称：Architecture Baseline v1.0。
基线标识：verdantrock-enterprise-architecture-v1.0。
正式批准日期：**2026-10-14**（Asia/Singapore）。
架构原则状态：**Accepted**。
批准依据：**公司软件负责人已明确确认六项核心架构原则**。
批准来源：本会话中《任务｜绿磐科技企业软件六项 ADR 正式批准与长期架构基线固化》的明确用户批准。

## 1. 基线含义与批准范围

本基线固化修订后的六项核心原则，作为后续Codex的共同技术依据。它只代表架构设计已批准，**不是软件版本、运行API版本、Provider协议版本或数据库迁移revision的升级**。不创建Git Release、标签、部署或软件发布，也不授予企业API调用、迁移、调度或代码实施权限。

每项ADR增加明确核心范围与未决实施事项；背景、原决策正文、替代方案和影响均保留。辅助文档的具体框架、接口签名、配置/表结构示例、运行参数与阶段排序作为参考设计，除本次核心原则外不自动获得最终批准。不存在六项核心原则与用户批准范围的实质冲突；原则接受与未实施能力分开记录。

## 2. Accepted Architecture Principles

| ADR | 当前状态 | 原始创建日期 | 正式批准日期 |
|---|---|---|---|
| [ADR-0001](adr/0001-single-company-modular-backend.md) | Accepted | 2026-10-14 | 2026-10-14 |
| [ADR-0002](adr/0002-desktop-and-shared-api.md) | Accepted | 2026-10-14 | 2026-10-14 |
| [ADR-0003](adr/0003-worker-and-controlled-execution.md) | Accepted | 2026-10-14 | 2026-10-14 |
| [ADR-0004](adr/0004-country-router-and-provider-contract.md) | Accepted | 2026-10-14 | 2026-10-14 |
| [ADR-0005](adr/0005-enterprise-master-and-rights.md) | Accepted | 2026-10-14 | 2026-10-14 |
| [ADR-0006](adr/0006-storage-and-deployment-evolution.md) | Accepted | 2026-10-14 | 2026-10-14 |

1. **公司内部单租户与模块化核心**：Python模块化后台，员工/部门/权限/客户分配/审计；线索采集是一个模块。CRM、市场分析、销售、研发、工作流等可独立新增，不依赖verdantrock_leads。
   **唯一逻辑权威后台**：共享主数据、业务状态和执行预算由公司控制的唯一权威后台治理。独立Worker、受控高可用或混合运行不形成另一个独立数据/额度权威；不预设物理服务器位置，不立即全面微服务化。
2. **统一客户端及稳定API**：Windows/macOS客户端访问版本化后台接口；Python核心业务在后端，客户端不直接操作共享数据库、不持有外部来源核心密钥。身份、角色和资源权限由后台验证。
3. **独立、可追溯、有界执行**：Worker与员工设备生命周期分离；持久化队列、检查点、心跳、恢复、幂等、统一配额/费用/授权。支持单次与未来管理员批准的常设授权，范围内可无人值守，期限/频率/范围/预算/来源权限仍是硬边界。首次版本发现、一次锁定、异常停止和历史保护保留。
4. **多来源分工与统一能力契约**：Country Source Router支持Multi-Provider Planning，按地点/身份/设施/联系方式用途分工，国家/地区/行业层级优先级；质量档案基于合法真实样本。Provider插件须通过接口、权利、预算和质量准入，不按每国/每来源拆微服务。高德/百度等未验证来源disabled，不放宽保存或调用范围。
5. **企业主数据及字段治理**：法人、集团、分支、工厂、地点、客户账户分别建模，稳定内部ID；来源/观察/证据追溯，身份/行业/生产能力/销售准入独立判断。可靠证据合并、审核和撤销；字段许可传播到数据库、API、日志、事件、导出、缓存等，不把地图点或旧企业自动确认成法人/工厂。
6. **渐进持久化与历史保留**：既有SQLite保留，未来共享数据库优先考虑PostgreSQL；通过Repository/UnitOfWork等抽象演进，任何迁移须保留企业、来源、复核、授权、预算、执行等。多个数据库/部署不得重复消费同一授权额度。

六条摘要分别对应六项ADR；具体原文以各ADR批准范围为准，不扩张为实施授权。

## 3. Undecided Implementation Decisions

| 事项 | 当前状态 | 决策/验证前提 |
|---|---|---|
| 本地、公司内网、云或混合物理部署 | Undecided | 另立部署影响评估及决策；源合同/地域、运维、成本与可用性 |
| 实际服务器OS、服务商和运行地域 | Undecided | 随物理部署独立确认；不预先固定任何厂商/OS |
| 最终桌面框架 | Undecided / 待真实验证 | Tauri 2优先验证、Electron备用；Windows/macOS实测后决定 |
| PostgreSQL正式迁移时间/切换方案 | Undecided | 隔离副本、备份、方言/数据/权限/账本校验和独立迁移授权 |
| 常设授权实际频率、有效期、范围、调用/费用/资源额度 | Undecided | 正式管理员批准有界参数；本次未签发授权 |
| 正式调度启用时间 | Undecided | 队列/Worker/授权/预算及异常停止验收后另获启用批准 |
| Provider Quality Profile正式权重和实际排名 | Undecided | 适当使用权的真实样本、方法/基线、未知指标处理与审核 |
| 未验证来源及商业用途合同 | Undecided / 未准入 | 产品/字段/用途/CRM存储/导出/地域/期限独立核实，未通过保持disabled |
| 具体业务模块开发顺序 | Undecided | 用户审阅正式批准报告后选择下一有界任务；路线编号不是排期批准 |
| 具体API框架/传输、身份实现、队列、接口字段/Schema及参数 | 待实施任务验证/定案 | 原设计保留参考，稳定接口和安全原则已接受；具体选型不因Accepted自动实施 |

## 4. 当前暂不实施的能力

不实施或启用新的共享后台、微服务、Provider重构、Worker/定时调度、真实企业查询、资料爬取、桌面客户端、云部署、PostgreSQL迁移、数据库字段转换或销售准入。用户先审阅正式验收报告再安排开发。Accepted不表示这些能力已实现、已测试或已发布。

既有任务1–5.2.9功能/代码/三库/授权/预算/失败标记和历史数据保留。历史真实验收不被架构批准重写：A/C登记试点已通过的范围保留；扩展三任务未完成、业务确认未知仍保持原义。当前审计事实见 [AUDIT](../acceptance/platform/architecture/AUDIT.md)，本次没有重新运行历史真实请求或pytest。

## 5. 当前采集项目与未来平台

verdantrock_leads是当前采集实现包，保留CLI、适配器、规则、许可、UEN、人工复核和账本。未来通过兼容门面接入平台的lead_collection/enrichment业务模块，不能把整个未来平台挂在这个包之下。共享身份、主数据、证据、任务/授权/预算、审计和配置通过独立稳定应用接口提供。

一般新增模块拥有自己的业务规则/表/repository，跨模块读写使用拥有者应用/查询接口、受控投影或获准事件，禁止无必要跨模块SQL或导入他模块ORM。关闭采集模块时CRM、销售、市场分析、研发等仍可使用其所需共享能力；采集数据只能作为可选、合规的输入。

## 6. 新模块和Provider的共同接口要求

- 模块明确数据所有权、公开命令/查询、权限与事件版本；组合根装配，禁止循环依赖和把所有业务塞进共享内核。
- Provider声明manifest、国家/用途、身份粒度、查询/投影/过滤/版本/分页能力和权利/成本；按 [CONTRACTS](CONTRACTS.md) 的能力契约接入，地图/登记/设施不强制同一粒度。
- 既有协议通过兼容桥复用，不重写已成功Filtered Download；具体实现须契约/安全/资源测试，不能只因接口存在就宣称真实接通。
- Router产生有界多来源计划、角色分工、依赖/优先级/质量引用；准入权利、有效单次/常设授权、Provider与公司统一预算均通过后才执行。
- RightsGrant及字段证据贯穿入库、API/事件/日志、导出/缓存；未知权利失败关闭，不由用户网络授权或来源收费替代合同。
- API/Provider/事件/配置/分类体系/数据库版本分别管理，保持旧CLI、稳定ID和历史授权兼容；具体实现定义另行验收，不改变v1.0架构版本来假装软件版本升级。

全球线索采集的来源和组件选型执行 [Zero-Cost-First](../../AGENTS.md#线索质量优先的技术治理原则)。优先有明确许可的免费数据、成熟开源及公司可控的本机处理。免费方案经获权实测仍有重大覆盖或质量缺口时，商业补充交 Single Owner 审查。按单条合格线索综合成本评价，沿用原质量、许可、Provider、Worker、预算与审计门禁。本条是采集选型约束，现行 Accepted ADR 的批准范围及物理部署待决事项继续按原文执行。

## 7. 架构变更流程

后续Codex任务首先读取本基线及相关ADR。一般业务功能若遵守基线，仅确认功能范围并完成对应测试/数据保护，不需要每次重批六项架构。

以下任一情况先作架构影响评估：模块数据所有权变化；新增独立微服务；统一Provider契约变化；授权/预算安全模型变化；企业主数据语义或来源许可边界变化；共享后台权威变化；重大数据库迁移；固定新物理部署模式。

流程：

1. 列明受影响ADR、模块/接口/数据、许可/授权/费用、历史兼容与运行风险，区分实现细化和原则改变。
2. 提出可审查方案及验证/回滚要求。范围内一般细化通过具体任务确认；重大边界/原则变更先新增Proposed ADR，等待负责人批准。
3. 新ADR明确Supersedes ADR-xxxx（适用时）；批准后旧ADR可记Superseded及被取代ID/日期，但保留原正文、创建/批准日期与历史。不得直接覆盖旧决策。
4. 原v1.0作为批准快照保留；后续基线新增明确版本及变更记录，引用新旧ADR关系，不静默改写v1.0的批准范围或当时摘要/指纹。
5. 架构批准与执行权分开。新API请求、迁移、部署、调度启用或发布仍按任务和有效操作授权执行；本次没有授权其中任何操作。

## 8. 已批准ADR内容指纹

以下SHA256对应本次Accepted ADR的UTF-8文件字节，用于后续核对同一批准记录。只包含架构文件，不保存密钥/业务数据哈希。指纹是工程核对手段，不是电子签名或第三方时间证明；审批依据是本会话明确用户批准。后续状态改为Superseded等使文件指纹变化时，用新变更记录/基线解释，不能覆盖本历史指纹。

| 文件 | SHA256（Accepted快照） |
|---|---|
| adr/0001-single-company-modular-backend.md | 32a9664f92ca8ba2e33c65dd0935eb4be024899e4b7fee6ea0256fec24dbd02e |
| adr/0002-desktop-and-shared-api.md | ce6495f731cca85065657dcb3f60627f837f44039d080f07c6b221090939fd4d |
| adr/0003-worker-and-controlled-execution.md | 0b7c22070d2da51adf8a812e8954a9180e170e36c58211cdb483f6f023689a47 |
| adr/0004-country-router-and-provider-contract.md | dc80455eb4ca5c2989727ab557d7d1639487949c46aef431a43681332a2d3b28 |
| adr/0005-enterprise-master-and-rights.md | 58e92b83cea30a5d4b9b6595c8a3737b531163cb9500fef663a5b13f8f08d667 |
| adr/0006-storage-and-deployment-evolution.md | 085ca651fef56a00a679d7498485d36b4c8a522c679f5cdbd32d572ea098e5f7 |

批准前Proposed修订稿指纹如下，用于将本次状态变更追溯到审阅稿；原正文与历史仍保留在各ADR及批准记录中。

| ADR | SHA256（批准前Proposed修订稿） |
|---|---|
| 0001 | ae4145d1aada110623e6624534462d1905790e9e6e0ceba3713ae1d8162a3386 |
| 0002 | 546015bafc49f3f70f2298f2d1417ba89df25fd1d1e2da838aba14d199a18e1d |
| 0003 | f94304abdf25110ca72c27232b2404e973c36a3fe9a89795a9934ad6d6f95c90 |
| 0004 | c4b592edcd11d9de13383c9484fb1189ec1a0c25a8dbbc2ae41b32d37506b9eb |
| 0005 | 4588c9baeae16aec1c7ade2f227318a86681cd19a649e76e2375134b610eeaba |
| 0006 | c853e2cf7a70f1ab01713df9173bd0654491895612872e70aebcb07bd6e7ab92 |

## 9. 文档索引

- [六项ADR当前索引](adr/README.md)与各决策的批准范围/未决事项。
- [正式批准验收报告](../acceptance/platform/ARCHITECTURE_ACCEPTANCE_REPORT.md)。
- [总体设计导航](README.md)、[总体架构](SYSTEM_ARCHITECTURE.md)、[接口与运行契约](CONTRACTS.md)。
- [主数据及许可治理](DATA_GOVERNANCE.md)、[成果保留与候选演进路线](../acceptance/platform/architecture/EVOLUTION_PLAN.md)。
- [历史项目审计](../acceptance/platform/architecture/AUDIT.md)、[历次及本次文档核验](../acceptance/platform/architecture/VALIDATION.md)。

## 10. 基线变更记录

| 日期 | 基线版本 | 决策状态与范围 | 实施情况 |
|---|---|---|---|
| 2026-10-14 | Architecture Baseline v1.0 | 六项修订核心原则Proposed → Accepted；未决技术/运行参数单独列出 | 仅文档治理，无代码/数据/运行/发布变更 |
