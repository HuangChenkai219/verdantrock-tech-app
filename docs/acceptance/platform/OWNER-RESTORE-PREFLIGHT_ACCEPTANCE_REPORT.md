# OWNER-RESTORE-PREFLIGHT 唯一负责人可信启动与登记恢复预检验收

2026-11-19（Asia/Shanghai）。**预检 CONDITIONAL，实际恢复 BLOCKED。** 推荐路线 C，采用专用 Release + custom-protocol 并补齐原生固定路径预检和原管理器的 Owner API-only profile。路线 B 保留 E2 作为参考样本。进入 C 的首个关口是确认可信工具链及离线闭包。构建、部署、重绑、启动、本人身份验证均 NOT RUN。

## 1. 当前工作区、Owner 和可信链

本轮以 stdlib SQLite `mode=ro&immutable=1` 加 `PRAGMA query_only=ON` 读取既有 Management 与 Worker，打开前未见边车文件，按类型聚合行数并核对绑定，仅记录安全元数据。两工作区目录和对应库文件身份均不同，两个 Management `bound_path` 和 Worker `authority_path` 分别与自身原路径匹配，四库 `quick_check=ok`。详见[当前只读核验](evidence/owner_restore_preflight/current-readonly.json)。

| 当前检查 | D22（d5cf0d0c… / 41388） | DEV_LOCAL（66709c82… / 57438） |
|---|---|---|
| 原宿主 | 文件存在，Owner marker 与 DPAPI 会话文件均未见 | 无 Owner Host，保持独立 |
| Owner identity / policy / decision | 0 / 0 / 0，原工作区尚未登记 | 0 / 0 / 0 |
| Owner challenge | 3，3 条未消费，当前未消费且未过期为 0 | 0 |
| 普通 challenges / sessions / audit | 0 / 40 / 62，非 Owner 登录证明 | 0 / 24 / 38 |
| Worker plans / runs / commands / provider_usage | 9 / 14 / 0 / 0 | 10 / 13 / 0 / 1 |

D22 原七库为 leads、osm_leads、management、worker、protocol、crm、material。仅 Management 和 Worker 执行上述只读 SQL，其余按路径、身份和 SHA256 核对。历史 LRI-02 状态仍 BLOCKED。本机桌面进程名查询无结果，端口归属、后端存活及服务会话状态 UNKNOWN，未发 HTTP 探测。详见[工具和进程观察](evidence/owner_restore_preflight/tool-and-process-observation.json)、[LRI-02验收](../lead-collection/LRI-02_ACCEPTANCE_REPORT.md)及[授权准备](../lead-collection/LRI-02_OWNER_AUTHORIZATION_REPORT.md)。

| 项目 | 本轮结果 |
|---|---|
| E2 实际文件 | `desktop/src-tauri/target/debug/verdantrock-desktop.exe`，18,946,560 字节，SHA256 `893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061` |
| 原 Host | `D22原工作区/owner-host.json`，SHA256 `41d7cfe73b229bf4a9bcd82821f73e5656d503907dcf39d26ab2df51ded0ee8d`，与原绑定核验封套逐字节摘要一致 |
| Host pin 比较 | **不匹配**。同一封套摘要对应历史已核验 pin `0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948`。本轮未打开封套内容或解密。当前账户能否使用原封套为 UNKNOWN |
| DACL / MIC | Win32 分别读取 DACL 与 Label，DACL 以 SDDL SHA256 留证，避免暴露账户标识。EXE、旧 CMD、venv Python、D22 Host/连接/设置均为继承 Low，EXE 标签 `S:AI(ML;ID;NW;;;LW)`。DACL 读取通过，未来可信目录的有效访问测试 NOT RUN |
| 可信入口 | `D:/Thoma/VerdantRock-D22-Trusted` 当前不存在。旧 CMD 指向仓库 `.venv` 与 `d22_windows.py`，原包装链依赖 Low 项目。现有可信启动器与闭包交付 BLOCKED |

