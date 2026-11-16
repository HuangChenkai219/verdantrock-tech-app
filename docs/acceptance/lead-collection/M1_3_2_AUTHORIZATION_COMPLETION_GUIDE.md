# M1.3.2｜固定授权草稿补全指南

日期：2026-10-17（Asia/Singapore）。本轮仅离线补全、验证、等待最终审核；没有Prepare、Execute或HTTP步骤。

## 1. 不变的输入与输出

- 输入：`data/diagnostics/m1_3_2_authorization_review_20261017/authorization.draft.json`。
- 唯一ID：`m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`。
- Scope：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`。
- 本机补全成功后输出到同目录的`finalized/`：`approval.json`、`operator_receipt.json`、`preflight.json`。保留原始草稿，不覆盖之前的审批证据；完整文件沿用同一个ID，不创建第二份预算。
- 先创建空输出目录并设置NTFS DACL，仅当前Windows SID和SYSTEM具有目录继承权限，再写入身份资料。Windows SID仅用于保护文件，绝不作为实际操作人身份。ACL失败立即停止，不写身份文件。公司管理员的所有权恢复等系统权限不因此消失，这不是磁盘加密。
- 输出必须通过`git check-ignore`，不提交或上传身份回执、完整Preflight及批准文件。

## 2. 时间记录规则

原批准日期保留为**2026-10-16，Asia/Singapore**；原消息精确时间未知，不补造。

本机操作者在最后确认后，程序用实际当前UTC时钟填写`approved_at`，含义是“此刻明确确认并落实原批准”，不是原消息时间。`operator_receipt.json`另存`original_approval_date`、`original_approval_exact_timestamp=null`、`confirmed_at`及时间语义。

操作者必须输入`ACCEPT-CUTOFF`明确接受固定截止：**2026-10-23 00:00:00+08:00**。该日期比按原批准精确时刻推算的7日更保守；不从补全当天延长7日。已到截止、电脑时间异常或超出批准窗口时拒绝。请先确认本机系统时间正确，不修改系统时钟绕过校验。

## 3. Windows PowerShell 5.1步骤

在用户本人或另经明确授权者操作的独立Windows终端运行，使用现有虚拟环境：

```powershell
$ErrorActionPreference = 'Stop'
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$m132Python = Join-Path $PWD '.venv\Scripts\python.exe'

# 只读：原草稿、Scope、原唯一账本、三库完整性；不请求网络。
& $m132Python scripts/m1_3_2_finalize_authorization.py check
if ($LASTEXITCODE -ne 0) { throw '只读检查失败，停止。' }

# 必须确认这是获准的独立终端。禁止清除网络限制变量或关闭TLS。
if ($env:CODEX_SANDBOX_NETWORK_DISABLED -eq '1') {
    throw '当前通道明确禁网，停止；不要删除或覆盖变量。'
}

# 离线交互：不会Prepare，不会访问任何外部站点。
& $m132Python scripts/m1_3_2_finalize_authorization.py complete
if ($LASTEXITCODE -ne 0) { throw '未完成补全；保留原ID和现有文件，停止核查。' }

# 只读重新验证，不打印操作人或联网许可依据。
& $m132Python scripts/m1_3_2_finalize_authorization.py verify
if ($LASTEXITCODE -ne 0) { throw '本机验证失败，停止。' }
```

无禁网变量不等于获准联网。隐藏输入依次要求：

| 提示 | 实际操作 |
|---|---|
| Actual operator | 输入本人姓名或公司可追溯标识，隐藏、不回显 |
| SELF / DELEGATED | 用户本人选择SELF；另经明确授权者选择DELEGATED |
| Delegation reference | 仅受托人输入，隐藏记录明确委托依据，不能凭Windows登录身份推定 |
| Network permission reference | 隐藏输入谁批准该独立终端访问本批指定官方HTTPS及依据；不是填写“没有变量” |
| ACCEPT-CUTOFF | 明确确认上述固定截止日期 |
| CONFIRM-M132 | 确认本人/受托身份、出站许可及“当前时间落实原批准”的准确性 |

这些是实际操作人的声明及可追溯引用，不伪称已独立验证公司网络管理系统。不要输入API Key、密码、完整敏感URL等无关凭据。程序不启用PowerShell Transcript，不打印隐藏输入；屏幕录制和外部终端日志须按公司安全要求管理。

## 4. JSON兼容修复

不要在Windows PowerShell 5.1中将原Preflight通过其大小写不敏感对象转换。JSON中的`HTTP_PROXY`和`http_proxy`是两个不同键，新入口使用Python `json`分别保留；仅对完全相同的重复键拒绝。无需升级PowerShell，也不能通过删除键或大小写归一化修复。

如需保存原CLI JSON用于审计，使用原CLI的`--output`参数，让Python直接以UTF-8独占创建文件。不要用PowerShell重写原JSON；目标已存在则停止核查，不覆盖历史文件。例如只读另存（可选，不能反复覆盖）：

```powershell
& $m132Python scripts/m1_3_2_trial.py preflight --output data/diagnostics/m1_3_2_local_preflight_raw.json
if ($LASTEXITCODE -ne 0) { throw '原始Preflight保存失败，停止。' }
```

`complete`会把完整新鲜Preflight保存到ACL保护目录，不把它当作已满足官方资产许可的证明。控制台只返回安全字段摘要。不要把未脱敏文件粘贴进聊天或Git。

## 5. 成功、失败与首次Prepare判断

成功标志：`status=completed_offline_pending_user_review`，随后Verify返回`validated_pending_final_user_review`、`authorization_file_validated=true`。当前工具的`allow_first_prepare=false`有意保留，表示仍须用户审核；不是要手动改成true。

最终审核前，**不进入首次Prepare**。本机补全和验证通过、用户审阅放行、实际终端出站获准、原ID未注册、原账本尚有额度后，才具备后续首次Prepare的必要条件。本指南没有Prepare命令；本轮不会执行。

失败或中断时保留原草稿、ID、已生成目录及全部证据；不删除`finalized`重跑，不生成新ID。若目录为空或仅有部分文件，应由用户审核后处理同一身份的补全过程，不能用作重新获得额度的机制。

原账本按UTC计日，24是当日总上限，须扣除既有同日Overture请求。当前时点余量不是预留；真正逐次请求仍由原唯一UsageLedger控制。24整批、32MiB实体、3技术Range等不变。技术footer接收不产生业务RightsGrant；release、单资产URL/ETag、许可、字段及结构仍须后续真实证据核验。
