# D22-Fix｜Windows Owner 401 定向修复与验收

日期：2026-10-27。范围仅限本机 Owner 登记链路及当前隔离工作区的受控 EXE 重新绑定。

## 故障定位

用户两次操作均只见原生确认窗口，未见 Windows 凭据窗口。原生 `desktop/src-tauri/src/owner.rs` 在确认后调用 `CredUIPromptForWindowsCredentialsW`，其失败、凭据解包失败及 `LogonUserW` 失败原先都折叠为 `owner_verification_failed`。当前隔离 `management.sqlite3` 原有 3 个未消费的 `owner_challenge`，但无 `owner_identity`、政策或有效 Owner 会话；故障发生在原生身份验证与后端提交之间。历史版本未记录 Win32 返回码。

修复版的两次本人复测留下确切诊断：物理确认通过，约 60 秒后 CredUI 返回 `win32_00000005`（拒绝访问）；未进入凭据解包或后端 Challenge。操作 ID 为 `3b85fb16-98a3-46af-83bf-f3ee7de2c922`、`427ef3c9-3aec-4864-98ff-c0cdbdca8bc6`。该 EXE 由 Codex 开发工具启动，Windows 完整性 RID 为 **4096（Low）**；用户桌面 Explorer 为 **8192（Medium）**，二者均非 AppContainer，当前会话同为 1。低完整性启动上下文是 CredUI 拒绝访问的强有力解释，仍需由 Explorer 正常启动后的本人复测确认其因果关系。Windows 凭据 API 的非取消失败表示窗口未成功加载，见 [Microsoft API 文档](https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-creduipromptforwindowscredentialsw)。

## 修改与保护

- 凭据窗口现在绑定实际 Tauri 窗口句柄；明确提示使用当前 Windows 账户密码，PIN 不适用于该凭据窗口。原生确认和凭据验证通过后才向后端申请短期一次性 Challenge。
- 原生错误分别返回窗口打开、凭据解包、密码验证、其他登录验证及 SID 不匹配代码；附操作关联 ID、固定阶段与 Win32 错误码。固定工作区诊断日志不存 SID、口令、PIN、nonce、令牌或可重放证明。前端区分确定未投递与未知业务回执。
- 服务端 RBAC、宿主签名、一次性 Challenge、DPAPI、SID 与 EXE 摘要绑定保持启用；未登记 Owner、未激活政策、未批准来源、封存或 Worker。
- 经负责人本轮明确批准，仅将固定隔离工作区的受信 EXE 摘要从旧 D22 开发版更新到本次 debug EXE。旧加密绑定保留为 `owner-host.pre-d22-fix.json`，审计 2 条；校验原 DPAPI 密钥、SID、工作区路径均相同。没有迁移、删除或改写业务数据。启动脚本改用新 EXE。
- 增加固定的 `desktop/scripts/d22-launch-from-explorer.cmd`。用户从 Windows 文件资源管理器双击时，先调用原工作区管理器恢复隔离 API，等待健康检查通过，再由正常桌面会话启动同一已绑定 EXE。最初入口只启动 EXE，API 停止时会显示未连接；已修正这一遗漏，启动失败时保留控制台错误供诊断。
- `scripts/d22_windows.py` 在普通启动时检查进程完整性。低于 Medium 会显示 RID 并以失败退出。API 就绪后启动独立于批处理控制台的桌面进程，并检查该进程是否出现可见窗口。`--prepare-only` 可单独启动隔离 API。

主要修改文件：`desktop/src-tauri/src/owner.rs`、`bridge.rs`、`desktop/src/api/owner.ts`、`OwnerGovernancePanel.tsx`、`desktop/tests/owner.test.mjs`、`scripts/d22_windows.py`、`scripts/d22_fix_rebind.py`、`desktop/scripts/d22-launch-from-explorer.cmd`。覆盖扫描增加 `.cmd` 启动器，目录状态保持未完成真实登记。

## 定向验证

| 检查 | 实际结果 |
| --- | --- |
| Rust 原生门禁与错误分类 | 50/50 通过；含错误码、SID、DPAPI、请求封闭测试 |
| Owner 前端回执与拒绝 | 17/17 通过；明确失败清锁，未知结果仍查原回执 |
| Python Owner Runtime | 17/17 所选通过；错误 Challenge、fixture 身份、过期和撤权路径覆盖。另 2 个 FastAPI `TestClient` 测试在本机停滞，本轮未把它们计为通过 |
| Host 绑定 | 2/2 通过；旧绑定不可无故替换 |
| 前端及 Windows debug EXE | TypeScript/Vite 与 Tauri 构建通过；新 EXE SHA256 `0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948` |
| 实际隔离启动 | 所属 API 健康检查通过，修复版可见 Windows 窗口已打开；固定签名 Owner 状态读取 HTTP 200，`enrolled=false`、`authenticated=false`、无政策。低完整性窗口已正常关闭，API 保持运行 |
| 重绑定与数据 | 旧备份可解密，密钥/SID/路径不变；新摘要匹配；`management.sqlite3` integrity=`ok`，Owner 与政策记录均为 0 |

真实 Windows 凭据验证和用户本人登记**尚未完成**。旧版本故障的精确 Win32 原因没有历史证据，新版本低完整性复测已确认 `ERROR_ACCESS_DENIED`。

## 启动与本人操作

2026-11-09 本人双击复测显示 `normal_windows_desktop_launch_required: integrity RID 4096`。实测资源管理器和该批处理的 `cmd.exe` 均为 Medium（8192），但项目虚拟环境的 `python.exe` 和桌面 EXE 均继承工作区的 Low 文件标签。Windows 按父进程和可执行文件较低的完整性创建进程，所以换用资源管理器仍无法打开当前构建。下一次 Owner 验证需要受信的普通用户启动链。 [Microsoft 完整性控制说明](https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control)

仅需单独诊断 API 时，在仓库根目录准备所属隔离服务：

```powershell
.\.venv\Scripts\python.exe -I -X utf8 scripts\d22_windows.py --prepare-only
```

负责人本人打开「系统设置 → 账户与安全 → 登记本机 Owner」，核对原生确认窗口，然后在随后出现的 Windows 凭据窗口输入**当前 Windows 账户密码**。不要把密码或 PIN 发给开发者。登记后刷新 Owner 状态；若失败，提供界面显示的错误码和关联 ID。登记成功只证明身份绑定，不代表政策、ACRA 来源、seal 或 Worker 已获批准。
