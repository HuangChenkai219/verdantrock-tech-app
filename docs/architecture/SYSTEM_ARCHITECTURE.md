# 总体架构、业务边界与运行模式

核心架构原则状态：Accepted；正式批准日期：2026-10-14；依据 [Architecture Baseline v1.0](ARCHITECTURE_BASELINE.md)。所有组件服务绿磐科技一个组织，部门不视为租户。本文图示和具体框架/运行参数是未实施的目标设计；最终客户端框架、部署、迁移/调度时间等为Undecided，不因原则批准自动成为已实现或最终选型。

## 1. 总体软件架构图

~~~mermaid
flowchart TB
  subgraph Clients[公司员工设备]
    Win[Windows 客户端]
    Mac[macOS 客户端]
    CLI[受控管理 CLI]
  end
  subgraph Backend[公司控制的唯一权威后台 单租户]
    API[版本化 API 与认证权限]
    IAM[员工 部门 角色 客户分配 审计]
    Master[企业主数据与证据治理]
    Leads[线索发现与复核]
    CRM[CRM 与销售模块]
    BI[市场分析模块]
    RD[研发模块]
    WF[工作流模块]
    Jobs[任务控制面 单次与常设授权 配额 版本快照]
    DB[(共享 PostgreSQL 目标)]
    Isolated[(许可隔离来源存储)]
    Outbox[事务事件与接入回执]
  end
  subgraph Execution[独立执行域 物理部署 Undecided]
    Worker[独立长任务 Worker]
    Router[Country Source Router 多来源规划]
    Providers[Provider Adapter 插件]
  end
  Sources[官方登记 地图 工业目录 授权数据]
  Win -->|HTTPS| API
  Mac -->|HTTPS| API
  CLI --> API
  API --> IAM
  API --> Master
  API --> Leads
  API --> CRM
  API --> BI
  API --> RD
  API --> WF
  Leads --> Jobs
  WF --> Jobs
  CRM --> Master
  Leads --> Master
  BI --> Master
  RD --> Master
  RD --> Jobs
  Master --> DB
  Master --> Isolated
  Jobs --> DB
  Jobs -->|领取与心跳| Worker
  Worker --> Router
  Router --> Providers
  Providers -->|额度预留后访问| Sources
  Worker -->|许可过滤后的接入命令| Master
  Master --> Outbox
  Outbox --> BI
  Outbox --> WF
~~~

图示逻辑架构，**物理部署位置、操作系统及云服务商：Undecided**。公司控制的唯一权威后台及独立Worker可同机、异机或按获准地域分布，具体选择另行决策；逻辑权威可以通过受控复制/高可用运行，不等于必须只有一台物理机器。独立Worker不等于必须独立微服务仓库。PostgreSQL是未来数据库演进方向，不确定服务器位置；当前三份SQLite保持不变。许可隔离按实际条款实施，不把隔离等同于授权。

## 2. 模块边界和依赖规则

| 模块 | 拥有的数据/职责 | 允许依赖 | 不允许直接承担 |
|---|---|---|---|
| access（内部访问） | 员工、部门、角色、会话、客户访问策略 | 小型共享标识/审计接口 | Provider内容采集、外部公众注册 |
| master_data | 法人/集团/工厂/地点、标识、关系、字段证据和合并 | rights、共享标识和审核决定契约 | 销售阶段、搜索预算 |
| lead_collection | 搜索规则、候选、行业评估、覆盖结果 | master_data、provider ports、jobs | CRM自动销售批准 |
| enrichment | 独立资料提案、网站权限、联系方式核实 | master_data、rights、jobs | 无权限批量官网采集 |
| review | 复核任务、分维度决定、修正与撤销 | access、master_data应用接口 | 把确认行业同步为联系方式已核实 |
| crm | CustomerAccount、归属、业务联系人、客户关系 | master_data、access、review状态 | 修改登记法人证据 |
| sales | 商机、阶段、跟进、销售活动 | crm应用接口、jobs | Provider直接查询与合并主体 |
| market_analysis | 合规投影、指标、报告、样本评价 | 稳定查询接口、获准投影服务/事件；来源输入可选 | 读取Google受限原文、把搜索样本当全量市场 |
| research_development | 材料研发项目、试验、配方版本与研发记录 | 身份/权限/审计/文档应用接口；企业主数据接口按需使用 | 依赖线索包或直接读取CRM/采集表 |
| workflow | 公司批准的流程、条件、执行实例 | 版本化命令/事件、jobs | 直接更新其他模块表或任意代码执行 |
| task_runtime | 任务、执行、租约、取消、回执、恢复 | repository、audit、authorization | 企业业务行业结论 |
| provider_integration | Country Router、多来源任务图、Provider Quality Profile、能力目录、传输、来源插件 | rights、budget ports、配置 | 创建正式客户或访问客户分配表 |

