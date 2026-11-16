# D23 全球线索采集模块现状审计

2026-11-09 · Windows DEV_LOCAL · 只读审计及实施规划

## 结论

当前可在 DEV_LOCAL 使用候选/地点/复核列表、隔离 Worker 计划与历史、运行日志、预算、来源诊断、质量样本和配置目录等读取能力。自主采集界面与 Worker 代码已有实现，但当前启动器没有装配自主采集服务，Worker 执行循环按工作区策略暂停。当前工作区无法完成一键采集、自动调度、暂停/继续/停止、真实来源入库或线索转客户的正向验收。

审计覆盖 **121 项功能**，其中目录记录后端已实现 **106**、部分 **10**、缺失 **5**。接线字段独立计为 **69 已接线、14 部分接线、31 未接线、4 阻断、3 不适用**。这些是工作区无关的源码/既有目录分布；本轮在当前 DEV_LOCAL 的 **16 个功能项**取得明确读取证据，含权限或范围不足导致的真实受限结果。**A–J 的完整业务标准，本轮完整正向通过 0/10**。本次是只读审计，未重新执行历史写入。D18 的原生 fixture 证据仍有效于当时条件。

优先实施 **D24：当前 DEV_LOCAL 自主采集的离线闭环**。其余真实来源和 Owner 流程可继续保持受控。第一步只补当前环境与已有控制器之间的装配，并让 UI 明确区分进程存活、业务可执行和权限。

- [功能覆盖矩阵（121 项，保留唯一目录字段及 D23 读证据）](../../coverage/d23/FEATURE_MATRIX.csv)
- [逐控件矩阵（669 个定义，含当前桌面 532、Workbuddy 基准 137）](../../coverage/d23/CONTROL_MATRIX.csv)
- [来源接入与阻塞](d23/SOURCES.md) · [相关历史问题（62 项）](../../coverage/d23/HISTORICAL_ISSUES.csv) · [现有数据流架构图](../../coverage/d23/collection-dataflow.html)
- [D24–D29 实施计划、阶段验收与依赖](d23/D24_D29_PLAN.md)

## 审计边界与证据

- 仅连接 `config/windows_dev.json` 指向的 `DEV_LOCAL` 启动路径，实测所属工作区 `66709c82-9db4-4896-903c-546aa261a430`、API run `425d41c5-43aa-411b-8fc0-d219ef5c7362`，验证所属监听进程、EXE 摘要、`lead-http.v1` 以及 SG 范围的隔离 admin 会话。Health 返回 `mode=development`、`real_network_enabled=false`、`production_auth_configured=false`。未切换 D5、D18 或 D22 工作区。
- 当前业务代码按实际工作树审查。Git 基点 `bc68711db4c53385f41844e71fd4bc2c710aaa35`，已有未提交改动。重点比对工作树中的 `scripts/d1_3_desktop.py`、`scripts/d4_workspaces.py`、`src/verdantrock_leads/api/app.py`、`worker/{service,runtime,contracts}.py`、`lead_collection/business_ingress.py` 及 Rust 桥。架构图证据链接采用当前未变动的 Git 基点源码；与运行装配和未提交源码有关的判断见本报告。
- Python/TypeScript AST 与 OpenAPI 静态扫描通过现有只读覆盖门禁，仓库级 159 功能、1,841 控件定义、212 API 操作，未发现映射漂移。D23 矩阵是从唯一 `features.json`、实时扫描和本轮证据派生的审计快照；其余模块、动态实例及每个键盘/写入操作未重复执行。架构图通过自动检查和本机浏览器检查。
- SQLite 使用 `mode=ro&immutable=1` 与 `query_only`，计数前检查无 WAL。仅发出 localhost GET，未点击文件选择、未上传 CSV、未启动任务、未进行 Owner/授权审批，未封存、入库或写 Sales。没有外部 GET、来源访问或新凭据检查。D22 既有 499 项保护基线本轮重新比对均匹配。原问题台账、原模板、正式库和历史审批未改。
- 实测为当前 API 和隔离数据，前端事件到 Rust、Python 的接线按源码与实时静态扫描审查。未逐按钮原生点击，未将已存原生证据当作本轮重测，也未读取原 CSV 或复查历史工作区私有业务状态。

## 当前桌面与控件

