# OSS-01.2-R2 安全与原生供应链报告

任务：OSS-01.2-R2。日期：2026-11-16（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。本轮为隔离补验，不是生产升级。

## 修复版本证据

官方[Apache安全公告](https://security.apache.org/projects/arrow/CVE-2026-92287.cve.json)与[CVE官方记录](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/92xxx/CVE-2026-92287.json)确认PyArrow>=8,<26受影响，26.0.0开始默认禁用文件控制KMS URL转发。CNA moderate与CISA-ADP CVSS8.1 HIGH同时保留，不互相覆盖。

本轮选择[26.0.1正式补丁版](https://arrow.apache.org/release/26.0.1.html)（2026-11-03），不是自行构建Alpha/Beta。Windows cp314 Wheel为`pyarrow-26.0.1-cp314-cp314-win_amd64.whl`，29757743字节，SHA256 `492dc499097968e51cac46e03e0054c68dd3c5f39d75098343f5ad05ec79f7df`。下载来自官方PyPI元数据所列files.pythonhosted.org，哈希一致；不等于已经证明所有静态组件来源。

R2-F18使用无令牌、无网络的合成KmsClient实际加密/解密：23.0.1回调收到fixture.invalid文件内URL；26.0.1的read_kms_url=False，回调为DEFAULT，无文件URL。目标CVE默认行为修复已经动态验证。没有执行真实KMS、令牌泄露或攻击请求。若未来显式启用read_kms_url=True仍须应用校验主机，不能将修复解释成任意不可信加密文件均安全。

官方其他公告逐项记录：CVE-2026-25087由23.0.1修复，当前26.0.1不在其范围；Arrow Rust独立crates公告不能套用为PyArrow C++命中或清除。未新增Arrow Rust crate。原生产23.0.1仍未升级，R1历史安全FAIL不被本轮隔离通过改写。

## 扫描边界

公开OSV querybatch和实际pip-audit2.10.1均查询10个固定SDK基础运行包，结果无已知条目；[pip-audit-command.json](../../oss/evidence/oss_01_2_r2/pip-audit-command.json)记录真实命令/exit0。扫描器不是唯一依据。Python包查询不能覆盖全部静态C/C++/Rust代码、OS库和字体资产。未知原生CVE数量不填0。

准备脚本Requests.trust_env=False、无跳转、固定公开主机，未装配或读取生产凭据；pip-audit使用空白独立HOME/cache及筛选环境。没有宣称整台电脑无凭据或完成全机流量取证。

## 原生与资产审查

- pefile2024.8.26实际解析68个PE文件（DLL/PYD/PE），登记SHA、架构、普通及延迟导入和版本资源；不仅按文件扩展名识别。
- 54个直接导入名：37项找到单文件、3项多候选、14项Windows API-set契约。记录Python/System32原文件摘要和PE版本资源，但没有将静态路径搜索当作真实Windows Loader轨迹或完整OS供应链签名验证。
- Arrow运行API确认C++26.0.1、MSVC19.44、release构建与可用压缩codec。47条上游源码默认第三方版本单独登记，**不冒充实际Wheel静态链接版本**。
- 571项附带字体/资源文件逐项记录摘要及许可头。包MIT、Apache等声明不能自动证明每个字体的独立来源和授权。
- Shapely附带GEOS3.14.1运行版本与LGPL-2.1-or-later义务单列；NumPy复合许可、orjson MPL-2.0 AND (Apache-2.0 OR MIT)、tqdm MPL-2.0 AND MIT、DuckDB实验Spark Apache子树均保留。

### 新发现：源码与构建绑定缺口

Wheel.cpp_build_info显示git_id=9e5d6978e9acf372cc989aaaf94e863fe8582c90、git_description=apache-arrow-26.0.1-rc1；正式注释标签解引用提交为dff77c5d4dced6be5209a6299b7cebe6131125e3。官方提交比较首次404，无法进一步证明两者关系。[source-binding-gap.json](../../oss/evidence/oss_01_2_r2/source-binding-gap.json)。这不推断Wheel恶意，也不把官方稳定包改称开发发行；但完整来源构建证明明确BLOCKED。不能用26.0.1源码defaults填补所有二进制实际版本。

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


数据库/API/Schema/Worker/UsageLedger/BusinessIngress/Single Owner/UNKNOWN/发送围栏及生产依赖未修改；无真实Provider、企业线索采集、业务写入、Owner登记、Git提交或推送。公开包、公告及漏洞元数据准备使用HTTPS，不能称全任务外部请求为0。历史OSS-01.2/R1结论与首次失败保留。不自动进入下一阶段。
