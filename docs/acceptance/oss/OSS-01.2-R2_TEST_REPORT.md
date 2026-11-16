# OSS-01.2-R2 测试报告

任务：OSS-01.2-R2。日期：2026-11-16（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。本轮为隔离补验，不是生产升级。

## 实际执行与去重

18个唯一功能ID，各对照23.0.1与26.0.1两种配置，最终36个配置执行通过；不是36项不同业务能力。原版本首次17 PASS/1 FAIL，R2-F17因三列样本不符合旧Adapter完整Schema而正确拒绝。保留baseline-first全部原件，改用前轮现存extended-v1合成文件复测通过；同时保留缺字段必须拒绝断言。固定版首次18 PASS/0 FAIL。两侧后补F17模块来源记录只是定向复测，不累计新ID。另有2个跨版本/约束检查，及9项安全检查（6 PASS、3 BLOCKED）。不把R1的18项计入本轮。

| ID | 实际检查 | 23.0.1最终 | 26.0.1 |
|---|---|---|---|
| R2-F01 | Fixed cp314 imports and official CLI offline | PASS | PASS |
| R2-F02 | Real WKB/CRS/schema/coordinate and geometry audit | PASS | PASS |
| R2-F03 | All real nested fields and exact WKB Arrow/DuckDB parity | PASS | PASS |
| R2-F04 | Space and attribute filtering including empty output | PASS | PASS |
| R2-F05 | Country aggregation | PASS | PASS |
| R2-F06 | Public official reader local I/O seam parity | PASS | PASS |
| R2-F07 | GeoParquet export exact WKB and CRS with explicit adapter | PASS | PASS |
| R2-F08 | Official GeoJSON writer geometry precision and identity | PASS | PASS |
| R2-F09 | Detect official strict/inclusive boundary incompatibility | PASS | PASS |
| R2-F10 | NULL invalid WKB and integer/decimal precision | PASS | PASS |
| R2-F11 | Corruption and missing fields reject | PASS | PASS |
| R2-F12 | Arrow to DuckDB and back | PASS | PASS |
| R2-F13 | Independent concurrent local readers | PASS | PASS |
| R2-F14 | Actual exit73 after read and reopen | PASS | PASS |
| R2-F15 | Network and SQLite denied before execution | PASS | PASS |
| R2-F16 | Same cp314 fair repeated local benchmark and resource evidence | PASS | PASS |
| R2-F17 | Unmodified project local selector and OvertureAdapter | PASS | PASS |
| R2-F18 | CVE default KMS URL forwarding original versus fixed | PASS | PASS |

实际命令（从项目根运行，长输出存独立日志）：

```powershell
.\.pytest-tmp\oss-01-2-r2\env-baseline\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name baseline-first
.\.pytest-tmp\oss-01-2-r2\env-baseline\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name baseline-fixture-retest --only R2-F17
.\.pytest-tmp\oss-01-2-r2\env-fixed\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name fixed-first
.\.pytest-tmp\oss-01-2-r2\env-baseline\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name baseline-project-evidence --only R2-F17
.\.pytest-tmp\oss-01-2-r2\env-fixed\Scripts\python.exe -B prototypes/oss_01_2_r2/validate.py --run-name fixed-project-evidence --only R2-F17
```

## 相同输入与兼容边界

R1官方2026-10-21.0 divisions子样本直接复制，未新下载真实数据。11553行、21列、GeoParquet1.1.0、Point WKB；源文件的crs缺省按OGC:CRS84解释。不是places企业数据，不证明UEN、行业准入或CRM映射。[sample-provenance.json](../../oss/evidence/oss_01_2_r2/sample-provenance.json)保留父对象URL、原获取行组方式、许可及实际子样本SHA；父对象完整SHA原未知，不补造。

R2-X01实际核对两版本全字段输出digest、bbox/国家过滤及原项目selector/adapter的输出digest一致。R2-X02实际检测修复版与原pyarrow>=18,<24冲突，预期拒绝成立；不是当前生产依赖解算已通过。

