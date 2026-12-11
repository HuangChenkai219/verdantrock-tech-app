# LEAD-ENTITY-ATTRIBUTION-01 企业声明归属与证据定位验收

日期 2026-12-11（北京时间）。Windows 项目工作区，`main`，开始时 HEAD 为 `63cae6001bc729dcdd0384df847e565371cb103a`。

**结论 · 离线实现与合成验收 PASS。** 现有网页补全服务先识别当前声明的主体，再把可用事实交给原证据、许可和字段复核流程。旧链路在同一批合成输入上出现的制造商角色和第三方电话串归属均已纠正。最终 106 项定向测试通过，1 项连接默认本机 OSM 库的 CLI 用例排除。真实企业质量、Windows 原生运行及正式数据写入均为 NOT RUN。

## 一、现状、范围与技术决定

已核对项目总基线、架构和数据治理、确立权威的 ADR、现有功能台账及相关验收。已确认上阶段的合成审计、历史 36 个盲测样本和 BA Contracts 权限结论分别适用原范围。继续执行既有 [项目规则](../../../AGENTS.md)、[架构基线](../../architecture/ARCHITECTURE_BASELINE.md)、[接口契约](../../architecture/CONTRACTS.md)、[数据治理](../../architecture/DATA_GOVERNANCE.md)及 [上阶段验收](LEAD-INTELLIGENCE-RESEARCH-02_ACCEPTANCE_REPORT.md)。

原路径由 `EnrichmentService` 调用现有网页提取器和 `parse_offline_html`，经过来源权利、`EvidenceManager` 和字段候选流程；旧角色、电话及产品有整页投影或游离 JSON-LD 节点归属。身份匹配、别名证据、地点核验、设施去重和正式准入另有各自的门禁。先固定合成夹具和验收口径，再在原解析器保留定位信息，在现有服务投影前验证主体。留存与审批继续由现有系统执行。

| 环节 | 实际实施 |
| --- | --- |
| 原解析器 | 沿用 HTML 解析、解码和原始证据，提供已限定数量的语义块、引文归属上下文、表格行、结构化产品节点和来源定位。 |
| 字段主体 | 根据明确主语、语境、同一结构化节点或同一表格行识别制造、经销、供应、运营、持有设施及设备使用。合并单元格和未解析引用不串行归属。 |
| 公司、产品及设施 | 公司与发布主体的关系保持分开。联系地址、注册地址、生产地址和地理信息分别处理；注册或办公地址不提供生产场所证明。分离设备供应与实际使用。 |
| 复核与去重 | 第三方观察在本轮只作临时分析。冲突、缺少主语、互有矛盾的国家提示及未核实别名不提交为公司事实。保留 UNKNOWN 和既有复核入口，未建立新队列或自动创建企业、场所及关系。 |
| 证据 | 复用来源 URL、稳定页面 ID、内容 SHA256，保留段落、引文、表格行或 JSON-LD 路径，可明确时记录 HTML 行列。归属产生的既有候选证据采用规则版本 `website-attribution.v1`。 |

## 二、前后对照及回归

输入全为独立合成网页。服务级调用注入固定 HTTP 响应，使用位于任务临时目录的隔离 SQLite；执行护栏拒绝外部连接、非本地 DNS 及临时目录以外的 SQLite 连接。具体命令、用例名、运行次数、结果及输入摘要见 [机器证据](evidence/lead_entity_attribution_01/verification.json)，夹具见 [test_enrichment_attribution.py](../../../tests/test_enrichment_attribution.py)。

| 用例组 | 结果与边界 |
| --- | --- |
| 同页经销与制造商引文 | 旧流程 FAIL。原始合成预期为发布企业是经销方，实际给它制造商角色。修复后经销角色及产品附有本段证据，制造商引文保留在对应主体。 |
| 联系方式、结构化公司与跨块链接 | 旧流程 FAIL。原始合成输入的第三方电话号码进入发布企业。修复后按主体分离电话、邮件、第三方 JSON-LD、同域联系链接；同行证据保留。 |
| 第一人称引文与行内引文 | PASS。明确引述主体时保留其产品、制造、运营及场所观察。没有可靠说话人时保持 UNKNOWN。 |
| 地址、地理和设备 | PASS。分离注册、联系和生产地址，运营与地理观察归属于明确工厂。设备供应商不会继承设备使用者的生产身份。 |
| 多个产品、表格及 JSON-LD | PASS。逐行或逐节点归属，合并表格单元格及无主体结构化引用不输出归属。同名且明确异国的主体信息不提交为本企业字段。 |
| 冲突、别名和重复设施 | PASS。矛盾声明留待厘清，候选别名保留不同实体的可能性，同类观察不触发自动合并。 |
| 普通发布企业与原流程 | PASS。合成单主体页面仍可提交原流程允许的字段；无额外人工队列。现有 HTML、身份匹配、网站、融合、关系和证据相关回归通过。实际人工核验工时 NOT RUN。 |

