# OSS-01.5.4｜全球线索自动化采集控制与异常恢复验收

**阶段结论为 CONDITIONAL。** 定向对账、实际常设授权、真实手动采集和主窗口开启期间的一次 Scheduler 定时执行已通过。线上重试、真实暂停与恢复及关窗后后台运行尚未验证。详细结果见[脱敏核验记录](../../oss/evidence/oss_01_5_04/verification.json)。

## Others 原执行定向对账

实际 DEV_LOCAL 只读核验确认，原 Others 批次有 4 次预留和 3 次结算。前置 Metadata、Initiate 和 Poll 分别返回 200、201、201。文件 GET 遇 `read_timeout`，无 HTTP 状态，无文件完成检查点、Snapshot 或候选回执。Owner 在统一 Windows 主窗口确认后，原执行落盘为 `closed_unresolved`，结果仍为 `UNKNOWN`。Worker 保留原队列、请求键、4 次预留、3 次结算和诊断证据。该对账操作没有发送请求，也没有释放预算。复测使用独立执行键。

## 常设授权及执行边界

- 沿用现有 Windows Owner、Management、Worker、UsageLedger 和实际 ACRA 隔离库。权威常设修订独立于交互 Session 和每个任务的委派键，按每次预留和交付校验原权利、授权期限、费用及目标库。撤销通过不可变修订终止后续准入。
- 已登记 27 个数据集。当前 A、C、Others 有显式 Metadata 类型配置。每次发起仍须有效的数据权利及执行范围，其余保持未准入。分片通过相同 Router、字段、CSV、证据和候选事务规则。全国覆盖未评估。
- 常设试点最多 30 日，数据权利提前到期时以较早截止为准。每子任务最多 5 次 API 和 1 次文件 GET，共享 30 次内部 UTC 日预算，0 费用。固定原九字段、上限 20 条及 2 MiB。所有 ACRA 列入同一账本的请求继续遵守至少 13 秒起始间隔、滚动 10 秒最多 2 次和滚动 60 秒最多 5 次。官方日额度未证实。[官方限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits) · [下载协议](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [来源许可](https://data.gov.sg/open-data-licence)
- 手动开始和自动计划开关分别管理。自动默认关闭，调度复用 Worker 日历、时区和稳定日槽键。默认跟随主窗口。Owner 可明确选择窗口关闭后保留同一启动器后台进程。显式 SAFE_START 禁用自动调度，应用未注册 Windows 开机项目。关闭自动会阻止后续调度，当前子任务按检查点收尾。
- 只对确认返回 HTTP 502、503 或 504 的首次前置 Metadata 有界重试一次，先结算原请求，再用原执行另行预留一次。重试占用一个 Poll 名额。429 使用同一账本记录和共享冷却，等待 `Retry-After`，无法确定冷却期限时停止。未知发送、文件下载、权限撤销和已提交事务均保持禁止自动重试。

## 分层验证

受影响的功能登记包括 `ACRA-BATCH`、`SOURCE-ACRA`、`WORKER-AUTHORITY`、`WORKER-RUNTIME`、`WORKER-RESUME` 和 `WORKER-BUDGET`。

| 项目 | 结果 |
| --- | --- |
| Windows 原生启动 | 原启动器装配新 EXE 并进入原 Owner 工作台，重新打开后读回常设授权。原版本留作回退。 |
| 常设授权 | 原生确认已落盘，绑定有效 A、C、Others 数据权利。 |
| 手动一键采集 | 自动采集关闭时从主窗口发起，只选 Others。无需逐次审批。5 次请求已结算，生成实际文件检查点、`observed_metadata_stable` 快照和 SourceReceipt，合法零记录 CandidateReceipt 已提交。 |
| Scheduler 实际触发 | Owner 在原生窗口启用 2026-11-29 北京时间 17:54 的 Others 计划，使用主窗口运行模式。Worker 记录 `schedule`，执行完成并结算 5 次请求，生成独立的 `observed_metadata_stable` 快照、SourceReceipt 和已提交的合法零记录 CandidateReceipt。验收后通过主窗口关闭自动采集，读回确认自动运行与后台运行均关闭，保留常设授权。 |
| 数据保护 | 历史 Usage 全部保留。正式企业库、CRM、OSM、历史 ACRA 及原候选回执和复核检查一致。 |
| 隔离覆盖 | 131 项定向 Python 测试、32 项 Python 兼容回归、14 项 Node 测试、53 项 Rust 测试通过。另通过 19 项文档治理测试和功能覆盖检查。 |

两次真实批次共结算 10 次请求，费用为 0，内部 UTC 日账本读回为已用 10 次、剩余 20 次。A、C 没有重复采集。两个合法零记录回执证明交付链路完成，来源查询总量及全国覆盖仍未确认。本次无新增企业供人工复核。定向终结能力只接入本次已核验的原 Others 待对账执行，证据不足的其他运行继续保留待对账。实时暂停、恢复、停止、线上重试及关窗后持续后台运行未作真实验证。当前自动授权最多每日一轮，未接入 Windows 开机启动。
