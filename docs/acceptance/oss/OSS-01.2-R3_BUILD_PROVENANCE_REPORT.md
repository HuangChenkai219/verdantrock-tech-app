# OSS-01.2-R3 构建来源追溯报告（R3-01）

日期：2026-11-17，Asia/Shanghai。任务：OSS-01.2-R3-01。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`；分支`main`，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`。本文件只记录R3-01，不代表R3全阶段通过。

## 1. 结论和证据层级

已取得具体Wheel的官方发布身份、正确的源码标签链、专属Crossbow构建运行、不可变工作流及同哈希构建资产。**R2所称的“两个源码提交不同”实际是Git对象类型误判：`dff77…`是注释标签，不是源码提交。** 本报告补充纠正这一解释，R2、R3-00原文和首次404记录保留。

| 层级 | 本轮结果 | 证据边界 |
|---|---|---|
| A：官方渠道发布了具体文件 | PASS（公开元数据一致性） | PyPI、Apache Arrow GitHub Release和Crossbow资产文件名、大小、SHA256一致；不等于独立数字签名验证 |
| B：具体源码及专属构建过程可定位 | PASS（公开记录） | 正式标签最终指向Wheel内部git_id；定位到实际Windows cp314运行及其工作流，不再只有通用模板 |
| C：可信构建身份／源码／二进制的独立可验证证明 | BLOCKED（当前严格准入） | 公开记录能串联，但没有取得并独立验证绑定编译过程的SLSA等证明；实际镜像digest、完整依赖解算及构建日志不足 |

不能把A、B的证据强度扩大为C。缺失C不自动证明官方包不安全；也不自动放宽现行准入标准。

## 2. P-01：固定文件身份和源码映射 — CONDITIONAL

本轮始终针对同一个文件，没有混用cp314t、其他平台或包级版本：

| 字段 | 值 |
|---|---|
| 文件 | `pyarrow-26.0.1-cp314-cp314-win_amd64.whl` |
| 大小 | 29,757,743字节 |
| SHA256 | `492dc499097968e51cac46e03e0054c68dd3c5f39d75098343f5ad05ec79f7df` |
| PyPI上传时间 | 2026-11-03T10:52:35.061648Z |
| Arrow最终Release / asset | `432454852 / 704941188` |
| Crossbow构建Release / asset | `428931270 / 691838299` |
| R2 Wheel内部构建信息 | C++26.0.1、MSVC19.44.35229.0、release、python-wheel-windows、git_id=`9e5d6978e9acf372cc989aaaf94e863fe8582c90` |

