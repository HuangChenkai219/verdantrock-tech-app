# OSS-01.2-R3-03 开源许可证与第三方资产商业分发合规审计验收报告

日期：2026-11-17（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支：`main`；HEAD：`da99f8f4b417526aad25c5ca9f50497db986fe94`。证据目录：[r3_03](../../oss/evidence/oss_01_2_r3/r3_03/)。

## 1. 最终结论与适用范围

**本轮审计交付：CONDITIONAL；候选链商业分发资格：BLOCKED。** 已完成571项资产／569内容组、34目标PE、10个固定包及47项静态候选的逐项登记与许可证调查。缺失授权范围、有效组件版本及分发履约证据的项目保留UNKNOWN／BLOCKED，没有将包级许可证推广为所有附带代码和资产的授权。

本轮审计对象是R2固定的**隔离候选SDK运行链**，不是对绿磐科技全部生产Python、Node、Rust、桌面安装包或真实数据许可证的全量法律认证。571项资产位于隔离env-fixed；未证明它们已进入生产发布包。当前生产PyArrow仍为23.0.1，本报告不表示26.0.1已经生产接管，也不据此推断既有内部使用违法。

| 粒度 | PASS | CONDITIONAL | BLOCKED | UNKNOWN | 合计 |
|---|---:|---:|---:|---:|---:|
| 571项字体资产最终分发风险 | 9 | 51 | 0 | 511 | 571 |
| 全部风险矩阵行 | 9 | 94 | 2 | 563 | 668 |

668是不同粒度的**审计行**：571资产＋10包＋34PE＋47未确认静态候选＋2版本线索＋4捆绑声明。不是668个独立实际组件，也不是替换原650组件SBOM。9项PASS仅适用于对应字体的明确许可，不批准整包商业发布。

许可证允许某种行为、必须履行哪些义务、当前是否履行及最终产品是否可发布，均分别登记。此报告属于技术与许可证合规风险识别，不替代正式法律意见。

## 2. 继承资料和当前基线

遵循AGENTS及[统一验收规范](../README.md)，实际读取R2、R3-00、R3-01、R3-02的相关报告及固定文件，解析原650组件SBOM、571资产、35份已登记许可证据、R3-02 PE／静态版本／CVE资料和交付索引。读取记录及SHA见[baseline.json](../../oss/evidence/oss_01_2_r3/r3_03/baseline.json)；历史结论均未改写。

基线冻结3228份现存文件，保护已有未提交R3-01／02成果；暂存为空。开始时R2清单146项、R3-00清单12项、R3-02清单89项全部匹配；R3-01清单109项仅有前序已记录的7项共享目录／派生变化，其他历史内容及manifest本体一致。没有清理、移动或覆盖未提交文件。

保护范围：499份保护文件、39份路径基线、31份数据库、3份历史副本、原68PE、571资产、生产PyArrow756文件、89项问题ID和23条禁用来源。历史文档按既有批准的归档原字节证明核验；数据库／非文档仍以物理文件SHA核验，不修改任何保护基线。

## 3. 571资产与569内容组完整清点

全部571项属于**pyfiglet1.0.4的字体资产**：550个FLF、21个TLF。逐项保存原路径、SHA256、大小、类别、内容组、包版本、注释、版权／许可线索、许可文件及NOTICE状态；没有将包版本冒充独立字体版本，也没有更改原路径或历史归属。

原始证据：[third-party-asset-inventory.json](../../oss/evidence/oss_01_2_r3/r3_03/third-party-asset-inventory.json)；完整性／许可覆盖投影：[asset-evidence-coverage.json](../../oss/evidence/oss_01_2_r3/r3_03/asset-evidence-coverage.json)；**最终逐资产决定以[asset-license-decisions-final.json](../../oss/evidence/oss_01_2_r3/r3_03/asset-license-decisions-final.json)为准**。原始扫描中的UNKNOWN不是最终裁定，第一版决定保留，修订关系见[artifact-relationships.json](../../oss/evidence/oss_01_2_r3/r3_03/artifact-relationships.json)。

全部571文件与既有固定Wheel成员字节一致，且计算出的Git blob标识匹配官方`v1.0.4`对应commit `e7590f2b80a403db9605750df8a51198759757ee`的完整树。**本地文件用SHA256核验，上游Git树使用SHA1 blob标识；没有声称独立下载并核验571个远端SHA256。** 来源匹配不等于权利链已充分证明。

内容组仍为569；两组重复分别为`cursive.flf/slscript.flf`、`morse.flf/morse2.flf`。每个路径继续独立登记，未删除或合并文件。

