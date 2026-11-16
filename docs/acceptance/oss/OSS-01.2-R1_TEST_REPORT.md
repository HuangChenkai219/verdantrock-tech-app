# OSS-01.2-R1 测试报告

任务日期：2026-11-15。根目录：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。

本轮仅技术补验，不做生产替换。原 OSS-01.2 报告、首次失败、全部旧原型和证据保留；本轮独立证据位于 `docs/oss/evidence/oss_01_2_r1/`，测试环境/包/数据位于 `.pytest-tmp/oss-01-2-r1/`。没有修改业务代码、正式数据库、Worker、UsageLedger、BusinessIngress、授权/预算/来源配置或生产依赖；没有Git提交或推送。

公开包、行政区样本和漏洞元数据准备**确实使用了外部HTTPS**，与测试运行时的离线拒绝分开。没有企业线索采集、实际业务入库、真实Owner或政策动作。本轮不是“所有外部请求为0”。

## 环境和公平对照条件

Windows-11-10.0.26200-SP0，Intel64 Family 6 Model 142 Stepping 12, GenuineIntel，4物理核/8逻辑核，内存17007267840字节。两个引擎均在相同CPython3.14.5、相同固定依赖环境运行，进程预先导入相同模块。

真实原样本11553行、2122972字节。规模样本重复真实行16次，184848行、32487697字节；它是明确标记的真实派生重复数据，不是更多独立真实观测，不是全球规模压力样本。

相同5列、世界bbox与country=FR条件，原始行序一致；Arrow批次512、单线程、batch/fragment预读各1；DuckDB单线程、128MB引擎预算、零磁盘溢出、WKB直通。每引擎1次预热+3次独立进程测量，文件缓存未清空，无CPU亲和/独占负载控制。时间包含读取、过滤、Arrow物化和相同摘要生成，不是引擎纯扫描速度；进程内存不是DuckDB引擎预算。

| 引擎 | 端到端中位数 | CPU中位数 | 峰值工作集最大值 |
|---|---:|---:|---:|
| arrow | 5.9162 s | 6.0156 s | 499.59 MiB |
| duckdb | 7.5901 s | 7.4844 s | 478.22 MiB |

768MiB是测量结果验收阈值，不是操作系统硬内存限制。子进程60秒超时只终止本原型子进程，不接触原API/Worker。R1-17实际1KB内存预算引发原生OOM，说明预算拒绝并非前端显示。没有证据支持“DuckDB一定更快”；本例Arrow端到端更快，DuckDB工作集略低。

## 唯一运行测试ID及最终结果

| ID | 测试 | 状态 |
|---|---|---|
| R1-01 | Fixed cp314 imports and official CLI offline | PASS |
| R1-02 | Real WKB/CRS/schema/coordinate and geometry audit | PASS |
| R1-03 | All real nested fields and exact WKB Arrow/DuckDB parity | PASS |
| R1-04 | Space and attribute filtering including empty output | PASS |
| R1-05 | Country aggregation | PASS |
| R1-06 | Public official reader local I/O seam parity | PASS |
| R1-07 | GeoParquet export exact WKB and CRS with explicit adapter | PASS |
| R1-08 | Official GeoJSON writer geometry precision and identity | PASS |
| R1-09 | Detect official strict/inclusive boundary incompatibility | PASS |
| R1-10 | NULL invalid WKB and integer/decimal precision | PASS |
| R1-11 | Corruption and missing fields reject | PASS |
| R1-12 | Arrow to DuckDB and back | PASS |
| R1-13 | Independent concurrent local readers | PASS |
| R1-14 | Actual exit73 after read and reopen | PASS |
| R1-15 | Network and SQLite denied before execution | PASS |
| R1-16 | Same cp314 fair repeated local benchmark and resource evidence | PASS |
| R1-17 | 1KB原生内存限额真实拒绝 | PASS |
| R1-18 | DuckDB原生损坏/缺字段异常拒绝 | PASS |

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
| R1-S01 | 固定官方Wheel SHA256、RECORD与必需依赖闭包 | PASS | closure-checks.json / license-register.json |
| R1-S02 | 独立cp314环境无索引离线安装 | PASS | offline-install-maintenance.log / maintenance-requirements.lock |
| R1-S03 | 运行包许可证与NOTICE登记 | PASS | license-register.json / licenses/；不等于全部第三方资产终审 |
| R1-S04 | 候选版本生产安全门槛 | FAIL | CVE-2026-92287.json；PyArrow23.0.1落入影响区间，CISA-ADP CVSS3.1 8.1 HIGH；未升级生产依赖 |
| R1-S05 | 完整静态原生依赖版本、资产许可与原生漏洞闭包 | BLOCKED | native-artifacts.json；只有文件身份/PE导入及供应商声明，缺少完整构建SBOM/静态嵌入版本/字体资产终审 |
| R1-S06 | CycloneDX模型与引用校验 | PASS | sbom-final-model-validation.json；71组件，非完整JSON Schema或原生SCA |
| R1-S07 | pip-audit实际OSV查询 | PASS | pip-audit-maintenance.json；10包返回0已知项，供应商交叉查询发现遗漏，不能据此宣布安全 |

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

## 最终复核补充

R1-11是适配入口拒绝，DuckDB分支先经Arrow Schema预检，不单独证明原生DuckDB异常。新增R1-18直接对同一已存在损坏文件及健康文件缺字段执行受限原生SQL，取得DuckDB异常，独立证据为`native-error-probe.json`；R1-18 PASS，最终运行ID为18个。旧结果中的`unexpected_outbound_events: []`是常量占位，不能作为流量观测；见`measurement-qualifications.json`，原JSON未改写。

本轮目录测试18项PASS，渲染/只读复查均通过；重复运行同一18个目录ID不累计为36项。首次目录门禁因10份新增第三方LICENSE.md未登记而失败，保留`coverage-render.log`和`coverage-check.log`；逐份识别并作为第三方参考证据登记，最终结果见`coverage-final-render.log`、`coverage-final-check.log`。没有删除许可证或修改门禁。

其他准备尝试也单独保留：`wheel-acquisition-first.log`记录orjson全历史元数据超过单响应上限后安全停止，后用官方确认的精确版本元数据重试；`runtime-probe-first.log`记录独立环境未安装requests而导致辅助探针导入失败，后续正式验证不依赖该下载模块；`sbom-generation-first.log`是dry-run产生的空SBOM，不是扫描通过证据，后续真实查询生成10包BOM再补充原生文件与CVE。下载统计并发问题前件及对账过程见`acquisition-before-counter-reconciliation.json`和`acquisition.json`。这些准备记录不计为额外运行用例PASS。