公开元数据：[PyPI固定版本JSON](https://pypi.org/pypi/pyarrow/26.0.1/json)、[Arrow正式发行](https://github.com/apache/arrow/releases/tag/apache-arrow-26.0.1)、[Crossbow具体产物](https://github.com/ursacomputing/crossbow/releases/tag/release-26.0.1-rc1-0-github-wheel-windows-cp314-cp314-amd64)。下载URL及元数据原文见[查询索引](../../oss/evidence/oss_01_2_r3/r3_01/source-index.json)。当前文件哈希比对复用R2/R3-00已验证缓存，不重复下载或重哈希Wheel。

源码归档目录为[Apache正式源码目录](https://downloads.apache.org/arrow/arrow-26.0.1/)，其中列出`apache-arrow-26.0.1.tar.gz`及asc/sha256/sha512。此目录本轮读取成功，源码归档本体未下载、未验签。官方[26.0.1发行记录](https://arrow.apache.org/release/26.0.1.html)确认版本身份，不能单独证明Wheel的编译材料。

固定文件身份及公开源码映射已验证，但P-01原冻结关闭条件还要求可信构建绑定；该部分仍受P-03阻断，因此P-01为CONDITIONAL，不宣告严格准入缺口全部关闭。

## 3. P-02：Git对象关系 — PASS

完整链路：

```text
refs/tags/apache-arrow-26.0.1
  → 051ac1edd1d2dcaa2d5dddabdda6986f91093785  [tag]
  → dff77c5d4dced6be5209a6299b7cebe6131125e3 [tag: apache-arrow-26.0.1-rc1]
  → 9e5d6978e9acf372cc989aaaf94e863fe8582c90 [commit]
  = R2固定Wheel的cpp_build_info.git_id
```

证据：[正式ref](https://api.github.com/repos/apache/arrow/git/ref/tags/apache-arrow-26.0.1)、[外层标签对象](https://api.github.com/repos/apache/arrow/git/tags/051ac1edd1d2dcaa2d5dddabdda6986f91093785)、[RC标签对象](https://api.github.com/repos/apache/arrow/git/tags/dff77c5d4dced6be5209a6299b7cebe6131125e3)、[实际源码提交](https://github.com/apache/arrow/commit/9e5d6978e9acf372cc989aaaf94e863fe8582c90)。外层对象复用摘要已验证的R2原始响应，当前ref和内层对象本轮重新获取；没有依靠文件名猜测。

正式源码中的[post-01-tag.sh](https://github.com/apache/arrow/blob/9e5d6978e9acf372cc989aaaf94e863fe8582c90/dev/release/post-01-tag.sh)明确用注释tag指向RC tag，解释了这种嵌套结构。两层标签API均标记`verification.verified=false / unsigned`，本报告不声称Git标签签名已通过。

用真正commit与命名正式tag比较返回200、`identical`、ahead/behind/total_commits均0。把`dff77…`作为commit请求返回404。这提供了原Compare 404的可验证解释：输入把tag对象当成commit。无法还原历史服务器所有行为，但不再有两个不同源码提交需要寻找祖先／Cherry-pick关系。`9e5…`提交消息是版本更新，本次对象差异本身不是额外安全补丁差异；不重跑R2的CVE验证。

原始响应：[正式ref](../../oss/evidence/oss_01_2_r3/r3_01/tag-final-current-payload.json)、[R2外层tag](../../oss/evidence/oss_01_2_r2/release-tag-dereferenced.json)、[内层tag](../../oss/evidence/oss_01_2_r3/r3_01/initial-0-payload.json)、[正确Compare](../../oss/evidence/oss_01_2_r3/r3_01/compare-correct-ref.body)、[错误类型404](../../oss/evidence/oss_01_2_r3/r3_01/wrong-object-as-commit.body)。原`source-binding-gap.json`及R3-00矩阵不改。

## 4. P-03：专属构建、发行与证明 — BLOCKED（严格C层）

### 4.1 找到的实际构建记录

[Apache发布验证PR55327](https://github.com/apache/arrow/pull/55327)的官方自动化评论将RC版本关联到`ursacomputing/crossbow`队列；这是由Apache发布流程链接的外部构建仓库，不把其组织名等同Apache所有权。具体记录：

| 项目 | 证据 |
|---|---|
| Windows Wheel构建run | [41020409980](https://github.com/ursacomputing/crossbow/actions/runs/41020409980)，success |
| 构建job | [123946205652](https://github.com/ursacomputing/crossbow/actions/runs/41020409980/job/123946205652)，Build wheel for Windows，success |
| 队列分支 | `release-26.0.1-rc1-0-github-wheel-windows-cp314-cp314-amd64` |
| 固定工作流提交 | `b65b1157e8cd8ca03a7889a2a7acb971d7df7e90`，属于Crossbow工作流仓库，不能与Arrow源码提交混淆 |
| 实际工作流 | [.github/workflows/crossbow.yml](https://github.com/ursacomputing/crossbow/blob/b65b1157e8cd8ca03a7889a2a7acb971d7df7e90/.github/workflows/crossbow.yml) |
| Arrow checkout | `apache/arrow @ apache-arrow-26.0.1-rc1`，按上文解引用为`9e5…` |
| ABI／runner | PYTHON=3.14、PYTHON_ABI_TAG=cp314；windows-2022 |
| Archery控制进程 | setup-python=3.12；它不是目标Wheel的Python ABI |
| 编译步骤时间 | 2026-10-30 07:30:55Z至10:44:55Z；194分钟；是上游步骤记录，不是本机性能测试 |
| 测试步骤时间 | 10:44:59Z至11:03:19Z；上游success，不累计为本项目新测试 |
| 工作流产物 | artifact `12971640682`，名wheel，ZIP digest `041fe8439871fc72a6c86b112546f4752100ad112c30dd9fb5bffaff775a33ae`；不是Wheel哈希 |
| 上传的Crossbow Release Wheel | asset691838299，精确文件SHA256与PyPI/正式发行一致 |

工作流拉取或回退本地构建`python-wheel-windows-vs2022`镜像，并设置`SETUPTOOLS_SCM_PRETEND_VERSION=26.0.1`。使用的实际镜像digest、缓存命中、SDK精确补丁及依赖解算不能仅由工作流默认值推断。MSVC19.44.35229.0为R2 Wheel自述，尚无原始编译日志独立交叉证明。

最终Apache发行另有[run41605851838](https://github.com/apache/arrow/actions/runs/41605851838)，源码head为`9e5…`，job名Publish。该流程下载RC发行资产再创建正式Release，不是Windows编译运行。`post-09-python.sh`说明从Release上传PyPI的既定流程，但脚本文本不能代替本次实际上传的独立构建证明。

原始记录：[构建run](../../oss/evidence/oss_01_2_r3/r3_01/connector-wheel-build-run.json)、[jobs](../../oss/evidence/oss_01_2_r3/r3_01/connector-wheel-build-jobs.json)、[工作流](../../oss/evidence/oss_01_2_r3/r3_01/wheel-specific-workflow.txt)、[构建资产](../../oss/evidence/oss_01_2_r3/r3_01/connector-crossbow-release.json)、[制品容器元数据](../../oss/evidence/oss_01_2_r3/r3_01/connector-wheel-build-artifacts.json)。没有下载制品ZIP或重新下载Wheel。

### 4.2 发行证明不等于编译证明

对该SHA256的GitHub Attestations端点返回两份包含精确文件名／哈希的Sigstore bundle，分别关联正式和RC1 Release；predicateType均为`https://in-toto.io/attestation/release/v0.2`。这不是SLSA build predicate。已保存bundle、解码声明和摘要；**独立证书链／签名／透明日志验证NOT RUN**，不能因为存在证书就写验签PASS。[声明摘要](../../oss/evidence/oss_01_2_r3/r3_01/attestation-summary.json)明确保留这一限制。

PyPI该具体Wheel的Integrity API返回404及“No provenance available”，与GitHub存在release声明并不矛盾：发布方和证明类型不同。参见[PyPI Integrity API](https://docs.pypi.org/api/integrity/)。PyPI旧`has_sig=false`字段也不能证明所有渠道都没有签名。

正式Release元数据列出Wheel `.asc`和`.sha512`。匿名浏览器下载连接被重置，连接器备用入口返回404；不据此断言文件不存在。Apache KEYS获取成功，但因未取得签名正文，本轮没有GPG验证。两层Git tag未签名也不等于Wheel没有独立签名。

### 4.3 有界调查后的缺证清单

| 缺失 | 实际查询结果 | 结论／下一种办法 |
|---|---|---|
| 具体编译日志 | 连接器不支持log下载子端点；匿名REST返回403“Must have admin rights to Repository” | BLOCKED；仅公开渠道不足，不索取私人Token或管理员权限 |
| 构建签名证明 | Apache仓库精确SHA查询得到2份release predicate；未取得并验证build predicate | BLOCKED；可请求上游提供此Wheel的SLSA／构建SBOM、镜像digest及依赖锁 |
| PyPI文件证明 | 精确文件Integrity端点404 | 保留404，不无限重试，不推断永久不存在 |
| 独立release签名校验 | bundle已保存；gh不在当前PATH；未安装工具，asc未取得 | NOT RUN；后续如有必要在专用审计环境验证已保存bundle，不能因此直接关闭构建闭包 |
| 原生静态材料 | 没有精确链接／完整依赖解算日志 | 移交R3-02，源码默认版本不充当实际链接版本 |

本阶段没有发现新的Wheel哈希不一致、源码提交不一致或ABI混淆。缺证属于保证程度不足，不能写成发现恶意构建；也不能写成全部安全通过。

## 5. 风险、建议及下一阶段输入

| 判断轴 | 当前判断 |
|---|---|
| 发行真实性 | 三处官方／官方流程关联渠道元数据一致，有限范围PASS；独立签名验证另列NOT RUN |
| 构建可追溯性 | 源码和专属运行链显著补全；严格C层仍BLOCKED |
| 已知漏洞 | 复用R2目标CVE行为结果，本轮未做新CVE全面扫描；原生完整审查仍BLOCKED |
| 项目兼容 | R2指定离线调用测试是历史证据；本轮功能／全应用／GUI测试NOT RUN |
| 长期维护 | 优先官方Wheel的固定版本／固定哈希、公告跟踪；不为消除状态而立即自建整套Arrow发行流水线 |

建议：保留“官方Wheel为未来候选”的CONDITIONAL结论，当前生产替换仍BLOCKED。负责人将来可单独评审是否接受“有精确公开构建链、缺少独立构建证明”的残余风险；本轮没有作风险接受决定，也没有修改安全关闭条件。即使接受该风险，R3-02／03的原生版本、CVE、许可证仍须分别处理。

R3-02输入已明确：精确Wheel身份；Arrow源码`9e5…`；Crossbow工作流`b65b…`；run41020409980/job123946205652；vcpkg静态MD构建路径；R2的MSVC自述；未取得镜像digest／实际依赖锁的缺口；既有68 PE及Windows导入清单。不得把模板中的默认依赖版本直接填成实际二进制版本。不启动R3-02。

完整性、检查数量、文件变化及Git结果见[本轮验收](OSS-01.2-R3-01_ACCEPTANCE_REPORT.md)和[最终核验JSON](../../oss/evidence/oss_01_2_r3/r3_01/final-integrity.json)。
