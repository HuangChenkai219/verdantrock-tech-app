# OSS-01.5.2.11｜ACRA 双阶段版本绑定架构设计验收

2026-11-26（Asia/Shanghai）。**设计与文档治理 PASS。业务实现、测试运行及真实采集 NOT EVALUATED。** 本轮落实负责人已确认的方案 C 和候选政策，交付 ADR-0007，状态 **Proposed**，等待架构审阅。没有修改业务代码或签发真实执行授权。[Proposed ADR](../../architecture/adr/0007-acra-c-observed-content-binding.md) · [实施蓝图](OSS-01.5.2.11_IMPLEMENTATION_BLUEPRINT.md) · [机器核验](../../oss/evidence/oss_01_5_0211/verification.json)

## 已完成的设计

| 事项 | 设计结论 |
| --- | --- |
| 现状核验 | .29 原始 HTTP 200 Metadata 为 12,865 字节和 53 列，已复算 SHA256，与历史证据一致。无独立 Dataset Version，现有严格入口因 `metadata_dataset_version_missing` 阻断。旧严格模式、授权、账本和失败记录原样保留。[.29 历史核验](../../oss/evidence/oss_01_5_029/verification.json) · [.10 官方能力调查](../OSS-01.5.2.10_ACRA_VERSION_BINDING_RESEARCH_ACCEPTANCE_REPORT.md) |
| 方案与可信度 | ACRA C 专用双阶段 Metadata、CSV SHA256 及不可变内部快照。`official_version` 须有官方版本和文件绑定证明。`observed_metadata_stable` 可在全部关卡通过后接收隔离候选。`content_snapshot_only` 和 `unavailable` 禁止接收。前后观测的一致性仅能描述观测窗口，无法证明源端原子绑定。 |
| 时序与预算 | 前置 Metadata → Initiate → 最多 2 次 Poll → 1 次文件 GET → 文件检查点和结算 → 后置 Metadata → 快照 → 候选事务。最坏 5 API + 1 文件，间隔 ≥13 秒，首尾 ≥65 秒，零自动重试。增加旧 Poll 后 Metadata 需 6 API + 1 文件和新批准。不复用 .29 余量。 |
| 快照与 Worker | 固定版本的规范化指纹、可空官方版本、一次性预观测锁、不可变最终绑定及独立候选回执。现有成功文件 GET 在非终态无法结算，蓝图定义受围栏的持久文件检查点、原 Usage 对账、冷启动和 UNKNOWN 不重发。 |
| 候选与复核 | 使用指定隔离库、九字段、Primary SSIC 23951、Local Company、Live Company、2 MiB、20 行，保留现有候选事务和复核队列。旧登记复核门面要求 CRM 权利，后续须接入隔离复核权限。复核不提升主档、CRM、工厂、制造或销售状态。 |
| Owner 和留存 | 复用唯一 DEV_LOCAL Windows Owner，一次审阅分别记录三项决定。新执行授权精确绑定来源用途、字段、Execution ID、两个 Scope、目标和预算。元数据与 CSV 分别按许可留存，CSV 复用 DPAPI 与到期拒读。 |
| 咨询 | 英文草稿已完成，覆盖发布身份、历史文件、下载原子性和更新时间一致性。未联系官方。[英文草稿](OSS-01.5.2.11_DATA_GOV_SG_INQUIRY_DRAFT.md) |

蓝图细化 A 架构模型、B 双阶段 Metadata、C Worker 检查点、D 候选复核、E 隔离和试点准备。各阶段明确改动、验收、测试及回滚，测试矩阵包含 Metadata 漂移、CSV 边界、故障窗口、预算、围栏、回执和到期保护。本轮仅查阅测试定义，未运行项目业务测试。

## 未决事项和下一阶段

- **NOT CONFIRMED**。公开历史版本下载、服务端同发布保证、共享 API／文件请求额度。未来真实执行前复核，官方回复不作为蓝图完成条件。
- **NOT EVALUATED**。持久检查点、候选零记录终态收据、隔离复核权限及候选到期访问限制需实施和故障注入验证。没有真实试点或新候选结果。
- **下一阶段建议为 OSS-01.5.2.12｜快照契约与文件检查点隔离实施**。先审阅 Proposed ADR，验证专用模式在合成传输下的前后观测、持久证据和 UNKNOWN 对账。后续真实请求或执行授权需独立批准。本轮停止。

## 文档核验与保护

正式报告、ADR 索引、验收目录、覆盖登记和本地链接已核验。为让现用 Proposed ADR 保留在项目既有 ADR 目录，仅在文档归档工具的现用文件登记表中新增精确文件项，未改变门禁判定或业务状态。相关功能为 `ACRA-BATCH`、`ACRA-FILTERED`、`SOURCE-ACRA`、`WORKER-AUTHORITY`、`COVERAGE-GOVERNANCE`。

Git 分支为 `main`，HEAD 和暂存区前后一致。六项 Accepted ADR、Architecture Baseline v1.0、受保护数据库、Owner、授权、历史验收和既有工作区成果通过前后文件核验。没有 SQLite 连接、迁移、Worker、Scheduler、真实 Run、全局 Recover、API 或文件 GET、真实额度消耗、Git 提交、推送或 Release。[检查清单、摘要与改动文件](../../oss/evidence/oss_01_5_0211/verification.json)
