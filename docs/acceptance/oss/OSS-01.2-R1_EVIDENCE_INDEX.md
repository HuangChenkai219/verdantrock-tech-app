# OSS-01.2-R1 统一证据索引

任务日期：2026-11-15。根目录：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。

本轮仅技术补验，不做生产替换。原 OSS-01.2 报告、首次失败、全部旧原型和证据保留；本轮独立证据位于 `docs/oss/evidence/oss_01_2_r1/`，测试环境/包/数据位于 `.pytest-tmp/oss-01-2-r1/`。没有修改业务代码、正式数据库、Worker、UsageLedger、BusinessIngress、授权/预算/来源配置或生产依赖；没有Git提交或推送。

公开包、行政区样本和漏洞元数据准备**确实使用了外部HTTPS**，与测试运行时的离线拒绝分开。没有企业线索采集、实际业务入库、真实Owner或政策动作。本轮不是“所有外部请求为0”。

所有路径以项目根目录为基准。只有真实存在的文件纳入最终manifest；SBOM、六份报告统一在`docs/acceptance/`，没有平行验收目录。

| 文件 | 可证明 | 不可证明 |
|---|---|---|
| `docs/oss/evidence/oss_01_2_r1/baseline.json` | 任务前Git/已有文件及保护组摘要 | 不证明包/公开数据安全 |
| `docs/oss/evidence/oss_01_2_r1/runtime-requirements.lock` | 初始1.5.3固定完整运行包和Wheel哈希 | 不是维护候选最终版本 |
| `docs/oss/evidence/oss_01_2_r1/maintenance-requirements.lock` | 1.5.6固定运行包与SHA256 | 不授予生产权限 |
| `docs/oss/evidence/oss_01_2_r1/scanner-requirements.lock` | 28包工具环境固定依赖 | 非生产依赖 |
| `docs/oss/evidence/oss_01_2_r1/acquisition.json` | URL/Range/响应体大小/文件SHA及计数对账 | 不包含完整父文件SHA或全机抓包 |
| `docs/oss/evidence/oss_01_2_r1/acquisition-before-counter-reconciliation.json` | 并发计数问题原始现场 | 不得改写成首次统计完整 |
| `docs/oss/evidence/oss_01_2_r1/real-sample.json` | 源URL/ETag/行组/Geo元数据/本地样本SHA | 样本为官方行组的离线重编码，不是整文件原样下载 |
| `docs/oss/evidence/oss_01_2_r1/sample-rowgroups.json` | 父文件footer及有界行组选择 | 不授予其他主题/企业来源许可 |
| `docs/oss/evidence/oss_01_2_r1/validation-diagnostic.log` | 真实文件零预读停滞位置 | 不是一次完整16用例结果 |
| `docs/oss/evidence/oss_01_2_r1/retest-readahead/tests.xml` | 10 PASS / 6 FAIL首次完整运行 | 保留失败，不代表最终状态 |
| `docs/oss/evidence/oss_01_2_r1/retest-compat/tests.xml` | 7 PASS / 9 FAIL配置调整失败 | 保留失败，不代表最终状态 |
| `docs/oss/evidence/oss_01_2_r1/final/tests.xml` | 初始1.5.3配置后16 PASS | 不新增16个独立用例 |
| `docs/oss/evidence/oss_01_2_r1/maintenance-final/tests.xml` | 维护候选1.5.6最终16 PASS | 仅离线范围 |
| `docs/oss/evidence/oss_01_2_r1/resource-probe.json` | R1-17原生内存限额拒绝 | 不是全机硬RSS限制 |
| `docs/oss/evidence/oss_01_2_r1/test-summary.json` | 18个运行ID去重统计 | 不包含历史测试或扫描格式重复 |
| `docs/oss/evidence/oss_01_2_r1/maintenance-final/performance.json` | 同环境多次CPU/内存/耗时原始数据 | 不是全球规模吞吐承诺 |
| `docs/oss/evidence/oss_01_2_r1/pip-audit-maintenance.json` | 实际OSV扫描10个固定包，结果为0 | 并不清除供应商已披露CVE |
| `docs/oss/evidence/oss_01_2_r1/CVE-2026-92287.json` | 官方CVE完整记录、影响区间、CISA8.1评分 | 未执行利用，无生产修复 |
| `docs/oss/evidence/oss_01_2_r1/security-summary.json` | 安全检查5 PASS/1 FAIL/1 BLOCKED | 不能提升为安全准入通过 |
| `docs/oss/evidence/oss_01_2_r1/license-register.json` | 实际包许可/NOTICE/RECORD及依赖登记 | 不等于全部字体及静态库终审 |
| `docs/oss/evidence/oss_01_2_r1/native-artifacts.json` | 60个DLL/PYD SHA和PE导入 | 不是静态嵌入版本的完整SBOM |
| `docs/oss/evidence/oss_01_2_r1/sbom-final-model-validation.json` | 71组件CycloneDX模型/引用校验 | 非原生SCA或完整JSON Schema验证 |
| `docs/oss/evidence/oss_01_2_r1/integrity.json` | 原始数据、旧证据、权限配置前后摘要 | 不取代生产业务验收 |
| `docs/oss/evidence/oss_01_2_r1/final-workspace.json` | Git前后及本次实际文件变化 | 未包含Git提交 |
| `docs/oss/evidence/oss_01_2_r1/delivery-manifest.json` | 交付文件与原始证据SHA清单 | 排除自引用清单本身 |

正式SBOM：`docs/acceptance/OSS-01.2-R1_SBOM.cdx.json`。离线Wheel与原始响应、运行环境和真实样本保留在项目内部`.pytest-tmp/oss-01-2-r1/`；该目录被既有Git忽略规则排除，报告与哈希证据可跟踪，不向仓库塞入大包，也未执行git add。

真实样本SHA256：`20a4552aacbba704f0820956056947c286378745c3c60d49414f91ddb0f2b3e5`；字节数2122972；发布版本2026-10-21.0。源整对象SHA未知，ETag不冒充SHA；官方许可页和各Range响应分别有SHA记录。

主要公开来源：[官方工具](https://github.com/OvertureMaps/overturemaps-py)、[固定PyPI包](https://pypi.org/project/overturemaps/2.1.1/)、[Overture云发布说明](https://docs.overturemaps.org/getting-data/cloud-sources/)、[数据署名与许可](https://docs.overturemaps.org/attribution/#divisions)、[Apache安全公告](https://security.apache.org/projects/arrow/)、[CVE原始记录](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/92xxx/CVE-2026-92287.json)。仓库标签/Release快照、下载元数据和漏洞JSON均保留；公开研究不是生产来源授权。

最终复核补充证据：`docs/oss/evidence/oss_01_2_r1/native-error-probe.json`直接验证原生DuckDB的损坏/缺字段异常，不经过Arrow Schema前置；`measurement-qualifications.json`解释旧JSON空外发字段和环境凭据边界，不篡改原件；`final-review-corrections.json`登记本轮报告纠正的摘要。
