# OSS-01.2-R3-02 Windows原生依赖闭包审计验收报告

## 1. 基本信息与最终结论

任务：OSS-01.2-R3-02。日期：2026-11-17（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支`main`，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`。原始证据：[r3_02目录](../../oss/evidence/oss_01_2_r3/r3_02/)。

**本轮审计交付结论：CONDITIONAL；完整Windows原生依赖闭包及生产替换资格：BLOCKED。** 已确认目标Wheel的34个PE身份、完成现有68项来源核对与静态元数据分析、追踪有界递归依赖、形成组件／版本／CVE证据和缺口。仍不能证明所有实际静态版本、所有运行时加载关系及全部原生漏洞适用性，不能将局部PASS提升为完整供应链PASS。

本轮没有安装工具、加载候选模块、执行候选PE、完整编译、升级生产或写入数据库。生产仍为PyArrow23.0.1，`pyarrow>=18,<24`及原锁不变。没有Git暂存／提交／推送，不启动R3-03或R3-04。

## 2. 目标、授权范围与历史继承

继承并实际读取：AGENTS及统一验收规范、[R3-00验收](OSS-01.2-R3-00_ACCEPTANCE_REPORT.md)、[冻结缺口矩阵](OSS-01.2-R3_GAP_MATRIX.md)、[R3-01验收](OSS-01.2-R3-01_ACCEPTANCE_REPORT.md)、[构建来源](OSS-01.2-R3_BUILD_PROVENANCE_REPORT.md)、[重建路线](OSS-01.2-R3_BUILD_REPRODUCIBILITY_REPORT.md)、R2[安全供应链](OSS-01.2-R2_SECURITY_SUPPLY_CHAIN_REPORT.md)及[兼容性决策](OSS-01.2-R2_COMPATIBILITY_DECISION.md)，并解析原68 PE／54直接导入名、固定发行元数据、650组件SBOM、47项源码默认版本、许可证据和历史交付摘要。

固定候选对象：

| 字段 | 继承的已验证身份 |
|---|---|
| Wheel | `pyarrow-26.0.1-cp314-cp314-win_amd64.whl`，29,757,743字节 |
| SHA256 | `492dc499097968e51cac46e03e0054c68dd3c5f39d75098343f5ad05ec79f7df` |
| Arrow源码commit | `9e5d6978e9acf372cc989aaaf94e863fe8582c90` |
| Crossbow工作流commit | `b65b1157e8cd8ca03a7889a2a7acb971d7df7e90` |
| 构建run／job | `41020409980 / 123946205652` |

上述Wheel整体SHA复用已验证历史记录，不重新下载或安装；本轮新增ZIP成员与现存文件逐项字节摘要匹配，解决具体PE归属。R3-01已解释嵌套tag差异，本轮不重复调查Git链。R3-01严格构建证明仍BLOCKED，没有用源码默认配置填补缺失的实际构建材料。

实际执行限于：既有文件静态读取、既有pefile2024.8.26解析、REA无执行资源解析交叉核对、有界系统依赖候选路径读取、官方公告／CVE公开元数据查询及文档目录检查。R2功能、性能、CVE-2026-92287行为测试及其PASS数量不计入本轮。

## 3. 当前基线与未提交成果保护

[baseline.json](../../oss/evidence/oss_01_2_r3/r3_02/baseline.json)冻结3145份当时已存在的工作区文件、当前Git与索引、499／39／31／3保护组、原68 PE及生产PyArrow756文件。源数据库仅计算文件SHA，没有SQLite连接或迁移。历史文档位置使用已批准的归档原字节证明；数据库、非报告、外部模板仍按物理文件核验，不改保护基线。

开始时已存在R3-01未提交成果：7份活动索引／覆盖文件修改，3份新MD及R3-01原始证据、审计脚本未跟踪，暂存为空。全部保留；没有将它们当作清理对象。R2交付清单146项、R3-00清单12项、R3-01清单109项在本轮开始时全部匹配。

本轮只允许继续更新同一组活动目录／派生资料。R3-01交付manifest本体和其中历史报告／查询证据不改；其中涉及共享catalog／INDEX／覆盖派生文件的旧摘要作为历史快照保留，后续受控目录变化在本轮单独列出，不伪称旧共享索引永远不变。

## 4. 68个历史PE的身份与完整性

**68个PE属于R2基础运行环境，不是68个PyArrow Wheel成员。** 逐项归属及完整性见[pe-membership.json](../../oss/evidence/oss_01_2_r3/r3_02/pe-membership.json)和[environment-pe-attribution.json](../../oss/evidence/oss_01_2_r3/r3_02/environment-pe-attribution.json)。

| 历史登记所属包 | 数量 | 与本次目标的关系 |
|---|---:|---|
| PyArrow | 34 | 全部与目标Wheel ZIP成员SHA／大小一致，纳入目标闭包 |
| NumPy | 23 | 独立包及安装入口，不算PyArrow自带组件 |
| Shapely | 6 | 独立包，不算PyArrow自带GEOS |
| DuckDB、orjson、OvertureMaps、pyfiglet、tqdm | 各1，共5 | 各自包或安装入口，保留外围身份，不扩大目标闭包 |
| 合计 | 68 | 历史路径无重复、SHA／大小无漂移 |

63项可与各自既有固定Wheel成员直接匹配；5项为`Scripts`下安装器生成的入口PE，安装后摘要及RECORD归属有证据，但不能将其当作Wheel直接携带的文件，也未证明生成器完整构建来源。这5项保留来源限制，不进入目标34项的已验证闭包。

目标34项为**21个PYD＋13个DLL**，其中11个Arrow／Parquet相关DLL及2个打包的MSVC DLL；没有漏掉目标Wheel中发现的PE，也没有以文件名认定来源。两份随包DLL位于`pyarrow.libs/`，不能只扫描`pyarrow/`目录。

## 5. PE静态元数据及组件身份

[pe-metadata.json](../../oss/evidence/oss_01_2_r3/r3_02/pe-metadata.json)逐项保存68文件路径、名称、SHA256、大小、PE类型、架构、资源版本／原文件名／公司声明、链接器版本、COFF时间戳、节表、CodeView/PDB标识、普通／延迟导入、导出数量及摘要。[pe-exports.json](../../oss/evidence/oss_01_2_r3/r3_02/pe-exports.json)保留导出条目及forwarder。未知字段为null，时间戳不当作可信编译日期，签名目录存在不当作签名验证。

目标34项均为x64；合计14872个导出条目。仅两份打包的Microsoft DLL含版本资源，其余32项缺少这些资源字段，不能用包名补填FileVersion或CompanyName。Arrow C++26.0.1／MSVC19.44.35229.0取自R2已有构建信息并关联R3-01，不是本轮再次执行运行API。

| 直接观察 | 结论与限制 |
|---|---|
| `pyarrow.libs/msvcp140-…dll` | 文件及资源版本14.44.35229.0，OriginalFilename=msvcp140.dll，公司资源声明Microsoft Corporation |
| `pyarrow.libs/msvcp140_atomic_wait-…dll` | 文件及资源版本14.44.35229.0，同属Wheel；兼有E类运行库角色 |
| `arrow.dll` | SHA `93790690b95c53926197fd48c764c3bba031b10b4d030f0ee9c3c6faa14a0eda`；REA和pefile对字节身份／架构一致，资源树仅见manifest，无版本资源 |
| `arrow.dll` offset14692832 | `libcurl/8.23.0`字符串，STRONG_INFERENCE，不是独立静态版本证明 |
| `arrow_flight.dll` offset11966056 | `OpenSSL 3.6.5 29 Sep 2026`字符串，STRONG_INFERENCE，不证明所有补丁／feature或完整闭包 |

独立静态证据：[REA资源解析](../../oss/evidence/oss_01_2_r3/r3_02/rea-arrow-resources.json)、[二进制版本／标记位置](../../oss/evidence/oss_01_2_r3/r3_02/binary-component-fingerprints.json)。未启动反汇编引擎、执行目标或安装新工具。PDB仅记录basename、GUID及原路径摘要，不输出不必要的完整构建宿主路径。

## 6. 动态与递归依赖

目标34项共有**45个唯一普通／延迟导入名**，其中11个为API-set契约；历史54个名字覆盖整个R2环境，不能混作目标数字。[native-dependencies.json](../../oss/evidence/oss_01_2_r3/r3_02/native-dependencies.json)记录每个名字的使用者、类型、候选文件、版本、类别、置信度及限制。

| 分类 | 本轮处理 |
|---|---|
| A Wheel内部直接依赖 | 根据已验证ZIP成员和导入边识别 |
| B Wheel内部间接依赖 | DLL之间继续导入的内部边保留；不是另一套文件身份 |
| C Windows系统／API-set | 仅沿已出现的导入及forwarder／契约读取System32候选；不全机扫描 |
| D Python运行环境 | 识别`D:\Python\python314.dll`资源版本3.14.5，实际加载选择未观测 |
| E MSVC／UCRT | Wheel打包2份MSVCP，同时保留Python目录及System32运行库候选，不擅自选一个 |
| F 外部第三方动态运行库 | 本次限定解析路径未观察到其他独立第三方动态文件；不等于不存在动态加载／插件 |
| G 静态第三方 | 单列候选及证据，未以导入表“没有DLL”证明完整静态版本 |
| H 无法确认 | API-set精确未匹配、多个候选、限定路径未找到、深度／节点边界及动态加载盲区明确登记 |

最终递归观察：[continued/recursive-dependency-graph.json](../../oss/evidence/oss_01_2_r3/r3_02/continued/recursive-dependency-graph.json)：

- 34个目标根文件；320个物理文件候选＝34个Wheel成员＋277个系统文件＋8个运行库候选＋1个Python DLL。
- 12455条去重结构化边，包括导入、延迟导入、导出forwarder和可能API-set宿主；不是12455个组件或测试。
- 读取当前主机`apisetschema.dll`的`.apiset`结构，使用728个契约名；371个有精确映射、357个仍UNKNOWN。
- 5693项未解决／条件前沿记录，包含不同使用者、契约精确匹配限制和节点／深度边界，**不是5693个已证实缺失DLL**。
- 初次分析上限180个物理节点，后续复用已解析180项，只继续读取140个新可达文件；最终限制320节点／12层，未无限展开整个Windows组件体系。

精确API-set名称未匹配不等于Windows无法加载：本轮没有实现Windows Loader的契约版本hash、导入者alias、SxS、激活上下文、包隔离或其他回退。宿主schema与候选路径不等于实际运行时选择，也不保证其他Windows版本。静态边无法覆盖LoadLibrary、动态函数指针、可选插件及未来分支；这些都是闭包仍BLOCKED的原因。

两份MSVCP曾在初次图中被按路径误归为环境E类，后续按已验证Wheel身份归为A类并保留运行库角色；原图不覆盖。[classification-review.json](../../oss/evidence/oss_01_2_r3/r3_02/classification-review.json)独立比较保存的数据，明确2项纠正。续展helper的旧`classification_corrections=[]`字段受共享字典修改影响，不能作为“没有纠正”的依据，**归属以此独立复核及最终图为准**。不改变原字节或依赖关系。

## 7. 静态组件、版本与来源

[static-components.json](../../oss/evidence/oss_01_2_r3/r3_02/static-components.json)保留47项源码默认版本作为候选，`actual_version`全部仍为null／UNKNOWN；另外登记OpenSSL和libcurl两项二进制版本线索。**47项不是已证明实际链接的完整清单，重复候选也不当作新增组件。**

Brotli、zlib、Zstandard、LZ4、Snappy、bzip2、Protobuf、gRPC、Abseil、RE2、mimalloc等标记／默认配置可提供调查方向，不能以字符串、codec可用性、LICENSE或源码默认版本直接确定实际代码和补丁。必要关闭材料仍为精确Wheel构建SBOM、vcpkg解算／port／patch记录、链接map、构建日志和镜像digest；R3-01未取得的材料不能在本轮推定存在。

版本及来源：[component-versions-and-sources.json](../../oss/evidence/oss_01_2_r3/r3_02/component-versions-and-sources.json)；严格四档置信度投影：[component-confidence-register.json](../../oss/evidence/oss_01_2_r3/r3_02/component-confidence-register.json)。CONFIRMED只可用于实际读取到的资源值／文件身份等具体观察，不把“Microsoft公司资源字符串”当作已独立验签的发行身份。STRONG_INFERENCE／POSSIBLE／UNKNOWN均保留适用范围。

已对OpenSSL3.6.5、curl8.23.0版本线索查询相应官方仓库tag，证明这些上游版本存在；该证据不能反向证明Wheel的全部静态代码正好等于该tag。Brotli首次把GH55165按PR文件端点查询返回404，后查实际issue，未把404当作修复不存在，也未补造特定Wheel编译日志。

## 8. CVE审查与维护风险

本轮匿名读取13个公开安全元数据端点，均取得200响应，保存响应SHA、时间、URL和请求范围。来源包括Apache、OpenSSL、curl、NVD、CISA、OSV、Microsoft和Python；没有私人Token、付费API或Provider调用。[public-query-index.json](../../oss/evidence/oss_01_2_r3/r3_02/public-query-index.json)为原始来源索引。

### 8.1 四项重点CVE的适用性

[cve-applicability.json](../../oss/evidence/oss_01_2_r3/r3_02/cve-applicability.json)逐项记录实际／候选版本、受影响区间、CVSS来源／版本、KEV、Windows／ABI、feature、易受影响代码存在性、修复版及官方URL。结果为2 CONDITIONAL、1 NOT AFFECTED、1 UNKNOWN；**没有据此宣布目标零漏洞。**

| CVE／组件 | 官方影响／修复线索 | 目标判定 |
|---|---|---|
| CVE-2026-111497／Brotli | 受影响分支为1.0.3至<1.0.10、1.1.0至<1.1.1、1.2.0至<1.2.1；Google CVSS4.0=9.2、NVD CVSS3.1=9.8；当前KEV中存在；Windows/x64不自动排除 | CONDITIONAL。Arrow26.0.1官方声明更新捆绑Brotli，但未独立确认实际链接版本／补丁；不能标AFFECTED，也不能全面NOT AFFECTED |
| CVE-2026-84782／OpenSSL | DTLS重传；3.6.0至<3.6.5，3.6.5修复；NVD所载来源CVSS3.1=8.2；KEV中未列 | CONDITIONAL。若3.6.5字符串代表有效代码则在区间外，实际构建／DTLS可达性仍不足 |
| CVE-2026-31789／OpenSSL | 上游描述限定32位大OCTET STRING转换；3.6.2修复；NVD3.1=9.8与另一来源5.8同时保留，不覆盖上游Low及平台条件；KEV中未列 | NOT AFFECTED，**仅限该CVE的32位触发条件**：目标34PE均为x64。不是OpenSSL总体安全PASS |
| CVE-2026-95691／OpenSSL | 新QUIC客户端问题；公告列出4.1／4.0／3.5受支持修复线，不能据此外推已EOL3.6；保存的NVD记录无CVSS分数；KEV中未列 | UNKNOWN。实际QUIC代码、feature、调用可达性和3.6补丁状态均未证实，分数未知不是0 |

官方依据：[NVD Brotli](https://nvd.nist.gov/vuln/detail/CVE-2026-111497)、[Apache发行说明](https://arrow.apache.org/blog/2026/11/03/26.0.1-release/)、[OpenSSL3.6公告](https://openssl-library.org/news/vulnerabilities-3.6/)、[OpenSSL当前公告](https://openssl-library.org/news/vulnerabilities/)。CISA采用实际下载的catalogVersion`2026.11.13`、1781项快照；“未列”只描述该快照成员关系，不声称漏洞不会被利用。

### 8.2 查询覆盖范围与不能清除的风险

- [openssl-advisory-register.json](../../oss/evidence/oss_01_2_r3/r3_02/openssl-advisory-register.json)登记66条上游记录：3.6页面全部条目及2026-11-10新增公告，共保留版本范围、上游严重度和KEV成员关系。没有逐条重跑漏洞或为每条查询NVD；未查询的CVSS为null并注明范围，不填0。
- OpenSSL、curl两个版本线索的OSS-Fuzz OSV查询返回空结果。它只证明这两个查询没有返回条目，不能证明CPE匹配、静态代码或整个Wheel没有漏洞。
- curl8.23.0官方版本安全页当前列0项公开问题，按查询时点登记；前提仍是二进制字符串代表有效代码，不能扩大为所有依赖漏洞数为0。
- Microsoft资源版本未建立可信产品／KB／servicing与CVE映射；Python3.14.5为环境依赖，完整运行时漏洞适用性未完成。两者CVE全覆盖均BLOCKED，不用文件版本、包扫描或R2功能通过代替。
- R2 CVE-2026-92287行为验证、CVE复现和恶意样本测试本轮NOT RUN；没有执行任何候选二进制。

### 8.3 本轮新增的重要条件性风险

**OpenSSL维护风险：** 二进制出现3.6.5字符串；[OpenSSL官方路线图](https://openssl-library.org/roadmap/)确认3.6非LTS分支于2026-11-01结束支持。若线索代表实际代码，未来采用会面临已停止常规支持的分支风险。不能因旧版3.6安全页面没有列新公告就判安全，也不能从受支持3.5公告直接判3.6受影响。应要求上游确认有效库／补丁及支持策略；本轮不替换Wheel。

**MSVC混合版本风险：** 打包MSVCP及R2构建修订为14.44.35229.0／MSVC19.44.35229.0；本机Python目录VCRUNTIME候选为14.42.34438.0，System32候选为14.44.35211.0，两者均较旧。两组路径和摘要保留，不选择其中一组作为实际已加载文件。[Microsoft规则](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)要求Redistributable不早于构建工具。该观察构成CONDITIONAL运行环境前置风险，不足以直接宣布当前加载必然失败；R2有限功能成功也不是全范围支持保证。独立证据见[runtime-compatibility-risk.json](../../oss/evidence/oss_01_2_r3/r3_02/runtime-compatibility-risk.json)。本轮未安装或更新运行库。

## 9. 验收标准逐项结论

| 验收项目 | 状态 | 通过范围／保留限制 |
|---|---|---|
| PE文件身份 | PASS（目标34项） | ZIP成员／现存SHA与历史一致；其余34项单列，5个生成入口的完整构建来源仍UNKNOWN |
| PE元数据 | PASS（可取得字段登记） | 全68项记录；缺版本资源保持null，未独立验签 |
| 动态依赖 | CONDITIONAL | 目标45个直接名字均分类；实际Loader选择未观测 |
| 递归依赖 | CONDITIONAL | 320个物理候选及结构化边；API-set／边界前沿仍UNKNOWN |
| 静态依赖 | BLOCKED | 47项源码候选及2项强线索，不能证明完整有效链接清单 |
| 组件版本 | CONDITIONAL／UNKNOWN | 确认文件资源内容；大量实际静态版本未知 |
| CVE审查 | CONDITIONAL；完整覆盖BLOCKED | 4重点CVE逐项、66条公告登记；未知版本／代码／KB不能清零 |
| 完整依赖闭包 | BLOCKED | 静态、加载与系统边界未闭合，缺口清单不是闭包通过 |
| 证据管理 | PASS，以最终核验为准 | 原响应／SHA／命令／解析结果、首次边界及分类纠正均保留 |
| 生产保护 | PASS，以最终核验为准 | 原环境／数据库／业务约束不变，没有执行目标 |
| 文档归档 | PASS，以最终目录门禁为准 | 正式MD仅在docs/acceptance/oss，原catalog／INDEX同步 |
| 实际运行、安装、编译、生产接管 | NOT RUN | 明确不在本轮授权内 |

证据校验N02-C01～C12为**12个唯一静态观察一致性检查，12 PASS／0 FAIL**，见[validation-first.json](../../oss/evidence/oss_01_2_r3/r3_02/validation-first.json)。它们不是功能、漏洞利用或Windows原生运行测试。不得把68文件、320节点、66公告或旧18功能ID再计为新增测试。

受影响的覆盖目录测试实际执行**19项，19 PASS／0 FAIL**；报告位置、任务资料位置和生成／无漂移检查通过。它们是目录门禁，不是19项新的地理读取或漏洞测试，也不与12项证据断言混为同一种测试。实际命令／结果见[command-results.json](../../oss/evidence/oss_01_2_r3/r3_02/command-results.json)、[coverage-tests.xml](../../oss/evidence/oss_01_2_r3/r3_02/coverage-tests.xml)和[最终完整性](../../oss/evidence/oss_01_2_r3/r3_02/final-integrity.json)。报告收尾文字登记后的生成复核另保留独立日志，不重复运行这19项测试。本轮独立保留查询404、首次180节点边界、分类纠正和所有未知项，不修改检查器或降低门禁。原型脚本编排曾有一次工具调用JS括号语法错误，未执行文件／业务操作；没有掩盖为一次成功查询。

## 10. 缺口矩阵与后续输入

| ID | 未解决事项 | 状态 | 关闭所需证据／后续动作 |
|---|---|---|---|
| N02-G01 | 完整实际静态组件及版本／补丁 | BLOCKED | 绑定该Wheel的构建SBOM、链接map、vcpkg解算／patch和可信构建材料 |
| N02-G02 | 实际Windows Loader与契约／alias／SxS选择 | UNKNOWN | 后续单独授权的受控运行取证；本轮明确禁止执行目标 |
| N02-G03 | 320节点／12层外依赖及可选加载 | BLOCKED | 有界扩展或可信供应商运行时材料，不能以当前图宣布穷尽 |
| N02-G04 | MSVC／UCRT／Python及OS漏洞全覆盖 | BLOCKED | 明确部署环境、发行身份／签名、servicing／KB和实际加载产品映射 |
| N02-G05 | OpenSSL3.6.5版本线索及EOL风险 | CONDITIONAL | 上游有效版本／补丁／feature确认及受支持维护方案，不能自动升级 |
| N02-G06 | 混合／旧VCRUNTIME环境前置 | CONDITIONAL | 单独核对可支持的运行库分发与目标加载环境，不能由有限功能成功关闭 |
| N02-G07 | 独立构建证明 | BLOCKED（继承） | R3-01严格C层缺口仍在，不自动放宽 |
| N02-G08 | 原生及571附带资产许可终审 | BLOCKED（后续） | R3-03逐项许可／NOTICE／分发义务；本轮不作许可通过裁定 |

R3-03输入：原571项资产及569内容组原路径／SHA不变；新增目标／外围PE归属边界、两份随包MSVC14.44.35229.0原件、LICENSE／NOTICE位置、OpenSSL／curl版本线索和未知静态候选，以及尚缺的构建／版本／分发证据。包级Apache许可证不能覆盖Microsoft运行库、未知静态组件或独立字体资产。650组件旧SBOM保持原样；R3-04未来应复用本轮JSON，不覆盖旧SBOM，也不把未知静态候选直接升级为已确认组件。

**尚未满足生产替换条件。R3-03只具备继续材料审阅的输入，不自动启动。**

## 11. 文件、接口、数据与Git收尾

新增：本正式报告、`prototypes/oss_01_2_r3_02/`下6个独立审计脚本、`docs/oss/evidence/oss_01_2_r3/r3_02/`的JSON／原始响应／日志／XML。完整用途、路径和SHA见[evidence-index.json](../../oss/evidence/oss_01_2_r3/r3_02/evidence-index.json)及[delivery-manifest.json](../../oss/evidence/oss_01_2_r3/r3_02/delivery-manifest.json)。未新增运行依赖、未删除／移动旧模块或报告。

修改限于原catalog／INDEX、features.json本轮文档登记及原生成器派生目录；映射沿用`SOURCE-OVERTURE`、`WORKSPACE-DEVELOPMENT`，不改变159项业务状态。数据库、Schema、API、Worker、UsageLedger、BusinessIngress、Single Owner、UNKNOWN、发送围栏、来源候选及生产依赖均无业务变更。公开安全资料HTTPS查询发生，不能说任务全程网络请求为0；真实Provider请求／正式业务写入为0。

最终保护核验含499份保护文件、39份路径基线、31份原数据库、3份历史副本、原68 PE、生产PyArrow756文件、R2／R3-00／R3-01历史证据，以及89问题ID和23条禁用来源。实际差异、允许的共享索引更新、Git前后及文件链接结果统一保存在[final-integrity.json](../../oss/evidence/oss_01_2_r3/r3_02/final-integrity.json)。原暂存索引及HEAD不得改变；已存在R3-01未提交成果继续保留。

本轮到此停止，等待负责人审阅；不启动R3-03／04，不批准生产替换。
