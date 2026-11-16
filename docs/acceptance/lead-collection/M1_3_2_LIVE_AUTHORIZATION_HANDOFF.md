# M1.3.2｜批准后本机交接（固定ID更新）

更新日期：2026-10-17，新加坡时间。用户已批准原范围；本轮只完成授权补全及本机登记，不执行Prepare/Execute。

## 当前唯一交接入口

使用 [授权补全指南](M1_3_2_AUTHORIZATION_COMPLETION_GUIDE.md) 和 [最终核对摘要](M1_3_2_AUTHORIZATION_FINAL_CHECK.md)。必须复用原authorization.draft.json及唯一ID：

`m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`

之前本文件的UUID生成代码已停用并移除，避免重复签发。原始待核验草稿和review_evidence.json保留，不覆盖、不倒签。未来本机确认后，只在受保护子目录输出同一ID的完整approval.json和独立确认回执。

## 离线操作

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$m132Python = Join-Path $PWD '.venv\Scripts\python.exe'
& $m132Python scripts/m1_3_2_finalize_authorization.py check
if ($LASTEXITCODE -ne 0) { throw '只读检查失败，停止。' }
# 用户本人或已明确获授权者确认后，才进行离线交互补全：
& $m132Python scripts/m1_3_2_finalize_authorization.py complete
if ($LASTEXITCODE -ne 0) { throw '补全失败，保留证据，不删除标记重跑。' }
& $m132Python scripts/m1_3_2_finalize_authorization.py verify
```

身份和联网许可依据通过隐藏输入登记，不根据Windows用户名推定人名。原批准日期2026-10-16保留，approved_at表示本次实际明确确认时刻；旧消息精确时刻仍unknown。截止日期必须交互确认，固定不晚于2026-10-23 00:00:00+08:00。

Windows PowerShell 5.1下不把原始JSON送入大小写不敏感对象解析。新入口使用Python标准json，HTTP_PROXY/http_proxy分别保留，真实重复的同名键拒绝；不删除任何一个键来掩盖错误。完整本机Preflight保存在私有目录，控制台仅安全摘要。

## 后续真实阶段

本轮停止在文件补全。首次Prepare要等用户审阅本机Verify结果，并确认当前实际环境获准；当前Codex仍禁网，不能绕过。发布、精确单资产、技术及业务许可门禁继续保留。

未来真实流程仍见 [原分阶段指南](M1_3_2_LOCAL_POWERSHELL_GUIDE.md) 第2–6节。24次整批/同账本当日额度、32MiB实体、3次技术Range、2MiB footer等范围不变，不自动重试、重定向、换资产或Provider。技术接收批准不等于业务RightsGrant。任何不满足条件、partial、pending或needs_reconciliation均按原规则停止，不恢复备份取回额度。

2026-10-16及2026-10-17此前离线检查和未执行事实保留在原验收报告、授权核对摘要及data中的历史证据中。新指南不改写过去的通过或失败记录。
