# M1.3.2 SupplementalDiscovery｜Windows PowerShell 5.1 操作指南

日期：2026-10-17。**本轮只交付入口与离线验收，没有执行真实调查。以下 authorize/register/execute 仅供用户审阅交付并明确确认后，在独立获准 Windows 终端手动运行。不要整篇连续执行。**

这不是原业务 Prepare/Execute，不会解锁 Parquet、技术准入或企业资料入库。禁止复用旧授权、删除标记、复制备份恢复额度或重新签发新 ID 重试。

## 1. 本机 Preflight（只读、零网络）

从 Windows 开始菜单独立打开 Windows PowerShell，确认该环境获公司允许出站 HTTPS；如果仍显示禁止，不修改变量，不在同一受限通道换出口。

```powershell
Set-Location -LiteralPath 'D:\Thoma\Codex files\verdantrock-tech-app'
$python = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Existing project virtual environment missing' }
& $python scripts\m1_3_2_supplemental_trial.py preflight
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; STOP' }
```

应人工核对：

- 三库 `integrity=ok`、`foreign_key_errors=0`；新调查 `investigation_registered=false`。
- 原 Scope `0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`，原 Execution `a7a21e88-7151-4204-a231-3a9eb7827dbb`。
- 父状态 `waiting_metadata_admission`、release `2026-09-23.1`、父请求 5。
- 新 Scope `a9864b727e1a60f45b94b4fd4a447a8fd405c18b8b2e2b3329a4a7f436c58cd3`；限额 3 / 786432 / 262144；日上限 24。
- 读取即时日计数，不能把历史快照 5 当作永远不变。预算不足时停止，不安排跨日重领或追加。
- `network_permission=unconfirmed` 只表示未检测到禁止，**不表示已有联网许可**；须实际操作人下一步明确确认。`prohibited` 时必须停止。
- `execution_ready=false` 是签发前默认关闭的正常结果，不可手改。

所有 JSON 由 Python 读取。**不要将环境检查原始 JSON 交给 PowerShell 5.1 ConvertFrom-Json**，它可能把 `HTTP_PROXY` 和 `http_proxy` 当作重复键。需要保留结果时可用 `Out-File -Encoding ascii` 原样保存脚本的 ASCII JSON；不要打印环境变量值、代理凭据或原授权全文。

## 2. 独立授权文件（零 HTTP，不登记账本）

仅在用户批准真实执行、操作人明确掌握本机联网权限、且未到原截止时间时运行：

```powershell
& $python scripts\m1_3_2_supplemental_trial.py authorize
if ($LASTEXITCODE -ne 0) { throw 'Authorization completion failed; STOP and preserve files' }
```

必须使用可安全隐藏输入的真实交互终端。依提示输入实际操作人、SELF/DELEGATED、真实批准引用和该独立终端网络许可引用；受托人还需输入真实委托依据。不要把身份和批准引用放在命令行或 PowerShell Transcript 中。

程序显示父授权真实截止时间，并要求输入 `CONFIRM-SUPPLEMENTAL`。记录实际确认时刻，截止不得晚于 `2026-10-23T00:00:00+08:00`；不会倒签或延长原批准。生成一次独立 UUID，保存受 ACL 保护且 Git 忽略的：

```text
data/diagnostics/m1_3_2_supplemental_authorization/approval.json
data/diagnostics/m1_3_2_supplemental_authorization/operator_receipt.json
```

若已有目录、已登记、私密输入不可用、ACL 失败、网络禁止或授权过期，停止；不要删除目录后重来，不手改 scope/synthetic/confirm 标志。

## 3. 本机登记（零 HTTP；备份后只追加本次账本）

```powershell
& $python scripts\m1_3_2_supplemental_trial.py register --confirm-new-investigation
if ($LASTEXITCODE -ne 0) { throw 'Registration failed; STOP and inspect preserved evidence' }
& $python scripts\m1_3_2_supplemental_trial.py verify
if ($LASTEXITCODE -ne 0) { throw 'Read-only verification failed; STOP' }
```

先设置执行目录 ACL、备份三库，后追加新 provider_runs；使用原 `data/leads.sqlite3`，不另建预算库。固定执行目录：

```text
data/diagnostics/m1_3_2_supplemental_live_approved/
```

核对新 Authorization ID、Execution ID 和新 Scope；状态 prepared，requests=0，parent_unchanged=true，ledger_consistent=true，needs_reconciliation=false，历史行及两份来源库不变、三库完整性正常。**Verify 退出码 0 仅表示报告生成成功，仍须检查这些布尔字段，不能只看退出码。**

`backup_*.sqlite3` 仅供数据保护，绝不能恢复为新的可消费权威。保持其他写库业务静止，以便历史 hash 核验可解释；若发生无关并发变更，停止并人工核对，不覆盖。

## 4. 单次受控调查（唯一联网步骤）

仅在前三阶段全部核对通过、网络许可确认有效、授权未过期时运行一次：

```powershell
& $python scripts\m1_3_2_supplemental_trial.py execute --network-confirmed
if ($LASTEXITCODE -ne 0) { Write-Warning 'STOP. Do not rerun Execute; run read-only Verify only.' }
```

顺序仅为 STAC、Apache 正文、Foursquare NOTICE。最多 3 次 GET，单实体 256KiB、总实体 768KiB；每次持久化预留、共享 UTC 日 24 次，不重定向、不重试、不 HEAD、不追加参数、不跟随 STAC href。

状态 `completed_pending_review` 仅说明三份技术资料已取得，**不表示许可、SG 资产定位或企业采集通过**。HTTP 3xx/4xx/5xx、未知状态、超限、STAC 结构或版本变化、IO/安全错误均立即停止，不请求剩余项。

## 5. 只读 Verify 与安全结果导出

```powershell
& $python scripts\m1_3_2_supplemental_trial.py verify
if ($LASTEXITCODE -ne 0) { throw 'Unable to generate verification; preserve all records' }
& $python scripts\m1_3_2_supplemental_trial.py export --output data\diagnostics\m1_3_2_supplemental_safe_summary.json
if ($LASTEXITCODE -ne 0) { throw 'Export failed; do not overwrite an existing result' }
```

导出只读、排他创建，不能覆盖已有文件；只包含安全摘要，不包含原文、任意 href、身份、代理值或凭据。导出到固定 data/diagnostics 下 Git 忽略的路径。

确认父状态和原五次历史不变；本次请求<=3、bytes_received<=786432；同日合计不能超24；needs_reconciliation=false、ledger_consistent=true、evidence_complete=true、parent_unchanged=true、historical_rows_unchanged=true、source_databases_unchanged=true，三库 integrity=ok/FK=0。

需要人工审核的原件和旁车在受保护执行目录中；不要将正文贴入控制台或公开仓库，不运行其中脚本。`stac_analysis.json` 只列真实节点/链接和声明，任何 href 都未自动访问，单资产仍未自动选定。

## 6. 异常、中断与人工恢复规则

不重跑 execute，不重复 authorize/register，不换 ID，不删除账本/标记/目录。进程被中断、超时、未知响应或证据未落盘时，预留和调用保持，Verify 会显示需要对账。先保存只读报告，由人工根据 request_id/usage_id、实际原件/hash 和原账本对账；本入口没有自动重发、退款、恢复或第二次授权命令。

即使未使用满 3 次，也不得自行更换端点或沿 STAC 子链接继续。需新调查时先提交精准追加方案。当前补充调查不能进入原 Parquet Range、TechnicalAdmission、Business RightsGrant、M2 调度或其他业务。
