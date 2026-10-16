# 任务 5.2.9｜版本刷新与三任务采集验收

日期：2026-10-14（Asia/Singapore）。

## 1. 最终结论

**两阶段版本机制的离线技术验收通过；本次三任务真实企业采集未通过。**

已实现固定业务范围授权、当前元数据发现、一次性 Scope Hash 绑定、版本快照、共享持久化预算及下载前版本复核。原 468 项测试全部保留，执行前和执行后完整回归均为 **480 passed、0 failed**。

真实执行在 B 首次 metadata 调用处发生 `network_error`，没有 HTTP 响应、响应正文或当前版本快照。程序按失败保护停止，A/C 未调用，未 Initiate、未 Poll、未下载 CSV、未暂存企业。不能据此认定官方接口不可用、参数错误或目标企业为零。网络根因 **unknown**。

本次请求尝试发生在备用直接 Python 进程通道；普通 PowerShell 通道未正常返回。是否与执行通道网络权限、连接或 TLS 有关，没有足够证据确认。未收到自动审批拒绝消息，不将其报告为审批拒绝；也没有静默改换通道重试。

## 2. 新机制与旧协议兼容

### 固定条件授权

新增 `acra_versions_v1`，只允许授权文件中的 Dataset ID、分片、SSIC 方向及代码、Local Company、九个非个人字段、规则版本和资源限额。固定范围签名排除待发现的 source_version，授权原文和固定签名均不可修改。

授权 ID：`acra_batch_task5_2_9_82c7ebd2-9b92-442d-a4cc-84675af00b55`。

执行 ID：`ca018975-172a-49f5-90ff-7c6dc7a60bfd`。

固定范围 Hash：`d60635bd70889cc5cc69d623091e7616e003639f698f46791ec8e8b38e05fd76`。

### 发现、锁定及下载

1. 依次从官方 metadata 接口检查 B/A/C。首次 metadata 是本次额度中的真实请求。
2. 逐分片校验 ID、标题、CSV 格式、九列映射、版本与兼容性；缺少的类型保持 unknown。
3. 全部必要检查通过后，调用既有 Planner 按真实版本生成稳定任务 ID，保存新 Scope Hash 和版本快照；同一授权只能锁定一次。
4. 既有执行器使用已验证的首次快照，不重新发送首次 metadata。
5. 下载前仍发送 metadata 复核，同版本同结构才接受文件；漂移即停止，不重绑。
6. 各阶段调用写入同一 grants/calls 账本。每请求事务预留，总量18、每任务6、Poll每任务2/合计6，失败和未完成预留也消耗额度。

旧 `acra_batch_v1` 的版本锁定与授权冲突检查保留。新机制派生的执行视图由独立绑定记录验证，不修改已签发的固定授权；未绑定的固定授权不能直接冒充旧执行授权。历史 planned/failed job 不会为新执行被重置；同版本已完成任务不重新下载。已有下载引擎、SSIC、UEN 去重、RightsGrant 和人工复核继续复用。

## 3. 三任务真实结果

| 任务 | Dataset ID | 固定条件 | 尝试/HTTP响应 | 初次/复核版本 | 状态 |
|---|---|---|---|---|---|
| A：B | d_3a3807c023c61ddfba947dc069eb53f2 | Primary23951 + Local Company | 1 / 0 | unknown / 未执行 | 发现阶段失败，未绑定 |
| B：A | d_8575e84912df3c28995b8e6e0e05205a | Secondary23951 + Local Company | 0 / 0 | 未执行 / 未执行 | 未执行，未绑定 |
| C：C | d_c0650f23e94c42e7a20921f4c5b75c24 | Primary23959 + Local Company | 0 / 0 | 未执行 / 未执行 | 未执行，未绑定 |

唯一新调用 ID：`a5d2cce2-0352-4643-b6d9-3c754ad8ed78`，phase=discover、selection_index=0、operation=metadata。

预定请求为 GET `https://api-production.data.gov.sg/v2/public/api/datasets/d_3a3807c023c61ddfba947dc069eb53f2/metadata`。开始 `2026-10-14T11:42:37.087433+00:00`，结束 `2026-10-14T11:42:37.105469+00:00`，客户端计时0.009秒。

安全诊断：status=network_error、http_status=NULL、response_bytes=0、diagnostic_json=NULL。没有服务器错误码或字段路径；无法证明请求已到达官方服务器。账本保守计为 **1 次已消耗调用尝试**，不是1个已获服务器响应的HTTP请求。

- 调用尝试1/18；HTTP响应0；Poll0/6。
- 文件字节0/6MiB；处理企业行0/60。
- 新候选0、新复核0、新行业关联0、生产确认0、销售批准0。
- 本次 CSV 返回行数、不同有效UEN、活跃/非活跃、已有UEN与跨规则重复：未测量。
- locked Scope Hash=NULL，三个版本快照均NULL；没有生成可执行的实际版本任务。
- 没有 Waiting、Partial 或已发起下载可继续 Poll。
- US$0费用估算，没有账单核验。未调用Google或商业API，预算配置不变。

## 4. 代码和迁移

