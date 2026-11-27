# ADR-0007｜ACRA C 分片双阶段观测与内容快照绑定

状态 **Accepted**。创建于 2026-11-26，批准于 2026-11-26。批准依据为负责人在 OSS-01.5.2.12 明确确认方案 C 和本 ADR 范围。批准仅覆盖 ACRA C 双阶段观测和内容快照绑定及其隔离实施。真实迁移、对外请求、数据采集和 Worker 执行须另有授权。Architecture Baseline v1.0 及原六项决策的历史批准快照保持原样。

## 背景

OSS-01.5.2.9 的 C 分片 Metadata GET 返回 HTTP 200。已存响应为 12,865 字节，含 53 列 Schema 和可核验的九字段投影。响应无独立 Dataset Version，严格绑定以 `metadata_dataset_version_missing` 停止。官方 `lastUpdatedAt` 是发布状态的一项观测；导入时间唯一性、不可回退性和跨端点原子一致性尚未证明。公开历史页面可显示导入时间，按历史发布精确下载及历史文件档案为 NOT CONFIRMED。Initiate、Poll 和文件 GET 的同发布原子绑定也为 NOT CONFIRMED。[.29 验收](../../acceptance/oss/OSS-01.5.2.9_ACCEPTANCE_REPORT.md) · [.10 调查](../../acceptance/OSS-01.5.2.10_ACRA_VERSION_BINDING_RESEARCH_ACCEPTANCE_REPORT.md)

## 决策和适用范围

为 DEV_LOCAL 增加显式选择、默认关闭的 ACRA C 专用模式，使用下载前后两次 Metadata 观测、CSV 原始内容指纹和不可变内部快照。禁止在旧严格路径缺少版本时自动转入本模式。现有严格官方版本绑定继续适用于旧执行、其他分片、国家及 Provider。未来只有官方版本身份和下载关联均有证明时，才可使用官方版本可信度。保留官方 `official_dataset_version` 可空，内部 ID 或指纹从不填入该字段。

| 可信度 | 证据 | 接收政策 |
| --- | --- | --- |
| `official_version` | 官方版本身份及实际交付文件的绑定均经可靠证明 | 满足其他权限及校验后可进隔离候选及人工复核 |
| `observed_metadata_stable` | 下载前后规定的观测属性一致，文件内容、权限、证据和账本均通过 | 可进隔离候选及人工复核 |
| `content_snapshot_only` | 只证明实际文件字节身份 | 禁止候选，仅留许可内的诊断证据 |
| `unavailable` | 证据缺失、冲突或无法确定 | 禁止候选，仅留许可内的诊断证据 |

`observed_metadata_stable` 表示观测窗口内未发现发布状态变化。缓存、相同更新时间的再次导入、回退和队列生成延迟仍可能逃逸检测。CSV SHA256 证明字节身份；此路径不提供官方发布原子性。观察失败不降级继续。

唯一试点为新加坡 SG、`sg_acra`、ACRA C 分片 `d_c0650f23e94c42e7a20921f4c5b75c24`。过滤固定 Primary SSIC `23951`、`Local Company`、`Live Company`。官方完整 Schema 为 53 列，CSV 最多 2 MiB、20 条。下表按已核验的投影顺序。[.29 Schema 证据](../../oss/evidence/oss_01_5_029/schema-verification.json)

| 顺序 | 字段 | 官方类型 |
| ---: | --- | --- |
| 1 | `uen` | Text (UEN) |
| 2 | `entity_name` | Text |
| 3 | `entity_type_description` | Text |
| 4 | `entity_status_description` | Text |
| 5 | `registration_incorporation_date` | Date (YYYY-MM-DD) |
| 6 | `primary_ssic_code` | Text |
| 7 | `primary_ssic_description` | Text |
| 8 | `secondary_ssic_code` | Text |
| 9 | `secondary_ssic_description` | Text |

## 时序及预算

