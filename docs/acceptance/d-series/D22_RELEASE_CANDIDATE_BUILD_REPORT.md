# D22 Release 候选构建与可信产物准备验收报告

- 任务标识：`D22-RELEASE-CANDIDATE`；日期：2026-11-18。
- 工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。
- Git：`main` / `da99f8f4b417526aad25c5ca9f50497db986fe94`。
- **最终结论：BLOCKED。构建工具完整性预检不满足本轮硬性条件，未运行构建，没有生成 Release EXE 或实际候选 SHA256。**

## 1. 目标与授权边界

依据 [D22-03 验收](D22-03_ACCEPTANCE_REPORT.md) 和 [可信运行方案](D22-03_TRUSTED_RUNTIME_PLAN.md)，本轮只允许隔离冻结输入、审查现有工具并在条件满足时离线构建；不授权重绑、MIC/ACL 变更、可信运行环境启用、原七库/Owner/Worker/来源动作或 Git 提交。

负责人明确要求：“任何构建工具如果存在 Low 标签、来源无法核验或执行权限边界不明确，不得直接运行”；“如果无法证明构建环境符合要求，立即标记 BLOCKED”。本轮发现该条件后，停止所有构建工具执行，不用提权、重标记、复制工具或联网补包绕过。

## 2. 实际环境预检

使用系统只读安全查询，随后仅以 `D:\Python\python.exe -I -S -B` 执行本轮审计代码。该解释器文件未观察到显式 Low，审计进程仍继承当前 **RID 4096**；它只作诊断，不是已合格的构建进程。`-I -S` 避免导入原 `.venv`、user site 或 `.pth`。复用的历史审计/归档代码先核对既有 SHA，未导入未核验的 npm、Rust、Tauri 或生产后端依赖。

| 对象 | 本轮实际证据 | 结论 |
| --- | --- | --- |
| 当前进程 | RID 4096（Low） | BLOCKED：不作为普通 Medium 构建上下文 |
| 原 `.venv\Scripts\python.exe` | 继承 Low | 不执行，包括本轮文档测试也不使用它 |
| 系统 Python | `D:\Python\python.exe`；审计实际 Python 3.14.5 | 仅诊断；不能代替整个构建链合格 |
| Node | `C:\Program Files\nodejs\node.exe`，记录实际 SHA/描述符，未观察到显式 Low | 来源/运行闭包未完成接受；本轮不运行版本或构建命令 |
| npm | 系统 npm.cmd/npm-cli.js；package JSON 声明 11.13.0 | 静态元数据，CLI NOT RUN |
| Rust/Cargo | `.desktop-tools\rustup\toolchains\stable-x86_64-pc-windows-msvc\bin\rustc.exe/cargo.exe` | 明确继承 Low；版本/帮助/编译命令均 NOT RUN |
| Tauri | 原本地 wrapper、JS、Win32 原生 binding | 均明确继承 Low；package JSON 声明 2.12.3，不等于 CLI 实测或来源终审 |
| MSVC/SDK | 已定位 cl.exe、link.exe、rc.exe | 明确继承 Low；不执行 |

共检查13个具体工具文件，9项发现显式 Low。每项路径、大小、完整 SHA256、脱敏 DACL、MIC、存在状态和版本证据类型见 [preflight.json](evidence/d22_release_candidate/preflight.json)。未重复运行 D22-03 的版本探针，历史版本没有被记作本轮运行结果。

**阻断编号：**BUILD-IL-01 当前 Low 上下文；BUILD-IL-02 Rust/Cargo/Tauri/MSVC 等工具文件 Low；BUILD-SOURCE-01 工具/依赖完整来源和离线闭包尚未取得足够证据。没有据“缓存目录存在”宣称可离线构建。

## 3. 已冻结的实际源码输入

独立、只供审阅的源码数据快照：

`D:\Thoma\Codex files\verdantrock-tech-app\.pytest-tmp\d22-release-candidate\inputs-01`

冻结 **503 个源文件/构建声明**：182 个前端/原生构建相关输入，其余为后端与脚本连续性资料；52个输入处于修改、未跟踪或其他非 clean 状态。逐文件比较“原文件 → 快照 → 原文件”三次 SHA 一致，没有只用 HEAD 代替实际源码。

