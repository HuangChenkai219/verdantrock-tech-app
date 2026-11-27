# D22-01｜可信运行环境重建与 Windows Owner 启动链修复验收报告

- 日期：2026-11-18；工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。
- 分支：`main`；HEAD：`da99f8f4b417526aad25c5ca9f50497db986fe94`。
- 最终结论：**BLOCKED**。已完成可信运行前提调查、实际 Low 拒绝验证、原绑定核验和最小恢复方案；**没有建立或部署新运行环境，没有恢复成功的原生启动闭环**。
- 证据：[本轮证据目录](evidence/d22_01/)、[命令记录](evidence/d22_01/commands.json)、[交付清单](evidence/d22_01/delivery-manifest.json)、[最终完整性](evidence/d22_01/final-integrity.json)。

## 1. 目标、授权与停止边界

目标是在保留 DEV_LOCAL、原 D22 数据库、DPAPI 密钥、SID、Owner Host 和唯一 Worker 权威的前提下恢复普通 Windows 桌面启动。禁止递归修改项目 Low 标签、降低 8192 阈值、管理员提权、自动重绑、真实 Owner 操作、真实采集和原数据库写入。

负责人明确要求：“如果修复必须涉及安全描述符、Owner 绑定或身份凭据变更……停止等待本人批准。”本轮发现原生 EXE 摘要不匹配，已触发该边界；因此停止部署、启动及重绑，完成不受影响的只读检查和本报告。没有将 BLOCKED 写成修复完成。

已阅读并依据：[AGENTS](../../../AGENTS.md)、[Windows 政策](../../development/WINDOWS_DEVELOPMENT_POLICY.md)、[归档规范](../README.md)、[D22 原验收](D22_ACCEPTANCE.md)、[D22-Fix 及后续 Low 诊断](D22_FIX_ACCEPTANCE.md)、[LRI-02](../lead-collection/LRI-02_ACCEPTANCE_REPORT.md)、Owner Runtime/Host/Rust 绑定、原工作区管理器及 DEV_LOCAL 启动源码。历史测试只作背景，不计本轮测试。

## 2. 根因及新发现

### 2.1 Low 文件标签造成正常 Explorer 启动失败

本轮只读 Windows API 实测见 [运行工具链和安全描述符](evidence/d22_01/windows-and-toolchain.json)：

| 对象 | Mandatory Integrity Label | 判断 |
| --- | --- | --- |
| 项目根目录 | `S:AI(ML;OICI;NW;;;LW)` | 显式 Low，可向子项继承 |
| `.venv` | `S:AI(ML;OICIID;NW;;;LW)` | 继承 Low |
| `.venv\Scripts\python.exe` | `S:AI(ML;ID;NW;;;LW)` | 继承 Low |
| 当前 debug 桌面 EXE | `S:AI(ML;ID;NW;;;LW)` | 继承 Low |
| `D:\Python\python.exe`、`D:\Thoma` | 未观察到显式 Low 标签 | 通常为隐式 Medium，不能代替有效权限测试 |

