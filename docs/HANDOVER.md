# 开发交接

更新于 2026-12-04（北京时间）。本文件记录最新可恢复检查点。历史实施、长期规划和正式验收分别查阅 [项目总基线](../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[项目规则](../AGENTS.md) 和 [正式验收索引](acceptance/INDEX.md)。

## 当前任务

**OSS-01.5.5-LIVE · BLOCKED。** 在新加坡扩大真实数据覆盖，取得至少一个可追溯的地点、企业、官网、正式线索及 CRM 闭环，并验证全分片和日常自动化。负责人已接受既有 OSM 文件接收、主要道路、首条场所入库和重启读回。全国业务结项及其他国家扩展仍待批准。原始结论见 [当前验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md) 和 [上一检查点机器证据](oss/evidence/oss_01_5_05_live/continuation.json)。

## 工作区和运行检查点

| 项目 | 已核验状态 |
| --- | --- |
| 项目与身份 | `D:\Thoma\Codex files\verdantrock-tech-app`，GitHub `HuangChenkai219/verdantrock-tech-app`，继续使用原有 Windows 主窗口、Owner、Worker Authority 和账本。 |
| 已验证 Git 基线 | 本次开发从 `main` 的 `a8563f263bf23be58530a37497535cd573433c19` 开始。当前交接对应 `git log -1 -- docs/HANDOVER.md`。接管时核对 `git status --short`、`git log -1` 与远程引用。 |
| 工作区变更 | 第二次 Overture 实际复测的 Git 基线为 `4c83946`。已验证检查点以 `git log -1 -- docs/HANDOVER.md` 为准。原未跟踪历史资料留在工作区。 |
| Windows | 装配版本 `oss-01.5.5-live-r8`，以 `DEV_LOCAL_NORMAL` 实际运行，原生审阅后启动第二次 Overture 复测。R7 回退包已核对，正式线索和客户曾在 R7 原生重启读回。[Windows 配置](../config/windows_dev.json) 记录当前指纹。本次没有改变自动采集、后台或登录启动配置。 |
| 地图实际状态 | OSM 真实场所及来源仍可读。Overture 首次执行结束于 `closed_unresolved`，原 4 次预留及 1 次 UNKNOWN 继续保留。独立复测结束于 `failed`，10 次请求全部结算，收到 1,636,000 字节，完整页脚指纹已提交。未达到列读取和地点写入阶段，费用为零，无新增待对账。复测详细失效原因保持 UNKNOWN。 |
| ACRA 实际状态 | 原常设范围继续有效。P 第四次定向核验结算 2 次且费用为零，生成重复记录的本次回执，唯一候选保留并于重启后读回。UTC 日账本占用 8，余额 22，无待对账。行业批次仍为 4/27，新增 ACRA 宽投影实际请求为 0。[本轮诊断与规模化证据](oss/evidence/oss_01_5_05_live/response-and-scale.json) |
| 本轮测试 | Overture Worker、传输和 Parquet 复测修复后，44 项隔离回归通过。上个检查点的 Worker、宽投影、Overture、官网字段与正式线索/CRM 回归另有 118 项通过。 |
| 业务阻塞 | 原 P 权利及 Owner 业务去向审阅已核对。真实 OSM 场所和登记证据形成 1 条正式线索，负责人完成 1 次 CRM 转换。原回执与重启后的本机 API 均确认同一企业、一个客户及一条有效关联。应用内真实官网采集待独立来源与字段权。结项继续 BLOCKED。[当前脱敏证据](oss/evidence/oss_01_5_05_live/live-business-continuation.json) |

## 接管顺序

1. 对照 [现行规则](../AGENTS.md) 与上述正式验收。确认上一会话已退出写入阶段，再核对 Git、本机进程、Worker 租约、来源权利、数据保留期、批次和待对账请求。沿用未结束事务的原执行 ID。
2. 在统一窗口读取 3 个场所的地图投影，核对新版从场所进入企业关联。现有记录缺独立证明时保持待复核。
3. 保留 B 的已提交零行回执。复用已复核的 P 候选、原快照和现有 OSM 地点建议，不再请求同一企业登记记录。多行业 Filtered Download 组合已接入统一窗口，新增范围仍待集中审阅。九字段宽范围继续核实行范围、容量和完整性。
4. 复用已提交的 P 正式线索和 CRM 关系，禁止重复创建。官网需独立确认来源权、留存及 Worker 范围。Overture 两次执行均已结束。已增加脱敏 Schema 拒绝分类。下一次实际读取前核对适用权利、资产和 UTC 预算，并取得独立原生批复。ACRA 九字段宽投影真实测量需要独立行范围和授权。后台与 Windows 登录启动在明确启用后实测。
5. 继续在原任务报告补充实际结果，更新本检查点并核对待提交内容。凭据、Owner Session、签名 URL、数据库、真实原文和敏感审计留在受控目录。账号缺插件时优先使用项目已有工具。
