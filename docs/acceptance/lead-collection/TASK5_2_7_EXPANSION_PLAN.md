# 任务 5.2.7｜三任务扩展与待授权执行计划

范围：离线开发、审计、Dry Run；本阶段不创建实际授权、不调用数据 API。

## 离线工程实施计划

- [x] 为既有 Planner 增加明确的 shard/side/code 选择列表，避免笛卡尔展开额外任务。
- [x] 改进登记主体的跨任务统计、两个已返回 SSIC 字段的关联和按任务记录的观察；保持 UEN 主体及人工状态。
- [x] 为 partial、waiting 和多任务恢复补充离线质量与预算验证。
- [x] 使用任务 4 的字段模型生成待准入的独立核实任务，不创建 Company/FieldEvidence 或确认值。
- [x] 最终完整回归 459 passed、0 failed（180.29 秒），三库及旧文件完整性一致；12 个新增回归用例通过。

改动位置：ACRA batch/planning/quality/CLI；任务 4 的纯核实计划工具；隔离测试与验收证据。复用 FilteredDownloadClient、RightsGrant、DTO 和现有人工复核，不迁移或修改正式数据库。

## 三个任务及数据集来源

| 标记 | 分片 | 过滤 | Dataset ID | 本地目录版本 |
|---|---|---|---|---|
| A | B | Primary 23951 + Local Company | d_3a3807c023c61ddfba947dc069eb53f2 | 2026-09-16T02:00:35+00:00 |
| B | A | Secondary 23951 + Local Company | d_8575e84912df3c28995b8e6e0e05205a | 2026-09-16T02:00:50+00:00 |
| C | C | Primary 23959 + Local Company | d_c0650f23e94c42e7a20921f4c5b75c24 | 2026-09-16T02:00:37+00:00 |

B 的 ID 来自任务 5.2.6 真实官方 collection 2 API 保存的目录，origin=official_api、synthetic=0；未猜测或写入新硬编码数据集配置。B 当前停用、needs_schema_check；本阶段保持该状态，未来授权执行前显式启用并独立验证。

## 请求与资源上限

复用本地已验证的官方集合目录，不重新请求目录。每任务独立获取元数据一次，并在文件下载前再次复核：metadata 1 + initiate 1 + poll 最多 2 + metadata recheck 1 + file 1 = 最多 6 HTTP。

整个批次建议上限 **18 HTTP、6 Poll、3 个文件各 2 MiB（合计 6 MiB）、每任务处理最多 20 行（合计 60 行）**。API JSON 每响应最多 64 KiB，15 个 JSON 响应加文件的正文接收上限约 6.94 MiB，未包括网络头部。

若将来明确授权额外一次目录刷新，则范围变为 19 HTTP、正文上限约 7 MiB；本计划推荐 18 次方案，目录刷新不得暗中增加。公开 API 费用估算 US$0，不增加 Google 或商业 API 预算。

Init/Poll 使用 `https://api-open.data.gov.sg/v1/public/api/datasets/{id}/...` 的已验证 GET JSON body；元数据使用 `https://api-production.data.gov.sg/v2/public/api/datasets/{id}/metadata`。仅投影已有九个非个人登记字段；每个任务单一 EQ SSIC + Local Company，未使用多代码 OR 或无过滤 CSV。

## 待授权门槛

实际执行前需要新的明确用户授权、独立授权与执行账本、备份、每分片当前版本/结构核对。元数据若与本地锁定版本不一致，应停止并重新规划，不能静默换用新版本。

不得复用任务 5.2.6 未使用的第七次额度。2 次 Poll 未就绪则保留 waiting；不得重复 Initiate。需要新的 Poll 额度时提交恢复范围及最小新额度，不能修改原授权上限。失败停止、保护其他已完成结果；文件超限拒绝，行数超过 20 标 partial，未处理范围保持未知。

## 实际 Dry Run 与离线验收

已实际生成 `data/diagnostics/task5_2_7_dry_run.json`，没有保存新执行任务或实际授权：

| 标记 | 稳定任务 ID | 预览状态 | 执行条件 |
|---|---|---|---|
| A：B Primary 23951 | 4ed657ee-056b-5ea9-ace6-1cb9bc0afa8f | disabled | 新授权、显式启用 B、独立验证 B 元数据/九列/版本 |
| B：A Secondary 23951 | d34e6967-10e4-5871-89ff-71ec30505817 | ready_for_authorization | 新授权、A 当前元数据核对、首次真实验证 Secondary 过滤 |
| C：C Primary 23959 | a8b881e7-1b7a-5bfb-b049-27518106746f | ready_for_authorization | 新授权、C 当前元数据核对、首次真实验证 23959 过滤 |

批次 Scope Hash：`b87dba3912f5685f1d2054371303ff063dffbf3d2860c7fb0f6655acd483a703`。

ready_for_authorization 只是既有结构可供预检；executable 仍为 false。真正执行前，每个分片都获取自己的元数据，不借用 C 的 c_* ID。本地版本若变化，将产生重新规划要求，不更新旧授权继续执行。

PowerShell 只读预览：

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m verdantrock_leads.cli acra batch plan-selected --select B:primary:23951 --select A:secondary:23951 --select C:primary:23959 --max-tasks 3 --request-budget 18 --dry-run
& $py -m verdantrock_leads.cli acra batch quality
& $py -m verdantrock_leads.cli acra verification-plan
```

本地目录可安全作为 Dataset ID 的既有来源，因为实际执行仍校验各自元数据。目录重用不证明其永久有效；404、ID/名称/版本不一致或结构变化时停止，不盲目寻找新 ID。

获得上述三任务明确授权后，才可备份、启用 B、`save-selected` 保存范围，并新建 `acra_batch_v1` 的独立实际授权和执行记录。当前没有 issued_at、actor、authorization_id 等新实际授权记录，不把此计划当作许可。

## 等待、恢复和重复保护

本批次的两个 Poll 是每任务、每授权的上限，全部最多六个。2 次 Poll 尚未就绪时保留 initiated_at、原 schema 和 waiting 状态，继续保护其他任务已完成结果。resume 可以跳过已完成/partial/skip_unchanged 的任务，但不能再次下载它们。

原授权某任务 Poll 已耗尽时，恢复会在新 HTTP 之前停止，不能消耗剩余请求去无意义获取元数据后再撞 Poll 限制。需要追加 Poll 时另行提请恢复授权：单个等待任务保守需要 **最多 5 HTTP（恢复元数据 1 + Poll 2 + 版本复核 1 + 文件 1）**，不重复 Initiate；若首 Poll 就绪只需 4。当前不创建此追加授权。

恢复前发现同版本结构/已识别类型变化也停止，不替换原已发起任务的 schema 或过滤体。partial 保留 20 行样本、文件总记录数未知及至少 21 行的界限，不改成 completed，也不自动扩大处理量。

## 许可与验收层次

沿用现有 Singapore Open Data Licence / RightsGrant 和九字段投影。不查询官网、电话、邮箱或人员资料；这些信息需要独立合法来源及人工核实。字段内容只在来源允许的登记暂存和证据范围内使用，不自动生成正式销售客户。

真实试点逐任务分别验收 HTTP/文件获取、行和字段校验、合规活跃暂存、UEN 判重、行业关联与复核。返回合法空文件只证明协议，不证明整个分片没有企业。没有跨任务真实同 UEN 时，注明未形成真实案例；模拟测试不替代这一验收。

本阶段三个任务的企业结果均未取得，联网次数 0。离线能力已经具备；需要新的明确授权后，才能进入三个限定任务的真实预检及采集。
