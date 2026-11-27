# D22-03｜可信 Windows D22 运行环境方案

本文件是待审阅的实现设计，**没有创建可信目录、构建/部署/运行新 EXE，或修改 ACL/MIC**。继承 D22-01 方案，增加实际调用链发现的必要安全边界，不建立新 Owner、Worker、预算或数据库权威。

## 1. 布局和输入

拟采用 `D:\Thoma\VerdantRock-D22-Trusted`：

```text
VerdantRock-D22-Trusted/
  launch-d22.cmd                  受保护的 Explorer 入口
  releases/d22-r001/
    runtime-manifest.json        固定源码/依赖/配置/EXE 摘要及原数据目录身份
    python/                      Python 3.14.5 与固定版本运行依赖
    scripts/                     经审阅的原管理器及最小启动适配
    src/                         现有后端代码的冻结快照
    config/                      审阅后的静态配置、政策和必要迁移定义
    desktop/verdantrock-desktop.exe
  control/                       可信控制记录；不保存另一套业务数据库
  backups/                       原宿主加密备份和安全描述符备份
```

原 D22 七库、SID、DPAPI、authority_path 均留在原工作区。目录中的 `config/` 包含原配置冻结副本和政策，不新增许可；外部调用与写入开关不能由配置自动开启。DEV_LOCAL 的源码、环境、配置、库及默认入口原样保留。原 Low 启动 CMD 不作为可信根；负责人使用新受保护入口，旧入口不自动改写或静默重定向。

系统 Python 3.14.5 可作为已具备的解释器来源，但系统环境缺后端依赖。复用现有固定依赖快照，不新装、不升级；PyArrow 23.0.1 及 `>=18,<24` 约束原样保留。此前 PyArrow 安全缺口不由本任务清零；本次启动不得导入新外部/不可信 Parquet，生产升级继续是独立任务。

## 2. 产物选择和构建证明

选择专用 **Release + custom-protocol**，不直接批准现有 `893de…` Debug。Release 在现有 `main.rs` 中关闭 Debug 开发导航；现有 `workspaces::api_workspace` 也已经对非 Debug 返回 `workspace_development_only`，无需为此重做工作区系统。

待批准后，在独立受保护构建位置复制审阅快照，保留原目录不动。固定 Git HEAD **及未提交源码实际 SHA**、Cargo.lock、package-lock、前端资产、工具链和构建命令；不能只报 HEAD，因为工作区有历史修改。审阅 Node/Cargo 缓存来源和实际使用的编译器，不能从 Low 路径直接执行未经核验的工具或构建依赖。

离线构建命令形态：使用现有本地 Tauri CLI，`tauri build --no-bundle --features custom-protocol -- --locked --offline`，`CARGO_NET_OFFLINE=true`；使用既有 npm 离线资源运行原前端构建 hook。不得安装、联网补包或覆盖原 `desktop/dist`/`target`；所有输出定位到独立构建快照。缺缓存即 BLOCKED，不自行放开网络。

最终 SHA 取实际输出，记录源码/锁/工具/命令/前端/产物清单；复建字节不一致时解释 PE 路径/时间等证据差异，不虚报可重复构建通过。本轮没有实施构建，**最终 EXE SHA 为 UNKNOWN，实际部署和重绑仍 BLOCKED**。负责人必须先看到实际候选摘要，不能预先批准任何“未来同版本文件”。

## 3. 可信 EXE 不能加载 Low 可写代码或配置

实施时仅增加一个小型 `scripts/d22_trusted_layout.py`：`load_fixed_layout()`、`verify_runtime_inputs(layout)`、`hold_data_identity(layout)`，供原管理器受控复用，不做新的调度器。最小接线范围：

| 文件 | 未来最小改动 |
| --- | --- |
| `scripts/d4_workspaces.py` | 可选的固定 D22 layout；分离代码 ROOT 与原 data/test_tmp；原 PID/创建时间/运行 ID/锁继续使用；Owner 启动只监督 API，不启动 Worker 轮询；普通 DEV_LOCAL 分支不变 |
| `scripts/d1_3_desktop.py` | 固定 Owner 启动只读 profile，复用 API/Owner Runtime；仅允许原 Owner 只读 POST 操作；不用原 D18 的默认 bind=True 隐式装配写入 |
| `scripts/d22_environment.py` | 代码/政策/静态 config 从受保护快照读取；原工作区保持不变；新代码摘要不得自动激活或重签政策 |
| `desktop/src-tauri/src/trusted_runtime.rs`（新增）及 `main.rs`/`bridge.rs`/`owner.rs` 的小型调用点 | 固定可信 profile 的路径、摘要和数据目录身份预检；在读取连接/DPAPI 前拒绝错误工作区，进程持续持有目录句柄。复用现有 `exports::pin_parents`/路径检查，不重写凭据验证 |
| `Cargo.toml` | 如需区分，仅添加无外部依赖的专用 profile feature；默认 DEV_LOCAL 构建不变 |

