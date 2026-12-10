# LEAD-INTELLIGENCE-RESEARCH-02｜成熟开源企业情报与信息补全研究

- 日期 2026-12-11（北京时间），本地基线 `f3179af3cf98bdd205fdd9e06c28b68de936d607`。
- **PARTIAL。能力审计与定向研究完成。BA Contracts 对照 BLOCKED，三项指标均为 NOT RUN。** 本轮没有技术采用或全球业务质量验收。
- 下一阶段最小目标是把官网上的业务声称绑定到实际被描述的企业或设施，并按可定位原文交人工复核。保留原官网发现、权限、解析和准入。

## 现有路径和实际缺口

沿用[项目现行策略](LEAD-INTELLIGENCE-STRATEGY-01_ACCEPTANCE_REPORT.md)、[来源审计](SG-ZERO-COST-SOURCE-02_ACCEPTANCE_REPORT.md)、[全球来源分工](LEAD-SOURCE-STRATEGY-01_ACCEPTANCE_REPORT.md)及[零采购成本路线](LEAD-ZERO-COST-STRATEGY-01_ACCEPTANCE_REPORT.md)。既有工具及通用底座以 [OSS-01.1](../oss/OSS-01.1_ACCEPTANCE_REPORT.md)、[LEAD-ACCELERATION-01](LEAD-ACCELERATION-01_ACCEPTANCE_REPORT.md)、[P0-01](../oss/OSS-P0-01_ACCEPTANCE_REPORT.md)、[P0-02](../oss/OSS-P0-02_ACCEPTANCE_REPORT.md)、[P0-03](../oss/OSS-P0-03_ACCEPTANCE_REPORT.md)及[补测](../oss/OSS-P0-03-ZCF-01_ACCEPTANCE_REPORT.md)为准。PyArrow 保持默认，DuckDB 实验，Trafilatura 维持原生依赖安全阻塞。

| 字段或能力 | 当前实现 | 缺口及约束 |
| --- | --- | --- |
| 法定身份、集团和注册地址 | ACRA Filtered Download 与 UEN 核验、现有身份与去重。`EnterpriseDTO`、`Company`、`BusinessLocation` 分开承载主体与地点 | 登记行业及地址缺少现场生产语义。没有稳定身份锚点时人审，名称相似只供候选 |
| 网站和多页发现 | `enrichment/discovery.py` 复用已有 URL 或人工提供 URL。`EnrichmentService.run` 在授权前提下处理有界同域页面及原目录链接 | 缺官网的企业不能自动用现有 discovery 找到新域名。需来自有权的登记字段、行业来源或人工核实。新抓取引擎解决不了缺 URL 或缺权 |
| 主营业务、产品及经营活动 | `offline_html.py` 提取 metadata、可见文本、JSON-LD 组织及部分产品并保存定位。`service.py:_extract` 在精确字段范围内生成待审 Proposal | 公司描述可在批准的技术流程保留证据，现行正式官网字段白名单没有 `description`。采购、项目、技术规格及 Grade 开发阶段缺稳定的字段级提取和归属。BCA 和 GeBIZ 历史仅支持各自的合成范围 |
| 制造、经销、贸易、安装或承包角色 | `industry.assess_business` 使用显式产品、角色词和第一人称规则。页面级候选交复核 | 单一页面角色、整页工厂称述易把经销商页面引用的制造方声明算为站方。源站身份已核实也不能给被引用厂商授予同样归属 |
| 工厂、地址、设备及工艺 | 关系服务、EvidenceManager、FieldEvidence、原主档和地图分层已经存在。行业规则可提出第一方设施声称，工厂位置保持未知 | 缺少设备型号、工艺阶段、生产厂址及运营法人的原文关系提取。企业注册地、联络处、供货方设施和设备商引文分别审阅。供货、分销、母子公司关系分别核实 |
| 电话与邮箱 | `contacts.py` 规范号码及邮箱，结构化组织匹配、同域邮箱和已批准字段限制减少串归属，现有 `WebsiteEvidenceAccess` 校验当期权利 | 普通页面有多个主体时，接触字段能抽出也可能归属不明。格式与可达性不同；他方联系、地址和设备等待证据，保持 UNKNOWN |
| 证据、准入与复核 | `Observation` 保留 URL、页 ID、SHA256、解析方法与定位。经 `EvidenceManager`、`FieldReview` 及 `project_website_evidence` 才形成获准投影 | 需要比整页文本更细的跨实体证据定位。新候选只提交声称，不写企业事实、集团关联、评分、正式线索或 CRM |

