# D18 自主采集控制实施计划

> 使用 superpowers:subagent-driven-development 在当前分支连续实施；负责人已明确授权自行决定技术细节，无须逐按钮审批。保留本工作区已有未提交成果，不自动提交Git。

**目标：** 在现有Windows开发版、原Worker和同一隔离Worker权威数据库上，实现员工可用的多国家任务、自动调度、运行控制、范围化离线常设授权及真实状态界面。

**架构：** 继续使用Typed Configuration、原Worker计划/运行/UsageLedger/检查点/事务。多国家任务为同库中的聚合元数据，子执行复用原计划/运行，不能另建执行引擎或业务线索库。当前只开放明确synthetic的离线Provider，真实Provider保持可见阻断，不改ACRA固定宿主绑定与历史批准。

**技术栈：** Python/FastAPI/Pydantic/SQLite既有Alembic；Tauri2固定Rust桥；React/TypeScript/Vite及现有组件。

**需求：** 本会话D18；[长期要求](../../../product/LEAD_COLLECTION_DAILY_OPERATIONS.md)；[ADR0003](../../../architecture/adr/0003-worker-and-controlled-execution.md)。

## 全局约束与设计决定

- D17待批GET、D15申请、D14消耗记录、正式三库、旧工作区、原Workbuddy74文件/26截图全部保护；本轮不联网、不发真实授权、不生产写入。
- 一键任务保存后后台创建独立任务及原Worker子运行。目标净新增来自已获准真实事务的净新增；synthetic离线完成只能增加离线处理数，净新增始终0，目标不足明确显示。
- 国家/父子地区、行业及优先级、关键词/排除词从现有配置权威读；真实来源不可用要列明原因，不能将选中的真实来源偷偷替换为fixture后声称成功。
- 自动开关仅控制新自动派发；手动任务及在途任务不受自动关闭影响。全局/来源紧急门禁独立生效，逐新请求及检查点校验。
- 任务暂停与继续使用原运行ID/检查点；未知在途结果先对账、不能强制恢复。保持幂等、If-Match、持久回执、审计。
- 常设授权是现有Worker权威内的范围化离线执行委托，不是新的员工身份或生产权利；管理员发给已有有效员工，普通researcher凭有效范围自主执行，旧任务写RBAC不普遍放宽。
- Windows后台与页面生命周期独立；新建D18专用持久隔离工作区，旧库不自动迁移。正式服务器部署待定。

## 接口与文件分工

### A. 原Worker安全控制

修改`worker/service.py`、`runtime.py`、`contracts.py`、`store.py`、`management.py`、`schedule.py`和`worker_migrations/versions/worker0004_*`；必要测试`tests/test_d18_worker.py`。

产出：`pause_run(id)`、`continue_run(id)`；`control_emergency(provider,stopped,actor,reason,expected_revision)`和`emergency_state(provider='*')`。暂停状态必须持久；原cancel/resume含义保留。`_authorization`调用`worker.autonomy.check_run(service,connection,row)`，该函数对非D18运行无副作用；调用方无需可变回调。手动运行不受计划enabled约束；原trigger保护可保持，D18受控服务在原事务内派发。新增schedule.local_times兼容旧local_time、每日slot使用完整时隙去重。

### B. 同权威自主任务服务和Typed API

新增`worker/autonomy.py`、`worker/autonomy_contracts.py`、`api/collection_control_routes.py`、`worker0005_*`（依赖worker0004）；只在`api/app.py`安装固定路由。测试`tests/test_d18_autonomy.py`。

固定前缀`/v1/collection-control`：GET catalog/tasks/tasks/{id}/operations/{key}；POST tasks、tasks/{id}/actions/{start|auto_enable|auto_disable|pause|continue|stop}、grants、grants/{id}/revoke、emergency。新命令全部Idempotency-Key，变更需If-Match；回执包含resource_id/revision、类型和真实状态，未知只查询原Key。

