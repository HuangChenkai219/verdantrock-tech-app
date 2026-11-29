# 单人开发与 Windows 运行政策

生效日：2026-11-09。适用于绿磐科技内部软件的 Windows 开发。正式发行仍待负责人批准。已接受的 ADR 及 `single_owner_governance.v1` 保持原适用范围。

## 运行模式与数据边界

| 模式 | 入口和身份 | 存储及授权 |
| --- | --- | --- |
| `DEV_LOCAL` | 双击 `desktop/scripts/launch-windows-dev.cmd`。本机开发 API 以 Windows 登录用户识别唯一 DEV_LOCAL Owner，沿用原开发 admin UUID。SG/MY 合成执行通过原有内部执行身份，仅供采集控制使用。 | 初始化后复用独立的线索、OSM、CRM、研发及管理工作区。Worker 处理合成运行并受原委托约束，旧队列保留只读，真实来源与业务入库保持关闭。 |
| `DEV_REAL_SOURCE` | 使用对应 Provider 的现有受控接收或经批准的试验入口。先确认独立外部凭据、许可、适用范围及额度。 | 独立来源隔离接收区保存来源、许可、质量与审计。每次运行绑定授权及数据版本。仅在现行权限和已实现执行入口都满足时重复使用常设授权。旧单次许可沿用原义。 |
| `BUSINESS_CONTROLLED` | 原有受控服务。开发阶段只使用 DEV_LOCAL 管理开发 Owner。正式业务入口和部署须按原批准流程确定。 | 真实封存、Worker 业务写入、销售资格和客户转换各有独立准入。使用原事务、幂等、去重、回滚、审计和撤权。正式数据库与发布保持既有授权边界。 |

三个名称描述入口、身份、存储和授权的组合。默认启动器只识别 `config/windows_dev.json` 的 `DEV_LOCAL`，不接受真实模式或工作区参数。历史工作区不会自动接纳、标记或升级。调度、联网和正式写入继续由服务端实际装配、有效授权和权限决定。

## Windows 启动与构建

日常只使用一个 DEV_LOCAL 主窗口及 `desktop/scripts/launch-windows-dev.cmd`。无参数默认 SAFE_START，`worker-enabled` 是显式隔离开发模式。系统设置 → 线索采集包含 ACRA C 数据使用权审阅，原生确认仍由 Windows 提供。历史 `launch-d*.ps1` 等脚本用于追溯或专项隔离验收。活动 EXE 由现有配置的路径与 SHA256 决定。新版通过安全启动验证后切换，上一版及其配置快照作为回退依据。

双击 `desktop/scripts/launch-windows-dev.cmd`。启动器验证项目 Python、开发 EXE 的 SHA256、所属工作区和监听进程，再检查本机 API、lead/Worker 契约和 DEV_LOCAL Owner 管理会话。可见桌面窗口出现后结束启动检查。最后一次启动记录位于 `data/test_tmp/windows-dev-launch.json`，所属 API 和 Worker 日志继续由原工作区管理器保存。关闭窗口后后台可复用。仅调试后台时运行 `./.venv/Scripts/python.exe -I -X utf8 scripts/windows_dev.py --prepare-only`。

使用同一入口的 `normal` 参数可打开 `DEV_LOCAL_NORMAL`。该模式要求已绑定的本机工作区与原 Owner，并接通正式线索准入、企业评分设置和 CRM 线索转换。数据权利、准入条件及负责人主动转换仍分别校验。`safe-start` 显式关闭自动调度宿主。`worker-enabled` 继续用于隔离测试。正常模式仅在已单独配置并取得授权时执行 ACRA 调度，安装及启动过程无需注册 Windows 登录任务。

D24 合成配置继续使用原 Worker。日常启动器在原默认委托自然到期后为新合成任务续发同范围委托，外部请求及费用上限为零。手工撤销继续有效，已有任务保留原委托、运行和回执。关闭自动只阻止后续自动时隙；停止任务和查询旧运行从采集任务页进入。

