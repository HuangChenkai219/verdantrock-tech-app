# M1.3.2｜有条件真实批次授权申请包

日期：2026-10-16。本文保留原离线阶段的授权申请及占位示例，**不能作为可消费批准文件使用**。用户随后已正式批准同范围的有条件批次；当前状态及实际操作人登记方法见 [批准后本机交接](M1_3_2_LIVE_AUTHORIZATION_HANDOFF.md)。本次Codex核查未Prepare、未联网、未改正式账本。

## 1. 建议一次批准的固定范围

SG / `sg_west_tile8`；bbox `[103.72613079999996, 1.3299808999999998, 103.84691169999996, 1.40041635]`。来源仅Overture Places，`theme=places/type=place`，原四类混凝土/预制构件/混凝土制品/水泥相关制造方向。

业务字段仅 `id, version, names, basic_category, taxonomy, addresses, sources, bbox, operating_status`。一个经本次官方目录发现、由可信审核人确认并精确绑定URL/size/ETag的资产，不自动换第二资产。

七条既有ACRA候选只读复制；数据标准化、地点去重、建议、M3查询和Review在隔离业务副本中进行。不改旧人工状态，不自动确认法人经营关系、生产设施或销售资格。

## 2. 额度、端点和资源

| 用途 | 固定HTTPS GET | 最多次数/分项实体 |
|---|---|---|
| 发布发现 | `https://stac.overturemaps.org/catalog.json` | 1 / 256KiB |
| 当前许可/字段文档 | `https://docs.overturemaps.org/guides/places/`、`https://docs.overturemaps.org/attribution/`、`https://cdla.dev/permissive-2-0/` | 3 / 各256KiB |
| 资产目录 | `https://overturemaps-us-west-2.s3.amazonaws.com/`，`list-type=2`、`prefix=release/{locked_release}/theme=places/type=place/`、`max-keys=1000` | 1 / 1MiB，只第一页 |
| 技术检查 | 同一个锁定资产，头4字节、尾8字节、按F确定的footer | 3 / footer<=2MiB，额外标记12字节 |
| 业务前后版本检查 | 同一个STAC URL | 2 / 各256KiB |
| 九列业务读取 | 同一资产精确Range；包括业务读取器再次读取标记/footer的请求 | 同一总额度剩余，最多14次 |
| **总计** | 包括全部失败和未知尝试 | **24次，绝不另加发现/技术请求** |

整批HTTP实体信用/读取32MiB；单响应8MiB，仍遵守更小分项上限；业务解码16MiB、扫描5,000、目标100、导入样本1MiB。重试0、重定向0、目录翻页0、自动换资产/来源0。没有HEAD探活、Google、ACRA重下、Overpass或商业API。

采用响应实体定义，不是TCP/TLS/报头总流量；解码预算不是进程RSS。接受这两个计量边界是执行条件，不以名称“硬限额”扩大承诺。实际row group可能因扫描/解码上界无法处理；到限即partial/blocked，不增额。

预计匿名公共访问增量服务费用US$0，**仅估算、未核真实账单**；不启用付费账户或Requester Pays，不改Google预算。收费、权限或许可条件变化时停止。

## 3. 用户需要明确批准的五项内容

1. 上述单国、单区域、单资产、四方向、九列及24次/字节/处理资源范围，和受控操作者、不超过现机制7天的有效期。
2. 接受HTTP响应实体计量，明确批准本次日上限最多24；日计数仍共享原权威账本，已有同日调用计入，不能在原消耗外再加24。
3. **技术footer接收依据**：优先已有可靠最小化证据＋预期hash；如果没有，必须另在**同一次批准文字中**明确是否允许该单资产有界原始footer可能包含非选列/潜在敏感统计值的内存接收。Footer是整个文件的技术元数据，可能含SG范围以外的聚合信息，并非服务端按bbox裁剪后的输出。该风险未获批准则拒绝Range，不先接收后删。不论是否允许技术接收，检查发现不合格元数据仍不进入业务块。
4. 允许备份后向原`data/leads.sqlite3`唯一权威的provider_runs/provider_usage追加本次新授权/执行/调用及本次状态维护；不改历史行、旧授权范围和已消费额度。企业资料写入、关系试验和导出仅在隔离副本；不签发Standing Authorization。
5. 允许在同一新额度内按证据门槛分阶段推进：发现 → 发布许可/资产/技术用途审核 → 技术检查 → 独立业务许可审核 → 业务读取/本地重导/M3查询/Review → Verify。正常步骤无需再批准每个HTTP；任何门槛失败均停止，不授权重试或改变范围。

