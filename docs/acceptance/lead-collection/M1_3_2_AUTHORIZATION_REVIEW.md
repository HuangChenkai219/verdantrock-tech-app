# M1.3.2｜授权文件审批核对摘要

核对日期：2026-10-17T15:43:46.370901+08:00（新加坡时间）。本轮仅准备文件；用户此前已明确批准固定范围，不重复申请同一业务范围。

## 文件及状态

- 授权文件：[authorization.draft.json](../../../data/diagnostics/m1_3_2_authorization_review_20261017/authorization.draft.json)
- 证据：[review_evidence.json](../../../data/diagnostics/m1_3_2_authorization_review_20261017/review_evidence.json)
- 本轮只读Preflight：[preflight.json](../../../data/diagnostics/m1_3_2_authorization_review_20261017/preflight.json)
- 新Authorization ID：`m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`。
- 固定Scope：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`，与用户本机报告及本轮检查一致；未采用M1.3.1或ACRA旧授权。
- 状态：**待核验草稿，不可消费，不交给Prepare**。只准备这一个ID，后续补全同一草稿，不通过重新签发增加额度。

## 字段核对

| 字段 | 已记录内容 / 证据状态 |
|---|---|
| task / synthetic | m1_3_2 / false；false表示拟真实用途，不表示已经执行 |
| actor | NULL，尚无实际操作人的可追溯标识及本人/受托身份确认；不从Windows路径推定姓名 |
| reference | 原用户《有条件真实采集授权》及本次重申；原批准日期2026-10-16，Asia/Singapore |
| approved_at | NULL，原消息精确时刻不可核实；文件生成时间单独记录，不倒签或冒充原批准时刻 |
| expires_at | NULL，尚未落实准确终止时间；最长7日不得从今天重新起算延长旧批准 |
| 建议截止 | 2026-10-23 00:00:00+08:00为已有指南的保守建议，单独标为建议，不宣称是用户确认的精确到期时刻 |
| allow_canonical_audit_writes | true，忠实记录已批准的必要增量；本轮没有使用该权限 |
| approve_http_entity_body_metric | true，响应实体，不包含完整TCP/TLS/报头流量 |
| daily_http_limit / override | 24 / true，批准的当日总上限，不是在原消耗外加24 |
| approve_technical_metadata | true，单资产、头4/尾8/有限footer，技术Range最多3、footer最多2MiB |
| approve_potentially_sensitive_footer | true，仅批准有限内存接收风险，包括额外统计及范围外元数据，不授予额外业务字段、保存、披露或商业使用权 |
| release / exact asset | unknown，须在本批次官方发现、许可审核后精确绑定，不填写猜测值 |
| actual RightsGrant | 尚无；必须独立审核，技术检查通过也不能自动生成业务许可 |
| 独立Windows联网许可 | 待可信操作人确认；本机Preflight成功和0请求不能证明出站获准 |
| 当前Codex网络 | prohibited，CODEX_SANDBOX_NETWORK_DISABLED=1；不绕过 |
| execution_id | 尚无，仅未来合法首次Prepare生成；本轮不提前冒充已登记执行 |

程序现有MetadataApproval会因actor、approved_at、expires_at缺失而拒绝此草稿，已实际校验。true开关忠实记录已批准事项，不代表身份、时间和来源准入已满足。未改任何安全门禁代码。

## 额度与原权威账本

只读检查`data/leads.sqlite3`，原provider_runs=16、provider_usage=16；本M1.3.2固定campaign记录0条。新ID未出现在既有provider_runs参数中。

- UTC计日日期：2026-10-17；已有Overture尝试：0；按24上限的**时点可用量**：24。
- 新加坡日期：2026-10-17；该本地日参考统计：0。现有UsageLedger按UTC日期计日，不把参考统计冒充已实现的另一个门禁。
- 实际请求前仍由原账本逐次原子预留，当前时点余量不是新额度或预留保证。整批最多24，跨日、暂停、换ID均不重置本批次总额。
- 原全局默认5不通过修改配置或代码扩大；未来本批次合法Prepare才采用已获准的24上限，扣除原账本同日消耗。本轮没有修改默认值。
- 当前原权威账本是唯一真实请求控制面；草稿及证据文件不是另一套账本。不能恢复备份、清标记或重复Prepare取回额度。

## 固定范围与后续门禁

SG / sg_west_tile8，bbox `[103.72613079999996,1.3299808999999998,103.84691169999996,1.40041635]`，Overture Places `theme=places/type=place`，原四类行业、九字段及单资产范围保持不变。

全部拟执行额度：24尝试、32MiB实体、8MiB单响应、发现最多5、技术Range最多3、footer最多2MiB、业务解码16MiB、扫描5000、目标100、导入1MiB。重试0、重定向0、不翻页扩展、不自动换资产或Provider。

后续仍须：官方发现 → 精确资产及技术许可审核 → Footer结构检查 → 独立RightsGrant → 有界九字段读取 → Verify。不提前填造release、ETag、footer hash或经营关系。业务仅隔离副本，原企业/人工/销售状态不变。任何门槛失败即停，不签发Standing Authorization。

## 完成本轮前的实际核验

新鲜只读Preflight Exit Code=0、真实HTTP=0、execution_ready=false；三库integrity=ok、FK错误0。正式企业5、OSM27、Google Place ID38、ACRA候选7、复核46、字段证据33。文件创建前后再次核对三库及源码/脚本/配置/架构文档hash，结果见证据中的protection字段。

本轮未Prepare、未Execute、未读取真实footer、未请求外网、未创建执行或账本记录；没有签发可消费授权。未修改历史验收报告。仅进行JSON/现有模型/Scope/只读完整性验证，不重复运行旧全量测试并冒称本轮通过。

## 最终检查所需信息

本次已分配草稿ID；不要再运行旧交接指南中生成另一UUID的步骤。补全或修订时保留本ID及变更依据，不覆盖历史账本，不重新取得额度。

1. 实际操作人的姓名或公司可追溯标识，并确认是用户本人或另经明确授权者。
2. 可核实的原批准精确时刻及明确截止；如果原时刻确实无法取证，不允许擅自倒签，可由负责人明确确认一项不延长原有效期的时间落实方式，再补全同一ID。
3. 该操作人对独立Windows终端访问指定官方HTTPS的合法权限确认；没有网络限制变量不等于获准。

以上未确认前保持草稿，不运行任何后续阶段。本轮工作止于交付审批核对材料。
