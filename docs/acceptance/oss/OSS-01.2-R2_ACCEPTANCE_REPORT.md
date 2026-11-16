# OSS-01.2-R2 正式验收报告

任务：OSS-01.2-R2。日期：2026-11-16（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。本轮为隔离补验，不是生产升级。

## 最终结论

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

任务基线main/936696d，已有301个跟踪删除、19个跟踪修改及631个前序未跟踪文件（归档迁移等既存成果）；首次基线快照多含本轮preflight记录1份，实际632。全部作为保护资产保留，不清理索引。原暂存为空。最终分支/HEAD/索引、新文件及文档同步变化见[final-workspace.json](../../oss/evidence/oss_01_2_r2/final-workspace.json)。

新增五份MD、独立SBOM/清单/日志/锁、原型脚本及隔离环境。仅更新catalog/INDEX与功能文档登记/原生成器派生资料，不删除旧文件或改变159项能力及权限状态。完整性见[integrity.json](../../oss/evidence/oss_01_2_r2/integrity.json)，包括499/39/31/3组、Workbuddy、问题89项、23个禁用来源、原PyArrow文件和前序未提交成果。旧历史文档路径使用既有获批迁移证明，不改保护基线。

主要遗留：静态精确版本/构建证明、571项资产许可终审、Windows完整运行库链、正式约束与生产兼容回归。Wheel构建git_id与正式标签不同且比较404，明确列为供应链缺口；官方PyPI哈希匹配和动态CVE验证不能替代该证明。Rust工具当前PATH不可用，记录NOT RUN；本轮无Rust修改，不据此判Rust测试通过。

最终组件决策：PyArrow26.0.1、DuckDB1.5.6、OvertureMaps2.1.1均CONDITIONAL；Windows原生供应链BLOCKED。**不具备生产依赖替换资格。** 建议负责人先审阅具体证据缺口，再决定供应商补证或可审计构建路径；不自动启动后续任务。

配套：[测试报告](OSS-01.2-R2_TEST_REPORT.md)、[安全供应链](OSS-01.2-R2_SECURITY_SUPPLY_CHAIN_REPORT.md)、[兼容决策](OSS-01.2-R2_COMPATIBILITY_DECISION.md)、[实施报告](OSS-01.2-R2_IMPLEMENTATION_REPORT.md)。原始证据索引见[evidence-index.json](../../oss/evidence/oss_01_2_r2/evidence-index.json)。


数据库/API/Schema/Worker/UsageLedger/BusinessIngress/Single Owner/UNKNOWN/发送围栏及生产依赖未修改；无真实Provider、企业线索采集、业务写入、Owner登记、Git提交或推送。公开包、公告及漏洞元数据准备使用HTTPS，不能称全任务外部请求为0。历史OSS-01.2/R1结论与首次失败保留。不自动进入下一阶段。
