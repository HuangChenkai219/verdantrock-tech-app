# M1.3.2.1｜本机Windows PowerShell 5.1指南

日期：2026-10-17。**本轮仅开发和离线验收，尚未批准真实GET。不要连续执行整篇。Preflight可只读运行；其余签发/Prepare/Execute须用户明确批准本次单GET后，在独立获准终端操作。**

不要运行原业务或SupplementalDiscovery旧Execute，不复用额度、不删除目录/标记，不关闭TLS，不移除沙箱禁网变量或改用未经批准出口。

## 1. Preflight：零HTTP、只读

```powershell
Set-Location -LiteralPath 'D:\Thoma\Codex files\verdantrock-tech-app'
$python = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Project Python environment missing' }
& $python scripts\m1_3_2_1_trial.py preflight
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; STOP' }
```

检查：Scope=`592e37fad08d2d58ae23e85b613c9c9919369ebafb6fecf5c775b8b1913a050c`；唯一GET URL正确；limits=1/262144/262144；source_evidence_verified=true；investigation_registered=false；三库integrity=ok/FK=0；父业务仍waiting_metadata_admission。

`execution_ready=false`表示尚未获得本次授权，不可手改。日计数应当场读取；当前开发快照8/24不是未来预留。`network_permission=prohibited`必须停；`unconfirmed`也不表示已获准，需实际操作人明确确认本机HTTPS权限。

JSON一律由Python读取，**不把原始环境JSON交给PowerShell 5.1 ConvertFrom-Json**，避免HTTP_PROXY/http_proxy大小写重复键问题。不打印环境值、代理凭据、批准文件全文或身份信息。

## 2. 未来明确批准后：本机授权补全（零HTTP）

```powershell
& $python scripts\m1_3_2_1_trial.py authorize
if ($LASTEXITCODE -ne 0) { throw 'Authorization not completed; STOP and retain evidence' }
```

要求真实交互终端：隐藏输入实际操作人、本人/受托依据、本次单GET批准引用、限定技术用途/许可审查引用及独立环境出站权限。费用未确认零或许可不明时停止，不输入确认词。不得启动Transcript记录秘密输入。

费用确认需输入`ZERO-COST`；核对URL和真实父截止后输入`CONFIRM-RELEASE-GET`。程序记录实际确认时间、生成一次独立ID，不倒签，不延长2026-10-23 00:00+08截止。保护ACL后写Git忽略的：

```text
data/diagnostics/m1_3_2_1_authorization/approval.json
data/diagnostics/m1_3_2_1_authorization/operator_receipt.json
```

已有目录/登记、权限保护失败、超期或网络禁止即停；不能删除后重新签发。

## 3. Prepare：备份、独立登记，零HTTP

```powershell
& $python scripts\m1_3_2_1_trial.py prepare --confirm-new-investigation
if ($LASTEXITCODE -ne 0) { throw 'Prepare failed; STOP' }
& $python scripts\m1_3_2_1_trial.py verify
if ($LASTEXITCODE -ne 0) { throw 'Unable to verify prepared state; STOP' }
```

复用原账本，先查三库、保护目录、生成备份，再追加本次run；没有第二预算数据库。固定执行目录`data/diagnostics/m1_3_2_1_live_approved/`。

核对本次新授权ID/执行ID/Scope，prepared、requests=0、parent_unchanged=true、historical_rows_unchanged=true、source_databases_unchanged=true、ledger_consistent=true、needs_reconciliation=false；三库ok/FK0。**Verify退出码0仅表示报告已生成，仍须核对各字段。**

原已完成调查的“全表快照完全相等”不适合忽略后来获准的新行；不要重写旧快照。以本次Prepare前记录的历史行保护、两个原run整行绑定及来源库hash检查区分合法新增与旧数据变更。保持其他写库业务静止，发现无关变化时先人工核对。

## 4. Execute：唯一联网阶段，只运行一次

```powershell
& $python scripts\m1_3_2_1_trial.py execute --network-confirmed
if ($LASTEXITCODE -ne 0) { Write-Warning 'STOP. Do not rerun; only read-only Verify is allowed.' }
```

必须已经取得本次批准、有效私密授权文件和准备好的独立run，并确认合法出站。程序仅GET固定.1目录，最多1次尝试/256KiB，无HEAD、跳转、重试或子链接跟随。每日额度在发送前持久化检查。

HTTP200只表示接收成功；合法JSON到`completed_pending_review`。所有links/assets只记录不请求，Places入口不是SG定位证明。正文无明确release时保留unknown；显式版本冲突、结构异常、超限或安全异常立即停。

## 5. Verify / 安全导出：只读，不恢复请求

```powershell
& $python scripts\m1_3_2_1_trial.py verify
if ($LASTEXITCODE -ne 0) { throw 'Verification unavailable; preserve evidence' }
& $python scripts\m1_3_2_1_trial.py export --output data\diagnostics\m1_3_2_1_safe_summary.json
if ($LASTEXITCODE -ne 0) { throw 'Export failed; do not overwrite existing reports' }
```

检查requests<=1、bytes_received<=262144、ledger_consistent/evidence_complete/parent_unchanged/historical_rows_unchanged/source_databases_unchanged均true、needs_reconciliation=false、三库ok/FK0。此时TechnicalAdmission/Business RightsGrant仍为false。

原件`release.raw.json`、`evidence_0.json`和`release_analysis.json`在受保护目录。安全摘要不含原文/任意href/操作人/凭据。不要运行原文脚本或自行请求其中链接。

## 6. 失败、中断和恢复核验

prepared且从未领取时，可在同一有效授权/run上执行一次；领取后即使进程意外退出，也不能自动重领。超时、未知结果、落盘失败或Verify发现缺原件时，保留调用和字节占用，进入对账。新进程仅运行Verify/安全导出；不要重跑Execute或Prepare、换ID、退款、恢复备份、重置claimed或修改原状态。

对账/追加执行需要新的明确决定，不由此入口自动处理。只有目录链接、没有文件级定位时，按 [后续决策标准](M1_3_2_1_NEXT_DECISION.md) 评估停止探索或另行建设Locator，不自动开始下一层调查。
