# 任务 5.2.8｜执行摘要与停止状态

日期：2026-10-14。**没有完成三个企业数据采集任务；B 最新元数据发生版本变化，安全停止。**

## 已实际执行

1. 核对三个 Dataset ID 与已有真实官方目录、原 Scope Hash、现有 RightsGrant、请求额度和历史任务。
2. 相关离线预检 66 项通过；三库 integrity_check=ok、外键错误 0，执行前创建三份备份。
3. 为三个明确条件保存任务，建立独立授权和一次性执行标记；B 未预先启用。
4. 发出一次真实 B metadata GET，HTTP 200、12,853 字节、0.973 秒。
5. 确认 B 九列映射；新版本与计划不符，记录 `source_version_changed_replan` 并停止。没有 Initiate、Poll 或下载，没有 A/C 请求。
6. 请求后再次核对全部旧行和文件；最终完整回归 **468 passed、0 failed，215.16 秒**。离线 Dry Run 已生成更新版本后的预览，未创建新授权或新执行任务。

## 授权与实际消耗

| 项目 | 授权上限 | 实际 |
|---|---:|---:|
| HTTP 请求 | 18 | 1（B 元数据200） |
| Poll | 6，总量；每任务2 | 0 |
| 文件字节 | 每任务2MiB，总量6MiB | 0 |
| 处理企业行 | 每任务20，总量60 | 0 |
| 新候选/复核/行业关联 | 未预设数量 | 0 / 0 / 0 |
| API 费用估算 | US$0 | US$0，无账单核验 |

批次执行 ID `711e4ecf-e121-43ee-8c6c-09d55888cbd8`；授权 `acra_batch_task5_2_8_60160d1f-05bd-4ff1-8ab5-86f7f8c843c2`；新调用 `f1a08009-eb22-4fb1-9877-382a67eb1c73`。旧授权均未使用。停止后没有第二次请求，没有 Google、Overpass、商业 API 或官网访问。

## 三任务的停止位置

| 任务 | 停止位置 | 数据验收 |
|---|---|---|
| B Primary23951 | 元数据后、Initiate 前；failed；enabled=0 | 未通过：未取得企业文件 |
| A Secondary23951 | planned；未发送请求 | 未执行 |
| C Primary23959 | planned；未发送请求 | 未执行 |

没有 waiting、partial 或已发起的下载任务可继续 Poll。企业返回数量 unknown；实际接收行数 0 不表示查询结果为空。跨分片同 UEN、跨规则和新行业案例本次均未真实验证。

## 版本与 Scope Hash

B 计划版本 `2026-09-16T02:00:35+00:00` → 真实版本 `2026-10-14T09:16:54+00:00`。

原 Hash：`b87dba3912f5685f1d2054371303ff063dffbf3d2860c7fb0f6655acd483a703`。

只替换已证实的 B 版本后，离线预览 Hash：`8a73087cbff00bceaf9b5eb1a6cda2cc08747b794073fe6e06d109c8b0d6e87a`。A/C 尚未真实核对当前版本，因此这个预览不是可以直接执行的最终新授权。

既有扩展计划要求版本变化停止重规划；本次实际授权记录锁定原 Hash。没有静默修改计划、已签发授权或旧标记。

## 数据保护

正式企业5、OSM27、Google IDs38、ACRA候选3、复核42、字段证据33均保留，旧行与来源观察、人工动作不变。三库版本0007/osm0001/acra_batch0001不变。

任务库新增3 jobs、1 grant、1 call、1 schema_history；B 元数据版本/结构按真实响应更新但未启用。无正式企业或候选写入，无原始 CSV、签发 URL、响应企业内容或密钥保存。

## 可执行的只读 PowerShell 检查

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$py = '.\.venv\Scripts\python.exe'
& $py scripts/task5_2_8_batch_trial.py verify
& $py -m verdantrock_leads.cli acra batch status
& $py -m verdantrock_leads.cli acra batch quality
& $py -m verdantrock_leads.cli acra batch plan-selected --select B:primary:23951 --select A:secondary:23951 --select C:primary:23959 --max-tasks 3 --request-budget 18 --dry-run
```

`execute` 已被一次性标记保护，重复运行会在联网前停止；不要删除标记来继续。

## 下一次最小计划

需要新的明确授权确认数据版本刷新与 Scope Hash 重规划；保持三个 Dataset ID、SSIC方向/代码、Local Company、九列和原资源限制不变。建议明确允许各任务首次元数据确定当前发布版本，并固化新 Hash；后续下载前版本/结构仍必须一致，漂移即停止。

三个任务最坏仍为18 HTTP（各 metadata1 + initiate1 + poll2 + recheck1 + file1）、6 Poll、6MiB、60行、US$0估算。首次元数据应作为该流程中的请求复用，不能额外增加预检请求而突破额度。新执行保存独立授权/账本并保护本次失败及未执行状态；没有自动创建恢复授权，也没有继续使用本次剩余17次。

不扩大其他行业、分片或国家，不自动进入调度、云端、泛微或桌面软件开发。

详细证据：[验收报告](<D:/Thoma/Codex files/verdantrock-tech-app/TASK5_2_8_ACCEPTANCE_REPORT.md>)、[数据质量报告](<D:/Thoma/Codex files/verdantrock-tech-app/TASK5_2_8_DATA_QUALITY_REPORT.md>)、[真实账本与结果](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_result.json>)、[最终测试 XML](<D:/Thoma/Codex files/verdantrock-tech-app/data/diagnostics/task5_2_8_final_tests.xml>)。
