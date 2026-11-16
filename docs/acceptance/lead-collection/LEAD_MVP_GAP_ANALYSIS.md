# Lead Collection MVP v1.0｜现状与缺口审计

审计日期：2026-10-15（Asia/Singapore）。状态：**规划建议，待批准实施；MVP尚未验收通过**。

遵循 [Architecture Baseline v1.0](../../architecture/ARCHITECTURE_BASELINE.md) 及六项 Accepted ADR。本次只读核验本地代码、配置、数据库和既有真实证据，不联网、不运行采集、不签发授权、不修改业务状态。MVP v1.0是目标交付名称，不改变当前软件0.3.0、API或数据库版本。

## 1. 结论及MVP边界

现有系统已经具备可复用的真实采集基础，**目前交付形态仍是多个CLI和来源工作流，不是已完成的全球自动线索产品**。最需要补齐的是双来源业务闭环、统一编排入口、常设授权下的每日Worker，以及查询/地图/桌面应用接口。无需重新开发ACRA Filtered Download、OSM、Overture、Google请求协议或既有UEN去重。

建议MVP先覆盖**新加坡一个明确区域/行业组合**，首选ACRA企业登记 + OSM地点/工业设施；国家目录和Provider能力保持可扩展。现有马来西亚能力保留，但不要求全球各国、所有分片或全部行业实际接通后才启动客户端。单租户、模块化Python、公司控制的唯一权威后台和预算控制面保持不变；物理部署、服务器OS/服务商仍Undecided。

MVP的业务出口是可追溯的候选、可操作复核、合法查询/导出和可持续执行。登记候选、已确认行业、已确认生产、销售准入必须分开。缺少电话/邮箱不等于无价值；未知字段保持NULL/unknown。至少一个真实跨来源实体关系经过可靠独立证据和人工审核，才可宣称双来源闭环通过；只把两份结果放在一起不足以通过。

## 2. 优先核实：任务5.2.12最新真实归档

已读取 [真实结果](../../../data/diagnostics/task5_2_12_result.json)、[完整性记录](../../../data/diagnostics/task5_2_12_integrity.json)、[最终归档审计](../../../data/diagnostics/task5_2_12_final_archive_audit.json) 和三份最终报告。归档已完成，不能继续按5.2.9/5.2.10的历史失败状态判断当前接入能力。

- authorization_id：acra_batch_task5_2_12_838862dd-bb07-47bd-8733-d2bcb99bc7a6。
- execution_id：8d4533fe-5b1e-4d3c-bc20-4b99e3cc3c96。
- Scope Hash：d9815ad75bc249805fe71fbae491f9f2bc92850d92b747e85d602bcc789a76f8。
- synthetic=false；15次真实HTTP、3次Poll、3个CSV，文件合计3,099字节；9次HTTP200、6次HTTP201。

| 任务 | 初次及下载前版本（UTC，一致） | HTTP/Poll | 文件字节 | 已处理行 | 活跃/非活跃 | 新候选/复核 | 状态 |
|---|---|---:|---:|---:|---:|---:|---|
| B Primary23951 | 2026-10-14T09:16:54+00:00 | 5 / 1 | 275 | 1 | 0 / 1 | 0 / 0 | completed |
| A Secondary23951 | 2026-10-14T09:17:16+00:00 | 5 / 1 | 357 | 1 | 1 / 0 | 1 / 1 | completed |
| C Primary23959 | 2026-10-14T09:16:59+00:00 | 5 / 1 | 2,467 | 20 | 3 / 17 | 3 / 3 | partial |

三个任务均使用各自元数据映射、九个非个人字段、Local Company及精确SSIC。22条已处理登记记录为22个不同有效UEN，4活跃、18非活跃，新增活跃候选4、复核4。22是处理量；C至少还有1行，整批真实返回量仅知至少23行，不能推算其余活跃企业数或全国覆盖。

原执行同批CSV内存重放识别1/1/20条重复，新增候选/复核为0，额外HTTP为0。本轮只复核既有证据，没有再执行重放。首次导入没有与旧UEN或跨任务重复的真实案例；跨分片同UEN、跨任务新行业命中仍不能标为真实验证。25条新增行业关联来自22个UEN及其中3个非活跃UEN的额外行业，不是25家企业。

新增四条候选：AUTO LEAN PTE. LTD.、CEMAC TONG (PRIVATE) LIMITED、CEMENTONE (S) PTE LTD、CPP GLOBAL PRODUCTS PTE LTD。全部保持staged、company_id=NULL；行业/生产/工厂确认unknown，销售pending。施工或控股描述、描述缺失仍待独立核实，不能因23951/23959代码直接确认为生产商。