R2-F17直接运行原select_local_records和OvertureAdapter，只替换本地I/O接缝。为原项目的Pydantic/Requests等依赖只读追加原.venv路径，候选Arrow已先从R2环境加载并校验路径。实际借用模块和SHA另存两侧project-evidence/results.json。这不是整项目干净环境安装或全量业务/API兼容验收；SDK基准SBOM十包也不等于整项目SBOM。

SDK严格bbox与项目包含边界的差异仍被检测，不能不加适配就替换；DuckDB维持enable_geoparquet_conversion=false，显式保留geo/CRS映射，关闭外部访问及扩展自动安装。

## 资源与性能

[machine.json](../../oss/evidence/oss_01_2_r2/machine.json)。同一CPython3.14.5、Windows x64和相同导入；实际样本重复16倍（184848行），不宣称是新增独立官方观测。每个引擎4个子进程样本，首轮warmup不计中位，余3轮计中位。未清OS缓存，准备工作和机器后台负载未做严格隔离；下表只描述本轮观察，不能推导普遍性能倍数。

| 环境/引擎 | 中位秒 | CPU中位秒 | 进程峰值MiB |
|---|---:|---:|---:|
| baseline / arrow | 12.8681 | 12.8906 | 500.45 |
| baseline / duckdb | 14.1463 | 13.8750 | 479.17 |
| fixed / arrow | 3.1009 | 3.2031 | 462.88 |
| fixed / duckdb | 3.1958 | 3.2031 | 443.98 |

DuckDB缓冲上限128MB、1线程；PyArrow扫描批512、两种readahead均1。768MiB是实测验收阈值，不是OS硬内存上限。并发独立读取和exit73后重开通过，输入SHA不变；这是无状态文件读取恢复，不是重新验收Worker检查点。

## 安全检查

| ID | 检查 | 状态 | 证据（本轮目录） |
|---|---|---|---|
| R2-S01 | Pinned Wheel hashes/RECORD and SDK Python dependency edges | PASS | wheel-record-checks.json |
| R2-S02 | Vendor/CVE boundary and real offline KMS default forwarding mitigation | PASS | apache-cve-current.json; fixed-first R2-F18 |
| R2-S03 | OSV query and pip-audit executed for 10 pinned SDK runtime packages | PASS | osv-fixed-querybatch.json; pip-audit-fixed.json |
| R2-S04 | Declared package SPDX expressions parsed and LICENSE/NOTICE retained | PASS | license-register.json |
| R2-S05 | CycloneDX official JSON Schema, model and reference validation | PASS | sbom-final-validation.json |
| R2-S06 | PE/delayed imports and non-code asset identities inventoried | PASS | native-assets.json; noncode-assets.json; windows-direct-runtime-dependencies.json |
| R2-S07 | Complete exact static native version and CVE closure | BLOCKED | native-closure-blockers.json; source-declared-components.json |
| R2-S08 | All third-party assets licenses/NOTICE obligations finalized | BLOCKED | noncode-assets.json; license-register.json |
| R2-S09 | Exact native source-to-Wheel reproducible build provenance | BLOCKED | fixed-runtime-build-info.json; release-tag-dereferenced.json; source-binding-gap.json |

运行测试中禁止Python网络/SQLite/非白名单子进程，DuckDB禁止远程读/扩展，SDK仅接入固定本地数据集。没有全机原生网络抓包或OS防火墙证明，原生/全机未测流量为未知，不写成零。[measurement-qualifications.json](../../oss/evidence/oss_01_2_r2/measurement-qualifications.json)

首次基线命令工具缺失、沙箱DNS失败、raw地址复位、审计工具获取首次失败、稀疏fixture失败、源提交比较404均单独保留。格式/模块来源补录不覆盖原日志。完整汇总见[results-summary.json](../../oss/evidence/oss_01_2_r2/results-summary.json)。GB级数据、真实企业places、多平台、GUI、真实传输接管、生产全量业务测试均NOT RUN。


数据库/API/Schema/Worker/UsageLedger/BusinessIngress/Single Owner/UNKNOWN/发送围栏及生产依赖未修改；无真实Provider、企业线索采集、业务写入、Owner登记、Git提交或推送。公开包、公告及漏洞元数据准备使用HTTPS，不能称全任务外部请求为0。历史OSS-01.2/R1结论与首次失败保留。不自动进入下一阶段。
