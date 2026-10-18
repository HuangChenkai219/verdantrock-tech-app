# M1.3.2｜当前资产技术核验实现报告

日期：2026-10-16（Asia/Singapore）。范围：最小代码补充、Mock/隔离验收、真实批次准备。**本轮真实外部 HTTP 为 0，正式授权为 0，真实地图样本为 0。**

## 1. 已实现

在现有 `overture_controlled` 包中增加 `metadata.py`，继续使用原 Campaign、ControlledHTTP、UsageLedger、Parquet 读取器、M1 服务及 M3 地图契约。

流程为：

`prepared → 发现（最多5次）→ waiting_metadata_admission → 技术检查（最多3次）→ waiting_admission → 独立业务准入 → 原数据读取/标准化/幂等/关联建议/Review → completed或partial`

任何阶段出错停止；请求结果不确定保留原预留、进入对账。没有后台自动重试、目录翻页、资产切换或新预算控制面。

技术阶段按固定顺序读取单个精确资产的开头4字节、结尾8字节、由真实尾部长度确定的 footer（最多2MiB）。Range、If-Match、ETag、206、Content-Range 和长度验证继续由原 ControlledHTTP 执行；范围顺序及三次上限在原 UsageLedger 预留事务内再检查。

只把本地 `BytesIO` 交给 PyArrow 解析元数据，不传远程 URI，不构造 native S3。结果只保留固定布尔值、数量、footer/asset hash 和审核依据，不保存原 footer 或额外统计值。

## 2. 修改与复用清单

| 文件 | 改动 |
|---|---|
| `multi_source/overture_controlled/metadata.py` | 新的 MetadataApproval、MetadataCampaign、TechnicalAdmission、技术读取/检查、只读统计对账 |
| 同目录 `budget.py` | 将既有任务ID、审批模型、发现检查点参数化；增加原事务内阶段校验钩子。旧类默认行为与旧Scope Hash保留 |
| 同目录 `trial.py` | Prepare/发现检查点复用上述参数；历史行校验只排除本次新run，旧run仍全部受保护 |
| 同目录 `__init__.py` | 新增固定安全错误码，不输出原响应/异常 |
| `scripts/m1_3_2_trial.py` | Preflight/Prepare/Execute/Verify，技术准入与业务准入互斥，真实阶段拒绝synthetic批准文件 |
| `scripts/m1_3_2_offline_trial.py` | 七条既有ACRA候选的只读副本＋Mock地图＋原M3接口实际隔离演练 |
| `tests/test_m1_3_2_metadata.py` | 新技术门禁及原业务复用测试 |

**没有修改** ControlledHTTP、UsageLedger实现、Parquet读取器、OvertureAdapter、企业匹配引擎、M3 Schema、正式配置、数据库迁移或Accepted ADR。旧M1.3.1脚本保持原样。身份模块及M3.3.1成果保留，不恢复真实SSO开发。

## 3. 接收许可与业务许可严格分开

默认技术接收拒绝。只允许以下两条明确的事前依据之一：

1. 已有独立、可靠的精确资产/ETag最小化证据及预期footer SHA-256；或
2. 未来负责人明确批准该有界原始footer可能包含非选列/潜在敏感统计值的接收范围，并由可信操作者提交精确技术准入记录。

第二种批准本轮**没有获得**。没有这两类依据时，连文件标记也不请求。不得用当前离线任务批准替代真实内容接收批准，不把JSON布尔值本身当作公司批准证据。

检查发现非选列统计、未知嵌入元数据、不兼容九字段结构、歧义根字段或外部列块路径时，保留安全摘要并blocked；不自动开放数据阶段。当前实现仅将 `ARROW:schema` 视为已识别的文件级结构键，未知键（包括尚未在本实现验证的其他结构）保守阻断。未来若官方实际资产因此不兼容，应依据真实证据提出定点兼容处理，不能直接改开关。

即使技术检查通过，仍需原独立Admission及OvertureMapPermission/RightsGrant，且资产、ETag、版本、文档hash和footer hash必须一致。技术接收权限不授予额外业务列、企业库保存、地图展示或销售导出权限。

## 4. 版本、范围和历史

最终新业务Scope Hash：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`（包含结构风险拒绝规则）。开发中较早的preflight文件保留，不拿它签发授权。

旧M1.3.1：`1d2c25a63c0efe53a07896a91fc881679434f21dbd25ca73c6b53ba6e108cf2d`，未改变。新稳定campaign ID由固定M1.3.2业务标识生成，不通过随机换run重获额度；新授权ID前缀为`m1_3_2_`。

Scope包括原SG范围/九列/行业/规则/24次资源和新增技术协议。发现后记录release，技术准入另锁精确资产与证据hash，业务阶段再锁Admission。每次请求核对持久化批准与内存对象一致，修改内存许可flag不能扩大原批准。

原权威账本未来只在明确批准后写入本次新增run/usage及本次状态；源企业处理只进隔离副本。本轮完全未触及正式账本。详见 [授权包](M1_3_2_AUTHORIZATION_PACKAGE.md)。

## 5. 实际隔离业务运行

最终代码机器证据：`data/diagnostics/m1_3_2_offline_e2e_013a5fcc-14e2-4a1c-b1e3-aee8d71212b3.json`。较早的隔离演练记录保留，不混为真实数据。

- 真实既有ACRA登记候选只读复制 **7** 条；HTTP、地图、资产与许可全部是 **synthetic fixture**。
- 14次Mock HTTP：发现5＋技术3＋版本复查2＋数据Range4；实体观察/占用9,312字节。
- 扫描1，模拟合格地点1，首次导入新增1；同一文件本地重导新增0、重复1；Review导出1。
- M3实际进程内API返回200，地图记录明确synthetic。没有启动Worker进程。
- 与七条真实候选的关联建议实际 **0**，独立确认关系/生产/销售新增均为0，不强行建立关联。
- 另一个纯fixture端到端测试产生一条模拟建议，验证无独立证据不能确认、暂缓与撤销、M3查询及Review。不能把这条模拟建议算作真实跨来源发现。

曾有演练脚本因向原地图API提交不支持的`country_code`查询参数被422拒绝；修正脚本按原契约从可信principal的SG权限取得范围，没有修改或放宽M3。

## 6. 尚未取得的真实证据

当前官方release、精确文件、地域覆盖、schema、许可、footer内容及可处理row group仍unknown。单资产/当前资源可能不能返回目标地点；技术摘要成功不等于真实采集成功。当前Codex网络仍prohibited，Execute继续需要新批准与合法本机环境。

最终测试和历史保护结论见 [验收](M1_3_2_ACCEPTANCE_REPORT.md)；执行说明见 [PowerShell指南](M1_3_2_LOCAL_POWERSHELL_GUIDE.md)。

最终全量业务回归862项通过；最终新增阶段32项复核通过，重叠不相加。正式三库哈希、全部计数与版本不变；634个原受保护文件中仅本报告列明的3处包内源码变化，身份与历史授权无变化。
