# OSS-01.5.2.15｜ACRA C 数据权利、字段许可与留存治理验收

2026-11-27（北京时间）。**RESEARCH_PARTIAL。官方许可、九字段、历史审批范围和运行门禁已核验。来源账户级额度、跨端点计数和真实留存绑定仍待确认。真实采集保持关闭。** 本轮交付供现有单 Owner 审阅的 RightsGrant 草案，尚未签发。没有修改运行代码、配置、数据库、Owner、Session 或既有授权。

## 当前工作区与审批范围

从 DEV_LOCAL 工作区指针独立解析目录，核对原 Owner 的 Windows 身份绑定、Management `bound_path`、原 Worker Authority 和 `authority_path`。实际隔离候选库为 `acra_candidate0001`，新版协议库为 `acra_batch0003`。候选、观察、回执和新协议调用均为空。旧 `acra_batch0002` 保留。本次检查未观察到同工作区 Worker 运行，配置继续为 `SAFE_START / WORKER_DISABLED`，网络开关与真实候选访问保持关闭。当前 launcher Session 在 2026-11-27 15:51:47（北京时间）到期，验证返回不可用。身份与存储绑定保持一致，本轮未刷新会话。历史 `403` 取自 .14 原生证据，本轮使用隔离回归验证拒绝路径。[本机只读核验](../../oss/evidence/oss_01_5_0215/dev-local-readonly-verification.json) · [.14 验收](OSS-01.5.2.14_ACCEPTANCE_REPORT.md)

已逐一交叉验证历史 Owner 回执 49／50／51、三项决策指纹、Worker TaskSpec 和旧协议库中同一 Execution 的 `version_selections`。一致范围为 SG、ACRA C `d_c0650f23e94c42e7a20921f4c5b75c24`、Primary SSIC **23951**、`Local Company`、`Live Company`。次行业只作为观察列。其他 M1 历史范围中的 `23959` 不进入本试点。当前旧计划禁用、没有绑定 Worker grant、无相应业务 Run。曾通过的范围审阅已经结束，旧协议记录为元数据版本不完整导致收尾失败。此范围用于审查和草案，不提供新的执行权。[历史审批回执](../../oss/evidence/oss_01_5_029/owner-review-receipt.json) · [M1 历史报告](../lead-collection/M1_1_ACCEPTANCE_REPORT.md) · [ADR-0007](../../architecture/adr/0007-acra-c-observed-content-binding.md)

## 许可与字段判断

