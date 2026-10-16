# 任务 5.2.8｜ACRA 三任务真实执行验收报告

日期：2026-10-14（Asia/Singapore）。项目：`D:\Thoma\Codex files\verdantrock-tech-app`。

## 1. 验收结论

**本阶段三任务企业数据采集验收未通过。** 已执行 B 分片的一次真实元数据请求，HTTP 200；独立九字段映射通过，但官方数据版本发生变化，触发 `source_version_changed_replan`。程序在 Initiate 前停止整个批次，B 保持 disabled，A Secondary 和 C Primary 尚未联网。

这不是 HTTP 409、字段投影错误或授权额度耗尽。没有收到企业 CSV，不能将 HTTP 200 认定为企业获取、合规暂存、真实去重或生产业务确认成功；也不能将本次未采集解释为目标企业不存在。

停止依据是已经审阅的任务 5.2.7 扩展计划“元数据若与本地锁定版本不一致，应停止并重新规划，不能静默换用新版本”，及本次要求 Scope Hash 范围变化时重新检查授权。`source_version` 属于既有 Scope Hash 的输入。没有修改旧授权、删除执行标记或改用新任务 ID 重置额度。

## 2. 本次授权和真实结果

执行 ID：`711e4ecf-e121-43ee-8c6c-09d55888cbd8`。

授权 ID：`acra_batch_task5_2_8_60160d1f-05bd-4ff1-8ab5-86f7f8c843c2`。

锁定 Scope Hash：`b87dba3912f5685f1d2054371303ff063dffbf3d2860c7fb0f6655acd483a703`。

| 任务 | Dataset ID | 条件（均加 Local Company） | 真实 HTTP | Poll | 结果 |
|---|---|---|---:|---:|---|
| A：B 分片 | d_3a3807c023c61ddfba947dc069eb53f2 | Primary 23951 | 1，metadata 200 | 0 | failed：版本变化，未 Initiate，未启用 |
| B：A 分片 | d_8575e84912df3c28995b8e6e0e05205a | Secondary 23951 | 0 | 0 | planned：批次停止后未执行 |
| C：C 分片 | d_c0650f23e94c42e7a20921f4c5b75c24 | Primary 23959 | 0 | 0 | planned：批次停止后未执行 |

唯一真实调用记录：`f1a08009-eb22-4fb1-9877-382a67eb1c73`。

- GET `https://api-production.data.gov.sg/v2/public/api/datasets/d_3a3807c023c61ddfba947dc069eb53f2/metadata`。
- 开始 `2026-10-14T09:43:20.958211+00:00`，结束 `2026-10-14T09:43:21.940742+00:00`，请求耗时 0.973 秒。
- HTTP 200，账本状态 `ok`；程序任务错误码为 `source_version_changed_replan`，不是服务端 API 错误。
- JSON 正文接收 12,853 字节；文件下载 0 字节；企业处理 0 行。
- 执行器开始至结果形成约 1.105 秒，不含离线预检、进程启动和测试时间。
- 请求 1/18，Poll 0/6；无重试、翻页、备用 API、目录刷新或额外企业查询。未消耗的 17 次额度未继续使用。
- 公开 API 费用估算 US$0；没有收费账单证据，不将估算描述为结算费用。Google 预算及账本不变。

## 3. 版本和字段预检

| 分片 | 计划锁定版本 | 本次真实版本 | 当前状态 |
|---|---|---|---|
| B | 2026-09-16T02:00:35+00:00 | **2026-10-14T09:16:54+00:00** | schema_checked，enabled=0 |
| A | 2026-09-16T02:00:50+00:00 | 未请求，不可确认为当前版本 | 既有配置保留 |
| C | 2026-09-16T02:00:37+00:00 | 未请求，不可确认为当前版本 | 既有配置保留 |

B Dataset ID 来自任务 5.2.6 真实官方集合目录，origin=official_api、synthetic=0。此次没有重取集合目录，没有把 C 的 c_* 标识复用于 B。

B 的真实名称、CSV 格式、版本、字段标题和 metaMapping.name 已校验。以下九个原始列名分别从 B 自身元数据取得：

`uen`、`entity_name`、`entity_type_description`、`entity_status_description`、`registration_incorporation_date`、`primary_ssic_code`、`primary_ssic_description`、`secondary_ssic_code`、`secondary_ssic_description`。

UEN 和登记日期的元数据类型没有被识别为已知类型，保留 null；这不等于企业值已校验。未获取 CSV，真实表头、UEN 格式、法人类型、登记状态及 SSIC 过滤效果均未验证。本次没有执行 Datastore Search。

## 4. 最小代码改动

- [batch_executor.py](<D:/Thoma/Codex files/verdantrock-tech-app/src/verdantrock_leads/b2b_sources/acra/batch_executor.py>)：增加明确选定任务的 metadata-only admission 参数。默认仍阻断 disabled 分片；只允许已授权任务及 official_api 目录来源进入结构预检，结构和锁定版本均通过后才启用。增加持久化单任务请求上限，额度耗尽标为 budget_exhausted。
- [task5_2_8_batch_trial.py](<D:/Thoma/Codex files/verdantrock-tech-app/scripts/task5_2_8_batch_trial.py>)：专用三任务范围校验、原 Scope Hash 核对、独立授权/执行/一次性标记、三库备份、历史行哈希保护、6 次单任务/18 次批次限制、RAM 内同批重放钩子及验收统计。prepare/verify 不联网；execute 已被永久单次标记保护。
- [test_task5_2_8_trial.py](<D:/Thoma/Codex files/verdantrock-tech-app/tests/test_task5_2_8_trial.py>)：9 个隔离回归用例，覆盖停用状态、校验后启用、结构不兼容、越权 admission、单任务额度、三任务范围/顺序、一次性标记、双库重放及版本变化停止。

