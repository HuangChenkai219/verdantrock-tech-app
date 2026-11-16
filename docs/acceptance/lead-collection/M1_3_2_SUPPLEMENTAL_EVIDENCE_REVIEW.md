# M1.3.2｜真实补充调查证据审查

审查日期：2026-10-17（Asia/Singapore）。仅本地读取和报告编写；**本轮新增 HTTP=0、授权登记=0、数据库写入=0**。没有运行 SupplementalDiscovery Execute、原业务 Prepare/Execute 或 Parquet Range。

## 1. 结论

**PASS：本次三份资料的本地执行证据链完整、一致，足以支持进一步人工审查。WAIT：SG 单资产定位和正式技术准入。**

原件长度和 SHA256、旁车、账本状态中的锚定摘要、请求 ID/URL hash、usage_id、时间和授权范围均逐一匹配。只读 Verify 得到 `completed_pending_review / synthetic=false / ledger_consistent=true / evidence_complete=true / needs_reconciliation=false`。

这里的“可信”指与受控执行和本地不可任意替换的历史记录一致，不代表取得独立服务端签名或第三方可信时间戳。不能仅凭 HTTP200 或 hash 判定许可证适用、文件空间范围或企业事实。

## 2. 执行身份与授权绑定

| 项目 | 实际值 |
|---|---|
| 新调查 campaign/run ID | `4dcf8ed4-0571-571f-879f-37a13475ae29` |
| 新调查 Authorization ID | `m1_3_2_supplemental_62294b08-82f9-48ee-a976-6366324a935a` |
| 新调查 Execution ID | `225a4f2b-4102-41c7-9922-fd85845794dd` |
| 新调查 Scope | `a9864b727e1a60f45b94b4fd4a447a8fd405c18b8b2e2b3329a4a7f436c58cd3` |
| 本机实际确认时间 | `2026-10-17T10:24:16.145019Z`（新加坡时间18:24:16.145019） |
| 截止 | `2026-10-23T00:00:00+08:00`，未延长父授权 |
| 父 Authorization ID | `m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233` |
| 父 Execution ID | `a7a21e88-7151-4204-a231-3a9eb7827dbb` |
| 父 Scope | `0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab` |
| 父状态/release | `waiting_metadata_admission / 2026-09-23.1`，仍未选资产 |

本地 `m1_3_2_supplemental_authorization/approval.json` 与原权威账本 parameters 内的批准对象完全一致。模型校验通过，实际请求均处于有效期内。操作人回执中的 ID、操作人、批准引用和网络许可引用与批准文件一致；不在报告披露操作人和私密引用。没有根据 Windows 用户名推定身份。

## 3. 三份原件逐一核对

原件目录：`data/diagnostics/m1_3_2_supplemental_live_approved/`，没有修改。`evidence_0.json` 至 `evidence_2.json` 为对应旁车。

| 原件 | 来源（完整批准URL） | 实体字节 | HTTP / usage_id |
|---|---|---:|---|
| stac.raw.json | `https://stac.overturemaps.org/catalog.json` | 6529 | 200 / 22 |
| apache.raw.txt | `https://www.apache.org/licenses/LICENSE-2.0` | 11358 | 200 / 23 |
| notice.raw.txt | `https://opensource.foursquare.com/places-notice-txt/` | 91202 | 200 / 24 |

SHA256（本轮从原始字节重新计算）：

```text
stac.raw.json   5336b76af0b630f05c51c8c8bf3106a2466f7a5110df28081202c7c1775bd7f3
apache.raw.txt  cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30
notice.raw.txt  c5b92cfb81b0df1c7c3412bdd125ac4e957118658c5a5088e384dae89b17199d
```

| usage_id | request_id | 记录开始→完成（UTC） | 实际版本头 |
|---|---|---|---|
| 22 | `4f99e1bd-5999-4266-9e04-11f9be673cba` | 11:14:13.407938→11:14:14.092852 | ETag、Last-Modified 均有 |
| 23 | `8a34c282-57ee-480f-b60b-46d4a94d5691` | 11:14:14.244585→11:14:16.071747 | ETag、Last-Modified 均有 |
| 24 | `d9698ffc-d9f6-4426-b07c-05deff0e9fd7` | 11:14:16.174420→11:14:17.901445 | 二者均 null，未补造 |

