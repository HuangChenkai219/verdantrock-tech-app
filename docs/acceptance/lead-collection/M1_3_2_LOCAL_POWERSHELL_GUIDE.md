# M1.3.2｜独立PowerShell执行指南

日期：2026-10-16。初版为离线阶段指南；**用户随后已于2026-10-16正式批准一次有条件真实批次**。请先按 [批准后本机交接](M1_3_2_LIVE_AUTHORIZATION_HANDOFF.md) 登记真实操作人、核验独立Windows环境并落实本次批准，再使用本文后续阶段。当前Codex通道仍禁网，不能执行真实请求。以下“未来批准/本轮未运行”描述保留原离线阶段事实，不表示需要重复批准已明确允许的同一范围。

不清理网络限制变量、不关闭TLS、不切出口；不使用旧CLI collect/search代替受控入口，不删除标记、恢复备份或换目录续额。真实SSO暂缓，不因此打开生产业务。

## 1. Preflight：现在可以运行，不联网

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
$m132Python = Join-Path $PWD '.venv\Scripts\python.exe'
& $m132Python scripts/m1_3_2_finalize_authorization.py check
if ($LASTEXITCODE -ne 0) { throw '离线检查失败，停止。' }
```

核对三库integrity=ok、FK=0、版本0007/osm0001/acra_batch0002。当前应是`actual_http_requests=0`、`execution_ready=false`；这不是让操作人改成true的设置项。

当前最终hash：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`。以后规则变化必须重新Preflight及核对新批准，不直接沿用本文件旧值。

```powershell
# 仅检查，不修改；没有禁网标志也不代表已经取得合法出站权限。
[bool]($env:CODEX_SANDBOX_NETWORK_DISABLED -eq '1')
```

真实阶段只能使用公司/用户确认允许指定官方HTTPS出站的独立本机环境。当前Codex返回prohibited，不能在该通道执行。不要先用curl、浏览器或其他工具探测资产，真实HTTP都须经过同一账本。

可选离线复核（不是真实Execute）：

```powershell
& $m132Python -c "import runpy; runpy.run_path('scripts/m3_offline_tests.py',run_name='offline_guard'); runpy.run_path('scripts/m1_3_2_offline_trial.py',run_name='__main__')"
```

它只复制现有登记资料到新隔离目录，使用Mock地图/HTTP及隔离M3身份。不会签发正式授权，也不代表获得真实地图。

## 2. Prepare：仅在完整新批准后

先审阅 [固定ID补全指南](M1_3_2_AUTHORIZATION_COMPLETION_GUIDE.md)。当前已有固定ID草稿，本轮只补全、禁止Prepare；以下Prepare及Execute内容仅保留给后续明确审核放行后使用。不得运行旧UUID生成器。可信操作者准备实际批准文件；不得复制旧ACRA/Google/M1.3.1批准、把synthetic改false冒充真实批准或擅自打开风险开关。

```powershell
$m132RunDirectory = Join-Path $PWD 'data\diagnostics\m1_3_2_live_approved'
$m132ApprovalFile = '<实际获准approval.json的绝对路径>'
& $m132Python scripts/m1_3_2_trial.py prepare --directory $m132RunDirectory --approval $m132ApprovalFile --confirm-new-authorization
if ($LASTEXITCODE -ne 0) { throw 'Prepare失败，停止；不得换ID或目录重新取得额度。' }
```

实际批准必须有新ID、操作人/依据、带时区时间/有效期、当前scope，并明确账本追加、实体计量、日额度、技术接收范围。默认开关false，示例占位JSON不可执行。

Prepare先备份三库，复用原`data/leads.sqlite3`账本，只增加本次run；业务处理使用隔离副本，不迁移、不重建正式数据库。本轮没有运行该步骤。

## 3. Execute：官方发现，最多5次

**仅新批准和合法出站条件都满足后：**

```powershell
& $m132Python scripts/m1_3_2_trial.py execute --network-confirmed
if ($LASTEXITCODE -ne 0) { throw '发现阶段失败，只读Verify并停止。' }
# Python CLI直接输出JSON，不经PowerShell对象转换。
# 必须核对status为waiting_metadata_admission；否则停止，不再次Execute。
```

正常：STAC1、文档3、S3目录1。查看纯文本`licence_0.txt`至`licence_2.txt`、目录、实际release、精确URL/大小/ETag。目录只第一页，不打开未审HTML、不跟随链接或翻页。

先审核发布许可、精确资产及技术用途。目录记录不是该文件包含SG地点或可以长期保存的证明。没有依据就停；不要填造数据版本、列结构或footer hash。

## 4. Execute：技术元数据，最多3个精确Range

由可信审核人根据真实发现结果准备TechnicalAdmission，字段如下（说明，不是已批准记录）：

| 字段 | 要求 |
|---|---|
| `release` | 原锁定release，不换最新版 |
| `asset` | 原目录中的**一个**精确对象：url、整数size、原样带引号etag |
| `document_sha256` | 原三份文档实际hash映射 |
| `license_url` | 当前实现仅接受CDLA官方固定URL；实际适用性须已审核 |
| `technical_use` | 只有实际已获准才为`permitted` |
| `reception_basis` | `independent_minimality_evidence`或`explicit_bounded_content_approval`；默认unknown拒绝 |
| `expected_footer_sha256` | 独立证据模式必须有真实预期hash；没有则不编造 |
| `evidence_reference` | 真实独立证据或新批准明确内容接收范围的引用，不填原footer值 |
| `reviewer`, `approved_at` | 实际审核人及带时区时间 |