原入口顺序为 Explorer → `d22-launch-from-explorer.cmd` → 项目 venv Python → `d22_windows.main` 的 RID 检查、`d22_owner_host.provision/load_host` → `d4_workspaces.start/supervise/internal_child` → `d1_3_desktop.api_child` → `d22_environment.compose_owner` → 原 Management、HostBinding、OwnerRuntime 与 `/v1/owner/control`。旧入口在 Host 缺失时可能走创建分支，即使 `--prepare-only` 仍会走管理器启动，不适用于预检或恢复 profile。前端 `OwnerGovernancePanel.tsx` → `owner.ts` → `main.rs` 注册的 `owner.rs::api_owner` → `host_at`（工作区、EXE 摘要及当前账户核验）→ 原生确认及 CredUI/LogonUserW → `bridge.rs::owner_transport` 签名 POST → `owner_routes.install` → `OwnerRuntime.control/_challenge/_consume/_session`。`single_owner.py` 的 proposal/simulate 属政策/旧主体准备，恢复复用现有自然键 `windows-owner-v1`。详见[原绑定核验](../d-series/evidence/d22_01/binding-verification.json)、[D22-01](../d-series/D22-01_ACCEPTANCE_REPORT.md)及[D22-02](../d-series/D22-02_EXE_RECOVERY_ACCEPTANCE_REPORT.md)。

## 2. CredUI 和 401 故障定位

历史 D22-Fix 两次实测中，本人确认通过，随后 `CredUIPromptForWindowsCredentialsW` 返回 Win32 `00000005`，发生于凭据解包、LogonUserW 和后端 Challenge 之前。历史客户端曾把阶段错误折叠为统一 401。后续 Explorer/CMD Medium 与 Python/EXE Low 的现场观察支持可信启动链解释。当前只读测到同类文件 Low，未重放本人认证，Medium 下能否成功仍 NOT RUN。服务端独立 401 有 `owner_host_unauthenticated`（HMAC）、`owner_session_required` 或 `owner_fresh_auth_required`，原生 Host 摘要不匹配在当前代码为 503。报告阶段码、关联操作及归属，不能以 HTTP 200、确认窗口或历史 401 推定认证成功或密码错误。详见[D22-Fix](../d-series/D22_FIX_ACCEPTANCE.md)及[D22-05证据](../d-series/evidence/d22_05_archive/source-records.json)。

## 3. 路线裁决

| 维度 | B：同摘要 E2 副本 | C：专用 Release + custom-protocol |
|---|---|---|
| 产物证据 | 原 E2 摘要实测一致。D22-05 有 PDB、11 份 Rust 文件及打包资源历史证据。副本、权限及 Low 写拒绝 NOT RUN | 无实际 Release 或新摘要。待固定审阅过的工作树内容、两锁、资源、编译器、依赖和输入输出 SHA |
| 原生信任边界 | Debug 允许 127.0.0.1:1420 导航，workspace IPC 仍含 Debug 分支。清空 `VERDANTROCK_DEV_ROOT` 仅限制部分入口。保持字节不变就无法加入 release 同源清单和固定路径/目录身份预检 | 可在 `main.rs`、`bridge.rs`、`owner.rs` 入口共同实施验证，排除 Debug 导航及开发控制。与 D22-03 合同一致 |
| 原工作区与 Host | 两路线都应保留原七库与 authority_path。B 复制不解决旧 pin 冲突 | 同样须依实际候选新摘要单独批准精确重绑，无新主体 |
| 依赖与成本 | 省编译，仍需完整 Medium Python、代码和控制文件闭包，且保留 Debug 缺口。作为只读比对样本成本最低 | 前置成本较高，符合当前安全合同的正式恢复成功路径。工具/缓存验证、编译和实际运行完成前不能承诺成功率 |
| 当前状态 | 保留已有原件。作为正式恢复路线 BLOCKED | 推荐。构建资格 BLOCKED，构建 NOT RUN，候选 SHA UNKNOWN |

历史人工 Medium 8192 通过只证明该会话。此次 PATH 查到系统及 Codex 自带 Node，未执行工具，未找到 Rust/Cargo、MSVC `cl.exe` 或 SDK `rc.exe`。历史本人定向查询也未找到合格 Rust/MSVC/SDK，不能推断全机不存在。构建历史缓存抽查为 Cargo 412 个条目中 271 命中、141 缺失，未划定 Windows 目标实际闭包。npm 136 个非根条目有 76 次匹配及 60 个平台排除，完整安装闭包未证。发行路线先验证可信工具路径、版本、签名/发行包摘要、锁文件与 Windows 依赖闭包。缺项即停。工具查找、准备与离线构建各自取证，现阶段未授权安装。详见[D22-03](../d-series/D22-03_ACCEPTANCE_REPORT.md)、[D22-05](../d-series/D22-05_ACCEPTANCE_REPORT.md)、[构建准备](../d-series/D22-BUILD-UNBLOCK_ACCEPTANCE_REPORT.md)、[Medium恢复计划](../d-series/D22_MEDIUM_BUILD_RECOVERY_PLAN.md)及[人工工具查询记录](../d-series/evidence/d22_medium_build/manual-tool-discovery-20261119/receipt.json)。

