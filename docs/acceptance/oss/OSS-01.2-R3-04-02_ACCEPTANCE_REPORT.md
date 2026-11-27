# OSS-01.2-R3-04-02 最小离线源码复用与价值原型验收报告

## 1. 任务信息与结论

日期：2026-11-17（Asia/Shanghai）。分支`main`，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`。负责人已批准本任务；仅执行独立离线原型，没有批准生产替换。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。

**最终结论：CONDITIONAL。** 源码固定、许可留存、实际复制／移植、对照及价值分析已完成；32个唯一原型检查ID最终通过。**官方Reader及本轮C不能作为原本地准入入口的直接替代**：其边界、NULL、资源上限和原子返回语义不等价；C未显示净性能收益。可供后续考虑的是少量输出Schema处理逻辑，而非整体接管。

生产接管／生产依赖升级、完整Places真实数据Schema、Windows桌面原生验收、真实来源与业务写入均 **NOT RUN**。R3-01严格构建证明、R3-02原生安全及历史未知资产结论不由此关闭。后续03／04未启动。

证据目录：[r3_04_02](../../oss/evidence/oss_01_2_r3/r3_04_02/)。[唯一测试汇总](../../oss/evidence/oss_01_2_r3/r3_04_02/test-summary.json)、[源代码复用登记](../../oss/evidence/oss_01_2_r3/r3_04_02/source-reuse-register.json)、[价值判断](../../oss/evidence/oss_01_2_r3/r3_04_02/reuse-value-assessment.json)分别保存实际结果及限制。

## 2. 执行依据、范围与已有实现

实际读取AGENTS、[当前复用规范](OSS_OPEN_SOURCE_REUSE_POLICY.md)、[总体规划](OSS-01_IMPLEMENTATION_PLAN.md)、[内用重规划](OSS-01.2-R3-04_INTERNAL_USE_REPLAN.md)、[策略验收](OSS-STRATEGY-01_ACCEPTANCE_REPORT.md)、[组件登记](../../oss/component-evaluation.json)，以及R1／R2兼容、测试、样本来源和R3构建／原生／许可报告、原始冻结记录。历史用例不计为本轮测试。

重点源码检查：

- [providers.py](../../../src/verdantrock_leads/providers.py)：已使用PyArrow Dataset／列投影／BBox过滤／分批读取；原始行限制发生在业务映射之前，`adapt_overture`保留身份、来源版本、许可、行业与DTO映射。
- [local_locator.py](../../../src/verdantrock_leads/multi_source/overture_controlled/local_locator.py)：只接收可信宿主验证的字节，保留SHA、地区、2MiB、扫描和解码上限；有保守的解码前展开估计和原子失败行为。
- [parquet.py](../../../src/verdantrock_leads/multi_source/overture_controlled/parquet.py)：原Range白名单、footer绑定、预算与来源权利、选中列块、行组统计和预解码限制。

这些代码不是自研Parquet解码器，通用格式读取已交由Arrow。现有安全控制及业务规则不是本轮可删的重复代码。本轮没有修改三个入口、Worker、UsageLedger、UNKNOWN、Single Owner、BusinessIngress、Schema、API、真实来源配置或授权。

## 3. 官方源码、版本和许可证

指定项目：[OvertureMaps/overturemaps-py](https://github.com/OvertureMaps/overturemaps-py)。官方标签`v2.1.1`解引用到提交 **`3e693010468962c7cac6246904117fd2b42f6a0e`**。依据为[官方Tag查询记录](../../oss/evidence/oss_01_2_r3/r3_04_02/upstream/tag.json)和[固定提交树](../../oss/evidence/oss_01_2_r3/r3_04_02/upstream/tree.json)，不是猜测版本。

| 上游路径 | 原样副本SHA256 | 用途 |
|---|---|---|
| `overturemaps/core.py` | `724639d0e5e432864e9b5d961129dc2a923a7cd8d80d2506664b393d88278dbe` | Reader、Schema及BBox实现 |
| `overturemaps/writers.py` | `23c199b4dd11b146959acf7570335eb1f6c8cc96f796bcc937d5591bfc6f7155` | GeoParquet输出元数据处理 |
| `overturemaps/models.py` | `a3f50f4807fa7f6a58a82702ea78fe258c6d9f75198709ed416e3773fb5c0a7f` | BBox模型 |
| `LICENSE` | `1300131785ead51fadc8a9c529f3e025ecb5e50e91f67687c1bc40a46e7c5960` | 完整MIT许可／版权声明 |
| `pyproject.toml` | `0d2b92d64b76485413c96c02995df26b9133d303de18caec1afb4e164d6b1aae` | 原版本戳与依赖范围证据，不安装 |

各文件均与该提交树的Git blob SHA校验相符；前三份还与既有隔离环境中2.1.1实际安装源码逐字节一致。Tag源码`pyproject.toml`保留`0.0.0`发布戳占位符，不把该占位符当作实际安装版本。

许可为MIT，版权为`Copyright (c) 2024 Overture Maps`；全文保存在[LICENSE.txt](../../../prototypes/oss_01_2_r3_04_02/upstream/LICENSE.txt)。已保留原文、来源、哈希和修改标识。该许可范围不推广到数据、字体或其他独立资产。本轮没有复制字体、安装包或新增依赖；没有因内部使用取消许可保留义务。

## 4. 实际复制、移植及三种对照

完整上游副本保存在[upstream](../../../prototypes/oss_01_2_r3_04_02/upstream/)，只作固定参考；不将整个模块的联网／CLI顶层代码载入运行。

| 方案 | 实际执行方式 | 保留的限制／差异 |
|---|---|---|
| A-locator | 直接调用未改动`select_local_records`，原模型和检查真实执行；使用明确标记的离线宿主测试清单 | 固定3列、batch_size=1、2MiB及更强预解码／原子控制 |
| A-provider | 未改动`OvertureAdapter.iter_places`，只将文件系统与数据位置替换为固定本地I/O接缝 | 原始行limit、真实`adapt_overture`及DTO仍执行 |
| A-dataset | 原实现已采用的PyArrow Dataset读取原语对照 | 用于行政区全样本／大文件，不冒充完整Provider或准入通过 |
| B | [official.py](../../../prototypes/oss_01_2_r3_04_02/official.py)按AST白名单执行固定上游原函数；公共Reader调用链只替换本地文件解析接缝，明确关闭STAC／latest路径 | 原函数AST不改；严格BBox、全列和默认预读参数保留，不能伪称与A完全同配置 |
| C | [reused.py](../../../prototypes/oss_01_2_r3_04_02/reused.py)移植必要代码，使用现有Arrow API | 显式列／批大小、包容BBox、记录／batch字节上限、错误传播；仍缺少A原子准入和预解码展开保护 |

B精确执行6个core函数、`get_writer`及`BBox`，共8个函数／类单元。C实际适配4个函数，56行非空、非注释、非文档串的函数代码；完整范围和原／新函数摘要见复用登记，不把整个参考文件大小算作有效复用率。

| C函数 | 来源／实际修改 | 建议 |
|---|---|---|
| `geoarrow_schema_adapter` | 上游同名函数；保留已有字段元数据，校验命名几何字段和binary WKB类型 | 建议复制后修改，仅在实际GeoArrow互通需求成立时采用 |
| `geoparquet_output_schema` | 从`get_writer`抽取GeoParquet分支；移除输出子集失效的文件级bbox，保留CRS／其他元数据，添加行级covering | 建议复制后修改，仅适用于获批的GeoParquet导出需求 |
| `bbox_filter` | 复用`_prepare_query`表达式结构，改为可选择包容边界并校验有限坐标 | 表达式很小，无充分独立替换收益；保留项目语义 |
| `local_reader` | 改造`_record_batch_reader_from_dataset`，显式投影／批次／limit，去掉吞错返回None | 暂不建议接管原读取入口；没有净性能收益且安全语义不等价 |

## 5. 输入与同条件范围

原R1／R2真实公开行政区样本：2026-10-21.0，11553行，2122972字节，SHA `20a4552aacbba704f0820956056947c286378745c3c60d49414f91ddb0f2b3e5`。其历史来源许可登记为ODbL-1.0；本轮没有重新下载，原来源／归属和完整对象哈希未知边界均保留。

在独立scratch中从该文件抽取同一512行、`id/bbox/names/geometry`，小行组编码，供A-locator／B／C读取**完全相同的派生文件**。派生文件不是原始完整官方对象，也不是企业Places数据。A的合成宿主清单只测试原读取控制，不赋予数据真实准入、国家授权或企业来源身份；原始真实数据分类单独记录。

另复用R2合成places／full-places和原离线fixture，派生边界、NULL、字段缺失、类型／精度及坏文件。100000行压力文件为合成数据，9949268字节，未压缩，行组512；不是下载的真实数据。实际文件SHA、schema、CRS与来源见[输入清单](../../oss/evidence/oss_01_2_r3/r3_04_02/runs/first-01/dataset-manifest.json)。

全量真实样本和压力文件都超过原2MiB清单限制，原入口正确拒绝；未修改生产默认值或2MiB强制门槛。其A/B/C全量对照以Dataset原语为A参考，不宣称真实企业Schema、来源准入或原本地入口全量读取通过。

**有效参数不能省略：** A-locator原函数默认解码上限为4MiB，本轮调用明确使用其允许的`max_records=1000`、`max_scanned=10000`、解码128MiB，固定batch=1；这不是生产默认值升级。早期INT-02和实测C为batch=1／解码128MiB／默认原始行cap100万，B不支持这些项目上限。原512行测试中A使用world bbox，B/C无bbox；所有实际512行均在范围内，属于名义值一致而非参数逐项完全相同。

独立复核指出这一差异后，新增[INT-19有效参数对照](../../oss/evidence/oss_01_2_r3/r3_04_02/aligned-parameters-check.json)：同一512行文件、同一world bbox、A/C共同3列／batch=1／解码128MiB／各自记录cap1000，输出完全一致。仍保留A的输出／扫描计量与C过滤后原始行计量差异，以及B的全列／严格边界／缺少上限。该新检查没有把先前性能记录重标为相同参数，也不证明遇到错误或达到cap时语义等价。

## 6. 实际测试结果

| 分组 | 本轮唯一ID／结果 | 证据 |
|---|---|---|
| 新源码单元行为 | UNIT-01～12：12 PASS | [单元JSON](../../oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/unit-results.json)、[XML](../../oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/unit-results.xml) |
| 源码／A/B/C集成 | INT-01～18：18 PASS | [集成JSON](../../oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/integration-results.json)、[XML](../../oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/integration-results.xml) |
| 复核后精确参数对照 | INT-19：1 PASS | [独立对照](../../oss/evidence/oss_01_2_r3/r3_04_02/aligned-parameters-check.json)，不重跑前18项 |
| 受控退出及重开 | LIFE-01：PASS；读取后退出73，另起进程重读同一11553行样本 | [退出证据](../../oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/controlled-read-exit.json)、[重开及命令](../../oss/evidence/oss_01_2_r3/r3_04_02/runs/retest-03/run-summary.json) |
| 另一Arrow版本 | 同12个UNIT ID在既有隔离Arrow23.0.1环境全部通过 | [JSON](../../oss/evidence/oss_01_2_r3/r3_04_02/arrow23-compatibility.json)、[XML](../../oss/evidence/oss_01_2_r3/r3_04_02/arrow23-compatibility.xml)；不增加12个独立测试 |
| 资源补测 | 29次测量执行成功，不作为29个新功能ID | [有效资源记录](../../oss/evidence/oss_01_2_r3/r3_04_02/performance-resource-report.json) |

去重后共**32个唯一原型检查ID：32 PASS、0最终FAIL**。其中“发现差异”的检查通过表示差异被准确检出，**不是B/C已经等价替代**。旧R1／R2的18项、重复单元运行和性能重复均未累加。目录／覆盖门禁是另一个验证层，不与32项相加。

关键结果：

- 同一512行文件在A-locator／B／C的公共三列完全一致；全量11553行在Dataset原语／B／C中嵌套值、WKB字节和schema级来源／Geo元数据一致。
- 边界例：A/C包容BBox返回3行，B严格BBox仅1行。NULL bbox时原A整体拒绝，Dataset过滤可能跳过；缺少names时A/C拒绝、B仍可读取。**直接替换验收条件不成立。**
- int64极值、decimal128(38,12)、NULL几何、不同schema片段、坏Parquet和缺少几何字段均有实际记录。WKB一致性是字节／字段层读取证据，不代替几何有效性和企业身份准入。
- B默认读取4列；C投影3列，512行测得解码68876／59162字节。B批大小／预读不可按同一公共API设置，因此不把其耗时差异当作公平的替换加速证明。
- 压力例三个Dataset方案均读取100000行、输出ID摘要一致；C批大小不超过512。C batch字节限制不是RSS硬上限，更不能替代A解码前估计及原子失败。
- 原Provider的`raw limit → adapt_overture`顺序得到实际验证，没有以成功映射行数替换原始行计量；没有创建任何Run／Usage／Operation。
- 官方GeoArrow函数会覆盖原字段元数据；C保留它们。两种GeoParquet输出元数据处理均移除失效bbox，保持CRS并通过本地往返，未重写WKB或精度。

## 7. 性能与资源：实测、不外推

环境：Windows11 build26200，AMD64，Python3.14.5，8逻辑CPU，物理内存17007267840字节。所有主对照在既有隔离Arrow26.0.1环境中运行；未升级生产Arrow23.0.1。A所需原项目验证依赖从原venv只读解析，Arrow始终来自候选环境。

每次测量使用新子进程；小样本5次、压力文件3次，补测轮转引擎顺序，无强制磁盘缓存清空。计时包含扫描、Python行转换及结果摘要，排除Dataset初次构造；不是单独的底层I/O基准。内存为实际Python读取进程的Windows `GetProcessMemoryInfo.PeakWorkingSetSize`，包含导入和结果物化。

| 输入／方案 | 次数 | 中位耗时ms | 实际读取进程峰值工作集范围MiB |
|---|---:|---:|---:|
| 512行 A-Dataset | 5 | 131.292 | 106.5–107.5 |
| 512行 B-官方 | 5 | 45.023 | 110.7–111.0 |
| 512行 C-移植 | 5 | 143.905 | 107.0–107.9 |
| 512行 A-locator | 5 | 129.942 | 105.5–105.8 |
| 100000行 A-Dataset | 3 | 1224.071 | 313.4–314.5 |
| 100000行 B-官方 | 3 | 1194.149 | 327.9–328.7 |
| 100000行 C-移植 | 3 | 1236.373 | 313.7–314.5 |

**未观察到C相对A的加速。** B的默认batch／全列／线程／预读设置不同，不能据其小文件更快认定可以替换受控入口。父进程另对自己的子进程树轮询512MiB／60秒看门狗，未触发；它是采样保护，不是硬OS内存上界，也不是原生产预算。

## 8. 首次失败、修复与复核

[失败与复测登记](../../oss/evidence/oss_01_2_r3/r3_04_02/failure-and-retest-register.json)保留所有原始运行路径：

1. 获取源码时，连接器已把Contents结果解码为正文，初始包装器误按JSON/base64解析而失败；改用固定提交的原文及树blob双校验。没有将失败查询写成官方源码缺失或复制未知来源。
2. TDD首次因`reused`尚不存在而导入失败；该记录是一次收集失败，不伪称12条数据断言分别RED。
3. first-01有4个原项目导入相关用例失败，结尾平台信息采集又被沙箱阻断；首次详细错误未能完整落盘，原stdout／stderr和当时源码快照完整保留，未事后重建成首次详细结果。
4. diagnostic-02在不改数据断言的情况下复现：SQLAlchemy导入触发Windows本地主机名查询，urllib3导入探测IPv6 loopback bind。修复只是在审计前缓存真实只读OS信息，并在导入接缝抑制不必要的IPv6探测；没有放开socket连接、DNS、SQLite或目录外写入。
5. retest-03的12单元、18集成及退出／重开通过。原父进程RSS约4.8MiB实际属于venv启动器，**标记INVALID_MEASUREMENT并保留**；resources-04用实际读取进程PeakWorkingSet及自己的进程树重新测量29次，未把旧数值当实际工作内存。

没有删除失败日志、放宽数据比较、改生产限制或累计复测次数。本轮修复的是新原型及测量沙箱，不是生产模块。

## 9. 源码复用价值与下一步

| 功能 | 最终建议 | 接入状态／理由 |
|---|---|---|
| Arrow Dataset／Parquet API | 建议直接复用并继续保留现有使用方式 | 已存在，避免重复格式解码；不需要新增平台 |
| 官方Reader整体替代 | 建议保留原实现 | BBox／NULL／投影／预算／原子性不等价，直接替换条件FAIL |
| C通用流Reader | 暂时不建议采用生产替代 | 适配代码和安全维护增加，未证明净维护／性能收益 |
| GeoParquet元数据准备 | 建议复制后修改，CONDITIONAL | 如果后续确有获批导出需求，可复用成熟bbox／covering／CRS处理；目前无可直接删除的同等生产模块 |
| GeoArrow字段Schema处理 | 建议复制后修改，CONDITIONAL | 必须保留现有字段元数据；需要实际互通需求，而非为复用新增业务功能 |
| 官方CLI、字体、STAC／HTTP重试 | 本轮不采用／NOT RUN | 无需为少量纯函数引入完整SDK控制或资源 |

本轮实际移除生产代码0行，已证明可退役生产代码0行；不能把抄入整份参考文件当成节省了对应行数。保留现有准入、RangeFile、预解码／地区／预算保护、企业身份和评分规则。未来若进入03，应先确认狭窄的Schema互通／导出需求；**没有证据支持整套Reader迁移，也不建议为了引入项目而强行替换。**

## 10. 安全、完整性与Git

独立原型目录为`prototypes/oss_01_2_r3_04_02/`，派生文件在`.pytest-tmp/oss-01-2-r3-04-02/`。原型仅运行已有可信本地文件；网络、SQLite连接、子进程与目录外写入由子进程审计拒绝，父进程只监督自己启动的读取子进程。正向执行的意外审计事件0；三个拒绝自测属于预期阻断。未加载DuckDB、pyfiglet或Overture CLI，未安装依赖。

这不是OS级安全沙箱或全机抓包证明；原生读取通过固定本地路径／Dataset和白名单函数约束，未调用原生远程文件系统。允许的对外访问仅为本任务指定官方GitHub源码，**无真实企业、地图、登记API或采集请求，无生产业务写入**。

开始时已有8份tracked修改、613份前序未跟踪文件，暂存为空；基线统计614未跟踪，其中1份是本轮刚新增的控制脚本。3654份既有文件及4份原样本建立SHA；原文、日志、失败证据和前序未提交成果均保护。生产`pyarrow>=18,<24`及PyArrow23.0.1不变，AGENTS和组件登记原文不改。

[基线](../../oss/evidence/oss_01_2_r3/r3_04_02/baseline.json)、[最终完整性](../../oss/evidence/oss_01_2_r3/r3_04_02/final-integrity.json)及[目录检查](../../oss/evidence/oss_01_2_r3/r3_04_02/document-checks-02.json)记录实际状态：3654份既有文件除7份已允许活动目录外无变化；4份原样本SHA不变，499保护文件、39路径基线、31原数据库、3历史副本、68原PE、生产Arrow756文件及571原字体全部匹配。AGENTS、旧组件登记、业务源码、依赖／锁、预算／授权／来源配置、历史问题及证据没有净变化。

原覆盖门禁19项测试PASS，目录外正式报告和任务资料为0，原生成器渲染及无漂移复查PASS；159项业务功能对象完全未改，公开API／Worker状态未提升。本地报告／INDEX引用和交付哈希在最后收口核对，具体文件见交付索引。独立只读[复核记录](../../oss/evidence/oss_01_2_r3/r3_04_02/review-record.json)未发现离线原型阻断缺陷，并促成INT-19显式参数检查。

原PowerShell门禁入口由于系统脚本执行策略被阻断，保留[首次记录](../../oss/evidence/oss_01_2_r3/r3_04_02/document-checks-01.json)，状态为入口BLOCKED；遵循AGENTS改用其对应Python／pytest命令完成检查，没有降低系统策略或修改检查器。后续仅刷新报告／INDEX时未重跑不受影响的19项门禁测试。

Git始终为原main／原HEAD，暂存为空、索引字节不变；最终仍有8份tracked修改（原有AGENTS修改保持原字节，本轮只继续更新其中7份活动目录），原有613份未跟踪成果保留。最终未跟踪数量及逐路径状态以最终完整性JSON为准，包含本轮新增文件；无Git提交、推送、切换、reset或clean。旧`.gitattributes`相对早期归档快照的既存差异在策略报告保留；不重跑会回写历史JSON的旧验证入口，不更改旧基线。

## 11. 文件清单与停止边界

新增本验收MD；原型源码、测试、固定上游参考及证据均在本任务指定目录。完整新增／修改文件的准确路径、用途、字节数和SHA见[交付清单](../../oss/evidence/oss_01_2_r3/r3_04_02/delivery-manifest.json)，原始材料入口见[证据索引](../../oss/evidence/oss_01_2_r3/r3_04_02/evidence-index.json)。

新增源码与辅助文件的准确位置：

- `prototypes/oss_01_2_r3_04_02/control.py`
- `prototypes/oss_01_2_r3_04_02/sandbox.py`
- `prototypes/oss_01_2_r3_04_02/official.py`
- `prototypes/oss_01_2_r3_04_02/reused.py`
- `prototypes/oss_01_2_r3_04_02/test_prototype.py`
- `prototypes/oss_01_2_r3_04_02/integration.py`
- `prototypes/oss_01_2_r3_04_02/run.py`
- `prototypes/oss_01_2_r3_04_02/compatibility.py`
- `prototypes/oss_01_2_r3_04_02/aligned_check.py`
- `prototypes/oss_01_2_r3_04_02/summarize.py`
- `prototypes/oss_01_2_r3_04_02/finish.py`
- `prototypes/oss_01_2_r3_04_02/upstream/overturemaps/core.py`
- `prototypes/oss_01_2_r3_04_02/upstream/overturemaps/models.py`
- `prototypes/oss_01_2_r3_04_02/upstream/overturemaps/writers.py`
- `prototypes/oss_01_2_r3_04_02/upstream/LICENSE.txt`
- `prototypes/oss_01_2_r3_04_02/upstream/pyproject.toml`
- 本报告`docs/acceptance/oss/OSS-01.2-R3-04-02_ACCEPTANCE_REPORT.md`。

本轮修改的既有文件准确为：`docs/acceptance/catalog.json`、`docs/acceptance/INDEX.md`、`docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md`、`docs/coverage/features.json`、`docs/coverage/inventory.json`、`docs/coverage/SOURCE_MAP.json`、`docs/coverage/check-result.json`。其中派生文件由原工具生成，未手改功能矩阵。其余新增原始证据文件均在`docs/oss/evidence/oss_01_2_r3/r3_04_02/`，完整逐文件路径和SHA均在交付清单，不省略失败或复测日志。派生Parquet数据的准确路径／SHA另列在输入清单；不把被忽略的测试数据伪装成生产文件。

本次完成后停止。后续03／04、生产代码切换、依赖升级、旧模块删除、真实来源和生产授权均等待负责人另行决定，不能由本轮测试PASS自动启动。
