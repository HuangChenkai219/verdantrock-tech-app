# M1.3.2.1｜STAC Release 子目录调查实施报告

日期：2026-10-17（Asia/Singapore）。本轮只做离线开发、Mock和临时数据库测试、正式状态只读Preflight。**新真实HTTP=0，新正式授权=0，正式三库写入=0。**

## 1. 前置依据与本次设计

已读取四份上轮证据/结构/许可/定位报告和Architecture Baseline v1.0。原业务仍为 `waiting_metadata_admission`，release=`2026-09-23.1`，Scope=`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`。

已完成补充调查为 `completed_pending_review`，3次HTTP200、109089 bytes；其Scope仍为 `a9864b727e1a60f45b94b4fd4a447a8fd405c18b8b2e2b3329a4a7f436c58cd3`。原始STAC、Apache、NOTICE的既有SHA256通过本机只读Preflight重核，root确有本次唯一child URL。没有重新获取三份资料或访问Parquet。

本次是原受控调查的**单资源配置**，不是另一套采集器或预算权威。M1/M2/M3业务代码和契约不变。

## 2. 实际新增和修改

| 文件 | 作用 |
|---|---|
| `src/verdantrock_leads/multi_source/overture_controlled/release_discovery.py` | ReleaseApproval/ReleaseCaps/ReleaseCampaign；固定URL/版本/证据hash；历史绑定、分析、Preflight、Prepare和安全摘要 |
| `scripts/m1_3_2_1_trial.py` | `preflight / authorize / prepare / execute / verify / export`，真实授权补全只供未来已获批准的本机交互操作 |
| `tests/test_m1_3_2_1_release.py` | 单请求Mock、临时唯一账本、三库备份和完整执行/核验、异常/防重/恢复测试 |
| `.../overture_controlled/supplemental.py` | 将固定操作/URL/文件名/分析方法提为可信类配置；默认值与旧流程相同。复用原HTTP、证据保存、Execute、Verify；旧Scope公式不改 |

没有修改ControlledHTTP实际wire reader、UsageLedger、旧预算、Provider、数据库Schema、Accepted ADR、M1关联或M3地图Schema。

## 3. 唯一网络路径和硬限制

唯一GET：`https://stac.overturemaps.org/2026-09-23.1/catalog.json`。

固定最多1次尝试；单响应及整批262144 bytes；共享UTC日Overture上限24。不同release、query、尾斜线变体、根目录、registry、Parquet、Range或其他操作在预留前拒绝。没有HEAD、重试、重定向、自动跟随链接或切源。

仍使用原ControlledHTTP和requests Session，TLS校验开启、cookie/netrc身份禁用、重试为0、`allow_redirects=false`、`Accept-Encoding=identity`，connect/read timeout=5/10秒、读取阶段期限检查30秒；不是对OS DNS/TLS和排队的绝对墙钟上限。计量为HTTP实体，不是TCP/TLS总流量。

本入口没有PyArrow、S3文件系统、DuckDB、浏览器资源加载或自动schema下载。解析JSON、schema字符串、href和URL解析不会发请求。不是宣称项目内所有旧Provider都没有远程IO；旧路径没有被本入口调用。

## 4. 授权、账本与原件

新Scope：`592e37fad08d2d58ae23e85b613c9c9919369ebafb6fecf5c775b8b1913a050c`。旧两份Scope、授权、执行及消耗保持不变。

ReleaseApproval必须有新的ID/操作人/批准引用/实际确认时间，网络许可确认、限定catalog技术用途审批引用、零费用明确确认、实体计量及必要审计追加批准。默认缺任一项拒绝；继承原有效期检查，不能晚于父截止2026-10-23 00:00:00+08:00。

未来Prepare复用原三库备份和行保护；仅在原 `data/leads.sqlite3` 新增一个run，逐请求在同一UsageLedger预留并追加usage，不另建预算库。新调查绑定原业务整行及已完成补充调查整行、三个原件SHA、实际href和16资产清单；其变化会阻断。

成功时排他保存 `release.raw.json / evidence_0.json / release_analysis.json`，记录时间、固定URL、HTTP状态、实际ETag/Last-Modified或null、bytes、SHA256、request_id、usage_id，摘要锚定账本。控制台/安全导出不输出原文、任意href、操作人或凭据。

## 5. 分析和停止

只解析有界真实JSON：拒绝重复键、NaN/Infinity、非法结构。记录节点类型/ID，显式release不一致即停；若响应体没给足release标识，保留 `provenance_only_unknown_in_body`，不能把请求路径推成正文已验证。

保留所有实际links/assets及扩展描述，匹配原16个精确URL；核对已声明的Size/ETag，冲突即停。根/主题/Item空间范围只记录为声明，不自动施加到每个文件。Places链接仅为候选入口，全部 `automatically_requested=false`。始终不选资产、不签发准入、不导入企业。

若无文件级依据，完成后停止并提示人工评估Geo Asset Locator或其他独立获准来源，不把发现更多href转为自动递归调查。

## 6. 运行状态与兼容性

`prepared`可在有效批准内领取一次；领取后运行、中断、超时或证据落盘失败不允许重领/重发。新进程可只读Verify/安全导出；不确定请求保留262144字节占用及调用，进入对账。没有自动退款、删除标记或换ID续额入口。

完成仅为 `completed_pending_review`，不是TechnicalAdmission或SG定位成功。M1/M2/M3相关旧路径在本轮选定回归中检查；实际测试结果见 [验收报告](M1_3_2_1_ACCEPTANCE_REPORT.md)。没有重新执行正式业务或采集。