| 页面 | 有实际接线的交互 | 当前状态及范围 |
| --- | --- | --- |
| 采集总览 | `ConnectedOverview` 刷新、动态跳转、待复核与近期记录，读取 `/v1/experience/summary` | 200，当前会话首个授权国家 SG；候选总量、今日值和未知指标按后台范围显示。旧总览演示组件未作默认页面。 |
| 采集任务 | `ConnectedWorkerPage` 的计划/运行页、历史详情、检查点、预算、授权、规划 Drawer；`CollectionControlPanel` 一键、开始、自动开关、暂停/继续/停止、委托、紧急门禁和原回执 | 原计划/历史读通；自主 catalog/tasks 503。表单有国家、分层地区、行业/关键词配置引用、目标、时区/时刻和预算。计划动作及保存使用固定 Rust 枚举，但当前工作区禁止相应写入。 |
| 线索数据库 | `ConnectedDatabasePage` 搜索/筛选/分页/Drawer、详情、来源、关系、地图、质量、字段复核、导出、CRM 预检 | 候选、地点、关系和跨候选复核 200、空列表。详情和写操作缺正向样本；浏览或空返回不能证明审批、关系、导出文件或转换成功。E-teams 为预览，正式发送未开放。 |
| 采集配置 | `ConnectedConfigPage` 通过 Typed API 看配置和版本，新增/编辑/批量、发布及依赖检查分别有接线 | `/v1/configuration-schema` 200，execution policy 空；配置写、发布装配未开，`/v1/publications` 503。行政层级来源于配置及受控样本，当前 SG 会话不能声称全球地理目录。删除未实现。 |
| 数据源管理 | `SourceWorkspace` 和 `ExperiencePanels` 刷新、来源许可、运行/用量、质量；`MultiSourcePanel` 历史/准备状态；`AcraCsvPanel` 原生选择与接收回执 | SG 四个来源返回真实诊断。CSV 目录与空接收记录可读，接收按钮能力与写门禁存在不一致。原模板另有明确可见的 Mock 标签页，连接/配置/测试按钮只演示。 |
| 运行日志 | `LogsPage → ConnectedWorkerPage historyOnly`，选择 run、筛选/翻页、刷新详情、原检查点与日志 | `/v1/worker/history` 和 `/v1/worker/logs` 200。旧日志导出/原始文件下载/重新入队 Toast 在未渲染的 Demo 代码里；当前没有据此判定真实动作可用。 |
| 系统设置采集区 | `LeadsSettingsPage` 读取权威计划、预算、配置并复用紧凑控制面板 | 全局批量停计划、外部同步、全局自动合并及重试保留明确未接线。紧急门禁代码独立于这些占位项，当前也未装配。 |