依赖方向：客户端/CLI → 应用服务 → 领域规则 → 端口；基础设施实现端口。**线索采集只是业务模块之一，verdantrock_leads是现有采集实现的包名，不是未来软件的根包或共享能力SDK。CRM、市场分析、销售、研发及其他模块不得要求安装、导入或启动它才能使用。**未来共享能力以独立契约提供，现有采集包实现或调用兼容端口。

初期模块可在组合根选择装配、同包发布；各模块私有表只由该模块repository访问。跨模块读写均通过稳定应用/查询接口或获准事件，不跨库SQL、不import其他模块ORM。受控报表投影由拥有者提供接口/事件物化，投影服务管理自己的只读存储，不自行连接业务私表。研发可完全不使用线索和客户数据；需要某功能时按明确接口接入。共享内核仅包括稳定ID、时间、分页、安全错误和事件信封，不放全部业务模型。

建议未来目录为 modules/master_data、modules/leads、modules/crm 等，interfaces/http、interfaces/cli、workers、integrations/providers、infrastructure。这是逻辑目标，不在本次移动现有文件。

增加功能的步骤：确定表/命令/事件归属 → 注册模块和API路由 → 配置权限 → 订阅必要事件 → 契约与回归验收。原模块的公共接口保持兼容。新增依赖只在组合根装配，不能让所有模块都import新模块。

## 3. 多员工账号、部门、角色与客户分配

单租户仍采用完整的服务器认证与授权。建议优先接公司既有身份服务，通过OIDC；若公司没有身份服务，可采用仅管理员开户的内部身份服务。不得开发公众注册或由客户端自报角色。员工离职禁用账号、撤销会话和设备令牌；保留历史actor ID。

基础模型：Employee、Department（层级）、Role、Permission、EmployeeRole、AccountAssignment、AuditAction。员工可属多个业务组；部门层级访问须明确授权，不默认所有上级都可看全部字段。

| 角色 | 默认允许范围 | 高风险动作 |
|---|---|---|
| 系统管理员 | 员工、配置、运行维护 | 不因系统管理权限自动获得全部客户联系方式导出权 |
| 数据管理员/复核员 | 候选、来源证据、主数据复核 | 依据许可审批字段与身份合并；不能修改原始来源事实 |
| 采集操作员 | 获准地区的计划和任务 | 只能在有效授权及请求额度内启动，不能放宽许可 |
| 销售员工 | 自己分配的客户/跟进 | 客户转移需部门经理或授权主管批准 |
| 部门经理 | 授权团队的客户和活动 | 导出单独权限及字段许可检查 |
| 分析员 | 获准统计与脱敏投影 | 明细/联系人下载不随报表权限自动开放 |
| Worker服务账号 | 指定队列、授权和接入命令 | 没有人类管理员权限，不能任意导出主数据 |

按 action + resource + assignment_scope 判定，例如 crm.account.read/self、team、company；customer_assignment保留primary_owner、collaborators、department、valid_from/to、revision。转移事务同时保存前后归属和审计；并发分配通过If-Match拒绝覆盖。客户归属存CRM，法人主数据不被部门各复制一份。来源许可是独立门槛，员工有业务权限也不自动获得被禁止字段。

审计记录可信actor、服务账号、代理发起人、request/operation ID、动作、资源ID、时间、理由、允许的变更摘要、权限结果及授权引用。密钥、受限内容和不必要联系人不得进入审计正文。审计采用追加及严格写权限；修正作为新动作，不删除旧动作。审计、个人数据和许可内容的留存期限分别配置。

正式运行支持Standing Execution Authorization：拥有 execution.authorize 权限的管理员预批指定国家/地区、行业、数据源/产品/用途、执行频率和时区、有效期限、调用及费用上限。Worker在有效授权内可自动执行每日任务，不需要每请求人工确认。每次运行仍派生独立执行记录、锁定版本并在每HTTP前检查许可与额度；越界、来源权限变化、超限、到期或撤销则停止/重新审批。常设授权不赋予Worker管理员身份，不批准任何来源CRM权利；单次授权继续用于试点和诊断。详见 [执行契约](CONTRACTS.md)。

## 4. Python 后端与桌面端通信

