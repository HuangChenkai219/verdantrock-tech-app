# 任务5.2.12｜B/A/C三任务执行计划（待批准）

日期：2026-10-15（Asia/Singapore）。本计划不授予真实联网权限，不签发可执行授权，也不改变Architecture Baseline v1.0及Accepted ADR。

## 1. 固定业务范围

| 顺序 | 任务 | 官方Dataset ID | 精确过滤 | 法人条件 |
|---|---|---|---|---|
| 1 | A：B分片 | d_3a3807c023c61ddfba947dc069eb53f2 | Primary SSIC EQ 23951 | Entity Type EQ Local Company |
| 2 | B：A分片 | d_8575e84912df3c28995b8e6e0e05205a | Secondary SSIC EQ 23951 | Entity Type EQ Local Company |
| 3 | C：C分片 | d_c0650f23e94c42e7a20921f4c5b75c24 | Primary SSIC EQ 23959 | Entity Type EQ Local Company |

仅这三个组合，非分片×行业的笛卡尔积。规则SSIC2025，acra-batch-2026-10-13-v1；活跃状态在现有合规处理链筛选，不改服务端条件、不增加其他SSIC或实体类型。

九字段：uen、entity_name、entity_type_description、entity_status_description、registration_incorporation_date、primary_ssic_code、primary_ssic_description、secondary_ssic_code、secondary_ssic_description。不请求地址、个人姓名、负责人、曾用名或审计机构字段；源返回额外列时拒绝，不先接收全量个人资料后清洗。

## 2. 版本、Hash和任务身份

- 固定业务范围Hash：d60635bd70889cc5cc69d623091e7616e003639f698f46791ec8e8b38e05fd76。相同固定条件的业务Hash与旧任务一致是确定性规则的结果，不代表复用授权、执行ID或旧请求余额。
- 当前执行Scope Hash、版本锁定值、三个稳定job/task ID均**未生成**；JSON计划中source_version/task_id/locked_scope_hash为null。
- 将来获批后，生成新 acra_batch_task5_2_12_<UUID> 和execution_id；分别重新请求B、A、C当前Metadata，九字段及来源版本全部兼容后，复用bind_versions生成确定性任务ID和Scope Hash并一次锁定。
- 任务5.2.11的B版本2026-10-14T17:16:54+08:00只用于历史参考，不替代本批次发现。A/C也必须独立验证，不套用B的c_*标识。
- 下载前每分片再请求一次Metadata，与本次锁定的完整结构/版本比较；再次漂移即停止，不能重新绑定继续。
- 同版本已完成/partial/skip_unchanged任务不重下；若确定性ID撞到历史planned/failed等不可覆盖任务，保留historical_job_preserved并停止，提出独立恢复决策，不随机换ID。

## 3. 请求及资源上限

| 操作 | 每任务上限 | 三任务合计上限 |
|---|---:|---:|
| 初次Metadata | 1 | 3 |
| Initiate Download | 1 | 3 |
| Poll Download | 2 | 6 |
| 下载前Metadata复核 | 1 | 3 |
| 官方签发CSV文件GET | 1 | 3 |
| **总HTTP尝试** | **6** | **18** |

文件各最多2MiB（2,097,152字节）、合计最多6MiB（6,291,456字节）；每任务最多处理20行、合计60行。三文件总量来自三个固定任务且每文件仅一次下载的硬上限，不另外开放公共下载额度。服务端生成文件可能大于上限；客户端拒绝，不提高限额。初次Metadata也记账，失败/未确认的持久化预留均占用额度。

复用现有原子reserve_version_call：批次18、任务6、Poll每任务2/合计6、Metadata每阶段一次、Initiate/下载每任务一次。保持12.1秒最小请求间隔，顺序执行，无失败重试；典型首次Poll就绪为15请求，全部需要第二Poll的最坏成功路径18请求。若等待、错误或资源超限，实际更少，不用剩余额度改变查询。

费用预计US$0，无Google/商业API；未核对官方账户账单。集合目录沿用现有官方目录证据，不增加Collection请求。18次之外没有额外网络预检或免费“版本确认”。

## 4. 执行准备与状态

本轮只生成 [机器可读计划](../../../data/diagnostics/task5_2_12_plan.json)、离线预检及文档；新授权、baseline、claim和调用均未创建。

未来获明确批准且独立终端合法联网后，才运行专用入口的prepare：检查正式0007、OSM osm0001、任务acra_batch0002、历史数量与RightsGrant，先备份三库，再创建新授权/执行记录并调用既有authorize_versions。当前已是acra_batch0002，本入口不初始化/迁移数据库。prepare不发HTTP。

execute再次检查独立环境、专属新授权和历史基线，创建不可重复claim，然后复用5.2.9执行器。每请求都先持久化额度预留；每任务独立快照、账本、schema、质量指标和UEN关联。新候选只允许进入ACRA暂存与复核，不修改正式销售资格。

| 状态 | 处理与限制 |
|---|---|
| completed | 只表示授权样本技术流程结束；查看每任务质量及真实行数，不宣称全国覆盖 |
| partial | 超过20行只处理前20行并保留sample_truncated/partial；总体phase可能为completed，须以任务status为准 |
| waiting | 两次Poll未就绪，保留initiated_at及下载身份，不能重新Initiate；独立的后续任务可在现有规则及预算内继续 |
| failed / budget_exhausted | 保留安全错误及已耗额度，停止；不尝试备用API、参数或追加请求 |
| interrupted / uncertain_initiation | 保留claim、租约/检查点及不确定调用，不能按“没结果”重试；只读核对后申请独立恢复决定 |
| source_version_or_schema_changed | 停止受影响流程，已完成数据保留，不自行锁定另一个版本 |

本入口不提供resume命令；等待/中断恢复需后续单独批准并使用已有有界恢复能力，不能删除Task5.2.12或旧任务标记。短期签发URL不存盘，链接失效只能报告，不能自行多Poll或重发Initiate。

## 5. 数据质量与验收分层

文件来源/字节/九列表头、UEN、Local Company、目标主/次SSIC、登记状态及RightsGrant校验通过后，活跃记录才暂存。UEN是主体稳定标识，多规则/行业关联不新增重复企业；旧人工判断保留。第二次导入优先使用同批内存数据本地验证，已有replay_hook不增加网络。

报告逐任务真实HTTP/Poll/字节/行数、有效UEN、活跃与非活跃、新增/已有候选、跨规则/多行业关联、描述不明、复核和partial/waiting。没有真实跨分片重复实例就明确未实测，不用合成回归充当真实证据。

技术执行、官方登记获取、合规暂存、生产确认和销售准入分别验收。未有独立证据的生产/工厂/联系方式/销售资格保持unknown，不凭行业代码确认。

## 6. 审批及下一步

请先审阅本计划和 [本机操作指南](TASK5_2_12_LOCAL_POWERSHELL_GUIDE.md)，再明确批准上述三组合、18次/6Poll/6MiB/60行范围和合规活跃候选暂存。当前任务不含该执行授权；操作指南的实际prepare/execute部分必须等批准后运行。

现有网络成功只证明用户独立终端能访问B Metadata，尚未证明当前Codex可联网或A/C、企业文件真实可用。本轮不自动启动批次，也不扩为全国27分片、调度、云部署、桌面或泛微同步。
