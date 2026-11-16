# D1.5 全球线索采集功能补齐｜统一实施与验收

日期：2026-10-18。结论：**本轮已接功能通过 Windows 隔离技术验收，整体为有明确缺口的阶段交付；不代表全球业务全覆盖或生产就绪。** A/B/C 连续实施，未启动下一阶段。重要剩余项见 [遗留清单](D1_5_OPEN_ISSUES.md)，逐功能状态以 [生成矩阵](../platform/generated/FEATURE_MATRIX.md) 为准。

本轮 D1.5 是负责人新批准的业务阶段；历史计划里同名的“D1.5正式发行”继续作为独立 Release 工作 **Deferred / Pending Owner Approval**，未取消，未实施。

## 已实现的桌面入口

| 范围 / 功能ID | 真实入口及行为 | 当前限定 |
|---|---|---|
| A / LEAD-ADVANCED-FILTER | 线索数据库：国家、地区、行业、复核状态、名称查询和编号/名称服务端升降序 | 透传既有 Typed LeadQuery；不复制权限/筛选规则。Provider/bbox等全部可选契约项尚未全部暴露；总量未知保持未知 |
| A / LEAD-GLOBAL-REVIEWS | 数据库“复核汇总”及总览：当前批次、上一批/下一批、跳转候选复核 | 后端注册三维状态和关联复核记录；不将当前页当全量待办。关闭详情后可重复打开同一候选 |
| A / RELATION-DETAIL / RELATION-PROPOSE / RELATION-REVIEW | 详情“去重记录”：关系表、详情/审计Drawer、申请Modal、确认/拒绝/暂缓/撤销、原操作回执查询 | 请求只引用后台已存在的同地点许可，不签发新许可。原生正向证据为明确标识的隔离 fixture 地点与短期 fixture 许可；不是企业真实经营地点认定。拒绝分支已接线但未取得本轮独立原生成功证据 |
| A / LEAD-PLACE-READ | 原“地图位置”Tab增加后台投影允许的地点名称、地址、坐标 | 无权/未返回保持空值；底图和真实SG地点业务验收延期 |
| B / SOURCE-DIAGNOSTICS | 来源页“真实来源能力与诊断”：国家范围、路由能力、条款状态、模式、阻断原因、真实Worker预算及详情 | 读取运行目录；不执行在线连接测试、不暴露凭据。来源quota未知，不能用Worker预算替代第三方额度。原模板来源卡继续显式演示 |
| B / ROUTER-PLAN | 任务页“采集规划与配置预览”：可信地区/行业、来源、请求上限，引用已保存配置，显示原路由规划结果 | 纯预览：0请求、0任务、0授权。配置只检查存在、类别、国家并展示版本/enabled及缺失类别；不把草稿编译/替换运行配置。关键字/排除词和任意新地区的完整运行依赖仍由C3发布编译器负责 |
| C / QUALITY-READ | 详情“质量与补全”：原三维判断、来源版本、许可字段证据；有独立企业使用权时读取已有质量指标/补全运行结果 | 7条历史候选无独立企业许可，实测指标/补全为null并显示拒绝原因。没有正向已许可样本的原生证据；未开放补全采集、联系人提取、身份合并或质量规则编辑 |
| C / HOME-SUMMARY | 工作台原卡片/待办/动态及线索总览：真实候选、待核实、任务历史和阻断提醒 | 当前身份首个国家范围，候选最多1000；partial不报告全量总数。今日新增、成功率、CRM指标未接线。运行状态不是Worker进程心跳 |

旧CLI目录/规则管理、来源在线诊断/质量对比、UsageLedger全来源额度、完整去重合并和补全写入等没有因为相邻只读投影接通而被标记完成。功能缺口保留在唯一目录。

## 最小API扩展与审查依据

复用 M1关系服务、M3查询/RBAC、原 CountrySourceRouter、Worker账本、质量和补全服务，不另建数据库、权限体系、状态机或采集器。新增契约快照为 [OpenAPI](../../api/lead-http.v1.d1_5.openapi.json)。

| API | 权限与副作用 |
|---|---|
| GET /v1/experience/summary | read + 国家范围；有界聚合，任务数据另查现有tasks_read权限；无网络/写入 |
| GET /v1/experience/providers | read + 国家范围；budget权限独立，不足时budget=null/forbidden；无网络/写入 |
| POST /v1/experience/preview | read + 国家范围；引用管理草稿另需administration；这是纯查询，无命令副作用，不生成幂等审计或预留额度 |
| GET /v1/experience/quality/{id} | 先执行原字段/来源/国家投影，再检查独立企业许可；只读已存储结果 |
| GET /v1/experience/relationship-operations/{operation_id} | review + 本人操作回执 + 候选国家范围；其他操作者查不到其回执 |
| POST /v1/experience/relationship-proposals | review + 候选/地点/许可引用范围；UUID白名单DTO、拒绝额外permission/actor；Idempotency-Key + If-Match；复用原许可/到期/证据门禁 |

