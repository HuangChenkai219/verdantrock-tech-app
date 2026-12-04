# 开发交接

更新于 2026-12-04（北京时间）。本文件记录最新可恢复检查点。历史实施、长期规划和正式验收分别查阅 [项目总基线](../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[项目规则](../AGENTS.md) 和 [正式验收索引](acceptance/INDEX.md)。

## 当前任务

**OSS-01.5.5-LIVE · BLOCKED。** 已验收首个新加坡 ACRA 企业与 OSM 场所关联、双评分、正式线索及 CRM 转换。现阶段推进 ACRA 规模化、Overture 地点、应用内官网补全和日常自动化。正式结项和其他国家扩展仍待批准。见 [当前验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md) 和 [实测机器证据](oss/evidence/oss_01_5_05_live/live-business-continuation.json)。

## 工作区和运行检查点

| 项目 | 已核验状态 |
| --- | --- |
| 项目与身份 | `D:\Thoma\Codex files\verdantrock-tech-app`，GitHub `HuangChenkai219/verdantrock-tech-app`，继续使用原有 Windows 主窗口、Owner、Worker Authority 和账本。 |
| 已验证 Git 基线 | 本次开发从 `main` 的 `a8563f263bf23be58530a37497535cd573433c19` 开始。当前交接对应 `git log -1 -- docs/HANDOVER.md`。接管时核对 `git status --short`、`git log -1` 与远程引用。 |
| 工作区变更 | 本次接手基线为 `aebde0a60ff8a52dc1e5d40de19799dbfafc6ca9`。最新已验证检查点以 `git log -1 -- docs/HANDOVER.md` 为准。原未跟踪历史资料留在工作区。 |
| Windows | R9 已从统一入口启动并重开，`DEV_LOCAL_NORMAL`，可核验 R8 回退包已保留。[Windows 配置](../config/windows_dev.json) 记录指纹。调度宿主运行，自动采集关闭、后台关闭、Windows 登录启动未登记。原生工作台读回 5 条登记候选、1 条正式线索及 1 条已转为客户的线索。 |
| 地图实际状态 | OSM 真实场所已验收。Overture 第一次和第三次执行已定向终结，原 UNKNOWN 和请求额度均保留。第二次完整页脚后的 Schema 原因仍为 UNKNOWN。第三次在末段 HTTP 响应前连接重置，实际接收 1,572,876 字节，零费用、无地点写入。该 UTC 日已预留 24 次。 |
| ACRA 实际状态 | 原常设授权覆盖 A、B、C、Others。B 首次超出 30 秒本机时限，原执行已保守终结。第二、三次均完整接收 2,407,981 字节并留有指纹。第二次在次行业代码及描述配对处停止；第三次越过该检查，随后因 `primary_ssic_description` 需内容复核而结束。两次均无新增 UNKNOWN 或业务写入。2026-12-04 UTC 日已用 12/30，行业事务保持 4/27，P 身份事务单列。 |
| 本轮测试 | Overture 传输及 Parquet 45 项、ACRA 宽投影与调度合并测试 57 项、R9 Rust 56 项分别通过。历史精确试点 3 项断言失败已在未修改基线重现。工作台按[当前验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md)的批次核对。 |
| 业务阻塞 | 原 P 权利及 Owner 业务去向审阅已核对。真实 OSM 场所和登记证据形成 1 条正式线索，负责人完成 1 次 CRM 转换。原回执与重启后的本机 API 均确认同一企业、一个客户及一条有效关联。应用内真实官网采集待独立来源与字段权。结项继续 BLOCKED。[当前脱敏证据](oss/evidence/oss_01_5_05_live/live-business-continuation.json) |

## 接管顺序

1. 对照 [现行规则](../AGENTS.md) 与上述正式验收。确认上一会话已退出写入阶段，再核对 Git、本机进程、Worker 租约、来源权利、数据保留期、批次和待对账请求。沿用未结束事务的原执行 ID。
2. 在统一窗口读取 3 个场所的地图投影，核对新版从场所进入企业关联。现有记录缺独立证明时保持待复核。
3. 保留 B 的已提交零行回执。复用已复核的 P 候选、原快照和现有 OSM 地点建议，不再请求同一企业登记记录。多行业 Filtered Download 组合已接入统一窗口，新增范围仍待集中审阅。九字段宽范围继续核实行范围、容量和完整性。
4. 复用已提交的 P 正式线索和 CRM 关系。官网须独立确认来源权、留存及 Worker 范围。B 宽投影后续先核实主行业描述需要复核的内容类别及权利。已终结的两条 UNKNOWN 保留原历史及计量。新的读取须复核 UTC 账本、真实范围及原生批复。后台与 Windows 登录启动在 Owner 明确启用后实测。
5. 继续在原任务报告补充实际结果，更新本检查点并核对待提交内容。凭据、Owner Session、签名 URL、数据库、真实原文和敏感审计留在受控目录。账号缺插件时优先使用项目已有工具。