## 4. 下一步最小实施面

1. 入口替换只在获准的可信发布目录新增，保留旧 CMD。按原 D22-03 增加固定 layout、输入摘要校验与 Volume/File ID 绑定，后端与原生进程生命周期持有目录句柄，拒绝重解析和离线替换。可信 Python 及所有子进程走同一标准库校验 bootstrap，固定代码、依赖、配置、政策、工作目录、DLL 与 WebView 数据目录，拒绝加载 Low 项目源码、原 venv、`.pth`/editable 或原 Debug 服务。原数据在固定原路径。
2. `scripts/d22_windows.py::main/manager` 增加已有宿主专用入口，缺 Host 失败，禁止调用创建 `provision`。`scripts/d4_workspaces.py::start/supervise/internal_child/stop` 贯穿不可由 Low 配置切换的 `owner_api_only`，只派生、归属核验、重启和停止原 API。既有运行不能证明 profile 即拒绝接管。原 supervisor ID 与业务 Worker Run 分开。
3. `scripts/d1_3_desktop.py::api_child` 与 `api/app.py::create_app` 采用固定 profile；不能依赖 `read_only_mode`（它拒绝所有 POST），也不能仅跳过 Worker 子进程。当前 API 仍按通用开关装配 WorkerService/Publication，D18 默认绑定，广开放 Owner POST，并在请求尾写故障注入日志。固定 profile 不装配写入口、默认 D18/D24 bind、故障注入或轮询。确需 Worker 查询时只读复用现有权威，兼容代码需证明 `bind=False` 且无写入，缺 schema 则拒绝。业务页面显示暂停或不可用。
4. `scripts/d22_environment.py::compose_owner` 固定已核验源码/配置和政策摘要，复用原 Management 与签名绑定。`owner_routes.install` 和 `OwnerRuntime.control/_receipt` 实施按操作、阶段和原操作 ID 的默认拒绝。启动期允许 signed `status`，`materials` 仅在确有只读需求及原账户 RBAC 后开放。`receipt` 仅返回已落定的原身份回执或读取状态投影，禁止通用 `_recover_intent`，该路径能调用 `_record` 写命令与审计。启动期禁止 `challenge/apply`。本人阶段只对单个已批准 `enroll` 或 `reauth` 操作放行其 Challenge/Apply，原 DTO、HMAC、绑定、幂等和权限检查照常执行。
5. `desktop/src-tauri/src/trusted_runtime.rs` 新增固定 preflight，小范围接入 `main.rs`、`bridge.rs` 和 `owner.rs::workspace/host_at/api_owner`。在配置和敏感文件读取前验证路径与包身份，在 IPC 层先限制动作，避免不准许的本机副作用。`OwnerGovernancePanel.tsx` 和 `owner.ts` 只需按阶段限制显露和派发，安全决定保留在 Rust/后端。现有 Host 与 Single Owner 机制继续复用。详见[可信运行方案](../d-series/D22-03_TRUSTED_RUNTIME_PLAN.md)。

## 5. 拟批准安全描述符和重绑范围

优先沿用已有逐项 [描述符提案](../d-series/evidence/d22_03/security-change-proposal.json) 和 [SQLite 边车提案](../d-series/evidence/d22_03/sqlite-sidecar-proposal.json)，实施前用当前摘要逐路径核对并提交精确前/后清单。新根 `D:/Thoma/VerdantRock-D22-Trusted` 只包含可信入口、release/python/scripts/src/config/desktop、control、backups 与新 WebView profile，按原计划使用受保护 DACL、批准主体及 Medium NoWriteUp。原 D22 固定工作区仅允许清单中的目录、原七库及对应边车、静态 settings/identities/manifest/员工映射、Host/连接/会话、运行锁和受控 `d4-runs`；目录本体非递归，敏感文件及原子写临时文件采用原提案的 Medium NWNR，原 DACL 不扩权。新增临时路径必须先逐项列明。不把整个仓库、祖先、DEV_LOCAL 或旧运行历史纳入变更。Low 写入/替换拒绝只在独立合成目录实测；实际控制路径单独核对描述符。当前没有修改，拟议项 NOT RUN。

