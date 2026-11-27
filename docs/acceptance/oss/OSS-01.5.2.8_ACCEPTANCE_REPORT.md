# OSS-01.5.2.8｜ACRA C 单次执行最终核验

2026-11-25（Asia/Shanghai）。**配置核验通过，真实启动 BLOCKED。** 复用 DEV_LOCAL Owner、有效 Session、Worker Authority、Plan ID 和 Execution ID。北京时间 00:05 实机核验时，距用户指定的 08:00 来源额度复核窗口尚早。当前 UTC 日额度未查询。现有窗口内未进行 Owner 范围审批、Metadata GET 或 CSV 下载。[机器核验](../../oss/evidence/oss_01_5_028/verification.json)

## 一次性执行与摘要

`DailySchedule.every_days=1` 是 Worker 共享 TaskSpec 的结构字段。试点计划始终禁用，不能通过通用接口启用、绑定常设授权或排队。成功完成单次专项授权后，现有入口只可为指定 Execution ID 建立一个手动 Run；定向调用不经过 Scheduler 或全局 Recover。共享授权模型的基类提供字段结构，实际下载使用仅允许一个 Run 的 `AcraCDownloadAuthorization`，且从不绑定到这个禁用计划的可循环授权位置。

将单次手动、计划禁用、无日程、无常设批准、无全局恢复和 Metadata 最早执行时间写入 Owner 执行范围并由 Worker 核验。补入数据去向后重新计算 Owner Scope SHA256；TaskSpec 按当前模型重算，内容未变，因此摘要相同。原执行 `a5e6646c-6dc9-57a9-a5ed-162faf736fc5` 和计划 `b76882b9-6cad-5edc-9462-28014d09ed77` 保留，修订预览有效至北京时间 2026-11-25 23:34:58。原 .27 预览作为历史证据保留，规范化范围校验要求使用本次修订版。[修订执行预览](../../oss/evidence/oss_01_5_028/execution-plan-preview.json) · [Scope Hash 核验](../../oss/evidence/oss_01_5_028/scope-hash-verification.json)

## 九字段与持久化边界

| 来源字段 | 经正式批准后的持久化范围 |
| --- | --- |
| `uen` | 隔离候选身份键及来源观察 |
| `entity_name` | 隔离候选名称及来源观察；映射唯一业务事实字段 `company_name` |
| `entity_type_description` | 隔离观察和筛选依据 |
| `entity_status_description` | 隔离观察和筛选依据 |
| `registration_incorporation_date` | 隔离登记观察 |
| `primary_ssic_code` | 隔离登记观察和筛选依据 |
| `primary_ssic_description` | 隔离登记观察及人工复核参考 |
| `secondary_ssic_code` | 隔离登记观察 |
| `secondary_ssic_description` | 隔离登记观察及人工复核参考 |

这九个来源字段使用原有 `CandidateObservationRights.source_fields` 范围。常规 `RightsGrant.fields` 仍只有 `company_name`，用途仍限内部研究、线索发现和人工复核。CRM 写入、CSV 导出和第三方分发继续禁用。新修订版把字段去向纳入同一次 Owner 审阅。在获得实际授权前，无企业字段持久化。

CSV 原文先在内存检查精确 Header、行宽、最多 20 行和三项来源筛选，再允许 DPAPI 有期限留证。未知列、越界行、无法证明投影或筛选不符的原文只留长度、SHA256 和安全拒绝码。通过边界后仍先加密留证，再进行候选校验、UEN 去重和隔离事务。留存上限仍为北京时间 2026-12-24 13:55:39。原文有已接入的到期清理；隔离候选是持久化审阅数据，必须遵守同一批准范围，不能借封套清理视为候选库已经完成到期清理。

## 实机状态和最终闸口

已只读确认原 Windows Owner 和现有有效会话。新执行的计划、范围决定、Run、UsageLedger 和快照均未创建。当前早于北京时间 2026-11-25 08:00，新的 UTC 日来源额度为 **未核验**。08:00 后现有入口方可核验来源额度；不足时立即停止。当额度可用时，由负责人本人在原生窗口一次确认三项范围决定，再单独确认本次唯一 Metadata GET。窗口内没有批准就不发送。[预算账本](../../oss/evidence/oss_01_5_028/budget-ledger.json)

新增 Metadata 快照、官方更新时间和版本绑定为 **NOT RUN**。原历史快照仍仅用于结构比较。当前预算为 5 次 API、1 次文件 GET，已预留 0；首次 Metadata 成功后才可确认 4 次 API 和 1 次文件余量。Poll 最多两次，间隔至少 13 秒，零重试。当前下载预览卡在缺少新快照和 Scope Binding，实机 CSV 发送、候选及复核写入均为 0。[Metadata 状态](../../oss/evidence/oss_01_5_028/metadata-status.json) · [下载授权预览](../../oss/evidence/oss_01_5_028/download-authorization-preview.json)

10 项定向隔离测试通过，覆盖一次性、额度时间窗、同版本隔离与受控留证。[回归记录](../../oss/evidence/oss_01_5_028/regression.xml) · [数据库与 Git 保护核验](../../oss/evidence/oss_01_5_028/verification.json)。未提交或推送 Git。
