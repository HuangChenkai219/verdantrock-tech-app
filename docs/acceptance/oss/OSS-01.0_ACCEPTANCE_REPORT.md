# OSS-01.0 正式验收报告（历史归档）

## 1. 任务基本信息

- 原任务日期：2026-11-15；归档日期：2026-11-15。
- 项目：`D:\Thoma\Codex files\verdantrock-tech-app`。
- 原聊天：`01a14a24-c26f-7992-9aa5-0e7f49220925`。
- 原始 final 消息 ID：`msg_0d0978dc7a03a654016af92e2207bc8191b0f9165280195b02`。
- 性质：原已发送审计结果的 MD 归档，不重新执行原审计、不补造运行证据。
- 第一依据：下面附录完整保留原消息正文。原始文本另存 `../oss/evidence/history/OSS-01.0_original.txt`；SHA256 及交叉核对见 `../oss/evidence/history/verification.json`。

## 2. 任务目标与范围

只读源码、Git 和公开项目研究，判断成熟组件替代价值；不安装、迁移、修改业务代码、删除模块或执行 Git 提交。详细范围、架构、候选清单、许可证、调用位置、清理方案见附录。

## 3. 实际完成工作与技术变化

完成当时的静态盘点和选型分析。没有实际组件接管、生产依赖安装、数据库/API 改造或真实来源准入。建议和后续路线均为规划。

原版本差异核对：原报告实际记录审计时本地与公开远程 main 均为 `936696d5d44dfacbc26415bf59d56bc88dce1fad`；`831a201` 与 `554d594` 是历史比较点，并非当时仍不同步。原消息记载相对 554d594 有 3 个后续提交，相对 831a201 有最近一次 297 文件统一提交；未执行 fetch/pull/push。归档不将历史提示改写成当时存在同步故障。

原 OSS-01.0 末尾路线为当时建议，原样保留。后续 OSS-01.1 和负责人本次指令将 OSS-01.2 明确为地理数据离线读取原型；不倒改旧报告路线。

## 4. 测试与验收核对

| 项目 | 原任务结果及证据 | 结论 |
|---|---|---|
| 静态源码及开源选型审计 | 原消息中的实际源码定位、官方仓库和条款链接 | 原审计完成 |
| Git 与文件保护核对 | 原消息记录的任务前后状态及保护组 | 依原记录保留，未在归档时冒充重测 |
| 候选安装、性能、输出一致性及实际集成 | 原任务未执行 | NOT RUN |
| Windows 原型或生产运行验收 | 原任务未执行 | NOT RUN |
| 真实 Owner / 来源授权 / 正式业务写入 | 原任务未授权、未实施 | NOT_APPLICABLE |
| 无法从原记录证实的传递依赖终审及资源表现 | 原报告明确待验证 | NOT RUN |

静态审计完成不代表候选组件集成通过。原报告列出的限制、首次证据及未知项全部保留。

## 5. 文件、数据库、API、配置及 Git

- 原任务：依原消息，项目文件未修改、数据库/API/配置/依赖未变，无 Git 提交。
- 本次归档：新增本报告、原消息文本及归档核对证据；另建立统一验收规范。这些是本次文件变更，不能算作原任务修改。
- 原任务 Git 状态以附录为准；当前归档任务 Git 状态见 OSS-01.2 报告及本轮 baseline/final 证据。
- 删除文件：无。历史验收记录未覆盖。

## 6. 遗留风险与最终结论

原只读盘点和技术选型审计已完成；安装兼容、完整依赖/安全终审、真实数据许可及实际集成均未因此通过。以下附录为验收依据，保留原始结论及其时间边界。

## 附录：原始 Codex 审计报告正文

<!-- BEGIN ORIGINAL OSS-01.0 -->
**OSS-01.0 审计结论：绿磐科技确实有一批功能无需继续从头开发，但最合适的方案是“成熟组件替代通用技术、独立服务接管通用业务、保留绿磐治理与专业规则”，不是整体换系统。**

优先停止重复开发的方向：

1. **地图渲染：采用 MapLibre GL JS。**
2. **通用 CRM：优先验证 EspoCRM，通过 API 接入。**
3. **实验记录、附件、模板及通用实验室资源管理：优先验证 eLabFTW。**
4. **大规模地理数据扫描、格式处理：复用 Overture 官方工具、DuckDB、Pyosmium，继续使用已有 PyArrow、Shapely。**
5. **通用备份存储、加密、去重：评估 restic；数据库一致性及账本恢复规则继续由现有系统负责。**

**不建议替换的核心资产：来源权利、Single Owner 决定、唯一 UsageLedger、受信发送围栏、UNKNOWN 对账、原 Key 恢复及绿磐材料研发规则。**