任务体：name、targets:[{country_code,regions:[id]}]、industry_id、keyword_ids、provider_ids（顺序优先级）、target_new_valid、max_requests、max_cost_microusd、daily_max_requests、daily_max_cost_microusd、schedule:{enabled,timezone,local_times}。返回任务包含task_id/resource_id/revision/definition、自动状态/next_run_at、子plan/run引用、汇总真实/离线/未知计数、创建/开始/更新时间和阻断原因。catalog包含真实配置选项、有效授权/人员可授权目录、来源allowed/reason/mode及紧急门禁，禁止renderer自选身份或路径。

所有任务/委托/预算/命令审计存原Worker库的新附属表，不新增业务库；子执行及请求账本沿用原表。`check_run`必须在Worker独立进程仍能校验当前委托/撤销/员工启用及国家范围；运行关联存在但服务缺失必须fail closed。来源真实执行始终拒绝，开发委托不能变为真实授权。

### C. 原生与UI

新增`desktop/src/api/CollectionControlPanel.tsx`和类型化`collection-control.ts`，插入现有任务/日志、配置、来源和系统设置的采集控制区域；不改变五导航22页。最小固定Rust桥可扩展原`api_control`枚举，前缀为`collection_*`，API体服务端严格验证；不加通用HTTP、Shell或文件能力。新UI使用原Card/Table/Drawer/Modal及主题。

真实状态轮询有清理和断连/更新时间提示；按钮忙碌与未知写入锁定，只有真实回执才提示成功。管理员委托/撤销、紧急停止/重开均有确认和理由。任务支持修改自动计划参数及查看子运行/日志/已保存结果入口；真实来源显示未授权，净新增不使用测试数。

### D. 装配、统一验收和覆盖

根任务负责D18持久隔离启动器（复用D4进程管理/合法新开发会话），后台实例及Windows开发EXE；不覆盖旧EXE。完成后一次原生验收：管理员授权、员工多国家任务、自动/手动分离、暂停/继续/停止、紧急门禁、重启状态、回执恢复；只对变更相关模块测试。更新唯一features.json后inventory逐项审核，Render及无参数覆盖门禁，生成一份D18报告及唯一问题台账更新。

## 进度与冲突复核

| 工作组/接口 | 复核与裁定 |
|---|---|
| A与B同用Worker契约/迁移 | A独占原Worker文件及0004；B独占autonomy新文件与0005，check_run接口固定；B不改A文件 |
| B与C同用JSON契约 | 以上固定前缀及任务体；变动以B最终Typed DTO为准并通知C，禁止UI另建权限逻辑 |
| C与D启动及Rust命令 | C负责固定Rust桥/UI；D仅启动器、装配与验收，不改C页面 |
| A内部兼容 | 旧数据库只读取旧能力；新增状态控制需显式新schema，旧库不隐式迁移 |
| B内部权限/预算 | 单权威事务统一预留，独立Worker逐步复核，不以API鉴权一次代替执行期授权 |
| C内部成功/未知 | 通过回执字段核对提交；超时锁定原Key，禁止Toast替代成功 |

- [x] A Worker状态/调度/紧急门禁：先失败测试再实现并定向验证。
- [x] B 自主任务/常设委托/API：先失败测试再实现并定向验证。
- [x] C 类型化桥/UI：类型/状态与错误处理检查、必要前端测试。
- [x] D 装配与Windows统一验收、覆盖、保护核验及统一报告。

裁定：当前分支`codex/d18-collection-controls`由原工作区保留全部脏修改建立，不复制/重置已有成果；不自动commit。用户明确要求连续实施，省略逐子任务设计确认。只使用已批准的离线执行范围，不能因为开发功能完成而放行D17或真实Provider。

实施记录：A/B/C已完成；Windows原生主流程已取得，自动到点/未知回执问题只做受影响补验；累计处理与离线去重口径分别显示。在途运行存在时修改时区/时刻409；闲置修改同步更新hash和派生synthetic授权，父级预算不重置。原失败和新证据均保留，最终门禁完成后关闭D。

最终原生补验已取得：自动到点派发、关闭自动不抛弃已派发子运行、提交后超时只查原回执；代码/原生证据分别记录版本，不覆盖失败。最终覆盖门禁与完整性结果在统一报告引用日志中。
