# GLOBAL-LEADS-ACCELERATION-06｜企业唯一 Owner 与 D22 旧入口退役

2026-11-24（北京时间）。**专项结论 BLOCKED。** DEV_LOCAL 的现有唯一 Owner 与当前 Windows 用户匹配。D22 服务端本地登记及续验已在源码停用，跨工作区可信授权尚未接通。真实来源审核和执行未发生。[核验记录](evidence/global_leads_acceleration_06/verification.json) · [原专项](GLOBAL-LEADS-ACCELERATION-05_ACCEPTANCE_REPORT.md)

## 身份作用域和旧入口

DEV_LOCAL 保持原身份记录、员工 UUID 和会话。只读查询确认 1 条有效身份记录，使用当前 Windows 登录 SID 在内存计算既有工作区绑定并比对成功，查询时有 1 个未撤销且未过期的会话。未读取连接 Token，未重新登记。D22 实际库仍有 0 条 Owner identity、policy 和 decision；这不影响 DEV_LOCAL 唯一 Owner 存在性。

D22 的目标角色为 `legacy_internal_execution_workspace`。实际代码在 D22 现有 API/Worker 组合根禁用本地身份操作；旧客户端即使发来有效宿主 HMAC，`enroll`、`reauth` 的 Challenge 和 Apply 仍在任何身份、Challenge 或决定写入前返回 403。默认运行时行为及 DEV_LOCAL 启动链保持原样。旧桌面包和主桌面统一授权 UI 本轮未变更，D22 没有启动。现有 D22 新业务决定仍取决于原政策和执行门禁。

## 跨工作区协议与可信执行

现有 D22 `HostBinding` 的 HMAC 密钥经工作区绑定的 DPAPI 封套加载，本地 Session、政策和决定通过 D22 Management 的记录验证。DEV_LOCAL 的 Windows Owner 使用其本地账户绑定与会话，当前没有能由 D22 独立验证的签发方。向 D22 提交 DEV_LOCAL 的 UUID、会话或任一侧宿主 HMAC 均无法建立所需的信任链。

拟议协议采用独立签发用途的非对称签名凭证。DEV_LOCAL 主桌面的可信本地签发组件验证当前 Windows 用户、已登记 Owner、有效且新鲜的会话和当前可信 EXE 后，由负责人分别确认或拒绝 `source_review`、`seal` 和 `worker_execution`。D22 只在经批准的可信配置中固定签发公钥、签发方和当前企业 Owner 引用。签发私钥留在 DEV_LOCAL 的 Windows 受保护存储。该信任配置、签发器、验证器及 UI 接线均 **NOT RUN／未部署**。

每个凭证的版本化签名范围包括签发方、Owner 引用、Windows 身份绑定、目标工作区、Management/Worker/leads 数据库绑定及 Worker authority ID、唯一操作 ID、动作、决定、原 Pending ID/Revision、原文件和投影摘要、来源权利和用途、政策及源码摘要、签发时间、到期时间及目标 Challenge。D22 在可信启动验证后重算绑定；在本地 Management 事务内原子消费 Challenge 并写入审计、单项决定和回执，重放只可查询原回执。执行阶段仍须重读有效决定与当前绑定，使用原 UsageLedger、BusinessIngress、Target Receipt 和 Checkpoint。UNKNOWN 使用原操作查询和恢复。需先评审当前 `_ensure_owner`、`validate_policy`、`validate_decision` 及 Worker guard 的凭证路径，再接收外部决定。

当前固定 EXE 的 SHA256 为 `893de9c3…`，与原 Host 同一封套历史 pin `0cdb46cd…` 不符。可信执行 **BLOCKED**。如须精确重绑，应先确认可信候选的绝对路径、SHA256、执行完整性与 ACL/MIC，验证原封套与数据库绑定，备份并单独批准仅更新 EXE pin，保留 SID、工作区、原密钥及记录。当前封套未解密，启动、签发方绑定和重绑均未执行。[历史可信启动预检](../platform/OWNER-RESTORE-PREFLIGHT_ACCEPTANCE_REPORT.md)

## ACRA 与验收结果

核验当时原保留期限尚有约 35 小时 41 分钟，截止为 **2026-11-25 12:04:38.076735（北京时间）**。原件 45,802,100 字节及 SHA256、原 Pending `7a19d2d5-013a-4d61-9885-bc42ddd7bda4` revision 0、三条记录投影与登记相符。目标保持原隔离 A，CSV 未复制或重新下载。仍限 SG / sg_acra、Local Company、Primary SSIC 23951、有效公司状态，只有 `company_name` 可作业务事实。禁用地址和个人信息导入、工厂推断、自动转客户或 CRM 以及未获准导出。外部 HTTP 0 次，费用 0。真实来源权利确认 **BLOCKED**，真实签署、封存、Worker 执行和回读 **NOT RUN**。到期即停止使用，期限未延长。

| 验收项 | 结果 |
| --- | --- |
| DEV_LOCAL 唯一身份及当前 Windows 用户比对 | PASS，只读证据 |
| D22 签名请求拒绝本地登记和续验 | PASS，隔离测试；现场运行 NOT RUN |
| 合法跨工作区授权、签名及 Windows 用户、目标、过期、重放、源码、政策、来源、动作边界 | BLOCKED，可信签发方和验证接线未建立。现有本地约束由原回归覆盖 |
| 原 Worker、UsageLedger、Target Receipt、幂等及 UNKNOWN | PASS，隔离回归；真实业务执行 NOT RUN |
| 正式库、DEV_LOCAL 与 D22 保护，分支、HEAD、暂存区 | 核对详见机器记录 |

重跑 GLOBAL-05 的 41 项测试并增加 2 项入口回归。首次红测证实旧路径会发出 Challenge，随后通过现有离线拦截器运行回归。[首次失败](evidence/global_leads_acceleration_06/retirement-red.xml) · [最终 JUnit](evidence/global_leads_acceleration_06/regression.xml)

业务改动限 [D22 组合根](../../../scripts/d22_environment.py)、[OwnerRuntime](../../../src/verdantrock_leads/management/owner_runtime.py) 与[定向测试](../../../tests/test_d22_owner_runtime.py)。没有数据库 Schema、前端包或配置变更。功能 `GOVERNANCE-SINGLE-OWNER` 增加本任务追溯，原生产和端到端状态保留。工作区未提交、未推送。
