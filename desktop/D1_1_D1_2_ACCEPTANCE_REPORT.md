# D1.1 / D1.2 实施与验收报告

日期：2026-10-17（Asia/Singapore）。范围以本次用户明确批准、Architecture Baseline v1.0、六项Accepted ADR、M4-Lite契约与六份桌面方案为准。

结论：**D1.1源码基准确认通过；D1.2 Windows隔离演示外壳已实现并完成本机运行验收。视觉工程比对完成，平台像素差异及必要演示文案等待用户最终接受；不宣称26图逐像素相同、生产就绪或macOS通过。** 本阶段止于D1.2。

## 实际交付

- `artifacts/windows/verdantrock-desktop-d1.exe`：可直接打开的未签名Windows x64开发EXE，前端资源嵌入，无需运行Vite或Python；实际WebView2 UA为Edge 155。最终SHA256见 `evidence/delivery.json`。
- `src/`：复制原模板62源文件，五主导航及22内容路由完整保留；未改任何原CSS，不引入整套UI库。新增`src/desktop`薄隔离层。
- `src-tauri/`：Tauri2宿主、原生窗口装饰、默认内容1440×900、最小1024×700，窗口位置/大小/最大化恢复；原生导航限制与启动诊断。
- `evidence/baseline`：原26截图和清单；`evidence/actual/native`、`evidence/diffs/native`：实际原生截图与无掩码差异；`VISUAL_CHECKS.md`及五张联系图逐页记录。
- `D1_3_READINESS.md`、项目延期登记册追加本阶段事实；没有实施D1.3。

## D1.1 基准核验

原目录只读：`D:\Thoma\Workbuddy files\绿磐科技软件外壳\wecom-style-template`。复制src、HTML、package/lock、TS/Vite配置至本项目独立`desktop/`。副本先按原锁文件重建，生成JS与CSS分别为：

| 资产 | SHA256 | 对旧dist |
|---|---|---|
| index-DoZu3ZIo.js | d8123b27a9143c7412e2a3974272489e0789ff31e45ee073db534bce9d768768 | 完全一致 |
| index-hHXK0XId.css | 927711f3f7eb8f0dd944ea3b732bb44317d5bd8c2e2707c983a6127f6b4fb4bf | 完全一致 |

74个原模板项目文件（含dist/config/62源码）前后SHA256不变；26张基准图指纹不变。node_modules未纳入指纹范围，所有安装/构建命令均在独立副本执行。证据：`evidence/source-integrity.json`、`integrity-final.json`。

## 最小适配与安全

BrowserRouter改为HashRouter以兼容嵌入资源/重载；各模块原Routes、组件、表格、Drawer、Modal、Tabs及主题不重写。源码变更集中于入口、Toast、演示登录、偏好及四个设置页的真实语义说明。

所有页面显示Mock标识，宿主标题明确未连接后台；原账号/口令画面仅作演示，口令不保存、不发送，旧`app-session`不能自动进入新演示空间。演示状态用sessionStorage，不是Bearer或员工身份；偏好使用D1专属localStorage命名空间，没有伪称按员工隔离。

成功Toast及含肯定业务回执的info/warning统一显示“未提交后台、未执行真实业务”；原页面临时状态仍可体验，刷新不产生业务持久化。设置页“下一轮生效”“所有修改已保存”等误导文字已修正。外观偏好确实在本机保存。

capability仅匹配main、本地页面，`permissions=[]`；无shell/fs/http/opener/sql/updater或业务IPC命令，无远程URL授权。窗口状态插件仅Rust侧自动使用，未向前端授予插件命令。CSP限本地脚本/样式/字体/图片，连接仅Tauri IPC；开发HMR仅127.0.0.1:1420。保留原内联样式所需`style-src unsafe-inline`，未开放script unsafe-eval/远程脚本。原生只接受本地应用URL（debug另限开发端口）并拒绝新窗口；Mock网站/地图点击不外发。

dist仅HTML/JS/CSS三文件，bundle resources为空，无Python、正式库、.env、Provider密钥、企业微信Secret或开发Bearer。正常EXE不启用验证脚本的随机CDP端口。没有改生产认证、CORS、M1–M3后端或Worker。

