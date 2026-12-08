# OSS-P0-01｜Trafilatura 与 DuckDB 本机隔离对照验收

**PARTIAL。** 两个目标候选版本的离线包在已盘点目录中未找到。Trafilatura 评估取得当前解析基线。DuckDB 使用本机已有 1.5.6 做补充对照，2.0.1 保持 BLOCKED。验证限 Windows、合成样本和测试脚本。

## 1. 范围与起点

评估日期 2026-12-08（北京时间）。分支为 `main`，起始 HEAD 为 `4604c45b82fb800ba9c04229a2041204da3b0ae1`，就是前序 OSS 规范提交，相对本地 `origin/main` 跟踪引用领先 3 个提交。开始时暂存及已跟踪工作树无改动，原有未跟踪历史文件和访问受限的旧测试目录保留。

以现行 AGENTS、交接、功能总台账和唯一登记 `features.json` 为准。已核对架构基线、系统架构、契约、数据治理、归档 AUDIT/VALIDATION、OSS 复用规范及两份原评估。影响追溯涉及 `ENRICH-EXTRACT`、`QUALITY-DEDUPE`、`SOURCE-OVERTURE`；本轮没有提升这些功能的正式验收状态。 [开源复用规范](OSS_OPEN_SOURCE_REUSE_POLICY.md) · [选型裁决](../lead-collection/LEAD-ACCELERATION-01_ACCEPTANCE_REPORT.md) · [历史 DuckDB/PyArrow 基线](OSS-01.2_ACCEPTANCE_REPORT.md)

新建两个独立虚拟环境。测试进程不启动 API、Worker 或 Scheduler，不改现有依赖、运行配置、授权、账本、数据库或 API。受控范围不包含联网下载包、访问企业网站或供应商数据 API。公网只读取开源项目及发行元数据，未发送项目数据。

## 2. 现有调用关系与职责

### HTML 解析与证据

```mermaid
flowchart LR
  A[现有 Worker 和获权 HTTP] --> B[请求预算及响应指纹]
  B --> C[EnrichmentService 单页及受限链接]
  C --> D[parse_page 语义 DOM]
  C --> E[parse_offline_html 原始字节]
  D --> F[标题 可见文本 链接 组织字段]
  E --> G[严格编码 边界 拒绝 证据定位]
  F --> H[现有企业联系人及业务判断]
  G --> H
  H --> I[EvidenceManager 复核和获权去向]
```

- `enrichment/extractor.py::parse_page` 使用标准库 HTMLParser。其可见文本可作为正文候选，标题、同域发现链接、企业语义锚点和 JSON-LD 是其他下游职责。
- `enrichment/service.py` 的旧路径对获权页面使用 `parse_page`，原始已接收文档路径通过 `parse_offline_html` 严格解码。离线解析复用语义 DOM，额外校验大小、编码、结构限制、HTML/JSON-LD 位置，证据携带原 URL、页面 ID 与原字节摘要。
- `enrichment/contacts.py` 单独控制通用邮箱、公司域名和有业务语义的电话。候选正文裁剪不能取代用于既有联系人识别的页面输入。对动态页保留静态采集局限。 `enrichment/evidence.py` 核验来源权限并处理冲突、提案与审核。真实新加坡链由 `worker/sg_website.py` 先预留唯一 UsageLedger，锁定执行/许可修订，记录发送围栏、响应指纹、拒绝和 UNKNOWN。
- 候选仅拟承担正文和去噪。标题、DOM 联系人、结构化数据、响应指纹、拒绝、证据链接及权利继续走原链，当前以上代码未改。 [现有正文/DOM](../../../src/verdantrock_leads/enrichment/extractor.py) · [离线字节与证据](../../../src/verdantrock_leads/enrichment/offline_html.py) · [网站 Worker](../../../src/verdantrock_leads/worker/sg_website.py)

### 本地批处理、身份与批次