- [version_binding.py](<D:/Thoma/Codex files/verdantrock-tech-app/src/verdantrock_leads/b2b_sources/acra/version_binding.py>)：新授权协议、固定签名、阶段状态、元数据快照、一次绑定、共享预算与真实结果接口。
- [batch_executor.py](<D:/Thoma/Codex files/verdantrock-tech-app/src/verdantrock_leads/b2b_sources/acra/batch_executor.py>)：验证新绑定视图，复用首次快照、共享预算回调、保存下载前复核版本；保留旧协议。元数据替换前保存既有结构历史。
- [batch_quality.py](<D:/Thoma/Codex files/verdantrock-tech-app/src/verdantrock_leads/b2b_sources/acra/batch_quality.py>)：将发现阶段首次metadata计入已绑定任务统计，修复少计一次的问题。
- [batch.py](<D:/Thoma/Codex files/verdantrock-tech-app/src/verdantrock_leads/b2b_sources/acra/batch.py>)：初始化返回实际迁移版本。
- [0002_versions.py](<D:/Thoma/Codex files/verdantrock-tech-app/acra_batch_migrations/versions/0002_versions.py>)：增量迁移 `acra_batch0001 → acra_batch0002`，新增 version_batches、version_selections、version_calls 三表；无旧表清空。
- [task5_2_9_version_trial.py](<D:/Thoma/Codex files/verdantrock-tech-app/scripts/task5_2_9_version_trial.py>)：固定三任务、备份/迁移、独立授权、一次性执行标记、RAM重放及完整性验收入口。
- [版本测试](<D:/Thoma/Codex files/verdantrock-tech-app/tests/test_task5_2_9_versions.py>)、[入口测试](<D:/Thoma/Codex files/verdantrock-tech-app/tests/test_task5_2_9_trial.py>)：新增12个离线回归用例。

没有重新开发Filtered Download、行业识别或UEN引擎，没有新增依赖、修改SSIC规则或Google预算。

## 5. 实际测试与边界

| 验证 | 实际结果 |
|---|---|
| 新机制及入口针对性测试 | 12 passed |
| 版本机制/任务5.2.8/旧执行器相关回归 | 28 passed |
| 执行前完整回归 | **480 passed，228.96秒** |
| 执行后最终完整回归 | **480 passed，204.79秒** |
| 不联网请求准备 | GET合法，证书文件存在，标准Requests/socket方法；0网络请求 |
| 三库检查 | integrity_check=ok，foreign_key_check=0 |

网络调用在完整回归中被显式阻断，合成响应及临时数据库不进入正式库。模拟测试验证：首次新版绑定、稳定ID、旧任务保留、总18次且metadata已计入、锁定后版本漂移停止、等待保留Initiate、缺少类型仍校验UEN、同版本不下载、未绑定授权不能绕过旧协议。

本次没有真实元数据成功响应，因此新 Scope Hash 生成/绑定和 Secondary、新行业、真实UEN合并仍只有离线证据，不能宣称已完成真实验收。

## 6. 数据完整性与备份

正式库 revision=0007、OSM= osm0001，未迁移；任务库已迁移为acra_batch0002。

| 历史数据 | 前 | 后 |
|---|---:|---:|
| 正式企业 | 5 | 5 |
| OSM要素 | 27 | 27 |
| Google Place ID | 38 | 38 |
| ACRA候选 | 3 | 3 |
| 人工复核事项 | 42 | 42 |
| 字段证据 | 33 | 33 |
| ACRA来源观察 | 3 | 3 |
| 侧库旧jobs | 5 | 5 |
| 侧库grants | 2 | 3 |
| 侧库calls | 7 | 8 |

新增仅为新固定授权1、调用尝试1、version_batches1、version_selections3、version_calls1。没有新job、schema_history、企业、来源观察或复核。旧候选DTO没有变化，身份及人工标志保留；旧任务、授权、失败/未执行状态、原Scope Hash、来源历史及文件哈希均通过检查。

必要备份：
- data/backups/acra_batch_before_4c5050a5-5417-4e06-95c4-a632c4be0088_leads.sqlite3
- data/backups/acra_batch_before_a8a864f1-5844-4bd1-a0ce-6a662491bdb2_osm_leads.sqlite3
- data/backups/acra_batch_before_95e85f83-4b50-481c-a1e8-4972810fea1d_acra_tasks.sqlite3

既有initialize还在Alembic升级前自动生成额外任务库备份。没有删除历史数据库或修改人工判断。

## 7. 许可和保存

2026-10-14查阅的[官方Download API文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)仍规定v1 GET JSON body、columnNames投影、EQ过滤及initiate/poll201；沿用经过真实验证的实现和12.1秒间隔，不尝试无过滤全量文件。

[Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence)允许许可范围内商业使用并要求署名，但不授予个人数据或未获授权第三方权利。沿用九个非个人登记字段和RightsGrant；本次没有取得企业内容，不存在新企业资料入库或销售准入。

没有输出或保存API Key、请求头原文、签发URL、原始CSV或错误正文。旧配置、授权及预算文件保持。

## 8. 未完成事项与下一步

真实B/A/C当前元数据、版本绑定、Filtered Download、Secondary23951过滤、新行业23959、真实UEN重复和合规暂存均未完成。不是合法空查询，也没有新的跨分片/跨规则重复个案。

下一次应先确认可用且具有联网权限的执行通道，并补充只记录白名单网络异常类别的诊断证据（例如连接/超时/TLS类别，禁止原始异常正文）。本次详细网络异常已被原Transport包装，不能从现有回执恢复。禁止为查原因进行未授权的第二次请求。

恢复需要新的明确授权和独立记录；不能删除本次claimed标记、修改旧固定授权或把剩余17次当作自动重试额度。建议最小1次B metadata连通性诊断，若再授权完整三任务，仍为原三个条件、最多18 HTTP/6 Poll/6MiB/60行。实际成功后才能分别验收企业质量；不扩大全国、行业或付费来源。

证据：[真实结果](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_9_result.json>)、[预检XML](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_9_preflight_tests.xml>)、[最终XML](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_9_final_tests.xml>)、[三库检查](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_9_integrity.json>)、[不联网请求检查](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_9_offline_request_check.json>)。

本阶段停止，不自动重试或进入其他开发阶段。
