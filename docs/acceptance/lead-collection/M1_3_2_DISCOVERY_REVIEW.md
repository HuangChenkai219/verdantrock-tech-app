# M1.3.2｜Discovery实际结果审核

审核时间：2026-10-17T16:42:58.166307+08:00（新加坡时间）。仅使用本地已保存证据，本轮外部HTTP=0；不运行Prepare/Execute，不修改正式库、旧授权或Scope。

**最终结论：WAIT。** Discovery审计通过，但单资产新加坡覆盖证据及精确资产许可审核尚不足，不生成或签发TechnicalAdmission，不自动推进。

## 身份及原账本

- Authorization ID：`m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`。
- Execution ID：`a7a21e88-7151-4204-a231-3a9eb7827dbb`。
- 固定campaign：`9dbbfb3c-389e-5207-bf5b-f6d7e4f4cfd7`。
- Scope：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`。
- 原授权登记的实际确认时间：2026-10-17T16:08:46.871466+08:00；截止2026-10-23T00:00:00+08:00，本次审核时仍在有效期内。用户原批准日期2026-10-16与该实际确认时间不同，不倒签。
- 账本仍为原data/leads.sqlite3的provider_runs/provider_usage；未新建或修改任何授权。等待状态为waiting_metadata_admission，pending=null，synthetic=false。

## 五次实际调用逐项核对

| 顺序 | Usage ID | 操作 | HTTP | 实体bytes | 状态 |
|---|---|---|---|---:|---|
| 1 | 17 | stac | 200 | 6,529 | ok |
| 2 | 18 | licence | 200 | 161,971 | ok |
| 3 | 19 | licence | 200 | 125,952 | ok |
| 4 | 20 | licence | 200 | 145,138 | ok |
| 5 | 21 | directory | 200 | 6,827 | ok |

每个request_id、usage_id均唯一；operation、run_id、状态、0费用估算及固定官方URL的SHA256逐条对应。ledger_consistent=true，needs_reconciliation=false。五次接收量相加=446,417，等于bytes_received和byte_charge；均在各自响应上限内。真实HTTP=5是该批次已有历史，本次审核新增=0。

开始2026-10-17T08:24:04.410414+00:00，结束2026-10-17T08:24:13.409815+00:00。原授权批准日期不用于伪造执行时间。预留credit每次8MiB是传输前保守信用，不能相加冒充实际接收；五次成功后保守占用已结算为446,417。

## 已保存与未保存的证据

本次目录只有三份原文档、三份数据库备份及两份业务隔离副本。原始STAC JSON和S3目录XML**未落盘**；release与16个精确资产保存在原账本解析后的检查点，原始两份响应不能离线重放或单独核验全文hash。代码在各请求前锁定URL并保持TLS验证；账本保留URL hash、200、实体数、时间及解析结果。本报告不把解析后的checkpoint冒称原始STAC/S3原件。

Places本地官方文档另指向release/2026-09-23.1，构成版本路径的交叉证据；这证明本次锁定版本一致，不证明审核时上游latest永远不变。后续仍保留版本复核停止规则。

## 三份文档hash

| 原文件 | bytes | SHA256 | 与checkpoint |
|---|---:|---|---|
| licence_0.txt | 161,971 | `da7078edb667520e6ddc4536caa49fd33904cca8b5a7da1b330c816e07df3eea` | 一致 |
| licence_1.txt | 125,952 | `08b00a28152dcc23eaebe421ab1b53815f81e1c5e6b7418bcc4246bd5ee6a82e` | 一致 |
| licence_2.txt | 145,138 | `db4c25f9412aeff411b84fc5b6cbcf3a335514a98cc893abddec6f2213e37b82` | 一致 |

URL映射依次为官方Places指南、Attribution、CDLA-Permissive-2.0；详见[许可审核](M1_3_2_LICENSE_REVIEW.md)。未重新下载文档、未跟随链接。

## 资源余量

- 已消费5/24次；本次UTC日2026-10-17已有Overture尝试5次；即时可用上限19次，仍须原账本每次预留，不是新额度。
- 实体占用446,417/33,554,432 bytes，剩余33,108,015 bytes（约31.574264MiB）。
- 技术阶段已有0次，若后续满足门槛，最多3次Range，实体最多2,097,164 bytes（头4+尾8+footer最多2MiB）；没有额外HEAD、许可下载或自动重试。
- 完成最大技术阶段后，整批已用最多8次、剩余最多16次；实体累计最多2,543,581、剩余31,010,851 bytes。业务前后两个STAC及全部业务Range继续从这同一余额扣除。

## 历史保护

独立以本次Prepare前的实际SQLite备份逐表对照，共44张非系统表；仅排除本次新run及其usage，历史行差异0。SQLite内部自增序列的正常技术增长不混称旧业务变更。三库integrity=ok、FK=0；当前主库17个provider_runs、21个provider_usage，是原16/16加本次1/5的预期增量，本轮审核增量0。

原正式企业5、ACRA7、复核46、字段证据33、Google ID38、OSM27不变。业务decoded/scanned/places/data_requests均0，无新地图地点、关系或销售资格。两来源库与原备份保持一致。

安全可复查数据：[evidence.json](../../../data/diagnostics/m1_3_2_discovery_review/evidence.json)。其中只含技术审计及公开资产信息，不包含实际操作人或秘密。
