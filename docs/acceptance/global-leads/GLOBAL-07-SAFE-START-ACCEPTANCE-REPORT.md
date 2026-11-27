# GLOBAL-07-SAFE-START｜DEV_LOCAL 桌面与 Worker 启动解耦

2026-11-24（北京时间）。**验收结论 CONDITIONAL。** 安全启动代码和隔离验证已交付。负责人实际打开固定 DEV_LOCAL 桌面 EXE 的验收为 **NOT RUN**。本轮未启动真实工作区桌面、API 或 Worker。[补充验收背景](GLOBAL-LEADS-ACCELERATION-07_CLOSEOUT_REPORT.md) · [机器核验](evidence/global_07_safe_start/GLOBAL-07-SAFE-START-VERIFICATION.json)

## 启动和执行边界

普通启动器会准备合成授权并交给工作区管理器启动或复用 API 和 Worker。原 API 的只读标志不改变 supervisor 子进程列表，也不能保证启动装配不写库。新增 `--safe-start` 在普通启动逻辑之前独立分流，委托本机 API，只装配原 Owner 的只读验证。日常双击入口及原参数行为保持原样。配置、固定桌面 EXE 和前端未改。

[安全 API](../../../scripts/dev_safe_start.py)在回环地址上提供现有桌面握手所需的 `/v1/health`、`/v1/session`、`/v1/me`、`/v1/owner/desktop-status`。健康响应和启动终端显示 `SAFE_START / WORKER_DISABLED`，Scheduler 状态为关闭。业务模块端点不开放，HTTP 写方法返回 403。未装配 WorkerService、Scheduler、Provider 或业务库，因此不会进入 Claim、Dispatch、Resume、Retry 或对账。固定 EXE 的界面功能和启动中的 WebView2 行为待原生验收。

[启动器](../../../scripts/windows_dev.py)要求已有登记工作区及原固定 EXE 摘要，复用原连接文件和未到期会话。通过[原 Owner 校验](../../../scripts/dev_local_owner.py)核对 Windows 用户与原 admin UUID 后才启动 API。Management 使用 [SQLite 只读连接](../../../src/verdantrock_leads/management/service.py)，若存在日志边车、不匹配或会话无法复用则停止。安全模式不会登记、续签或刷新授权。

启动过程持有原 `windows-dev-launch.lock`、工作区 `d4-start.lock` 和 `d4-run.lock`，拒绝同时存在的窗口、后台或监听端口。只允许运行锁文件初始化，以及桌面 WebView2 写入独立 `data/test_tmp/dev-local-safe-webview-<workspace-id>` 缓存目录。既有连接文件、注册、会话、运行日志和业务数据库无启动写入。关闭安全桌面时结束其回环 API。API-only 可用 Ctrl+C 结束。

## 测试与真实工作区核验

隔离回归覆盖已有会话和身份绑定、缺失或过期会话拒绝、HTTP 写入拒绝、实际回环握手、阻止 Worker 装配、原 supervisor 锁互斥、桌面参数和关窗生命周期。隔离测试中的 Worker 与业务库摘要比较以及现有 Worker 生命周期套件单独记录。真实 DEV_LOCAL 的 Owner UUID `31d5cc98-770e-4e9d-ae15-114c393627d8`、会话和原数据库前后只读核验。两条旧 queued Run `3cb88d32-43a2-5880-9c41-fea39cb014f8`、`a20bb46d-cc28-5466-b780-fd8debd0706d`，待对账 `645191f9-c345-517f-85f1-a1e389b9691f`（`unsafe_resume`、`external_pending=1`）及 Usage ID 1 `fixture_request / offline_simulation / reserved` 保留原状态。Git HEAD 和暂存区保持原样。[JUnit](evidence/global_07_safe_start/regression.xml)

历史报告确认该待对账记录起源于 D25 合成演练。原库缺 Provider 调用镜像和可验证的交接证据，现有常规 Provider 对账路径没有可用的对应调用记录。本轮无法证明存在可安全关闭该条历史状态的原生操作。后续如另行批准，应以原 Run、Usage、回执和可验证的合成执行链作为证据，先在副本验证，保留原始状态和账本信息。本轮未改动任何记录。[原预留审阅](../d-series/d26/D26.4_LEGACY_USAGE_RECONCILIATION.md)

## 负责人 GUI 验收

从项目根目录在 PowerShell 运行下列命令。等终端显示 `SAFE_START / WORKER_DISABLED`，核对桌面是否直接打开工作台且未提示登记。关闭窗口后确认启动命令退出。若提示后台占用、会话过期或连接不符，应停止在该提示处。

```powershell
.\desktop\scripts\launch-windows-dev.cmd safe-start
```

只验证回环 API 时，可改用下列命令，结束后按 Ctrl+C。

```powershell
.\.venv\Scripts\python.exe -I -X utf8 scripts\windows_dev.py --safe-start --prepare-only
```
