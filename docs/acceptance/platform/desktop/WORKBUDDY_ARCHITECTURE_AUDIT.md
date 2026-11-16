# Workbuddy 模板架构审计

日期：2026-10-17。**正式视觉及交互基准**：`D:\Thoma\Workbuddy files\绿磐科技软件外壳\wecom-style-template`。外层目录只有 `.workbuddy` 与此项目。原工作区只读，不复制覆盖、不安装依赖、不构建、不调整 UI。

本报告与 [M4-Lite](../M4_LITE_ACCEPTANCE_REPORT.md)、[基线](../../../architecture/ARCHITECTURE_BASELINE.md)、六项 Accepted ADR 及 M1/M2/M3 契约一起使用。先完成 M4-Lite，用户确认后 D1；真实 SSO 和来源补齐不阻断隔离桌面开发。

## 1. 实际技术栈

| 项目 | package-lock 的实际版本 / 结构 |
|---|---|
| 页面 | React 18.3.1 + ReactDOM 18.3.1；TypeScript 5.6.3 |
| 路由 | react-router-dom 6.30.6，BrowserRouter、NAV_ITEMS 驱动一级路由，模块内 Routes |
| 构建 | Vite 5.4.21、plugin-react 4.7.0；scripts: dev/build/preview；build=tsc -b && vite build |
| 样式 | 手写全局 CSS/模块前缀；theme.css 变量；不是 Tailwind、Next.js 或组件库工程 |
| 状态 | React useState/useMemo/useEffect；外观和演示会话 localStorage；没有统一 API client |
| 组件 | 自建 Table、Drawer、Modal、Tabs、Switch、Tag、Toast；图标为本地 TSX 内联 SVG |
| 资产 | 源目录62文件；现有 dist HTML+523377字节JS+66106字节CSS；未发现需下载的独立字体/图片资源目录 |
| 扩展 | 五个主导航，22个实际内容路由，另有全局演示登录；非路由占位 MaterialPage/PagePlaceholder 不代表实际研发模块缺失 |

`src/main.tsx` 初始化偏好并加载三组全局 CSS；`App.tsx` 登录分支后启用路由；`layouts/AppLayout.tsx`、Sidebar.tsx 提供总框架；`config/nav.ts` 为主导航注册；`pages/leads/customers/material/settings` 为子模块；`mock` 三份业务数据。

## 2. 可直接复用 / 必须适配

**可复用**：React/TS、导航配置、全部页面结构、CSS tokens、布局、表格渲染/拖宽/多选、卡片、主题、右抽屉、对话框、Tabs、SVG、研发分组折叠/文件树/甘特/日历等已有交互表现。无需另建整套 UI 或换视觉组件库。

**必须适配**：Mock→类型化 API ViewModel；BrowserRouter 的打包深链回退；服务端分页/排序；后端状态/许可/空值；统一请求错误/幂等/修订；会话；文件保存；受限外链；窗口/进程生命周期；真实业务操作只能展示后台回执。

**不得直接移植为真实能力**：localStorage app-session 登录、前端固定 admin、任意密码500ms放行、默认自动重试、Overture“开放数据不限量”、Google等演示额度、名称含 Concrete 的去重筛选、Toast导出/连接成功/E-teams同步。这些不是后端授权或验收结果。

## 3. 设计系统实证

- 墨绿 `#0b5a34`，hover `#0d6b3e`，active `#09492b`，选中浅绿 `#e6f4ec`；深色品牌 `#2ba471`。
- 背景 `#f7f8fa`/白，正文 `#1f2329`，次级 `#4e5969`，三级 `#86909c`，边框 `#e5e6eb`。
- 4/8/16/24/32px 间距，4/6/8/10px 圆角；字体11/12/13/15/18px，系统字体栈 -apple-system/BlinkMacSystemFont/Segoe UI/PingFang SC/Hiragino Sans GB/Microsoft YaHei。
- 主导航76px，二级菜单168px，主图标24px；模块正文16px×24px，页面max-width1600；按钮30px/小26px，Tag22px；Modal默认480px，任务弹窗560px；非模态Drawer默认520px。
- 保留成功/运行/警告/失败颜色和动态图标、轻阴影、深色、密度、字号、90–110% zoom。模板 reduceMotion 可作用 CSS，但 transitions/autoCollapseSidebar 等偏好不应仅凭存在字段就认定全部生效；偏好 key=app-prefs 也**未按员工UUID分区**，注释“跟随个人账户”尚不成立。

## 4. 本轮只读验证

1. 使用已有本地 TypeScript 执行 `tsc --noEmit --incremental false -p .../tsconfig.app.json`，退出0，无构建产物写入。
2. 仅以 localhost 静态服务读取现有 dist，独立浏览器上下文；没有连接 Python 后端。页面的演示登录态仅在该上下文设置，不当作员工认证。
3. 1440×900、DPR1，采集22路由+登录+任务Modal+Drawer+深色，共**26张截图**。实际确认抽屉Esc关闭、非模态行为、创建任务弹窗及主题切换；未声称逐按钮全部点击通过。
4. 浏览器资源记录仅本地 JS/CSS，非回环资源0；未点击企业网站或Google外链。
5. 截图基于**现有 dist**，不是本轮重建，不能从mtime或截图证明其与当前src逐字对应。源码指纹、dist指纹分别保留；D1.1在授权工作副本重建后再对照。

证据在 Git 忽略目录 `data/diagnostics/workbuddy_template_audit/manifest.json` 和 `screenshots/`。这些是本地审计素材，不是企业来源证据。D1 应将批准的视觉基准另行纳入适合版本控制的资源目录，不依赖此机器绝对路径运行。

### 指纹

- 62个src文件，按相对路径排序并逐项串联“路径UTF8+NUL+内容+NUL”：SHA256 `a7c91eb2daa337fed49140b971b8e6432cc1c8a3c86961bd26a44d8d11231836`。
- package-lock：`e24c131d9d40c5dcb7deafccc88094b3fcf66f152c86b68f95bed89da4ba8d6f`。
- theme.css：`913e727ce9e5d69c1ab6e7d4bca34c7b5398207a8ed86bca58582ab2af63fc05`。
- 现有dist JS：`d8123b27a9143c7412e2a3974272489e0789ff31e45ee073db534bce9d768768`；CSS：`927711f3f7eb8f0dd944ea3b732bb44317d5bd8c2e2707c983a6127f6b4fb4bf`。

## 5. 风险与待确认

模板原目录未见独立项目LICENSE；用户指定其为正式基准支持内部复用安排，但不等于所有生成资源/第三方素材的对外分发许可已审清。直接依赖锁文件声明 React/Router/Vite MIT、TypeScript Apache-2.0；D1.5做实际依赖NOTICE与打包审查，本轮不联网安全扫描。

观察到文件库1440宽预览列表内容明显偏右且列可见性不足、密集表格横向滚动；记录为原基线现象，不擅自重新排版。需D1.1确认构建一致性/滚动状态，再由用户决定是否属于应修缺陷。浏览器title“低碳剂业务平台”与界面“绿磐科技”存在文案差异，可单独确认，不自行改品牌。

Tauri2是优先验证方向，当前模板无 src-tauri/Cargo 配置；本轮没有桌面构建或macOS实机证据。继续使用现有React版本，避免借集成升级整套栈。详细映射/还原/生命周期/分期分别见本目录其余五份文档。