启动反馈：静态入口`D1_UI_NOT_READY`、React边界`D1_RENDER_FAILED`、宿主失败原生消息框和临时目录`verdantrock-d1-startup.log`。正常启动已验；未破坏WebView2安装来强制触发宿主初始化失败，因此该异常分支不声称实机通过。

## 实际验证

| 项目 | 本轮结果及证据 |
|---|---|
| 单元测试 | 4/4；业务成功/矛盾回执先观察失败再修正通过，外链/错误反馈覆盖；unit-tests.log |
| TypeScript + Vite构建 | 通过；528KB左右单chunk告警保留，无更换视觉栈；windows-build.log |
| Windows编译 | Tauri2 + MSVC/Rust隔离工具链通过，生成并实际启动EXE；非仅编译验收 |
| 原模板重建浏览器 | 22路由+登录/Modal/Drawer/深色=26状态，0脚本错误；baseline-verification.json |
| 最终浏览器及原生WebView2 | 各22路由/26状态，五主导航均在，0脚本错误；web/native-verification.json |
| 代表性交互 | 演示进入、无密码持久化、旧演示状态隔离、任务Modal取消、Drawer及Esc、原主题按钮切换、诚实Toast、外链阻断均通过 |
| 原生越权拒绝 | fetch外网、fs读取、shell执行全部blocked；native-verification.json |
| 内容区尺寸 | 1440×900默认截图，1280×800、1920×1080、1024×700布局通过；这是CDP内容区模拟，另有OS窗口验证 |
| OS窗口 | 实际最大化、最小化恢复、系统菜单缩放至1024×700最小内容区；关闭重开恢复同一尺寸。截图外框1026×730，200%系统缩放下插件状态为2048×1400物理内容像素；window-runtime.json及runtime截图 |
| 原成果保护 | 原模板74文件与26基准图不变；既存项目484文件核验，仅本次授权追加延期登记册；三正式库哈希不变；integrity-final.json |

没有运行无改动的整个Python测试集；不将M4-Lite历史205项重算为本轮测试。没有穷举模板全部按钮、Tabs、拖动及表单校验组合，不能把页面存在或代表性交互通过写成全业务端到端完成。

## 视觉结论与审查

26状态实际并排比对，结构、品牌、菜单宽度、卡片/表格/弹层布局与原基准保留。原CSS逐文件不变；原样重建字节一致。Windows WebView2与原截图的系统控件、文字抗锯齿、滚动/动效有原始像素差异；演示标识和安全文案为本次明确要求带来的可见差异。全部actual/diff保留，不更新旧图、不用大mask或放宽阈值宣称一致。原文件库的右侧列/横滚问题保留，未擅自重排。

独立代码审查无Critical，三项Important已修复：矛盾info/warning、设置页误导固定文案、固定CDP端口可能误测旧EXE。最终验证用随机端口、独立WebView2资料目录、PID/EXE SHA256和Tauri origin核对。另将Mock标识移离主题按钮，避免覆盖原交互。

## 限制与延期

- npm审计修复Vite/esbuild高危/中危开发工具链问题，独立副本Vite5.4.21→6.4.3；保留React18/Router6。仍有2项Router相关moderate告警，在无SSR/不可信输入及原生本地导航隔离下登记DI-014，生产分发前需有界修补复验。
- 非敏感外观JSON范围净化、原Modal焦点圈定、原文件库横滚等见DI-013/015；未借机重设计。
- 无签名安装器、自动更新、干净无WebView2机器验证；macOS构建/运行/签名均not_tested，见DI-012/016。
- 登录、CRM、研发、文件服务、泛微、地图和采集均为Mock/未接入；本次未连接可选只读API，正式SSO及生产业务继续关闭。

后续仅按`D1_3_READINESS.md`另行安排；本次不推送、不部署、不自动进入D1.3。

技术实现参考Tauri官方[能力配置](https://v2.tauri.app/security/capabilities/)、[CSP](https://v2.tauri.app/security/csp/)与[窗口状态插件](https://v2.tauri.app/plugin/window-state/)，实际版本以Cargo.lock及npm锁文件为准。项目内工具链不随EXE交付，也不写入系统PATH。根.gitignore仅追加`.desktop-tools/`忽略项。
