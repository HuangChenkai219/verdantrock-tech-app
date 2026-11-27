# OSS-01.5.2.7｜ACRA C 分片真实采集前置条件与新执行计划

2026-11-24（Asia/Shanghai），DEV_LOCAL，分支 `main`，基线 `da99f8f4b417526aad25c5ca9f50497db986fe94`。**前置准备和隔离验证 PASS，真实执行 BLOCKED。** 本轮真实 API 请求、CSV 下载、真实 Run、真实候选和人工复核写入均为 0。未签发新授权，未启动真实 Worker、Scheduler 或全局 Recover。[机器核验](../../oss/evidence/oss_01_5_027/verification.json)

## 1. 到期清理已接入

复用 `prune_expired`，接入受控 Metadata 入口、下载入口及定向 Worker。入口先校验 DEV_LOCAL、当前 Owner 和已批准的协议库绑定。Worker 在授权核验后、协议预约和发送前执行清理。普通桌面启动路径、其他 Provider 和 Scheduler 无需执行维护。

封套位于已绑定 ACRA 协议库同级的 `acra-c-file-evidence`。只处理 UUID 规范文件名，校验封套执行 ID 和 C 分片身份。删除前通过 DPAPI 校验到期字段的完整性，维护流程不提供正文。到期判断沿用范围截止和字段权利中较早的时间，证据读入本身仍在截止时拒绝。未到期、无关文件、历史报告和审计继续保留。清理完成或失败均记录执行时间、删除数量和安全错误码，清理或审计写入失败即停止发送。本轮只在隔离环境运行维护，实机绑定目录核查时尚不存在。[环境核验](../../oss/evidence/oss_01_5_027/readiness-verification.json)

## 2. Owner、新计划和范围核验

已验证当前 Windows 用户与原 DEV_LOCAL Owner `31d5cc98-770e-4e9d-ae15-114c393627d8` 匹配，原会话有效，Worker Authority 对应 DEV_LOCAL 数据库。当前预览具有独立 Plan ID、Execution ID 和 Owner Scope Hash，Worker TaskSpec 重新计算并列入执行审阅决定。若同一日生成的 TaskSpec 与历史规格相同，TaskSpec Hash 可以相同。Owner Scope Hash 绑定本次标识、字段、来源权利、预算和版本参考，从而区分两次执行。

新计划保持 SG、ACRA C、Local Company、Live Company、Primary SSIC 23951、固定九字段、2 MiB、20 行。仅限公司内部研究、线索发现与人工复核。单一 Owner 的一次范围确认会沿用现有事务产生独立来源权利、数据范围和执行范围三条决定。此次交付的是可供确认的 JSON 预览，未在实机创建计划或写入三项决定。预览最多有效 24 小时，以覆盖 UTC 预算换日，真实 Metadata 和下载的单次授权仍分别使用现有五分钟和十分钟有效期。留存仍受原已审上限 2026-12-24 13:55:39（Asia/Shanghai）及字段许可限制。[执行与授权预览](../../oss/evidence/oss_01_5_027/execution-plan-preview.json) · [Scope Hash 核验](../../oss/evidence/oss_01_5_027/scope-hash-verification.json)

使用原始归档 Metadata 重新计算了 53 列完整 Schema 和九字段投影，并比对 DEV_LOCAL 中的不可变历史快照及绑定。历史官方更新时间为 2026-11-16 10:11:01（Asia/Shanghai），历史独立 Dataset Version 为未提供。这些数据是新执行的结构兼容参考。新执行仍须经自己的一次官方 Metadata GET、独立账本行和新快照绑定。新返回的更新时间锁定后用于下载前复核。历史 Metadata、CSV、消耗和审计 48 均不作为本次证据或授权。

## 3. 真实入口与账本

新预览已接入现有 Owner 窗口、Metadata 入口和下载入口。范围批准后使用专用禁用计划和新快照，现有审批记录及 Worker Authority 继续决定实际发送。Worker 只领取指定 ID，从自己的 Metadata 记录确认剩余 4 次 API，再按预算执行业务调用。已拒绝的历史协议任务保留。如果新快照显示官方数据仍为同一更新时间，独立获准的执行得到自己的协议任务，使用新授权与新账本，历史任务不重新进入执行。

| 类型 | 新计划上限 | 实际预留 | 实际 HTTP 响应 | 预览余量 |
| --- | ---: | ---: | ---: | ---: |
| API（首次 Metadata 1、Initiate 1、Poll 2、下载前 Metadata 1） | 5 | 0 | 0 | 5 |
| 文件 GET | 1 | 0 | 0 | 1 |

请求间隔至少 13 秒，费用 0，自动重试、全局恢复和重复下载均关闭。历史执行余额 API 1、文件 0，审计 48 已过期。只读核验时，现有 Metadata 入口的来源级 UTC 日额度已经使用 5/5。最早可在北京时间 2026-11-25 08:00 换日后重新核对实际可用额度，保留来源级保护。[预算与账本预览](../../oss/evidence/oss_01_5_027/budget-ledger-preview.json)

## 4. 验证与隔离边界

109 项独立隔离回归通过，覆盖 DPAPI 读回及 SHA256、有效和到期封套、到期字段篡改、非法路径、幂等清理、清理失败后零预约、单 Owner 三项审阅、两个范围摘要、新旧账本和同版协议任务隔离、定向领取、失败留证、整批回滚及 UEN 去重。新执行在模拟合法 CSV 成功时进入原候选暂存及人工复核。实机只读下载预检以 `acra_pilot_plan_required` 停止，符合新计划仅作为预览的状态。真实候选入库及人工复核仍待后续试点验证，上轮 588 字节文件的实际拒绝原因继续为 **NOT EVALUATED**。[回归记录](../../oss/evidence/oss_01_5_027/regression.xml) · [历史诊断](OSS-01.5.2.6_ACCEPTANCE_REPORT.md)

保留正式数据库、D22、DEV_LOCAL Owner 和 Session、历史队列、Usage ID 1、已锁版本及原始证据。相关功能仅更新前置能力与证据，正式采集权限和真实验收不升级。核对受保护文件、历史 DB 行、Git HEAD、暂存区和现有未提交状态，未提交、未推送。[文件变更与保护清单](../../oss/evidence/oss_01_5_027/file-changes.json)

## 5. 真实试点启动条件

1. 当前 DEV_LOCAL Owner 会话仍有效，来源级 UTC 日额度可用，待审预览和字段权利尚未到期。
2. 负责人通过现有 Windows 入口审阅此 JSON。使用 `scripts/dev_acra_c_readiness.py review --proposal <JSON>` 记录一次范围审阅及三条决定。
3. 另行确认本次唯一 Metadata GET。使用 `scripts/dev_acra_c_metadata.py --proposal <JSON>` 获取新快照；身份、结构或时间信息不足时停止。若首次发现或见到响应失败，保留结果，不重发。
4. 下载前运行 `scripts/dev_acra_c_download.py --preflight --proposal <JSON>`，确认新快照、当次消耗、剩余预算、权利和清理边界。负责人随后才能通过同一下载入口明确批准单次定向执行。
5. 验证 CSV、原始留证摘要、候选及人工复核回执。出现结构漂移、清理失败、超限或不确定状态时保留回执并停止。
