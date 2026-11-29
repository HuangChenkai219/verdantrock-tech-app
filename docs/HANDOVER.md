# 开发交接

更新于 2026-11-30（北京时间）。本文件记录最新可恢复检查点。历史实施、长期规划和正式验收分别查阅 [项目总基线](../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[项目规则](../AGENTS.md) 和 [正式验收索引](acceptance/INDEX.md)。

## 当前任务

**OSS-01.5.5-LIVE · BLOCKED。** 在新加坡扩大真实数据覆盖，取得至少一个可追溯的地点、企业、官网、正式线索及 CRM 闭环，并验证全分片和日常自动化。负责人已接受既有 OSM 文件接收、主要道路、首条场所入库和重启读回。全国业务结项及其他国家扩展仍待批准。原始结论见 [当前验收报告](acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md) 和 [上一检查点机器证据](oss/evidence/oss_01_5_05_live/continuation.json)。

## 工作区和运行检查点

| 项目 | 已核验状态 |
| --- | --- |
| 项目与身份 | `D:\Thoma\Codex files\verdantrock-tech-app`，GitHub `HuangChenkai219/verdantrock-tech-app`，继续使用原有 Windows 主窗口、Owner、Worker Authority 和账本。 |
| 已验证 Git 基线 | 本次开发从 `main` 的 `a8563f263bf23be58530a37497535cd573433c19` 开始。当前交接对应 `git log -1 -- docs/HANDOVER.md`。接管时核对 `git status --short`、`git log -1` 与远程引用。 |
| 工作区变更 | 正常启动规则、ACRA 多行业原生授权和调度、P 精确响应校验、Overture 区域导入和网站字段控制。原未跟踪历史资料留在工作区。 |
| Windows | 装配版本 `oss-01.5.5-live-r4`，无参数启动已进入 `DEV_LOCAL_NORMAL`。R3 回退副本指纹已核验。[Windows 配置](../config/windows_dev.json) 中保留当前绑定。调度宿主运行、定向 Worker 空闲，自动采集、后台及登录启动关闭。 |
| 地图实际状态 | 原 OSM 三场所和两份接收回执仍可读。核实 Overture 新版本真实资产索引，覆盖新加坡的唯一分片仍包含跨境范围。区域 Parquet 导入已隔离验证，真实 Places 内容接收和新增场所均为 0。 |
| ACRA 实际状态 | 权利及常设执行仍覆盖 A、B、C、Others 的主要 SSIC 23951。B 历史零行回执仍可读。内部 UTC 日预算 30，本次只读复核账本为已用 15、剩余 15，无活动批次或未决请求。P 精确请求及规模化宽行请求均未发送。 |
| 本轮测试 | ACRA 批次、调度和准入组 53 项通过，定向身份及旧适配器 26 项通过。Overture 隔离导入、官网和正式事务定向回归结果见 [本轮机器证据](oss/evidence/oss_01_5_05_live/identity-and-scale.json)。Vite 和 R4 Windows EXE 构建通过。 |
| 业务阻塞 | 3 个场所尚无已确认企业关联。P 精确查询仍缺独立的原生签发、Worker 发送和候选回执接线及实际授权。官网访问及字段留存需适用依据。应用官网补全、正式线索和 CRM 均为 0。 |

## 接管顺序

1. 对照 [现行规则](../AGENTS.md) 与上述正式验收。确认上一会话已退出写入阶段，再核对 Git、本机进程、Worker 租约、来源权利、数据保留期、批次和待对账请求。沿用未结束事务的原执行 ID。
2. 在统一窗口读取 3 个场所的地图投影，核对新版从场所进入企业关联。现有记录缺独立证明时保持待复核。
3. 保留 B 的已提交零行回执。P 精确查询复用已校验的 `DatastoreIdentityQuery`。把实际 Worker 发送、唯一共享账本、隔离候选证据和专用原生审阅接通后，按可验证的 P 数据权与 Owner 授权执行。多行业 Filtered Download 组合已接入统一窗口，新增范围仍待集中审阅。九字段宽范围继续核实行范围、容量和完整性。
4. 地点和登记企业有关联证据后，再核验官网字段权、来源引用和正式去向权。真实 CRM 转换由负责人本人操作。后台与 Windows 登录启动也只在明确启用后实测。
5. 继续在原任务报告补充实际结果，更新本检查点并核对待提交内容。凭据、Owner Session、签名 URL、数据库、真实原文和敏感审计留在受控目录。账号缺插件时优先使用项目已有工具。
