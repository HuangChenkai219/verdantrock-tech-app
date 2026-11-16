# D5 全球线索采集功能整合：统一实施与验收

日期：2026-10-20。结论：**Windows 隔离开发版有限通过**。来源只读诊断、规划参数和已有配置/任务入口完成本轮整合；没有授予生产身份、来源许可或 Sales 资格。完整来源执行、统一质量档案及补全字段写入仍有缺口。

## 实现与实际入口

| 范围 | 本轮结果 | 权威接口与边界 |
|---|---|---|
| 四类来源 | 来源页默认展示 ACRA、OSM、Overture、Google Places 的真实配置、实现能力、运行路由能力、配置地区、存储策略、配置指纹及阻断原因 | 复用 `GET /v1/experience/providers`。配置地区不代表实测覆盖；当前来源版本、到期时间、健康及官方剩余额度未知时不填零 |
| 来源历史 | 来源卡→诊断→采集运行记录、历史使用账本，支持有界分页 | 新增固定 GET `/v1/experience/source-runs`、`source-usage`；分别要求 `tasks_read`、`budget`，均检查国家范围。只读固定表、固定 Provider；无国家归属记录不输出，账本损坏/缺失明确阻断 |
| 权限与费用 | 来源卡→授权与审批；任务详情→执行授权 | 沿用已有审批、发布及 Worker 授权接口；修正原生桥 `m2_fixture_<UUID>` 参数。历史费用为尝试费用估计，不是正式发票/剩余额度，不与 Worker 镜像账本相加 |
| 采集规划 | 来源页或任务页→规划与依赖检查 | 复用既有预览 API，展示服务端允许的用途及请求数、记录数、字节数、费用上限；草稿引用按国家过滤，国家/身份切换清除旧结果。保存、预览均不启动采集 |
| 配置入口 | 来源卡→对应 Provider 配置草稿；七类配置 URL 定位 | 复用 M3.1 读取、保存、并发和回执；没有第二套配置存储。地区、行业来自真实已配置目录，不补演示地区 |
| Worker | 新建暂停离线计划、计划/执行分页、按计划历史、日志游标、执行授权详情 | 复用既有契约。新建计划由真实首个授权国家及可信地区初始化，固定 `offline_fixture`、零联网请求/费用；已有动作仍由后台门禁决定 |
| 质量与补全 | 线索详情→质量与补全，结构化展示已有分类、去重理由、补全运行和可显示字段证据状态 | 复用 `GET /v1/experience/quality/{id}`；先按 HTTP 字段目的、国家及独立企业许可收窄，再投影已有结果。不返回原始补全内容、合同、受限联系字段，不执行分类/补全 |
| 人工复核 | 质量页跳转既有登记/关系复核；登记、关系、关联地点历史增加分页 | 复用既有写入状态机、幂等、版本和未知回执处理；无登记候选 ID 的地点禁用不适用入口。身份变化卸载旧详情/审计弹窗 |
| Mock | 原模板来源页面保留于显式“原模板 · Mock 演示”页签 | 真实页不会在失败后回退示例卡片；连接测试、联网补全和未有安全契约的字段复核保持关闭 |

来源配置适用范围与运行路由分别读取既有权威：例如 SG 的 OSM 离线路由可以存在，但 legacy 来源仅配置 MY，仍以 source_scope_not_enabled 阻断，不把两者合并成一个启用状态。

Rust 仅增加固定枚举与 GET 路径、封闭 Provider、国家及分页参数，没有新增通用 HTTP、Shell、文件系统权限或放宽 CSP。

## Windows 实际证据

测试工作区：`26109238-f907-4373-8dab-2edb84b01721`，本轮新建，未恢复或修改旧业务工作区。隔离管理员和 researcher 均通过原宿主工作区管理器取得合法开发会话，Renderer 未选择角色或提供凭证。模板登录仅为演示门页。

开发 EXE：`artifacts/windows/verdantrock-desktop-d5.exe`。

