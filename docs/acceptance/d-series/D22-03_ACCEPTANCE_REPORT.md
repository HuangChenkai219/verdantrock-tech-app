# D22-03｜Owner 精确重绑定与可信运行环境恢复实施准备验收

- 日期：2026-11-18；工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。
- Git：`main` / `da99f8f4b417526aad25c5ca9f50497db986fe94`。
- **准备交付结论：CONDITIONAL。方案及边界已形成；实际重绑/可信运行执行资格仍 BLOCKED。**
- 关键未闭合输入：最终专用 Release EXE 尚未构建，**没有可批准的最终 SHA256**；新目录实际安全描述符/Low 隔离和原生启动也未实测。不能把批准本方案当成批准未知二进制或已经恢复启动。

## 1. 范围与实际完成

复用 D22-01 的 binding-change-proposal、runtime-plan、binding-verification、windows-and-toolchain、startup-write-surface，并继承 D22-02 已结束的找回结论。[D22-01](D22-01_ACCEPTANCE_REPORT.md)、[D22-02](D22-02_EXE_RECOVERY_ACCEPTANCE_REPORT.md) 历史 BLOCKED 不改。本轮没有重复搜索 EXE、Git 或归档。

实际工作：审阅原 DPAPI/Owner/native 绑定、固定路径、管理器子进程、数据库登录事务、Worker idle 分支和原生 Release 特例；对已知 Debug 候选做一次定点摘要复核；只读核查 D22 七库与描述符；形成三个可实施计划及精确标签提案。仅新增文档/审计证据及必要目录登记，没有实施运行环境或重绑代码。

交付：

1. [精确重绑方案](D22-03_EXACT_REBIND_PLAN.md)。
2. [可信运行环境方案](D22-03_TRUSTED_RUNTIME_PLAN.md)。
3. [正常启动写入清单](D22-03_STARTUP_WRITE_SCOPE.md)。
4. [本轮证据](evidence/d22_03/)、[源码及函数位置](evidence/d22_03/source-evidence.json)、[补充原生复用点](evidence/d22_03/source-evidence-additional.json)、[变更清单及 SHA](evidence/d22_03/delivery-manifest.json)。

## 2. 八项决策回答

| 问题 | 本轮确定的决定 |
| --- | --- |
| 具体选择哪个新 EXE | 选择专用离线 **Release + custom-protocol** 产物，拟路径 `D:\Thoma\VerdantRock-D22-Trusted\releases\d22-r001\desktop\verdantrock-desktop.exe`。现有 `893de9c3…` Debug 只保留为比较候选，不选作最终 pin。最终 SHA 尚未产生，不能伪填 |
| 为什么可以信任 | 当前没有候选可信资格 PASS。将以审阅的实际源码/锁/工具 SHA、离线构建日志、打包前端、实际 EXE SHA、Medium 保护及原生测试建立资格；不以同版本/历史构建日志/Low 文件复制自动证明 |
| 如何保留原身份和密钥 | 使用原 DPAPI、原 entropy 和同一用户，只改变一个明文字段；原 SID/key/workspace/version 逐项相等。当前真实 Owner 未登记，保留未登记，不补造 UUID或第二管理员 |
| 修改哪些字段 | 仅明文 `native_exe_sha256` 从原 `0cdb46cd…` 改为审阅后的实际完整新摘要；外层 protected_key 由原 DPAPI API重新加密，不直接编辑密文 |
| 如何建立可信环境 | 新受保护目录，冻结代码/依赖/配置、受控 Python bootstrap 和原生预检；原数据仍在原路径；固定文件身份并持有原目录句柄；不从原 Low 项目加载代码或任意 config，不递归改项目标签 |
| 哪些启动写入必要 | 原 Management 登录 challenges/sessions/audit，连接、登记、运行锁/日志/回执和新 WebView profile；**本次 Owner 启动不需要 Worker 数据库写入或任务轮询** |
| 一次性审批内容 | 实际候选 SHA/构建输入 manifest、原/新 pin、封套 CAS条件、固定可信目录、精确安全描述符清单、启动写入白名单、回滚与原生验收范围；未知 SHA不能作为最终批准对象 |
| 下一阶段怎样原生验收 | 普通 Explorer 新受保护入口，Medium Python/EXE、归属 API健康、Low/篡改拒绝、重启、原 Host/库/账本连续和 DEV_LOCAL独立。本人观察原凭据窗口可取消；真实登记/续验不自动包含在启动批准中 |

本轮没有在缺少可信构建边界时生成另一份“可信 EXE”，也不开展新的工具/开源项目调查。若负责人同意本方案，可先批准受控候选准备；取得实际 SHA 和最终描述符清单后再集中审阅实施包，随后可在一个中型任务内连续完成其余步骤，不逐命令审批。**这一步实际产物审阅不能被对构建配方的批准替代。**

## 3. 新确认的最小技术差异

### 原重绑工具不能原样重跑

`scripts/d22_fix_rebind.py` 是原未登记宿主的一次性工具，复用原 DPAPI、备份、审计、原子替换有价值。但其 OLD_EXE 已不匹配原 pin，且历史备份名称受保护；需要专属工具冻结新摘要、原封套版本、Owner 状态和原操作回执。在原数据锁内 CAS，不更改 Owner 状态机、预算或权限。

### 可信位置不等于可信加载链