| 步骤 | 操作 | 上限及前置 |
| --- | --- | --- |
| 1 | 下载前 Metadata | 1 次 API，先于 Initiate。原文、接收时间、身份、时间、完整结构及投影通过后持久锁定初始观测 |
| 2 | Initiate | 1 次 API，固定投影和筛选 |
| 3 | Poll | 最多 2 次 API，第二次未就绪即停止 |
| 4 | CSV GET | 1 次文件请求，仅使用本次 Poll 委派 URL。HTTPS，无代理、无跳转。链接只在内存，禁止持久化 |
| 5 | 下载后 Metadata | 1 次 API，须有已结算的文件检查点。若发现漂移，拒绝候选及重新绑定 |
| 6 | 本地快照及候选事务 | 0 次网络，全部关卡通过后生成不可变 Binding 和独立接收回执 |

最坏为 **5 次 API + 1 次文件 GET**，费用 0，发出请求的起始时间间隔至少 13 秒，六次的首尾至少 65 秒。统一 UsageLedger 在发送前原子预留。超时、失败和 UNKNOWN 保留原账本，自动重试为 0，无 HEAD 或额外条件 GET。官方 API 与文件是否共享总请求限制为 NOT CONFIRMED，实施前复核来源额度及本地共享上限。若要求保留旧 Poll 后文件前的第三次 Metadata，预算变成 6 次 API + 1 次文件 GET，须单独批准。本设计不使用 .29 余额、ID 或旧授权。

## 不可变快照、Worker 和数据边界

分别保存 Metadata 原始字节 SHA256、53 列完整 Schema SHA256、九字段 Schema SHA256 和 `release_observation_sha256`。仅已审阅的等价差异可以通过；未知发布属性变化阻断。先保存经许可的加密文件并读回验证，再由原 Worker 写持久检查点并结算文件 Usage。下载后 Metadata 通过后才生成最终本地快照，快照与候选接收回执通过同一执行幂等键对应。跨库通过检查点和终态回执对账。任何未明发送或提交保留原键、预留和锁，禁止补发。

继续使用唯一 DEV_LOCAL Windows Owner。来源权利、数据范围、执行范围和预算分别记录，三项决定可在同一次审阅中完成。真实授权必须为新建的单次明确授权，绑定来源、目的、字段、目标库、Execution ID、两种 Scope Hash、RightsGrant 修订、Worker Authority、预算和时效。来源许可独立验证。本模式不启用 D22、日程或全局 Recover，不增加 Worker 或账本。

候选仅进指定隔离库。人工复核独立记录，复核结果不提升为正式主档、CRM 客户、工厂、产品、产能、制造能力或销售资格。禁止导出、附加字段及未经批准的保留范围。CSV 使用原 DPAPI 到期拒读与清理，Metadata 原始响应另按自己的权限保留。完整技术设计含检查点故障窗口、快照字段、测试、恢复和回滚。[实施蓝图](../../acceptance/oss/OSS-01.5.2.11_IMPLEMENTATION_BLUEPRINT.md)

## 架构影响和替代方案

保留 Architecture Baseline v1.0、ADR-0001 至 ADR-0006、公共 Provider 契约、旧 CLI、数据库、版本表和历史授权回执。新增能力限于 ACRA 私有模式、专用证据和现有 Worker 的定向结算与提交接口，不需要放宽公共版本语义。若实施证明必须扩大公共契约，先单独评估并提交 ADR 修订。禁用新模式即可停止新增运行；已产生的证据和消耗账本依法保留，禁止降级重发或删除历史。

官方精确版本、历史存档下载仍可作为更强证据的后续来源，待官方契约可验证后另行审阅。英文咨询草稿独立准备，未发送。[咨询草稿](../../acceptance/oss/OSS-01.5.2.11_DATA_GOV_SG_INQUIRY_DRAFT.md) · [基线](../ARCHITECTURE_BASELINE.md) · [ADR 索引](README.md) · [正式验收](../../acceptance/oss/OSS-01.5.2.11_ACCEPTANCE_REPORT.md)