重绑阶段只拟修改原封套明文 `native_exe_sha256`，从已核验旧摘要到最终批准的实际 C 摘要。保留原 `version/key_hex/workspace_path/sid_sha256`、原 32 字节密钥与原 DPAPI entropy、原 Windows 用户范围、外层 version、七库、身份与审计事实。外层密文随同一原 DPAPI 重新封装而变化，参数、SID、密钥和会话凭据不进入日志。当前封套摘要、审批记录、实际新 EXE 摘要任一不符即停止。详见[精确重绑方案](../d-series/D22-03_EXACT_REBIND_PLAN.md)。

## 6. Owner API-only 写入白名单与回滚

| 阶段 | Management 允许写入 | 文件与其他库 |
|---|---|---|
| 首次启动与只读验收 | 优先 0。若原界面确实需要原员工会话，独立批准后才允许 `refresh_session` 的普通 `challenges` 过期清理/本次新增消费、`sessions` 新增原员工会话、`audit` 追加登录结果。不能清理 `objects` 中旧 Owner Challenge | 精确控制清单内的锁、所属 PID/创建时间/运行记录、日志、WebView、必要连接原子更新。七库 schema 只读，其余六库内容写入 0 |
| 本人独立授权阶段 | `objects` 仅本次 Owner Challenge 新增/消费；登记时创建原 Owner 关联 `employee` 和唯一 `owner_identity`，续验仅更新同一 identity 的验证状态。`sessions` 仅该 Owner 撤销旧会话/新增新会话，`commands` 仅原操作回执，`audit` 仅追加本动作结果。允许事务自身 SQLite 页/序列及批准边车。发现已登记则走 reauth，不重复 enroll | 仅原生 Owner marker、受控诊断及原 DPAPI session 封套写入。原 Host 重绑属于上一独立阶段。其他库写入 0 |
| 全阶段拒绝 | policy 激活、decision/standing、来源审批、业务接收/发布/执行、其他员工变更、DDL/迁移 | Worker tick/claim/recover/dispatch、Run/Operation/Usage/预算或 UNKNOWN 状态、BusinessIngress、真实出站写入 0 |

中断时只停止有 PID/创建时间/参数/运行 ID 归属证明的进程。原操作处于未知状态时查询同一回执并保留证据。精确重绑使用原锁、操作回执、字节备份及比较后替换。只有确认无后续身份或业务变化、且当前封套仍是本操作输出时，才可在已批准范围恢复变更前封套；有漂移则停。安全描述符及连接记录也只在当前值与本次写入吻合时按获批清单恢复。保留已发生登录、回执和审计，不覆盖七库或倒回旧业务事实。详见[启动写入范围](../d-series/D22-03_STARTUP_WRITE_SCOPE.md)。

## 7. 下一项实施与放行验收

拟议 `OWNER-RESTORE-IMPLEMENTATION` 的第一段只审批工具闭包、最小代码和独立合成验收。要求 Medium、固定工具与锁、原冻结输入差异审阅，纯离线生成实际 Release 摘要及清单；在合成环境验证 Low 写入/目录替换拒绝、配置窜改失败、无 Worker 子进程、启动 SQL 白名单、纯读回执、失败重启和 DEV_LOCAL 独立。第二段待负责人审阅实际摘要后，分别审批精确描述符/部署、Host 单字段重绑、原 API-only 启动。原 Windows 普通用户实测 Medium 进程及所属健康检查，先验证 CredUI 出现与可取消，凭据由负责人本人在 Windows 原生窗口输入，不由 Codex 接收。第三段单独审批首次登记或续验，复核唯一身份、原操作回执与原七库差异，要求政策和决定无新增、Worker/账本/UNKNOWN 零写、旧挑战保留、原 DEV_LOCAL 无变化。归属、权限、绑定或差异超出白名单即停并留证。

历史导读另见[总项目基线](../../../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[架构基线](../../architecture/ARCHITECTURE_BASELINE.md)、[M0](M0_PROJECT_BASELINE_INTEGRATION_REPORT.md)、[统一验收索引](../INDEX.md)。本轮只读预检证据含[Git及保护起始快照](evidence/owner_restore_preflight/before.json)和[最终核验](evidence/owner_restore_preflight/verification.json)。历史报告、业务代码、功能状态和安全配置保留。按归档规则新增报告、证据和统一索引登记。功能覆盖映射未更新，全量动态门禁未运行。完成后停止，等待负责人审阅。