原脚本 `ROOT` 同时参与源码、配置和数据库路径，不能整体复制后直接运行，否则可能创建/选择错误权威。新 layout 只将代码/依赖/静态配置移到受保护快照，原 D22 路径和 authority 保持。

原 Debug 源码允许本地 Vite 导航；原 `bridge::load_connection` 从环境变量读连接路径。专用 Release 关闭既有 Debug 特例，同时增加固定布局预检。复用 `exports::pin_parents` 的防目录替换句柄，不重新发明文件安全接口。Python 与子进程都必须走受保护 bootstrap，不能通过 `.pth`、旧 venv、原项目源码或 Low 配置恢复信任缺口。

### 原 idle 不代表 Worker 不执行

`d4_workspaces.internal_child → worker_child(initialize=False,idle=True)` 在 D18 标记下仍会 `.serve()`；`d18_environment.compose` 也使用默认 `bind=True`。所以不把原完整启动作为无业务副作用的管理动作。最小方案在原管理器增加固定 Owner API-only profile，复用 Worker 查询及现有 `bind=False`，不启动新 Worker，也不轮询原队列。

这些均是未来拟议修改，本轮没有修改相应源码。已有 Single Owner/RBAC/DPAPI/UNKNOWN/UsageLedger 契约不降低。

## 4. 实际验证与未执行项目

| 验证 | 状态 | 范围 |
| --- | --- | --- |
| 前序交付及输入复核 | PASS | 继承 D22-01/02，原封套摘要一致，无重复找回搜索 |
| 实际源码、构造器、事务及路径审阅 | PASS | [定位证据](evidence/d22_03/source-evidence.json)，另2个原生复用模块独立登记 |
| D22 七库只读状态 | PASS | immutable/query_only、quick_check=ok、前后 SHA相同；见 [原始结果](evidence/d22_03/current-d22-readonly.json) |
| 描述符调查与方案 | PASS（调查） | [原状态](evidence/d22_03/security-descriptors-before.json)、[拟变更](evidence/d22_03/security-change-proposal.json)，不表示隔离已通过 |
| 最终候选二进制来源及完整 SHA | BLOCKED | 本轮未构建；现有 Debug 不具备最终接管证明 |
| 离线候选构建/双次可重复构建 | NOT RUN | 没有构建、安装、部署或运行候选 |
| 重绑 CAS、故障注入和回滚 | NOT RUN | 本轮为设计；后续先做独立合成测试 |
| Low 对新目录写入/替换拒绝、Python/GUI Medium | NOT RUN | 新目录未创建，ACL/MIC未改 |
| 实际启动 SQL 白名单、API、GUI、重启 | NOT RUN | 未启动任何原服务或原库写入 |
| 文档/索引/链接、历史保护 | 见最终检查 | [命令记录](evidence/d22_03/command-results.json)、[最终完整性](evidence/d22_03/final-integrity.json) |

此前通过且未受影响的 Owner/RBAC/预算测试只引用，不计本轮重测。没有业务代码修改，不运行无关历史回归；非关键性能、发行和真实来源测试 NOT RUN。文档门禁不替代原生验收。

当前实际数据库仍无 `owner_identity` 和生效政策，原 Owner challenge=3；Management challenges=0、sessions=40、audit=62；Worker Run=14、Plan=9、Usage=0。没有把已有 fixture 员工当成真实 Owner。原密钥不解密、不重生，TokenUser只作脱敏指纹前后比较。

## 5. 文件、Git 与保护结果

开始时 `main` / 上述 HEAD，已有 56 个 tracked 修改、1364 个 untracked、暂存为空；独立基线创建辅助脚本后记录 untracked=1365，其中1个属于本轮。冻结 4404 份既有非敏感工作区文件和298份数据库摘要；不清理既有成果。

仅新增本任务4份 MD 及独立证据；更新原 catalog/INDEX/报告需求映射和原生成器的必要派生目录。准确新增/修改清单、前后 SHA、最终 Git 状态见 [交付清单](evidence/d22_03/delivery-manifest.json) 和 [保护记录](evidence/d22_03/final-integrity.json)。没有移动/删除文件，没有原启动器、业务代码、依赖锁、原数据库、DPAPI封套、SID或安全描述符变更，没有创建新可信运行目录。

沿用499保护文件、39路径、31原库、3副本、68原生文件、756生产PyArrow文件、571字体资产的原核验机制；不覆盖历史基线或 D22-01/02 证据。分支/HEAD/暂存索引及原有业务功能状态不变；不提交、不推送。

## 6. 回滚及最终决定

本轮没有实际变更运行状态，无宿主或环境回滚可执行。后续回滚仅针对本操作的封套/安全描述符/控制文件，须 CAS、停止自有服务和保留审计；禁止用数据库旧快照抹除新事实。恢复原 pin 会再次拒绝新 EXE，不能称为成功启动回退。

**D22-03 方案准备 CONDITIONAL；原重绑和可信启动仍 BLOCKED。** 已明确最低实施范围和授权界限，但最终 EXE 实物及 SHA、实际安全描述符预检、合成重绑/隔离测试尚未完成。不得将本报告自动当成已批准执行。

下一步由负责人审阅四份文档，决定是否批准候选构建和受控准备。得到具体产物后再集中确认精确实施包；无需第二管理员，不因每个命令重复审批。当前停止，不重绑、不部署、不启动 D22/DEV_LOCAL/API/Worker，不执行 Owner登记、ACRA或任何生产业务动作。
