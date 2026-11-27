# PROJECT-CONSOLIDATION-01｜统一桌面入口与项目整理

2026-11-27（北京时间）。**CONDITIONAL。主窗口已接入 ACRA C 权利状态与原生审阅入口，DEV_LOCAL 新 EXE 已构建。原生安全启动与关闭后重开均通过。SAFE_START 的普通业务数据接口仍受限。**

## 桌面与运行

日常入口继续使用 `desktop/scripts/launch-windows-dev.cmd`，默认 SAFE_START。系统设置 → 线索采集新增 ACRA C 权利面板，展示固定投影、留存、内部预算与当前修订，并链接同窗口候选复核。审阅和撤销调用固定的既有 DEV_LOCAL 权利工具，保留原 Owner、权限、事务与审计。Windows 确认对话框由主窗拥有、默认拒绝。测试验证了主窗口、账户与安全、权利状态反映待审及同窗口候选复核。真实授权确认未执行。历史启动器及一次性执行工具按证据和诊断需要保留，日常启动器撤去旧 `acra-c-preview` 入口。D22 保持退役。

SAFE_START 的缺失接口返回带原 API 版本的 `safe_start_route_unavailable`。实际工作台显示业务接口尚未装配，线索、CRM 和研发数据保持未知。候选接线沿用原隔离库，未开放普通业务写入、Worker 或 Scheduler。

新版 Tauri debug EXE 在版本化目录内，启用前校验 SHA256 并保存原启动配置。旧活动包及原始回退包保留。临时构建目录与历史 EXE 用途见盘点。本轮删除的 EXE 和历史业务程序均为 0。构建首轮受 MSVC 系统临时目录权限阻断，改用工作区临时目录后完成链接。[桌面产物](evidence/project_consolidation_01/desktop-artifact-inventory.json) · [窗口盘点](evidence/project_consolidation_01/window-inventory.json) · [原生结果](evidence/project_consolidation_01/window-consolidation-result.json)

## 文档与 Git

既有归档已覆盖 312 个历史位置。本轮复用归档映射，新增正式条目及覆盖登记。未再迁移或删除历史报告。工具复验可恢复 138 份历史正文，并核对了 174 份任务辅助资料。历史全量 `relocate verify` 同时将后续变更的 Worker 源码、Management 和 Worker 库作为早期保护项，因此整体对照仍报不一致；迁移历史与当前项目保护按各自基线解释。[文档核验](evidence/project_consolidation_01/document-relocation-manifest.json)

Git 整理包括已完成的单 Owner、安全启动、ACRA 观测、候选事务、权利及留存、关联测试、开源评估和治理成果。按路径审查拟提交内容和待推送历史，未核准的原始响应、签名 URL、运行日志、主机记录及不透明附件留在本机。本地整理已提交为 `4fe08f7`。两次 HTTPS 推送分别遇到传输超时和 443 连接失败。GitHub 连接器复核远端 `main` 仍为 `936696d`，远端根目录仍待同步。旧文档指向本机受限附件的引用作为历史记录保留。[Git 前后核验](evidence/project_consolidation_01/git-before-after.json) · [GitHub 同步](evidence/project_consolidation_01/git-sync-result.json) · [文件清单](evidence/project_consolidation_01/file-changes.json)

## 验证与边界

Python 69 项、Node 136 项、Rust IPC 52 项通过，最终均为 0 失败。离线桌面构建通过。Windows 原生首开、工作台、账户与安全、权利面板、候选入口、CRM、研发、线索与任务页导航，以及关闭后用统一入口重开均已观察。真实请求、下载、采集授权、RightsGrant 激活、正式企业或 CRM 写入与官方咨询发送均为 0。继续使用一个主窗、一个日常启动入口和可核查的阶段提交，已写入 AGENTS 和 Windows 开发政策。[机器验收](evidence/project_consolidation_01/verification.json) · [Python 回归 XML](evidence/project_consolidation_01/regression.xml)
