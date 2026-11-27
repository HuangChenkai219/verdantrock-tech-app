# OSS-01.4 授权网页 HTML 离线解析复用验收

日期 2026-11-19（Asia/Shanghai）。**CONDITIONAL。** 离线适配实现、合成对照与既有补全回归通过。未找到带本项目企业页面授权、使用范围与来源登记的本地真实 HTML 样本，真实样本验收 **BLOCKED**，真实准确率 **NOT EVALUATED**。保留现有生产解析入口和 OSS-01.3 的历史 CONDITIONAL。目标是从调用方提供的授权字节中形成可解释待审观察，不启动网页采集。

## 1. 工作区与既有能力

按 AGENTS 和总基线核对架构基线及 ADR-0004/0005、OSS实施与复用规范、OSS-01.3、统一目录及 `ENRICH-EXTRACT`。起始为 main、HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`、暂存区为空，已有 tracked/untracked 状态、索引摘要及文件 SHA256 见[开始快照](../../oss/evidence/oss_01_4/before.json)。核对的历史工程文档、归档工具链 HTML 和桌面模板都不构成授权企业页面样本；未使用未登记的页面缓存，也未联网补齐。

原 `enrichment/extractor.py` 以 `HTMLParser` 取得标题、正文、语义链接、平面 JSON-LD 和联系方式线索。`contacts.py` 约束企业角色邮箱、同官网域名、角色标注的电话及语法检查。`service.py` 负责原官网准入、身份、行业规则和提议，`Proposal` 与 `EvidenceManager` 负责字段、来源 URL、权利及复核。旧代码能处理部分 `@graph` 和多个脚本，但未覆盖嵌套桥接节点、类型数组、OG、字节级证据与明确解码/部分解析状态；旧 HTTP 入口按 UTF-8 replacement 解码。原提议有来源 URL 等证据，本轮只比较解析层完整的摘要、位置、方法及版本组合。

## 2. 候选与版权记录

本机 Windows x64 CPython 3.14.5。环境中没有 Scrapy、Parsel、lxml、cssselect 或 html5lib，定向 pip wheel 缓存未找到可核验的 Parsel、Scrapy 或 lxml 轮子。Scrapy 2.20.0/BSD-3-Clause 是原专项的历史选型，本轮没有拟引入此版本。Parsel Selector 提供通用 CSS/XPath 入口，通常须连带 lxml、cssselect、w3lib 等依赖；它不会自动解决本项目的组织、字段许可或证据语义。固定版本、Windows轮子闭包和在线安全通告未在本轮核验，未引入框架，也无需评估 Crawlee 或浏览器。

实际使用已安装的 CPython `html.parser.HTMLParser`（复用现有 `_Parser` 语义链接及标签规则）、`json.loads`、`codecs` 和 `urllib.parse.urljoin`。实际发行标识 `v3.14.5:5607950`（本机构建短提交），上游为[CPython](https://github.com/python/cpython/tree/v3.14.5)。本机 stdlib 文件和发行许可原文的 SHA256 已核对。保留 Python 发行许可及其版权、历史 NOTICE。未复制或修改上游文件，无新增依赖或版本变更。已安装 `charset-normalizer 3.5.2` 未调用，避免靠猜测补编码。来源、许可原文位置、SPDX 与模块指纹见[组件记录](../../oss/evidence/oss_01_4/component.json)。安全验证覆盖本轮离线资源访问和限额，未进行联网 CVE 查询。

## 3. 交付与权限边界

新增 `enrichment/offline_html.py::parse_offline_html`，调用方交付页面 URL、原始字节、国家和可选页面标识、显式编码。重用 `Page`。复用原联系人提取函数，过滤个人角色和不合规邮箱，对 `contactPoint` 仅采用显式企业角色。格式/域名通过不代表号码归属或可达。适配器按 UTF-8 严格解码、UTF-16 BOM 或显式受支持编码，未知编码失败。格式不完整时可保留其他有效来源观察，异常、字段未知、冲突和未评估分别登记。

支持 Organization、LocalBusiness、Corporation、Schema.org 类型数组、明确嵌套节点、多脚本、Open Graph、常用 Meta、标题及可见正文。只保留同站点合法相对 URL。地址、法定名和简介均仅为刊载观察；不将地址赋给工厂，不因站点标题确认企业，不增加简介/法定名列。行业继续由原服务依据现有政策判断，适配器不从 Meta 猜定行业。字段依据通过观察返回原源 URL、可选页面标识、原始字节 SHA256、方法、HTML 位置或 JSON Pointer、规则和组件版本。`Observation.proposal_notes()` 可进入原 `Proposal.notes`，通过原 Proposal 验证，适配器本身无申请/落库入口。现有业务服务没有切到此入口，因此不会绕过原官网权利、复核和身份校验。

字节上限为 1 MiB，JSON-LD 限制 50,000 字符、20 个脚本、单树 200 个访问节点、12 层和整页 20 个组织。联系人可见文本有行数及长度上限，结果保留每字段最多五个不同值。外部 DTD、脚本、样式、iframe、`base` URL 和远程 `@context` 未被读取或请求。没有执行 JS、访问企业网站、使用 Worker 或改动数据库/API/前端。新增 `tests/test_oss_01_4_offline_html.py`、合成对照脚本与证据。生产解析器文件、旧补全、HTTP 权限与 EvidenceManager 均原样保留。覆盖目录关联既有 `ENRICH-EXTRACT`，各原授权、桌面接线及生产状态保持原值。

## 4. 对照、性能与安全实测

11 组合成页面，大小 0–1,048,601 字节。用相同字节分别经过旧入口和新入口。旧入口保留原来的 UTF-8 replacement 行为，新入口只根据明确传入的编码/BOM解码。字段标签测“是否提取预期观察”，不判真实性。

| 合成指标 | 原入口 | 新离线入口 |
|---|---:|---:|
| 命中预期字段值 | 13 / 19 | 19 / 19 |
| 漏提 / 额外输出 | 6 / 5 | 0 / 0 |
| 具备完整解析级证据的观察 | 0 | 20（含同值在不同位置的观察） |
| 明确拒绝 / 部分解析 | 无状态 | 2 / 3 |
| 全部11组，15次循环/轮，5轮中位耗时 | 160.23 ms | 49.01 ms |
| 全部11组，单批 Python tracemalloc 峰值 | 3,148,086 B | 8,542 B |
| 排除超限样本，15次循环/轮，5轮中位耗时 | 25.35 ms | 49.93 ms |
| 排除超限样本，单批 Python tracemalloc 峰值 | 3,901 B | 8,803 B |

全批优势主要由超限提前拒绝产生。限额内为明确证据和健壮性付出额外耗时和分配，未证明净维护收益足以替换原生产实现，也未测进程 RSS。逐样本、每轮耗时、内存及失败分类见[同输入对照](../../oss/evidence/oss_01_4/comparison.json)。

86 项定向测试及相关补全与覆盖回归 **PASS**。覆盖恶劣、不完整和空 HTML、损坏 JSON、重复键/重复值、多个节点、缺地址、非 UTF-8、超长输入、深嵌套、外部实体及联系人规则。测试拦截 DNS、socket、urllib 和 urllib3 HTTP、SQLite，新解析测试无意外调用，基准 DNS/socket/SQLite 尝试 0。既有存储回归只用隔离临时库。首轮红测、Windows pytest 超长参数 ID、旧 OSM CLI 的 Windows 沙箱临时路径 URI 问题按结果保留；用短参数 ID 与仓库局部隔离临时目录复测通过，未修改旧 CLI。详见[首轮记录](../../oss/evidence/oss_01_4/attempts.json)、[最终测试 XML](../../oss/evidence/oss_01_4/final-tests.xml)及[交付与保护核验](../../oss/evidence/oss_01_4/verification.json)。

## 5. 验收结论与后续

合成离线解析 **PASS**，项目专项 **CONDITIONAL**。真实网页验证、生产接线及实际采集均未运行。待有明确授权和字段许可的固定页面集后，先在同一数据上复测质量、证据和成本，再判断是否可逐步替换。缺少合适样本时保留原实现及离线入口。新增报告、证据及正式目录/覆盖映射，Git HEAD 和暂存保留，不提交。本轮结束，等待审阅。