包含实际 desktop/src/public、Rust源码/图标/能力与权限声明、Cargo.toml/lock、package.json/lock、前端配置、实际 Python 源码和相关脚本。没有复制 node_modules、Cargo 执行闭包、原 `.venv`、数据库/DPAPI/.env、原 dist 或 target。必要的未跟踪应用源码按真实文件纳入；排除缓存、重解析文件及敏感配置范围。

这是**数据冻结，不是已通过审查的执行环境**。快照位于原 Low 工作区下，不执行其中任何构建入口；工具与依赖闭包并未冻结为可执行输入，因此不能宣布“完整构建输入全部通过”。详见 [D22_RELEASE_BUILD_INPUT_MANIFEST.json](evidence/d22_release_candidate/D22_RELEASE_BUILD_INPUT_MANIFEST.json)。

## 4. 依赖、Hook 和离线能力

- Cargo.lock 登记413项包，package-lock登记137项；记录版本、声明来源、Cargo checksum/npm integrity，不冒充实际缓存二进制的验证结果。
- Cargo registry cache/src、npm-cache 和 node_modules 目录实际存在；完整性、缓存闭包充分性、原生工具链来源接受均未完成，状态 BLOCKED / NOT RUN。
- `beforeBuildCommand` 为原 `npm run build`，实际脚本为 `tsc -b && vite build`；开发入口是 Vite `127.0.0.1:1420`，不是 Release 证明。
- Cargo.toml 存在 `custom-protocol = ["tauri/custom-protocol"]`；这是静态定义，实际 custom-protocol/Release 构建确认 NOT RUN。
- 拟命令仍为 `tauri build --no-bundle --features custom-protocol -- --locked --offline` 和 `CARGO_NET_OFFLINE=true`。受 Low 阻断，CLI 参数兼容性帮助探针、前端 Hook、Cargo 编译均未执行。

完整记录：[D22_RELEASE_DEPENDENCY_PROVENANCE.json](evidence/d22_release_candidate/D22_RELEASE_DEPENDENCY_PROVENANCE.json)。本轮没有安装、升级、下载或启用网络，也没有修改生产锁文件或 PyArrow 版本。

## 5. 构建与候选核验结果

| 项目 | 状态 | 实际结果 |
| --- | --- | --- |
| 实际应用源码数据冻结 | PASS（数据范围） | 503份原/快照摘要一致；不是可信执行资格 |
| 全部工具安全/来源准入 | BLOCKED | 明确 Low 与来源/闭包缺口 |
| 第一次离线构建 | NOT RUN | 前置检查拒绝，未调用任何编译器或 CLI |
| 第二快照重复构建 | NOT RUN | 第一次未运行，不建立无意义第二次构建 |
| Release EXE 存在 | BLOCKED | 没有产物 |
| 实际完整 SHA256 及双方法复核 | NOT RUN | 没有文件可计算；不填历史或预期摘要 |
| PE/Release/custom-protocol 核验 | NOT RUN | 没有产物 |
| 候选 MIC/DACL/外部引用核验 | NOT RUN | 没有候选可核验；不继承旧 Debug 的检查结果 |
| 字节级可重复构建 | NOT RUN | 不分析不存在的两份产物，不虚报一致 |

[D22_RELEASE_BUILD_LOG_01.txt](evidence/d22_release_candidate/D22_RELEASE_BUILD_LOG_01.txt) 是**明确的未执行记录**，不是伪造的编译日志或编译失败。没有生成 LOG_02。[SHA256 文件](evidence/d22_release_candidate/D22_RELEASE_CANDIDATE_SHA256.txt) 明确写“未生成，摘要不可用”，不包含伪候选摘要。[产物完整性](evidence/d22_release_candidate/D22_RELEASE_ARTIFACT_INTEGRITY.json) 中 candidate/sha256 为 null。

## 6. 与 D22-03 的差异及后续精确重绑输入

