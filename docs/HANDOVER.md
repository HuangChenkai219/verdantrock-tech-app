# 开发交接

更新于 2026-11-30（北京时间）。本文件记录最新可恢复检查点。历史实施、长期规划和正式验收分别查阅 [项目总基线](../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[项目规则](../AGENTS.md) 和 [正式验收索引](acceptance/INDEX.md)。

## 当前任务

**OSS-01.5.5-LIVE · BLOCKED。** 在新加坡扩大真实数据覆盖，取得至少一个可追溯的地点、企业、官网、正式线索及 CRM 闭环，并验证全分片和日常自动化。负责人已接受既有 OSM 文件接收、主要道路、首条场所入库和重启读回。全国业务结项及其他国家扩展仍待批准。原始结论见 [当前验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md) 和 [上一检查点机器证据](oss/evidence/oss_01_5_05_live/continuation.json)。

## 工作区和运行检查点

| 项目 | 已核验状态 |
| --- | --- |
| 项目与身份 | `D:\Thoma\Codex files\verdantrock-tech-app`，GitHub `HuangChenkai219/verdantrock-tech-app`，继续使用原有 Windows 主窗口、Owner、Worker Authority 和账本。 |
| 已验证 Git 基线 | 本次开发从 `main` 的 `a8563f263bf23be58530a37497535cd573433c19` 开始。当前交接对应 `git log -1 -- docs/HANDOVER.md`。接管时核对 `git status --short`、`git log -1` 与远程引用。 |
| 工作区变更 | 本轮起点 `4973e37`。追加共用响应留证、P 重复结果处理、Overture 区域分段读取、ACRA 宽投影本地流式筛选和 D6 离线适配修复。当前检查点以 `git log -1 -- docs/HANDOVER.md` 为准。原未跟踪历史资料留在工作区。 |
| Windows | 装配版本 `oss-01.5.5-live-r5`，原 Owner 已进入 `DEV_LOCAL_NORMAL`。R4 回退副本可用。[Windows 配置](../config/windows_dev.json) 记录当前指纹。调度宿主运行，自动采集、后台及登录启动关闭。 |
| 地图实际状态 | OSM 三处仍可读。Overture 实际 HEAD 证实官方相交资产声明支持 Range，未接收 Places 正文。本机稀疏读取、物理列投影与地域裁剪已通过隔离测试。真实业务接收待确切区域读取权及带账本的 Worker 接线。 |
| ACRA 实际状态 | 原常设范围继续有效。P 第四次定向核验结算 2 次且费用为零，生成重复记录的本次回执，唯一候选保留并于重启后读回。UTC 日账本占用 8，余额 22，无待对账。行业批次仍为 4/27，新增 ACRA 宽投影实际请求为 0。[本轮诊断与规模化证据](oss/evidence/oss_01_5_05_live/response-and-scale.json) |
| 本轮测试 | 响应、P 查询、Overture 区域、宽投影与 D6 组 40 项，CSV/隔离候选组 16 项，正常 Windows 回环正式线索组 7 项。 |
| 业务阻塞 | P 原候选已由原 Owner 复核为 `evidence_usable`，本机数据库动作、版本和来源证据均已核对。已有一项无冲突的 OSM 地点建议。已在主窗口为 Owner 打开关联复核，关系尚未提交。正式线索和 CRM 业务去向尚未获准。第三方官网 Worker 和字段留存需适用依据。 |

## 接管顺序

1. 对照 [现行规则](../AGENTS.md) 与上述正式验收。确认上一会话已退出写入阶段，再核对 Git、本机进程、Worker 租约、来源权利、数据保留期、批次和待对账请求。沿用未结束事务的原执行 ID。
2. 在统一窗口读取 3 个场所的地图投影，核对新版从场所进入企业关联。现有记录缺独立证明时保持待复核。
3. 保留 B 的已提交零行回执。复用已复核的 P 候选、原快照和现有 OSM 地点建议，不再请求同一企业登记记录。多行业 Filtered Download 组合已接入统一窗口，新增范围仍待集中审阅。九字段宽范围继续核实行范围、容量和完整性。
4. 地点和登记企业有关联证据后，再核验官网字段权、来源引用和正式去向权。真实 CRM 转换由负责人本人操作。后台与 Windows 登录启动也只在明确启用后实测。
5. 继续在原任务报告补充实际结果，更新本检查点并核对待提交内容。凭据、Owner Session、签名 URL、数据库、真实原文和敏感审计留在受控目录。账号缺插件时优先使用项目已有工具。
