# SG-ZERO-COST-SOURCE-02｜新加坡免费数据源现有能力审计与最小化离线整合

- 日期 2026-12-09，Asia/Shanghai。
- 结论 **PASS（现有能力审计、合成适配及定向回归）**。新数据产品的授权、真实文件验证和运行接线仍待完成。
- 基线 `f48c4772ee5ae318bf26874d4641ae2d1c5352fc`。
- 本次交付为合成测试、验收文档及追溯登记。生产业务源码、Provider 配置、依赖、DEV_LOCAL 启动、SQLite、历史回执和正式业务数据保持原状。

## 现有能力与复用裁决

| 来源及产品 | 当前能力与状态 | 裁决 |
|---|---|---|
| ACRA Filtered Download | 已实现和验证限定 SSIC 投影及原队列。R21 只证明其原批次、候选及回执范围 | 复用原适配器和限额。无需再开发下载器、领取或重试 |
| ACRA Datastore Query | 已实现和验证有界身份查询、严格 UEN 相符与响应检查 | 复用登记身份校验。授权按资源、字段和任务判断 |
| ACRA 静态 CSV | 已实现和测试受控九列投影、摘要、版本、重复检查和收件。支持范围以原 CSV 契约为准 | 复用原静态路径。新资产或字段须核权 |
| OSM 本地场所 | 已实现及测试，历史R21具隔离真实场所证据 | 复用现有场所库、位置投影与来源独立性。运营主体和实际生产需另证 |
| Overture Places | 已实现及测试，原有限任务有 GeoParquet 场所与回执 | 复用 Locator 的清单、SHA256、地域和读取预算校验。PyArrow 继续默认 |
| Google Places | 已实现受限用途，离线有测试。当前保留原地图／ID范围和权限限制 | RIGHTS_BLOCKED。禁止扩大为名单留存、CRM 或新采集 |
| BCA 受控 Datastore | `sg_bca.validate_response` 严查资源和精确 UEN、Workhead、Grade、Expiry Date。Worker 已有受控查询，`bca_history.project_directory_history` 已有历史回读。R20 是指定 UEN 的历史有限证据 | 复用校验与回读。历史证据保留过期日，当前资质及经营均未证明 |
| BCA 历史静态 CSV | 新产品部分具备可复用实现。合成四列可映射到现有验证器，正式静态收件、清单／版本及该产品的审阅接线缺失 | EXTEND_MINIMALLY。经独立验权后只补四列映射与有界接线 |
| BCA 实时目录 | 仅研究 | 保持 RIGHTS_BLOCKED。Datastore 回执适用原产品 |
| MOF GeBIZ | 仅研究。标准 CSV、名称归一化、行业候选和复核控制可复用。专用映射、队列接线和来源配置缺失 | EXTEND_MINIMALLY。仅七字段，供应商名称用于候选，人工核对独立身份 |
| GLEIF、SAC/认证机构、SCI | 现有关系与证据通道具备可复用能力。来源实接及范围有待核实 | GLEIF DESIGN_ONLY，SAC/SCI RIGHTS_BLOCKED |
| 企业官网 | 已具本机 HTML、JSON-LD、权利检查、证据及留存相关实现，实际采集依范围 | 复用现有解析器。任何新站点的访问和数据使用权单独审查 |

细分状态、代码、模型字段、功能编号与验收证据载于[来源能力矩阵](evidence/sg_zero_cost_source_02/existing_source_capability_matrix.csv)和[模块复用矩阵](evidence/sg_zero_cost_source_02/existing_module_reuse_matrix.csv)。[产品权利矩阵](evidence/sg_zero_cost_source_02/source_product_rights_scope.csv)逐项列出产品、字段和关联、留存、CRM/导出边界。权利结论来自本地代码、配置和已归档授权记录的适用范围；本轮未实时复核来源资格或条款。

## 最小适配边界

**BCA**。合成 CSV 白名单严格限定 `uen_no,workhead,grade,expiry_date`，经现有 Datastore 形状的测试夹具进入 `validate_response`。现有解析器对精确 UEN、大写 Workhead/Grade、日期及重复行使用固定规则。版号或摘要变化仍交给既有收件/证据规则。未来接线须绑定静态产品的独立清单、SHA256、版本、权利和回执。历史过期证据可读，历史记录保留与当前资质判断分别处理。

