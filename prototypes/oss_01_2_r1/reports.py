"""Render R1 factual reports from recorded results. Refuses to overwrite reports."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r1';DEST=ROOT/'docs/acceptance'
def read(p):return json.loads((OUT/p).read_text(encoding='utf8'))
def save(name,text):
 p=DEST/('OSS-01.2-R1_'+name+'.md')
 if p.exists():raise RuntimeError('report_exists:'+str(p))
 p.write_text(text.rstrip()+'\n',encoding='utf8')
def main():
 sample=read('real-sample.json');results=read('maintenance-final/results.json');perf=read('maintenance-final/performance.json');baseline=read('baseline.json');machine=read('machine.json')
 closure=read('maintenance-resolution.json');acquisition=read('acquisition.json');osv=read('pip-audit-maintenance.json');native=read('native-artifacts.json');licenses=read('license-register.json')
 assert results['PASS']==16 and results['FAIL']==0 and read('resource-probe.json')['status']=='PASS' and read('native-error-probe.json')['status']=='PASS'
 assert len(osv['dependencies'])==10 and not any(x['vulns'] for x in osv['dependencies'])
 security=[
 {'id':'R1-S01','title':'固定官方Wheel SHA256、RECORD与必需依赖闭包','status':'PASS','evidence':'closure-checks.json / license-register.json'},
 {'id':'R1-S02','title':'独立cp314环境无索引离线安装','status':'PASS','evidence':'offline-install-maintenance.log / maintenance-requirements.lock'},
 {'id':'R1-S03','title':'运行包许可证与NOTICE登记','status':'PASS','evidence':'license-register.json / licenses/；不等于全部第三方资产终审'},
 {'id':'R1-S04','title':'候选版本生产安全门槛','status':'FAIL','evidence':'CVE-2026-92287.json；PyArrow23.0.1落入影响区间，CISA-ADP CVSS3.1 8.1 HIGH；未升级生产依赖'},
 {'id':'R1-S05','title':'完整静态原生依赖版本、资产许可与原生漏洞闭包','status':'BLOCKED','evidence':'native-artifacts.json；只有文件身份/PE导入及供应商声明，缺少完整构建SBOM/静态嵌入版本/字体资产终审'},
 {'id':'R1-S06','title':'CycloneDX模型与引用校验','status':'PASS','evidence':'sbom-final-model-validation.json；71组件，非完整JSON Schema或原生SCA'},
 {'id':'R1-S07','title':'pip-audit实际OSV查询','status':'PASS','evidence':'pip-audit-maintenance.json；10包返回0已知项，供应商交叉查询发现遗漏，不能据此宣布安全'}]
 (OUT/'security-summary.json').write_text(json.dumps({'checks':security,'PASS':5,'FAIL':1,'BLOCKED':1,'production_admission':False,'vendor_high_findings':1,'critical_findings_reported':0,'native_coverage_complete':False,'critical_count_scope':'No CRITICAL finding in consulted sources; incomplete native coverage prevents a global zero claim.'},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 version_table='\n'.join('| '+n+' | '+p['version']+' | '+p['wheel']['filename']+' |' for n,p in sorted(closure['packages'].items()))
 runtime_table='\n'.join('| '+c['id']+' | '+c['title']+' | '+c['status']+' |' for c in results['cases'])+'\n| R1-17 | 1KB原生内存限额真实拒绝 | PASS |\n| R1-18 | DuckDB原生损坏/缺字段异常拒绝 | PASS |'
 security_table='\n'.join('| '+c['id']+' | '+c['title']+' | '+c['status']+' | '+c['evidence']+' |' for c in security)
 perf_table='\n'.join('| '+engine+' | '+f"{v['median_seconds']:.4f} s | {v['median_cpu_seconds']:.4f} s | {v['peak_working_set_bytes']/1048576:.2f} MiB |" for engine,v in perf['summary'].items())
 shared=f'''任务日期：2026-11-15。根目录：`{ROOT}`。分支/HEAD：`{baseline['branch']} / {baseline['head']}`。

本轮仅技术补验，不做生产替换。原 OSS-01.2 报告、首次失败、全部旧原型和证据保留；本轮独立证据位于 `docs/oss/evidence/oss_01_2_r1/`，测试环境/包/数据位于 `.pytest-tmp/oss-01-2-r1/`。没有修改业务代码、正式数据库、Worker、UsageLedger、BusinessIngress、授权/预算/来源配置或生产依赖；没有Git提交或推送。

公开包、行政区样本和漏洞元数据准备**确实使用了外部HTTPS**，与测试运行时的离线拒绝分开。没有企业线索采集、实际业务入库、真实Owner或政策动作。本轮不是“所有外部请求为0”。'''
 decision='''| 组件 | 决策 | 适用范围与限制 |
|---|---|---|
| PyArrow 23.0.1 | CONDITIONAL | 保留当前明文、已校验本地文件读取主方案；预读使用1，不能用本轮观察到停滞的双零配置。命中CVE-2026-92287版本范围，不能批准新增生产接管、KMS或分发；修复版26.0.0与项目`<24`约束冲突，需另行兼容评审，未自动升级。 |
| DuckDB 1.5.3 | REJECT（作为新接管候选） | 本轮确实复现默认GeoParquet→Arrow内部异常；只作为历史/比较环境保留，不推荐新接入选此旧维护版本。没有据此虚构其必然存在某个CVE。 |
| DuckDB 1.5.6 | CONDITIONAL | 当前cp314环境离线SQL/过滤/聚合/WKB直通已验证；必须设置`enable_geoparquet_conversion=false`后锁定配置、保留geo/CRS元数据映射和原业务围栏。未验证Spatial扩展、远程SQL/分布式场景或完整原生供应链。 |
| Overture官方overturemaps 2.1.1 | CONDITIONAL | 固定Wheel的CLI、公共reader本地I/O接缝、GeoJSON/GeoParquet writer已验证。网络、STAC及自动重试不能直接接入现有预算/发送围栏；SDK bbox严格不等号与现有包含边界不同，不能直接作为等价替代。依赖的PyArrow及原生许可限制共同适用。 |

不批准生产接管；不进入旧代码删除。可以保留原OvertureAdapter，未来仅讨论通用投影/读取/格式写出片段，继续自主控制来源权利、原企业身份与行业规则、Worker/唯一UsageLedger、UNKNOWN、原Key恢复、BusinessIngress、不可变回执及Windows身份。'''
 save('IMPLEMENTATION_REPORT',f'''# OSS-01.2-R1 实施报告

{shared}

## 目标、实际工作与实现边界

完成固定包取得与离线安装、同Python版本数据交换对照、官方真实GeoParquet行组验证、依赖/许可证/SBOM/公开漏洞审查和替代决策。没有更改正式架构或API，新增内容均是独立原型和文档。

- 官方工具准确身份：[OvertureMaps/overturemaps-py](https://github.com/OvertureMaps/overturemaps-py)，包名`overturemaps`，官方渠道PyPI与GitHub发布。固定2.1.1的源标签树SHA为`3e693010468962c7cac6246904117fd2b42f6a0e`；实际Wheel来自PyPI，不能把标签SHA当Wheel构建签名。
- 固定10个运行包、28个审计工具包；所有Wheel记录官方下载URL和SHA256，离线`uv --offline --no-index --require-hashes`安装。首次`uv`硬链接失败自动复制的警告保留；维护候选环境显式`--link-mode copy`。不使用生产venv安装候选。
- 原1.5.3环境与后续1.5.6环境均保留，分别有锁文件和测试目录；不是覆盖失败后宣称首次通过。
- 真实样本来自官方`divisions/division`，不是企业/places观测，没有用它证明UEN、行业、CRM或真实线索功能。所需21列、嵌套类型与WKB经过实际读取和交换。
- 下载工具使用官方主机白名单、无重定向、无自动重试、Range+If-Match/ETag，并加入跨进程文件锁。准备阶段两个进程曾并发写下载统计JSON，留下计数缺口；原统计保留，按全部完整缓存文件及URL/Range确定性键补回3条记录，无未知文件，总保存响应体仍低于100MiB。这是原型准备缺陷，不涉及现有UsageLedger；未伪造原HTTP状态或源整文件SHA。

## 固定运行依赖

| 包 | 版本 | Windows/通用Wheel |
|---|---|---|
{version_table}

Python3.14.5、Node{machine['node']}、rustc{machine['rustc']}、cargo{machine['cargo']}均已本机读取；Rust未在PATH，通过现有`.desktop-tools`定位，未安装新工具链。Node/Rust工程依赖未改。

## 修改范围与数据库/API/配置

新增 `prototypes/oss_01_2_r1/` 的基线、获取、固定解析、样本、验证、SBOM、报告和收尾脚本；新增本任务6份MD、SBOM及独立证据。修改唯一功能目录的相关需求/证据后，用原生成器更新派生目录。逐文件见`final-workspace.json`。

正式业务源码/API/数据库Schema/生产依赖/授权配置：无变化。删除已有模块：无。原日常启动器、旧测试和历史报告：未改。本轮未主动配置或使用生产业务凭据；venv不隔离全部继承环境，不能证明进程或主机无凭据。SQLite连接在测试程序中被拒绝。

## 验证与未完成事项

最终18个唯一运行用例PASS；18不是多个环境和性能重复次数之和。安全审查包含一个生产门槛FAIL与一个原生闭包BLOCKED，不能标完整安全通过。精确状态见TEST和SECURITY_AUDIT报告。

{decision}
''')
 save('TEST_REPORT',f'''# OSS-01.2-R1 测试报告

{shared}

## 环境和公平对照条件

{machine['platform']}，{machine['processor']}，{machine['physical_cpus']}物理核/{machine['logical_cpus']}逻辑核，内存{machine['ram_bytes']}字节。两个引擎均在相同CPython3.14.5、相同固定依赖环境运行，进程预先导入相同模块。

真实原样本{sample['rows']}行、{sample['sample_bytes']}字节。规模样本重复真实行16次，{perf['rows']}行、{perf['file_bytes']}字节；它是明确标记的真实派生重复数据，不是更多独立真实观测，不是全球规模压力样本。

相同5列、世界bbox与country=FR条件，原始行序一致；Arrow批次512、单线程、batch/fragment预读各1；DuckDB单线程、128MB引擎预算、零磁盘溢出、WKB直通。每引擎1次预热+3次独立进程测量，文件缓存未清空，无CPU亲和/独占负载控制。时间包含读取、过滤、Arrow物化和相同摘要生成，不是引擎纯扫描速度；进程内存不是DuckDB引擎预算。

| 引擎 | 端到端中位数 | CPU中位数 | 峰值工作集最大值 |
|---|---:|---:|---:|
{perf_table}

768MiB是测量结果验收阈值，不是操作系统硬内存限制。子进程60秒超时只终止本原型子进程，不接触原API/Worker。R1-17实际1KB内存预算引发原生OOM，说明预算拒绝并非前端显示。没有证据支持“DuckDB一定更快”；本例Arrow端到端更快，DuckDB工作集略低。

## 唯一运行测试ID及最终结果

| ID | 测试 | 状态 |
|---|---|---|
{runtime_table}

R1-09的PASS表示正确**检出不兼容**，不表示原生SDK bbox已与原包含边界等价。SDK读取的S3文件系统/路径解析仅替换为受控本地I/O，未伪造过滤、映射或writer；因此能证明这些离线实现，不能证明真实网络/STAC/重试已经纳入治理。

## 首次失败和复测

- `validation-first.log`：Bootstrap在真实嵌套文件、双零预读时停滞，未产生完整用例XML；人工中断本原型，保留日志。
- `validation-diagnostic.log`：faulthandler在15秒定位Arrow scanner.to_table停滞，`arrow-readahead-one.log`以同一文件、预读1完成11553行。只改本轮测试配置，未改旧原型或业务实现。
- `retest-readahead/results.json`：10 PASS / 6 FAIL。包括DuckDB自动GeoParquet转换的内部异常，以及Windows subprocess审计参数处理的测试工具缺陷。
- `duckdb-geo-diagnostic.log`：同一文件默认自动转换异常；显式事务或关闭自动GeoParquet转换能够输出WKB。选择后者匹配现有原始WKB传递职责。
- `retest-compat/results.json`：7 PASS / 9 FAIL，原因是该Parquet配置不能在connect-time传入，必须初始化后SET；原失败保留。
- `final/results.json`：原1.5.3环境16 PASS / 0 FAIL；`maintenance-final/results.json`：1.5.6候选16 PASS / 0 FAIL。按相同ID去重，不算32个。
- `resource-probe.json`：新增R1-17 PASS。最终合计18唯一运行ID PASS / 0 FAIL。

以上设置错误、版本问题和已修复测试工具问题均没有靠放宽网络/数据库门禁解决。未授权子进程继续被拒绝，合法子进程必须是精确的本脚本入口。

## 安全/依赖检查ID

| ID | 检查 | 状态 | 证据 |
|---|---|---|---|
{security_table}

7项安全检查中5 PASS、1 FAIL、1 BLOCKED；不把运行用例绿色转换为生产安全通过。历史OSS-01.2和目录门禁测试不计入以上新运行数量。

## 实际执行命令入口

```powershell
./.venv/Scripts/python.exe -B -X utf8 prototypes/oss_01_2_r1/baseline.py
./.venv/Scripts/python.exe -B -X utf8 prototypes/oss_01_2_r1/prepare.py
./.venv/Scripts/python.exe -B -X utf8 prototypes/oss_01_2_r1/source_metadata.py
./.venv/Scripts/python.exe -B -X utf8 prototypes/oss_01_2_r1/real_sample.py
uv --offline --cache-dir .pytest-tmp/oss-01-2-r1/uv-cache pip install --link-mode copy --python .pytest-tmp/oss-01-2-r1/maintenance-env/Scripts/python.exe --no-index --find-links .pytest-tmp/oss-01-2-r1/wheelhouse --require-hashes -r docs/oss/evidence/oss_01_2_r1/maintenance-requirements.lock
./.pytest-tmp/oss-01-2-r1/maintenance-env/Scripts/python.exe -B -X utf8 prototypes/oss_01_2_r1/validate.py --run-name maintenance-final
./.pytest-tmp/oss-01-2-r1/maintenance-env/Scripts/python.exe -B -X utf8 prototypes/oss_01_2_r1/resource_probe.py
./.pytest-tmp/oss-01-2-r1/scanner-env/Scripts/python.exe -B -m pip_audit -r docs/oss/evidence/oss_01_2_r1/maintenance-pins.txt --no-deps --disable-pip --strict --progress-spinner off --timeout 25 --cache-dir .pytest-tmp/oss-01-2-r1/audit-cache --vulnerability-service osv --format json --desc on --output docs/oss/evidence/oss_01_2_r1/pip-audit-maintenance.json
```

这是已执行记录，不是重新执行指令。获取脚本属于获准联网准备；安装和测试属于离线阶段。重新运行必须选全新run-name及证据目录；脚本拒绝覆盖已有运行目录，不能直接覆盖本轮获取/安装/扫描证据。完整原命令及错误在相应日志与本任务聊天工具记录中。

GB级真实文件、多平台、生产吞吐和强制OS断网抓包：NOT RUN。真实企业线索采集、Owner登记、业务入库及生产切换：NOT APPLICABLE。没有把这些计入PASS。
''')
 save('COMPATIBILITY_REPORT',f'''# OSS-01.2-R1 兼容性及替代决策

{shared}

## 实测兼容边界

| 能力 | 状态 | 实际结论 |
|---|---|---|
| 当前Python3.14.5 Windows安装/导入 | PASS | 10包完整官方Wheel闭包，不再借用3.12测试DuckDB |
| 真实GeoParquet 21列/嵌套MAP/LIST/结构体/WKB读取 | PASS | R1-02/03/06；实际官方division行组 |
| Arrow/DuckDB属性、空间过滤、聚合、交换 | PASS | R1-04/05/12；显式WKB模式 |
| NULL、缺失、损坏、int64与decimal128 | PASS | R1-10/11；异常精度用合成控制，未冒充真实异常数据 |
| GeoParquet/GeoJSON输出与坐标精度 | PASS | R1-07/08；WKB逐值一致，GeoJSON双精度往返 |
| 默认DuckDB1.5.3自动GeoParquet转换 | FAIL | 真实样本复现ActiveTransaction内部异常；诊断和保留失败日志 |
| SDK默认bbox与当前包含边界完全等价 | FAIL | SDK使用严格不等号，确定性边界控制返回0，现有语义返回1；原SDK不修改 |
| 完整原生供应链/二进制漏洞闭包 | BLOCKED | 不是10包Python闭包完整即可替代 |
| 任意真实places/企业业务Schema兼容 | NOT RUN | 本样本是divisions，不证明行业线索、UEN、CRM映射 |
| 真实网络、STAC、发送围栏与自动重试 | NOT RUN | 未授权业务执行；离线I/O接缝不证明真实传输兼容 |

## 几何与元数据处理

GeoParquet1.1.0、WKB Point；`crs`缺省，按标准默认OGC:CRS84解释，不伪造原文件存在显式EPSG字段。`R1-02`记录实际坐标范围、空/无效几何数量。没有测试非Point真实几何或重投影；相关范围NOT RUN。

初始行组样本保留父文件geo元数据，父文件级bbox是更大的保守包围范围，不宣称等于子集精确范围；实际坐标范围另算。正式输出通过官方writer去掉失效文件bbox，并保留per-row covering与CRS。

DuckDB的Arrow输出不自动保留完整文件级geo元数据；必须将经过核实的原Schema元数据显式绑定，并由writer移除失效bbox。仅字段值相同不能视为GeoParquet导出合格。未启用Spatial/HTTPFS扩展或自动安装。

## 是否值得替换

本例同Python、同输入和相同摘要生成下Arrow中位时间更低；DuckDB不是纯扫描性能的必选替换。复杂SQL、聚合和跨列分析可降低将来重复实现成本，但本轮不证明确定工时或百分比收益。Overture官方writer可作为格式能力复用候选，官方reader的网络行为和边界语义仍需适配。

{decision}

## 后续技术条件

先解决PyArrow高危版本与`pyarrow<24`的兼容约束、补齐固定构建静态原生SBOM/许可与资产范围、取得对原业务DTO和发送围栏的独立接管证据。然后由负责人另行批准最小生产适配任务。不能直接删`providers.py`、`local_locator.py`或整个`overture_controlled/`。
''')
 save('SECURITY_AUDIT_REPORT',f'''# OSS-01.2-R1 安全与供应链审查

{shared}

## 结果：不能判安全准入通过

18项离线运行验证通过，但供应商交叉审查确认1项HIGH级版本命中，完整原生闭包仍BLOCKED。**不允许把pip-audit零结果写成所有组件零漏洞。**

## 已运行扫描与遗漏核对

实际工具pip-audit2.10.1，在独立审计环境对10个精确固定运行包查询公开OSV，`pip-audit-maintenance.json`返回每包vulns=[]，命令完成无自动修复。旧1.5.3和维护候选1.5.6分开留证，但扫描格式/版本复测不累计新测试数量。

官方[Apache公告](https://security.apache.org/projects/arrow/)及[CVE记录](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/92xxx/CVE-2026-92287.json)提供独立证据：

| CVE | 影响/修复 | 严重程度 | 本轮处置 |
|---|---|---|---|
| CVE-2026-92287 | PyArrow>=8.0.0,<26.0.0；C++>=4.0.0,<26.0.0；26.0.0修复默认行为 | Apache CNA moderate；CISA-ADP CVSS3.1 8.1 HIGH，两个来源均保留 | 固定23.0.1命中。测试明文、不配置KMS，因此没有触发该功能；不做泄露/联网利用测试。生产准入FAIL，另行评审升级或严格应用控制KMS主机。 |
| CVE-2026-25087 | C++15.0.0–23.0.0，23.0.1修复 | 依供应商公告，不编造统一评分 | 本轮23.0.1不属于该影响范围；不据此清除其他漏洞。 |
| CVE-2026-111959 | Arrow Rust crate多个版本；供应商列出60.1.0/59.3.2等修复 | 与本轮PyArrow C++绑定区分 | 本轮未新增Arrow Rust crate，NOT APPLICABLE，不能套用到Python包。 |

供应商公告适用条件、版本边界和原JSON单独留证。当前源代码静态查找未见KmsClient/CryptoFactory/decryption_properties调用，不能把这个负面搜索当成未来所有功能均不受影响的证明。没有执行高危利用；没有获取或传输真实KMS令牌。

咨询来源没有给固定运行闭包报告CRITICAL级问题，但原生静态闭包不完整，因此CRITICAL数量不能全局断言为0。未做全量恶意文件fuzz或运行时行为取证，状态NOT RUN。

## 依赖闭包、许可证与SBOM

实际运行Python必需闭包10包完整且固定，Wheel下载SHA和已安装RECORD核对；28包审计工具闭包另存`resolution.json#/scanner`，不混成生产依赖。

- Arrow：Apache-2.0，加轮子中的第三方LICENSE/NOTICE；压缩/密码等静态库版本并非都能从Wheel确证。
- DuckDB：核心MIT，包内Spark实验子树另有Apache许可，不能用MIT概括所有附带内容。
- NumPy：以实际SPDX复合表达式及多份随包许可为准；不能只写BSD。
- Shapely核心BSD-3-Clause；附带GEOS3.14.1有LGPLv2.1义务，不能被BSD覆盖。正式分发、可替换性和附带声明须单独核对。
- orjson3.13.0：实际表达式`MPL-2.0 AND (Apache-2.0 OR MIT)`，不能把整体简单写成可任选MIT。
- tqdm：MPL-2.0 AND MIT。pyfiglet包MIT不自动终结所有附带字体资产的单独许可核对。
- geopandas与DuckDB all等extras未装；没有将未安装的额外依赖声称为已运行或安全通过。

正式SBOM为`OSS-01.2-R1_SBOM.cdx.json`：基于pip-audit生成的CycloneDX1.4，经本轮实装元数据补充10个库、60个PE二进制文件和GEOS，共71组件；记录SHA256、分发URL、SPDX表达式、Python依赖边、PE导入及已知CVE。CycloneDX模型/引用验证通过；完整JSON Schema验证NOT RUN。SBOM不是可信构建证明，也不是所有静态嵌入依赖均已解析的声明。

`native-artifacts.json`的60个DLL/PYD可追溯到包和哈希，但未确证全部静态链接组件的精确版本、全部字体/资源许可、OS运行库供应链和原生漏洞覆盖。此项明确BLOCKED。运行包已枚举不等于完整原生SBOM已完备。

## 网络与权限

准备仅访问公开PyPI/官方样本/公开漏洞材料；未主动配置或使用生产业务凭据，无企业搜索、无生产Provider装配。子进程继承环境，Requests可能使用默认环境/proxy/netrc认证；本轮未进行凭据环境隔离取证，不能宣称全机或进程无凭据，也没有观察到泄露证据。下载缓存累计保存响应体{acquisition['received_bytes']}字节（{acquisition['received_bytes']/1048576:.2f}MiB），其中真实源数据片段约2.63MiB；响应体统计不是全机抓包。

测试原型拒绝Python socket/SQLite、拒绝不属于精确白名单的子进程。DuckDB关闭外部访问/自动扩展，限定本地测试目录并锁定配置。SDK本地I/O接缝防止创建S3连接；其原生HTTP重试/自动STAC功能没有纳入业务发送围栏，禁止据此放行。不是操作系统级绝对防沙箱逃逸证明。

## 安全检查状态

| ID | 检查 | 状态 | 证据 |
|---|---|---|---|
{security_table}

## 整改和停止条件

保持生产依赖和当前业务权限不变。先由负责人审阅高危记录及升级兼容任务，再补齐原生供应链与许可证据；没有这些前置不建议生产接管。不能扩大本轮为自动修改`pyarrow<24`约束、真实采集或旧模块清理。
''')
 save('ACCEPTANCE_REPORT',f'''# OSS-01.2-R1 正式验收报告

{shared}

## 最终结论

**补验审计已完成；离线功能技术验证通过，整体仅部分通过，生产替代条件未满足。**

最终18个唯一运行用例PASS/0 FAIL；安全检查5 PASS、1 FAIL、1 BLOCKED。首次停滞、6项失败、9项失败及复测原件均保留，不重复计算相同测试ID。

最重要的未解决事项是PyArrow23.0.1命中CVE-2026-92287（CISA-ADP 8.1 HIGH）和完整原生供应链审查BLOCKED。明文离线路径不启用该CVE触发功能，不等于组件已获得安全准入。真实业务代码、生产依赖与授权未变，未擅自修复或掩盖高危问题。

## 验收标准逐项核对

| 标准 | 状态 | 判断 |
|---|---|---|
| 固定官方工具包及全部必需Python依赖、离线安装 | PASS | overturemaps2.1.1及10包锁定，Wheel SHA与RECORD、离线安装证据 |
| 同Python3.14 Windows的Arrow/DuckDB兼容 | PASS（限定配置） | 原始1.5.3问题保留；维护候选1.5.6实测，WKB直通与元数据显式绑定 |
| 真实公开GeoParquet样本与可追溯许可 | PASS | 官方2026-10-21.0 division完整行组，11553行；ODbL，非企业/生产数据 |
| 同文件、字段、筛选、精度与输出一致 | PASS（适配后） | Arrow/DuckDB相同记录；SDK完整reader等值，默认bbox边界差异仍存在 |
| 不改变原系统运行/业务准入 | PASS | 无业务源码/API/Schema/Worker/账本/授权更改；最终integrity.json |
| 独立并发读取、异常退出及重新读取 | PASS | 两个真实子进程、exit73后同文件重新读取；不是Worker恢复验收 |
| 请求/内存/资源使用数据与多次对照 | PASS（原型范围） | 真实派生约31MiB，CPU/RSS、多次进程，原生OOM拒绝；非全球规模 |
| Python依赖树、基础许可、SBOM产物 | PASS（明确不完整的原生范围） | 10运行包、28工具包树，71组件SBOM和模型验证 |
| 当前固定候选满足生产漏洞门槛 | FAIL | 官方高危版本命中；OSV零结果不足以清除 |
| 完整静态原生闭包/资源许可/原生漏洞终审 | BLOCKED | 缺完整可信构建SBOM、静态版本及资产许可证据 |
| 真实Owner/SSO/来源授权/真实企业采集/生产业务 | NOT APPLICABLE | 未授权，未执行 |
| GB级/非Point实际样本、多平台/发布 | NOT RUN | 没有相应实测证据 |

## 技术选择

{decision}

## 数据、文件及Git

任务前已有11个未暂存修改及58个未跟踪文件，均属前序成果；本轮不清理、不重置。新增本轮prototype/evidence、6份正式MD及SBOM；唯一功能目录和对应派生文件按原生成器同步。详细前后状态、实际新增文件和允许的文档变更见`final-workspace.json`。

前后完整性检查覆盖499份保护文件、39份历史路径、31份原数据库、3份历史副本、74份模板、89项历史问题及23条禁用候选。最终摘要以`integrity.json`为准；没有打开原SQLite数据库执行查询/写入。旧OSS-01.2报告、原始失败记录和原型文件摘要不变。

数据库、API、生产依赖、授权/预算/来源配置变化：无；已有文件删除：无；Git提交/推送：无；HEAD/分支保持基线。公开样本准备使用过网络，不能写“真实外部请求全部为0”；正式业务采集/写入为0，测试Usage为不适用，没有人为创造Usage。

## 后续建议与负责人事项

建议审阅本轮高危漏洞和三组件CONDITIONAL限制，优先批准一个单独的PyArrow修复版兼容/供应链补验范围，明确是否允许调整现有版本约束。原生供应链和后续接管仍需独立批准。不建议现在进入生产替换，不自动启动OSS-01.3、旧代码删除或其他阶段。
''')
 index=[
 ('baseline.json','任务前Git/已有文件及保护组摘要','不证明包/公开数据安全'),
 ('runtime-requirements.lock','初始1.5.3固定完整运行包和Wheel哈希','不是维护候选最终版本'),
 ('maintenance-requirements.lock','1.5.6固定运行包与SHA256','不授予生产权限'),
 ('scanner-requirements.lock','28包工具环境固定依赖','非生产依赖'),
 ('acquisition.json','URL/Range/响应体大小/文件SHA及计数对账','不包含完整父文件SHA或全机抓包'),
 ('acquisition-before-counter-reconciliation.json','并发计数问题原始现场','不得改写成首次统计完整'),
 ('real-sample.json','源URL/ETag/行组/Geo元数据/本地样本SHA','样本为官方行组的离线重编码，不是整文件原样下载'),
 ('sample-rowgroups.json','父文件footer及有界行组选择','不授予其他主题/企业来源许可'),
 ('validation-diagnostic.log','真实文件零预读停滞位置','不是一次完整16用例结果'),
 ('retest-readahead/tests.xml','10 PASS / 6 FAIL首次完整运行','保留失败，不代表最终状态'),
 ('retest-compat/tests.xml','7 PASS / 9 FAIL配置调整失败','保留失败，不代表最终状态'),
 ('final/tests.xml','初始1.5.3配置后16 PASS','不新增16个独立用例'),
 ('maintenance-final/tests.xml','维护候选1.5.6最终16 PASS','仅离线范围'),
 ('resource-probe.json','R1-17原生内存限额拒绝','不是全机硬RSS限制'),
 ('test-summary.json','18个运行ID去重统计','不包含历史测试或扫描格式重复'),
 ('maintenance-final/performance.json','同环境多次CPU/内存/耗时原始数据','不是全球规模吞吐承诺'),
 ('pip-audit-maintenance.json','实际OSV扫描10个固定包，结果为0','并不清除供应商已披露CVE'),
 ('CVE-2026-92287.json','官方CVE完整记录、影响区间、CISA8.1评分','未执行利用，无生产修复'),
 ('security-summary.json','安全检查5 PASS/1 FAIL/1 BLOCKED','不能提升为安全准入通过'),
 ('license-register.json','实际包许可/NOTICE/RECORD及依赖登记','不等于全部字体及静态库终审'),
 ('native-artifacts.json','60个DLL/PYD SHA和PE导入','不是静态嵌入版本的完整SBOM'),
 ('sbom-final-model-validation.json','71组件CycloneDX模型/引用校验','非原生SCA或完整JSON Schema验证'),
 ('integrity.json','原始数据、旧证据、权限配置前后摘要','不取代生产业务验收'),
 ('final-workspace.json','Git前后及本次实际文件变化','未包含Git提交'),
 ('delivery-manifest.json','交付文件与原始证据SHA清单','排除自引用清单本身')]
 rows='\n'.join('| `docs/oss/evidence/oss_01_2_r1/'+p+'` | '+yes+' | '+no+' |' for p,yes,no in index)
 save('EVIDENCE_INDEX',f'''# OSS-01.2-R1 统一证据索引

{shared}

所有路径以项目根目录为基准。只有真实存在的文件纳入最终manifest；SBOM、六份报告统一在`docs/acceptance/`，没有平行验收目录。

| 文件 | 可证明 | 不可证明 |
|---|---|---|
{rows}

正式SBOM：`docs/acceptance/OSS-01.2-R1_SBOM.cdx.json`。离线Wheel与原始响应、运行环境和真实样本保留在项目内部`.pytest-tmp/oss-01-2-r1/`；该目录被既有Git忽略规则排除，报告与哈希证据可跟踪，不向仓库塞入大包，也未执行git add。

真实样本SHA256：`{sample['sample_sha256']}`；字节数{sample['sample_bytes']}；发布版本{sample['release']}。源整对象SHA未知，ETag不冒充SHA；官方许可页和各Range响应分别有SHA记录。

主要公开来源：[官方工具](https://github.com/OvertureMaps/overturemaps-py)、[固定PyPI包](https://pypi.org/project/overturemaps/2.1.1/)、[Overture云发布说明](https://docs.overturemaps.org/getting-data/cloud-sources/)、[数据署名与许可](https://docs.overturemaps.org/attribution/#divisions)、[Apache安全公告](https://security.apache.org/projects/arrow/)、[CVE原始记录](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/92xxx/CVE-2026-92287.json)。仓库标签/Release快照、下载元数据和漏洞JSON均保留；公开研究不是生产来源授权。
''')
 print('Six R1 Markdown reports written; no prior report overwritten.')
if __name__=='__main__':main()
