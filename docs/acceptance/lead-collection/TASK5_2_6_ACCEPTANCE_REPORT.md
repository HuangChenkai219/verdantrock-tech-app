# 任务 5.2.6｜ACRA A 分片真实采集验收报告

日期：2026-10-13。真实执行时间：20:57:17–20:58:19（Singapore，UTC+8）。本次授权范围仅为 A 分片 Primary SSIC 23951、Local Company，最多 7 HTTP、2 Poll、2 MiB、处理前 20 行。

## 1. 分层验收结论

| 验收层次 | 结论 | 实测依据 |
|---|---|---|
| 程序技术执行 | 通过 | 6 个实际请求均返回预期成功状态，任务 completed |
| 官方真实数据获取 | 通过 | 官方签发文件返回 HTTP 200，383 字节、9 列、2 条登记记录 |
| 企业合规暂存 | 通过 | 1 条活跃 Local Company 暂存，1 条非活跃登记不新增候选 |
| A/C 分片共存 | 通过 | 原 C 两候选逐行未变；新增 A 候选、独立版本和任务记录 |
| 同批真实 UEN 重复导入 | 通过 | 内存中同批资料本地重放；新增企业/复核均 0，正式库全部行不变 |
| 相同 UEN 的跨分片合并个案 | 未形成真实个案 | 本次 A 样本与现有 C 候选 UEN 无交集；该路径仅离线测试通过 |
| 同主体多目标 SSIC 关联 | 离线验证通过，本次未实测 | 本次只授权 Primary 23951；未执行 Secondary/其他行业 |
| 企业实际生产业务确认 | 未完成 | 没有独立人工业务证据，行业/生产/工厂维度均 unknown |
| 正式销售资格确认 | 未完成 | 新候选 sales=pending，正式可销售客户 0 |

**本阶段完成了新 A 分片真实接入、A/C 共存、真实资料幂等暂存和任务状态验收；没有完成全国覆盖，也没有把登记企业认定为生产工厂或有效销售客户。** 已停止所有数据 API 请求；第 7 次额度未使用。

## 2. 执行前检查及端点核对

- 检查任务 5.2.5 的目录、配置、Source Version、Scope Hash、请求与 Poll 限制及字段 RightsGrant。
- 相关离线预检 47 项通过；更严格计划检查后的入口 3 项再次通过。
- 正式库 `0007`、OSM `osm0001`、任务库 `acra_batch0001` 的 integrity_check 均为 ok，外键错误均为 0。
- 初始 5 正式企业、27 OSM、38 Google ID、2 C 候选、41 复核、33 证据均满足基线；为三库分别创建 SQLite backup。
- A Dataset ID 先有官方页面来源，随后经本次官方集合和 A 自身元数据实际验证。