这是附条件执行包，不保证资产含SG地点、不保证无额外统计/未知结构，也不保证在额度内找到目标或可靠关系。若不接受原footer接收风险且又无独立最小化证据，预计停在`waiting_metadata_admission`，不能绕过。

## 4. Scope与身份

最终离线Preflight：`data/diagnostics/m1_3_2_preflight_final.json`。

- 新业务hash：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`。
- 原M1.3.1 hash保持：`1d2c25a63c0efe53a07896a91fc881679434f21dbd25ca73c6b53ba6e108cf2d`，不能当新批准使用。
- 新授权`m1_3_2_<NEW_UUID>`；campaign ID按固定M1.3.2业务名称生成，execution ID由合法首次Prepare生成。更换授权ID/目录不能重置该campaign。
- 技术准入锁入实际release、精确资产、文档hash、事前接收依据、审核人/时间，形成独立technical_scope_hash；业务Admission再形成锁定快照。
- 规则/范围变更导致hash不符即拒绝，锁定后不能换release、文件、ETag或footer。修改内存批准flag也不能改变已存批准。

正式SSO暂缓不改变本机可信操作者的显式批准审计要求。不得拿Mock管理员充当正式批准人，生产认证继续拒绝；客户端没有发放此类授权的入口。

## 5. 不可直接执行的批准结构示例

以下占位JSON并非有效授权，安全开关均关闭。只有负责人正式批准后，可信操作者才能根据**实际批准内容**填值，不能为通过程序擅自改true。

```json
{
  "task": "m1_3_2",
  "authorization_id": "m1_3_2_<NEW_UUID>",
  "actor": "<approved local operator>",
  "reference": "<new explicit user approval reference>",
  "approved_at": "<timezone-aware timestamp>",
  "expires_at": "<within seven days>",
  "scope_hash": "<current final preflight scope_hash>",
  "allow_canonical_audit_writes": false,
  "approve_http_entity_body_metric": false,
  "daily_http_limit": 5,
  "approve_daily_http_limit_override": false,
  "approve_technical_metadata": false,
  "approve_potentially_sensitive_footer": false,
  "synthetic": false
}
```

公司批准的证据、操作人和本机文件访问控制是信任基础，JSON布尔值不是身份签名或批准证明。本轮没有生成填写了真实ID/日期及打开开关的文件。

## 6. 正式账本预期增量与保护方法

未来首次合法Prepare：三库SQLite备份；唯一主库新增1条该campaign的provider_runs记录（其参数含新批准及execution）。每次HTTP新增1条provider_usage，最多24；本次provider_runs状态/统计及本次usage结算允许更新。不建新表，不迁移。

Verify按原正式三库所有历史行的排序hash核对，只排除**本次新run**的允许记录；旧M1.3.1/ACRA/Google/OSM和其他旧行均不得被排除。另核对usage ID与请求日志一一对应、无重复/额外usage、次数与技术3次上限、pending、业务表计数和两来源数据库hash。

正式主库文件hash在合法审计追加后会改变，不能据此误判旧企业被修改；应验证历史行hash和精确预期增量。备份/业务副本不能成为另一个真实额度权威，禁止恢复旧备份取回额度。

当前可申请上述有条件批次；**不能无条件Execute，不能承诺业务准入已经通过**。本次结束等待批准。
