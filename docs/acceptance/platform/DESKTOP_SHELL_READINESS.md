# Desktop Shell Readiness｜桌面外壳开发准备度

## 当前状态与边界｜2026-10-18

D1.1/D1.2 已完成 Windows 外壳技术验收，D1.3 已完成 Windows 隔离 API 只读集成验收，见 [D1.3报告](../d-series/D1_3_ACCEPTANCE.md)。当前优先 Windows 长期本地开发 → D1.4 线索业务联调 → 采集能力完善 → 其他模块，沿用 Workbuddy 基准与现有 Python/API/Worker；下方旧准入及跨平台门槛保留历史，不再阻挡当前业务开发。

**D1.5 正式打包和跨平台发行：Deferred / Pending Owner Approval**，进入 Release 阶段，未取消。正式安装器、macOS 包/实机、签名/公证、更新、员工分发及发行兼容性验收待负责人明确批准。Windows 开发 EXE 和开发调试不属于正式发行；日常仍维护路径/权限/生命周期可移植性，并登记 macOS 未验证事项。正式身份、许可、数据完整性及安全门槛不延期、不绕过；本次不部署或发行。

## 最新准入｜2026-10-17

当前按 **M4-Lite → 用户确认 → D1.1–D1.5 → 正式 SSO / M4-Production** 推进。M4-Lite 允许合法本地资料和明确 Mock/隔离验证，不要求先解决 SG 单资产、所有真实 Provider 或正式 SSO；不降低许可、RBAC、授权、唯一预算和数据完整性。下方2026-10-16/15文字均为历史快照，旧的真实双来源强制前置不再阻断桌面开发。

本轮最低验收结果及限制见 [M4-Lite 报告](M4_LITE_ACCEPTANCE_REPORT.md)，桌面接入见 [最小契约](../../../M4_LITE_DESKTOP_CONTRACT.md)。READY_FOR_DESKTOP_SHELL 不等于 Production Ready，也不自动批准开工。

正式视觉基准为 Workbuddy 现有模板，必须优先复用所有页面、布局和交互。已只读审计及留存22页面/26截图，见 [审计](desktop/WORKBUDDY_ARCHITECTURE_AUDIT.md)、[功能矩阵](desktop/BUSINESS_FEATURE_GAP_MATRIX.md)、[D1阶段计划](desktop/D1_DELIVERY_PLAN.md)。本轮未创建桌面工程，Windows/macOS桌面构建仍待验证。

---

## 当前准入修订｜2026-10-16

按用户最新决定，**M4 核心业务验收通过并经确认后开发 Windows/macOS 外壳，正式企业微信登录移至外壳完成之后**。当前仍不启动桌面工程。

- 外壳开发可使用独立隔离身份和 Mock 登录，复用已实现的 `lead-http.v1`、UUID/RBAC/审计；不需要先配置公司 CorpID/AgentID、Secret 或部署身份 HTTPS 环境。
- 客户端通过稳定 API 访问后台，不直读数据库、不包含来源 Secret、不绑定企业微信专有协议。正式生产访问继续拒绝，不用关闭认证或伪造生产令牌演示。
- M3/M3.2/M3.3 已有代码和 68 路径/77 操作的 HTTP 契约保留，M3.3.1 历史最终 830 项回归证据保留；下方“尚无 FastAPI/RBAC”等表述只是 2026-10-15 审计时事实，不代表当前缺少这些能力。
- D1 的前置改为 M1/M2 真实业务证据、M3 稳定接口联合验证、M4 **核心业务**验收及用户开工批准。正式 SSO 不是 D1 的先决条件；单国 Overture 数据试点成功也不自动构成开工批准。
- **核心业务通过 ≠ 生产就绪**。正式登录、全员停用/撤销、安全部署和最终生产安全验收仍在外壳之后完成；公司物理部署保持 Undecided。

当前唯一优先下一项及待批联网包见 [阶段决定与 M1.3.2](DEVELOPMENT_SEQUENCE_AND_NEXT_TASK.md)。下方原始正文作为 **2026-10-15 历史准备度快照**保留，与本修订冲突的阶段顺序以前述决定为准；不据旧建议重复开发现有模块。

---