12项TLF原件实际上是ZIP容器。本轮在内存中读取其单个、大小受限的字体成员，并额外登记内层SHA；外层仍占原571项及原SHA，没有解压写入原目录或制造新资产。其“Monospace”等生成参数未指明实际底层字体，许可证和原始字体来源继续UNKNOWN。

## 4. 字体许可判定

官方[pyfiglet1.0.4 README](https://github.com/pwaller/pyfiglet/blob/e7590f2b80a403db9605750df8a51198759757ee/README.md)说明：代码MIT；字体分为清晰再分发许可与许可不足的目录，并承认部分字体曾因没有分发权移除。不能以包级MIT、年代久远或维护者的公有领域推测替代逐字体授权。

| 资产类别 | 数量 | 最终状态及理由 |
|---|---:|---|
| 官方fonts-standard、文件内有完整广泛授权 | 51 | CONDITIONAL；须随实际分发保存版权、许可、支持文档及商标／非背书条款，最终商业包履约未核实 |
| 文件内明确WTFPL v2授权的TLF | 9 | PASS，限个别文件的许可范围；版本2完整标准文本已取得，不带源码公开或独立NOTICE要求，不代表产品通过 |
| 其他资产 | 511 | UNKNOWN；未取得充分完整再分发授权，不以代码MIT、仅允许修改的句子或公有领域声明自动放行 |

来源目录为51个fonts-standard、520个fonts-contrib；9个WTFPL字体也在后者，**目录名没有决定最终许可状态**。51项中确认2项X11、3项BSD-3-Clause；其余46项按完整原条款保留`LicenseRef-Font-…`，不硬套MIT、Adobe-Utopia等近似SPDX标签。条款涉及X Consortium、Cognition、Bitstream、Adobe／DEC等版权和名称／商标使用限制。

9项WTFPL字体：circle、emboss、emboss2、future、letter、pagga、smblock、smbraille、wideterm。WTFPL标准文本的当前SPDX资料仅用于核对文件明确引用的**2004年Version2**，不是用最新版软件许可证替换历史版本。WTFPL不等于所有商标或专利权均被授予。

511项UNKNOWN包含83项“允许修改、需标修改者”线索中的未获完整授权部分、12个底层字体不明的ZIP字体，以及仅有公有领域声明的`6x10.flf`等；这些分类有重叠，不能相加统计。原文件完整注释和剩余正文均检查了许可关键词；79个文件尾部命中主要为字符编码的copyright sign标签，未发现新的正文许可授权，不能将字符名称当版权所有者。

不据此断言511项均禁止商用，也不能将其标记为允许商用。未来可取得逐项有效授权，或在另行批准的任务中评估不分发不必要资产；本轮未删除、筛除、替换字体。

## 5. 固定包及捆绑许可

[license-inventory.json](../../oss/evidence/oss_01_2_r3/r3_03/license-inventory.json)记录10个固定包，35份实际随包许可证据均与原SHA及对应固定Wheel成员一致。元数据声明与完整二进制适用范围分开，均未据此认证整个SDK闭包。

| 包／版本 | 已有声明或直接文本 | 分发关注点 |
|---|---|---|
| click8.5.1、colorama0.4.6 | BSD-3-Clause | 源／二进制材料保留声明、免责声明、非背书条件 |
| DuckDB1.5.6 | MIT；实验Spark子树另带Apache-2.0文本 | 不把包主许可证当所有子树唯一许可 |
| NumPy2.5.3 | 元数据复合宽松许可；实际文件另列OpenBLAS、LAPACK和GCC运行库声明 | 二进制第三方义务不能被顶层表达式遮蔽 |
| orjson3.13.0 | `MPL-2.0 AND (Apache-2.0 OR MIT)`声明及三份实际文本 | AND不是全包可任选MIT；须核对各部分范围和覆盖源码义务 |
| OvertureMaps2.1.1 | MIT | 代码许可不授权地图／登记数据、API、来源或生产业务 |
| PyArrow26.0.1 | Apache-2.0原始代码及大量第三方说明 | 原生捆绑版本／许可范围另审，不假定全部Apache-2.0 |
| pyfiglet1.0.4 | 代码MIT | 571字体单独判定，不能继承代码MIT |
| Shapely2.2.0 | 主代码BSD-3-Clause，GEOS单列LGPL文本 | 不能仅保留BSD声明就忽略GEOS义务 |
| tqdm4.70.1 | MPL-2.0与MIT贡献范围声明 | 不把MPL＋MIT贡献集合改成任意二选一；需相应源码获取和通知 |

NumPy实际许可证文件列出OpenBLAS、LAPACK及`GPL-3.0-or-later WITH GCC-exception-3.1`运行库声明。完整声明／例外已保存，具体有效运行库版本和eligible compilation证据仍不足，风险保持UNKNOWN。**不能因此宣布绿磐科技全部程序必须GPL，也不能说有GCC例外就完全没有运行库义务。**

GEOS3.14.1沿用R2运行版本证据，本轮未再次执行。实际包带LGPLv2.1全文；本轮取得对应tag的COPYING／README，但未单凭通用许可全文确认所有文件的“-or-later”选择范围。因此保留LGPL2.1义务及选择范围限制，不改写R2记录。

## 6. 34目标PE与原生许可

[native-component-license-register.json](../../oss/evidence/oss_01_2_r3/r3_03/native-component-license-register.json)逐项引用R3-02文件身份和SHA：32个Arrow原始代码范围为CONDITIONAL，2个MSVC DLL商业再分发证据为BLOCKED。32项不是“所有嵌入代码均Apache-2.0”的结论。

### Microsoft运行库

两份`pyarrow.libs/msvcp140-…dll`及`msvcp140_atomic_wait-…dll`版本资源均14.44.35229.0，原路径／SHA不变。独立审查[Microsoft VS2022再分发资料](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution)，其许可路径带有有效许可、指定REDIST范围、未修改形式及对应条款等条件。

对应[Runtime2015—2022许可页](https://visualstudio.microsoft.com/license-terms/vs2022-cruntime/)获取成功，但其官方内嵌DOCX下载返回403，未取得完整合同文本及对应发行授权链，不能推定公司或上游的具体权利。不能以最新VS2026条款覆盖该版本，也不能只因文件来自Microsoft或有签名目录就任意再分发。哈希化文件名不单独证明修改或未修改。**BLOCKED是证据未闭合，不是已确认侵权；本轮不索取私密许可凭据或替负责人作接受决定。**

### OpenSSL／curl

R3-02的`OpenSSL3.6.5`及`libcurl8.23.0`均是强版本线索，不是完整实际构建证明。本轮取得[OpenSSL3.6.5 LICENSE](https://github.com/openssl/openssl/blob/openssl-3.6.5/LICENSE.txt)与[curl8.23.0 COPYING](https://github.com/curl/curl/blob/curl-8_23_0/COPYING)。前者对应候选Apache-2.0，后者为独立SPDX `curl`许可，含版权／许可保留及名称宣传限制，不等同简写MIT。

实际生效版本／许可与二进制的绑定仍UNKNOWN。Arrow随包的旧OpenSSL／SSLeay章节明确限定于**3以前版本**，不能将该参考章节当成实际使用旧代码、错误许可或侵权的证明；也不能用它确认实际3.6.5所有代码和声明已充分覆盖。OpenSSL3以后与以前版本的许可变化已单独区分。

### 47个静态候选

全部47项逐条处理：46项取得对应**源码默认版本**的官方许可材料，URIPARSER对应查询未取得可靠文本。见[candidate-source-lookups.json](../../oss/evidence/oss_01_2_r3/r3_03/candidate-source-lookups.json)及最终矩阵。

其中Brotli、zlib、Zstandard、LZ4库、Snappy、bzip2、Protobuf、gRPC、Abseil、RE2、mimalloc等优先项均有版本化材料。LZ4库的许可不能自动套给全部CLI，gRPC／AWS-LC／RapidJSON等复合或额外说明不能压缩成单一包名结论。部分查询的重定向／404原样保留，Zstandard通过公开不可变仓库ID渠道取得对应版本LICENSE，未以错误JSON响应充当许可文本。

**47项实际依赖确认数仍为0**：实际链接、版本及许可适用范围均UNKNOWN。取得某默认版本许可证，只证明该版本源码材料存在；没有构建SBOM／链接／patch记录，不能登记成目标Wheel已确认组件或选择其宽松许可来放行。

## 7. 商业使用与分发义务

[license-obligations.json](../../oss/evidence/oss_01_2_r3/r3_03/license-obligations.json)分别记录商用、修改、二进制再分发、版权／完整文本、NOTICE、源码、专利及商标条件：

| 类别 | 关键触发条件／义务 |
|---|---|
| Apache-2.0 | 允许商用；复制完整许可，保留适用声明、标识改动，并在上游提供NOTICE时保留相关可读内容；有贡献者专利授权及诉讼终止条件；不提供一般商标许可 |
| MIT／BSD系列 | 原则允许商用、修改及再分发；须保留相应文本、版权／免责声明；BSD三条款有非背书限制。不能假设均有明确专利授权 |
| X11／逐字体自定义宽松条款 | 逐份保留原文及支持文档声明、名称宣传和图像关联商标条件，不按最近似标签删除额外条件 |
| MPL-2.0 | 分发可执行形式时须告知如何取得受覆盖文件及修改的源码，源码按MPL提供；独立较大作品不因此整体MPL；有专利条款及终止机制 |
| LGPL2.1 | 对实际捆绑库落实许可、对应源码及适用section6机制、替换／重链接和调试修改的反向工程权利；不能笼统认为任意上游URL就必然满足，也不自动要求公开全部独立业务代码 |
| GPL＋GCC运行库例外 | GPL本身允许商业收费；例外适用于规定的eligible compilation及Independent Modules组合，并非对任何运行库修改／分发的无条件豁免 |
| GPL／AGPL一般规则 | 记录版本及组合范围；AGPL另有修改程序网络交互的源码提供条件。本轮未确认候选链新增AGPL组件，不把一般规则写成产品已命中 |
| Microsoft专有再分发条款 | 依具体产品、授权和文件范围；不能从“开源Wheel携带”推出任意再分发权 |

依据包括实际35份许可证原文、[Apache2正文](https://www.apache.org/licenses/LICENSE-2.0)、[Mozilla MPL正文](https://www.mozilla.org/en-US/MPL/2.0/)及[官方FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)。GNU公开端点部分返回403，保留原响应；LGPL、GPL3和GCC例外文本可从实际Wheel已附材料复核，未将受阻请求写成成功。

## 8. 当前履约与商业分发判断

已验证的是**隔离包确实附带了哪些文本**，不是最终客户已经收到这些材料。没有最终商业发行物、NOTICE装配清单、MPL／LGPL对应源码获取机制、GCC例外适用链及Microsoft授权链的完整证据。

当前Tauri配置`bundle.active=false / resources=[]`，仅作为已有配置的只读观察；它不能证明所有发布方式都不含这些文件，也不代表完成安装包审查。[distribution-scope.json](../../oss/evidence/oss_01_2_r3/r3_03/distribution-scope.json)区分候选环境、生产23.0.1与未验证的交付物范围。

因此，**目前不具备“已通过商业分发合规验收”的条件**。即使未来补齐51字体的通知等义务，也仍须处理511项资产的权利缺口、Microsoft再分发材料、实际静态范围及源码／许可交付。R3-01构建来源与R3-02安全／闭包阻断同样不因许可调查而消失。

## 9. 风险矩阵与缺口

**最终权威审计投影为[license-risk-matrix-final.json](../../oss/evidence/oss_01_2_r3/r3_03/license-risk-matrix-final.json)**；第一版`license-risk-matrix.json`保留，不能用其中早期统计替代最终决定。每行含名称、版本或UNKNOWN、路径、SHA、许可／范围、来源、商用／再分发／NOTICE／源码／专利／商标义务、当前履约、风险和整改建议。

| 缺口 | 状态 | 后续需要 |
|---|---|---|
| 511字体的完整权利来源／许可范围 | UNKNOWN | 逐项有效授权，或另行批准替代／排除方案；不因年代推定公有领域 |
| 2个Microsoft DLL再分发权证据 | BLOCKED | 对应条款、发行链和适用条件；不冒用其他版本条款 |
| 47候选实际链接／版本／许可范围 | UNKNOWN | 精确构建SBOM、链接及patch记录；目前46份候选文本也不能关闭此项 |
| OpenSSL／curl有效版本及声明绑定 | UNKNOWN | 上游材料明确实际代码与许可范围 |
| MPL／LGPL／GCC例外的交付履约 | CONDITIONAL | 具体交付物、源码机制及最终EULA／重链接安排核验 |
| 51字体声明／商标条款履行 | CONDITIONAL | 最终材料保留并核查，不擅自清理原文件 |
| 全产品商业发行物和依赖范围 | BLOCKED | 另行授权的完整产品BOM及安装包履约审查 |

见[gap-matrix.json](../../oss/evidence/oss_01_2_r3/r3_03/gap-matrix.json)。本轮没有自动整改或创建正式产品NOTICE／源码承诺，风险矩阵不是新的业务授权数据库。

## 10. 实际检查、首次失败与验收标准

- L03-C01～C12：**12个唯一证据一致性／边界检查，12 PASS／0 FAIL**；不是12项法律认证或运行功能测试。[validation-first.json](../../oss/evidence/oss_01_2_r3/r3_03/validation-first.json)
- 受影响覆盖目录测试：**19 PASS／0 FAIL**；没有重复计入R2功能测试。[coverage-tests.xml](../../oss/evidence/oss_01_2_r3/r3_03/coverage-tests.xml)
- 首次字体解析：FAIL，明文头假设在ZIP封装TLF上触发IndexError；完整首错及初版脚本保留。修复仅限独立审计解析，在内存中有界读取，不改变571原件；独立复测成功。[首错](../../oss/evidence/oss_01_2_r3/r3_03/scan-assets-first-failure.json)、[复测](../../oss/evidence/oss_01_2_r3/r3_03/scan-assets-retest.log)
- 三个standard字体首次被保守记UNKNOWN，完整头部后段实际含BSD3全文；复核后为CONDITIONAL，没有新增PASS或降低标准。第一版保留。[manual-review-amendments.json](../../oss/evidence/oss_01_2_r3/r3_03/manual-review-amendments.json)
- 下载403、版本／路径404及重定向原响应保留；没有用最新软件LICENSE补缺，也没有删除失败请求。

| 验收要求 | 结论 |
|---|---|
| 571项及569组完整核对 | PASS，路径／SHA／归属未变 |
| 逐文件来源核验 | PASS（官方tag blob身份范围）；许可权利另判 |
| 34PE许可归属调查 | CONDITIONAL；32原代码范围、2 Microsoft分别处理 |
| Microsoft独立记录 | PASS（调查和阻断登记）；实际再分发资格BLOCKED |
| OpenSSL／curl版本化调查 | PASS（指定源码版本文本）；实际二进制适用范围UNKNOWN |
| 47候选逐项处理 | PASS（调查及登记）；不确认实际链接，许可范围UNKNOWN |
| 商用／源码／NOTICE／专利等义务区分 | PASS（识别／登记）；最终交付履约未验证 |
| 原始证据／首错／独立复核保留 | PASS，以交付摘要复核为准 |
| 目录覆盖、链接、生产及历史完整性 | 实际最终结果见final-integrity.json；不将报告成稿代替执行 |
| 商业分发与生产接管 | BLOCKED，未授权／未执行 |

实际命令、退出码及日志统一见[command-results.json](../../oss/evidence/oss_01_2_r3/r3_03/command-results.json)，公开来源状态及摘要见[source-verification-final.json](../../oss/evidence/oss_01_2_r3/r3_03/source-verification-final.json)。

## 11. 文件、目录与完整性

新增本报告、`prototypes/oss_01_2_r3_03/`的独立审计脚本和本轮证据；修改限原catalog／INDEX、features.json本轮文档映射及原生成器派生资料。沿用`SOURCE-OVERTURE`、`WORKSPACE-DEVELOPMENT`，159项业务功能状态不升级。不修改历史报告、650组件SBOM、571资产、原始LICENSE／NOTICE、生产依赖、锁、业务代码、数据库、Schema、API、Worker、UsageLedger、BusinessIngress、Single Owner、UNKNOWN或发送围栏。

所有新增文件用途／路径／SHA见[evidence-index.json](../../oss/evidence/oss_01_2_r3/r3_03/evidence-index.json)与[delivery-manifest.json](../../oss/evidence/oss_01_2_r3/r3_03/delivery-manifest.json)。共享活动目录的受控更新与不可变历史证据分开核验，不重签旧基线。Git分支／HEAD／暂存索引、保护组、89问题ID及23禁用来源的前后结果见[final-integrity.json](../../oss/evidence/oss_01_2_r3/r3_03/final-integrity.json)。

没有安装依赖或候选Wheel，没有执行候选PE、采集真实企业数据或正式业务写入；公开许可证HTTPS查询确实发生，不能说全任务网络请求为0。未暂存、提交、推送Git，所有前序未提交成果保留。

## 12. 停止点和负责人审阅事项

可提交本轮审计资料审阅；**不具备商业分发验收条件**。需决定的是未来如何取得缺失的字体权利、Microsoft授权链及实际原生材料，以及是否另行授权合规整改／最终交付物审查。此处是建议，不代表已经申请或接受许可。

R3-04可使用本轮最终矩阵及未解决问题作为未来输入，但必须等待负责人明确批准。**本轮完成后停止，不自动R3-04、不生产升级、不清理旧模块、不进行商业发布。**