既有 POST /v1/reviews/relationships/{id} 通过固定桥接入。申请与原ReviewAction日志在同一现有事务提交，重放必须匹配请求，不确定结果只查同actor/key回执；没有盲重发、前端签发许可或直写数据库。新增schema导致全OpenAPI components指纹变化，旧操作绑定逐项保留并比较契约，未据此升级功能状态。纯预览不应用草稿，并不等于“发布前校验通过”。

Rust延续固定枚举 api_read / api_review / api_export / api_config / api_control；国家、UUID、排序、请求体大小等仍受限。不新增任意URL、Shell、通用文件读写、跨域通配或宿主权限，CSP沿用本地限制。

## 实际验证及证据

| 检查 | 实际结果 / 证据 |
|---|---|
| Python针对性回归 | 57 passed：D1.5扩展 + 原M3 API + 原M1关系服务；[日志](../../../desktop/evidence/d1_5/backend-tests.log)。包含许可引用、额外permission拒绝、本人幂等回执、国家拒绝、质量许可拒绝、未知总量、纯预览账本不变 |
| 前端状态流程 | 40 passed：[日志](../../../desktop/evidence/d1_5/frontend-tests.log)，包含新增关系提交后超时查询回执，以及既有Review/Export/Config/Control流程 |
| Rust | 10 passed：[日志](../../../desktop/evidence/d1_5/rust-tests.log)，固定路由/类型/输入及既有控制保护 |
| 最终开发构建 | Windows debug EXE完成，无bundle/安装器：[日志](../../../desktop/evidence/d1_5/windows-build-final.log) |
| 真实Windows原生E2E | 实际EXE WebView2 → Rust → localhost Python → 独立SQLite/Worker；[完成证据](../../../desktop/evidence/d1_5/e2e.json)、[同SHA主流程](../../../desktop/evidence/d1_5/e2e-main-flow.json)、[执行脚本](../../../desktop/scripts/verify-d15.mjs)。最终SHA：`ae5019b3eec0da8f898b98413189ed385b45233fe0c67e73d5e064349f7351fc` |
| 主要原生闭环 | 7历史候选；UI顺序与API排序一致；空筛选不回落Mock；汇总跳转/同候选重复打开；质量真实许可阻断；关系申请、确认、撤销、暂缓及提交后超时回执，审计4项；来源诊断；纯规划账本不变；国家切换清空旧规划；真实工作台/总览；Review导出申请回归；范围403 |
| 页面与视觉 | 最终同一EXE遍历22路由，pageErrors=[]；1440×900和1280×800截图。原9份CSS不变，保留Workbuddy组件/布局；修复工作台长ID溢出。只是基础页面及本轮关键交互验证，未重做26状态逐像素视觉验收，也未宣称所有Mock按钮有效 |
| 安全/数据保护 | [只读核验](../../../desktop/evidence/d1_5/integrity.json)：正式三库哈希相同；7候选全部行及sales状态不变；原历史记录保留；5个隔离SQLite integrity/FK检查通过；模板74文件、26截图、9CSS不变；token不在EXE/dist，无SQLite打包；真实Provider请求0 |
| 覆盖门禁 | 通过唯一features.json人工映射、实时AST/API/源码/需求扫描生成矩阵；17项门禁反例测试及本机检查结果见 [check-result.json](../../coverage/check-result.json)。门禁通过只证明记录与审查一致，不等于全业务完成 |

故障记录原样保留：首次队列导航问题后修复；设置页巡检选择器和最终导出前需关闭详情的测试脚本问题后修正。对已经提交的关系写入没有盲重跑：尾部复验显式校验同SHA并引用主流程证据，不覆盖历史失败文件。最终复开问题有独立原生断言。前一构建证据另存 before-final-navigation-polish/previous-build 文件，不借用其SHA冒充最终EXE。

[截图目录](../../../desktop/evidence/d1_5/screenshots) 包括 review-queue、relationship-audit、source-diagnostics、planning-preview、workbench-real、desktop-1280。原生测试里的地点、证据URL `example.invalid`、短期许可、离线Worker运行均明确为fixture；只有7条ACRA候选来自历史副本。测试身份和fixture不构成正式企业身份、地点判断、来源准入或Sales批准。

## 开发版本与停止状态

已保留本机开发EXE：`desktop/artifacts/windows/verdantrock-desktop-d15.exe`。在项目根目录运行：

```powershell
./desktop/scripts/launch-d13.ps1 -Experience -Role admin
```

每次创建新隔离副本、独立API/离线Worker与明确开发身份；默认researcher保持原RBAC。普通Experience启动**不会**注入D1.5合成地点/许可；原生验收显式使用 `--experience-fixtures`，故普通开发环境没有该地点样本时应正常显示无关系或阻断。演示登录不提供API身份。窗口关闭不停止共享后台；只用启动器打印的精确StopDirectory停止所属环境。Vite热更新/独立后端/本机debug构建沿用desktop/README既有流程。

本次验收拥有的API/Worker及测试窗口已经停止，未停止共享后台。保留C1/C2/C3原有未提交成果及历史验收，未执行reset/clean/stash丢弃/历史改写，未自动提交或推送。未实施安装器、签名、自动更新、macOS、部署、生产授权或真实外部采集。当前停止等待负责人审阅。
