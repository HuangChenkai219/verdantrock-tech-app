# 开发交接

更新于 2026-12-05（北京时间）。本文件记录最新可恢复检查点。历史实施、长期规划和正式验收分别查阅 [项目总基线](../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[项目规则](../AGENTS.md) 和 [正式验收索引](acceptance/INDEX.md)。

## 当前任务

**OSS-01.5.5-LIVE · BLOCKED。** 已验收首个新加坡 ACRA 企业与 OSM 场所关联、双评分、正式线索及 CRM 转换。现阶段推进 ACRA 规模化、Overture 地点、应用内官网补全和日常自动化。正式结项和其他国家扩展仍待批准。见 [当前验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md) 和 [实测机器证据](oss/evidence/oss_01_5_05_live/live-business-continuation.json)。

## 工作区和运行检查点

| 项目 | 已核验状态 |
| --- | --- |
| 项目与身份 | `D:\Thoma\Codex files\verdantrock-tech-app`，GitHub `HuangChenkai219/verdantrock-tech-app`，继续使用原有 Windows 主窗口、Owner、Worker Authority 和账本。 |
| 已验证 Git 基线 | 本次开发从 `main` 的 `a8563f263bf23be58530a37497535cd573433c19` 开始。当前交接对应 `git log -1 -- docs/HANDOVER.md`。接管时核对 `git status --short`、`git log -1` 与远程引用。 |
| 工作区变更 | 本次接手基线为 `61ce04aa430278c4c5729983a1e2c22bf2d80328`。最新已验证检查点以 `git log -1 -- docs/HANDOVER.md` 为准。原未跟踪历史资料留在工作区。 |
| Windows | R9 已从统一入口启动并重开，`DEV_LOCAL_NORMAL`，可核验 R8 回退包已保留。[Windows 配置](../config/windows_dev.json) 记录指纹。调度宿主运行，自动采集关闭、后台关闭、Windows 登录启动未登记。原生工作台读回 5 条登记候选、1 条正式线索及 1 条已转为客户的线索。 |
| 地图实际状态 | OSM 真实场所已验收。Overture 第一次和第三次执行已定向终结，原 UNKNOWN 和请求预留继续保留。第二次真实 Schema 原因仍为 UNKNOWN。2026-12-04 UTC 实际预留 24 次是历史快照。本轮只验证授权列分段修复，零新增来源请求及地点。 |
| ACRA 实际状态 | 原常设授权覆盖 A、B、C、Others。B 第二、三次完整收到 2,407,981 字节并留下相同指纹。第三次结束于 `primary_ssic_description` 活动描述冲突，实际原值未知。宽投影已离线验证安全异常隔离和唯一命中统计，原文件没有合法持久副本。2026-12-04 UTC 日 12/30 为历史数据。最近实读 2026-12-05 UTC，ACRA 和 Overture 当日占用均为 0。已验收行业事务保持 4/27。 |
| 本轮测试 | 验证范围和独立测试批次见[正式验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md)。本轮未新增真实来源请求、业务写入或 Windows 启动授权。 |
| 业务阻塞 | 原 P 权利及 Owner 业务去向审阅已核对。真实 OSM 场所和登记证据形成 1 条正式线索，负责人完成 1 次 CRM 转换。原回执与重启后的本机 API 均确认同一企业、一个客户及一条有效关联。应用内真实官网采集待独立来源与字段权。结项继续 BLOCKED。[当前脱敏证据](oss/evidence/oss_01_5_05_live/live-business-continuation.json) |

## 集中交付续作

- `dabfce5` 已正常快进到 GitHub。最新变更状态以接管时 `git status --short` 与最新正式报告为准。集中交付规则已纳入 AGENTS.md。
- R10 已通过原统一入口的安全启动和正常启动验证，部署指纹见 [Windows 配置](../config/windows_dev.json)。R9 回退包完整。R10 工作台读回原 5 条候选、1 条正式线索及 1 个客户。B 分片候选事务在隔离环境通过候选、零命中和版本漂移验证。新原生入口复用同一 Owner 和账本，已打开集中审阅，合并 B 新增十九项主次行业权利与一次定向执行。候选仍受原当前权利及留存时限约束，原 CSV 无持久副本。UTC 2026-12-05 弹窗打开后的账本为 0/30，当时无未完结外部事务或候选写入决策。
- Overture 禁用列页脚统计有单独脱敏拒绝分类，历史真实根因仍为 UNKNOWN。历史自动计划在本地日期发生变化时按实际 UTC 时刻去重。正式线索分页仅复核本页，搜索筛选前批量读取来源。未给永久自动采集、后台或登录启动新增授权。

## 接管顺序

1. 对照 [现行规则](../AGENTS.md) 与上述正式验收。确认上一会话已退出写入阶段，再核对 Git、本机进程、Worker 租约、来源权利、数据保留期、批次和待对账请求。沿用未结束事务的原执行 ID。
2. 在统一窗口读取 3 个场所的地图投影，核对新版从场所进入企业关联。现有记录缺独立证明时保持待复核。
3. 保留 B 的已提交零行回执。复用已复核的 P 候选、原快照和现有 OSM 地点建议，不再请求同一企业登记记录。多行业 Filtered Download 组合已接入统一窗口，新增范围仍待集中审阅。九字段宽范围继续核实行范围、容量和完整性。
4. 复用已提交的 P 正式线索和 CRM 关系。官网须独立确认来源权、留存及 Worker 范围。B 宽投影的下一次真实验收需同时具备可核验范围、候选事务资格、有效预算及原执行授权。若需跨进程回放，还须独立核准加密留存用途和期限。Overture 历史 UNKNOWN 保留。后台与 Windows 登录启动在 Owner 明确启用后实测。
5. 继续在原任务报告补充实际结果，更新本检查点并核对待提交内容。凭据、Owner Session、签名 URL、数据库、真实原文和敏感审计留在受控目录。账号缺插件时优先使用项目已有工具。
