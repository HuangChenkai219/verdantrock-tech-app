# Workbuddy 页面与交互清单

> 本文是2026-10-17只读模板基准。当前桌面与原模板逐控件对照见 [CONTROL_MATRIX.csv](../../../coverage/CONTROL_MATRIX.csv)，业务状态见 [统一功能矩阵](../generated/FEATURE_MATRIX.md)。原模板本身仍未连接Python，不因桌面后续接线而改写此历史事实。

2026-10-17；源码路径均相对 `D:\Thoma\Workbuddy files\绿磐科技软件外壳\wecom-style-template\src`。下列22个内容路由均在现有dist打开并留有截图。**所有业务页均未接 Python API**；“本地有效”指浏览器导航/过滤/状态或视觉操作，不表示服务器持久化。

## 页面与操作

| 路由 / 页面文件 | 已有页面/交互 | 演示、占位或缺失行为 |
|---|---|---|
| /workbench / WorkbenchPage | 品牌区、三业务卡、四指标、待办/动态跳转 | 指标/异常/动态为常量；无聚合API或真实刷新 |
| /leads/overview / OverviewPage | 统计卡、国家表、最近活动；刷新调用location.reload | Mock统计，“每10分钟刷新”未由真实采集实现 |
| /leads/tasks / TasksPage | 搜索/国家/状态、分页多选、内存启停；详情Drawer配置/历史/进度/异常；三步新任务Modal | 创建/保存/立即运行多为Toast；无排队；进度及时间为Mock；建议切源不能自动执行 |
| /leads/database / DatabasePage | 多筛选、列显示、表格排序/多选、详情Tabs；内存复核；详情来源/地图入口布局 | 导出/同步为Toast；去重条件是名称含Concrete演示逻辑；名称/电话等来自Mock，不能当可用真实字段 |
| /leads/config / ConfigPage | 配置分类Tabs、筛选、启停/批量、新增与删除确认Modal、内存列表 | 编辑/批改提示，新增未持久化；配置enabled不等同来源授权 |
| /leads/sources / SourcesPage | 来源卡、状态/配额、配置/连接测试按钮 | 测试仅Toast，未发真实连通请求；未核实来源不可据卡片启用 |
| /leads/logs / LogsPage | 等级/范围筛选、日志表、批次详情Drawer | 导出/原始数据下载/重新排队仅Toast；未经许可不得暴露原始响应 |
| /customers/overview / CustOverviewPage | 客户KPI、分布/最近跟进展示及模块跳转 | 全部Mock，不能用候选数替代客户数 |
| /customers/database / CustDatabasePage | 搜索筛选/选列/多选；详情基本资料、联系人、需求、跟进、商机、位置；新增Drawer和导出Modal | 新增仅校验/提示未写库；编辑、负责人分配、联系人、同步多为提示；Google地址外链有实际window.open，未点击 |
| /customers/follow / CustFollowPage | 跟进筛选、列表/相关视图、新增Drawer与校验 | 保存/附件/详情提示，未持久化跟进 |
| /customers/opps / CustOppsPage | 商机列表/看板、筛选、阶段更新本地state、新增及详情Drawer、确认Modal | 创建/拖动阶段只演示；无商机API、失败原因正式流程 |
| /customers/analysis / CustAnalysisPage | Mock分组统计与范围切换UI | 时间切换不改变数据，自定义日期提示 |
| /material/overview / MatOverviewPage | KPI、项目进度、待办与动态跳转、420ms加载态 | 指标由Mock推导；不是实时研发数据 |
| /material/products / MatProductsPage | 产品/项目选择及工作区、Tabs、阶段分布、相关记录链接、暂停Modal | 产品编辑/版本/新项目/推进/评论等待接；不能以线索服务冒充研发主数据 |
| /material/experiments / MatExperimentsPage | 多条件筛选、表格/选择、试验详情和新增面板/表单、模板结构 | 保存仅演示；PDF/批导出/编辑、计算、单位换算、判定未实现 |
| /material/files / MatFilesPage | 三栏目录树可展开/拖宽；列表/网格/排序/筛选；详情/右键菜单；预览、版本、移动/改名/删除/新目录弹窗 | 文件上传/下载/复制/移动/版本/全文检索非真实文件服务；新文件夹仅内存；破坏操作权限来自固定admin |
| /material/plan / MatPlanPage | 列表、看板、甘特、日历切换；时间尺度/导航/拖动交互；任务详情/新增Drawer与校验 | 新建任务只本地state；依赖计算、排期、提醒、保存未实现；拖动仅提示不作可靠计划 |
| /material/results / MatResultsPage | 筛选、详情/版本Drawer、审核记录/审核Modal；支持ach查询参数定位 | 审核/新增/导出/文件/版本比较和回滚待接；固定admin不能成为权限 |
| /settings/account / AccountPage | 资料编辑、密码表单、退出、会话按钮、员工表/启停state、邀请Modal | 密码/邀请邮件/双重验证/权限编辑/远程下线为演示；正式方案无自建密码登录，不能照此新增账户系统 |
| /settings/notifications / NotificationsPage | 分类开关state/频率选择 | “自动保存”是Toast，未后台持久化或推送 |
| /settings/module/leads / LeadsSettingsPage | 自动采集、时区/频率、额度、并发、重试、同步/保护、数值校验、暂停全部Modal | 保存仅state；自动重试/不限量/额度为Mock，不能迁移为授权；部分全局策略无对应API |
| /settings/appearance / AppearancePage | 浅/深/系统、密度、字号、缩放、减少动效、恢复默认写localStorage | 真正本地偏好有效；并非员工隔离；自动收侧栏等仅预留；不当服务端配置 |

全局登录 `settings/LoginScreen.tsx` 在路由外：账号/密码非空检查、显隐、记住账号、500ms后任意凭据通过；**仅演示**，没有真实认证。`utils/prefs.ts` 的 app-session 字符不能成为 API Bearer。

## 导航、子页面与重定向

主导航由 config/nav.ts 五项驱动。leads/customers 默认 overview，material 默认 overview且三组折叠菜单；settings默认account，含模块设置三级路径 module/leads。模块未知子路由跳overview/account；全局未知路由跳workbench。材料产品/项目、试验、文件、计划、成果详情主要用页内状态/Drawer及部分查询参数，不存在另一个完整详情路由集合。未注册的旧 MaterialPage/PagePlaceholder 应留存，不重复当成用户可见页面。

## 公共组件及行为

- Table：本地三态排序、当前页多选、分页、列宽拖拽最小60px、横向滚动、空态；API接入不能把当前页本地排序当全结果排序。无现成受控服务端sort props，需最小兼容扩展，不重写表格。
- Drawer：默认520px，右侧非遮罩，主列表仍可操作；Esc/关闭按钮。本轮实际验证。
- Modal：默认480px，遮罩点击关闭，取消/确认回调；role=dialog/aria-modal=true。源码未见完整焦点圈定/Esc处理，不认定无障碍全部通过。
- Tabs、Switch、Tag、Toast：本地切换、原生风格；Toast约2600ms消失。保留SVG与tag pulse、0.15–0.2s过渡及reduceMotion。

## 截图与验证边界

26张本地截图见 `data/diagnostics/workbuddy_template_audit/screenshots/`，路由/文件及DOM标题见 manifest.json。默认状态22页；额外登录、创建任务Modal、任务非模态Drawer、深色任务。只检查了上述交互代表样本，未穷举所有拖动、分辨率、校验分支和窗口状态。Windows Chromium预览≠Windows Tauri或macOS WKWebView验收。
