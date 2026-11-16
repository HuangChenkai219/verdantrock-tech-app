# OSS-01.2-R2 实施报告

任务：OSS-01.2-R2。日期：2026-11-16（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。本轮为隔离补验，不是生产升级。

## 实际工作

1. 新建独立R2基线，冻结2881份既存项目文件及原PyArrow环境文件，沿已批准文档迁移证明核对499/39/31/3保护组；保存原分支/HEAD/暂存区。首次可选工具PATH读取失败保留，改为明确NOT RUN，不伪造Rust版本。
2. 核实Apache/CVE/PyPI，下载26.0.1 cp314 Windows稳定Wheel并验SHA；复用R1固定其他九包及旧23.0.1 Wheel，全部只复制到R2。
3. 独立env-baseline/env-fixed/env-tools，pip以--isolated、--no-index、--no-cache-dir、--no-compile、--require-hashes安装；不修改生产.venv或约束。
4. 复用R1真实公开行政区样本和既存合成样本，重新执行18项两版本比较、原项目两条读取调用和无网络KMS默认行为对照。
5. 用pefile、官方版本源码、许可证、OSV及pip-audit开展审查。维护包、PE/延迟导入、非代码资产、静态未知及直接Windows依赖清单。
6. 新CycloneDX SBOM及官方Schema/模型验证；保留初稿、所有首次失败和独立复测。

架构变化：**无生产架构变化**。新增仅prototypes/oss_01_2_r2、.pytest-tmp/oss-01-2-r2与docs/oss/evidence/oss_01_2_r2；五份MD均在docs/acceptance/oss。catalog和INDEX按原生成器同步；features.json仅登记本轮需求/证据文档，159项业务能力/权限状态不升级。原型不被API/Worker加载。

## 代码/数据位置与命令

[commands.json](../../oss/evidence/oss_01_2_r2/commands.json)记已执行命令及版本、首次失败/复测。主要脚本：acquire.py（固定公开获取）、acquire_tools.py（审计工具独立重试）、security_sources.py（官方API备用来源）、validate.py（新运行测试）、supply_chain.py（基础清单）、enrich_sbom.py（资产/模型校验）、native_runtime.py（静态直接依赖）、summarize.py（证据汇总）、reports.py（报告）。

raw地址连接复位保留到source-acquisition-errors.json，官方API备用成功不删除初次日志；审计工具获取第一次连接失败保留acquisition-first.log，随后tools-retry独立成功。源提交比较404不猜测原因。

## 文件、数据库与配置

无已有业务文件删除/覆盖。无业务数据库打开、迁移、写入；无Schema/API/授权/预算/来源/正式依赖锁改动；R1所有旧原型与日志保留。实际新文件、允许的文档目录更新和最终Git差异见[final-workspace.json](../../oss/evidence/oss_01_2_r2/final-workspace.json)及[delivery-manifest.json](../../oss/evidence/oss_01_2_r2/delivery-manifest.json)。

报告和证据可以生成，不能据此宣布生产接管。新SDK基础SBOM不是原项目整体和审计工具整体SBOM；F17只读借用的原环境模块另有来源摘要，范围明确保留。


数据库/API/Schema/Worker/UsageLedger/BusinessIngress/Single Owner/UNKNOWN/发送围栏及生产依赖未修改；无真实Provider、企业线索采集、业务写入、Owner登记、Git提交或推送。公开包、公告及漏洞元数据准备使用HTTPS，不能称全任务外部请求为0。历史OSS-01.2/R1结论与首次失败保留。不自动进入下一阶段。
