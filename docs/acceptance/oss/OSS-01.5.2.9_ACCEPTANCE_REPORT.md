# OSS-01.5.2.9｜ACRA C 来源额度、Owner 审阅与首次 Metadata

2026-11-25（Asia/Shanghai）。**额度、Owner 审阅、Metadata GET 和结构核验通过，版本绑定与 CSV 授权 BLOCKED。** 官方响应未提供独立 Dataset Version，执行按本轮规则在版本锁定前停止。[机器核验](../../oss/evidence/oss_01_5_029/verification.json)

## 额度和 Owner

北京时间 17:14 已超过指定 08:00。只读核验原 DEV_LOCAL Windows Owner、有效会话及 Worker Authority，来源级 UTC 日已预留 0/5。执行 `a5e6646c-6dc9-57a9-a5ed-162faf736fc5`、计划 `b76882b9-6cad-5edc-9462-28014d09ed77` 和 .28 修订范围绑定一致，执行预览仍有效。

负责人在现有 Windows 原生窗口完成一次范围审阅。来源权利、数据范围、执行范围分别记录为审计 **49、50、51**。随后负责人在 Metadata 专用窗口明确批准唯一一次 GET，审计 **53**。回读确认原三项决定、独立 Metadata 许可和当次使用记录。[原生审阅与批准回执](../../oss/evidence/oss_01_5_029/owner-review-receipt.json) · [范围摘要核验](../../oss/evidence/oss_01_5_029/scope-verification.json)

## 官方响应与停止位置

唯一一次官方 Metadata GET 返回 **HTTP 200**，耗时 2.096 秒，共 **12,865 字节**。原文字节留证及复算 SHA256 为 `6f7c89be632c46536c296398458da61c0610b9bb8e32cc8a07183932aaa7e075`。用这次实际响应独立核验了 C 分片 Dataset ID、来源和格式、完整 **53 列** Schema、有序九字段投影以及官方更新时间 **2026-11-16 10:11:01（北京时间）**。完整和投影 Schema 摘要均与已审结构参考一致。[原始响应](../../oss/evidence/oss_01_5_029/raw-metadata-response.json) · [新 Schema 核验记录](../../oss/evidence/oss_01_5_029/schema-verification.json)

实际载荷没有 `datasetVersion` 或 `version`。数据更新时间用于核对发布时点；独立版本状态为未提供。此前已在单次许可中明确缺版本即停，程序返回 `metadata_dataset_version_missing`。协议批次记为 `failed`，新不可变快照 ID 及绑定 SHA256 留空。无重试，无历史快照替用。[版本绑定状态](../../oss/evidence/oss_01_5_029/version-binding.json)

## 账本和下载预览

Usage ID **7** 记录一次 Metadata，余量 **API 4、文件 GET 1**。本轮 Initiate、Poll、下载前 Metadata 复核、文件 GET 均为 0，重试为 0。将原九字段隔离存储与限期 DPAPI 原文证据、到期清理、候选暂存及人工复核边界用于检查下载预览。拟用定向执行仍限对应 ID、Poll 最多 2 次、间隔至少 13 秒。下载预览为 **PREVIEW_BLOCKED**，无下载许可或可执行版本绑定。[真实请求账本](../../oss/evidence/oss_01_5_029/request-ledger.json) · [CSV 下载授权预览](../../oss/evidence/oss_01_5_029/download-authorization-preview.json)

发送前的到期检查成功，删除 0 个封套。定向 Metadata 测试 5 项通过。实机新 Run、候选、观察、人工复核和正式企业写入均为 0。计划继续禁用，无常设授权。Scheduler、全局 Recover 和 CSV 下载均未启动。29 项保护对象中，只有本次批准涉及的 Management、Worker 和协议库发生变化，既有账本及审计行保持原样。Git HEAD、暂存区和既有工作区状态核验通过。[定向测试](../../oss/evidence/oss_01_5_029/regression.xml)
