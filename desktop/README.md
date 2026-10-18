# 绿磐科技 D1 桌面开发版

## 当前版本：D1.4-B 隔离合规导出（2026-10-18）

Review申请、本人历史/审计、操作回执、原生用户主动保存及取消已通过Windows隔离验收。项目根目录执行：

```powershell
./desktop/scripts/launch-d13.ps1 -ExportWrites
```

入口创建新的隔离API/Worker/管理库，打开 `artifacts/windows/verdantrock-desktop-d14b.exe`；显式B模式同时保留A人工复核。默认researcher只可Review；`-Role sales`仅切换新隔离身份，7候选仍被真实Sales资格门禁拒绝。Mock登录仅演示，不是API身份。关闭桌面不停止共享后台，使用启动输出的精确 `-StopDirectory` 命令只停止本轮进程。

源码热更新沿用下文流程，prepare显式加 `--review-writes --export-writes`。配置及短时token不进入React或EXE；开发会话到期新建环境，不改旧授权。结果不确定时只查询原key回执，不清除pending/换key重发。保存仅新建用户所选本地CSV，不覆盖已有文件，断电/进程崩溃后的本地结果需人工核验。

见 [实施](D1_4B_IMPLEMENTATION.md)、[Windows验收](D1_4B_ACCEPTANCE.md)、[API覆盖](D1_4B_API_COVERAGE.md)、[后续准备（未启动）](D1_4C_READINESS.md)。功能目录与本机覆盖门禁已同步；生产身份/真实采集/销售准入仍未开放，Release仍Deferred / Pending Owner Approval。下方A/D1.3为各自历史范围。

## 当前版本：D1.4-A 隔离人工复核（2026-10-18）