当前官方规范区分两个 API 主机与版本：[下载协议](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)使用 `api-open.data.gov.sg/v1`；[元数据](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata)和[集合目录](https://guide.data.gov.sg/developer-guide/collection-apis)使用 `api-production.data.gov.sg/v2`。

任务 5.2.5 扩展报告中把 Initiate/Poll 路径写成 v2 是文档错误；实际客户端一直使用经过任务 5.2.4 验证的 v1。本次没有改动成功协议、试探 v2 下载或采用备用 API；保留历史报告原文，在本报告纠正端点说明。

## 3. 独立执行与授权

| 标识 | 值 |
|---|---|
| execution_id | `e9b9a4b6-dbfb-4ee7-8b7e-b378cb1bae1b` |
| authorization_id | `acra_batch_task5_2_6_75dbcf5a-6863-4525-86ef-7688772b2327` |
| 原计划稳定 task_id | `9827c174-2f6c-54e8-83f7-3e11ca64f71c` |
| 初始 scope_hash | `4e5ffc5b27a27de518a610da3ddb5560732106f2d1de207ea43432e30af96a03` |
| Dataset | `d_8575e84912df3c28995b8e6e0e05205a` |
| 本次请求预算 / 实际占用 | 7 / 6 |
| Poll 上限 / 实际 | 2 / 1 |

task_id 沿用只读计划的确定性任务标识，之前没有真实执行 A；本次 execution_id、授权 ID、执行标记和调用记录全部为新建。旧任务标记、任务 5.2.4 额度及授权没有复用或删除。

任务在独立 `data/acra_tasks.sqlite3` 账本执行。旧正式库 ACRA 历史调用表仍为 10 条，新增本次 6 调用记录存于任务库 `calls`，不能仅看旧 `acra_calls` 统计新批次请求。

## 4. 实际请求、费用与资源

| 顺序 | 请求类型与实际端点 | HTTP | 接收 bytes | 耗时秒 |
|---:|---|---:|---:|---:|
| 1 | GET `api-production.data.gov.sg/v2/public/api/collections/2/metadata?withDatasetMetadata=true` | 200 | 15,490 | 0.973 |
| 2 | GET `api-production.data.gov.sg/v2/public/api/datasets/{A-ID}/metadata` | 200 | 12,840 | 0.724 |
| 3 | GET `api-open.data.gov.sg/v1/public/api/datasets/{A-ID}/initiate-download`，受限 JSON body | 201 | 103 | 0.488 |
| 4 | GET `api-open.data.gov.sg/v1/public/api/datasets/{A-ID}/poll-download`，同一 JSON body | 201 | 1,873 | 0.089 |
| 5 | GET 同 A 分片 v2 metadata，下载前复核 | 200 | 12,840 | 0.329 |
| 6 | GET 官方 Poll 签发并经现有来源白名单验证的文件 URL | 200 | 383 | 0.390 |

文件 URL 含临时授权信息，仅在内存中使用，未写入报告、CSV、日志或永久企业库。上述 `{A-ID}` 为本报告指定的 A Dataset ID，不涉及其他分片下载。

总计接收 **43,529 bytes**（所有响应正文，非网络协议总流量）；CSV **383 bytes**；运行 **61.399 秒**，含限速和本地校验/重放。每任务统计 http_requests=5 不含共享集合发现，整次授权账本为 6，费用与限额以总账本为准。

公开接口费用估算 **US$0**，没有商业 API 或付费服务请求；没有供应商账单可供独立核账。Google 月预算及全部原配置摘要一致。未重试、未追加第二次 Poll、未再 Initiate、未使用剩余第 7 次请求额度。

## 5. 真实数据与暂存结果

| 指标 | 本次实测 |
|---|---:|
| CSV 行 / 不同有效 UEN | 2 / 2 |
| Primary 23951、Local Company 条件符合 | 2 |
| 活跃候选 / 非活跃记录 | 1 / 1 |
| 新暂存 / 新人工复核 | 1 / 1 |
| 与既有 C 候选 UEN 重叠 | 0 |
| 无效 UEN/格式记录 / 字段或权限拒绝 | 0 / 0 |
| 更新既有候选 / 行业或状态变化 | 0 / 0 |
| 截断 | 否 |
| 独立行业 / 生产 / 工厂确认 | 0 / 0 / 0 |
| 新增正式企业 / 正式销售资格 | 0 / 0 |

新增活跃登记候选：**ALLIANCE CONCRETE SINGAPORE PTE. LTD.**，UEN **200516266D**，Primary 23951，Secondary 41009，Live Company。该 Secondary 代码只作为来源登记属性保留，未被认定为目标制造行业或执行额外查询。候选 ID 为 `1f055371-43bb-451a-8aa5-21e761a47c55`，人工维度保持 unknown，sales=pending。

非活跃 **ADVANCE READY-MIX PTE. LTD.**，UEN **200606268K**，Struck Off，Primary 23951；没有创建活跃候选或销售客户。必要的非个人来源观察保留在任务库，便于追踪状态和去重。

## 6. 字段、版本与目录

A 的元数据 c_* ID、metaMapping.name、9 个 CSV 表头独立对应，见数据质量报告。下载前第二次元数据版本/映射/已识别类型与第一次一致。source_version=`2026-09-16T02:00:50+00:00`，即 2026-09-16 10:00:50 UTC+8；C 原候选版本和原始评估均未改变。

官方集合实际发现 27 个分片。A/C 原配置保持启用；新增的 25 分片全部停用且 needs_schema_check，没有自动下载。发现目录不等于验证所有分片结构。

SSIC 2025 是当前规则配置版本，未宣称元数据直接提供了 SSIC 版本标签。元数据的 UEN 和日期类型没有形成已识别类型值；保持未确认，不编造其类型。CSV UEN、日期及代码格式按现有模型实际校验通过。

## 7. 幂等与任务重复保护

同一已取得 CSV 只在本次进程内进行一次本地重放，沿用同一观察日期、版本和现有解析/暂存服务，不重新下载：

- 新候选 0、新复核 0、额外 HTTP 0。
- 同源重复关联 2（含 1 条非活跃来源观察，不是 2 个候选）。
- 重放前后正式库所有表行指纹一致；暂存主体仍只新增 1 个。

验收中复现并修复一个离线状态传递缺陷：首次任务版本为 NULL、完成后已知版本的重新计划会生成另一确定性 ID；Planner 标记 skip_unchanged，但 save_tasks 原来误保存为 planned。现在保存 skip_unchanged 并在 claim_job 拒绝重复执行。回归用例先失败、修复后通过；没有为此发送真实请求。

实际完成后只读重新规划显示 **skip_unchanged**。本次真实任务保持 completed；没有为验证状态保护而重新执行网络任务。partial、等待/恢复、跨分片真实重复和版本变化分支本次没有真实触发，仍以离线回归证据为准。

## 8. 历史数据保护与预期新增

| 对象 | 执行前 | 执行后 | 原行保护 |
|---|---:|---:|---|
| 正式企业 | 5 | 5 | 全部一致 |
| OSM 要素 | 27 | 27 | 行及文件摘要一致 |
| Google Place ID | 38 | 38 | 全部一致 |
| C 候选 | 2 | 2 | DTO、原评估、人工状态全部一致 |
| ACRA 候选总数 | 2 | 3 | 增加 A 活跃候选 1 |
| 复核事项 | 41 | 42 | 增加该 A 候选复核 1 |
| 字段证据 | 33 | 33 | 全部一致 |
| ACRA 来源观察（正式库） | 2 | 3 | 增加该 A 观察 1 |
| ACRA 人工动作 | 0 | 0 | 未做人工确认 |
| 原 ACRA 执行 / 调用 | 6 / 10 | 6 / 10 | 全部一致 |

任务库新增 1 个 A 执行任务、1 授权、6 调用、2 个来源行业关联及 2 个登记状态/变化观察（首次观察的 changed_fields 为空）。旧任务库执行/授权/调用行保留；目录新增来自唯一已授权的集合查询。

三库版本未迁移，integrity_check=ok、外键错误=0。旧授权、配置、任务 5.2.4/5.2.5 报告及证据摘要一致。执行前备份位置记录在 `data/diagnostics/task5_2_6_baseline.json`；最终逐行校验见 `task5_2_6_integrity.json`。

## 9. 代码和测试

新增 `scripts/task5_2_6_a_trial.py`：阶段性备份/校验、独立授权、不可重复的执行标记及内存重放；调用现有 batch_executor，不重新实现下载。

新增 `tests/test_task5_2_6_trial.py`：范围校验、执行标记、同观察重放。修改 `acra/batch.py` 的任务保存状态、`acra/batch_executor.py` 的重复保护，新增原 batch 测试文件中的回归；没有修改数据库结构、SSIC/预算/许可配置。

实际执行：

| 阶段 | 结果 |
|---|---|
| 真实请求前相关预检 | 47 passed |
| 更严格入口范围检查 | 3 passed |
| 真实请求后全量回归 | 446 passed，0 failed，211.85 秒；包含原有全部测试 |
| 同版本计划保存缺陷复现 | 1 项按预期失败，证明缺陷；修复前未额外联网 |
| 修复后相关最终回归 | 29 passed，0 failed，28.60 秒 |

两次最终回归合计覆盖 **447 个不同测试**，不是单次执行 447。最后两处状态修改已在 29 项中验证。所有测试均阻断真实 socket/Requests 网络或使用注入响应及临时数据库，不能当作真实 API 证据。

证据：`task5_2_6_preflight_tests.xml`、`task5_2_6_guard_tests.xml`、`task5_2_6_full_tests.xml`、`task5_2_6_repeat_tests.xml`；真实联网证据为 `task5_2_6_result.json` 及正式任务库账本。

## 10. 只读查看与下一步

在根目录 PowerShell 运行以下命令只读查看，不发起 API 请求：

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m verdantrock_leads.cli acra batch status
& $py -m verdantrock_leads.cli acra candidate-detail --id "1f055371-43bb-451a-8aa5-21e761a47c55"
& $py -m verdantrock_leads.cli acra batch review-summary --id "1f055371-43bb-451a-8aa5-21e761a47c55"
& $py -m verdantrock_leads.cli acra batch plan --shards A --codes 23951 --sides primary --max-tasks 1 --request-budget 7 --include-discovery --dry-run
```

不要再执行本次 execute，永久执行标记和 completed 状态将阻断重复使用。原 quality-report 的请求累计主要读取旧 acra_runs/acra_calls，不能当作包含批次侧库的全部请求量；本报告用侧库账本及逐任务统计明确合并口径。

建议后续先对现有 3 个登记候选做独立身份/业务/生产复核，再提出新的小范围分片或次行业授权。当前不请求任何追加额度，不开展其他行业、分片、全国扫描、定时调度、云端、GUI 或泛微同步。