SHA-256：`dfd80e6ac0e3b7625612c7ea7b8486a1aa17796ff97f8a75ed4ea63e275304f5`。

原生验收使用实际 EXE/WebView2、真实 React 点击及固定 Rust IPC，连接真实 localhost Python API，无 HTTP Mock。结果见 [e2e.json](../../../desktop/evidence/d5/e2e.json)：**17 项检查通过，22 个页面完成基本打开检查，未出现 pageerror**。其中包括：

- 四来源真实卡片、ACRA 可归属运行记录、账本未知状态；通过原生桥读取 OSM 可归属旧费用记录。没有把 Overture/Google 无可归属记录解释为全局零使用。
- 规划请求/记录/字节/费用参数实际进入预览，`worker_started=false`、`published=false`，计划数量未变；切换 MY 后旧预览消失，缺少可信范围时关闭预览。
- Provider 配置深链；编辑新副本既有 SG 草稿、持久化回读且 `effective=false`；新离线计划真实保存、保持暂停。
- 已有执行授权详情；读取 7 条历史 ACRA 候选；质量指标因缺少独立企业使用权保持真实 `null/blocked`。
- 登记候选 defer 实际写入新隔离库、审计历史回读；Review 导出生成回归。
- US 越界请求被服务端 403 拒绝；任意 URL Provider 被原生层拒绝；researcher 费用查询真实 403；断连后显示错误及空状态，无 Mock 回退。

最终收尾复用 `e2e-attempt3.json` 中同 SHA EXE 的主要闭环及 22 页证据，仅重测权限/断连，没有重放已成功写入。三份失败记录原样保留：首次同路由 Drawer 未关闭；第二次新增已有 SG 被正确 `duplicate_identity` 409 拒绝；第三次测试把表格空状态单元格误计为业务行。均未放宽后台或覆盖历史证据。

收尾元数据定向补验见 `evidence/d5/metadata-e2e.json`：同 SHA EXE 的 2 项只读检查通过，确认上述运行路由/来源范围分离且 execution_ready=false；没有重放业务写入。对应单项 pytest 先复现失败再修复，最终 1 passed（`metadata-tests.txt`），其余未受影响的 14 项证据保留。

截图见 `evidence/d5/screenshots/`。本次主要实测窗口为恢复后的约 1024×700；不宣称本轮重做 1440×900、26 张截图逐像素或所有按钮/分页分支验收。

## 针对性验证

| 检查 | 实际结果 | 范围 |
|---|---|---|
| D5 来源/质量及 D1.5 回归 pytest | 14 passed | 国家、角色、字段目的/独立许可、净化、缺失/损坏表、只读 hash、已存正向合成样本；测试禁止 Provider HTTP。见 `evidence/d5/backend-tests.txt` |
| D5 及受影响 TS 业务流程测试 | 32 passed | schema 布尔/nullable/边界、规划上下文、来源响应绑定、复核/导出/控制的去重及未知回执规则 |
| Rust 测试 | 30 passed | 固定路径、枚举、注入/范围拒绝、授权前缀、既有文件/未知结果保护 |
| TypeScript / Vite / Tauri | build 成功 | debug、`--no-bundle`；只有增量缓存硬链接失败后的复制警告，未制作安装器 |
| 功能覆盖 | 以生成的 `docs/coverage/check-result.json` 为准 | 逐项复核新增/迁移控件、固定 API 与源码，再 Render 和无参数检查；静态门禁不代表全部业务完成 |

质量、分类、去重和补全的有许可正向数据目前只有明确合成的后端测试证据；**没有**将其写成历史 7 条 ACRA 的真实结果或原生正向验收。新增多页按钮、关系历史及日志游标已接线，但小样本不构成全部跨页分支原生验证。未受影响的旧流程保留历史证据，不冒充本轮重测。

## 安全与数据完整性

