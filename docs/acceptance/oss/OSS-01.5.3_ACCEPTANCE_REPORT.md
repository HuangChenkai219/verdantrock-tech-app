# OSS-01.5.3｜新加坡 ACRA 全分片扩展与批量采集能力验收

**CONDITIONAL** · 2026-11-28（北京时间）。27 分片登记、合成批次、隔离事务及 Windows 原生验收通过。新增分片真实试点待准入。[机器证据](../../oss/evidence/oss_01_5_03/verification.json) · [文件摘要](../../oss/evidence/oss_01_5_03/file-changes.json)

| 项目 | 结论 | 证据 |
| --- | --- | --- |
| 全分片技术实施 | 27/27 目录及规划接通，复用统一 Provider | 官方集合目录与历史 27 个 ID 逐一相符。非 C 分片的正式 Schema 和权利待核验 |
| 合成批量验收 | PASS | 同一 Worker 和隔离库运行 27 个子任务，全部提交 CandidateReceipt，含 Others 零记录。135 次合成请求均结算，26 条观察、2 个企业候选、22 条重复观察、2 条冲突观察 |
| DEV_LOCAL 部署 | PASS | 新版统一主窗口已启用。原生选择 27 分片并生成预算。C 分片筛选返回原有 3 条候选。关闭重开后，原 Owner、候选及 1 条复核回执均可读；运行状态为 SAFE_START / WORKER_DISABLED |
| 新增分片真实采集 | BLOCKED | [ADR-0008](../../architecture/adr/0008-acra-collection-observed-binding.md) 待正式审阅。扩展观测模式限离线传输，实际存储绑定、新 Scope 权利、Schema 及一次性真实授权尚未核准 |
| 全国实际覆盖 | 1/27 有历史样本闭环，本轮新增 0 | 历史 C 分片仅覆盖 Primary SSIC 23951 和固定投影。全国召回率未知 |

## 数据集、行业和预算

- 批次复用 Country Source Router。每个子任务只向单一 SSIC 字段发送一个 EQ，主次任一侧匹配拆成两个任务。每子任务最多 5 次 API、1 次文件 GET、2 次 Poll、2 MiB、20 条，费用上限为零。批次、分片和内部 UTC 日预算分别计算。合成模式复用 Worker 权威账本、13 秒最少间隔和滚动窗口。HTTP 429 或 UNKNOWN 阻断后续批次发送。
- 登记 10 个可规划代码，沿用已证实的 23951。43904 和 23993 用于预制构件匹配，23959 为较宽的其他混凝土、水泥和石膏制品类别。23940 和 23999 用于胶凝材料相关机会，46633、46639 用于供应或贸易机会，41001、42100 用于承包相关机会。登记命中不能证明企业产品、产能、设施或采购需求。[SingStat SSIC 2025](https://www.singstat.gov.sg/standard-classifications/national-classifications/singapore-standard-industrial-classification-ssic)
- 批量权利预览逐数据集绑定九字段、代码、匹配侧及证据。原 C RightsGrant 有效并维持其历史 Scope。中国本机和留存政策未改，其他分片没有新增有效权利。正式配置的生效、撤销及执行仍须经现有 Owner 权威。

| 路径 | 请求与性能 | 许可与决定 |
| --- | --- | --- |
| Filtered Download | 单代码单侧全 27 分片最多 135 次 API + 27 次文件 GET。多行业按分片 × 代码 × 侧别计量 | 保持九字段和既有字节上限，适合优先进行代表性试点 |
| 完整 CSV 流式筛选 | 官方集合页列示文件合计约 693 MB。合成 53 列文件约 38.5 MB，扫描 75,000 行、匹配 300 行，本机约 7.3 秒，Python 追踪峰值约 179 KB。测量不含网络时间和进程总内存 | 同一文件可检查多个行业。全量接收包含未审列，现有权利和文件限制不足以准入，真实整片下载为 0 |
| Datastore Search | 官方支持分页查询。历史精确查询尚未闭环，UEN 修复或精确增量有待验证 | 暂作补充候选路径，未启用自动切换 |

目录和计量参考 [ACRA 集合 2](https://data.gov.sg/collections/2/view)、[官方 Dataset Download](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)、[Datastore Search](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset) 与 [API 限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)。官方跨端点共享计量与 UTC 日总额度仍未证实。

## 运行、复核与保护

各分片可配置 Metadata ID、公开列名、传输列名、类型和位置。合成覆盖结构变化、不同传输列名、次要 SSIC 合法缺失和零记录。现有 Worker 继续使用文件检查点、不可变 Snapshot、SourceReceipt、CandidateReceipt 及定向对账。隔离事务复用 UEN 唯一身份，同 UEN 的多个观察各自保留分片和来源，冲突进入现有人工复核。

统一主窗口的「采集任务 → 采集规划与配置预览」提供分片、行业、侧别、记录上限、预算及子任务明细。原生预览的 135 次 API 及 27 次文件 GET 对应单代码单侧计划，当前本机 UTC 日内剩 1 次，27 项均等待额度。候选抽屉支持分片、命中 SSIC、批次 ID 和 UEN 筛选。合成 Worker 能暂停或停止调度下一项。桌面批量执行及真实批次进度管理尚未启用。

使用现有启动器完成原生换版与重开。初次检查发现版本目录未列入启动器白名单，修复后通过正常启动；审批额度恢复后复验成功。原工作台和经验证的上一版 EXE 保留，路径及 SHA256 见机器证据。本轮确认 106 个不同的 Python 定向用例通过，其中原子回执与 UNKNOWN 定向恢复、合法零记录、额度及留存边界均有证据。Node 136 项、Rust 53 项、文档覆盖门禁 19 项通过。沙盒中未完成的旧 HTTP 夹具单列，实际本机回环 API 已通过独立重开读回。

8 个受保护数据库的前后摘要一致，含实际候选、协议、Worker、Management 和正式库。原候选、复核记录、账本、历史执行未迁移。新增真实请求、文件 GET、执行授权、真实 Worker、Scheduler、全局 Recover、正式企业及 CRM 写入均为 0。功能覆盖涉及 SOURCE-ACRA、ACRA-C-ISOLATED-REVIEW 和 ACRA-BATCH，原 C 分片验收保持原样。

## 集中审阅与启用条件

建议合并审阅 A 与 Others，分别代表普通字母与特殊分片。首批仅考虑九字段及 Primary SSIC 23951。需批准正式架构扩展，核验各分片权利与实际 Schema，绑定隔离目标与原 Owner，并确认账本余额及一次性真实授权。活跃数据库的多分片权利撤销、证据清理和真实调度接线仍待验证。