| D22-03 预期 | 本轮实际 |
| --- | --- |
| 受保护离线构建上下文 | 当前上下文及主要工具仍 Low；未擅自修复或替换 |
| 专用 Release EXE 和真实 SHA | 均未生成，继续 BLOCKED |
| 受保护源码/依赖闭包 | 仅冻结应用源码数据；执行闭包未获准入 |
| 固定可信布局/原生预检接线 | `d22_trusted_layout.py`、`d22_exact_rebind.py`、`trusted_runtime.rs` 仍未实施。本轮不擅自增加；普通 Release 构建也不能自动证明这些运行防护已存在 |
| ACL/MIC、原目录身份、原七库/DPAPI 保护方案 | 只读继承原提案；没有应用任何变更，也没有启用可信目录 |

后续必须先解决明确的构建环境阻断。不能仅把现有 Low 工具换路径便宣布来源/边界通过；工具链准备及任何安全描述符变更需要单独范围，本轮不实施。已有合格替代工具也必须先证明其来源、安全属性和离线闭包，不自动搜索或下载安装。

最终重绑审阅包仍缺：真实 Release 文件、双方式 SHA、实际构建日志/完整输入与工具依赖闭包、PE与标签证据，以及专用运行预检接线的实际验收。原宿主摘要和旧 pin 继续有效；没有理由批准更换绑定字段。重绑、启动管理写入和真实 Owner/来源动作仍需各自明确授权。

## 7. 文档检查、完整性与 Git

实际开始为 main / 上述 HEAD，已有56个 tracked修改、1402个 untracked；创建本轮审计脚本后基线记录1403，暂存为空。与任务引用的1365不同，差异来自已完成 D22-03 的后续交付；没有切换、清理或覆盖成果。

本轮基线冻结4442份既有非敏感工作区文件和298份数据库摘要，并继承499保护文件、39路径、31原库、3副本、68原生文件、756生产PyArrow文件、571字体资产。原 Host、原七库、原源码/锁文件、已有 Debug EXE 和前端 dist 保护结果见 [最终完整性](evidence/d22_release_candidate/final-integrity.json)。没有执行任何会写原 target/dist 的构建命令；不宣称逐字节重哈希了整个历史 target 树。

文档归档、链接、原索引生成一致性使用已核验源码和系统 Python 标准库检查。**完整动态功能 inventory/pytest 门禁 NOT RUN**：不为运行文档门禁而调用 Low `.venv` 或导入未核验的生产依赖。只复用前序未变化的 UI/API 清单作确定性文档渲染，并新核验其源码指纹和本轮需求文档；不将历史 inventory/测试标记为本轮重测。原历史 check-result 保持原样，不当作本轮通过证据。

唯一正式报告在本目录，原 catalog/INDEX及必要需求目录更新，不修改检查器、不降低标准、不创建第二套索引。准确新增/修改路径及SHA见 [D22_RELEASE_DELIVERY_MANIFEST.json](evidence/d22_release_candidate/D22_RELEASE_DELIVERY_MANIFEST.json)。快照503份文件也登记，虽被Git忽略仍核验其完整性。

实际未执行的测试不写PASS；没有编译首次失败可伪造。首次预检BLOCKED和后续只读证据分别保留于 [command-results.json](evidence/d22_release_candidate/command-results.json)。没有源代码/授权/依赖/数据库/ACL/MIC变更、服务启动、真实请求、Git暂存/提交/推送。

文档辅助渲染首次 `document-derive-01` 因把 `template/` 逻辑路径错误映射到项目根而失败，原日志保留；仅修正本轮辅助工具到既有 `TEMPLATE` 路径，复核通过。没有修改原生成器或门禁，也没有把该错误记成编译失败。

## 8. 最终结论与停止

**候选构建未通过：BLOCKED。实际 EXE：无；实际候选 SHA256：无。**

本轮完成了构建前安全审查、实际源码数据冻结和阻断归档，没有获得可信候选产物。需负责人审阅工具链与构建上下文阻断，再决定安全准备范围；不能将本报告当成运行工具、改标签、重绑或启动的许可。

本轮停止，不自动恢复 D22、不自动重绑、不部署候选、不修改原数据或授权，也不自动启动后续任务。