以下是本轮正式审计结果。审计日期为 **2026-11-15**。本轮仅进行了静态源码、只读 Git、文件摘要核对和公开项目研究，没有创建报告文件或修改项目。

---

**一、真实工作区与版本完整性**

| 检查项 | 实际结果 |
|---|---|
| 当前目录 / Git 根目录 | `D:\Thoma\Codex files\verdantrock-tech-app` |
| 当前分支 | `main` |
| 当前 HEAD | `936696d5d44dfacbc26415bf59d56bc88dce1fad` |
| Remote | `https://github.com/HuangChenkai219/verdantrock-tech-app.git` |
| 未暂存修改 | 0 |
| 已暂存文件 | 0 |
| 未跟踪文件 | 0 |
| 当前工作区差异 | 无 |
| 本次读取的远程 main | 同为 `936696d5d44dfacbc26415bf59d56bc88dce1fad` |
| 相对历史远程 `554d594` | 本地包含其后的 3 个提交 |
| 相对 D26 历史 HEAD `831a201` | 增加了最近的 D26 统一提交，297 文件变化 |

当前本地与本次读取的公开远程 main **一致**，不是仍停留在 `554d594`。此结论来自本轮只读查询，**没有执行 fetch、pull、push 或其他同步操作**。[远程 main](https://github.com/HuangChenkai219/verdantrock-tech-app/tree/main)

完整性核对结果：

| 保护组 | 数量 | 摘要漂移 |
|---|---:|---:|
| 受保护文件 | 499 | 0 |
| 历史路径基线 | 39 | 0 |
| 原数据库保护组 | 31 | 0 |
| D26.6.1 历史副本 | 3 | 0 |
| Workbuddy 原模板文件 | 74 | 0 |
| D26.6.3.3 最终交付 manifest | 全部登记文件 | 0 |

没有打开原数据库执行业务查询、测试或迁移。本轮未读取 `.env`、实际凭据或 Token。

---

**二、当前技术架构与资产规模**

项目已经大量复用了开源基础设施，并不是所有技术都在自主实现。

| 层次 | 当前实际实现 |
|---|---|
| 桌面界面 | React 18、TypeScript、React Router、Vite，保留 Workbuddy 设计语言 |
| 原生宿主 | Tauri 2、Rust、固定动作桥、Windows 原生身份及 DPAPI 相关调用 |
| 后端 API | Python、FastAPI、Pydantic |
| 数据访问 | SQLite、SQLAlchemy、Alembic |
| 地理及数据计算 | PyArrow、Shapely、RapidFuzz；Pyosmium 为可选依赖 |
| 自主业务层 | 线索准入、来源证据、审批、Worker、预算、CRM、材料研发及跨库恢复 |

本轮静态计数：

| 源码范围 | 文件数 | 约代码行数 |
|---|---:|---:|
| 线索、管理、Worker、API | 202 个 Python 文件 | 28,667 |
| CRM | 3 个 Python 文件 | 523 |
| 材料研发 | 4 个 Python 文件 | 547 |
| 桌面前端 | 121 个 TS/TSX 文件 | 13,349 |
| Rust 原生模块 | 11 个文件 | 2,027 |

行数只说明规模，**不代表全部为原创算法、已验收功能或版权归属已鉴证**。

唯一功能目录目前有 **159 项**：

- 后端登记：123 implemented、19 partial、12 missing、5 not_applicable。
- UI 登记：80 wired、25 partial、10 blocked、37 missing、2 mock，其余为 local_only/legacy。

这些是目录状态，不能计算成“软件完成率”。本轮未重新运行历史测试或 Windows 原生验收。[功能目录](<../../coverage/features.json>)、[现有覆盖矩阵](<../platform/generated/FEATURE_MATRIX.md>)

---

**三、现有功能盘点及替代分类**

分类含义：

- **A**：建议直接采用成熟开源实现。
- **B**：建议通过 API 或独立服务集成。
- **C**：只复用部分组件或技术。
- **D**：保留现有自主实现。
- **E**：证据不足或需求未定，继续研究。

以下按业务子模块归并目录项；每个子模块只给一个分类。

| 子模块 | 源码核查结果与实现位置 | 分类 | 判断 |
|---|---|:---:|---|
| 地图渲染 | 当前 [PlaceMap.tsx](<../../../desktop/src/api/PlaceMap.tsx>) 是许可坐标 SVG 示意图，明确没有底图 | **A** | 用 MapLibre 接管通用渲染，保留字段许可投影 |
| Overture 文件读取与扫描 | [providers.py](<../../../src/verdantrock_leads/providers.py>) 已用 PyArrow；[overture.py](<../../../src/verdantrock_leads/multi_source/overture.py>) 包装来源和计量 | **C** | 官方工具、DuckDB 可减少格式和扫描代码，不替代来源准入 |
| OSM PBF 解析 | [osm_local.py](<../../../src/verdantrock_leads/multi_source/osm_local.py>) 已调用 osmium | **C** | 已在复用 Pyosmium，不应再开发 PBF 解码器 |
| OSM 包证据与受控接收 | [osm_pbf.py](<../../../src/verdantrock_leads/lead_collection/osm_pbf.py>)、[osm_ingress.py](<../../../src/verdantrock_leads/lead_collection/osm_ingress.py>) | **D** | 来源摘要、区域、ODbL 分库和入库边界是本项目规则 |
| ACRA CSV / Datastore / 已接收观察 | [acra_csv.py](<../../../src/verdantrock_leads/lead_collection/acra_csv.py>)、[acra_reception.py](<../../../src/verdantrock_leads/lead_collection/acra_reception.py>) | **D** | 通用 ETL 不能替代 UEN、SSIC、来源证据与批准绑定 |
| 国家、行政区及几何运算 | [geo.py](<../../../src/verdantrock_leads/geo.py>)、search_planning 地理模块已复用 Shapely | **C** | 复用成熟 GIS 运算；边界版本、来源和许可仍自管 |
| 名称清洗、模糊匹配 | [cleaning.py](<../../../src/verdantrock_leads/cleaning.py>)、[dedupe.py](<../../../src/verdantrock_leads/dedupe.py>) 已用 RapidFuzz | **C** | 继续复用字符串算法，不应重复实现距离计算 |
| 企业去重与主身份规则 | UEN/来源 ID、候选和地点关系分离；相关逻辑位于 lead_collection、ACRA 服务及 CRM | **D** | 同名、同地址、同坐标不等于同一企业；不能交给通用模糊去重直接合并 |
| 行业分类及线索评分 | [classifier.py](<../../../src/verdantrock_leads/classifier.py>)、[scoring.py](<../../../src/verdantrock_leads/scoring.py>)、行业配置 | **D** | 混凝土生产、贸易、地点、法人、销售资格等是绿磐规则 |
| 数据质量、人工复核、字段证据 | [quality.py](<../../../src/verdantrock_leads/quality.py>)、registration_review、enrichment、FieldReviewPanel | **D** | 通用工具可辅助检测，不能替代准入决定及可撤销证据 |
| 线索查询、详情、来源与导出 | [lead_collection/service.py](<../../../src/verdantrock_leads/lead_collection/service.py>) 与现有 API/UI | **D** | 主要价值是许可约束后的投影，不是普通表格导出 |
| 定时表达式、时区触发算法 | [schedule.py](<../../../src/verdantrock_leads/worker/schedule.py>) | **C** | APScheduler 可评估为触发计算组件；不能同时保留两套调度权威 |
| 手动/自动任务、队列、暂停恢复停止 | [autonomy.py](<../../../src/verdantrock_leads/worker/autonomy.py>)、Worker Service/Runtime、CollectionControlPanel | **D** | 已有持久化、运行身份和安全检查点；整体更换成本高 |
| Worker 生命周期、租约和异常恢复 | [runtime.py](<../../../src/verdantrock_leads/worker/runtime.py>)、[service.py](<../../../src/verdantrock_leads/worker/service.py>) | **D** | Prefect 的 flow 状态不能替代这里的业务提交事实 |
| UsageLedger、额度、费用和并发 | [usage_governance.py](<../../../src/verdantrock_leads/worker/usage_governance.py>)、provider_usage | **D** | 必须保持唯一消费事实，不能换成框架运行次数 |
| UNKNOWN、发送围栏、跨库恢复 | [execution_fence.py](<../../../src/verdantrock_leads/worker/execution_fence.py>)、[batch_commit.py](<../../../src/verdantrock_leads/worker/batch_commit.py>)、owner_recovery | **D** | 通用重试有重复发送、释放预留及重复入库风险 |
| 通用客户、联系人、跟进、商机、负责人 | [CRM service](<../../../src/verdantrock_crm/service.py>)、CRM 五页及 API | **B** | 最适合成熟 CRM 接管的业务域 |
| CRM 常规统计、导入导出 | 已有基础统计和 CSV 导出；未发现完整导入流程；时间分析和跟进附件仍有缺口 | **B** | 成熟 CRM 比继续扩展数百行业务服务更完整，但需实际映射验收 |
| 线索转客户的准入和来源关联 | CRM `preview_link/link/unlink`，调用许可约束的线索投影 | **D** | 不能被外部 CRM 的“创建客户”按钮绕过 |
| 通用实验记录、模板、附件和实验室资源 | [材料服务](<../../../src/verdantrock_material/service.py>)、material 页面 | **B** | eLabFTW 适合接管通用 ELN 能力 |
| 绿磐产品、配方、试验方法及可比性规则 | [材料模型](<../../../src/verdantrock_material/models.py>) 与 `_references` 校验 | **D** | 单位、方法、标准版本、条件和配方快照必须保留 |
| 完整原材料批次/检测 LIMS | 当前有 trial.batch_id、组分和测量记录，不等于完整库存、留样、仪器与样品链 | **E** | SENAITE 覆盖面更大，但技术栈和迁移风险尚不适合直接选定 |
| 研发计划、成果及统计 | 当前有计划、任务、日期、里程碑和基础统计；提醒、依赖编辑、正式成果审批等未完整接线 | **C** | 可复用外部记录/计划能力；专业结果判定仍保留 |
| 员工业务权限、审批、Single Owner | [Management](<../../../src/verdantrock_leads/management>)、OwnerRuntime、Standing 授权 | **D** | 现有权限动作和来源批准不能换成外部管理员角色 |
| 通用登录、密码、MFA、未来 SSO | 当前部分接口/适配器存在，正式身份和 SSO 不能视为已验收 | **B** | 后续可接 Keycloak，保留本机 Owner 与业务授权 |
| 业务通知、设置、操作审计 | Management.notify、系统页面及日志已有部分实现；渠道和偏好不完整 | **D** | 保留业务通知与审计事实，不为单人环境引入重型通知平台 |
| 加密、去重、备份介质管理 | [lifecycle.py](<../../../src/verdantrock_leads/management/lifecycle.py>) 有隔离备份/恢复演练 | **A** | 通用归档存储可用 restic；一致性快照和恢复准入不替换 |
| Windows 启动、API 归属、原生安全桥 | [windows_dev.py](<../../../scripts/windows_dev.py>) 与 Tauri Rust 模块 | **D** | 已是本项目特定的宿主、版本和路径安全组合 |
| 正式更新、发行、跨平台 | 功能目录仍为 missing/未验收 | **E** | 没有必要在本轮选定或实施新发行体系 |

特别纠正三个容易高估的地方：

- **地图页面存在，不代表已经有真实底图。** 当前是 SVG 坐标示意。
- **试验、配方和文件模型存在，不代表已经是完整 LIMS。**
- **DELETE 路由存在，不代表允许删除。** 材料相关路由明确返回 `material_delete_disabled`。[路由源码](<../../../src/verdantrock_leads/api/material_routes.py:71>)

来源配置方面，23 条候选仍全部禁用：SG 6、MY 4、ID 3、VN 3、TH 3、CN 4。国家出现在配置里，不等于已经有可执行的真实来源。

---

**四、GitHub 候选项目及维护快照**

下表数值为本轮公开 GitHub API 读取结果；提交日期采用 UTC。`未结项` 是 GitHub `open_issues_count`，**包含 Issue 和 PR，不能当成缺陷数量**。

| 项目 | Star / Fork | 最近主分支提交 | 正式 Release 核查 | 未结项 | 代码许可 |
|---|---:|---|---|---:|---|
| [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) | 12,089 / 1,337 | 2026-11-14 | v6.18.0，11-11 | 314 | BSD-3-Clause，含历史第三方声明 |
| [OvertureMaps Python](https://github.com/OvertureMaps/overturemaps-py) | 280 / 48 | 2026-11-11 | v2.1.1，11-10 | 4 | MIT |
| [EspoCRM](https://github.com/espocrm/espocrm) | 3,617 / 1,041 | 2026-11-12 | 10.1.1，11-10 | 70 | AGPL-3.0 |
| [Frappe CRM](https://github.com/frappe/crm) | 3,982 / 1,610 | 2026-11-13 | v16.0.3，11-12 | 319 | AGPL-3.0 |
| [Twenty](https://github.com/twentyhq/twenty) | 60,939 / 10,090 | 2026-11-14 | twenty/v2.58.0，11-13 | 113 | AGPL + 应用例外 + MIT 包 + 商业文件 |
| [eLabFTW](https://github.com/elabftw/elabftw) | 1,493 / 369 | 2026-11-14 | 6.0.9，10-21；Latest API 指向旧分支 5.6.15 | 279 | AGPL-3.0 |
| [SENAITE Core](https://github.com/senaite/senaite.core) | 407 / 219 | 2026-11-13 | v2.6.0，2025-04-04 | 81 | GPLv2 |
| [APScheduler](https://github.com/agronholm/apscheduler) | 7,702 / 828 | 2026-10-26 | 3.11.3，06-28 | 92 | MIT |
| [Prefect](https://github.com/PrefectHQ/prefect) | 24,158 / 2,663 | 2026-11-15 | 3.9.3，11-13 | 862 | Apache-2.0 |
| [DuckDB](https://github.com/duckdb/duckdb) | 43,076 / 4,201 | 2026-11-13 | v2.0.0，10-21 | 1,220 | MIT |
| [Pyosmium](https://github.com/osmcode/pyosmium) | 402 / 78 | 2026-11-01 | v4.3.2，10-18 | 14 | BSD-2-Clause |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) | 4,204 / 190 | 2026-11-09 | v3.14.6-1，08-30 | 42 | MIT |
| [restic](https://github.com/restic/restic) | 37,230 / 1,968 | 2026-11-06 | v0.19.1，07-05 | 661 | BSD-2-Clause |
| [Keycloak](https://github.com/keycloak/keycloak) | 37,871 / 9,194 | 2026-11-13 | 26.8.2，11-05 | 3,580 | Apache-2.0 |

以上项目本次均未显示 archived。但“未归档、有新提交”不等于适合直接接管本项目。

维护和贡献活跃情况：

- **MapLibre、APScheduler、Prefect、DuckDB、RapidFuzz、restic、Keycloak**：最近提交样本有多名作者，并有近期 PR 活动。
- **Overture Python**：近期存在多名作者，查询时开放 PR 列表为空；不能据此认定缺乏维护。
- **EspoCRM**：最近十条提交样本集中于 `yurikuzn`，维护持续，但应考虑关键维护者集中风险。
- **Frappe CRM、Twenty、SENAITE**：近期提交样本均有多名维护者；Twenty 同时有机器人提交，不能把机器人活动当成人力规模。
- **eLabFTW**：正式发布由 Nicolas CARPi 维护，近期有 PR 和安全版本；本次没有取得完整贡献者统计。
- **SENAITE**：代码仍有活动，但最新正式 release 与当前日期间隔较长，是独立风险。

本轮检查了近期提交、开放 PR 和部分近期关闭记录；没有完成所有 Issue 的质量、响应时间或维护 SLA 审计。贡献者总数接口部分不可用，**未编造总人数**。

---

**五、功能、技术、部署与资源匹配**

资源等级是架构判断，不是本机实测。未读取本机硬件，也未安装候选进行性能测试。

| 候选 | 能接管什么 / 接口 | 数据与部署要求 | Windows、维护及主要风险 | 建议 |
|---|---|---|---|---|
| MapLibre | 地图交互、图层、标注、缩放；JS API，可放入 React/Tauri WebView | 不需要替换业务数据库；另需合法瓦片/样式/字体 | 集成成本较低；须测试 WebView2 WebGL、CSP、离线模式和瓦片请求 | **第一优先** |
| Overture Python | 官方数据提取、GERS 查询、版本变更查询；CLI/Python API | 外部文件/对象存储，保留现有标准 DTO | 有 Windows 二进制；网络请求和重试不能绕过原围栏，内存取决于范围 | 优先研究受控适配 |
| EspoCRM | 客户、联系人、商机、跟进、导入等；REST API | PHP，MySQL/MariaDB 或 PostgreSQL；独立 Web 服务 | 可 Docker 部署；中等维护成本；不是 React 组件，不能直接打开原 SQLite | **CRM 首选验证对象** |
| Frappe CRM | CRM、定制数据模型及框架能力；REST API | Frappe/Python/Vue，MariaDB、Redis 等 | Windows 通常走 WSL/Linux/Docker；依赖和升级成本高于当前本地 CRM | CRM 第二候选 |
| Twenty | 客户关系、自定义对象及现代界面；REST/GraphQL/SDK | TypeScript/NestJS、PostgreSQL、Redis、后台作业 | React 技术接近不等于可直接嵌入；资源和许可证分层更复杂 | CRM 第三候选 |
| eLabFTW | 实验记录、模板、附件、资源管理、导出；REST API/Python SDK | PHP、MySQL 系服务、Docker | 适合独立 ELN；不能直接接管配方语义、SQLite BLOB 和原批准记录 | **研发通用能力首选验证对象** |
| SENAITE | 样品、分析、实验室流程和 LIMS 实体；Plone/JSON API 体系 | Plone/Zope 栈，非现有 SQLite 模型 | 栈较重；2.x 源码仍有 Python 2 兼容约束；需连同 LIMS UI 评估，不能只装 Core | 暂不选定 |
| APScheduler | 时间触发、Cron/Interval 等通用调度计算 | 可作为 Python 组件；持久化方式按版本选择 | 3.x 与 4.x 架构不同，不能照 master 文档替换稳定版；现有 DST/漏时隙契约需逐项映射 | 仅组件级评估 |
| Prefect | Python 流程编排、观察、计划、失败处理 | SDK + 自托管服务；支持自己的 SQLite/PostgreSQL 元数据库 | 引入新的编排状态和服务；默认重试语义与 UNKNOWN 不兼容；运维中到高 | 当前不替换原 Worker |
| DuckDB | GeoParquet/CSV 查询、聚合、空间分析组件 | 嵌入式 C++ 引擎，Python/Rust 等接口；无必需独立服务 | 单机适合；大型扫描仍需限制内存/临时磁盘；扩展及远程读取需受控 | 优先作为扫描/分析组件 |
| Pyosmium | PBF/XML 读取、过滤和对象处理 | Python/C++，不要求业务数据库迁移 | 有 Windows wheel；大 PBF 的内存和坐标处理需边界限制 | 已有复用，继续使用 |
| RapidFuzz | 高性能字符串相似度 | Python/C++，无独立服务 | 成本低；不能将名称相似度直接作为企业合并依据 | 已有复用，继续使用 |
| restic | 加密、去重、备份介质和快照管理；CLI | 独立备份仓库，不接管业务表 | 支持 Windows；扫描成本取决于数据规模；必须先得到一致性数据库备份 | 优先验证备份外围 |
| Keycloak | 通用登录、MFA、OIDC/SAML 和身份管理 | Java 服务，生产需支持的关系数据库 | 适合未来多员工；当前单人单机运维收益有限；不能代替 Windows Owner/业务授权 | 延后、通过 OIDC 接入 |

几个已核实的兼容性限制：

- Frappe 官方安装文档以受支持的类 Unix 系统为主，Windows 可采用 WSL；其新版本依赖不等于当前 Python 3.12 环境可原地复用。[安装要求](https://docs.frappe.io/framework/user/en/installation)
- Twenty 自托管文档要求至少 2GB RAM，但这是其环境要求，**不是所有服务加 Windows/WSL 后的实际总占用**。[部署资料](https://github.com/twentyhq/twenty/blob/main/packages/twenty-docs/developers/self-host/capabilities/docker-compose.mdx)
- Keycloak 的开发文件数据库不适合生产，不能拿它替代现有 M3 SQLite 文件。[数据库要求](https://www.keycloak.org/server/db)
- APScheduler 4 与 3 的任务、Schedule、Job 和持久化设计不同，官方迁移文档也明确存在迁移限制。[迁移说明](https://apscheduler.readthedocs.io/en/master/migration.html)

**所有独立业务服务均不能直接继承原 SQLite、员工 UUID、RBAC 或审批状态。** 必须建立明确映射和迁移验收；“API 可调用”不是“权限已兼容”。

---

**六、许可证与安全审计**

**1．宽松许可证组件**

MapLibre、Overture Python、DuckDB、Pyosmium、RapidFuzz、restic、APScheduler，以及 Apache-2.0 的 Prefect、Keycloak，原则上更适合组件或服务复用。

但仍需按所选版本保留许可证、版权和必要 NOTICE，检查传递依赖及商标要求。**仓库顶层许可证不代表全部依赖已经完成法律审查。**

MapLibre API 元数据没有直接识别 SPDX，但实际 LICENSE.txt 是 BSD-3-Clause 条款，并包含早期 Mapbox 代码声明，不能仅按元数据的 `NOASSERTION` 判断其不可用。[许可证](https://github.com/maplibre/maplibre-gl-js/blob/main/LICENSE.txt)

**2．AGPL / GPL 必须单独决策**

- EspoCRM、Frappe CRM、eLabFTW：AGPL-3.0。
- SENAITE Core：GPLv2，不能未经核实自行标为 GPLv2-or-later。
- 修改 AGPL 服务并向网络用户提供交互时，需要按许可证履行对应源码提供义务；不能简单认为“公司内部使用就完全没有义务”。
- 独立 HTTP API 集成与直接复制其服务端/前端源码是不同情况。独立部署也不是任意规避许可证的保证。
- 将 GPL/AGPL 代码直接合入将来分发的 Tauri 软件前，需要对组合方式和所选版本进行专门审查。[Frappe 许可证](https://github.com/frappe/crm/blob/develop/LICENSE)、[eLabFTW 许可证](https://github.com/elabftw/elabftw/blob/master/LICENSE)、[SENAITE 许可证](https://github.com/senaite/senaite.core/blob/2.x/LICENSE)

**3．Twenty 是混合许可，不能整体写成“AGPL 可免费随便用”**

本次 LICENSE 明确区分：

- 大部分项目使用 AGPLv3；
- 部分 SDK、开发工具及 UI 包使用 MIT；
- 标为 Enterprise 的文件采用商业条款；
- 另有针对 Application Interfaces 的附加许可。

因此必须按实际使用的包、文件和版本审查。不能根据“React 项目”就把它的 UI 拿来替换 Workbuddy。[完整许可证](https://github.com/twentyhq/twenty/blob/main/LICENSE)

**4．代码许可不授予数据权利**

- Overture Python 的 MIT 不等于 Overture 全部数据都是 MIT。
- Overture 数据许可按主题和上游来源不同，可能涉及 CDLA、ODbL、署名及其他条件。
- MapLibre 的 BSD 不授予底图、瓦片、字体、Google/高德/百度数据的使用权。
- Pyosmium 的 BSD 不替代 OSM 数据许可。
- ACRA、企业登记及商业名单仍须保留现有 RightsGrant 和保存、导出、分享边界。[Overture 官方许可说明](https://docs.overturemaps.org/attribution/)

**5．本轮确认的安全与维护风险**

- **EspoCRM** 有已公开的历史邮件 HTML 注入公告；例如该公告标明受影响版本及修复版本。不能把“当前候选较新”当作完整安全证明。[官方公告](https://github.com/espocrm/espocrm/security/advisories/GHSA-3rh4-9hcq-g79m)
- **eLabFTW** 的 6.0.9 是 Critical security release，涉及两个 CVE；旧 5.6 分支发布说明明确提示应升级到 6.0。不能直接选择 Latest API 返回的旧维护分支，也不建议采用 6.1 alpha。[6.0.9 发布说明](https://github.com/elabftw/elabftw/releases/tag/6.0.9)
- **Twenty、DuckDB、Keycloak** 的当前发布记录包含安全或易受攻击依赖修复，说明版本冻结和持续补丁管理不可省略。
- **SENAITE 2.x** 的旧 Python/Plone 依赖是优先级很高的技术债风险。
- **Prefect** 的重试、缓存和恢复状态不能直接当作本项目账本或 Target Receipt。
- **restic** 能备份文件，不自动保证正在使用的 SQLite、多库业务事实和 UNKNOWN 的恢复一致性。
- **DuckDB/Overture SDK** 的扩展加载、S3 Range GET、内部并发及重试必须纳入发送和预算治理。

这里还有一项本地源码已经明确承认的限制：现有 Overture 包装记录的是一次**逻辑抽取**，Arrow S3 内部真实 GET 次数不可见。换成官方 CLI 或 DuckDB 并不会自动解决这个问题。[源码](<../../../src/verdantrock_leads/multi_source/overture.py:19>)

本轮是安全选型审计，**没有完成全部依赖 CVE 扫描、渗透测试或候选版本安全验收**。

---

**七、哪些自主开发资产应直接保留**

建议明确保留以下资产的控制权：

1. **来源权利与许可规则**：字段处理、查看、保存、导出、分享和保留期。
2. **Single Owner 与业务决定**：来源审核、封存、Worker 执行、Sales 是不同动作。
3. **唯一 UsageLedger**：公司、账户、Provider、员工、Grant、任务的统一预算。
4. **UNKNOWN 状态和原 Key 对账**：不自动退款、释放、换 Key 重发。
5. **Worker / Management / Target 的提交绑定与恢复**。
6. **UEN 等企业身份规则、跨来源证据关系和可撤销复核**。
7. **绿磐行业规则、配方快照、试验条件和可比性判断**。
8. **Windows 本机身份边界、固定 Rust 桥和已稳定的启动入口**。
9. **来源准入后的线索转客户桥**。
10. **历史审计和不可变回执**。

外部 CRM、ELN 或编排系统应该成为受控边界的一部分，不能反过来成为绕过这些规则的入口。

---

**八、未来旧模块清理范围**

以下是**候选清理范围**，不是删除批准。共享文件中的专业逻辑必须先拆清，不能整文件直接删除。

| 替代方向 | 未来候选旧资产 | 必须保留或迁移的内容 |
|---|---|---|
| MapLibre 接管渲染 | PlaceMap、place-map 中的自绘坐标布局和交互 | 许可坐标过滤、来源署名、地点详情和空值语义 |
| EspoCRM 接管通用 CRM | [CRM 后端目录](<../../../src/verdantrock_crm>)；[CRM API](<../../../src/verdantrock_leads/api/crm_routes.py>)；[CRM 前端目录](<../../../desktop/src/crm>)；Rust CRM 动作 | 客户/联系人/负责人映射、原 UUID 关系、来源准入桥、审计和回执 |
| eLabFTW 接管通用 ELN | material 服务中通用记录/附件能力、对应表单和文件操作；[材料前端](<../../../desktop/src/material>)、[材料 API](<../../../src/verdantrock_leads/api/material_routes.py>) | 产品/配方/方法/单位/标准/条件、历史快照及比较规则 |
| Overture 官方 SDK / DuckDB 接管扫描 | OvertureAdapter 中重复的格式读取、扫描和版本查询实现 | 标准业务 DTO、权利投影、原来源证据、发送和预算边界 |
| APScheduler 部分接管触发计算 | schedule.py 中确认等价的通用计算部分 | occurrence_key、漏时隙政策、原计划/Run、自动与手动分离 |
| restic 接管备份介质 | 自行扩展的加密归档、介质保留及去重逻辑 | SQLite Backup 一致性、manifest、会话撤销、额度不复活和恢复审批 |

数据库及测试依赖也已定位：

- CRM：`crm_objects`、`crm_receipts`、`crm_audit`、`crm_active_links`、`crm_version`。[仓库定义](<../../../src/verdantrock_crm/repository.py:8>)
- 材料：`material_objects`、`material_history`、`material_receipts`、`material_audit`、`material_blobs`、`material_version`。[仓库定义](<../../../src/verdantrock_material/repository.py:8>)
- Worker：原 plans/runs/steps/events/commands、provider_usage 和治理关联结构不能作为普通队列垃圾清理。
- 测试：[CRM 后端](<../../../tests/test_d2_crm.py>)、[CRM 前端](<../../../desktop/tests/crm-flow.test.mjs>)、[材料后端](<../../../tests/test_d3_material.py>)、[材料前端](<../../../desktop/tests/material-flow.test.mjs>)、[Overture](<../../../tests/test_m1_3_overture.py>)及 D26 恢复测试。
- 配置/依赖：国家、行业、来源、权限配置，以及 Python/前端/Rust 依赖清单都要逐项迁移，不能只删除页面和服务文件。

彻底清理的前提应为：

**新模块完成真实隔离接管验收 → ID/权限/历史数据核对 → 切换唯一写入权威 → 关闭旧写入 → 删除旧运行代码、路由、配置和无用依赖。**

历史业务数据、法律保留、审计及原失败证据应按批准的归档规则保存。**删除旧代码不等于删除历史证据，也不能长期保留两套可写 CRM 或预算权威。**

---

**九、建议的集成优先级和后续任务**

| 建议任务 | 目标 | 验收重点 |
|---|---|---|
| **OSS-01.1：MapLibre 适配与许可证冻结** | 最小范围接管地图渲染，保持 Workbuddy 布局 | 合法数据源、无许可坐标不显示、WebView2、CSP、原生操作、请求边界 |
| **OSS-01.2：EspoCRM 隔离适配验证** | 用少量合成客户验证现有字段和 API 映射 | 客户/联系人/商机/负责人、员工国家权限、原 Key 幂等及线索准入 |
| **OSS-01.3：eLabFTW 隔离适配验证** | 验证实验记录、附件、模板与现有材料模型映射 | 配方及方法快照、文件 SHA、导出、历史和权限，不先迁移全部研发库 |
| **OSS-01.4：数据处理组件与备份验证** | 比较现有 Arrow 与 DuckDB/官方 Overture 工具；验证 restic 外围备份 | 大文件边界、可计量请求、格式漂移、SQLite 一致性及恢复不抹消费 |
| **OSS-01.5：单一权威切换与旧模块退役设计** | 只处理前述已选定且已验收的替代项 | 无双写权威、无丢失历史、无遗留旁路、明确删除清单 |
| 后置研究 | APScheduler、Prefect、Keycloak、完整 LIMS | 有明确收益和组织/部署条件后再决定，不与上述任务一起引入 |

**最适合首先实施的中型任务是 OSS-01.1。** 它能补齐当前明显缺失的成熟地图渲染能力，对现有 CRM、研发、预算和治理数据库的扰动最小。

CRM 方面，我建议**先验证 EspoCRM，不同时部署三个 CRM**。研发方面，先验证 eLabFTW 的通用记录能力；目前不建议直接转向 SENAITE 全套 LIMS。

---

**十、最终判断与未完成核验**

本轮已完成：

- 当前本地/远程版本只读核验。
- 五大业务域及主要源码、API、数据表、UI 和测试的静态盘点。
- 14 个候选项目的维护、发布、许可证及集成初筛。
- A–E 分类、未来清理边界和后续阶段建议。
- 保护摘要及最终工作区无变化核对。

仍不能据本轮宣布完成的事项：

- 候选在本机的安装、资源占用和性能实测。
- SQLite 数据迁移、员工权限映射和实际 API 接管。
- 全量传递依赖许可证及安全漏洞审计。
- Workbuddy 原模板的合同/版权归属鉴证。
- 真实来源、真实 Owner、生产写入及正式分发许可。

仓库根目录目前未发现常见的顶层 `LICENSE`/`COPYING` 授权文件；已有许可证审查报告不等于本项目自身的分发许可证。未来若考虑分发，应把自主代码、原模板、第三方组件和数据许可一起明确。

**核心问题的答案是：地图引擎、通用 CRM、通用实验记录/附件、地理文件处理、模糊匹配、调度基础算法、备份介质和未来标准身份协议，没有必要继续从零开发。其中部分技术已经在复用，应继续使用；真正应保留自主控制的是绿磐的业务语义、证据、权限、预算和提交安全。**

本轮未创建或修改文件，Git 仍干净，HEAD 保持 `936696d`。已停止，等待负责人审阅 OSS-01.0，不自动启动 OSS-01.1。


<!-- END ORIGINAL OSS-01.0 -->

