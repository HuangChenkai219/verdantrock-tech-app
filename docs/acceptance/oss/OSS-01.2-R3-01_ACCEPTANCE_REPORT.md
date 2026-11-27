# OSS-01.2-R3-01 正式验收报告

日期：2026-11-17（Asia/Shanghai）。名称：PyArrow Wheel官方构建来源追溯。根目录：`D:\Thoma\Codex files\verdantrock-tech-app`。分支`main`，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`。证据目录：[r3_01](../../oss/evidence/oss_01_2_r3/r3_01/)。

## 1. 最终结论

**本阶段调查、可行性评估和证据归档已完成；供应链验收部分通过，严格构建证明仍BLOCKED，生产替换不具备条件。** 发现并纠正R2/R3-00对嵌套注释标签的解释，找到同一Wheel的实际Crossbow运行和同哈希发布产物；没有将发行证明当作编译证明。历史报告和首次失败记录不覆盖。

| 缺口 | 本轮状态 | 判断依据 |
|---|---|---|
| P-01 固定Wheel与源码映射 | CONDITIONAL | 具体文件三处发布元数据一致，正式标签解引用等于内部git_id；原冻结的严格可信构建绑定仍受P-03阻断 |
| P-02 两个Git对象关系 | PASS | `dff77…`实际为RC注释tag，最终指向`9e5…`源码commit；不是两个不同源码commit |
| P-03 专属构建工作流与证明 | BLOCKED（严格C层） | 取得实际run／job／工作流／同哈希资产和2份release声明；未取得并独立验证build证明，精确镜像／依赖锁及编译日志不足 |
| P-04 可审计重建路线 | PASS（评估） | 说明工具链、材料、主机准备情况、成本及边界；实际编译、字节级复现NOT RUN |

配套：[构建来源报告](OSS-01.2-R3_BUILD_PROVENANCE_REPORT.md)、[重建路线评估](OSS-01.2-R3_BUILD_REPRODUCIBILITY_REPORT.md)。这不是R3全阶段统一验收，不关闭R3-02原生闭包或R3-03资产许可阻断。

## 2. 目标、范围与实际完成

已读取AGENTS及统一归档规范、R3-00报告／缺口矩阵、R2安全供应链和兼容决策及固定Wheel证据。复用历史SHA、构建元数据、SBOM和兼容结果，仅补查公开GitHub／Apache／PyPI的来源信息。

完成：类型化Git标签链、正确Compare、具体文件三处SHA／大小一致性、Apache发布PR到Crossbow的实际调用链、构建run和固定工作流、发布run、具体文件Attestation类型、PyPI Integrity负面结果、匿名日志访问结果及当前主机只读构建准备调查。

未执行：完整Arrow编译、新Wheel下载、生产安装、R2功能／CVE复测、GUI、真实Owner、真实Provider、原生闭包／571资产终审、新SBOM。无架构改造、无业务接口或配置变更。

## 3. 关键发现和原始证据

唯一文件：`pyarrow-26.0.1-cp314-cp314-win_amd64.whl`，SHA256 `492dc499097968e51cac46e03e0054c68dd3c5f39d75098343f5ad05ec79f7df`，29,757,743字节。

Git链：正式ref→`051ac1…`（tag）→`dff77…`（tag）→`9e5…`（commit）=Wheel内部git_id；原Compare的tag/commit类型混淆已解释。两层tag均未签名，不宣称签名验证。

实际构建：[Crossbow run41020409980](https://github.com/ursacomputing/crossbow/actions/runs/41020409980)，job123946205652；工作流固定提交`b65b1157e8cd8ca03a7889a2a7acb971d7df7e90`，checkout Apache RC1、cp314、windows-2022；上传资产SHA与PyPI／正式发行一致。最终[Apache发布run41605851838](https://github.com/apache/arrow/actions/runs/41605851838)只负责复制／发布，不能当作编译。

GitHub精确SHA端点取得两份`release/v0.2`声明，不是SLSA构建声明；独立验签NOT RUN。PyPI精确文件provenance404；匿名构建日志403；签名文件下载连接重置及连接器备用404均保留，不用失败查询证明上游永远不提供。

机器为8逻辑CPU、约15.84GiB内存／465GiB可用磁盘；当前PATH缺完整构建工具链。上游编译步骤194分钟不是本机测量，不为消除审计标签而开展全编译。官方Wheel仍为未来候选，当前生产替换暂缓。

## 4. 实际检查与结果

运行命令（从根目录）：

```powershell
./.venv/Scripts/python.exe -B prototypes/oss_01_2_r3_01/query_public.py
./.venv/Scripts/python.exe -X utf8 -B prototypes/oss_01_2_r3_01/query_build_log.py
./.venv/Scripts/python.exe -X utf8 -B prototypes/oss_01_2_r3_01/validate_evidence.py
./.venv/Scripts/python.exe -X utf8 -B prototypes/oss_01_2_r3_01/validate_evidence.py --output evidence-checks-retest.json
./.venv/Scripts/python.exe -B scripts/feature_coverage.py --inventory
./.venv/Scripts/python.exe -B tools/doc_archive/archive.py index
./.venv/Scripts/python.exe -B tools/doc_archive/archive.py check-location --summary
./.venv/Scripts/python.exe -B tools/doc_archive/task_documents.py check
./.venv/Scripts/python.exe -B -m pytest tests/test_feature_coverage.py -q --basetemp=<独立系统临时目录> --junitxml=<本轮证据目录>/coverage-tests.xml
./.venv/Scripts/python.exe -B scripts/feature_coverage.py --render
./.venv/Scripts/python.exe -B scripts/feature_coverage.py
```

公开请求脚本设置匿名访问、关闭环境凭据代理继承、限定官方域名和响应大小，只写本轮证据，不安装／构建。受限沙箱网络不能解析公开域名后，在已授权范围用本机网络获取公开资料；没有调用私人Token。连接器请求原文、错误、HTTP响应／SHA及时间见[来源索引](../../oss/evidence/oss_01_2_r3/r3_01/source-index.json)；不把连接器传输失败冒充上游404。

| 检查 | 首次／最终结果 | 范围 |
|---|---|---|
| R301-C01～C10，10个唯一证据一致性检查 | 首次9 PASS／1 FAIL；修正检查器输入层级后最终10 PASS／0 FAIL | C01初次把ref对象直接当tag对象，缺少一层；修正为读取现存外层tag再解引用，不改上游／历史证据 |
| 功能、资源性能、CVE行为 | NOT RUN | R2历史结果不重复计数 |
| 完整编译、Wheel字节复现、签名链验证 | NOT RUN | 未安装额外构建或验证工具 |
| 构建日志／完整build证明 | BLOCKED | 匿名日志403，未取得合适的独立build证明 |
| 受影响覆盖测试 | 19 PASS／0 FAIL | coverage-tests.xml；不是重跑R2功能测试 |
| 覆盖生成门禁 | 首次BLOCKED：新增INDEX内容尚未逐项更新需求指纹；复核仅更新该活动索引及本轮报告映射，独立复测结果见coverage-render-retest.log、coverage-check.log | 首次coverage-render.log保留，不放宽检查 |
| 报告位置／任务位置 | PASS；目录外报告及任务MD为0 | report-location.log、task-location.log；最终链接及完整性见final-integrity.json |

首次[evidence-checks.json](../../oss/evidence/oss_01_2_r3/r3_01/evidence-checks.json)和独立[复核记录](../../oss/evidence/oss_01_2_r3/r3_01/evidence-checks-retest.json)均保留，复核不是额外10项独立测试。过程中编码默认GBK读取JSON失败、连接器不支持端点、下载失败均未改变业务文件；改用显式UTF8或已保存响应，不删除首次失败文件。完整执行命令／退出码见[本轮命令日志](../../oss/evidence/oss_01_2_r3/r3_01/command-results.json)。

## 5. 验收标准逐项核对

| 要求 | 结果 |
|---|---|
| 同一具体Wheel身份、来源、SHA及元数据 | PASS（公开记录一致性）；不重复下载已验证Wheel |
| 两个Git对象真实关系 | PASS；历史错误解释由补充报告纠正，不改历史结论 |
| 专属源码／工作流／构建运行／资产 | PASS（公开记录链）；严格独立构建证明仍BLOCKED |
| 所获证明类型和未获证据明确 | PASS（审计记录）；验签本身NOT RUN |
| 可审计重建成本评估 | PASS；实际编译NOT RUN，无新工具安装 |
| 不降低原安全门禁、五个风险轴分开 | PASS（文档与操作边界）；不等于全范围安全通过 |
| 历史及生产保护、文档／索引核验 | 以final-integrity.json实际结果为准；任何非预期漂移不计通过 |

## 6. 文件、数据库、API、配置和Git

新增三份MD均在`docs/acceptance/oss/`；新增3个独立审计脚本于`prototypes/oss_01_2_r3_01/`，以及`docs/oss/evidence/oss_01_2_r3/r3_01/`的查询、声明、基线、检查及摘要证据。全部新增／修改文件与SHA见[交付清单](../../oss/evidence/oss_01_2_r3/r3_01/delivery-manifest.json)。没有删除、移动旧文件。

仅修改原catalog/INDEX、features.json中的本轮文档登记和原生成器派生资料；受影响映射ID为`SOURCE-OVERTURE`、`WORKSPACE-DEVELOPMENT`，159项业务功能状态不升级。数据库、API、Schema、生产依赖、锁、`pyarrow>=18,<24`、Worker、唯一UsageLedger、BusinessIngress、Single Owner、UNKNOWN和发送围栏均不改。

首次Git读取为main/da99f8f、干净、暂存为空。长时摘要脚本结束时保存的baseline.status_before已包含本轮早期connector证据，因此该字段不应解释为前序遗留未提交文件；3041份原有文件集合及Git已提交状态用于对比。R3-00的旧HEAD及大量归档变更属于提交前历史，现已进入负责人授权的da99f8f提交，不重置、不清理。

最终Git、索引SHA、原文件差异、499／39／31／3保护组、生产PyArrow23.0.1的756文件、R2清单146项、R3-00清单12项、问题／候选来源状态见[final-integrity.json](../../oss/evidence/oss_01_2_r3/r3_01/final-integrity.json)。不执行Git暂存、提交或推送。公开技术资料HTTPS请求已发生，不能称所有网络请求为零；真实Provider、真实采集及正式业务写入为零。

## 7. 未完成、负责人决定和停止点

BLOCKED：严格构建证明、实际镜像digest／完整依赖解算日志、完整原生闭包和资产许可终审、生产替换。NOT RUN：独立签名链验证、完整重建、新功能／GUI／生产测试、R3-02～04。未发现新的具体源码／Wheel哈希冲突；缺少证明不能推导“安全零风险”。

若后续考虑风险接受，须负责人明确评审精确公开构建链与缺少独立编译证明的差异，不能自动降低标准。下一阶段可接收已定位的实际源码、构建运行和现有缺证清单，**须另行批准才执行R3-02**。生产23.0.1及原约束不变，本阶段完成后停止。
