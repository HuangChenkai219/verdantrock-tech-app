# LEAD-INTELLIGENCE-STRATEGY-01｜全球线索采集长期战略与开源复用

- 生效日期 2026-12-10（北京时间）。
- 验收结论 **PASS，适用范围为治理文档和需求追溯**。实际线索质量、商业增量和新来源接入为 `NOT RUN`。
- 审查基线 `main@5c80a8a8961d710f7657768e0425f10a877758b6`。

## 生效位置

| 权威文件 | 更新内容 |
| --- | --- |
| [AGENTS.md](../../../AGENTS.md#线索质量优先的技术治理原则) | 强制摘要与必读链接，保留质量优先、复用、零采购成本默认路线和既有门禁 |
| [项目总规划](../../../VERDANTROCK_PROJECT_MASTER_PLAN.md#5-最终业务目标) | 明确三个目标客户群及从发现、核实、补全到现有准入和 CRM 的业务目标 |
| [开源复用规范](../oss/OSS_OPEN_SOURCE_REUSE_POLICY.md#1-使用场景与优先级) | 研究完整平台、工作流与独立模块，按信息增量、研发维护收益和可回退性选型 |
| [CONTRACTS.md](../../architecture/CONTRACTS.md#12-provider-quality-profile) | 在现有 Provider Quality Profile 补足身份、实际生产、法人和设施关系、联系渠道、重复和合格企业增量评价 |
| [DATA_GOVERNANCE.md](../../architecture/DATA_GOVERNANCE.md#41-多来源质量评价的证据与使用权限) | 明确六类字段、证据状态、分母、同口径对照与单条合格线索综合成本 |
| [EVOLUTION_PLAN.md](../platform/architecture/EVOLUTION_PLAN.md#全球线索采集的长期演进目标) | 确立企业发现、信息补全、生产识别、研发效率的研究顺序和阶段验收门槛 |
| [线索采集产品要求](../../product/LEAD_COLLECTION_DAILY_OPERATIONS.md#1-日常使用目标) | 明确日常任务的候选目标沿用原口径，真实质量和净新增合格线索由现有质量档案评价 |
| [交接](../../HANDOVER.md)、[验收目录](../catalog.json)、[验收索引](../INDEX.md)、[功能登记](../../coverage/features.json) | 登记现行规则、唯一正式报告及现有功能的需求追溯，由原工具生成派生矩阵 |

## 四项原则与现行规则对齐

1. **线索质量与信息完整度优先。** 将法定身份、主营业务及产品、实际生产设施及设备、联系渠道、经营活动和证据纳入目标。登记地址、地图位置、生产设施和运营主体各有证据要求。逐字段按获权且适用的范围计算完整度，区分未知、未请求、无权获取、确证不存在。沿用现有质量档案、双评分和证据状态，不改变接口、序列化或通过阈值。
2. **优先复用成熟开源并提高研发效率。** 候选须说明实际信息增量、生产商识别、联系方式、Windows 本机兼容、许可维护和工程收益。选择顺序为必要源码、独立模块、锁定本机依赖、有收益的公司 Fork、有必要的自托管、最后最小自研。
3. **执行 Zero-Cost-First。** 免费获权路线先以代表性真实样本和独立真值验证。重大质量或覆盖缺口成立后，付费补充须用同范围、同样本、同一标准证实增量，由 Single Owner 审核。零采购仍计本机资源、开发维护和人工复核。来源许可、隐私、存储、导出、跨境及业务权限继续适用。
4. **保护既有成果，增量开发。** 已验收直接复用，测试不足补验证，部分实现只补缺口，许可阻塞维持限制。替换通过功能、兼容性、质量及回退验收后才考虑清理。Provider、Router、Worker、Scheduler、账本、预算、数据审计及 Windows DEV_LOCAL 沿用。

现行规则没有遗留冲突。较早质量治理报告的并行商业研究描述与后来零采购成本生效规则分属历史阶段，未来付费候选按当前免费实测后补充的门槛。任务候选数、有效企业和合格线索各沿用原口径。来源新授权由 Single Owner 决定，既有常设授权内的日常操作沿用原执行规则。历史报告、Architecture Baseline 及 Accepted ADR-0001 至 ADR-0009 原样保留。 [原质量治理](LEAD-QUALITY-GOVERNANCE-01_ACCEPTANCE_REPORT.md) · [来源策略证据](LEAD-SOURCE-STRATEGY-01_ACCEPTANCE_REPORT.md) · [Zero-Cost-First 决议](LEAD-ZERO-COST-STRATEGY-01_ACCEPTANCE_REPORT.md)

## 保留的验收和技术状态

ACRA、OSM、Overture、Google 地图／ID 和官网权限、解析、证据沿用原范围。BCA 四列与 GeBIZ 七列只验证了合成兼容，静态来源权利、实际接线和业务质量仍待独立验证。GeBIZ 名称仅作发现候选。GLEIF、SAC、SCI 保留研究状态。PyArrow 保持生产默认，DuckDB 2.0.1 继续实验，Trafilatura 2.4.0 保留安全阻塞。继续复用 RapidFuzz、pyosmium、静态 HTML 和 JSON-LD。 [来源合成验收](SG-ZERO-COST-SOURCE-02_ACCEPTANCE_REPORT.md) · [技术隔离复验](../oss/OSS-P0-02_ACCEPTANCE_REPORT.md)

## 验证和交接

核对本文与现行规则的相对链接及章节锚点、报告归档、目录唯一条目、功能登记及派生矩阵。影响的既有功能为 `SOURCE-CATALOG`、`SOURCE-COMPARE`、`SOURCE-COMMERCIAL`、`QUALITY-PROFILE`、`LEAD-FUSION`、`LEAD-EVIDENCE`、`ENRICH-EXTRACT` 和 `COVERAGE-GOVERNANCE`。只追加需求追溯，业务功能状态及原验收证据沿用。 [覆盖检查结果](../../coverage/check-result.json)

执行 `tools/doc_archive/archive.py path` 和 `index`、`scripts/feature_coverage.py --inventory`、归档位置检查、任务文档检查和功能覆盖渲染与复核。首次归档检查遇到本任务创建的空临时目录访问拒绝。清理该空目录后，按相同归档规则复跑。三份正式 SQLite、生产代码／配置／依赖、历史报告、架构基线、Accepted ADR 及 Windows 运行环境均保持原状。本次没有安装依赖、启动采集、购买服务、调用来源 API、修改 CRM 或启用 Provider。
