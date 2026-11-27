# OWNER-DEV-BOOTSTRAP｜DEV_LOCAL 单人 Owner 初始化验收

2026-11-20（Asia/Shanghai）。**专项结论为 CONDITIONAL。** 实际 DEV_LOCAL 已登记唯一 Windows Owner。本机 API 和旧原生 EXE 已完成冷启动及关窗重开，Owner 记录和会话均复用。桌面自动进入已接线并通过前端构建，当前固定的 EXE 仍带旧演示登录页。新原生包构建 **BLOCKED**，从新 EXE 自动进入工作台 **NOT RUN**。[验证记录](evidence/owner_dev_bootstrap/verification.json)

## 1. 启动链和阻塞

正常入口为 `desktop/scripts/launch-windows-dev.cmd` → `scripts/windows_dev.py` → 原 D4 工作区管理器 → 单个 API 与原 Worker → 本机 API 归属、版本和会话核验 → 固定开发 EXE。此前开发 admin 使用 fixture 自动 Challenge/Login；D24 采集还依赖已于 2026-11-16 到期的离线委托。旧 EXE 的 React 启动门由本地演示状态控制，即使 API 已有有效会话，仍可显示演示账号及口令。现场在同一原生窗口实际观察到该页。[首次运行](evidence/owner_dev_bootstrap/first-launch.json) · [首次原生窗口](evidence/owner_dev_bootstrap/first-native.json)

D22 使用独立的 Lead/Management/Worker 等库、固定 Host、SID/EXE pin、原生 Windows CredUI、DPAPI、短期新鲜验证、政策和分动作决定。历史低完整性、EXE 绑定和可信 Release 问题留在 D22。LRI-02 的真实来源、可信签署和写入目标仍 **BLOCKED**。工作区管理器和 API 子进程入口的字节在 D22 政策摘要内，本轮在 DEV_LOCAL 启动器内组合会话供给，避免改变共享入口及 D22 指纹。[恢复预检](OWNER-RESTORE-PREFLIGHT_ACCEPTANCE_REPORT.md) · [D22-01](../d-series/D22-01_ACCEPTANCE_REPORT.md) · [D22-02](../d-series/D22-02_EXE_RECOVERY_ACCEPTANCE_REPORT.md) · [D22-03](../d-series/D22-03_ACCEPTANCE_REPORT.md) · [D22-05](../d-series/D22-05_ACCEPTANCE_REPORT.md) · [LRI-02](../lead-collection/LRI-02_ACCEPTANCE_REPORT.md) · [授权准备](../lead-collection/LRI-02_OWNER_AUTHORIZATION_REPORT.md)

## 2. 实施范围

- 首次启动校验 DEV_LOCAL 的固定路径、工作区指针、隔离标记和配置，明确拒绝 D22 ID、Host 及链接到其他位置的 Management 文件。Windows 当前 TokenUser SID 在内存中派生为工作区绑定。初始化先以 SQLite Backup 备份 Management；在同一事务内沿用原 admin 的员工 UUID，写入唯一 DEV_LOCAL Owner 以及审计，退役原交互 fixture 登录和旧 bearer。未追加第二条员工记录、身份库或 Schema。
- 正常重启对当前 Windows 登录身份做匹配，使用 Management 既有会话表和 RBAC。有效 bearer 复用，过期或撤销后同一用户正常重开即可换发；仅在旧原生窗口仍持有失效 bearer 时需要关窗重开。DEV_LOCAL bearer 有效期为七天，持久化的是工作区身份。原有专用 SG/MY 合成执行 actor 只供 Worker 映射，未新增可登录管理员。新资料保留原连接文件位置和文件权限，证据中未保存 bearer、SID 或密钥。对其他 Windows 本机账户的文件访问未做实测。
- D24 默认仅在原 fixture 委托自然到期后为新合成任务续发，沿用原 Worker、执行边界和独立审计。续发限定 SG/MY、`fixture`、7 天、100 次运行、零外部请求、零费用。显式撤销、预算耗尽、急停、并发控制、已有审批回执和旧任务原委托继续有效。真实来源、许可、字段用途、销售及 BusinessIngress 写入按原正式边界管理。
- 桌面源码复用现有 `api_system` profile 读取，只接受同一当前管理会话返回的启用 DEV_LOCAL Owner profile。成功直接渲染既有工作台，显式注销后不在同一窗口自动重入。D22、其他工作区、测试角色及无法核实的会话按原入口处理。没有新 IPC 或 HTTP 路由。

