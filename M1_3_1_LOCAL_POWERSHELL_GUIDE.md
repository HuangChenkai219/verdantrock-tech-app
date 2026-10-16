# M1.3.1｜独立本机PowerShell操作指南

**当前只运行Preflight。Prepare/Execute尚未获准；下面后续命令供另行审批后使用。** 不清除网络限制变量，不关闭TLS，不恢复数据库备份或删除标记来重试。

## 1. Preflight：本轮可运行，不联网

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$python = Join-Path $PWD '.venv\Scripts\python.exe'
& $python scripts/m1_3_1_trial.py preflight
if ($LASTEXITCODE -ne 0) { throw 'Preflight失败，停止。' }
```

核对三库integrity=ok/FK=0、版本0007/osm0001/acra_batch0002、七条ACRA候选及现有数据计数。应看到 `actual_http_requests=0`、`execution_ready=false`。不要把它改成true。

当前Codex发现 `CODEX_SANDBOX_NETWORK_DISABLED=1`，不能在该通道执行真实阶段。未来使用独立Windows PowerShell，先由实际网络管理责任人确认允许访问指定官方HTTPS地址；没有禁网标志本身不证明已经获准。

```powershell
# 只检查标志，不修改它，也不输出代理或凭据。
[bool]($env:CODEX_SANDBOX_NETWORK_DISABLED -eq '1')
```

## 2. Prepare：仅在新的明确授权后

授权文件由获准操作人准备并审阅，不能复制旧ACRA/Google/OSM授权。结构如下；占位值必须替换，禁止直接拿示例执行：

```json
{
  "task": "m1_3_1",
  "authorization_id": "m1_3_1_<NEW-UUID>",
  "actor": "<approved operator>",
  "reference": "<new explicit user approval reference>",
  "approved_at": "<timezone-aware timestamp>",
  "expires_at": "<within seven days>",
  "scope_hash": "<current preflight scope_hash>",
  "allow_canonical_audit_writes": true,
  "approve_http_entity_body_metric": true,
  "daily_http_limit": 24,
  "approve_daily_http_limit_override": true,
  "synthetic": false
}
```

两个特别确认：实体字节定义不包含TLS/TCP/报头；24次日上限必须被**明确批准**，否则保留5次且不得静默覆盖。此JSON的true只是未来审批后的示例，本次没有签发。

```powershell
$runDirectory = Join-Path $PWD 'data\diagnostics\m1_3_1_live_approved'
$approvalFile = '<实际获准的approval.json绝对路径>'
& $python scripts/m1_3_1_trial.py prepare --directory $runDirectory --approval $approvalFile --confirm-new-authorization
if ($LASTEXITCODE -ne 0) { throw 'Prepare被拒绝；不要换ID或目录重试。' }
```

Prepare读取并备份三库，通过SQLite backup API生成一致副本；在**原data/leads.sqlite3**中只追加本试点provider_runs授权/执行记录。企业处理副本位于runDirectory。没有建表或迁移；不得将备份/副本账本当作第二个真实额度权威。

该操作会产生经过明确审批的正式账本追加，因此不能在当前“仅离线开发”授权下运行。目录已存在或campaign已存在即拒绝；失败备份保留，不自动清理历史。

## 3. Execute：发现阶段，最多5次后暂停

仅在新授权和本机合法出站权限已确认后：

```powershell
& $python scripts/m1_3_1_trial.py execute --network-confirmed
if ($LASTEXITCODE -ne 0) { throw '真实阶段已停止。先Verify，不要再次Execute。' }
```

正常预期：STAC一次、许可页三次、S3目录一次，随后 `waiting_admission`。这不是企业采集成功。目录不翻页，不自动读取任何Parquet页脚/数据块。

人工核对保存为纯文本的 `licence_0.txt` 至 `licence_2.txt`、实际release、目录和ETag。不要直接把未审HTML作为应用界面执行。

## 4. 准入后继续数据阶段：不是重试，也不增加额度

必须先取得精确资产的页脚安全依据，必要时单独申请技术元数据检查权限，详见LIVE_READINESS。没有证据不能编造hash、不能填“已验证”。

Admission文件必须包含：

- `release`：本批次发现的原release，不换版本。
- `assets`：目录中选定的**一个**文件，精确url/size/etag。
- `document_sha256`：与本批次三份许可文档实际hash一致。
- `map_permission`：M1.3的OvertureMapPermission/RightsGrant，SG/place/该release，company_name/address/industry_category及所需坐标、API/关联/导出用途明确通过审查。
- `footer_safety_evidence`、`footer_sha256`：以该资产URL为键，提供可靠安全证据引用及真实hash。
- `reviewer`、`approved_at`：实际审核记录，不能引用fixture作为正式依据。

只有在用户明确同意实际准入资料和数据阶段后：

```powershell
$admissionFile = '<实际获准的admission.json绝对路径>'
& $python scripts/m1_3_1_trial.py execute --network-confirmed --admission $admissionFile
# 无论成功与否，下一步均为只读Verify，禁止自动重试。
& $python scripts/m1_3_1_trial.py verify
```

数据阶段先复查锁定release，全部Range计入同一原额度；ETag/hash变化、字段/许可异常、版本漂移即停。不会自动切源、增加预算或另建批次。受控读取后仅处理隔离副本，并本地重复导入一次，不为幂等测试联网。

## 5. Verify与停止条件

```powershell
& $python scripts/m1_3_1_trial.py verify
```

Verify只读展示调用、HTTP状态、实体观察量/保守占用、pending和安全诊断。核对原业务行hash及历史账本行hash，源库应未变；主库只允许本次授权的provider_runs/provider_usage追加，不能要求此时主库整文件hash仍不变。

| 状态 | 操作 |
|---|---|
| waiting_admission | 仅准备实际证据；相同批次可在明确审核后继续，原5次不退回 |
| completed | 技术处理结束；查看样本/幂等/导出统计，仍不代表有效客户 |
| partial | 预算或处理上限/部分资产；不宣称覆盖完整，不自动补采 |
| blocked/failed | 查看安全码并停止，不换字段、版本、来源或授权继续 |
| needs_reconciliation/pending | 不重发；保留原预留和账本，提交人工对账 |
| running且进程意外退出 | 不再次Execute；检查进程与账本，按中断事件对账 |

没有独立证据时关系、生产、工厂与销售资格保持unknown/pending。本指南不授权正式关系写入、每日调度、全国采集或桌面开发。
