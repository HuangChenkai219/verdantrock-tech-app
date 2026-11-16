# M1.3.2｜授权补全最终核对摘要

日期：2026-10-17，Asia/Singapore。不含真实操作人或网络审批详情。

## 当前判断

**当前不允许进入首次Prepare。** 离线补全入口已实现、验证；真实操作人尚未在本机输入，完整approval.json尚未生成，当前Codex仍明确禁网。本轮没有冒充操作人完成登记。

先按 [补全指南](M1_3_2_AUTHORIZATION_COMPLETION_GUIDE.md) 在获准的独立Windows终端完成隐藏输入及Verify，再提交安全结果给用户最终审核。即使文件验证成功，工具仍保留allow_first_prepare=false等待审核；不得手改该结果。本指南不调用Prepare或Execute。

## 固定ID、时间和边界

| 项目 | 核对结果 |
|---|---|
| Authorization ID | `m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`，复用原草稿，无新UUID |
| Scope Hash | `0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab` |
| 原批准日期 | 2026-10-16，Asia/Singapore；精确旧消息时刻仍unknown |
| approved_at | 仅本机操作者最终明确确认后按真实时钟填写，含义是当前落实原批准，不倒签 |
| 独立确认回执 | 保留original_approval_date、original_approval_exact_timestamp=null、confirmed_at及时间语义 |
| expires_at | 必须交互确认固定2026-10-23 00:00:00+08:00；不从补全当天延长7日 |
| 操作人 | 隐藏输入本人可追溯标识；受托人另填明确委托依据；不从Windows用户名推定 |
| 联网许可 | 待操作人明确确认该独立终端的合法出站权限及依据；声明不冒充独立网络系统证明 |
| 技术Footer接收 | 原已批准的有限内存接收边界保留，不能自动获得业务RightsGrant |
| release / 精确资产 / RightsGrant | 仍待后续真实审核，未填造或放宽门禁 |

24次整批、32MiB实体、8MiB单响应、3技术Range、2MiB footer、16MiB解码、5000候选、100地点、1MiB导入和零重试/重定向均不变。唯一预算权威仍为原provider_runs/provider_usage。原账本UTC日已记录Overture尝试0次；快照余额不是预留，后续须实时扣除同日已有消耗，跨日不重置整批额度。

## 本机安全操作

完整输入保留在原草稿同目录finalized/的approval.json、operator_receipt.json及preflight.json。原草稿和review_evidence.json不覆盖。先确认Git忽略并设置新目录NTFS DACL，再写身份；仅当前SID及SYSTEM继承访问，SID只用于文件保护。系统管理员的所有权恢复能力不因此消失，这不是磁盘加密。重复补全或已有输出目录立即停止，不能删目录、换ID续额。

身份及许可引用不进入命令行参数或控制台；关闭回显失败则拒绝输入，不退化为回显输入。**本轮真实身份目录尚未创建**；NTFS成功及失败已在隔离临时目录验证。

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$m132Python = Join-Path $PWD '.venv\Scripts\python.exe'
& $m132Python scripts/m1_3_2_finalize_authorization.py check
if ($LASTEXITCODE -ne 0) { throw '只读检查失败，停止。' }
& $m132Python scripts/m1_3_2_finalize_authorization.py complete
if ($LASTEXITCODE -ne 0) { throw '补全失败，保留证据并停止。' }
& $m132Python scripts/m1_3_2_finalize_authorization.py verify
if ($LASTEXITCODE -ne 0) { throw '本机核验失败，停止。' }
```

上述仅离线输入与验证；当前明确禁网的Codex通道不应进行complete。独立终端没有禁网变量也不等于有合法出站权限。输入操作说明及截止确认词见指南。完成后只提交安全摘要，不上传私有身份回执。

## PowerShell兼容及实际验证

- 已在Windows PowerShell **5.1.26100.9711**真实子进程用合成JSON复现DuplicateKeysInJsonString；新check入口在同一5.1进程Exit Code=0。
- 新入口使用Python标准JSON解析，保留HTTP_PROXY与http_proxy；完全相同的重复键拒绝。不删键、不归一化、不经PowerShell重写原JSON。原CLI可通过--output直接生成UTF-8文件。
- 两份旧操作指南已移除旧新ID生成器和原JSON的大小写不敏感转换管道。没有修改采集器、UsageLedger、Caps或MetadataApproval门禁。
- 最终补全工具 **19项通过**；相关传输、Parquet、元数据及原试点回归 **82项通过**，均0失败/错误/跳过。82项包含较早18个补全用例，与最终19项重叠，不能相加作为全量测试数。隐藏输入加固及安全状态字段由最终19项再次验证。
- 首次受限环境相关回归在本地异步环节主动停止，不作为通过证据；最终相关回归在仅允许回环的守卫下完成，外部DNS及Provider HTTP禁用。没有重复执行整个862项历史全量回归。
- 证据：data/diagnostics/m132_completion_current.xml、m132_completion_verified.xml、m132_completion_safety_check.json。

## 正式数据保护及证据修正说明

本轮读回三库，逐一与原审批目录preflight.json中**三个明确文件名的完整SHA256**核对，均一致，integrity=ok、FK=0。原5正式企业、27 OSM、38 Google ID、7 ACRA候选、46复核、33字段证据及全部历史授权/调用保留。草稿三个待填字段仍NULL，未创建执行记录或额度预留。

最终复查发现旧review_evidence.json的protection.database_sha256为空；其Windows路径筛选结果不能作为三库校验依据。本轮保留该历史文件原样，改用同目录原preflight.json的完整三库hash，并强制检查条目恰好为3，逐一比较成功；新安全证据明确记录此限制，没有把空集合检查当作通过。

**本轮真实HTTP=0、Prepare=0、Execute=0、正式数据库写入=0。** 仅增加离线补全脚本/测试及更新指南/安全摘要。现有ADR、企业状态、历史人工判断和预算规则未改；不启动M2/M3/M4、桌面或真实SSO。

本轮完成后停止，等待用户审阅及本机实际登记结果。