日期：2026-10-15。状态：**目前尚不具备正式桌面业务集成条件；先完成Lead Collection MVP v1.0，再开始D1验证**。本轮只规划，不安装桌面依赖、不建立前端工程、不启动后台服务。

依据：[Architecture Baseline v1.0](../../architecture/ARCHITECTURE_BASELINE.md)、[ADR-0002](../../architecture/adr/0002-desktop-and-shared-api.md)、[CONTRACTS](../../architecture/CONTRACTS.md)、[MVP交付计划](../lead-collection/LEAD_MVP_DELIVERY_PLAN.md)。六项ADR已Accepted；本文接口和选型细节仍是待实施验证的设计，不冒称已发布API。

## 1. 当前准备度

| 项目 | 当前证据 | 桌面前要求 |
|---|---|---|
| Python核心可复用 | 已有采集、规则、ACRA/OSM/Overture/Google、证据/复核、任务服务 | 保留，通过应用服务包装；客户端不搬运Python采集逻辑 |
| 双来源真实业务 | ACRA7待核实候选；MY地图已有；SG双来源关系未真实贯通 | M1真实关系与许可门槛通过 |
| 国家/地区/行业配置 | YAML及规则CLI、地图/登记两套Planner | 安全的Schema/能力/规则API，不向普通员工暴露可执行adapter路径 |
| 数据查询/审核/导出 | 多组CLI，有逐字段及销售门禁 | 统一查询投影、稳定分页、员工身份/资源权限和冲突保护 |
| HTTP/OpenAPI | 当前依赖与源码没有实际FastAPI/uvicorn服务；CONTRACTS是设计参考 | M3运行接口与契约测试，不能用文档签名替代 |
| 地图数据入口 | 来源层有坐标/几何、ODbL隔离 | 有界地图API、署名和字段权利；底图SDK/瓦片另行准入 |
| 每日独立运行 | 持久化任务/版本/账本存在，频率字段已实现 | M2常驻Worker/Standing Authorization，经实际周期验证 |
| 员工认证 | CLI actor为字符串；无现成后台员工登录/RBAC | 后台身份决定actor；最小角色和审计，不能信任客户端自报角色 |
| 桌面工程 | 未开发 | 用户确认MVP后验证Tauri2 + React + TypeScript；Electron备用 |

结论：可以先稳定接口契约和测试夹具，**不应先制作直接读SQLite、直接调用Provider或解析CLI输出的桌面界面**。物理后台位置仍Undecided，测试机器选择不等于生产部署决定。

## 2. 必须先稳定的应用边界

### 2.1 对象、数据权属与ID

- lead/candidate ID、企业引用ID、jurisdiction+UEN、provider+source_record_id、place/location ID、relationship ID、review/evidence ID、task/run/authorization ID分别定义，不混用。
- 登记法人、地图地点、疑似设施、集团、分支和客户账户语义分开；当前只实现MVP实际需要的引用/关系，不提前开发完整组织或CRM。
- ACRA候选不是正式Company；当前5个Company也不自动变为已确认法人/销售客户。不存在坐标的登记候选应返回geometry=null，不按注册地址猜测工厂。
- 企业存在、行业相关、生产、工厂、联系方式、采购需求、销售准入各自状态/证据；登记状态Live不等于上述业务判断confirmed。
- lead_collection拥有采集规则/候选/采集任务；共享企业身份和证据通过稳定应用接口使用。未来CRM、市场、销售、研发只依赖其公开契约，不依赖verdantrock_leads内部ORM，也不直接跨模块写表。

### 2.2 Provider与执行契约

保留现有三类接口，以薄能力门面统一编排，不强制登记企业使用地图SearchRequest，也不要求Google/ACRA实现同一字段全集。

固定国家/区域/行业/用途及版本发现规则 → capability/rights过滤 → 按国家、地区、行业优先级选择多个Provider → 生成独立子任务 → 授权/预算预留 → 执行 → 证据/候选/复核。

计划只表示“准备做什么”，执行回执表示“真实做过什么”。同一业务范围授权与锁定版本Scope Hash分别保留，所有调用关联授权/执行/任务。请求前预留、版本再次漂移停止、幂等与历史保护不能因客户端重试削弱。

Provider Quality Profile提供实际样本量、已验证范围、更新时间、字段完整度、增量价值、费用/权利与unknown指标；不在没有标签时返回虚构的质量排名。高德/百度和未授权商业来源仍disabled。