[integrity.json](../../../desktop/evidence/d5/integrity.json) 与预先保存的 `before.json` 对照确认：

- 正式三库 SHA-256 不变；原 Workbuddy 74 文件、26 张基准截图、桌面 9 个既有 CSS 不变。
- **151 个既有隔离数据库逐文件 hash 不变**；新工作区与正式三库的 SQLite integrity/foreign-key 检查通过。
- 新副本 7 条原始 ACRA 候选与正式库逐行相同；已有 `acra_calls` 10 条、`acra_runs` 6 条、`provider_runs` 18 条、`provider_usage` 24 条与正式副本一致，无本轮新增采集请求/运行账本。
- 新工作区 CRM/研发对象仍为空；原客户、研发资料及历史授权由旧库 hash 不变保护。本轮新增写入仅为新隔离管理/Worker/复核/导出数据。
- 工作区监督器及所属子进程已停止，Worker 保持暂停策略；所属进程回执记录外部 HTTP 请求为 0。没有启动真实 Provider；该结论不是对整台电脑其他程序进行网络抓包。

保留所有已有未提交成果，未 reset/clean/stash、改写 Git 历史或自动提交/推送。生产数据库、身份、授权及正式 Sales 准入未开放。

## 未完成与延期

| 项目 | 当前状态 / 后续条件 |
|---|---|
| DI-053：完整来源诊断与质量 | 官方剩余配额、实时端点健康、全局来源版本/有效期、完整 ProviderQualityProfile、跨源比较仍未知/未接线；需要各权威只读契约及许可，不能用本地限额或历史尝试费用代替 |
| DI-054：补全字段写入复核 | 内部 CLI 已有能力，但没有完整公开幂等、If-Match、可恢复回执及审计事务契约；按钮保持关闭，后续先补安全契约。登记及关系复核继续复用现有 API |
| DI-055：地点国家选择及扩大证据 | 现地图 API 只接受单国家身份；本轮 SG/MY 会话在来源地点列表保持关闭，未绕过国家门禁。多国家明确选择需最小契约扩展；有许可质量正向原生、多页及逐动作测试待合适数据 |
| 旧规划 CLI | 旧 catalog/rules/planner 与现 M3.1 草稿及发布协议不同。继续使用 CONFIG-*、ROUTER-PLAN、Worker 权威入口，不另建并行配置数据库；旧完整操作未接线，保留矩阵缺口 |
| 真实采集/网站提取/Google/Overture试验 | 未获独立授权，禁止执行；已有代码和隔离技术验收均不构成准入 |
| DI-037 / DI-052 / HMR | CRM 原生 CSV 完整保存/取消证据、逐动作跨进程未知回执恢复、完整 HMR 原生验收继续延期；本轮没有借来源查询或 Node 测试关闭这些历史问题 |
| Release | Deferred / Pending Owner Approval；安装器、macOS、签名、自动更新、SSO、生产部署未实施 |

## Windows 开发版启动

仓库根目录执行（无需每次打安装包）：

```powershell
./desktop/scripts/launch-d5.ps1 -Role admin
```

在工作区管理器中选择“D5 只读来源与规划隔离验收”或其他合法工作区再启动。`-Role` 为可信本机隔离开发 fixture 选择，不是员工生产权限；researcher 读取费用被拒绝是预期行为。过期会话由管理器重新合法登录，不延长旧凭证。

热更新开发入口沿用 D4 工作区管理器：

```powershell
./desktop/scripts/launch-d5.ps1 -Dev -Role admin -WorkspaceId 26109238-f907-4373-8dab-2edb84b01721
```

重建本机开发 EXE 使用 `./desktop/scripts/windows.ps1 build`，然后将 debug EXE 复制为独立的 `artifacts/windows/verdantrock-desktop-d5.exe`；不要直接用可能有硬链接的 Cargo EXE 开工作区，也不要放宽宿主校验。构建不代表原生验收。

本阶段完成后停止，未启动下一阶段。
