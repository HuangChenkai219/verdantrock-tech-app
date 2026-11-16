# D1.3 隔离集成验收报告

日期：2026-10-18。结论：**Windows 隔离环境的只读端到端闭环通过技术验收**。本结论不包含生产上线、正式员工身份、真实外部采集、写入业务或 macOS 验收；任务止于 D1.3。

## 交付版本与启动

交付：`artifacts/windows/verdantrock-desktop-d13.exe`（14,851,072 bytes）。SHA-256：`f3eb5c4f027bc96f6214a66368c90a7510a8f4dcb7ad05d9864cf577ed498185`。交付文件与执行原生端到端测试的 EXE 哈希一致，记录见 [delivery.json](../../../desktop/evidence/d1_3/delivery.json)。旧 D1.2 EXE 保留。

在项目根目录运行 `powershell.exe -NoProfile -ExecutionPolicy Bypass -File desktop/scripts/launch-d13.ps1`。启动器依赖当前项目 `.venv`，创建新的 `data/test_tmp/d1_3_*` 环境、短时开发身份及受控 API/Worker，再打开 EXE；这不是独立安装器。直接打开 EXE 而未指定可信连接配置时显示未连接。默认 researcher/SG，不通过模板登录取得权限。启动输出提供本环境专用停止命令；关闭窗口不停止共享后台。

交付启动器另行实跑通过：可见 Windows 窗口标题“绿磐科技 · D1.3 隔离 API 只读版”，新隔离 API 为 development/real_network_enabled=false，返回 7 条候选，见 [launcher.json](../../../desktop/evidence/d1_3/launcher.json)。验收后已关闭本轮窗口、通过所属环境停止命令正常清理 API/Worker；故障夹具亦已停止，不留下自动采集任务。

## 实际验收与证据

主证据：[e2e.json](../../../desktop/evidence/d1_3/e2e.json)、[运行日志](../../../desktop/evidence/d1_3/e2e-run.log)。测试启动真实 Windows Tauri EXE，通过其原生 IPC 与实际 localhost Python API 通信；没有以浏览器 Mock 或编译代替。

| 检查 | 实际结果与范围 |
|---|---|
| 连接与契约 | 原生受限桥检查 development、禁止真实联网和三个 v1 契约；健康/会话成功 |
| ACRA 查询 | 从正式库只读备份的隔离副本读出既有 7 条历史候选；未新增销售资格；列表、详情、证据 Tabs 实际操作通过 |
| 来源及字段 | 读取来源版本、许可、署名、field_evidence、blocked_fields；缺失为“—”、阻断为“受限”，未补模拟联系人/地址/网站 |
| 关联及复核 | 原 API 的建议、关系、关联地点、登记历史、复核记录成功返回；空记录保持空，不虚构关系或结论 |
| Worker | 独立 Python Worker 实际运行原业务服务：3 个合成计划/执行分别 completed（checkpoint step=3）、authorization_missing、needs_reconciliation/unsafe_resume |
| 预算 | 默认 researcher 的 403/forbidden 原样展示；独立开发 admin 读取 requests=1、费用=0、synthetic=true 的合成预算预留；该预留未发 HTTP |
| 刷新 | 打开执行 Drawer 后刷新，执行详情与日志服务端 request_id 均更新 |
| 断连/重连 | 真正停止所属 API/Worker，页面移除真实数据并显示断连；重启相同隔离环境后重新读到 7 条；没有回退 Mock |
| 身份/RBAC | 缺失和无效身份 401；readonly 403；跨国家 scope_forbidden；无 execution_id 的日志请求 execution_required；均由后端拒绝 |
| 生产锁定 | 实际 production-mode Python 受保护入口返回 503/production_identity_unconfigured；原生桥前置拒绝为 503/isolation_required，未放开生产认证 |
| 超时/契约不符 | 另设回环传输故障夹具，实际原生调用展示 api_timeout、contract_mismatch；夹具不作为业务读取成功证据 |
| 页面 | 同一 EXE 遍历五主导航、22 条原有页面路由，无 pageErrors；逐页截图保存于 evidence/d1_3/screenshots |
| 凭据 | 原生 E2E 检查 Web Storage 无宿主 token/输入密码；配置仅在被忽略的隔离目录；dist 仅 HTML/JS/CSS |

单元与构建：Node 10/10、Rust 3/3 通过，Windows `tauri build --debug --no-bundle` 成功，分别见 [Node](../../../desktop/evidence/d1_3/unit-tests.log)、[Rust](../../../desktop/evidence/d1_3/rust-tests.log)、[构建](../../../desktop/evidence/d1_3/windows-build.log)。本次没有重跑全部未修改的 Python 历史测试，不能将旧 M4-Lite 数量记成本次结果。

## 安全与完整性

`api_read` 是唯一新增命令能力，16 种闭合 GET 枚举，参数拒绝额外 URL/method/token/headers；固定 127.0.0.1、可信宿主配置、禁止代理/重定向、连接/请求超时、响应长度限制。未增加通用 HTTP 插件、Shell、文件、opener 权限或通配 CORS；前端不能提供 URL，也不接触 SQLite。现有 CSP 保留，只有原生桥访问业务 API。

本轮不修改 M1–M3 服务源码或正式认证。隔离 API 外层拒绝非 GET；独立开发身份由现有服务端 RBAC 验证，演示进入与 API 身份分离。进程监督器只操作自己创建的子进程句柄及精确环境目录，停止回执见 [supervisor](../../../desktop/evidence/d1_3/supervisor-receipt.json)、[Worker](../../../desktop/evidence/d1_3/worker-receipt.json)。关闭桌面不会终止其他后台。

三正式 SQLite 文件前后 SHA-256 一致，保留原历史授权/复核；74 个 Workbuddy 原项目文件、26 张冻结截图不变，全部原 CSS 不变；核对 484 个既有受保护项目文件，除追加延期登记外无意外变更。完整指纹见 [integrity.json](../../../desktop/evidence/d1_3/integrity.json)。本轮 Worker 仅 fixture/offline_fixture，外部 HTTP 被离线守卫禁止，真实 Provider 未启动，测试回执 external_http_requests=0；该计数不是网络抓包报告。

## 视觉与接线边界

原 Table、Drawer、Tabs、主题、导航和 CSS 保留。1440×900 原生截图实查线索、证据、Worker；22 页面原生冒烟通过。真实字段、权限提示、隔离状态替换原演示内容会产生预期文字差异；未将新截图替换正式基线，也不宣称逐像素相等或重新完成 D1.2 的所有尺寸/动效验收。

真正接线：线索数据库、采集任务、运行日志三页的只读部分。其余 19 页保留并显示 Mock/未接线；创建、编辑、复核、同步、导出、调度等写入未开放。详见 [API 接入与未接线清单](D1_3_API_COVERAGE.md)。即使线索来自历史真实候选，也不表示已核实工厂、生产或销售资格。

仍受阻/延期：全局 Worker 进程心跳没有现成 HTTP 接口，界面明确未知；关系/日志仅展示有界批次并显示 partial/后续游标，尚无完整加载更多；预算默认角色 403 是权限边界；地图服务、正式 SSO、CRM/研发后端、真实 Provider、安装器/签名、macOS 均未验收。Router 既有 moderate 告警仍按 DI-014 登记，未扩大升级范围。本轮未发现需绕过的 P0，不是全仓库安全认证。

后续只提供 [D1.4 准备清单](D1_4_READINESS.md)，未执行 D1.4、远程推送或生产部署。