## 3. 最小HTTP接口面（建议/api/v1，尚未实现）

具体路径在M3定稿，下表是必须覆盖的能力边界，不是当前可直接调用的命令。

| 接口族 | 最小请求/响应 | 必须行为 |
|---|---|---|
| 会话/权限 | 员工身份、角色/能力、会话有效期 | 后台验证；只读/操作/复核/管理权限分开，不回传Provider密钥 |
| catalogs/providers | 国家/地区/行业/语言、capabilities、enabled、blocked reasons、用途优先级及版本 | 配置可见不等于获准执行；只暴露受控配置字段 |
| rules/plans | 规则版本、国家/区域/行业/Provider用途、资源；返回Dry Run及Scope | 更新带expected_revision；Dry Run不采集、不创建正式企业、不消耗调用额度 |
| leads/registrations/places | 稳定ID、实体类型、国家/区域、行业证据、来源、独立确认状态、权利允许的字段 | 组合筛选、稳定排序和游标/有界分页；候选/登记/地点粒度明确 |
| evidence/relationships | 字段/实体关系证据、来源/版本/观察时间、使用权与复核结果 | 只返回调用者和用途允许的内容；疑似关系不能当已合并实体 |
| reviews | 提交确认/否决/未知/撤销，理由、证据引用、expected_revision | actor来自会话；冲突返回409，保留旧动作；重复请求幂等 |
| tasks/runs | 创建/查询/取消/请求恢复；plan ID、授权引用、状态、进度与安全错误 | HTTP接受任务不等于采集完成；恢复不重新Initiate/消费已用额度；缺授权只返回blocked |
| authorizations/budgets | 单次/常设授权范围、期限、余额、已预留/消耗、失效原因 | 管理员批准/撤销；普通员工不能放宽；账本保持唯一权威 |
| map/features | bbox、国家/区域、行业/来源/状态、limit；返回合法GeoJSON或等价Schema | WGS84、地点ID、字段过滤、署名、truncated/partial及覆盖说明 |
| exports | review/sales用途、筛选/字段及导出申请，返回结果清单/安全下载 | 服务端复核字段许可及销售准入、公式注入防护、文件权限；不能因为在屏幕可见就允许导出 |
| health/version | API契约版本、服务/Worker健康和支持能力 | 无凭据/原始异常/受限企业内容；不以健康检查触发外部数据请求 |

### 公共行为必须固定

1. Schema独立版本化，/api/v1内兼容新增字段；破坏变更另起版本或明确迁移期。OpenAPI生成TS类型，CLI和HTTP复用同一应用服务。
2. 时间用带时区UTC/ISO8601，坐标WGS84；null与unknown、false、0分开。未取得响应不能记为0家企业。
3. 任务返回run ID、授权/Scope引用、业务状态、已处理/已知总量、是否截断、来源版本、剩余额度、安全错误及可允许的下一步。known_total_rows未知时为null；批次结束不把partial变成完整覆盖。
4. 完成任务、首次版本无变化、waiting、partial、失败、取消分别投影；旧表字段映射兼容，不能为了UI统一修改历史记录。
5. 写命令使用幂等键和expected_revision；键绑定操作者/业务范围与参数，不接受相同键不同参数。前端重复点击和HTTP重发不成为新的调用许可。
6. 业务错误码稳定，区分授权/许可/预算/版本/参数/传输/HTTP服务端错误；不返回原异常、请求头、签发URL或密钥。提供request_id/run_id用于排查。
7. 最初任务进度可有界轮询查询接口，不必先建立WebSocket/消息总线；事件若新增，只携带允许的引用和系统统计，禁止受限内容出现在事件中。

## 4. 地图和数据展示的特别门槛