默认入口可从 [LeadsLayout](../../../desktop/src/pages/leads/LeadsLayout.tsx#L11) 追到已接线组件。审计快照中 532 个桌面控件定义按原审查分为 132 已接线、60 部分、219 本地交互、101 旧实现、16 阻断、4 Mock。动态菜单和表单以定义计，部分定义由多个页面复用。Mock 的可见入口主要是来源页的「原模板 · Mock 演示」。Tasks、Database、Config、Logs 文件中的旧成功 Toast 位于未渲染演示代码；真实页面通过后端、回执和实际数据反馈。若某个按钮只有开 Drawer、切 Tab 或本地排序，它只具备本地交互。

## 后端、队列与持久化

| 存储或执行面 | 权威对象 | 当前只读实测及含义 |
| --- | --- | --- |
| Worker | `worker_plans`、`worker_runs`、`worker_steps`、`worker_events`、`worker_provider_runs/calls`、`provider_usage`、`worker_authorizations`；worker0005 的 `worker_collection_tasks/grants/children/reservations/commands/audit` | 3 个启用标记的隔离计划、2 个 queued 运行、2 个事件、0 个 step、0 条 Provider 用量、2 条隔离 Worker 授权、0 自主任务/委托。启用字段和进程存活均不表示实际运行。 |
| M3 管理 | `objects`、`commands`、`audit`、`sessions`、`challenges`；配置/发布/授权/待审对象按 kind 区分 | 管理库 4 个对象；CSV imports 0，执行策略 0。对象总数不能当作有效批准。 |
| 线索与证据 | `companies`、`provider_identifiers`、`source_records`、`business_locations`、`acra_observations`、`acra_candidates`、`field_evidence`、`industry_assessments`、`review_queue`、`review_actions` | 当前这些业务表均 0，读取接口显示当前隔离空库。入库历史证据另见 D8、D19–D22。 |
| ODbL | `osm_leads.sqlite3` 的 `osm_records`、`osm_assessments`；获准包事务另有 `OsmIngress` 的分区元数据和回执 | 两表均 0，现有 OSM 历史超时只读状态不生成地点。 |
| CRM | `crm_objects`、`crm_active_links`、`crm_receipts`、`crm_audit` | 0 客户对象、0 活动关联。后端预检/创建或关联/解除有代码与 API；当前空库不能验证正向转换。 |

`CollectionControlPanel` 每 4 秒读任务和目录。Rust `controls.rs::route` 固定操作和回执路由，`collection_control_routes.py` 对未装配的 service 返回 503。当前 `configuration_writes=false`、`control_writes=false`，`windows_dev.py::validate_local` 验证隔离配置。现有 `scripts/d1_3_desktop.py` 只在明确控制环境及匹配的 `d18_mode` 分支装配聚合控制，默认 `idle` 时等待停止信号，跳过执行循环。这解释了为什么 `/v1/worker/process-status` 同时返回 `state=healthy`、`worker_mode=not_assessed`、`business_health=not_assessed` 和 `provider_health=not_checked`。

既有执行引擎的证据链为 `CollectionControlService.create_task/action → WorkerService.trigger/tick → claim/heartbeat/check → provider registry → batch_commit.commit_batch → 目标事务`。手动按操作键、自动按时隙形成运行，`UNIQUE(plan_id, occurrence_key)` 保护重复排队。暂停/停止在安全检查点处理；在途或超时未知进入 `needs_reconciliation`，恢复先检查原记录、租约和回执。D18 历史有运行及后台重启证据，本轮未触发或重启 Worker。

业务入库由获准适配器和目标决定。ACRA `BusinessIngress` 使用持久执行回执、版本/国家/权利和登记数据校验，按可信 UEN 对照，重复观察、企业身份与真实新增分开。D8 保存了历史真实 ACRA 重放后的 2 个候选、2 条观察、1 个回执及重启回读，运行证据标记 `new_collection=false`。地点数据保持独立，名称或地址相同不足以确认关系。已存质量按来源/国家和许可读取，`QualityProfiles` 的本地样本不支持全量质量或增量外推。合成提交由 `TestIngress` 隔离，OSM 由 `OsmIngress` 按 ODbL 分区。CRM `preview_link/link` 使用候选投影和 Sales 等门禁，`crm_active_links` 的 lead 主键约束只允许一个活动关联。当前隔离 admin 的导出能力位即使为真，也只表示角色操作入口，不能替代具体候选的 Sales 资格和字段权利。见 [D8 证据](D8_ACCEPTANCE.md#c-实际验证的业务入库)。

## A–J 验收基线

| 标准 | 当前审计 | 实际缺口和归属 |
| --- | --- | --- |
| **A 自动独立启停** | `auto_enable/auto_disable` 和计划 enable/pause 已接线，有历史 fixture 验证。当前 DEV_LOCAL 未装配。 | D24 恢复隔离操作；D25 验收调度边界。 |
| **B 关闭自动仍可手动** | `autonomy.py::action/check_run` 区分自动状态和运行；已派发运行不因关闭未来时隙被丢弃。当前未重测。 | D24 从同一 Windows 界面定向证实。 |
| **C 手动条件** | 已有多国/地区引用、关键词、预算、目标值，现有 SG 会话受限。国家/城市权威目录与真实多来源路径未完整。 | D24 可验证配置驱动示例；D25 校验目录和编译版本。 |
| **D 开始/暂停/恢复/停止** | 独立 action 和检查点机制在代码，历史 fixture 通过。当前未装配；真实在途未验证。 | D24 定向操作；D25 验收故障与在途。 |
| **E 实时进度与数量** | 当前读到 2 条 queued 和 2 个事件；聚合面板有轮询、阻断和未知状态。真实净新增及分类计数未闭环，`_task_resource` 当前按 synthetic 返回 `real_net_new=0` 并保留未知指标。 | D25 用原回执落实可解释计数；D27 核实真实结果。 |
| **F 关闭后恢复** | 当前读到持久计划/历史，D18 历史有关闭/重开证据。当前运行中跨关闭、重启、异常恢复未重测。 | D24 窗口重开；D25 API/Worker 重启和恢复。 |
| **G 共用引擎、触发独立** | `trigger` 与 `tick` 共用 `_enqueue`、`claim` 和原事务。当前执行循环暂停。 | D24/D25 在同一 DEV_LOCAL 证明双触发和去重。 |
| **H 常设授权免逐次申请** | `OfflineGrant` 实际仅 fixture；`StandingAuthorization` 与授权桥已有框架。未证明真实来源常设授权装配或签发。 | D26 扩展原许可链，D27 在获准场景验收。 |
| **I 验证、去重、质量后入库** | 有事务及审核代码、历史 ACRA 重放与人工 CSV 待审证据。没有此次新真实 Provider 到正式库的完整证据。 | D27 首源、D28 多来源/分区和冲突。 |
| **J 线索关联及转客户** | 已有预检、受控创建/关联、解除与审计。当前 0 候选，且无真实 Sales 准入；无当前正向。 | D29 验证合格候选全链，保持未获许可阻断。 |

## 问题优先级

| 类型 | 发现及依据 | 归属 |
| --- | --- | --- |
| 技术缺陷 · D23-01 | 当前启动器未装配 D18 控制器，catalog/tasks 503；UI 原计划按钮和新聚合入口并存且不能直接表达当前配置限制。见 `windows_dev.py::validate_local`、`d1_3_desktop.py`、`collection_control_routes.py`。 | D24，先复用已有服务建立 synthetic-only 装配。 |
| 技术缺陷 · D23-02 | CSV catalog 依据 RightsGrant 返回 `can_receive_real=true`，Rust 用它允许选择，真实提交仍由当前环境写中间件禁止。未进行上传试探。见 `acra_csv_routes.py::catalog`、`acra_csv.rs`、`d1_3_desktop.py`。 | D24，按装配和权利交集表达能力。 |
| 技术缺口 · D23-03 | 进程健康未表达业务运行能力，聚合统计缺真实净新增、重复/无效/待复核、实际费用和质量实证；来源账本有 SG 范围无法证明的返回。旧台账 DI-031/032/035/053。 | D24 状态，D25 回执计量，D27 实证。 |
| 技术/遗留 · D23-04 | 旧 CLI 规划、旧批处理、M3 配置和来源装配尚有断层。旧台账 D6-LEGACY-CONFIG、D6-PROVIDER-CONTRACT、D6-MULTISOURCE-INGRESS。 | D25–D28，原执行引擎统一权威，旧 CLI 保留诊断定位。 |
| 外部条件 · D23-05 | ACRA 真 GET 受当前授权和联网许可限制；CSV 待审对象须核实有效期、真实身份决定及实际装配；OSM/Overture 缺合规 SG 资产，Google 缺凭据/计费/字段权利实证。 | 见 [来源清单](d23/SOURCES.md)，分别处理外部条件与技术缺口。 |
| 尚未开发或未接线 · D23-06 | 真实来源常设执行装配、配置删除、全局重试/批停、部分地理及扫描覆盖、自动补全、CRM 生产正向依赖均未闭环。 | D26/D29 或保留原延期。 |

编号 D23-01 至 D23-06 供本报告定位；不替换唯一问题台账或更改旧问题状态。完整的历史筛选保留原 ID、原因、当前阶段和证据引用。

## 常设授权与执行建议

以现有 M3 管理/发布和 Worker 授权链作为唯一权威。拟将真实授权独立于 fixture 委托、单次试验凭证及写入批准，版本化绑定 Provider/数据集、端点、地域、用途、处理/保存字段、许可、期限、员工 RBAC、预算和并发。批准一次，员工在有效范围内提交手动或自动任务；原 Worker 每次领取、预留请求和提交事务重新校验当前权利及撤销。账本原子共享额度，未知请求保留占用和审计。正常合规执行无需重复申请；来源、用途、费用边界或许可变化时才重新审核。真实数据隔离验证和正式业务入库分别验收。

自动与手动应共同消费同一已发布任务定义和执行器。自动开关只影响将来的时隙，手动按提交操作键入队。运行暂停、继续、停止和 emergency 分别操作现有运行/门禁状态。前端显示后端能力、原进度和回执，无需再建一个调度器、队列或授权库。

本轮仅交付审计与计划，等待负责人审阅。
