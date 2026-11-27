# OWNER-DEV-BOOTSTRAP-NATIVE-PACKAGE｜Windows 原生构建与启动验收

2026-11-20（Asia/Shanghai）。**专项结论为 PASS。** DEV_LOCAL 日常启动入口已切换到新版 x64 Debug EXE。候选包及交付路径均实际打开了工作台。显式退出撤销当前会话；关闭后重开正常恢复。[原生启动记录](evidence/owner_native_package/native-launch-verification.json)

## 1. 工具链

普通 PATH 未解析到 Rust/Cargo/rustup、Microsoft `cl` 或 `rc`。通用安装目录、Visual Studio Installer 位置、VS 实例与 Windows Kits 注册表检查未发现对应系统级安装记录。项目既有 `.desktop-tools` 包含可用的隔离工具链。按原 `desktop/scripts/windows.ps1` 选择目录，只为子进程配置 `CARGO_HOME`、`RUSTUP_HOME`、PATH、INCLUDE 和 LIB。本轮新增或升级工具组件数为 0，未更改系统 PATH。

| 项目 | 实际版本和核验 |
| --- | --- |
| Rust/Cargo/rustup | 1.99.1 / 1.99.1 / 1.29.1，使用已安装的 `stable-x86_64-pc-windows-msvc` 及同名目标。项目声明最低 Rust 1.90。 |
| MSVC 与 SDK | MSVC 工具目录 14.44.35207，x64 `cl` 19.44.35229，Windows SDK 10.0.26100.0。检查 SDK、UCRT 和 VC 的头文件与 x64 库，实际编译和链接通过。 |
| Node/npm 与 Tauri | Node 24.16.0、npm 11.13.0、Tauri CLI 2.12.3，Cargo 锁定 Tauri 2.12.4。 |
| WebView2 | 已登记 Runtime 157.0.4341.60，并实际运行了候选与交付包。 |

[工具链路径、版本和摘要](evidence/owner_native_package/toolchain-report.json)

## 2. 原生构建与交付

隔离目录复制并核对了 241 个项目构建输入。沿用 `npm.cmd run tauri -- build --debug --no-bundle`，通过目标和 Cargo 参数固定 x64 MSVC 与锁文件。Cargo 离线编译，TypeScript 和 Vite 通过 Tauri 原有 `beforeBuildCommand` 执行。Windows x64 适用的 76 个 npm 锁条目版本与现有安装一致，另有 60 个条目按平台排除。两份锁文件的仓库及隔离副本 SHA256 一致。

```powershell
npm.cmd run tauri -- build --debug --no-bundle --target x86_64-pc-windows-msvc -- --locked
```

Cargo 原生编译耗时 7 分 25 秒，命令退出码 0。候选是 18,932,224 字节的 x64 PE。Vite 保留大分块提示。输出为本地开发 EXE，无安装包。

| 产物 | 路径 | SHA256 |
| --- | --- | --- |
| 隔离候选 | `data/test_tmp/onp/candidate/verdantrock-desktop.exe` | `26f41c1744ae75e01a7bac0d78922b316734e4136696962fb1f696a52cb57c0b` |
| DEV_LOCAL 日常包 | `desktop/artifacts/windows/dev-local/verdantrock-desktop.exe` | `26f41c1744ae75e01a7bac0d78922b316734e4136696962fb1f696a52cb57c0b` |
| 原共享 Debug EXE | `desktop/src-tauri/target/debug/verdantrock-desktop.exe` | `893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061` |
| 旧 EXE 独立备份 | `desktop/artifacts/windows/dev-local/backup/verdantrock-desktop-893de9c32844.exe` | `893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061` |

候选原生验证通过后才写入 DEV_LOCAL 专用路径。日常启动器新增固定包路径选择，保留 SHA256 和文件检查。配置只更新 `desktop_path` 和 `desktop_sha256`。额外验证拒绝越界路径、D22 路径和错误摘要。旧配置备份位于同一 `backup` 目录，可恢复原路径和旧摘要。[构建日志](evidence/owner_native_package/native-build.log) · [构建记录](evidence/owner_native_package/build-report.json) · [切换及备份记录](evidence/owner_native_package/promotion.json)

## 3. Windows 原生验收

| 用例 | 结果和事实 |
| --- | --- |
| A 冷启动 | 原 DEV_LOCAL 后台经归属校验后重启，新 API run ID 与旧不同。候选使用独立且初始为空的 WebView 目录，原生窗口显示企业运营工作台和隔离 admin，稳定画面未显示演示登录表单。未输入 Windows 或演示凭据。 |
| B 关闭重开 | 确认首进程窗口关闭，候选由不同 PID 再次打开工作台。API run ID 不变。Owner 记录、登记和签发审计计数均保持 1。 |
| C 显式退出与恢复 | 通过账户与安全执行“退出登录”。同一窗口保持退出页面，工作台导航消失，旧会话返回 401。正常关闭重开后，同一 Owner 恢复工作台，会话签发仅在本轮显式注销后的重开从 1 增至 2。 |
| D 隔离 | D22 未启动。原 Host、使用的共享 Debug EXE、独立历史 D22 EXE、签名代码指纹和 D22 工作区保护摘要均一致。正式三库摘要一致。 |
| E 定向回归 | Python 78 项、Node 31 项、Rust 50 项通过。TypeScript 和 Vite 构建通过。 |
| F 日常入口 | 使用 `desktop/scripts/launch-windows-dev.cmd` 启动交付文件，Windows 实际窗口路径指向专用 EXE，工作台与本地 admin 可见。Owner 仍为 1，会话签发仍为 2。 |

界面证据为真实原生窗口的控件和稳定画面观察，未做启动动画逐帧取证。显式注销后出现退出页面属于该用例的预期行为。本轮原生验收已操作完成，无额外负责人 GUI 确认依赖。[详细启动记录](evidence/owner_native_package/native-launch-verification.json) · [Python 回归](evidence/owner_native_package/python-final.xml) · [Rust 回归](evidence/owner_native_package/rust-regression.log)

## 4. 工作区保护与遗留

受影响功能为 `WORKSPACE-DEVELOPMENT` 的日常原生启动。Owner 业务源码、共享 API、Worker、桌面自动进入源码和两份锁文件均保持起始字节。DEV_LOCAL 的会话换发、注销审计和工作区运行元数据属于已执行用例的写入范围。Git HEAD 和暂存区维持原样，历史未提交成果保留。新增的 EXE、候选和备份按项目现有本地产物规则保存。

项目全局覆盖门禁仍有上一轮记录的 OSS-01.5.1 审计报告未登记缺口，详见最终验证。该缺口独立于原生包验收；历史验收与生产状态沿用各自范围。[开始快照](evidence/owner_native_package/before.json) · [最终核验与修改清单](evidence/owner_native_package/verification.json)