三条 usage 均为同一权威 `data/leads.sqlite3`、provider=`overture`、上述调查 run、对应 `supplemental_stac / supplemental_apache / supplemental_notice`、status=`ok`、估算费用0。无重复 usage_id/request_id，非 Range。日期均2026-10-17；记录起点是请求账本时间，不等同于扣除排队后的纯网络耗时。

STAC ETag 为 `"eacdbd9bbb25624b63a6529d3f5653ec"`，Last-Modified 为 `Tue, 06 Oct 2026 20:24:38 GMT`。Apache 对应值原样保留于旁车，不能把服务器的 ETag 当作许可证批准或 Parquet 对象 ETag。

## 4. 计量和 Verify 一致性

- `6529 + 11358 + 91202 = 109089` bytes，等于三条 calls.received 之和及 state 的 bytes_received/byte_charge。
- 每响应均≤262144；整批109089≤786432；3次尝试已全部消费，剩余字节677343**不能兑换为第4次请求**。
- 原业务仍5次、446417 bytes；这两个相关批次合计8次、555506 bytes，不把新调查计入父run。
- 2026-10-17 UTC 的 Overture 账本计数为8/24，日余量快照16。账本另有2026-10-09的1行，因此跨日 Overture 行数是9，不误报为本日9或本次9；旧行不能仅按数量推定为本次实际请求。
- `stac_analysis.json` 与账本锚定 SHA256 一致；其5链接、0资产引用、`not_established / single_asset_selected=false` 与原始文件独立分析一致。完整原文还含 registry/vcs 信息，见结构报告。
- 未发现独立保存的最终 Verify JSON 文件；本轮直接只读调用 Verify，并用 `mode=ro` SQL/原件重新独立对账，与用户提供的最终指标一致。旧 `m132_supplemental_integrity.json` 是开发阶段快照，不能冒充此次真实执行后的 Verify 证据。

## 5. 数据与历史保护

只读 Verify：`historical_rows_unchanged=true / source_databases_unchanged=true / parent_unchanged=true`。父整行 hash 仍匹配 `b0c609f69756dfc3b5ee1683af0d8935500542c096976c3cea66bd86cb1842ab`。

| 正式库 | 版本 | integrity / 外键错误 | 当前SHA256 |
|---|---|---|---|
| leads.sqlite3 | 0007 | ok / 0 | `984db1c81c28136dc70505e80285a6268c31caa7f4af3a388513b7b8d05bc761` |
| osm_leads.sqlite3 | osm0001 | ok / 0 | `e68dc8a611762ea39466be955399c414fb4dfcef00878bbb637319a4cef7ab96` |
| acra_tasks.sqlite3 | acra_batch0002 | ok / 0 | `5ea3e76008cd7399d4ff5bc7f1e06052deeb0426b2ae97ee805b4ce74c4dc31d` |

真实调查前的主库 hash 与当前不同，原因是已获批准的调查新增1个run和3条usage及其结算；不能要求获准执行后主库仍等于开发前hash。本轮审查前后则必须完全不变。

当前正式主库 provider_runs=18、provider_usage=24；正式企业5、ACRA候选7、复核46、字段证据33、Google ID38；OSM要素27。没有新增地图地点、人工确认或销售资格。TechnicalAdmission 与 Business RightsGrant 均未签发。

本轮通过原件/hash、只读SQL、模型及文档结构核验，不修改代码，不重新跑业务采集或把历史113项离线测试当作本次真实验证。下一步定位建议见 [定位决策](M1_3_2_GEO_ASSET_LOCATION_DECISION.md)。

交付前核验：本轮开始时记录的384个既有文件中，仅许可报告按要求追加新章节；其历史原文字节和hash保留。其余383个既有文件hash均不变，包括源码、配置、Accepted ADR、全部被审查的原件/授权/执行资料及正式三库。新增文件仅为本轮另外三份审查/决策报告。四份报告本地链接和代码围栏检查通过，三库再次只读检查均ok/外键错误0。本轮没有对原始证据、执行状态或UsageLedger进行任何写入。