最早测试先暴露测试入口及合成 `SourceRecord.location_id` 缺失问题，修正夹具后在原实现上独立确认 **2 项业务失败**。接入后一次中间复验为 4 通过、2 失败，进一步分别核对证据路径和 UNKNOWN 断言。最终回归 **106 通过、1 排除**，含 10 项新增用例；排除的 `test_enrichment_cli_list_and_status_use_existing_config` 默认会连接本机 OSM 正式库。最终护栏无被拒尝试。

## 三、数据保护、交接及版本

- 三份正式 SQLite、`pyproject.toml` 和上一任务 BA 对照结论的文件大小及 SHA256 在前后核验中一致。原有 36 个历史盲测样本和统计无修改；本轮不重新评判。
- 未新增依赖、Provider、来源权限或迁移。API、队列、Worker、Scheduler、账本、评分、PyArrow/DuckDB 和 Trafilatura 的采用边界沿用原记录。Windows DEV_LOCAL、真实宿主运行及原生端到端 NOT RUN。无真实请求、正式业务写入或 CRM 转换。
- 实际源码文件为 `enrichment/attribution.py`、`enrichment/offline_html.py`、`enrichment/resolver.py` 和 `enrichment/service.py`，另新增一个合成测试文件、本报告及机器证据。交接、验收 catalog、INDEX 和功能登记、派生矩阵已同步；前序共有文档修改保留在工作树。任务的独立本地提交仅含上述 7 个交付文件，未推送。由本报告所在提交和机器证据追溯。
- 需求关联既有 `ENRICH-EXTRACT`、`ENRICH-FIELD-REVIEW`、`LEAD-EVIDENCE` 和 `LEAD-FUSION`。覆盖检查用于核对映射及派生资料，无正式状态晋级。 [交接](../../HANDOVER.md) · [验收索引](../INDEX.md)
- 在原有 Obsidian 规则和运行交接追加主体归属约束和本轮检查点，保留历史决策。 [项目开发与数据质量规则](obsidian://open?vault=%E4%B8%AA%E4%BA%BA%E7%9F%A5%E8%AF%86%E5%BA%93&file=%E8%BD%AF%E4%BB%B6%E9%A1%B9%E7%9B%AE%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%2F00-%E9%A1%B9%E7%9B%AE%E7%AE%A1%E7%90%86%2F%E9%A1%B9%E7%9B%AE%E5%BC%80%E5%8F%91%E4%B8%8E%E6%95%B0%E6%8D%AE%E8%B4%A8%E9%87%8F%E8%A7%84%E5%88%99) · [当前开发交接与运行检查点](obsidian://open?vault=%E4%B8%AA%E4%BA%BA%E7%9F%A5%E8%AF%86%E5%BA%93&file=%E8%BD%AF%E4%BB%B6%E9%A1%B9%E7%9B%AE%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%2F05-%E7%89%88%E6%9C%AC%E4%B8%8E%E9%83%A8%E7%BD%B2%2F%E5%BD%93%E5%89%8D%E5%BC%80%E5%8F%91%E4%BA%A4%E6%8E%A5%E4%B8%8E%E8%BF%90%E8%A1%8C%E6%A3%80%E6%9F%A5%E7%82%B9)

## 四、适用边界

本轮覆盖合成 HTML 中可定位的段落、引文、有限的生产与角色表达、可解析表格和 JSON-LD 关系。无证据的角色、采购意向、未能确认的名称对应及复杂结构保持 UNKNOWN 或留待复核。任意自然语言关系、PDF/OCR、真实覆盖及人工负担 NOT RUN；BA Contracts 固定资料仍受使用权限条件阻塞，沿用其独立结论。现有证据支持保留这条归属门禁及原复核流程。