Runtime manifest 位于受保护 EXE 同一发布目录，不能由 renderer/任意环境变量替换。每个入口独立校验，不能假定用户一定通过批处理。原 `VERDANTROCK_D13_CONFIG` 只允许指向已批准原工作区的连接文件；settings、identities、员工映射、连接文件和故障注入配置等都需登记作用，不将 Low 可写配置原样作为可信控制输入。

Python 使用受保护解释器和 bootstrap，`-I -S -B`，先仅运行标准库校验，再显式加入受保护 src/scripts/site-packages；不执行 `.pth`/editable link/user site，不加载原 `.venv` 或原项目源码。所有子进程必须经过同一 bootstrap，不能由原 `sys.executable ... d4_workspaces.py` 子链重新开启不受控 site。工作目录、PATH、DLL 搜索目录、WebView profile 都限定可信来源；不启动 Vite，不从原 dist 或 localhost:1420 加载 UI。

原数据目录的 Low 祖先不能作为可替换的身份根。冻结 Volume/File ID；使用现有 `pin_parents` 方式持有无删除共享的目录句柄，覆盖进程存活期，后端使用等价 Win32 句柄。每次启动/敏感读取核验身份和非重解析路径；离线被替换则拒绝，不自动认领新路径。不能只做一次 canonicalize 后关闭句柄。此设计需用合成目录验证祖先重命名攻击和 DEV_LOCAL 并行使用，不在原目录做破坏性测试。

## 4. 拟批准的安全描述符范围

所有变更当前 **NOT RUN**。仅允许清单内的新运行目录和原 D22 固定目录/文件，不递归改原项目，亦不改 DEV_LOCAL。

- 新可信根及 release/control/backups：受保护 DACL `D:P`，仅 SYSTEM、Administrators、与原宿主匹配的当前 Windows 用户获得继承 FullControl；不继承应用 capability/Everyone 写权限。用户 SID 由原绑定匹配校验获得，不接受任意调用方 SID。
- 目录 Mandatory Label：`S:(ML;OICI;NW;;;ME)`；运行产物逐文件核对为 Medium NoWriteUp，不能只按位置推断。
- 原 D22 目录：仅设置非递归、不向旧历史子树传播的 Medium 标签 `S:(ML;;NW;;;ME)`；对清单中七库、设置/身份/员工映射/manifest、宿主、连接、会话、运行/锁文件逐项设置标签。`d4-runs` 新运行控制目录另采用 Medium 继承；旧历史条目不批量重签。新 WebView profile 位于可信 control 中，不复用 Low 可写浏览器缓存。不是对整个项目 `/T` 操作；完整路径/原 SDDL/拟 SDDL由[精确描述符提案](evidence/d22_03/security-change-proposal.json)登记，缺失文件不为审计而创建。
- 宿主、Owner 会话、含 token 连接文件与其新临时文件另采用 Medium `NWNR`（例如文件 `S:(ML;;NWNR;;;ME)`），阻止 Low 读取和写入。原文件 DACL不扩大授权；如实际 DACL需修正，追加精确变更方案，不能自动“修权限”。
- 不改原数据库内容/Schema/authority_path。文件安全标签是单独批准的元数据变更，不能声称数据库所有元数据保持不变。
- SQLite 可能生成的21个 `-wal/-shm/-journal` 路径逐项列于[边车提案](evidence/d22_03/sqlite-sidecar-proposal.json)，只允许原数据库的相应边车，不为审计创建文件，也不批准新数据库。新临时宿主文件须在写入时即使用批准的 Medium 保护。

目前未创建目录，不能提供不存在目录的最终 SDDL/实际继承结果；当前 [只读描述符证据](evidence/d22_03/security-descriptors-before.json) 是来源，不是已实施状态。若父目录权限或锁句柄不能可靠隔离 Low，停止，不改为管理员启动或降低 8192 阈值。

## 5. 原生验收与回退

批准实施后，集中验证：普通 Explorer/CMD → Python/GUI RID≥8192 且无提权；Low 拒绝；静态代码/依赖/config tamper 和目录替换拒绝；API 归属与健康；关闭/重启；原 Host 字段连续；原 Worker/账本不写；DEV_LOCAL 仍独立。只在隔离副本做 Low 写入/删除/替换探针，不对原数据库做攻击试验。

关闭新运行链后，按批准清单还原必要安全描述符/连接登记（仅当当前值仍等于本次写入值）；恢复原封套按精确方案执行。所有审计和新登录事实保留，不回滚数据库。原 Low 环境始终保留；恢复旧 pin 不能让缺失的旧 EXE 重新可用。
