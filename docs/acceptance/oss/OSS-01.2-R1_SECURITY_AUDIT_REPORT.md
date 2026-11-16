# OSS-01.2-R1 安全与供应链审查

任务日期：2026-11-15。根目录：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。

本轮仅技术补验，不做生产替换。原 OSS-01.2 报告、首次失败、全部旧原型和证据保留；本轮独立证据位于 `docs/oss/evidence/oss_01_2_r1/`，测试环境/包/数据位于 `.pytest-tmp/oss-01-2-r1/`。没有修改业务代码、正式数据库、Worker、UsageLedger、BusinessIngress、授权/预算/来源配置或生产依赖；没有Git提交或推送。

公开包、行政区样本和漏洞元数据准备**确实使用了外部HTTPS**，与测试运行时的离线拒绝分开。没有企业线索采集、实际业务入库、真实Owner或政策动作。本轮不是“所有外部请求为0”。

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

准备仅访问公开PyPI/官方样本/公开漏洞材料；未主动配置或使用生产业务凭据，无企业搜索、无生产Provider装配。子进程继承环境，Requests可能使用默认环境/proxy/netrc认证；本轮未进行凭据环境隔离取证，不能宣称全机或进程无凭据，也没有观察到泄露证据。下载缓存累计保存响应体89468259字节（85.32MiB），其中真实源数据片段约2.63MiB；响应体统计不是全机抓包。

测试原型拒绝Python socket/SQLite、拒绝不属于精确白名单的子进程。DuckDB关闭外部访问/自动扩展，限定本地测试目录并锁定配置。SDK本地I/O接缝防止创建S3连接；其原生HTTP重试/自动STAC功能没有纳入业务发送围栏，禁止据此放行。不是操作系统级绝对防沙箱逃逸证明。

## 安全检查状态

| ID | 检查 | 状态 | 证据 |
|---|---|---|---|
| R1-S01 | 固定官方Wheel SHA256、RECORD与必需依赖闭包 | PASS | closure-checks.json / license-register.json |
| R1-S02 | 独立cp314环境无索引离线安装 | PASS | offline-install-maintenance.log / maintenance-requirements.lock |
| R1-S03 | 运行包许可证与NOTICE登记 | PASS | license-register.json / licenses/；不等于全部第三方资产终审 |
| R1-S04 | 候选版本生产安全门槛 | FAIL | CVE-2026-92287.json；PyArrow23.0.1落入影响区间，CISA-ADP CVSS3.1 8.1 HIGH；未升级生产依赖 |
| R1-S05 | 完整静态原生依赖版本、资产许可与原生漏洞闭包 | BLOCKED | native-artifacts.json；只有文件身份/PE导入及供应商声明，缺少完整构建SBOM/静态嵌入版本/字体资产终审 |
| R1-S06 | CycloneDX模型与引用校验 | PASS | sbom-final-model-validation.json；71组件，非完整JSON Schema或原生SCA |
| R1-S07 | pip-audit实际OSV查询 | PASS | pip-audit-maintenance.json；10包返回0已知项，供应商交叉查询发现遗漏，不能据此宣布安全 |

## 整改和停止条件

保持生产依赖和当前业务权限不变。先由负责人审阅高危记录及升级兼容任务，再补齐原生供应链与许可证据；没有这些前置不建议生产接管。不能扩大本轮为自动修改`pyarrow<24`约束、真实采集或旧模块清理。

原始运行JSON的空外发列表是常量占位，不是实测清单。解释已单独登记到`measurement-qualifications.json`，没有覆盖原件。