- 地图地点数据、背景地图瓦片、客户端地图SDK是三类不同许可。已有OSM数据不自动获得某个免费瓦片服务的批量访问权；既有Google Place ID不自动批准Google内容跨地图使用。
- 地图只画真实有坐标且权利允许的地点；way/relation代表点与精确工厂位置区分。登记实体可进入无坐标列表，不作伪点；一个UEN的多个地点不能合成一个“唯一工厂”。
- bbox/limit/返回字节都受限，返回各来源署名/许可提示、已取范围、时间及截断；UI不能根据点数宣称完整区域覆盖。
- OSM内容及其受约束关联保持ODbL治理。当前policy只允许OSM进入独立范围，新增地图/API去向须经许可审查和兼容策略实现，不简单放开central/csv通配符。
- Google只沿用已有主动Maps URL入口及政策允许的Place ID；不增加详情抓取、永久内容缓存、衍生行业分类或销售名录。
- 具体地图渲染库/底图服务留D1按使用权验证；MVP只需可验证的数据接口和人工查看方式，不要求在本阶段做桌面地图界面。

## 5. 推荐桌面接入方式

逻辑链路：Windows/macOS统一外壳（React/TypeScript业务模块） → 版本化API → 公司控制的唯一权威模块化Python后台 → 独立Worker/Provider。公司共享主数据及预算由后台控制；不依赖员工电脑常开。

- 优先验证Tauri 2，Electron作为备用，最终选择待真实Windows/macOS测试。两者都复用同一API，不把桌面框架作为Python重写理由。
- 共享通信使用经批准的HTTPS/TLS；开发期可受控loopback测试，不能以开发例外关闭外部Provider TLS或绕过网络限制。
- source API Key、下载签名、数据库凭据和预算逻辑只在后台/Worker；不能放进前端环境变量、JS bundle、Tauri资源或员工设置文件。
- 员工会话使用系统安全凭据存储或等价受控机制；最小CSP/CORS/来源限制、命令桥和外链白名单。客户端携带用户令牌，不携带管理员Provider凭据。
- 后台暂不可达时显示状态；不自动在每台员工电脑启动独立可写主库/Worker去消费共享授权。开发sidecar仅可作为隔离集成验证，不默认成为公司生产拓扑。
- 多模块外壳只负责导航、会话、基础配置和模块装载；首模块Lead Collection通过公开API接入。CRM/研发等以后独立增加，不依赖线索模块内部代码/数据库。

后台物理位置、服务器OS/服务商、PostgreSQL迁移保持Undecided。SQLite可先由单后台进程集中访问，客户端不得跨网络直接打开文件；若实测并发或可靠性要求无法满足，再单列数据库迁移决策，不用桌面立项强制迁库。

## 6. 桌面启动的具体入口：D1跨平台技术验证

**前置门槛**：M1–M4完成、用户确认MVP；上述必需API/Schema、员工权限、合法字段、地图投影和任务状态稳定。无需全国ACRA或所有国家接入。

**有界交付**：在未来独立分支建立Tauri2 + React + TypeScript最小外壳，连接真实MVP测试后台，提供登录/模块导航、线索列表/详情/证据、任务状态、一个合法地图视图及受控导出。沿用同一API，原Python CLI继续工作。

**验收**：

- 在真实Windows和真实macOS各完成构建/启动/连接/退出与重开；只有一端环境时另一端明确未验证，不把交叉编译当真机验证。
- 通过API完成一条已有真实线索的查询/复核交互和合法导出；测试账号/库隔离，审核动作需具体授权，不能改写原历史结论来演示。
- 验证WebView跨源/CSP、系统凭据、外链打开、后台断线/重连、安全错误和任务幂等；外壳关闭后独立Worker仍继续获准任务。
- API/Provider密钥和数据库文件不进入客户端包，受限来源不泄漏缓存；地图署名与用途规则保留。
- 输出两平台实测及Tauri保留/改用Electron的证据；若系统依赖或安全接口存在实证阻碍再评估备用，不提前制作两套产品。

D1后才进入正式桌面首模块完善；安装包签名、公证、更新、生产发布另列任务，未来CRM/市场/研发开发顺序由用户决定。

## 7. 本轮结论与未决事项

本轮仅形成审计/规划，业务代码、数据库、授权/预算和Accepted ADR保持原样，没有真实HTTP或桌面开发。下一步优先M1，而非直接启动桌面工程。

仍待确定：SG试点具体区域及来源用途批准、真实请求额度、常设授权频率/期限/预算实值及启用时间、测试Worker运行位置、正式部署/OS/厂商、最终桌面/地图框架、PostgreSQL时机和Provider质量权重。核心架构原则已批准，这些实施决定没有被本文自动批准。