C的partial由20行处理上限触发，文件大小未超限。完成C余量不是MVP先决条件；若日后需要，单独授权更高但有界行数、版本锁定和新范围，保留旧partial。不能假定Filtered Download支持offset分页，不能消费旧剩余调用额度。

**回执缺口**：真实result的嵌套plan保留dry_run、未建授权、B disabled等规划时快照。实际执行以授权、账本、jobs及顶层结果为准。后续兼容区分planning_snapshot与execution_state，不改写历史文件；批次结束也不表示所有子任务完整覆盖。

## 3. 十项MVP能力逐项判定

类别：R=已完成并真实验证；O=已完成但仅离线验证；P=部分实现；N=尚未实现；D=非MVP必需、可延后。一个要求含多个子能力时按实际最弱闭环标P，并列明已完成部分。

| # | 要求 | 当前判定 | 已有实现及证据 | 交付缺口 |
|---:|---|---|---|---|
| 1 | 国家/地区/行业/关键词/规则配置 | P（基础R） | YAML/Pydantic、global_catalog、规则CRUD、语言/角色/正负词、地理边界和Dry Run；MY/SG有限真实执行 | 桌面可用的安全配置读写/校验接口；明确配置可选不等于来源已准入 |
| 2 | Country Source Router及统一Provider接口 | P | map registry、SourceAdapter、EnterpriseAdapter、ACRA批量规划分别存在；ADR接口是设计 | 缺少能力和许可驱动的统一路由/编排门面；不能要求登记记录伪造坐标适配地图DTO |
| 3 | 地图与企业名录协同 | P | Overture/OSM地图实采、ACRA登记实采；ACRAService已有同名关联建议及手工准入 | 未完成同一国家的真实关联、独立证据复核、合法导出闭环；关联建议不等于已核实关系 |
| 4 | 多Provider及优先级 | P | providers/global_catalog优先级、地图任务排序和限额，目录Provider单独计划 | 缺少按国家/地区/行业/用途统一组合两类任务、共享授权资源约束和真实质量档案 |
| 5 | 企业身份/地点/行业匹配去重 | P（同源R） | Source ID、标准化名称/地址/域名/坐标；UEN幂等及行业关联；真实重放通过 | 未验证真实地图地点↔登记法人关系；现有Company不是已完成的集团/法人/工厂主数据体系 |
| 6 | 来源证据/许可/人工复核 | P（基础R/O） | SourceRecord、33字段证据、RightsGrant、复核/撤销、ACRA人工准入；Google/ODbL隔离 | 人工判断尚无真实完成案例；统一身份操作者、关系证据及API/地图/导出去向策略需要贯通 |
| 7 | 线索查询/筛选/合规导出 | P | 多组CLI查看、评分/状态、review与sales CSV、公式注入保护、字段级证据导出 | 缺统一候选/主体/地点查询、组合筛选、稳定分页；旧宽表export策略与证据长表出口需逐字段统一门禁，不扩大许可 |
| 8 | 持久化任务/每日自动执行/增量 | P；每日执行N | 扫描分块、rule.next_eligible_at、原子claim；ACRA持久化任务/租约/版本/观察/恢复协议 | 没有独立常驻Worker、每日触发、心跳续租及Standing Execution Authorization运行闭环；频率字段不等于调度器 |
| 9 | 配额/预算/恢复/日志 | P（单来源R） | 持久化逐请求预留、单次授权、ACRA两阶段版本锁定、有界Poll、partial/waiting、网络安全分类 | 地图usage与ACRA账本尚无统一控制门面；Worker崩溃后跨库结果对账、自动运行边界未端到端验证 |
| 10 | 内置地图及桌面稳定接口 | N（服务基础P） | Python service/DTO可复用，架构CONTRACTS有参考设计 | 没有实际版本化HTTP/OpenAPI、统一身份权限、地图投影和客户端契约测试；没有桌面客户端 |

## 4. 任务1–5.2.12能力保留清单

