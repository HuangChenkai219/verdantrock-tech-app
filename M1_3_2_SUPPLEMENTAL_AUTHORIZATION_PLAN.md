# M1.3.2 SupplementalDiscovery｜独立授权计划

日期：2026-10-17。用户已批准这三个固定端点的调查设计；**本轮没有签发、保存或登记真实可消费授权**。后续需用户审阅本轮离线交付，并由获准本机操作人明确确认后执行。

## 1. 两个范围严格分开

| 项目 | 原业务批次（不变） | 新独立调查 |
|---|---|---|
| Authorization ID | `m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233` | 未来本机一次生成 `m1_3_2_supplemental_<UUID>`，目前未生成 |
| Execution ID | `a7a21e88-7151-4204-a231-3a9eb7827dbb` | 未来登记一次生成，目前未生成 |
| Scope Hash | `0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab` | `a9864b727e1a60f45b94b4fd4a447a8fd405c18b8b2e2b3329a4a7f436c58cd3` |
| 状态 | `waiting_metadata_admission` | 尚未登记；执行仍关闭 |
| 实际请求 | 5 次、446417 bytes | 0 次、0 bytes |
| 权威 | 原 `data/leads.sqlite3` UsageLedger | 同一个数据库、同一个 UsageLedger |
| 允许内容 | 原批准条件不变 | 三份公开技术/许可原文；无 Parquet、无企业行 |

新调查 Scope 绑定固定 GET、三个完整 URL、3/786432/262144 限额、日上限 24、无重试/重定向/链接跟随/Parquet/业务读取/许可签发，以及原确定性 campaign 与原 Scope。登记再绑定原行 hash、原授权和执行 ID、release 与资产清单，禁止替换父批次。

## 2. 本机确认必需字段

由 `scripts/m1_3_2_supplemental_trial.py authorize` 在真实交互终端填写，不能在本轮 Codex 中运行：

- `actor`：本人实际身份，隐藏输入；不得按 Windows 用户名推定。
- `SELF / DELEGATED`：本人或明确受托；受托时另填授权依据，保存于受保护回执。
- `reference`：本次用户批准三个固定 GET 的真实记录引用，隐藏输入。
- `approved_at`：程序记录实际本机确认时间，不倒签、不伪造原批准时间。
- `expires_at`：与原授权相同或更早；当前父截止 `2026-10-23T00:00:00+08:00`，不得延长。
- `confirm_live_network / network_permission_reference`：操作人明确确认独立 Windows 环境有合法出站 HTTPS 权限，并提供真实依据。不能因为没有禁网变量就视作已经获准。
- `allow_canonical_audit_writes / approve_http_entity_body_metric / daily_http_limit=24 / approve_daily_http_limit_override`：必须明确记录原唯一账本追加和 HTTP 实体计量。
- `synthetic=false`：真实入口不接受测试批准文件；测试批准仅存在于隔离夹具。

固定保存目录为 `data/diagnostics/m1_3_2_supplemental_authorization/`。本机设置 NTFS ACL 后才写 `operator_receipt.json` 与 `approval.json`，Git 必须忽略。已经存在该目录或 campaign 即拒绝重新签发；失败后保留证据，不能删除后重建。

## 3. 账本和限额

三个精确端点见 [实施报告](M1_3_2_SUPPLEMENTAL_IMPLEMENTATION_REPORT.md)。每 URL 最多一次；整批 3 次尝试 / 768KiB，单响应 256KiB。同 UTC 日 `provider_usage(provider='overture')` 所有历史行共同计入 24 次，失败和未知也计入。

本轮只读检查当日已有 5 次、可用日余额 19；这只是快照，真实请求前必须重新持久化检查。新调查最多再用 3 次，不修改或转移原 5 次，不修改原 32MiB 批次额度。调查字节是本次明确批准的独立 768KiB，不冒称包含在原已使用字节中。

预计公开接口调用费用 US$0，仅估算；未独立核实账单，不允许增加付费服务。遇到认证、付费或权限异常停止，不能另换 URL。

## 4. 预期新增与不变项

未来经批准登记：在现有 `provider_runs` 新增一个调查行；逐次在现有 `provider_usage` 最多新增三行；本次新行状态可更新。没有数据库迁移或新预算库。

正式登记前备份三库；保存全历史行 hash，Verify 排除本次调查行后复核旧行。原 business run 的整行绑定必须不变；OSM/ACRA 库文件 hash 必须不变。不得更改企业、复核、销售、旧授权、Scope、历史额度或旧失败状态。

新调查成功不签发 TechnicalAdmission 或 Business RightsGrant，不解锁原 Range。原业务仍待空间与混合许可人工审查，仍受原到期日限制。若 STAC 仅给真实下一层 href，保存后提出新的精确调查建议，不跟随、不借用本次未用额度。

## 5. 当前准入结论

**离线代码准备完成；真实运行 WAIT。** 当前 Codex 环境 `network_permission=prohibited`，无本次真实授权文件或登记，不允许 Execute。用户审阅后，应在独立、获准的 Windows 终端按 [操作指南](M1_3_2_SUPPLEMENTAL_POWERSHELL_GUIDE.md) 确认操作人、网络和有效期，再登记及单次执行。不得修改禁网环境变量、关闭 TLS 或切换未获准出口来绕过限制。
