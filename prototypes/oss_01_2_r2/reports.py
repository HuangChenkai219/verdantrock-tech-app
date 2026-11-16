"""Render R2-only MD reports from actual isolated evidence; preserve prior reports."""
from pathlib import Path
import json,platform,os
import psutil
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r2';DOC=ROOT/'docs/acceptance/oss'
def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
def link(name):return f'[{name}](../../oss/evidence/oss_01_2_r2/{name})'
def main():
    r=read('results-summary.json');b=read('baseline.json');w=read('fixed-selection.json')['wheel'];perf={v:read(v+'-first/performance.json') for v in ['baseline','fixed']};sbom=read('sbom-final-validation.json')
    machine={'python':b['python'],'platform':b['platform'],'processor':platform.processor(),'logical_cpus':os.cpu_count(),'physical_memory_bytes':psutil.virtual_memory().total,'baseline_node':b['node'],'baseline_rust':b['rust'],'measurement_scope':'Windows native console; no GUI/installer/OS firewall/performance isolation certification'}
    (OUT/'machine.json').write_text(json.dumps(machine,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    head='任务：OSS-01.2-R2。日期：2026-11-16（Asia/Shanghai）。工作区：`D:\\Thoma\\Codex files\\verdantrock-tech-app`。分支/HEAD：`'+b['branch']+' / '+b['head']+'`。本轮为隔离补验，不是生产升级。\n\n'
    bottom='\n\n数据库/API/Schema/Worker/UsageLedger/BusinessIngress/Single Owner/UNKNOWN/发送围栏及生产依赖未修改；无真实Provider、企业线索采集、业务写入、Owner登记、Git提交或推送。公开包、公告及漏洞元数据准备使用HTTPS，不能称全任务外部请求为0。历史OSS-01.2/R1结论与首次失败保留。不自动进入下一阶段。\n'
    func='\n'.join(f"| {c['id']} | {c['title']} | {c['baseline']} | {c['fixed']} |" for c in r['functional_cases'])
    sec='\n'.join(f"| {c['id']} | {c['title']} | {c['status']} | {c['evidence']} |" for c in r['security_checks'])
    performance='\n'.join(f"| {v} / {engine} | {d['median_seconds']:.4f} | {d['median_cpu_seconds']:.4f} | {d['peak_working_set_bytes']/1048576:.2f} |" for v,j in perf.items() for engine,d in j['summary'].items())
    test='''# OSS-01.2-R2 测试报告

'''+head+'''## 实际执行与去重

18个唯一功能ID，各对照23.0.1与26.0.1两种配置，最终36个配置执行通过；不是36项不同业务能力。原版本首次17 PASS/1 FAIL，R2-F17因三列样本不符合旧Adapter完整Schema而正确拒绝。保留baseline-first全部原件，改用前轮现存extended-v1合成文件复测通过；同时保留缺字段必须拒绝断言。固定版首次18 PASS/0 FAIL。两侧后补F17模块来源记录只是定向复测，不累计新ID。另有2个跨版本/约束检查，及9项安全检查（6 PASS、3 BLOCKED）。不把R1的18项计入本轮。

| ID | 实际检查 | 23.0.1最终 | 26.0.1 |
|---|---|---|---|
'''+func+r'''

实际命令（从项目根运行，长输出存独立日志）：

```powershell
.\.pytest-tmp\oss-01-2-r2\env-baseline\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name baseline-first
.\.pytest-tmp\oss-01-2-r2\env-baseline\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name baseline-fixture-retest --only R2-F17
.\.pytest-tmp\oss-01-2-r2\env-fixed\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name fixed-first
.\.pytest-tmp\oss-01-2-r2\env-baseline\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name baseline-project-evidence --only R2-F17
.\.pytest-tmp\oss-01-2-r2\env-fixed\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name fixed-project-evidence --only R2-F17
```

## 相同输入与兼容边界

R1官方2026-10-21.0 divisions子样本直接复制，未新下载真实数据。11553行、21列、GeoParquet1.1.0、Point WKB；源文件的crs缺省按OGC:CRS84解释。不是places企业数据，不证明UEN、行业准入或CRM映射。'''+link('sample-provenance.json')+'''保留父对象URL、原获取行组方式、许可及实际子样本SHA；父对象完整SHA原未知，不补造。

R2-X01实际核对两版本全字段输出digest、bbox/国家过滤及原项目selector/adapter的输出digest一致。R2-X02实际检测修复版与原pyarrow>=18,<24冲突，预期拒绝成立；不是当前生产依赖解算已通过。

R2-F17直接运行原select_local_records和OvertureAdapter，只替换本地I/O接缝。为原项目的Pydantic/Requests等依赖只读追加原.venv路径，候选Arrow已先从R2环境加载并校验路径。实际借用模块和SHA另存两侧project-evidence/results.json。这不是整项目干净环境安装或全量业务/API兼容验收；SDK基准SBOM十包也不等于整项目SBOM。

SDK严格bbox与项目包含边界的差异仍被检测，不能不加适配就替换；DuckDB维持enable_geoparquet_conversion=false，显式保留geo/CRS映射，关闭外部访问及扩展自动安装。

## 资源与性能

'''+link('machine.json')+'''。同一CPython3.14.5、Windows x64和相同导入；实际样本重复16倍（184848行），不宣称是新增独立官方观测。每个引擎4个子进程样本，首轮warmup不计中位，余3轮计中位。未清OS缓存，准备工作和机器后台负载未做严格隔离；下表只描述本轮观察，不能推导普遍性能倍数。

| 环境/引擎 | 中位秒 | CPU中位秒 | 进程峰值MiB |
|---|---:|---:|---:|
'''+performance+'''

DuckDB缓冲上限128MB、1线程；PyArrow扫描批512、两种readahead均1。768MiB是实测验收阈值，不是OS硬内存上限。并发独立读取和exit73后重开通过，输入SHA不变；这是无状态文件读取恢复，不是重新验收Worker检查点。

## 安全检查

| ID | 检查 | 状态 | 证据（本轮目录） |
|---|---|---|---|
'''+sec+'''

运行测试中禁止Python网络/SQLite/非白名单子进程，DuckDB禁止远程读/扩展，SDK仅接入固定本地数据集。没有全机原生网络抓包或OS防火墙证明，原生/全机未测流量为未知，不写成零。'''+link('measurement-qualifications.json')+'''

首次基线命令工具缺失、沙箱DNS失败、raw地址复位、审计工具获取首次失败、稀疏fixture失败、源提交比较404均单独保留。格式/模块来源补录不覆盖原日志。完整汇总见'''+link('results-summary.json')+'''。GB级数据、真实企业places、多平台、GUI、真实传输接管、生产全量业务测试均NOT RUN。
'''+bottom
    security='''# OSS-01.2-R2 安全与原生供应链报告

'''+head+'''## 修复版本证据

官方[Apache安全公告](https://security.apache.org/projects/arrow/CVE-2026-92287.cve.json)与[CVE官方记录](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/92xxx/CVE-2026-92287.json)确认PyArrow>=8,<26受影响，26.0.0开始默认禁用文件控制KMS URL转发。CNA moderate与CISA-ADP CVSS8.1 HIGH同时保留，不互相覆盖。

本轮选择[26.0.1正式补丁版](https://arrow.apache.org/release/26.0.1.html)（2026-11-03），不是自行构建Alpha/Beta。'''+f"Windows cp314 Wheel为`{w['filename']}`，{w['size']}字节，SHA256 `{w['digests']['sha256']}`。"+'''下载来自官方PyPI元数据所列files.pythonhosted.org，哈希一致；不等于已经证明所有静态组件来源。

R2-F18使用无令牌、无网络的合成KmsClient实际加密/解密：23.0.1回调收到fixture.invalid文件内URL；26.0.1的read_kms_url=False，回调为DEFAULT，无文件URL。目标CVE默认行为修复已经动态验证。没有执行真实KMS、令牌泄露或攻击请求。若未来显式启用read_kms_url=True仍须应用校验主机，不能将修复解释成任意不可信加密文件均安全。

官方其他公告逐项记录：CVE-2026-25087由23.0.1修复，当前26.0.1不在其范围；Arrow Rust独立crates公告不能套用为PyArrow C++命中或清除。未新增Arrow Rust crate。原生产23.0.1仍未升级，R1历史安全FAIL不被本轮隔离通过改写。

## 扫描边界

公开OSV querybatch和实际pip-audit2.10.1均查询10个固定SDK基础运行包，结果无已知条目；'''+link('pip-audit-command.json')+'''记录真实命令/exit0。扫描器不是唯一依据。Python包查询不能覆盖全部静态C/C++/Rust代码、OS库和字体资产。未知原生CVE数量不填0。

准备脚本Requests.trust_env=False、无跳转、固定公开主机，未装配或读取生产凭据；pip-audit使用空白独立HOME/cache及筛选环境。没有宣称整台电脑无凭据或完成全机流量取证。

## 原生与资产审查

- pefile2024.8.26实际解析68个PE文件（DLL/PYD/PE），登记SHA、架构、普通及延迟导入和版本资源；不仅按文件扩展名识别。
- 54个直接导入名：37项找到单文件、3项多候选、14项Windows API-set契约。记录Python/System32原文件摘要和PE版本资源，但没有将静态路径搜索当作真实Windows Loader轨迹或完整OS供应链签名验证。
- Arrow运行API确认C++26.0.1、MSVC19.44、release构建与可用压缩codec。47条上游源码默认第三方版本单独登记，**不冒充实际Wheel静态链接版本**。
- 571项附带字体/资源文件逐项记录摘要及许可头。包MIT、Apache等声明不能自动证明每个字体的独立来源和授权。
- Shapely附带GEOS3.14.1运行版本与LGPL-2.1-or-later义务单列；NumPy复合许可、orjson MPL-2.0 AND (Apache-2.0 OR MIT)、tqdm MPL-2.0 AND MIT、DuckDB实验Spark Apache子树均保留。

### 新发现：源码与构建绑定缺口

Wheel.cpp_build_info显示git_id=9e5d6978e9acf372cc989aaaf94e863fe8582c90、git_description=apache-arrow-26.0.1-rc1；正式注释标签解引用提交为dff77c5d4dced6be5209a6299b7cebe6131125e3。官方提交比较首次404，无法进一步证明两者关系。'''+link('source-binding-gap.json')+'''。这不推断Wheel恶意，也不把官方稳定包改称开发发行；但完整来源构建证明明确BLOCKED。不能用26.0.1源码defaults填补所有二进制实际版本。

上游Windows构建模板依赖外部容器镜像/缓存；本轮没有取得与该Wheel绑定的可信完整构建SBOM及静态版本证明。完整原生闭包、原生漏洞终审、全部资产许可终审均BLOCKED。

## SBOM

[OSS-01.2-R2_SBOM.cdx.json](OSS-01.2-R2_SBOM.cdx.json)：CycloneDX1.6，650组件（10个基础运行包、68个PE、571项非代码资产、GEOS1项），记录固定版本、来源、SHA、许可表达式、依赖边和CVE已修复适用性。原79组件初稿保留sbom-draft.cdx.json；扩展后为version2。官方JSON Schema、完整引用及cyclonedx-python-lib模型验证PASS。

模型通过仅说明结构合法。未知静态版本/许可证不编造；不是完整可信构建证明。审计工具六包闭包和前轮scanner环境另有工具依赖清单；F17借用的原项目模块单独记录，不把SDK基础SBOM当成整项目或审计工具全量SBOM。工具原生链同样不能宣称全部获安全许可。

| 安全范围 | 最终结论 |
|---|---|
| 目标CVE默认行为/版本边界验证 | PASS |
| 固定包、基础Python闭包、包声明许可与NOTICE登记 | PASS（限登记/校验范围） |
| 执行过的OSV/pip-audit | PASS（查询确实执行，不表示全局无漏洞） |
| 完整原生静态闭包、实际链接版本与原生CVE | BLOCKED |
| 全部字体/资源及原生第三方许可终审 | BLOCKED |
| 精确源码—Wheel构建映射 | BLOCKED |
| 生产依赖替换及分发 | BLOCKED，未授权 |
'''+bottom
    decision='''# OSS-01.2-R2 兼容性与生产替代决策

'''+head+'''## 六类验收分开判断

| 类别 | 结论 | 适用范围 |
|---|---|---|
| 技术功能 | PASS | 真实公开divisions、合成类型/边界、原读取代码，18ID两种版本 |
| 版本兼容 | PASS（离线指定调用） | Python3.14.5/x64、Arrow26.0.1、DuckDB1.5.6、SDK2.1.1；不等于生产约束允许或全应用通过 |
| 安全漏洞验证 | PASS（目标CVE） | 默认行为修复及公开包查询；完整原生CVE仍BLOCKED |
| 原生供应链 | BLOCKED | 静态版本、精确构建来源及OS完整闭包不足 |
| 许可证 | BLOCKED（全面终审） | 声明SPDX/NOTICE登记PASS，独立资产/静态义务不足 |
| 生产替换资格 | BLOCKED | 本轮未获生产升级授权，且上述阻断仍在 |

## 组件决策

| 组件 | 唯一决策 | 建议与限制 |
|---|---|---|
| PyArrow26.0.1 | CONDITIONAL | 候选离线明文读取/列投影/WKB通过；未来需单独批准调整pyarrow<24及完成供应链终审。保持加密KMS默认禁读文件URL，不直接广开不可信文件。 |
| DuckDB1.5.6 | CONDITIONAL | 复杂SQL、聚合备选，非必选纯扫描替换。锁定WKB模式、外部访问关闭、元数据显式映射，保留原治理。 |
| OvertureMaps2.1.1 | CONDITIONAL | 复用本地Reader/Writer能力；SDK严格bbox、自动STAC、重试/网络不能直接接管现有受控来源和发送。 |
| Windows原生依赖 | BLOCKED | 完整实际链接版本/许可/CVE与可信构建证明不足。 |

## 负责人问题逐项回答

1. **CVE-2026-92287修复版已验证：是，限26.0.1默认KMS URL转发行为。** 原版本仍受影响，历史结论不改。
2. **兼容当前项目：选定读取函数、真实divisions及合成places投影已通过。** 整项目干净安装、所有业务API、GUI及生产端到端NOT RUN；不作全部兼容承诺。
3. **未来要调整pyarrow<24：需要独立批准。** 当前约束确实排除26.0.1。本轮不改约束/锁；未来可评审26.x有界维护线，而不是无上限解除版本控制。
4. **完整原生供应链完成：否，BLOCKED。** 精确构建来源、静态版本、全部资产许可与原生CVE覆盖不足。
5. **能否进入生产替换：不能。** 目前只能提交离线技术证据，先解决阻断再另行批准接管。
6. **仍需条件：** 取得可绑定Wheel的构建/SBOM证明或可审核重建产物；完成静态依赖和附带资产许可/CVE；评审生产依赖解算、项目回归及原受控I/O适配。不得为此绕过原Worker/Owner/UsageLedger/UNKNOWN/BusinessIngress。

## 未来代码取舍

保留OvertureAdapter及local_locator的来源/大小/哈希/范围/身份和业务映射规则。可在后续批准任务中减少重复的Parquet读取、投影、通用SQL/格式Writer代码；本轮没有生产接管、没有删除旧目录/API/依赖。官方SDK不能接管来源权利、UEN、行业准入、唯一账本和发送围栏。

本轮观察到新版本读取更快且峰值略低，但未进行受控全机性能隔离或GB级实测，不能据此许诺长期加速倍数或节约人月。下一步应是针对已列阻断的证据补全评审，不自动启动OSS-01.3或生产替换。
'''+bottom
    implementation='''# OSS-01.2-R2 实施报告

'''+head+'''## 实际工作

1. 新建独立R2基线，冻结2881份既存项目文件及原PyArrow环境文件，沿已批准文档迁移证明核对499/39/31/3保护组；保存原分支/HEAD/暂存区。首次可选工具PATH读取失败保留，改为明确NOT RUN，不伪造Rust版本。
2. 核实Apache/CVE/PyPI，下载26.0.1 cp314 Windows稳定Wheel并验SHA；复用R1固定其他九包及旧23.0.1 Wheel，全部只复制到R2。
3. 独立env-baseline/env-fixed/env-tools，pip以--isolated、--no-index、--no-cache-dir、--no-compile、--require-hashes安装；不修改生产.venv或约束。
4. 复用R1真实公开行政区样本和既存合成样本，重新执行18项两版本比较、原项目两条读取调用和无网络KMS默认行为对照。
5. 用pefile、官方版本源码、许可证、OSV及pip-audit开展审查。维护包、PE/延迟导入、非代码资产、静态未知及直接Windows依赖清单。
6. 新CycloneDX SBOM及官方Schema/模型验证；保留初稿、所有首次失败和独立复测。

架构变化：**无生产架构变化**。新增仅prototypes/oss_01_2_r2、.pytest-tmp/oss-01-2-r2与docs/oss/evidence/oss_01_2_r2；五份MD均在docs/acceptance/oss。catalog和INDEX按原生成器同步；features.json仅登记本轮需求/证据文档，159项业务能力/权限状态不升级。原型不被API/Worker加载。

## 代码/数据位置与命令

'''+link('commands.json')+'''记已执行命令及版本、首次失败/复测。主要脚本：acquire.py（固定公开获取）、acquire_tools.py（审计工具独立重试）、security_sources.py（官方API备用来源）、validate.py（新运行测试）、supply_chain.py（基础清单）、enrich_sbom.py（资产/模型校验）、native_runtime.py（静态直接依赖）、summarize.py（证据汇总）、reports.py（报告）。

raw地址连接复位保留到source-acquisition-errors.json，官方API备用成功不删除初次日志；审计工具获取第一次连接失败保留acquisition-first.log，随后tools-retry独立成功。源提交比较404不猜测原因。

## 文件、数据库与配置

无已有业务文件删除/覆盖。无业务数据库打开、迁移、写入；无Schema/API/授权/预算/来源/正式依赖锁改动；R1所有旧原型与日志保留。实际新文件、允许的文档目录更新和最终Git差异见'''+link('final-workspace.json')+'''及'''+link('delivery-manifest.json')+'''。

报告和证据可以生成，不能据此宣布生产接管。新SDK基础SBOM不是原项目整体和审计工具整体SBOM；F17只读借用的原环境模块另有来源摘要，范围明确保留。
'''+bottom
    acceptance='''# OSS-01.2-R2 正式验收报告

'''+head+'''## 最终结论

**部分通过。PyArrow26.0.1隔离功能兼容与目标CVE默认修复行为通过；完整原生供应链、全面许可证终审和生产替换资格BLOCKED。** 不覆盖OSS-01.2/R1历史“部分通过”、原高危FAIL或原生BLOCKED。

## 实际结果

- 官方稳定26.0.1（2026-11-03）cp314 Windows x64 Wheel已固定、验SHA并完全离线安装，生产23.0.1和pyarrow>=18,<24保持不变。
- 18个唯一功能ID，在两套环境最终均PASS（36个配置执行，不算36项独立能力）。原版本首轮17 PASS/1 FAIL，F17测试输入修正后复测PASS；所有首次记录保留。固定版首轮18 PASS/0 FAIL。
- 2个跨版本/约束检查PASS；9个安全检查6 PASS、0 FAIL、3 BLOCKED。文档/覆盖门禁另计，不重复计入这些功能ID。
- 真实公开divisions行值、WKB、bbox、元数据和原读取结果可追溯；没有真实企业采集或正式数据写入。KMS对照不发送请求、不含真实密钥/Token。
- 基础运行包10、PE68、附带资产571；CycloneDX1.6 SBOM650组件，JSON Schema/模型/引用校验PASS。静态来源和全部资源许可未获充分证明。

## 六类验收

| 类别 | 结论 | 实际边界 |
|---|---|---|
| 技术功能验证 | PASS | 真实公开文件与合成控制、本地Reader/Writer/精度/异常/恢复 |
| 版本兼容性验证 | PASS（选定离线调用） | 当前Python3.14.5 Windows；原项目读取代码未改；不代表生产约束通过 |
| 安全漏洞验证 | PASS（目标CVE） | 官方影响边界＋实际默认行为对照；不能表示未知原生漏洞为0 |
| 完整原生供应链 | BLOCKED | 版本/静态闭包/源码—Wheel绑定不足 |
| 全面许可证验证 | BLOCKED | 包声明登记通过；逐字体/资源及静态义务未全部证明 |
| 生产替换资格 | BLOCKED | 未授权生产升级，尚有上述阻断 |

## 验收标准核对

| 标准 | 状态 | 证据/限制 |
|---|---|---|
| 正式修复版本、cp314 Wheel、SHA与离线安装 | PASS | fixed-selection.json、两套venv日志及固定锁 |
| Parquet/GeoParquet、投影/bbox/WKB/NULL/类型精度 | PASS | R2-F02～12；同文件同过滤、跨版本摘要一致 |
| 原项目相关读取调用 | PASS（选定函数） | R2-F17，I/O接缝本地替身；完整应用/API NOT RUN |
| 并发、exit73、同文件重开、资源证据 | PASS | R2-F13/14/16；不声称Worker恢复或OS硬资源限制 |
| 目标CVE默认行为修复 | PASS | R2-F18；生产原版仍未升级 |
| 全部原生组件/第三方资产可信来源、许可和CVE | BLOCKED | source-binding-gap.json与native-closure-blockers.json |
| SBOM结构、模型、引用、固定基础依赖 | PASS | sbom-final-validation.json；完整性限制仍在 |
| 原项目/历史证据/原库/授权保持 | PASS | 最终integrity.json，无异常变更 |
| 真正业务接管、生产依赖替换/发版/Windows GUI | NOT RUN | 未授权；无相应验收 |

## Git、文件及遗留

任务基线main/936696d，已有301个跟踪删除、19个跟踪修改及631个前序未跟踪文件（归档迁移等既存成果）；首次基线快照多含本轮preflight记录1份，实际632。全部作为保护资产保留，不清理索引。原暂存为空。最终分支/HEAD/索引、新文件及文档同步变化见'''+link('final-workspace.json')+'''。

新增五份MD、独立SBOM/清单/日志/锁、原型脚本及隔离环境。仅更新catalog/INDEX与功能文档登记/原生成器派生资料，不删除旧文件或改变159项能力及权限状态。完整性见'''+link('integrity.json')+'''，包括499/39/31/3组、Workbuddy、问题89项、23个禁用来源、原PyArrow文件和前序未提交成果。旧历史文档路径使用既有获批迁移证明，不改保护基线。

主要遗留：静态精确版本/构建证明、571项资产许可终审、Windows完整运行库链、正式约束与生产兼容回归。Wheel构建git_id与正式标签不同且比较404，明确列为供应链缺口；官方PyPI哈希匹配和动态CVE验证不能替代该证明。Rust工具当前PATH不可用，记录NOT RUN；本轮无Rust修改，不据此判Rust测试通过。

最终组件决策：PyArrow26.0.1、DuckDB1.5.6、OvertureMaps2.1.1均CONDITIONAL；Windows原生供应链BLOCKED。**不具备生产依赖替换资格。** 建议负责人先审阅具体证据缺口，再决定供应商补证或可审计构建路径；不自动启动后续任务。

配套：[测试报告](OSS-01.2-R2_TEST_REPORT.md)、[安全供应链](OSS-01.2-R2_SECURITY_SUPPLY_CHAIN_REPORT.md)、[兼容决策](OSS-01.2-R2_COMPATIBILITY_DECISION.md)、[实施报告](OSS-01.2-R2_IMPLEMENTATION_REPORT.md)。原始证据索引见'''+link('evidence-index.json')+'''。
'''+bottom
    for name,text in [('ACCEPTANCE_REPORT',acceptance),('IMPLEMENTATION_REPORT',implementation),('TEST_REPORT',test),('SECURITY_SUPPLY_CHAIN_REPORT',security),('COMPATIBILITY_DECISION',decision)]:
        p=DOC/f'OSS-01.2-R2_{name}.md'
        if p.exists():raise FileExistsError(p)
        p.write_text(text,encoding='utf-8',newline='\n')
    print('Created five R2-only Markdown reports; no prior report rewritten.')

if __name__=='__main__':main()
