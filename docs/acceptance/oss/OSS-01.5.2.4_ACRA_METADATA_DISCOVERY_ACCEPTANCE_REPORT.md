# OSS-01.5.2.4｜ACRA C 分片官方 Metadata 与 Schema 锁定

2026-11-24（北京时间）。**本轮验收 CONDITIONAL。** 经本人在 Windows 原生窗口批准，DEV_LOCAL 对指定 C 分片发出唯一一次 Metadata GET，返回 HTTP 200。已验证 53 列完整结构及按计划排序的九字段投影，保存原始响应，并将快照锁定到原试点计划。官方响应未提供独立 Dataset Version。[机器核验](../../oss/evidence/oss_01_5_024/verification.json) · [原始响应](../../oss/evidence/oss_01_5_024/raw-metadata-response.json)

## 授权与预算

- 现有 Owner、计划 `77954473-28b2-5b8d-8875-dbf16b5157aa`、预览执行 ID 与 Scope SHA256 均回读匹配。原审阅 43、44、45 保留，新增独立元数据授权，实际原生审计 ID 为 `47`。[前置范围审阅](OSS-01.5.2.3_C_PILOT_READINESS_ACCEPTANCE_REPORT.md)
- 原 Worker UsageLedger 先原子预留，记录 `Usage ID 2`，再发送一次 GET。HTTP 200，响应 `12,844` 字节，耗时 `1.87 s`。原 5 次 API 预算已用 1 次，剩余 4 次。Initiate、Poll、文件下载及新 Run 均为零。[请求和授权账本](../../oss/evidence/oss_01_5_024/metadata-request-ledger.json)
- Metadata 路径版本为 `v2`，下载路径为 `v1`。官方文档嵌入的 OpenAPI 规范版本为 `3.0.3`，其 `info.version` 为 `1.0.11`。实际 `lastUpdatedAt` 为 `2026-11-16T10:11:01+08:00`，记录为更新时间。[官方 Metadata 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/get-dataset-metadata) · [官方下载 API 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [官方 C 分片页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)

## Schema 与不可变绑定

Dataset ID、C 分片名称、CSV 格式、ACRA 管理方及 53 列的名称和顺序均核对通过。官方响应将 `dataType` 写成字符串，首次校验按 OpenAPI 文档的整数声明拒绝锁定。保留首次失败记录，使用同一份已验 SHA 的原始字节离线核对页面显示的 `Text`、`Text (UEN)`、`Date (YYYY-MM-DD)`，并按实际类型校验锁定。离线修正未产生新请求，也未改动首次账本行。

| 指纹 | SHA256 |
| --- | --- |
| 原始响应 | `d49456818afb6a6a7ec64776c3923cd2d6cb9adae8acae5f9ecedb9b22b16e81` |
| 53 列完整源 Schema | `9d92879397829b2531f8dbbf7e1c27693018cddc335a99a0182ed7c805c1d5d9` |
| 九字段投影 Schema | `f6c64019fb87db079c76e36f245bf2fcc4c712dd0294e60482cbe894c227fb29` |

快照 `b3fa1c06-c09f-569b-9b4b-ae976a3ca739` 保存在原 `acra_batch0002` 的版本批及选择记录。绑定关联原计划、Scope SHA256、专用授权和 Usage ID，复用 `acra_versions_v1`。完整指纹覆盖整个 `columnMetadata`，包括未知项。投影指纹按固定字段顺序保留原始映射、类型和位置。规范化使用 UTF-8 确定性 JSON，数组顺序保留。两种 Schema 指纹均不包含更新时间。[字段和指纹](../../oss/evidence/oss_01_5_024/schema-fingerprint.json) · [版本快照](../../oss/evidence/oss_01_5_024/version-snapshot.json)

## 保护与验证

真实 DEV_LOCAL 现在能只读回显已绑定的 Schema 和剩余 4 次 API 额度。计划继续禁用，执行授权未签发，Filtered Download 发送器关闭。原 Owner、Session、历史 Run、Usage ID 1、D22、正式数据库和候选库未变化。逐项核验原 27 项和两个试点库，共 29 项。仅 Worker、Management 与专用协议库发生本轮获准变化，旧记录逐项保持原样。Git HEAD、暂存区和既有未提交成果保留。[Git 与数据库快照](../../oss/evidence/oss_01_5_024/git-snapshot.json)

相关隔离回归 86 项通过，离线补充校验后定向复测 10 项通过，覆盖门禁 19 项通过。[相关回归](../../oss/evidence/oss_01_5_024/regression.xml) · [最终定向复测](../../oss/evidence/oss_01_5_024/final.xml)