**GeBIZ**。合成七列覆盖 Tender No、Tender Description、Agency、Award Date、Tender Detail Status、Supplier Name、Awarded Amt。日期、状态及金额断言仅覆盖夹具，实际列名、日期格式、状态字典和交付兼容性保留 UNKNOWN。沿用 `csv.DictReader`、`cross_source._name_parts` 和 `enrichment.industry.assess_business`，保留重复供应商的不同采购事件。供应商名及采购描述形成活动候选，独立身份核验后再走既有人工复核。缺 UEN 时不得自动合并。行业词和中标记录无法证明搅拌站、粉磨设备、管桩实际生产或实际运营主体。

**已有权威**。ACRA 两套固定 CSV 契约不接受其他产品；GeoParquet Locator 的用途继续按地图清单和预算约束。原企业身份、去重和多址关系、证据管理、双评分、正式准入、CRM、Country Source Router、Worker、Scheduler、UsageLedger 沿用。现有 BusinessIngress 对两种新增产品拒绝直入。本轮测试没有增加生产映射、复核队列、证据库、采集入口、站点下载或备用通道。DuckDB、Trafilatura、extruct 采用状态继续以各自原验收为准。

## 离线兼容与回归

| 测试组 | 状态 | 证据及范围 |
|---|---|---|
| A 既有能力 | PASS | 127 项定向回归含 ACRA 字段、UEN、受控收件、OSM、Overture、Locator、Google 门禁、身份匹配和跨源融合 |
| B BCA | PASS（合成） | 四列映射、错误或不符 UEN、Workhead、Grade、日期、缺列、重复、过期记录保持、摘要变化；历史回读和受控 Worker 用既有测试 |
| C GeBIZ | PASS（合成）／NOT RUN（专用队列） | 七字段、金额文本和 Decimal、日期和状态、名称标准化、采购活动候选、重复供应商分组、不自动合并及去向拒绝 |
| D 跨源冲突 | PASS（现有机制及合成边界） | 新夹具覆盖法定名称差异和 BCA 过期保留；现有回归覆盖共址和多址、注册地与场所地址分开、OSM/Overture 重叠、未确认主体和关系审计。GeBIZ 实际身份接线 NOT RUN |
| E 权限及撤回 | PASS（现有门禁）／NOT RUN（新产品生命周期） | 来源及字段拒绝、内容摘要变化、版本冲突、撤权关联、CRM 违规去向拒绝、现有网站留存物理清理。BCA 静态与 GeBIZ 的产品级到期和撤回清理待接线 |

Windows AMD64，项目 Python 3.14.5。新增 `tests/test_sg_zero_cost_source_02.py` 与两份合成 CSV。16 项新增测试通过，127 项独立定向回归复测通过。测试运行时用 Python 审计钩子拒绝真实 socket 连接、解析和发送事件，以及临时范围外的 SQLite 连接，临时 D19 索引仅允许本次创建的 `seen.sqlite3`。两次成功运行均无拦截事件。首次回归 84 项通过、37 项失败、6 项错误，原因是本轮临时审计钩子误拒绝 Windows `file:` URI 和 D19 自建临时索引。修正测试拦截器后按同一测试范围独立复跑，生产代码和旧测试均无改动。

[离线兼容机器证据](evidence/sg_zero_cost_source_02/offline_compatibility_results.json)保存运行环境、轮次、测试列表、拒绝计数和合成样本摘要。[差距清单](evidence/sg_zero_cost_source_02/gap_register.json)、[重复开发审查](evidence/sg_zero_cost_source_02/no_duplicate_development_audit.json)和[风险记录](evidence/sg_zero_cost_source_02/risk_register.json)保留具体待办。

## 结论与待执行范围

1. 保留 ACRA、OSM、Overture、地图和企业匹配、官网解析、证据链与权限控制。BCA Datastore 的历史证据继续按原目的回读。
2. 将 BCA 静态四列和 GeBIZ 七列作为两个独立数据产品审阅。拿到准确的文件版本和书面权利依据后，才安排固定输入、可复现的产品级离线接线与过期、撤回、CRM/导出检查。
3. 真实文件、真实采集、原生新产品回执、实际生产设施与商业线索质量均为 NOT RUN。未取得对应权利、范围及准入前保持受限。合成记录和历史候选不提升正式线索状态。

正式目录使用 `tools/doc_archive/archive.py path SG-ZERO-COST-SOURCE-02 --module lead-collection` 核定。业务功能验收和状态沿用原证据；共享索引、交接及台账只追加追溯。任务专属验收、证据和合成测试独立纳入本地 Git 检查点，共享文件既有改动保留在工作区。