复用既有 FilteredDownloadClient、DTO、RightsGrant、UEN 去重、SSIC、人工复核和质量统计。没有新增依赖、修改 SSIC、修改来源许可、迁移数据库或重新实现下载引擎。

## 5. 实际离线测试

| 检查 | 实际结果 |
|---|---|
| 最初相关预检 | 58 passed |
| admission 与原执行器针对性回归 | 14 passed |
| 当前执行前相关测试 | **66 passed，50.92 秒** |
| 请求后最终完整回归 | **468 passed，0 failed，215.16 秒** |
| compileall | 当前执行脚本及执行器通过 |
| CLI --help | 正常启动，exit 0 |
| 更新版本后的三任务 Dry Run | 正常输出，0 HTTP、0 新授权、0 企业写入 |
| 请求后三库检查 | integrity_check=ok，foreign_key_check=0 |

全量测试包含原有 459 项及新增 9 项。相关预检和最终全量运行均阻断 socket 连接及 Requests 的真实 HTTPAdapter.send；模拟响应只用于临时测试数据库。离线通过不代表本次企业数据验收通过。

证据：[预检 XML](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_preflight_tests.xml>)、[最终 XML](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_final_tests.xml>)、[真实结果](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_result.json>)。

当前虚拟环境启动时仍有 `Failed to find real location of D:\Python\python.exe` 提示；上述程序启动和测试实际完成，退出码为 0。本阶段没有重建环境。

## 6. 数据保护与许可

| 历史数据 | 执行前 | 执行后 |
|---|---:|---:|
| 正式企业 | 5 | 5 |
| OSM 要素 | 27 | 27 |
| Google Place ID | 38 | 38 |
| ACRA 候选 | 3 | 3 |
| 人工复核事项 | 42 | 42 |
| 字段证据 | 33 | 33 |
| ACRA 主库观察 | 3 | 3 |

正式主库全部旧行哈希保持一致；旧授权、旧任务、调用、来源观察和人工动作保留；OSM 文件及行哈希完全一致；配置、Google 预算和旧执行标记文件哈希一致。三库 revision 分别为 `0007`、`osm0001`、`acra_batch0001`，未迁移。

任务库的预期新增仅为：3 个指定 planned job（执行后 B 为 failed）、1 个授权、1 个调用、1 个 B schema_history。B 当前元数据版本/结构更新，enabled 仍为 0；原 datasets ID 均保留。没有新增候选、复核、行业关联、企业观察或状态变化。

执行前已备份：

- `data/backups/acra_batch_before_002e99be-1366-4df7-ad0e-1bb0cfe9f11b_leads.sqlite3`
- `data/backups/acra_batch_before_76cd90bf-84f3-488c-8b77-1a0af6102e20_osm_leads.sqlite3`
- `data/backups/acra_batch_before_7ebd09d4-8fdd-40df-8a82-a6f052a7d761_acra_tasks.sqlite3`

2026-10-14 查阅的 [Singapore Open Data Licence 1.0](https://data.gov.sg/open-data-licence) 允许许可范围内的商业使用，但不授予个人数据及未获授权第三方权利，并要求来源署名。沿用九字段及现有 RightsGrant；没有接受注册地址、人员字段或全量 CSV，没有把登记记录提升为生产企业或销售客户。

[官方 Download API 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) 仍规定 v1 GET JSON body 的 initiate/poll、列投影与 EQ 过滤，公开限额为每分钟 5 请求；既有客户端 12.1 秒最小间隔保留。此次只实际请求 v2 metadata；这不构成三个 Filtered Download 的新真实验收。

未输出密钥、请求头、签发 URL、原始 CSV 或企业响应正文。`.env`、三库、授权 JSON 和诊断结果由既有 .gitignore 保护；未提交或推送 Git。

## 7. 后续授权前的具体方案

离线已生成 [重规划预览](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_replan_preview.json>)：B 使用本次确认的新版本后，预览 Hash 为 `8a73087cbff00bceaf9b5eb1a6cda2cc08747b794073fe6e06d109c8b0d6e87a`，B 新稳定任务 ID 为 `501a4e97-544f-5984-a4ba-36f367d40214`。未保存该新任务或签发新授权。A/C 仍为旧目录版本，预览不是三分片当前版本均已验证的最终计划。

建议下一次明确授权包含“仅对原三个条件允许首次元数据确定最新发布版本，再固化新 Scope Hash；下载前仍严格复核同版本同结构”。不能只提高预算或删除旧标记。应把三个首次元数据请求算入同一持久化批次预算，并复用已取得的预检证据，避免重复元数据消耗。

保守仍为三个任务最多 **18 HTTP、6 Poll、6 MiB 文件、60 行、US$0 估算**，不改变字段/过滤/国家范围。需要新的授权和执行记录；本次已结束的一次性入口不能重跑，也没有使用剩余额度自动恢复。只有真实字段/身份/过滤/许可/去重验证完成后，才分别批准三任务业务数据验收。

本次没有 Waiting、Partial 或已发起下载可恢复；不需要继续 Poll，不存在可复用签发文件 URL。仍未真实验证 B 23951、A Secondary 23951、C 23959 数据及跨规则同 UEN 个案。范围到此停止。