如果采用原始内容批准模式，最初持久化批准还必须明确`approve_potentially_sensitive_footer=true`。不能在Prepare之后改内存flag、原授权或原文件范围扩权。若用户未批准潜在敏感元数据且无独立最小化证据，保持等待，不请求标记/footer。

```powershell
$m132TechnicalFile = '<实际获准technical_admission.json的绝对路径>'
& $m132Python scripts/m1_3_2_trial.py execute --network-confirmed --technical-admission $m132TechnicalFile
if ($LASTEXITCODE -ne 0) { throw '技术阶段失败，只读Verify并停止。' }
# 必须核对status为waiting_admission且state.metadata_summary.business_eligible为true。
# 否则停止并Verify；不重试、不改资产、不扩大接收范围。
```

**退出码0只表示命令返回了结果，不代表来源准入通过。** 不合格footer可以正常返回blocked摘要，必须同时检查status和business_eligible；下一阶段也会重新阻断。

本阶段不保存原footer/min/max，不能要求操作人从日志、CSV或导出检查其原值。查看固定安全摘要、hash及审核参考；不把“允许技术接收”说成“从未接收额外值”。

## 5. Execute：独立业务准入后的有界数据阶段

只有技术结果合格，且同一新批准的条件范围允许后续业务，审核人才准备原Admission：

- 原release、同一单资产URL/size/ETag和三份文档hash。
- `footer_sha256`采用技术阶段真实结果；`footer_safety_evidence`引用此次技术检查scope/审核证据，不用fixture或未审核声明。
- 独立`map_permission`及RightsGrant：SG、place、该release，允许的company_name/address/industry_category、坐标、关联、API/显示及Review用途逐项核实。不因技术通过自动授予这些权利。
- 审核人/时间与许可期限真实；混合或不明许可不放行。

```powershell
$m132BusinessFile = '<实际获准admission.json的绝对路径>'
& $m132Python scripts/m1_3_2_trial.py execute --network-confirmed --admission $m132BusinessFile
# 无论成功、partial或失败，下一步只能只读Verify，不自动重试。
& $m132Python scripts/m1_3_2_trial.py verify
```

所有后续Range（包括重复读取metadata）继续消耗**同一**24次/32MiB余额；不重置前8次。业务前后STAC核对，资产ETag/footer不符或版本漂移即停。实际row group超过扫描/解码预算时可能没有可导入数据，必须如实报告。

## 6. Verify与异常处置

```powershell
& $m132Python scripts/m1_3_2_trial.py verify
```

核对`ledger_consistent`、requests、metadata_attempts<=3、metrics、pending、历史行hash、业务计数及两来源库hash。真实审计追加后主库整文件hash变化是预期增量，必须用历史行hash证明旧数据没变，不能清库/恢复备份取得余额。

| 状态 | 允许的下一步 |
|---|---|
| waiting_metadata_admission | 准备真实技术证据；无许可不读取，不重新Prepare |
| waiting_admission | 技术合格不等于业务许可；按实际审核准备原Admission |
| blocked / failed | Verify并停止；不修改条件或自动重试 |
| needs_reconciliation / pending / 运行中进程退出 | 保留预留和原身份，人工对账；不得再次Execute或Initiate新批次 |
| partial | 有限采样/资源不足，覆盖仍unknown；不自动补采 |
| completed | 仅本试验技术流程结束；核对地点/建议/Review，不等于覆盖完整或有效客户 |

真实关联需独立可靠证据和明确的人工作业授权。本指南不自动确认工厂/生产/销售，不批准M2正式调度、M4、其他国家或桌面开发。

### 真实试点质量报告的八项口径

1. HTTP：本次run下全部usage，不把Range合成一个逻辑请求；synthetic次数不得算真实次数。
2. 字节：观测实体量与保守占用分别报告；有pending/失败时，不能宣称观测量就是精确总接收。
3. 扫描：`state.scanned`，不是源文件总行数或全区覆盖。
4. 合格地图地点：`state.places`及实际成功导入结果分别报告；partial未导入不能算已入库。
5. 可关联候选：对隔离M1服务的SG登记候选，按其`suggestions(candidate_id)`中有Overture建议的**不同candidate_id**计数，不用建议条数冒充企业数。
6. 待人工核实：建议总数与实际创建的持久化复核关系分开；采集器只计算建议，不自动创建确认关系，当前自动持久化关系数为0。
7. 独立证据真实关系：只计有实际独立证据及明确人工审核的关系；本次采集器不会自动确认，不能用名称相似替代。
8. unknown：未确认建议仍unknown；没进入业务阶段时建议/关系结果为未取得，不把网络失败解释成0家企业。

第5项如需进一步分解，应通过原LeadCollectionService只读查询隔离结果，不新增HTTP或改正式库；当前Verify直接提供建议总数，不宣称它是distinct候选数。首次真实报告必须按上述口径逐项核对。