当前代码及已验收证据分开解读。自有网站的 10 条历史字段指纹适用原技术范围，第三方逐网站审权。OSM／Overture 继续辅助发现，Google Places 保持原地图／ID用途。ACRA、RightsGrant、BusinessIngress、UsageLedger、Country Source Router、Provider、Worker、Scheduler、Single Owner、Windows DEV_LOCAL 及双评分保持现状。 [历史官网和真实来源边界](../oss/OSS-01.5.6-LIVE-R20_ACCEPTANCE_REPORT.md)

### 合成诊断与回归

调用原 `parse_offline_html` 和 `assess_business`。普通同页经销商与他方制造声明得到 `distributor`，工厂未知。把制造方声明写入第一人称引文时，页面角色变成 `manufacturer`、设施为 `published_claim`，地点仍未知、人工验证为假。另一同页双联系人夹具产生两条解析观察；这只说明提取到候选，正式投影仍需核对归属和权限。它们都使用虚构实体，独立于 BA 及原 36 样本。

首次回归 62 项中 60 项通过，两个用例被隔离围栏拦下。旧 CLI 用例尝试以只读 URI 连接默认正式 OSM 库，在打开前被拒。Windows TestClient 启动时使用本机回环 socketpair，同样被拒。保持网络与 SQLite 围栏，显式排除这两项后独立复跑，60 项通过、2 项未纳入复测、0 个越界拦截事件。 [本机合成检查和实际用例](evidence/lead_intelligence_research_02/existing_flow_checks.json)

## 定向开源候选

上游资料查阅于 2026-12-11。下表记录公开资料初筛，GLiNER-relex 的本机证据见后续续检。人时是对单一隔离试验或关键接线的工程估算，无已实现节省。

