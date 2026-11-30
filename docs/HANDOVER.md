# 开发交接

更新于 2026-11-30（北京时间）。本文件记录最新可恢复检查点。历史实施、长期规划和正式验收分别查阅 [项目总基线](../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[项目规则](../AGENTS.md) 和 [正式验收索引](acceptance/INDEX.md)。

## 当前任务

**OSS-01.5.5-LIVE · BLOCKED。** 在新加坡扩大真实数据覆盖，取得至少一个可追溯的地点、企业、官网、正式线索及 CRM 闭环，并验证全分片和日常自动化。负责人已接受既有 OSM 文件接收、主要道路、首条场所入库和重启读回。全国业务结项及其他国家扩展仍待批准。原始结论见 [当前验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md) 和 [上一检查点机器证据](oss/evidence/oss_01_5_05_live/continuation.json)。

## 工作区和运行检查点

| 项目 | 已核验状态 |
| --- | --- |
| 项目与身份 | `D:\Thoma\Codex files\verdantrock-tech-app`，GitHub `HuangChenkai219/verdantrock-tech-app`，继续使用原有 Windows 主窗口、Owner、Worker Authority 和账本。 |
| 已验证 Git 基线 | 本次开发从 `main` 的 `a8563f263bf23be58530a37497535cd573433c19` 开始。当前交接对应 `git log -1 -- docs/HANDOVER.md`。接管时核对 `git status --short`、`git log -1` 与远程引用。 |
| 工作区变更 | `8309446` 保存正常启动规则、ACRA 多行业授权和调度、Overture 区域导入和网站字段控制。R5 检查点接通 P 精确核验，跟踪清单由当前检查点的 Git 差异确认。原未跟踪历史资料留在工作区。 |
| Windows | 装配版本 `oss-01.5.5-live-r5`，原 Owner 已进入 `DEV_LOCAL_NORMAL`。R4 回退副本可用。[Windows 配置](../config/windows_dev.json) 记录当前指纹。调度宿主运行，自动采集、后台及登录启动关闭。 |
| 地图实际状态 | 原 OSM 三场所和两份接收回执仍可读。核实 Overture 新版本真实资产索引，覆盖新加坡的唯一分片仍包含跨境范围。区域 Parquet 导入已隔离验证，真实 Places 内容接收和新增场所均为 0。 |
| ACRA 实际状态 | A、B、C、Others 的主要 SSIC 23951 权利及常设执行继续有效。P 主要 SSIC 43904 权利已生效，第三次定向核验成功提交一条真实登记观察，主窗口读回。累计结算 6 次请求，日预算剩 24，无待对账。行业批次真实覆盖为 4/27，宽行请求为 0。[P 核验证据](oss/evidence/oss_01_5_05_live/p-exact-lookup.json) |
| 本轮测试 | 证据链和响应兼容 Python 43 项通过。空字段描述隔离候选事务另行复验通过。前一检查点 Rust 56 项、Vite 和 R5 Windows EXE 构建通过。批次、地图、官网见 [既有机器证据](oss/evidence/oss_01_5_05_live/identity-and-scale.json)。 |
| 业务阻塞 | 3 个场所尚无已确认企业关联。P 已接通原生权利审阅、专用 Worker 及隔离候选回执，实际进度见 P 核验证据。官网访问及字段留存需适用依据。应用官网补全、正式线索和 CRM 均为 0。 |

## 接管顺序

1. 对照 [现行规则](../AGENTS.md) 与上述正式验收。确认上一会话已退出写入阶段，再核对 Git、本机进程、Worker 租约、来源权利、数据保留期、批次和待对账请求。沿用未结束事务的原执行 ID。
2. 在统一窗口读取 3 个场所的地图投影，核对新版从场所进入企业关联。现有记录缺独立证明时保持待复核。
3. 保留 B 的已提交零行回执。先读 P 核验证据并对照实际账本和原执行状态。只有在可信入口得到适用 Owner 授权后才能发送。发生不确定结果时保留原账本和执行，不重复发送。多行业 Filtered Download 组合已接入统一窗口，新增范围仍待集中审阅。九字段宽范围继续核实行范围、容量和完整性。
4. 地点和登记企业有关联证据后，再核验官网字段权、来源引用和正式去向权。真实 CRM 转换由负责人本人操作。后台与 Windows 登录启动也只在明确启用后实测。
5. 继续在原任务报告补充实际结果，更新本检查点并核对待提交内容。凭据、Owner Session、签名 URL、数据库、真实原文和敏感审计留在受控目录。账号缺插件时优先使用项目已有工具。