已在真实Windows Tauri程序验收人工复核、撤销、审计与异常结果查询。项目根目录启动（创建全新隔离副本，默认researcher）：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File desktop/scripts/launch-d13.ps1 -ReviewWrites
```

复用D1.3启动器，交付EXE为 `artifacts/windows/verdantrock-desktop-d14a.exe`。Mock口令仅进入演示UI，API身份来自隔离宿主配置。关闭窗口不停止共享后台，使用输出的精确StopDirectory命令清理所属环境。`-ReviewWrites`只启用登记复核industry/production/factory；不启用销售、导出、计划调度或真实Provider。

需要源码热更新时，下面长期开发步骤的prepare命令显式加 `--review-writes`，再用该目录配置启动 `windows.ps1 dev`。未加开关仍保持D1.3只读，直接打开EXE且无可信配置会显示未连接。已经pending的未知操作只能查询结果，不可换key或清除标记重发。

见 [实施](D1_4A_IMPLEMENTATION.md)、[验收/证据](D1_4A_ACCEPTANCE.md)、[API与未接线范围](D1_4A_API_COVERAGE.md)、[后续准备](D1_4B_READINESS.md)。以下D1.3及D1.1/D1.2段落保留各自历史范围；D1.5 Release仍Deferred / Pending Owner Approval。

## Windows 长期开发约定

2026-10-18负责人决定：当前以这台Windows电脑持续开发/运行，D1.3隔离只读已验收，下一阶段D1.4，再逐步完善线索与其他模块。**D1.5正式打包和跨平台发行：Deferred / Pending Owner Approval**，移至Release、未取消；正式安装器/macOS实机/签名公证/更新/员工分发/最终发行兼容性不阻挡业务开发，恢复须负责人明确批准。本次只更新文档，未重新执行热更新、构建或端到端验收。

以下命令均从项目根目录执行。复用当前 `.venv`、desktop/node_modules及项目本地工具链；缺依赖时才在desktop中运行 `npm.cmd ci`，不覆盖正式数据。日常开发无需安装包。

1. 在终端A创建本轮隔离副本，记下输出目录（开发身份有有效期，到期新建环境，不修改旧授权）：

   ```powershell
   $d13DevDirectory = (.\.venv\Scripts\python.exe -B scripts/d1_3_desktop.py prepare | ConvertFrom-Json).directory
   $d13DevDirectory
   .\.venv\Scripts\python.exe -B scripts/d1_3_desktop.py serve --directory $d13DevDirectory
   ```

   `serve` 独立运行受控API/Worker，仅管理自己创建的开发子进程；日志在输出目录api.log/worker.log，适合独立调试Python。它保持D1.3 GET-only、fixture Worker和禁止真实联网边界；D1.4写入不得通过临时绕过中间件来启用。

2. 在终端B将下面占位符换成终端A的真实目录，启动Tauri/Vite开发模式。宿主继承可信配置，React/Vite负责前端热更新：

   ```powershell
   $env:VERDANTROCK_D13_CONFIG = Join-Path '<终端A输出的隔离目录>' 'desktop-connection.json'
   .\desktop\scripts\windows.ps1 dev
   ```

   配置/token不复制进源码、前端环境变量或包。退出开发窗口不停止后台；停止所属API/Worker在另一个终端执行：

   ```powershell
   .\.venv\Scripts\python.exe -B scripts/d1_3_desktop.py stop --directory '<终端A输出的隔离目录>'
   ```

3. 按改动执行必要检查和开发构建，无需每次全部重跑：

   ```powershell
   .\desktop\scripts\windows.ps1 test
   .\desktop\scripts\windows.ps1 rust-test
   npm.cmd --prefix desktop run build
   .\desktop\scripts\windows.ps1 build
   ```

   最后一条只构建 `--debug --no-bundle` 本机开发EXE，不生成正式安装器。已构建的最新版本可在配置环境变量的同一终端运行 ` .\desktop\scripts\windows.ps1 run`。原有 `launch-d13.ps1` 启动的是已冻结验收交付EXE，不会自动替换为最新源码构建。

Python按实际修改执行相关离线pytest，使用新的basetemp目录；不要对正式数据库跑演示。原生端到端脚本 `desktop/scripts/verify-d13.mjs` 仍依赖项目隔离环境清单、独立故障夹具和测试用Playwright路径，不能当无前置的一键生产健康检查，也不能用Mock替代实机证据。后续维护流程应复用这些断言，并为每轮保留独立证据；本次没有扩大为测试脚本重构。

模块沿用desktop/src的页面/共享组件/API Client/薄ViewModel，以及Python模块化服务/公开API；不从页面直读SQLite或另建权限/预算逻辑。共享契约先稳定，模块独立开发后逐步集成。Workbuddy导航、组件和设计系统继续复用，UI优化保留基线与差异证据。路径使用Path/平台API、用户数据与安装目录分离，只停止所属进程；macOS路径、WebView/权限及依赖继续记录未验证。

## 当前版本：D1.3 隔离API只读集成（2026-10-18）

在项目现有Python环境、Node与WebView2可用的本机，从项目根目录运行：

```powershell
.\desktop\scripts\launch-d13.ps1
```

该入口自动创建全新隔离数据副本，启动其拥有的localhost API和独立Worker，再打开 `artifacts/windows/verdantrock-desktop-d13.exe`。默认短时researcher只读接线；预算403为真实权限拒绝。需要查看隔离预算可显式用 `-Role admin`，该身份只属于新合成环境，不能当企业管理员。口令画面仅演示进入，不能决定API身份。

桌面关闭不停止共享后台。入口会打印本轮隔离目录和精确停止命令；`-StopDirectory <打印的目录>`只停止该环境拥有的子进程，不按端口杀未知进程。直接打开EXE而未提供可信运行配置时显示未连接，不自动连接正式服务或回退Mock。

真实接线是线索数据库、采集任务、运行日志的只读部分；其他页面和业务写操作仍Mock/未接入。详细范围见 `D1_3_API_COVERAGE.md`，验收见 `D1_3_ACCEPTANCE.md`。Python环境与开发身份不嵌入EXE。

---

以下为D1.1/D1.2交付记录，旧EXE保留。

范围：D1.1/D1.2，Tauri 2 + 原 Workbuddy React 18/TypeScript。全部五主导航、22业务页面保留。所有业务是隔离 Mock，未连接 Python、Worker、正式身份或数据库。

Windows 本机直接双击 `artifacts/windows/verdantrock-desktop-d1.exe`。需要已安装 WebView2；本机已实测。没有安装器、签名、更新或正式发布声明。输入演示昵称与任意演示口令进入；不要输入真实凭据。

从本目录执行（PowerShell）：

```powershell
npm.cmd ci
npm.cmd test
.\scripts\windows.ps1 build
.\scripts\windows.ps1 run
```

本机会自动复用项目 `.desktop-tools` 中的隔离 Rust/MSVC；其他机器需按 Tauri 官方要求安装 MSVC Rust、C++ Build Tools 和 WebView2。`npm.cmd run desktop:dev` 启动127.0.0.1:1420开发服务器；正常打开EXE不需要Vite服务器。macOS可在具备Xcode/Rust的实机运行 `npm run tauri -- build --no-bundle`，当前未实测。

诊断：React渲染失败显示 `D1_RENDER_FAILED`；静态入口未载入显示 `D1_UI_NOT_READY`；宿主启动错误显示消息框并写入系统临时目录 `verdantrock-d1-startup.log`。偏好仅保存在本机D1命名空间，窗口状态由官方插件保存；不储存密码、Bearer或业务数据。

验收与限制见 `D1_1_D1_2_ACCEPTANCE_REPORT.md`、`VISUAL_CHECKS.md` 与 `D1_3_READINESS.md`。

截图回归使用 Codex 已有 Playwright/pngjs（测试工具不随包）：设置环境变量 `CODEX_NODE_MODULES` 指向这些包所在的 node_modules，执行 `node scripts/verify.mjs native`。验证使用随机回环调试端口及独立WebView2资料目录；普通启动不启用这些参数。
