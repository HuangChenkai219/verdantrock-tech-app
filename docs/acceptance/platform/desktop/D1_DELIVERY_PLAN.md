## 2026-10-20 D4整合交付

见[统一验收与遗留](../../d-series/D4_ACCEPTANCE.md)。持久工作区恢复、真实分模块工作台、系统资料/通知/会话及管理审计形成核心Windows隔离闭环；CRM CSV保存缺证等非核心项保留。D1/D2/D3历史结论与生产限制不扩大。Release仍Deferred / Pending Owner Approval；本轮停止，后续阶段待负责人决定。

## 2026-10-19 后续D3阶段状态（最新）

D2部分验收及遗留保留，负责人另行批准D3研发模块。核心Windows隔离闭环、原生资料版本/保存及限制见[D3统一报告](../../d-series/D3_ACCEPTANCE.md)，后续项见[D3问题清单](../../d-series/D3_OPEN_ISSUES.md)。唯一功能源及生成矩阵分别记录真实接线、分支证据、Mock、阻断与延期。当前停止待审；不授予生产或正式发行许可，Release继续Deferred / Pending Owner Approval。以下为历史计划。

## 2026-10-19 后续D2阶段状态（历史）

D1.5之后负责人另行批准D2客户管理及双向线索关联。新增独立CRM模块，复用身份/权限/审计/固定原生桥，主要Windows隔离业务闭环见[D2统一报告](../../d-series/D2_ACCEPTANCE.md)。合格来源正向原生关联及本机保存证据缺口明确登记，当前停止待审；不把D1历史批准或D2实现当生产准入。Release仍Deferred / Pending Owner Approval。以下D1历史计划不被改写。

## 2026-10-18 D1.5业务阶段最新状态

本轮D1.5-A/B/C为负责人新批准的线索查询/关系、来源规划和真实工作台功能补齐，[Windows统一验收](../../d-series/D1_5_ACCEPTANCE.md)列明已接、部分、阻断及未接线项，[遗留清单](../../d-series/D1_5_OPEN_ISSUES.md)继续追踪缺口。本轮结束停止待审。

历史表格中的“D1.5正式打包和跨平台发行”移为独立Release标识，继续Deferred / Pending Owner Approval，不是Cancelled；业务D1.5不触发发行。下文为保留的历史计划与验收时点，不能覆盖本节。

## 2026-10-18 最新D1.4-C统一交付

C2/C3连续开发与Windows统一隔离验收见[报告](../../d-series/D1_4C_ACCEPTANCE.md)。不以子阶段重复全量验收为前提；安全变化做针对性验证，最终统一取证与覆盖门禁。D1.5继续Deferred / Pending Owner Approval。以下为历史计划。

# D1 分阶段任务计划

2026-10-18 D1.4-C1完成（当前）：七类配置草稿及批量、版本审计/激活查询、幂等回执已通过 [Windows隔离验收](../../d-series/D1_4C1_ACCEPTANCE.md)。复用M3.1 Typed API与原组件；实际UUID/权限/版本由后端决定。没有发布或实际Worker配置变更。C2/C3未启动，本轮停止待审；Release继续Deferred / Pending Owner Approval。以下为先前阶段记录。

2026-10-18 D1.4-B恢复交付（当前）：[Windows隔离验收](../../d-series/D1_4B_ACCEPTANCE.md)通过有界Review导出、原生保存/取消、历史/回执/异常闭环，Sales资格不足保持关闭，reject/defer已补原生证据。EXPORT-*及相邻ID已按持续同步机制更新。当前停止等待审阅；D1.4-C只有准备清单，不自动开展。正式发行仍Deferred / Pending Owner Approval。以下“B在途/未实施”为原时点记录。

2026-10-18覆盖审计追加（当前）：[唯一功能目录及矩阵](../generated/FEATURE_MATRIX.md)、[逐控件记录](../../../coverage/CONTROL_MATRIX.csv)、[同步门禁](../../../coverage/SYNC_PROCESS.md) 已纳入后续D1验收规范。每个子任务列出受影响功能ID、服务端权限、真实回执证据、未覆盖及延期项，执行 `./scripts/check-feature-coverage.ps1`。A已验收范围不扩大；B已有后端在途改动/测试记录，但尚无桌面导出接线和原生验收。本轮只完成审计，不继续业务实施；后续归属见 [优先级](../generated/PRIORITIES.md)。下方“B未实施/下一阶段”保留其历史时点语义。Release仍Deferred / Pending Owner Approval。

2026-10-18实施追加：D1.4-A隔离人工复核、撤销与审计闭环已通过Windows技术验收，见 [报告](../../d-series/D1_4A_ACCEPTANCE.md)。D1.4其余范围/D1.4-B未实施，后续以负责人确定的有界任务为准；不自动启动。下方表格保留D1.4完整规划范围，不代表所有写操作已接线。