Windows 按调用上下文和可执行文件完整性约束创建进程，Medium Explorer 不能把 Low 文件自动变成可信 Medium 产物。依据 [Microsoft MIC 文档](https://learn.microsoft.com/en-us/windows/win32/secauthz/mandatory-integrity-control)。本轮 Codex 隔离执行上下文为 RID 4096；普通用户上下文中的系统 Python 只读 Token 查询实测 8192，没有 UAC、管理员提权或 Token 调整。该结果只证明工具链前提，不是 D22 GUI 启动通过。

用户已确认从 Explorer 双击。本轮没有重新测量实际双击现场的 Explorer/CMD Token；历史报告的 Medium 测量不冒充本轮实测。

完整性检测 [scripts/d22_windows.py](../../../scripts/d22_windows.py) `current_integrity_rid()` 正确使用 TokenIntegrityLevel 和 SID 最末 SubAuthority。普通 `main()` 在第 116 行检查 `<8192`，第 117 行拒绝，第 121 行之后才调用 `provision()`。本轮原脚本实际输出 `normal_windows_desktop_launch_required: integrity RID 4096` 并 exit 1，见 [原始负向日志](evidence/d22_01/low-launch-first-attempt.txt)。安全拒绝是 PASS，启动成功没有通过。

### 2.2 原 Owner Host 与现存 EXE 不匹配

原封套可由当前普通 Windows 用户 DPAPI 解密，SID、原工作区、密钥长度验证通过；不输出密钥、SID、口令或 Token。结果记录为本轮实际只读工具输出的脱敏转录，详见 [binding-verification.json](evidence/d22_01/binding-verification.json)。这不代表本人 Windows 凭据验证或 Owner 登记通过。

| 对象 | SHA256 |
| --- | --- |
| 原 `owner-host.json`，前后相同 | `41d7cfe73b229bf4a9bcd82821f73e5656d503907dcf39d26ab2df51ded0ee8d` |
| 封套内原 EXE pin | `0cdb46cd895f347fd6cf358071af8fe16d80e7fb4c5343012df61c0e5e3d1948` |
| 当前 debug EXE | `893de9c328446f46d51b0b4e1b45d6b8475e35c895182eb7d883f55e2e25f061` |
| 历史 `verdantrock-desktop-d22.exe` | `5691f50cf06f739504bc728193c8708a1af95be1545ee6ef5cb91f1d92e1e11d` |

现有 debug、Windows artifacts、debug/deps 中共检查 **38 个 EXE 路径、36 个不同摘要**，没有找到匹配原 pin 的文件，见 [逐文件清单](evidence/d22_01/native-artifact-manifest.json)。先前沟通的“39 个”更正为正式清单的 38 个；这是已检查范围，不宣称全机不存在原 EXE。

[d22_owner_host.load_host](../../../scripts/d22_owner_host.py) 和 [Rust Owner host](../../../desktop/src-tauri/src/owner.rs) 都验证实际 EXE 摘要。即使更正 Low 标签，当前 EXE 也不能按原绑定继续；保留拒绝，不自动签发新信任。

### 2.3 正常启动存在原库运行记录写入

[d4_workspaces.start / refresh_session](../../../scripts/d4_workspaces.py) 即使复用后台，也会创建 Management 登录 challenge/session/audit，更新连接文件和工作区登记；监督器启动的原 Worker 还可能更新运行和队列记录。这不是外部采集授权，但确实与本轮“原数据库不修改”限制冲突。

因此未运行 `manager('start')`、`--prepare-only`、API 服务、Worker 或 DEV_LOCAL 启动器。`--prepare-only` 仍然 provision/start，不是本轮只读替代方案。详见 [启动写入面](evidence/d22_01/startup-write-surface.json)。没有通过恢复旧数据库快照掩盖启动写入。

## 3. 实际实施与未实施范围

实际新增：只读审计脚本、文件/工具链清单、只读数据库摘要、实际负向日志、恢复方案、验收报告及目录登记。**业务代码、启动器、安全描述符、依赖、数据库和 Owner Host 均未修改**。

拟议独立目录：`D:\Thoma\VerdantRock-D22-Trusted`。本轮确认其尚不存在，**没有创建目录、复制运行产物或安装依赖**。父目录 DACL 和 MIC 已读；未做新目录的 Low 写入拒绝测试，因此不宣称其已安全。当前父目录含受限应用 capability ACE，其实际适用范围和新建文件继承权限仍需逐项验收，不能只凭目录位置或无 Low 标签就 PASS。

系统 Python 为 3.14.5，普通用户 RID 8192；其发行包元数据中未发现 FastAPI、Uvicorn、Pydantic、SQLAlchemy、Alembic、psutil、requests、PyArrow、PyYAML，不能直接作为完整后端环境。原项目已安装 Python 3.14.5 / PyArrow 23.0.1，完整记录见 [工具链](evidence/d22_01/windows-and-toolchain.json) 和 [系统 Python 调查](evidence/d22_01/system-python-probe.json)。没有安装或升级。

未来只能在获准后，按审阅清单使用普通用户可信工具链准备现有固定版本依赖及产物，逐文件登记来源/版本/SHA、检查实际标签和 Low 写入拒绝。不要整体复制仓库，也不要直接继承原 Low SACL。复制旧 Low 可写源码的字节并不能自动证明代码可信，须核对审阅基线与摘要。

## 4. 最小恢复方案及架构影响

1. **优先找回原 pin 对应 EXE**，按 SHA256 证明字节一致，不按文件名或版本猜测。保留原绑定和数据路径。
2. 若找不回，负责人可单独决定是否授权精确重绑；当前仅有[具体提案](evidence/d22_01/binding-change-proposal.json)，未执行。旧 pin → 当前候选 debug pin，保留原 DPAPI 密钥、SID、workspace/version。该批准不含 Owner 登记、政策、来源或业务写入。
3. 原 [d22_fix_rebind.py](../../../scripts/d22_fix_rebind.py) 是历史一次性脚本：其 OLD_EXE 已不匹配当前封套 pin，还有受保护的备份与审计路径。**不能直接重跑、删除历史备份或放宽检查**。若获准需独立方案、原件比较、专属备份/审计及合成故障回滚验证。
4. 保留原 D22 工作区 `data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1`；新运行目录只承载经过检查的代码/依赖/产物。不能把原 launcher 直接复制过去运行：其 ROOT 派生数据库路径，[d22_environment.code_sha](../../../scripts/d22_environment.py) 还绑定代码和政策，必须审查显式原路径接线及摘要契约，禁止制造新权威或盲目更新政策。
5. 新目录必须验证有效 DACL、MIC、重解析点、实际 Python/GUI Token 和 Low 写入拒绝。如果需要修改安全描述符，先提交范围/影响/回滚，等待批准。原工作区和身份数据的 Low 可写性也是剩余信任风险，不能声称只保护 EXE 就已保护全部可信数据。
6. 启动前另行明确原库会话/运行记录写入边界；不擅自绕过会话、不复制后改 authority_path。批准后才验收 `Explorer → CMD → 可信 Python → 原工作区后端健康 → 原绑定 EXE → 本人原 Owner 入口`。

详见 [runtime-plan.json](evidence/d22_01/runtime-plan.json)。没有建立新 Worker、身份系统、账本或目标数据库；本轮没有生产架构变更。

## 5. T01—T12 验收矩阵

| 编号 | 项目 | 状态 | 本轮证据与限制 |
| --- | --- | --- | --- |
| T01 | Explorer 双击 | BLOCKED | 新可信目录未部署，没有真实 GUI 验收 |
| T02 | CMD 链路 | BLOCKED | 原 batch 引号/路径仅静态核验；完整新链 NOT RUN |
| T03 | Python Medium | CONDITIONAL | 普通用户系统 Python 实测 8192；D22 后端完整环境未建立 |
| T04 | EXE Medium | BLOCKED | 当前 EXE 文件继承 Low，未启动；新产物 NOT RUN |
| T05 | 安全检查有效 | PASS | 原阈值未变；实际 Low 拒绝位于 provision 前 |
| T06 | Low 拒绝 | PASS | 实际 RID 4096、exit 1，原始错误保留 |
| T07 | 原数据库绑定 | PASS | D22 7库与 DEV_LOCAL 6库只读路径/完整性核查，摘要不变 |
| T08 | DPAPI/SID | PASS | 实际当前用户解密和原路径/SID校验；不是凭据认证或新 Owner 授权 |
| T09 | Owner Host | BLOCKED | 原封套保持；已查现存 EXE 均不能满足原 pin |
| T10 | API 健康 | BLOCKED | NOT RUN；启动会涉及原 Management 写入，不能冒充通过 |
| T11 | 关闭/重启 | BLOCKED | 完整运行链 NOT RUN |
| T12 | DEV_LOCAL 独立启动 | BLOCKED | 代码/配置/数据库保护已核验，实际启动 NOT RUN |

12 项仅按编号计数：**4 PASS / 1 CONDITIONAL / 7 BLOCKED**。实际执行范围另见 [机器可读矩阵](evidence/d22_01/acceptance-matrix.json)。不把静态检查、历史 GUI 成绩、覆盖门禁或只读数据库数量加成“原生启动通过”。

## 6. 首次失败、复核及必要文档验证

- `readonly-checks-01`：审计辅助脚本误查 `objects.type`，实际列为 `kind`，exit 1。只发生只读查询，没有业务缺陷修复或数据库修改。[首次日志](evidence/d22_01/readonly-checks-01.txt) 保留。
- `readonly-checks-02`：只修正本轮新辅助脚本列名，13库 quick_check=`ok`、外键违规=0、路径绑定一致、前后 SHA 一致；[复核日志](evidence/d22_01/readonly-checks-02.txt) 独立保存。已成功的实际 Low 负向证据复用，未覆盖或重复累计。
- `register-01`：原索引生成器直接写 INDEX 返回 OSError 22，[首次日志](evidence/d22_01/register-01.txt) 保留。未改生成器或安全设置；将原 renderer 产生的精确新增行通过文件编辑工具写入，再以完整文本相等核验，[register-02](evidence/d22_01/register-02.txt) 通过。不是第二套索引或手改派生内容。
- 文档目录、链接、功能覆盖门禁执行记录见 [commands.json](evidence/d22_01/commands.json) 及 [交付验证](evidence/d22_01/validation.json)。只变更本任务报告需求映射和索引摘要；不提升原业务/UI/API/授权/E2E状态。
- 本轮没有业务代码修改，不执行无关历史全套回归，不请求凭据，不运行真实 Owner 或 Provider。

## 7. 数据、身份与历史保护

独立 [基线](evidence/d22_01/baseline.json) 冻结 4141 份既有非敏感文件和 298 份既有数据库摘要；继承并重验保护组：499 保护文件、39 路径基线、31 原数据库、3 迁移副本、68 原生文件、756 生产 PyArrow 文件、571 字体资产。组之间可能重叠，不合计为独立文件数；历史文档按既有批准的迁移证明核验，不重新签署基线。

[只读数据库结果](evidence/d22_01/database-readonly-check.json) 使用 `mode=ro&immutable=1` 和 query_only；确认无非空 WAL 后查询，不构造 Store、不迁移、不 checkpoint。D22 未发现 owner_identity 或生效政策，原 3 项 owner_challenge 保留；DEV_LOCAL 原 `reserved` Usage 1 条保留，不释放、不重新计量。

最终摘要、历史文件保护、原 Host、分支/HEAD/暂存索引复核见 [final-integrity.json](evidence/d22_01/final-integrity.json)。原 SID/密钥未输出，未生成 Owner 会话、未触发 Windows 凭据交互，未访问来源/API、未做正式写入。

## 8. 文件、API、配置及 Git

- 新增本报告和 `docs/acceptance/d-series/evidence/d22_01/` 内独立审计文件，准确逐文件路径/用途/SHA 见 [delivery-manifest.json](evidence/d22_01/delivery-manifest.json)。未新增第二份正式正文。
- 修改仅限 `docs/acceptance/catalog.json`、`docs/acceptance/INDEX.md`、`docs/coverage/features.json` 及原生成器产出的受影响目录文件，最终实际列表及前后 SHA 见交付清单。不手改派生矩阵。
- 受影响既有功能：`GOVERNANCE-SINGLE-OWNER`、`WORKER-AUTHORITY`、`WORKER-RUNTIME`、`WORKSPACE-DEVELOPMENT`、`COVERAGE-GOVERNANCE`；只登记审阅和阻断，不提升功能完成状态。
- 业务源代码、启动脚本、配置、生产依赖/锁文件、API、Schema、数据库、安全描述符、字体及历史验收正文均无本轮改动；无文件移动/删除。
- 开始时 `main` / 上述 HEAD，已有 **56 个 tracked 修改、1101 个 untracked、暂存为空**，均视为受保护资产。本轮只追加文档/证据，不清理既有成果。结束状态、增加文件清单和暂存索引 SHA 见最终完整性与交付清单；未执行 git add/commit/push。

## 9. 回滚方案与停止条件

本轮未部署或变更绑定，无运行环境回滚可执行，原 DEV_LOCAL 原样保留。新增审计证据不删除。

未来若批准独立运行环境，先保留完整来源/目标清单，停止其自有进程后仅撤回获准的新运行产物，不动原库或唯一数据。若另批准重绑，必须有独立原封套备份、并发比较和审计；必要时只恢复同一原加密封套并校验上述 SHA，原 pin 会再次拒绝新 EXE。**绝不能用旧数据库快照抹除新消费、UNKNOWN、Run 或业务事实。**任何 SID/密钥/原路径、政策摘要或权限契约变化超出精确批准即停止。

## 10. 最终结论与本人下一步

**D22-01：BLOCKED，不能宣布可信运行环境重建完成。**Low 根因和安全拒绝已验证；原 DPAPI/SID/数据库得到保护，但原 EXE pin 不匹配和原库运行写入边界尚未解决。没有请求负责人输入密码/PIN，也没有用静态检查代替 GUI 验收。

需要负责人选择：优先找回 SHA 为 `0cdb46cd…` 的原 EXE；若无法取得，再审阅并明确批准 [精确重绑提案](evidence/d22_01/binding-change-proposal.json)。这是任务自身对 Owner 绑定变更的明确批准要求，并非普通命令审批。后续还需明确启动所需的原库会话/运行记录写入范围，不能将重绑批准扩大为业务写入批准。

绑定和可信产物验收完成后，才由本人通过普通 Explorer 在原可信入口完成原生凭据验证；当前尚不应重复双击或运行历史重绑脚本。本轮停止，不启动 LRI-03、不做 ACRA、正式 Owner 授权、正式目标写入或 Git 提交。