ACRA C 分片页面适用 **Singapore Open Data Licence 1.0**。对于覆盖的非个人数据，官方准许商业使用、复制、传输、分发和衍生分析。内部员工通过同一公司受控软件查看可按这一许可设计，未发现此场景有额外逐人许可要求。适用端点、凭据、保密及限流仍须遵守 API Terms。外部条款并未为所有字段值担保，也不授予个人数据、来源机构无权许可的第三方权利、专利、商标或设计权。不得暗示官方背书。注册名称像人名时须结合语义复核，单靠字符样式不足以判断数据是否属于自然人。`Local Company` 限制登记类型，无法保证每个名称或活动描述中均无个人或第三方受限内容。未在查阅资料中确认分片专属的固定保存日期或额外字段条款。 [官方许可](https://developers.data.gov.sg/open-data-licence) · [API 条款](https://developers.data.gov.sg/privacy-and-terms) · [ACRA 说明](https://www.acra.gov.sg/resources/open-data-initiative/) · [C 分片](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)

下表按可许可部分列出外部判断及项目路径前提。“C”为 `CONDITIONAL`，同组中的每一维度均适用。`UNKNOWN` 涉及实际处理、存储、支持及备份地区，ODL 对覆盖数据的全球许可已确认。内部草案仅范围明确的隔离候选、授权员工复核和衍生内用；主数据、CRM、导出和对外分发均继续关闭。任何含未获授予权利的值先拒绝入库，须独立权利依据方可重新审议。[逐字段、逐维度及证据矩阵](../../oss/evidence/oss_01_5_0215/rights-matrix.json)

| 字段 | 读取／商用／B2B | 隔离／复核／展示 | 主数据／CRM／导出 | 衍生／留存／备份 | 地域 | 署名 | 字段检查重点 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `uen` | C | C | C | C | UNKNOWN | C | 只用法人登记标识，避免自然人关联及反查。 |
| `entity_name` | C | C | C | C | UNKNOWN | C | 人名、可识别内容和标记疑义单独审查。 |
| `entity_type_description` | C | C | C | C | UNKNOWN | C | 只接收 `Local Company`。 |
| `entity_status_description` | C | C | C | C | UNKNOWN | C | 只接收 `Live Company`，显示为登记状态。 |
| `registration_incorporation_date` | C | C | C | C | UNKNOWN | C | 仅使用企业登记或成立日期。 |
| `primary_ssic_code` | C | C | C | C | UNKNOWN | C | 精确 `23951`，保留主行业语义。 |
| `primary_ssic_description` | C | C | C | C | UNKNOWN | C | 异常自由文本及第三方内容筛查。 |
| `secondary_ssic_code` | C | C | C | C | UNKNOWN | C | 可空、仅观察，不扩入筛选。 |
| `secondary_ssic_description` | C | C | C | C | UNKNOWN | C | 可空、同等自由文本审查。 |

署名随内部界面和使用数据的报告展示，至少包括数据集名、ACRA、取得日期、数据集链接和最新版许可链接。工作台显示的登记观察无需推导企业实际生产能力、工厂、法人确认或销售资格。历史画面中一般模块的 `502 contract_mismatch` 记录为 SAFE_START 独立待办。[来源登记与归档引用](source-register.md)

## RightsGrant 与运行门禁核验

| 对象或条线 | 现有实现与未来规则 |
| --- | --- |
| 模型 | `RightsGrant` 明确 Provider、Product、Dataset、国家、身份粒度、企业事实字段、内部商用、B2B、CRM、导出、留存、审阅人和时间。`CandidateObservationRights` 补充九来源列、固定用途、无对外分发；事实白名单仍仅 `company_name`。分片、SSIC 及去向另由范围和目标绑定。未来补充部署地域、衍生级别、证据编号及许可版本、独立生效/复核、撤销事件、分层留存和不可变修订引用。 |
| API 和请求 | API Terms 与内容 RightsGrant 并行。历史 `PilotAuthority` 重新计算三项决定和范围、会话、目标绑定、当前权利。双阶段观察目前只允许合成注册。真实 API 须同时通过新批准的源权利、配置、限额和独立单次执行授权。通用 `acra.yaml` 的历史字段及 CRM／CSV 权限不适用此试点。 |
| Metadata、解析与 CSV | `observed_acra` 检查范围与权利，再留原 Metadata。`validate_rows` 对精确投影、三项 EQ、类型及行／字节限制进行校验；CSV 经过检查才进入 DPAPI 封套。当前结构校验欠缺针对名称和描述的逐值个人资料／第三方权利筛查。真实开放前加独立门禁，未裁定内容不得复制到原文件证据、候选、复核或日志。 |
| 候选与复核 | 现有隔离接收事务约束 Scope、租约、回执及期限。真实绑定固定 `content_enabled=False`，列表仅空、详情拒绝。合成读与复核按存储到期时间和会话限制。将来开放前，列表、详情、复核、回执等路径还须实时校验不可变 RightsGrant 修订及撤销，不能只依赖写入时期限或 TLS/DPAPI。 |
| 导出、日志、缓存与备份 | 新候选界面未接导出、CRM 或主数据写入；既有其他模块工具需要维持隔离。日志需仅保留最小摘要。`no-store`、过期隐藏和物理清理属于不同层。现行清理已覆盖结构化候选、复核理由、Metadata 正文及专用封套。真实 WebView2 缓存、历史独立文件、备份副本、不可变回执的长期处置尚无完整验收。 |
| 生命周期与不可变性 | Owner 命令回执、Scope 指纹和收据实现原引用绑定，候选回执不可变。当前没有能单独签发、撤销并覆盖全部读取路径的新实际权利修订登记。本阶段草案审核人、时间、修订号、撤销状态、地区和批准期限均待审，任何历史权利不得自动继承到新版库。 |

相关实现见 [RightsGrant](../../../src/verdantrock_leads/b2b_sources/models.py) · [候选权利模型](../../../src/verdantrock_leads/b2b_sources/acra/pilot_rights.py) · [历史授权门禁](../../../src/verdantrock_leads/worker/acra_pilot.py) · [观察路径](../../../src/verdantrock_leads/worker/observed_acra.py) · [候选 API](../../../src/verdantrock_leads/api/acra_candidates.py) · [绑定实现](../../../scripts/dev_acra_c_review.py)。

### 未来规则补充

本报告与 [留存提案](retention-policy-proposal.md) 追加治理依据，既有 DATA_GOVERNANCE、CONTRACTS、ADR-0005、ADR-0007、Architecture Baseline 和历史报告按原义保留。继续区分以下规则。

- 合格非个人数据的公司内用、受控员工展示和衍生统计有许可依据，草案不对一般商业使用设置额外外部逐人审批。主数据、CRM 和导出的关闭源于试点用途和内部业务门禁。未来新用途分别审查。
- ODL 授予的许可期间、实际内容留存、审阅有效期、执行请求窗口和 DPAPI 文件到期分别记录。内部审阅到期只影响内部准入，无法据此判定官方许可到期。公开限流窗口与内部 UTC 日账本分别核验。
- 仅建议批准上限为原 Metadata 30 日、投影原 CSV 72 小时、候选与复核理由 30 日、最小对账审计 365 日。以更早的适用期限截断。批准前不得改配置或写入权利修订。代码直接绑定较短截止的现状保留，未来先验证分层留存、过期拒读、清理及恢复。

## API 与预算核验

| 类别 | 已证实 | 待证实或项目约束 |
| --- | --- | --- |
| 官方 10 秒限流 | 无 Key／Dev／Prod 顺序。Realtime v2 为 **6／12／30**，Datastore Search 为 **4／8／20**，Dataset Downloads 为 **2／4／10**。 | Metadata 虽使用 v2 路径，但未列专属归类。Initiate 和 Poll 属于下载流程，共享窗口及 Key／IP／账号计数键未确认。 |
| Download Dataset 页面 | 指南提示 **5 次／分钟**，超额可能 `429`。 | 与 10 秒档级、各 Key 档位默认值和签名 CSV 是否共享未确认。最终文件 GET、独立字节/行数硬限、UTC 日额度、剩余和重置时刻均 UNKNOWN。Datastore Search 的 100 行为文档默认参数，且不在试点范围。 |
| 本机凭据 | 变量配置引用存在，进程、Windows 用户／机器环境和两个检查到的 `.env` 中未检测到非空值。 | 实际官方账户、Key 等级和可用额度 UNKNOWN。Production 文档用途说明未证明小规模内部开发试点必须申请 Production。未登录官方账户或读取密钥值到交付。 |
| 内部 UTC 日账本 | `provider_usage` 为原计量权威。检查时当前 UTC 日零 ACRA 预留。历史发现路径使用内部日上限 5；历史 `.9` 唯一预留为 Usage 7，旧剩 4 API、1 文件。 | 旧预算不可移用。内部零预留无法推出官方可用数。协议镜像用于对账，不能重复计费。 |
| 单次新执行设计 | Metadata 两次、Initiate 一次、Poll 至多两次，共至多 **5 API + 1 文件 GET**；13 秒起始间隔、完整六次跨度至少 65 秒；2 MiB、20 条、零付费、零重试。 | 未签发。必须确认最坏请求覆盖所有官方／内部共享约束。不能用协议切换、换 ID、重复 Poll 或跨日规避额度。429 或 UNKNOWN 沿用原停发和对账。 |

[官方限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits) · [下载协议](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [Key 档位](https://guide.data.gov.sg/developer-guide/api-overview/how-to-request-an-api-key) · [额度机器核验](../../oss/evidence/oss_01_5_0215/quota-assessment.json)

## 验证与未决项

13 项隔离回归通过，覆盖观察与账本、失效 DPAPI 文件、九字段入库门禁、候选过期拒读与清理、Owner 独立复核、真实目标无当前权利时拒绝，以及幂等与 UNKNOWN。文档交付机器核验包括 9×14 权利单元及未激活草案。无真实 ACRA API、CSV 下载、Worker 或 Scheduler 启动、授权、预留、扣费、企业库／CRM 写入。历史、数据库和 Git 指纹见 [机器核验](../../oss/evidence/oss_01_5_0215/verification.json) · [回归 JUnit](../../oss/evidence/oss_01_5_0215/regression.xml) · [前后指纹](../../oss/evidence/oss_01_5_0215/file-changes.json)。

下一阶段沿用原 Owner，按受控入口恢复会话后审阅部署及备份地域、九字段内容筛查、实际留存上限和撤销恢复。同步取得当前账号／端点额度及签名文件计量的官方依据，然后才考虑绑定新版隔离库的单次执行。独立 [英文咨询草稿](official-inquiry-draft.md) 已完成，未发送。当前无须重复登记管理员或启动运行模式。
