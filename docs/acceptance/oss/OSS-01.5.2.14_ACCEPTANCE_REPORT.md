# OSS-01.5.2.14｜DEV_LOCAL ACRA C 隔离库装配与 Windows 原生验收

2026-11-27（北京时间）。**CONDITIONAL。实际隔离库装配和候选 API 接线通过。Windows 新 EXE 已通过安全启动、原生合成复核及重开验收。真实候选读写 BLOCKED，真实 ACRA 采集 NOT EVALUATED。**

| 验收项目 | 结论 |
| --- | --- |
| 候选库和协议库 | PASS。`acra-c-review-v1` 位于实际 DEV_LOCAL，候选 `acra_candidate0001`，协议 `acra_batch0003`。候选、观察、回执和协议调用均为零。两库完整性和外键检查通过，UEN 唯一索引存在，重开通过。 |
| 历史库与备份 | PASS。原 `0007` 候选目标在只读核验时为空，使用 SQLite backup API 保存一致备份，并用逻辑转储校验。原 `acra_batch0002` 协议库存有 1 个任务、3 个授权和 6 条调用，原文件保留，未迁移或复制其历史数据。 |
| 原身份与隔离绑定 | PASS。指针、工作区清单、Management `bound_path`、Worker `authority_path` 及 Authority 匹配。原 Windows Owner 会话通过后端和新 EXE 验证。新版库路径、数据库标识和 SHA256 绑定同一工作区，API 重启后重新验证。 |
| RightsGrant 与留存 | BLOCKED。两份历史范围匹配 SG、C、九字段和三项筛选，审阅有效期均已结束，也未绑定新版库。新版库无当前权利修订或可批准的留存截止。到期拒读、DPAPI 和清理通过合成回归。 |
| 实际本机 API | PASS。Owner 空列表 `200`，匿名 `401`，未获权利的候选详情 `403 acra_candidate_rights_unverified`。`SAFE_START / WORKER_DISABLED`、Scheduler 和真实网络关闭。真实接收、详情和复核保持关闭，普通任务入口无授权变化。 |
| Windows 原生 | PASS，限本轮范围。新 EXE 在原 Owner 会话下打开工作台和候选页，独立合成库验证列表、九字段详情、摘要、理由、提交和撤销。两个操作的服务端回执写入合成库。关闭后用默认安全模式重开，原 Owner 正常识别，实际候选页显示空列表。 |
| 旧功能 | PARTIAL。原生工作台和线索导航可达。SAFE_START 的精简路由未装配普通线索、CRM、研发等统计，页面观察到 `502 contract_mismatch`。未启动可执行 Worker 的运行模式验证这些旧业务功能。 |
| 候选事务、回执和恢复 | PASS，限合成范围。重测多记录、合法表头零记录、回滚、提交后恢复、UNKNOWN、重查、原调用结算和防重复。拒绝及待补充的落库和筛选、幂等、过期拒读和留存在自动化中验证。跨库继续使用原回执对账。 |
| 真实采集与授权 | 采集 NOT EVALUATED，执行授权 NOT ISSUED。真实 ACRA 外部 HTTP、下载、业务 Run、Worker 执行、预留与扣费、正式企业库和 CRM 写入均为零。 |

## 启动、产物及回退

从项目根目录运行 `desktop\scripts\launch-windows-dev.cmd safe-start`。依次打开 **线索采集 → 线索数据库 → ACRA C 隔离候选**。当前实际候选列表为空，原生及实际 API 验收已完成，负责人无需重复登录或操作。版本化产物在 `desktop/artifacts/windows/dev-local/oss-01.5.2.14/verdantrock-desktop.exe`。原 EXE 保留，启动配置仅切换 `desktop_path` 和 `desktop_sha256`。关闭窗口后，从项目根目录运行 `.\.venv\Scripts\python.exe -B scripts\dev_acra_c_review.py --restore-desktop-profile` 可回退原路径及指纹。备份与新版 EXE 同目录。回退链已在隔离环境验证。

实际候选与协议侧库装配通过后仍保持封闭。未来真实试点须按已批准数据范围核实 RightsGrant、有效期限和来源额度，再审阅限定到这对隔离库的单次接收配置与独立执行授权。真实发送和 Worker 接收开关保持关闭。

## 证据

- [机器核验](../../oss/evidence/oss_01_5_0214/verification.json) · [试点预检](../../oss/evidence/oss_01_5_0214/pilot-preflight.json) · [数据库快照](../../oss/evidence/oss_01_5_0214/database-snapshot.json)
- [RightsGrant 与留存](../../oss/evidence/oss_01_5_0214/rights-retention-verification.json) · [Windows 原生与回执](../../oss/evidence/oss_01_5_0214/desktop-native-verification.json)
- [回归 JUnit](../../oss/evidence/oss_01_5_0214/regression.xml) · [首次失败](../../oss/evidence/oss_01_5_0214/initial-failure.xml) · [变更与保护核验](../../oss/evidence/oss_01_5_0214/file-changes.json)

覆盖功能 `ACRA-C-ISOLATED-REVIEW`。84 项 Python、136 项 Node、51 项 Rust 测试通过。保留实现前模块缺失、工作区夹具未导入，以及夹具检查误将其他分片目录行纳入 C 分片验证的失败记录。修复后完成复测。旧 EXE、Owner、Session、Worker 权威及历史账本、D22、正式库和既有验收文件按前后 SHA256 对照保护。Git HEAD 与暂存区未变。