[Owner 组合](../../../scripts/dev_local_owner.py) · [启动入口](../../../scripts/windows_dev.py) · [合成配置](../../../scripts/d24_environment.py) · [桌面入口](../../../desktop/src/App.tsx) · [Windows 开发政策](../../development/WINDOWS_DEVELOPMENT_POLICY.md)

## 3. 运行验证

| 核验 | 结果 |
| --- | --- |
| 实际 Windows 用户 | 启动器所属会话为活动 Windows 会话，用户与该会话匹配。未记录 SID 或凭据。 |
| 首次登记、备份与复用 | 实际 Management 有 1 条 Owner、1 条登记审计、1 条会话签发。沿用原 admin UUID。备份 1 份可读，完整性检查通过，备份内 Owner 仍为 0。 |
| 冷启动与再次启动 | 第一次受限运行在 Python Windows 回环 socketpair 卡住。正常本机回环权限复测通过，关闭本轮窗口后用日常 CMD 重开，原 API run ID 不变、原生进程不同、Owner 与会话数量不变。 |
| 管理与合成执行 | 78 项 Python 定向测试通过。隔离 HTTP 验证旧 bearer 拒绝、原管理资料读写、创建任务、暂停、继续、再次启动和停止；原 Worker 生成 3 条合成记录，正式新增与 Provider 用量均为 0。 |
| 真实边界 | 隔离测试拒绝真实 Provider 和异账户绑定；验证显式撤销仍有效。实际工作区旧默认委托保留，新增一条等范围零额度委托。 |
| 前端 | 31 项桌面测试通过，TypeScript/Vite 构建通过；新前端只输出到隔离构建目录。 |
| 原生自动进入 | **BLOCKED / NOT RUN。** 当前固定 Debug EXE SHA 不变，仍实际显示旧演示登录页。PATH 和已检查的工具标准目录缺少可用 Rust/Cargo、MSVC/Windows SDK，未生成可更新摘要的新 EXE。 |

保留首次受限启动及早期测试异常证据。早期 Python 套件 77 通过、1 失败，原因是测试应用漏装配日常入口已有的管理身份适配器。按真实装配复测同一断言通过。[首次启动](evidence/owner_dev_bootstrap/first-launch.json) · [早期回归](evidence/owner_dev_bootstrap/verified-regression.xml) · [最终回归](evidence/owner_dev_bootstrap/offline-final.xml) · [关窗重开](evidence/owner_dev_bootstrap/native-reopen.json)

## 4. 写入与工作区保护

DEV_LOCAL 可比较文件里，变化限于 `management.sqlite3`、`worker.sqlite3`、`desktop-connection.json` 和 `d4-run.json`；另有正常启动器日志与本地 Management 备份。已有 leads、OSM、CRM、材料库等前后 SHA256 一致。D22 的 13 项保护文件、原 Host、签名代码指纹和正式三库均匹配起始 SHA256，D22 未启动。真正的来源请求、费用和正式业务新写入为零。[开始快照](evidence/owner_dev_bootstrap/before.json) · [最终摘要](evidence/owner_dev_bootstrap/verification.json)

Git 分支 `main`，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`，暂存区为空，索引哈希一致。业务代码限于三个 DEV_LOCAL Python 启动/组合文件与两处桌面入口源码；补充 Python 和 Node 回归，更新 Windows 开发政策、已有功能项 `WORKSPACE-DEVELOPMENT` 与 `COLLECT-STANDING-DELEGATION` 的追溯、正式验收目录索引。无 Git 提交、推送或部署。

验收位置、静态归档分类和 19 项覆盖门禁单元测试通过。全局覆盖检查仍有一条进入本轮前已存在的缺口：OSS-01.5.1 审计报告尚未在 `features.json` 登记。本轮影响的映射与签名已更新；全局门禁保持失败，生成矩阵待该缺口按原规则处理。[验证记录](evidence/owner_dev_bootstrap/verification.json)

## 5. 遗留与下一步

使用已核验的本地工具链和锁文件重新打包 DEV_LOCAL Debug EXE，记录新摘要并仅更新 `config/windows_dev.json`。用干净的 DEV_LOCAL WebView 状态验证真实冷启动进入工作台、关窗重开、退出后无自动重入，以及 D22 源码指纹和原 EXE 保持一致。旧合成任务的委托仍按原到期规则处理；需要继续验证时，可用同范围创建新合成任务并保留旧历史。真实 Provider、D22 恢复及 OSS 下一阶段继续按原独立流程管理。