```mermaid
flowchart LR
  A[获权地区文件及签名清单] --> B[Locator 验证摘要和边界]
  B --> C[PyArrow 行组和字段投影]
  D[官方 CSV 精确接收] --> E[标准库 CSV 投影与拒绝]
  C --> F[既有来源 DTO 与批次回执]
  E --> F
  F --> G[候选权利和身份匹配]
```

- `providers.py::OvertureAdapter.iter_places` 已经使用 PyArrow Dataset 投影和 bbox 表达式筛选；`lead_collection/sg_overture.py` 使用 Arrow/Parquet 验证 schema、分段、页过滤和解码预算，再记录接收统计、版本和指纹。
- `multi_source/overture_controlled/local_locator.py::select_local_records` 在**已受信字节与清单**上复核地域、大小、SHA256、行数、待解码量及边界，按行组返回。其引用的 `parquet.py` 与 Range Worker 继续处理请求、页脚、字段权和证据。
- CSV 生产接口 `lead_collection/acra_csv.py::inspect_csv` 和 `b2b_sources/acra/wide_projection.py::scan_wide_projection` 采用现有 CSV 输入与业务确认链，保留 schema、内容筛查、行摘要、异常拒绝和批次版本。UEN 不能用数值类型推断。
- 实际身份候选由 `lead_collection/cross_source.py`、`relationships.py` 和旧 `dedupe.py` 等处理辖区、登记键、名称、地址、冲突及人工关系。本轮 100,000 行试验增加独立的 Arrow 和 DuckDB 批量 JOIN/精确去重样例，两者按相同合成查询规则。它不承担旧生产身份判断，不改变证据合并或批次提交规则。 [Locator](../../../src/verdantrock_leads/multi_source/overture_controlled/local_locator.py) · [ACRA CSV](../../../src/verdantrock_leads/lead_collection/acra_csv.py) · [跨源身份](../../../src/verdantrock_leads/lead_collection/cross_source.py)

## 3. 环境、确定版本与许可证

实际运行设备为 Windows 11（10.0.26300），AMD64，8 个逻辑 CPU，CPython 3.14.5 MSVC 1944。旧 HTML/Locator 基线直接读取既有项目 Python；SQL 和 Arrow 的批量及 bbox 比较使用同一新建临时 DuckDB 环境、同一 Python 版本和同一 Arrow 23.0.1。另建 Trafilatura 空 venv。没有从线上下载任何包。