| 成果 | 分类 | 审计结论/边界 |
|---|---|---|
| 任务1–2 Overture v2、行政边界、分块与行业引擎 | R | 历史四块132,210次读取、95,224次边界内读取、6次候选观察、5个主体；次数含重复，不是唯一企业/完整世界覆盖。保留taxonomy/basic_category、多语言和可解释规则 |
| 任务3 OSM在线 | R（MY） | 独立ODbL库存27地图要素；标签/地点不是法人。新加坡历史请求504，不能标为SG成功 |
| 任务3.1–3.3 Google | R（受限发现） | IDs-only和Pro均有真实成功；Pro三词20/20/8命中，累计38个不同Place ID；未继续下一页。受限内容不得作为CRM字段/派生行业目录；非MVP必需来源 |
| 任务4 企业补充/字段审核 | O + 既有证据整理R | 33项来源字段证据并非新人工确认；网站许可、SSRF、解析、冲突/撤销/销售门禁已实现。真实官网提取成功0、独立身份/行业确认0；不是已接通的联系方式补全服务 |
| 任务5 全球Search Planner | P | 国家/地区/行业/语言/频率/优先级、纯计划和显式任务执行存在；执行器限地图两种来源，Google需独立授权。不是完整Country Source Router或每日调度 |
| 任务5.1 本地OSM及商业名录框架 | O | PBF原生解析只做合成样本；没有真实地区PBF导入。商业EnterpriseDTO/RightsGrant/供应商研究存在，无已授权商业数据客户端，示例不计真实数据 |
| 任务5.2–5.2.4 ACRA协议接通 | R（有界） | 成功路线为Filtered Download；Datastore失败作为历史保留，不再作为MVP阻碍或继续排障主线 |
| 任务5.2.5–5.2.7 多分片/多行业/版本/恢复 | P（正向部分R） | 目录27分片不是27分片都采集。A/C早期实采，批量关系/恢复/变更边界多为离线测试 |
| 任务5.2.8–5.2.11 版本保护与网络诊断 | R/O分项 | 版本发现/绑定及网络分类复用；旧停止记录不删除。本机PowerShell Metadata成功；受限Codex网络不能视作本机API永久故障 |
| 任务5.2.12 B/A/C真实批次 | R（C有界partial） | 15调用、4新候选、本地重放和完整性已归档；不能推导生产确认、联系可达性或销售资格 |
| 完整集团关系、CRM、研发、营销、邮件自动开发 | D | 只预留模块边界，不为MVP开发，不依赖verdantrock_leads ORM |
| 全面微服务、PostgreSQL迁移、所有国家、全国ACRA覆盖、付费数据接入 | D | 不阻塞单国MVP及之后桌面外壳；如未来实施另评估/批准 |

关键源码：map层 [types](../../../src/verdantrock_leads/multi_source/types.py)、[registry](../../../src/verdantrock_leads/multi_source/registry.py)、[service](../../../src/verdantrock_leads/multi_source/service.py)、[policy](../../../src/verdantrock_leads/multi_source/policy.py)；登记层 [adapter](../../../src/verdantrock_leads/b2b_sources/adapter.py)、[ACRAService](../../../src/verdantrock_leads/b2b_sources/acra/service.py)、[batch](../../../src/verdantrock_leads/b2b_sources/acra/batch.py)、[version_binding](../../../src/verdantrock_leads/b2b_sources/acra/version_binding.py)；[Planner](../../../src/verdantrock_leads/search_planning/planner.py)、[executor](../../../src/verdantrock_leads/search_planning/executor.py)、[EnrichmentService](../../../src/verdantrock_leads/enrichment/service.py)。

## 5. 真正阻碍MVP的缺口排序

| 顺序 | 缺口及业务价值 | 依赖 | 成本判断与最小处理 |
|---:|---|---|---|
| 1 | 没有可使用的双来源核实闭环：目前抓到的是候选，员工尚不能完成统一查找→核实→合法导出 | SG地图许可/范围及真实样本；已有ACRA7候选 | 中：复用现有人工准入/证据服务，增薄编排和关系复核；先验证业务路径，避免扩采无效量 |
| 2 | Router/应用接口分散，客户端接入会复制CLI/Provider逻辑 | 对象、ID、权限与结果口径先定小契约 | 中：包装三类适配器，保留差异化能力；统一计划和统计，不统一重写底层 |
| 3 | 每日任务不能离开员工终端运行，常设授权未落地 | 固定业务范围、稳定任务ID、唯一预算控制面 | 中高：复用现有任务/账本/版本能力，补独立Worker、触发、授权与恢复对账 |
| 4 | 无稳定HTTP/地图/员工权限边界 | 第1/2项契约、来源去向策略 | 中：薄API、查询投影、最小后台认证及角色，不建设完整CRM或客户分配系统 |
| 5 | 回执/统计含规划快照歧义、跨来源权利口径分散 | 薄应用服务 | 小到中：归入上述任务，不单独开展一个长期底层工程；旧证据不改写 |