日常启动器按 `config/windows_dev.json` 中的路径及 SHA256 加载 `desktop/artifacts/windows/dev-local/verdantrock-desktop.exe`。重建时沿用项目 Tauri `--debug --no-bundle`，在独立目录构建并完成原生验收后再更新开发包及摘要。[原生构建与启动验收](../acceptance/platform/OWNER-DEV-BOOTSTRAP-NATIVE-PACKAGE_ACCEPTANCE_REPORT.md)

D22 的 `RID 4096` 已追到工作区继承的 Low 文件标签。Explorer 即使是 Medium，低标签 Python 或 EXE 仍会以 Low 运行。`DEV_LOCAL` 允许原隔离上下文打开应用，因为该配置不装配真实 Owner。涉及真实身份的构建，应由本人在正常 Windows 用户上下文下，从已审阅源码和可信依赖在普通用户受保护位置构建。记录 EXE 摘要和完整性，按既有宿主契约处理绑定，再由本人验证凭据。普通用户构建位置须与 Low 可写的开发目录分离。仅当受信单个产物确实需要更正标签并通过变更审查时，才考虑最小范围变更。

## 单一管理员体验

DEV_LOCAL 首次启动先备份本地 Management 数据库，使用当前 Windows TokenUser 派生的工作区绑定登记 Owner，并沿用原 admin 的 UUID 和本地管理权限。后续启动校验相同 Windows 用户，复用或按原规则签发有期限的会话，并自动进入工作台。显式注销会撤销当前会话，保留退出状态直至关闭窗口并用日常入口重开。[首次登记验收](../acceptance/platform/OWNER-DEV-BOOTSTRAP_ACCEPTANCE_REPORT.md) · [原生验收](../acceptance/platform/OWNER-DEV-BOOTSTRAP-NATIVE-PACKAGE_ACCEPTANCE_REPORT.md)

D22 状态为 `LEGACY_RETIRED / READ_ONLY_ARCHIVE`。保留原目录、数据库、Host、EXE 和审计。旧入口提示使用 DEV_LOCAL，历史记录通过只读核验访问。开发工作区之间不建设跨工作区签发通道。Owner 身份、来源权利、具体执行授权、预算及实际执行分别验证。[GLOBAL-07 验收](../acceptance/global-leads/GLOBAL-LEADS-ACCELERATION-07_ACCEPTANCE_REPORT.md)

## 常设来源授权设计

以 ADR-0003、架构契约与现有授权账本为权威。新的真实常设授权沿用现有审批和 Worker 权限链，授予某个范围内的重复执行权。每项提案包含以下数据，审批前保持草案状态。

| 字段组 | 要求 |
| --- | --- |
| 来源和用途 | Provider、明确产品与数据集、可用端点、国家/地区、行业、用途、版本发现或锁定策略 |
| 权利证据 | 当前 RightsGrant 及审阅修订、外部法律或许可与合同引用、处理字段和持久化字段分别列出、保留期和署名要求、凭据或订阅验证引用 |
| 预算与节流 | 总调用量、每日及每次上限、费用上限、并发槽位、最小间隔、执行次数、必要的页数及字节上限 |
| 生命周期 | 有效起止、负责人及权限、作用域摘要、不可变修订、批准与撤销事件、权限/许可/端点/字段/版本变化后的复审条件 |

有效授权按原 Worker 运行 ID、授权修订和幂等键复用。每次外部调用前检查当前许可、授权状态和 RBAC，按原账本原子预留共享额度和并发。撤销、过期、超额或条件漂移停止受影响的外部执行，离线开发继续。真实执行端仍需 Provider 适配、当前凭据和正式准入。本轮只明确设计，未签发常设授权，未启用外部采集。

## 开发节奏

- 日常改动只执行受影响模块测试、相关构建及必要的启动或安全检查。覆盖状态只在实际能力、证据或检查映射变化时更新。
- 中型任务集中开发，统一更新唯一 `docs/coverage/features.json`，生成派生矩阵和一份简明摘要。
- 大阶段集中运行受影响集成验收，以真实状态、受保护资料完整性和对应证据写一份统一报告。未受影响且仍适用的历史验收可引用其范围。
- 非关键阻塞记录根因、影响和恢复条件，继续不受影响的工作。真实身份、来源许可、正式写入和数据完整性门禁按原契约验收。涉及已接受 ADR 或安全契约变更时，先列出差异、迁移步骤与影响，由负责人按原程序决定。