| 候选 | 缺口、可能收益及工程量 | 本机、许可、安全及回退 | 决定 |
| --- | --- | --- | --- |
| **GLiNER-relex**，GLiNER v0.2.30 与 `knowledgator/gliner-relex-large-v0.5` | 同一短段落的实体范围和有向关系。可尝试给制造方、经销方、产品、工厂与所在地提供原文跨度及关系候选，减少手写实体／关系模型和人工查找原句。隔离闭包及可复验接线预计 2–4 工程日。实际复核分钟数及净节省 UNKNOWN | 代码 Apache-2.0，模型卡独立声明 Apache-2.0。还需锁定确切权重、tokenizer、基座及依赖许可和摘要，查 advisories 及 Windows CPU wheels。Python 源码声明 ≥3.10，3.14.5 上 torch、sentencepiece、运行时未验证。模型需预放本机，推理可设计为无付费服务、无外网。关系置信度不是证据，限制长度、资源和输入。关闭隔离入口即可回退 | **唯一指定为 BA 对照 B，BLOCKED**。仅做证据候选，未经独立人工复核不决定归属。 [发行记录](https://github.com/urchade/GLiNER/releases/tag/v0.2.30) · [依赖与许可](https://github.com/urchade/GLiNER/blob/main/pyproject.toml) · [权重模型卡](https://huggingface.co/knowledgator/gliner-relex-large-v0.5) |
| **Docling 2.157.0** | 有权 PDF 产品目录及 HTML 结构转换，保留段落、表格，PDF 可提供页与定位元数据。可减少自研文档布局、表格与引用还原。获权限定格式试验预计 2–3 工程日。HTML 输出仍要验证到原文的定位，无法独立断定制造角色与运营法人 | MIT。上游声明支持 Python 3.14，精确闭包和本机资源未验。用本地流、限制 HTML/PDF 格式、关闭外部资源、OCR/远端模型和无关格式。若 PDF 模型必要，单独审核模型及来源。历史 HTML 安全修复达到 2.94.0，候选版本较新，但须按具体后端及依赖复核公告。保留现有 HTML，失败时停用附件实验 | **NO_ACTION（本案例）**。只有获权目录附件成为实测缺口时再选。 [发行](https://pypi.org/project/docling/2.157.0/) · [输入契约](https://docling-project.github.io/docling/reference/document_converter/) · [固定版本后端选项](https://github.com/docling-project/docling/blob/v2.157.0/docling/datamodel/backend_options.py) · [安全公告](https://github.com/advisories/GHSA-q29v-xc37-wh5m) |
| **OpenAleph 5.4.0** | 完整文档收件、搜索、实体视图与 FollowTheMoney，适合借鉴文档、提及、实体分层。需要自有获权输入，无法独立提供全球工厂角色和产品证据。部署和迁移净收益未知 | MIT，本机 Docker 可运行，官方开发栈含 PostgreSQL、Elasticsearch、Redis 及独立 ingest/analyze。无需采购托管服务；精确镜像许可／漏洞和 Windows 日常集成未验。自建索引及任务栈会增加重复权威和维护，当前只借鉴职责分层 | **NO_ACTION（部署）**。 [上游发行](https://github.com/openaleph/openaleph/releases) · [本地开发与许可证](https://darc.li/docs/openaleph/dev-admin-guide/104/) |
| **Crawl4AI 0.9.6** | 在原 OSS-01.1 基础上只补查安全更新。可编排动态、多页抽取，对单固定页主体和设施归属缺少直接证据。未见理由替换既有有界抓取和静态解析 | Apache 文本附署名条款。支持开源本机抽取，浏览器及依赖闭包需独立验证。0.9.6 有多项安全修复，固定包及浏览器风险未验；本轮无运行 | **NO_ACTION**。 [仓库许可](https://github.com/unclecode/crawl4ai/blob/main/LICENSE) · [发行变更](https://github.com/unclecode/crawl4ai/blob/main/CHANGELOG.md) |

其他已研究工具按原结论。通用模板、全量爬虫和新的数据库引擎无法确定真实运营主体。完整可复用工作流应由**现有有权发现与下载 → 现有正文与 JSON-LD → 局部实体／关系候选 → 现有证据与复核**组成。候选只带段落、主体和客体跨度，保留 URL、冻结摘要和定位。无法还原到原字节或实体不明确时保留 UNKNOWN。禁止模型自行找站、拉文件、查询法定登记、创建关联或提交 CRM。

GLiNER 本体有通用 Python wheel，torch 2.14.1 与 sentencepiece 0.2.3 均公布了 CPython 3.14 Windows x64 wheel。公开模型配置指向 DeBERTa V3 Large，基座模型卡声明 MIT。以下 Windows 续检记录后续取得的本机证据。 [GLiNER 制品](https://pypi.org/project/gliner/0.2.30/) · [torch 制品](https://pypi.org/project/torch/2.14.1/) · [sentencepiece 制品](https://pypi.org/project/sentencepiece/0.2.3/) · [模型配置](https://huggingface.co/knowledgator/gliner-relex-large-v0.5/blob/main/gliner_config.json) · [基座模型卡](https://huggingface.co/microsoft/deberta-v3-large)

### Windows 隔离续检

- **依赖和二进制兼容性 PASS（隔离预检）。** Windows x64 CPython 3.14.5 使用 `uv` 只解析 wheel，41 个固定依赖与 PyPI 制品摘要匹配。独立环境按哈希安装全部 41 项，`uv pip check --offline` 通过。OSV 对这 41 个版本未返回告警。39 个已装分发包留有许可证文件摘要；sentencepiece 与 tokenizers 补查上游版本许可证，嵌入式原生依赖的分发审查待做。 [sentencepiece 许可](https://github.com/google/sentencepiece/blob/v0.2.3/LICENSE) · [tokenizers 许可](https://github.com/huggingface/tokenizers/blob/v0.23.3/LICENSE)
- **离线导入、CPU 张量和固定配置分派 PASS。** 首次检查误在 GLiNER 工厂类上查推理方法。修正后，用经过 Git blob 摘要验证的公开配置，确认它分派到 `UniEncoderSpanRelexGLiNER`，并核对关系参数与 `local_files_only`。测试进程的网络、子进程及 SQLite 拦截计数均为零。PyTorch 导入提示 Python 3.14 的 TorchScript 限制，当前检查使用常规 CPU 运算。
- **首次环境续检时权重推理未执行。** 已锁定模型修订 `9c4171ae1e690fc29b87f33579e50bcd65faf2cc` 及 1.87 GB 权重的发布摘要。当时可用物理内存为 2.12 GiB，复核为 2.81 GiB，未开始下载。独立环境保留在忽略目录，正式环境未装 GLiNER、torch 或 transformers。 [候选依赖、测试及许可证机器证据](evidence/lead_intelligence_research_02/gliner_candidate_preflight.json)

### 固定权重合成续检

可用内存回升后，首次下载遇到未列入白名单的制品 CDN，补核官方 302 的主机和大小后复试。连续传输中途超时，确认 CDN 的 206 分段支持后恢复。56 段重组后的 1,871,094,680 字节与发布 SHA-256 一致。配套配置和 tokenizer 的摘要也已核对。正式目录只保留元数据和合成运行回执。

全精度试验因资源预检未到加载阶段。首次低内存 BF16 已严格加载固定权重，推理遇到 float 与 BF16 类型不匹配。使用 PyTorch CPU autocast 复测，固定权重严格加载及两条无关合成句子的离线推理 **PASS**。两条分别返回 6 和 3 条关系，所有输出实体和关系两端均可按字符位置回到输入。第一条将同一虚构厂址的长短名称生成两组关系，实际企业和设施归属仍需现有复核和去重。预测置信度不能单独确认事实。推理程序耗时为 23.479 秒及 16.745 秒，人工复核耗时仍未测试。

运行只读取校验后的 safetensors 和配套文件，固定 CPU、两线程、BF16 加 autocast，限制子进程、网络和 SQLite 访问。通过的复测没有触发拦截。精度等价性、真实产线归属及合格线索增量均未验证。 [固定权重验证与合成输出](evidence/lead_intelligence_research_02/gliner_weighted_smoke.json)

## BA Contracts 独立补测

**BLOCKED。** 在仓库、已知本地授权／诊断／夹具目录和对应 Obsidian 项目范围未找到适用的获权快照。负责人随后批准有条件的单页获取、必要附件和验收后最多 7 个自然日的隔离留存。站方 robots.txt 返回 HTTP 200，所查代理及路径没有禁止规则。公开条款和版权线索尚不能确认可复制目录至本机并用于所述离线分析，附件许可也未取得。负责人批准尚不足以关闭该站方权利条件。没有下载指定目录或附件正文，输入 SHA256、时间、格式及大小为空。BA 案例的 A、B 均未运行。 [robots.txt](https://bac.com.sg/robots.txt) · [输入清单及权利预检](evidence/lead_intelligence_research_02/bac_input_manifest.json)

| 指定指标 | A 现有流程 | B GLiNER-relex | 实际改善 |
| --- | --- | --- | --- |
| 新增可信字段及原文出处 | NOT RUN | NOT RUN | 未测 |
| 企业角色及工厂所在地错误 | NOT RUN | NOT RUN | 错误数未知 |
| 人工复核耗时 | NOT RUN | NOT RUN | 未发生人工计时 |

验收裁决采用任务给定参考。BA Contracts Pte Ltd 是新加坡经销商，Sunway Spun Pile 是目录制造方，Batang Kali 工厂在马来西亚 Selangor，样本业务为 PHC 管桩。BA 的新加坡联系方式属于 BA；供货关系不得写为集团关系。Grade 100 的开发状态不得写成投产。上述内容是参考标签，前提为冻结来源支持并经独立核对；独立来源只用于盲审核验。输入只出现 Batang Kali 时，国家保留 UNKNOWN。原有 36 样本、样本编号、分母和结果未参与本轮。 [指定输入](https://bac.com.sg/spun-pile-catalogues/) · [参考厂商](https://sunwayspunpile.com.my/) · [参考联系页](https://sunwayspunpile.com.my/contact/) · [字段证据占位](evidence/lead_intelligence_research_02/bac_field_evidence.json) · [实际指标状态](evidence/lead_intelligence_research_02/bac_comparison_results.json) · [人工计时记录](evidence/lead_intelligence_research_02/bac_manual_review_timing.json)

解除条件为取得带适用权利凭证的单页快照，或取得站方／权利人可核实的条款或书面授权，允许已批准的一次获取、本机留存和离线分析。附件各自核查许可，原文按条款及验收后最多 7 个自然日中较短的期限清理。获权后先冻结字节与摘要、运行并封存 A，再用审核过的唯一 B 读取同一字节。双方以同一规则将字段和主体绑定到可复核原文。实际操作人员在等价条件下计时，排除处理等待。若 B 无可信净新增和实测复核改善，沿用原流程。任一关键归属错误均阻止以本案例采用 B。

## 后续裁决及治理

- **REUSE**：继续使用原合法来源、官网权限、现有解析、联系校验、身份、去重、关系及复核。缺少官网或独立生产证据优先补合法来源。
- **EXTEND_MINIMALLY**：优先验证同页多主体的字段引用及待审归属，明确厂址、运营法人、对外联系及设备四种证据各自的主体。未来只接现有 Enrichment Evidence 和关系复核。
- **ADOPT_OSS**：暂无已具业务采用证据的工具。GLiNER-relex 是唯一对照候选，Docling 为将来附件条件候选。
- **BLOCKED**：BA 站方权利和固定输入。候选已经通过固定权重合成推理，真实对照及人工工时仍待执行。没有生产配置、依赖或业务代码改动，正式线索和 CRM 写入均未执行。
- **NO_ACTION**：不新增情报平台、爬虫、通用解析器、预算和主档，不改 PyArrow 默认。

Goal 使用及验收规则已追加到[仓库 AGENTS.md](../../../AGENTS.md#goal-模式的使用与验收)和 Obsidian 现有《项目开发与数据质量规则》，双向入口已写入并核对，原笔记内容按字节保留。首次 Python 写入受 iCloud 文件层拒绝，以 Windows 原生追加命令完成并读回。登记使用原 `ENRICH-DISCOVER`、`ENRICH-PERMIT`、`ENRICH-EXTRACT`、`ENRICH-FIELD-REVIEW`、`LEAD-EVIDENCE`、`LEAD-FUSION`、`SOURCE-COMPARE` 和 `QUALITY-PROFILE`，只加研究追溯。 [功能及归档核验](../../coverage/check-result.json)