排序1/2合为下一项M1；3与4在小契约冻结后可并行。C剩余行、更多国家、更多关键词和Google丰富字段都不能替代这些缺口。

## 6. 首选真实组合：Singapore / ACRA + OSM

- **企业名录**：复用7条真实活跃ACRA候选及其UEN/SSIC/许可/观察，不默认重新下载。以23951为首要核实对象，23959保持相关制造候选，不能据此确认实际生产。
- **地图**：复用OSM工业标签、范围过滤与独立ODbL库；只申请一个明确SG小区域的有界真实采集。公开Overpass既有504，须先核实端点服务政策/可用资源；不自动换端点或下载超限PBF。MY的27要素不能当SG地图验收。
- **必要使用权**：ACRA按既有Singapore Open Data Licence 1.0及RightsGrant逐字段复核；OSM按ODbL与署名、衍生数据库/跨来源关联及展示/导出义务分别检查。两库物理分离不是全面合规结论。该组合是推荐路线，**尚未完成本组合全部用途权限核查与真实闭环，不声称已满足MVP要求**。
- **出口设计**：当前ACRA通用facts授权主要为company_name，其他登记字段留在专用九字段结构，不能默认全部进入通用CRM/API/CSV；M1需核对对应去向的适用权利并实施门禁。地图内容保留其来源边界和署名；法人身份/业务确认使用具备相应使用权的登记或独立证据。未获准的OSM字段/派生关系不能复制到企业CSV；若关联本身构成受约束衍生内容，也须纳入许可判断。review导出与sales导出分开。
- **许可不通过怎么办**：暂停相关功能，先评估同国Overture的逐记录来源许可作为替代，另定有界范围和新授权；不同时开发第二条路线、不用Google受限资料填补、不自动购买商业产品。若没有安全可执行组合，明确阻塞，不能用模拟样本验收。
- **不要求每个候选有地图命中**：至少取得一个真实、可靠且许可允许的关联/核实样本，其他匹配失败/待复核样本如实保留；没有样本就不能宣布此门槛通过。生产证据、联系核实、采购意向分别保持独立。

本次未访问许可网站；以上依据现有源码、历史许可报告与公开许可记录作规划，真实试点前必须复核适用于具体服务和用途的当前条款。

## 7. 本轮保护与证据可信度

只读SQLite mode=ro + query_only检查：三库integrity_check均ok、foreign_key_check错误0。

| 数据 | 当前数量 | 解释 |
|---|---:|---|
| companies / business_locations / source_records | 5 / 5 / 5 | 既有主档，不自动解释为已确认法人/销售客户 |
| ACRA候选 / 其主库来源观察 | 7 / 7 | 全部待独立核实，不能与22条任务库观察混为一谈 |
| review_queue / field_evidence / company_facts | 46 / 33 / 33 | 复核事项不是人工确认数，字段证据不是新联系方式 |
| OSM地图要素 / Google Place ID | 27 / 38 | 与法人记录粒度不同，不相加作为客户数 |
| ACRA jobs / grants / calls | 8 / 4 / 23 | 历史累计；其中本批15调用，不能再加version_calls重复计算 |
| ACRA industry_links / record_states / changes | 27 / 24 / 24 | 关联、当前登记状态与观察日志，均非客户数 |
| review_actions / company_verifications / acra_actions | 0 / 0 / 0 | 当前无这些表中的人工确认动作；不推导企业无业务价值 |

现有21项独立核实计划针对旧3个候选，不能声称已为7个候选生成49项系统任务。新增4个候选已有报告核实清单，与持久化任务数分开。

[现有JUnit](../../../data/diagnostics/task5_2_12_tests.xml)记录532通过、0失败/错误/跳过，2026-10-15 16:02:35+08:00，发生于真实批次之前。**本次未重跑业务测试**；文档审计不能将历史532项描述为本轮执行或MVP业务验收。无完整人工标签，不计算Precision/Recall或全国召回率。

本轮对535份现有源码/配置/测试/脚本/迁移/架构/历史证据及三库文件进行前后SHA256一致性核对；仅新增用户指定三份规划文档，既有未提交修改保留。网络请求0，业务代码修改0，迁移0，授权签发0。后续具体任务及客户端入口见 [交付计划](LEAD_MVP_DELIVERY_PLAN.md) 和 [桌面准备度](../platform/DESKTOP_SHELL_READINESS.md)。