建议后端采用FastAPI/Pydantic封装现有应用服务，提供HTTPS JSON API、OpenAPI契约和SSE任务进度。后台API服务进程与长任务Worker不同：FastAPI/Uvicorn的Web进程worker不是采集任务执行器。[官方部署说明](https://fastapi.tiangolo.com/deployment/concepts/)。

桌面推荐候选是Tauri 2 + TypeScript/React统一UI，Electron作为兼容性备用；Python业务逻辑留在后台，不迁入Rust或JavaScript。[Tauri官方介绍](https://v2.tauri.app/start/)、[Electron安全指南](https://www.electronjs.org/docs/latest/tutorial/security)。

| 桌面选项 | 适用理由 | 确认前验证 |
|---|---|---|
| Tauri 2 | 使用系统WebView，桌面壳和权限边界清晰；主模式只访问后台 | Windows/macOS WebView、中文输入、表格、下载、OIDC浏览器回调、证书和签名 |
| Electron | Chromium行为一致，生态成熟 | 内存/安装包、版本更新、安全配置及维护投入 |
| PySide/Qt | Python统一栈、适合原生表单 | 跨平台界面投入、Web交互与具体许可；不默认购买商业许可 |

最终桌面框架需小规模平台验证后另立实施决策；当前不创建客户端。默认桌面不内置采集Python，更不保存Provider密钥。凭据、刷新令牌保存在系统安全凭据库，短时访问令牌仅在内存；OIDC采用系统浏览器和PKCE。允许域名白名单、TLS校验、禁用任意远程脚本/通用shell执行。打开地图URL仅响应员工主动选择，不抓取页面。

通信规范：提交任务返回202及job_id；GET状态/游标事件；取消是安全检查点的停止请求。无长HTTP连接等待采集完成。断线重连使用Last-Event-ID；进度包含安全统计，不包含受限来源字段。附件通过授权短链或受控流式下载，URL不写日志。REST优先，暂不引入gRPC和双向WebSocket。

本地试验模式可以使用可选Python sidecar，同一API契约绑定127.0.0.1随机端口、每会话随机令牌、严格Origin/Host校验；令牌不进入URL/日志。它只管理隔离试验库，不冒充公司主库。封装Python和macOS签名的可行性尚未验证，不能据架构设计宣称已可打包。

## 5. 部署位置 Undecided：本地、内网、云端和混合候选

**部署决策状态：Undecided。**公司控制的唯一权威后台是逻辑定义；不预先指定公司内网或云服务器，不选定服务器操作系统、运行地域、云服务商或托管方案。独立Worker、集中主数据和唯一配额控制面的要求适用于所有候选。物理方案以后依据访问需求、运维能力、来源合同、地域、可靠性和成本另立决策；下表不排序，也不指定首个共享模式。

| 候选模式 | 逻辑权威与可能运行位置 | 约束 |
|---|---|---|
| 本地/开发试验 | 当前CLI或隔离sidecar + SQLite +本地测试任务 | 不冒充公司共享权威；员工电脑关闭则本地试验停止 |
| 本地受控部署 | 公司选择的常驻主机运行后台/Worker | 仅在可用性、备份和多人访问可满足时评估；不默认员工工作站承担生产任务 |
| 公司内网部署 | 获准内网环境运行API、Worker和共享存储 | 需身份、网络、常驻运行、备份和监控；尚未选定 |
| 公司控制的云部署 | 获准云环境运行同一单租户逻辑后台 | 服务商、OS、地域、数据传输和费用另行批准；尚未选定 |
| 混合部署 | 一个逻辑权威后台及配额控制面，获准Worker可分布运行 | 遵守来源地域与传输合同，不允许离线账本重复消费；尚未选定 |

上述运行环境仅为候选；本地或内网部署不等于每员工独立主库。早期共享试点可把既有SQLite放在后台主机本地磁盘，由单写入网关串行提交；Worker经网关预留额度和提交结果，客户端不访问文件。正式多写入者/多主机Worker前迁移到PostgreSQL。SQLite不放SMB/NFS/网盘同步目录供多机写入。[SQLite使用建议](https://www.sqlite.org/whentouse.html)。

离线客户端首期只允许授权、最小化、可到期的读缓存；断网修改为未提交草稿，重新联网后校验权限和版本再提交。禁用账号后无法立即召回离线设备中的全部明文，这是离线能力风险，因此联系人批量离线与完整本地复制不列为默认功能。

## 6. 微服务拆分条件和顺序

Worker独立运行是初期必要能力；国家和Provider是配置/插件维度。仅满足下列明确需求后评估拆服务：

- 单模块资源争用影响API响应，且隔离进程或队列无法解决。
- 明确不同发布节奏、负责人及独立运维能力。
- 来源合同要求独立凭据、网络、地域或存储安全域。
- 集中后台规模需要独立横向扩容，并已有可靠幂等、事件与监控。

优先候选：大量采集Worker池或分析计算；CRM和主数据初期同后端。拆分必须有表所有权、契约版本、超时/补偿、独立监控、部署与回滚演练；拆出服务不能跨库直接写主数据。先抽端口再改变进程/部署，不按27分片或国家数建立服务。没有当前性能数据支持立即上Kubernetes、服务网格或多区域主主复制。