| 包或候选 | wheel 来源与兼容证据 | 状态 |
| --- | --- | --- |
| Trafilatura 2.4.0 | 官方 PyPI 的 `trafilatura-2.4.0-py3-none-any.whl` 声明 SHA256 `49dec72fb60d8bc0bb393a8b447706b511593fe88cfb1fd10d47e35ea2e2bf77`。发布 tag `v2.4.0`（短提交 `195a969`），上游 Apache-2.0。PyPI 数据中无该 wheel 的发布证明。 | **BLOCKED**。未找到本地 wheel，未装入空 venv。源码授权文本和包兼容标签不足以确认可运行、实际文件许可或完整依赖。 [tag](https://github.com/adbar/trafilatura/releases/tag/v2.4.0) · [发行包](https://pypi.org/project/trafilatura/2.4.0/#trafilatura-2.4.0-py3-none-any.whl) |
| DuckDB 2.0.1 | 官方 PyPI 的 `duckdb-2.0.1-cp312-abi3-win_amd64.whl` 声明 SHA256 `67a7dab509897ec1f1d46283783edb8fdc005f02fde6e263fb77a8a3bf7f1b85`。稳定 ABI 标签可列为 CPython 3.14 常规构建候选。核心 MIT。 | **BLOCKED**。本地无对应 wheel，实际安装、许可、扩展行为和性能都未测。 [发行包](https://pypi.org/project/duckdb/2.0.1/#duckdb-2.0.1-cp312-abi3-win_amd64.whl) · [官方发行](https://github.com/duckdb/duckdb/releases/tag/v2.0.1) |
| DuckDB 1.5.6 | `duckdb-1.5.6-cp314-cp314-win_amd64.whl` 来自 OSS-01.2-R2 本机 wheelhouse，实测 SHA256 `ebcbd09cd8578ab1093393e9b16289cda0e8f1791ac595bf00eb5bad75c3cf00`，对应历史清单及官方发行摘要。 | **PASS（隔离替代版本）**。新 venv 成功导入，基础包无必需 Python 依赖，未装 `all` extras。 [发行包](https://pypi.org/project/duckdb/1.5.6/#duckdb-1.5.6-cp314-cp314-win_amd64.whl) |
| PyArrow 23.0.1 | `pyarrow-23.0.1-cp314-cp314-win_amd64.whl` 同一 wheelhouse，实测 SHA256 `3a4c85ef66c134161987c17b147d6bffdca4566f9a4c1d81a0a01cdf08414ea5`，与已有项目版本和历史清单匹配。 | **PASS（现有版本隔离复用）**。基础包无必需 Python 依赖。 [历史 wheel 清单](../../oss/evidence/oss_01_2_r2/wheel-hashes.json) |

已核对本机项目历史 wheelhouse、UV/已知 pip 缓存、历史测试目录和 Downloads 顶层。缓存还含 DuckDB 1.5.3，未选它。隔离环境使用 Python 自带安装器，两个实际 wheel 以 `--no-index --no-deps --no-cache-dir --only-binary` 从本机安装，`pip check` 通过。安装后的 RECORD 验证 DuckDB 56 项、Arrow 757 项，无摘要不一致。DuckDB 核心 MIT，主版权为 Stichting DuckDB Foundation；wheel 内 `experimental/spark` 附有 Apache-2.0 LICENSE，未执行该模块。Arrow wheel 含 Apache-2.0 LICENSE 和适用 NOTICE，以及随包记录的第三方声明。精确路径、摘要及可核原文标识见机器证据。

Trafilatura 固定 tag 的直接要求包括 `certifi`、`charset_normalizer>=3.5.3`、`courlan>=1.5.0`、`htmldate>=1.11.0`、`lxml>=6.1.3`、`urllib3>=2.8.0,<3`。这是发布源码声明。传递版本、Windows CPython 3.14 轮子、lxml 原生链、版权/NOTICE、依赖安全与安装来源未形成实物闭包。 [固定 tag 元数据](https://github.com/adbar/trafilatura/blob/v2.4.0/pyproject.toml)

安全评估限公开公告、原始安装元数据、RECORD、原授权的历史安全记录及本轮运行设置。DuckDB 2.0.1 公告含与外部访问及 Python 3.14 有关的修复，不能将 1.5.6 的本机成功外推。PyArrow 23.0.1 仍有历史 R2 收录的加密 Parquet 文件控制 KMS URL 风险，本轮只用已核验未加密合成文件，未执行相关读写路径。未重跑外部漏洞扫描，完整原生传递闭包和部署批准均待审。 [DuckDB 2.0.1 公告](https://duckdb.org/2026/11/20/announcing-duckdb-201) · [R2 安全报告](OSS-01.2-R2_SECURITY_SUPPLY_CHAIN_REPORT.md)

## 4. 输入、指标与执行隔离

| 输入 | 来源与范围 |
| --- | --- |
| 9 个 HTML 页面、5 个异常输入 | `tests/oss_p0/fixtures.py` 装载人工构造 HTML 与正文真值。覆盖普通企业、长导航、产品、表格、双语、破损、短文、重复和静态动态占位。URL 使用保留的 `.invalid`；原 HTML 按规范固定文本散列。没有找到能确证当前用途与保存范围、且有固定正文真值的本地第三方 HTML，因此真实正文质量为 NOT RUN。 |
| 100,000 条观察 | SQL/Arrow 共用一份 CSV 和由同一显式 Arrow schema 写出的语义等价 Parquet，各与相应目录表 JOIN。用 20,000 个合成企业，每组五条观察并包含同 ID 的重复拷贝。投影测试保留版本、时间、电话、同名、同登记串不同辖区、缺失标识、`NULL`／空字符串／`UNKNOWN`、前导零和稳定标识。 |
| 历史 8,000 行地理样本 | OSS-01.2 原合成 Parquet 753,553 字节，验证 SHA256 `6fa66f1f9be1e19ba7192871b6b3a5c59a01575e3729cfdc050e36718458de79` 后复制到新试验目录。复用其 bbox `[103.7, 1.2, 103.9, 1.5]` 和 `id/names/bbox` 原投影。这里仅检验 bbox，不触发 Spatial、WKB 或 CRS。 |

HTML 质量采用预先人工标注的正文 token 多重集，英文数字按 token、汉字按字符，明确重复段落只计一次。Precision = 匹配数/输出 token，Recall = 匹配数/真值 token。F1 使用两者调和等效公式。这不是厂商质量或实站准确率。标题、证据位置、业务联系人及 JSON-LD 独立断言。脚本内作者明确了“静态 HTML”的可见范围；动态渲染未执行。

每个运行路径测三次新进程各一轮，以及同一进程预热一次后三轮。冷为新 Python 进程，OS 文件缓存未清。每轮记录墙钟与进程 CPU 秒、Windows 进程峰值工作集、逻辑 I/O 读写字节。初始化与进程启动至退出单列。热进程的 RSS 为进程生命周期截至该轮的峰值；逻辑 I/O 含缓存及系统计量，物理磁盘吞吐未测。单线程 Arrow/DuckDB，DuckDB 引擎上限 128 MB、临时溢写上限 0、每子进程 100 秒超时；峰值 RSS 为测量指标，无硬 RSS 配额。

DuckDB 内存连接只执行固定查询，锁定本机精确文件允许列表，关闭外部访问、自动扩展安装/加载和未签名扩展。本机未列入许可的合成文件实测被拒。扩展目录使用新建空目录，检查初始无 Spatial、HTTPFS、Azure、AWS，之后无任何扩展调用。Python 审计记录拒绝套接字、SQLite、子进程启动与 shell open；urllib3 的 IPv6 本机能力探测在构造套接字前被阻断，Windows `gethostname` 只查本机。未运行原生网络抓包，依配置与调用范围说明无真实来源发送。

## 5. Trafilatura 对照结果

**现有基线 PASS；Trafilatura 对照 BLOCKED。** 9 个页面同时跑现有 `parse_page` 和 `parse_offline_html`，9 个标题命中。普通企业页的公司邮箱、公司总机、组织 JSON-LD 和同域证据链接均通过原职责断言；已产生的离线证据包含原 URL、页面 ID、字节 SHA256 和 locator。5 个异常输入按现有规则返回空页、拒绝或部分解析，稳定原因分别为 `empty_html`、`decode_failed`、`encoding_not_supported`、`html_too_large`、`jsonld_invalid`。这些证据只支持原实现。

| 合成页面 | 原 `parse_page` F1 | 原 `parse_offline_html` Precision / Recall / F1 |
| --- | ---: | ---: |
| 普通企业 | 0.881 | 0.787 / 1.000 / 0.881 |
| 较长正文与大量导航 | 0.570 | 0.398 / 1.000 / 0.570 |
| 产品介绍 | 0.912 | 0.838 / 1.000 / 0.912 |
| 含表格 | 0.950 | 0.905 / 1.000 / 0.950 |
| 中英文 | 0.901 | 0.820 / 1.000 / 0.901 |
| HTML 不规范 | 0.950 | 0.905 / 1.000 / 0.950 |
| 正文较少 | 0.727 | 0.571 / 1.000 / 0.727 |
| 重复/低质量 | 0.400 | 0.250 / 1.000 / 0.400 |
| 动态页面的静态部分 | 0.636 | 0.778 / 1.000 / 0.875 |

按场景宏平均，现有 `parse_page` 的 Precision / Recall / F1 为 0.660 / 1.000 / 0.770，`parse_offline_html` 为 0.695 / 1.000 / 0.796。基线在本组合成内容中没有漏标注正文。较弱的导航和重复用例指向降噪潜力，短页丢失、完备表格、标题、证据或联系方式回归仍须靠候选实测判断。Trafilatura 2.4.0 无执行时间、内存、准确率或兼容性结果。下游仍由原证据链处理，脚本中的未来候选入口只接受本地 HTML 字符串。

## 6. DuckDB 对照结果

**1.5.6 的合成对照 PASS；目标 2.0.1 BLOCKED。** 同一规则下，4 路组合（Arrow/Python 与 DuckDB，各跑 CSV、Parquet）逐字段规范化后具有同一 SHA256 `4fbda9437be29434207291d30430060a238e9cf37e0eb47b4f7b6b306cfcc05a`。独立计数核对 100,000 扫描输入、53,336 条满足条件、13,334 条唯一保留行、11,408 条成功目录 JOIN，以及 13,334 条同观察 ID 副本。

原始标识按字符串保留，SQL 显式转换整数和无时区 UTC 时间，传递来源版本与源记录 ID。相同登记号字符串在不同国家/登记机构范围分开，全同名但不同登记标识的企业分开。无登记号的记录保持各自稳定 ID。测试对前导零、电话、时间、数值列、同时间的稳定择胜、`NULL`、空字符串、`UNKNOWN` 有独立断言。合成样本只验证固定规则的关系结果，不证明对真实企业的身份归并精度。

8,000 行历史文件上，真实函数 Locator、Arrow Dataset 和 DuckDB 的三个投影、排序和 250 条结果一致，摘要为 `55956749f854d7b2b499accc2c8db1880c17b89fe0059e3eb837b2bfee3984c1`。这里仅对照 bbox/投影输出，Locator 仍包含受信清单与前置校验。

### 本机资源实测

墙钟和 CPU 是 3 次冷/3 次热的中位数。峰值 RSS 为六轮记录最大值，冷启动为新进程启动至退出中位数。I/O 为热轮进程逻辑读写中位数。

| 工作负载 | 冷/热墙钟 s | 冷/热 CPU s | 峰值 RSS MiB | 冷进程 s | 热逻辑读/写 MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 现有 HTML 双基线与异常用例 | 0.019 / 0.010 | 0.016 / 0.000 | 41.69 | 0.847 | 0.00 / 0.00 |
| Arrow/Python CSV 批量 | 1.408 / 1.671 | 1.391 / 1.531 | 173.57 | 1.832 | 14.69 / 0.00 |
| DuckDB 1.5.6 CSV 批量 | 0.860 / 0.788 | 0.859 / 0.781 | 109.08 | 1.328 | 28.54 / 0.00 |
| Arrow/Python Parquet 批量 | 1.420 / 1.429 | 1.516 / 1.453 | 208.60 | 1.829 | 1.90 / 0.00 |
| DuckDB 1.5.6 Parquet 批量 | 0.438 / 0.435 | 0.438 / 0.438 | 96.28 | 0.913 | 2.09 / 0.00 |
| Locator bbox | 0.493 / 0.511 | 0.500 / 0.500 | 105.13 | 2.327 | 0.72 / 0.00 |
| Arrow Dataset bbox | 0.183 / 0.171 | 0.234 / 0.234 | 58.31 | 0.684 | 1.19 / 0.00 |
| DuckDB 1.5.6 bbox | 0.145 / 0.136 | 0.156 / 0.141 | 65.21 | 0.645 | 0.08 / 0.00 |

HTML 热轮极短，CPU 计数中位数受 Windows 计时粒度影响。100,000 行 Parquet 的 DuckDB 热轮用时较当前试验的 Arrow/Python 实现约低 70%，峰值工作集约低 54%。CSV 时间也减少，固定 SQL 为生成批次计数再次扫描观察表，热轮逻辑读量约为 Arrow/Python 两倍。Arrow/Python 的字典 JOIN 是本次对照代码；此结果不能用来推断优化后的 Arrow 原生 JOIN 性能或现有正式工作流提速。bbox 路径 Arrow 峰值 RSS 更低，DuckDB 时间差较小。Locator 还承担候选 SQL 未覆盖的接收校验，历史 OSS-01.2 使用 Python 3.12 的 DuckDB 1.5.3，不能用两轮计时直接算版本收益。

原始 48 个计时记录、每次输入/输出摘要、启动与依赖初始化、CPU/逻辑 I/O 和各路径中位数见机器证据。 [逐轮基准结果](evidence/oss_p0_01/OSS-P0-01_BENCHMARK_RESULTS.json)

## 7. 安全、回退与验收矩阵

| 检查 | 结果及证据 |
| --- | --- |
| 官方包及本机安装 | DuckDB 1.5.6、PyArrow 23.0.1 **PASS**，Trafilatura 2.4.0 和 DuckDB 2.0.1 **BLOCKED**；精确已安装包的来源与哈希独立记录。 |
| 文件筛选、JOIN、去重和 bbox | **PASS（合成范围）**。固定列、类型、边界、稳定键及统计一致，原 Locator 独立执行；实际业务质量、WKB/CRS 与不可信文件 **NOT RUN**。 |
| 旧 HTML 标题、原始摘要、证据、联系人及拒绝 | **PASS（合成原路径）**；候选正文改善、候选集成保留证据及线上页面 **BLOCKED / NOT RUN**。 |
| 权限架构与业务兼容 | **PASS（保护和定向回归范围）**。合成基准直接使用本地解析函数/内存 SQL，不进入授权入库或真实数据 API。单 Owner、身份 RBAC、Provider/Router、Worker/Scheduler、发送围栏、唯一 `provider_usage`/UsageLedger、预算并发锁、UNKNOWN 原键、BusinessIngress 和审计源未被改动。没有新发真实来源或扣费。真实身份、完整审计及共享账本实机演练 **NOT RUN**。 |
| 现有路径回归 | **PASS**。带 Python 出站守卫运行现有离线 HTML、实体匹配和新加坡 Overture 三组，56 项通过。场所范围、来源、回执与未知结果的相关回归使用隔离数据。 |
| 隔离撤除及原历史 | **PASS（核对文件范围）**。撤除两个临时环境后重跑原 HTML，结果一致。三份仓库本机 SQLite 文件、原配置/依赖清单及 R21 已归档证据的摘要前后相同，R21 归档 JSON 可正常解析。运行中的原交易、当前宿主数据库及实时回执未重开，现场读回 **NOT RUN**。 |

首次运行在旧解析器导入时，守卫拦截了 urllib3 的本机 IPv6 能力探测；定位后保留拒绝并单列本机探测记录。第二次在禁用外部访问后查询 DuckDB 扩展清单，被引擎拒绝；将清单读取移到受控初始化、使用本次空扩展目录，然后锁定允许列表。第三次 Locator 导入 SQLAlchemy 时 Windows 平台读取本机名触发过宽守卫；允许本机名读取，保持出站和 SQLite 路由阻断。三个过程均保留为 PARTIAL，最终完整重跑通过。无业务代码修复。

## 8. 选型结论

| 组件 | technical_grade | adoption_grade | conditions | license_review |
| --- | :---: | :---: | --- | --- |
| Trafilatura | **B** | **C** | 清理导航/重复模板有价值，但改善未知。需获准固定离线基础包闭包、Windows lxml 兼容、真实许可样本下提升正文 Precision，表格与关键句 Recall 不下降。 | 上游 Apache-2.0。实际 wheel、文件归属、版权/NOTICE、lxml 及全部传递闭包 BLOCKED。 |
| DuckDB | **B** | **C** | 1.5.6 显示本地复杂 JOIN/去重有收益。需目标 2.0.1 固定包同样本复测、原生安全闭包、代表性获权输入、实际扫描热点及失败/预算语义验证。 | 1.5.6 核心 MIT、wheel 附 Spark Apache-2.0，已核基础文件；2.0.1 实物和生产原生闭包 BLOCKED。 |

**暂不进入源码整合。** Trafilatura 值得补验。先评估隔离小接口，阅读现有职责后，正文引擎与 lxml、日期和抽取模块内聚，若实测收益成立，倾向锁定本机执行包并保留薄适配，避免拆抄跨模块代码。DuckDB 值得在复杂批处理继续验证；优先固定原生 wheel 和最小 SQL 适配。现阶段继续保留 PyArrow、Locator、原 CSV 接收、业务身份判定和全套权利/执行控制。若 2.0.1 和真实业务条件通过，可逐段替换重复的**本地**投影、扫描、JOIN 和去重 SQL 前处理；通用空间扩展、HTTP、原证据和接收状态仍以现有路径为准。

已有候选均能覆盖对照边界，暂无证据需要扩大本阶段组件。若目标版本或真实样本的收益不足，维持当前实现；其他项目的研究由独立的明确缺口触发。

## 9. 文件、实际命令与版本记录

新增正文 `docs/acceptance/oss/OSS-P0-01_ACCEPTANCE_REPORT.md`、`docs/acceptance/oss/evidence/oss_p0_01/OSS-P0-01_BENCHMARK_RESULTS.json` 及 `tests/oss_p0/{benchmark,fixtures}.py`。本机同步交接、验收 catalog/INDEX 和唯一功能登记及派生矩阵。按本轮新增文件提交边界，仅新增的四个文件进入本地提交。已跟踪的治理同步留在本机工作树。原有未跟踪内容和历史提交保留，未访问远端 Git 也未推送。

执行记录中 `$trial` 为新建的 `.pytest-tmp/oss-p0-01-*`，`$duckPython` 为其下 DuckDB venv 的解释器。轮子路径指向既有 OSS-01.2-R2 wheelhouse，实际 SHA256 见第 3 节。

| 命令或入口 | 实际结果 |
| --- | --- |
| `git status --short --branch`、`git rev-parse HEAD`、`git merge-base --is-ancestor 4604c45 HEAD` | **PASS**。原 HEAD 与预期关系已核。 |
| `python -B -m venv --without-pip $trial/trafilatura` 与 `python -B -m venv $trial/duckdb` | **PASS**。独立空环境；Trafilatura 因缺离线包保持未安装。 |
| `$duckPython -I -B -m pip --isolated --disable-pip-version-check install --no-index --no-deps --no-cache-dir --only-binary :all: <两份固定本地wheel>`；`pip check` | **PASS**。DuckDB 1.5.6 和 PyArrow 23.0.1 安装并导入。 |
| `./.venv/Scripts/python.exe -B -X utf8 tests/oss_p0/benchmark.py $trial --duck-python $duckPython` | 首轮 **PARTIAL**；生成了本机合成数据。之后用 `--reuse` 原字节复测直到最终 **PASS**，见第 7 节。 |
| `pytest -p no:cacheprovider -q tests/test_oss_01_4_offline_html.py tests/test_oss_01_3_entity_matching.py tests/test_sg_overture.py --basetemp <trial>/regression` | 在项目 Python 内先安装出站审计钩子后由 `pytest.main` 执行。**56 passed in 78.51s**。 |
| 撤除临时 venv 后 `benchmark.py $trial --worker html` 和三库、归档文件 SHA256 比较 | **PASS**。相同 HTML 结果，摘要对齐。 |

本地提交的基线为 `4604c45`，阶段提交可用 `git log -1 -- docs/acceptance/oss/OSS-P0-01_ACCEPTANCE_REPORT.md` 读回。