更新：2026-10-18，依据负责人最新开发/发行顺序。D1.1/D1.2 Windows 外壳与 D1.3 隔离只读集成已完成技术验收，保留 [外壳报告](../../d-series/D1_1_D1_2_ACCEPTANCE_REPORT.md)、[D1.3报告](../../d-series/D1_3_ACCEPTANCE.md) 的限定范围。Workbuddy 是正式视觉/交互基准，原目录不可覆盖；当前主环境为 Windows 长期本地开发。

| 阶段 | 有界实施 | 交付物与完成标准 | 依赖 |
|---|---|---|---|
| D1.1 模板审计与缺口分析（已完成） | 独立工作副本重建核对；62源文件/22页面及26截图基准 | 以既有验收报告为准，原模板不变，视觉差异留档 | 不重复设计或重新执行已完成审计 |
| D1.2 前端复用与桌面化（Windows已完成） | React/TS/CSS + Tauri2；路由/资源/窗口/最小权限 | 本机 EXE 实际运行，五导航与22页保留；macOS未验收 | D1.1；macOS不作为后续本机业务前置 |
| D1.3 M3 API和Python集成（隔离只读已完成） | 类型化client/ViewModel、固定GET桥、隔离API/独立Worker、连接与拒绝反馈 | 7条历史候选及证据、Worker合成状态、权限/断连/超时原生验收；无生产身份或真实采集 | 后续维护回归；不把Mock登录当API身份 |
| D1.4 页面功能映射与业务联调（下一开发阶段） | 在已接查询基础上，逐项接Review复核撤销/导出、计划/配置/审批等现有API | 先完成Windows本机线索业务闭环；实际回执、幂等/冲突/RBAC/预算拒绝，未接线显式Mock | D1.3；写入按具体业务范围隔离验证；不依赖正式安装器或macOS |
| D1.5 正式打包和跨平台发行（**Deferred / Pending Owner Approval**） | 移入Release：Windows正式安装器、macOS包与实机、签名/公证、自动更新、统一员工安装升级、最终发行兼容性 | 各平台独立实测、依赖/NOTICE与包安全审查；不是Cancelled，也不是Production Ready | 负责人明确批准恢复Release，并按届时功能/安全准入验收；不阻挡业务模块开发 |

## 最值得优先完成的下一项

**D1.4 线索模块业务联调**，接续已完成的 D1.3；具体准备见 [D1.4清单](../../d-series/D1_4_READINESS.md)。然后完善线索真实来源、地图、调度、配置、人工审核，再逐步推进 CRM、材料研发、工作台、设置。每个模块先形成 Windows 本机业务闭环，按依赖优化次序，不等待所有模块同时完成。本次仅更新计划，未实施 D1.4。

## 串行与可并行

当前串行主线：已完成基准/Windows宿主/隔离只读桥 → D1.4业务联调 → 线索能力完善 → 其他模块逐个闭环。Workbuddy UI/交互优化、Windows开发工具链和针对性回归贯穿全过程。正式Release是独立待批分支，不因完成D1.4自动启动。正式SSO/真实来源/生产部署仍按各自门槛推进；重大所有权/授权权威/部署变化先做架构影响评估，不改Accepted ADR原文。

工程组织沿用 desktop/src 下模块与薄ViewModel、Python模块化应用服务/公开API及独立Worker；共享DTO/身份/许可/预算能力不在页面重复实现。模块独立开发后逐步集成；跨分支共同契约先冻结，不复制预算权威。macOS准备不是当前常规任务；涉及路径用Path/平台API、用户数据与安装目录分离、进程只管理自身拥有者，平台特定依赖及macOS未验证项登记。

## Windows 长期开发模式

优先使用 Tauri 2 + React/Vite 热更新，Python 后端在独立终端/进程调试；连接到严格隔离副本及短时开发身份，真实 Provider 默认关闭。复用现有启动、测试和开发构建入口，命令见 [desktop/README](../../../../desktop/README.md#windows-长期开发约定)。必要时生成未签名本机开发 EXE，不要求每次改功能制作安装包，不将开发构建描述为正式发行。

每项功能按改动执行类型检查、契约/业务测试及必要原生端到端；数据/权限/授权/来源准入是硬约束，不因长期本机开发或Release延期放宽。

## 不阻断的延期

见 [DI登记册](../DEFERRED_ISSUES_REGISTER.md)：Overture定位、正式SSO、真实无人值守Provider、SG真实企业地点确认、地图显示服务、CRM/研发完整后端、部门完整工作流、通知推送/泛微、全球覆盖。保留所有页面/研究/Adapter与历史证据，延期不是删除功能。

新增证据复核/审批/审计入口优先融入现有抽屉/表格布局；需用户确认最小补充。不为了赶工默认全局admin、停身份、开放CORS或把演示额度写进真实Worker。一个未隔离P0即可阻止相关上线；能可靠隔离时仅关闭问题功能。

## M4-Production 后续门槛

正式身份/停用离职/会话撤销、真实来源/字段/地图许可、真实授权与唯一账本、有界真实调度、备份恢复/升级/部署/TLS/运维、桌面安装安全等另验。D1完成或READY_FOR_DESKTOP_SHELL都不是Production Ready。
