# OSS-01.2-R1 正式验收报告

任务日期：2026-11-15。根目录：`D:\Thoma\Codex files\verdantrock-tech-app`。分支/HEAD：`main / 936696d5d44dfacbc26415bf59d56bc88dce1fad`。

本轮仅技术补验，不做生产替换。原 OSS-01.2 报告、首次失败、全部旧原型和证据保留；本轮独立证据位于 `docs/oss/evidence/oss_01_2_r1/`，测试环境/包/数据位于 `.pytest-tmp/oss-01-2-r1/`。没有修改业务代码、正式数据库、Worker、UsageLedger、BusinessIngress、授权/预算/来源配置或生产依赖；没有Git提交或推送。

公开包、行政区样本和漏洞元数据准备**确实使用了外部HTTPS**，与测试运行时的离线拒绝分开。没有企业线索采集、实际业务入库、真实Owner或政策动作。本轮不是“所有外部请求为0”。

## 最终结论

**补验审计已完成；离线功能技术验证通过，整体仅部分通过，生产替代条件未满足。**

最终18个唯一运行用例PASS/0 FAIL；安全检查5 PASS、1 FAIL、1 BLOCKED。首次停滞、6项失败、9项失败及复测原件均保留，不重复计算相同测试ID。

最重要的未解决事项是PyArrow23.0.1命中CVE-2026-92287（CISA-ADP 8.1 HIGH）和完整原生供应链审查BLOCKED。明文离线路径不启用该CVE触发功能，不等于组件已获得安全准入。真实业务代码、生产依赖与授权未变，未擅自修复或掩盖高危问题。

## 验收标准逐项核对

| 标准 | 状态 | 判断 |
|---|---|---|
| 固定官方工具包及全部必需Python依赖、离线安装 | PASS | overturemaps2.1.1及10包锁定，Wheel SHA与RECORD、离线安装证据 |
| 同Python3.14 Windows的Arrow/DuckDB兼容 | PASS | 原始1.5.3问题保留；维护候选1.5.6实测，WKB直通与元数据显式绑定 |
| 真实公开GeoParquet样本与可追溯许可 | PASS | 官方2026-10-21.0 division完整行组，11553行；ODbL，非企业/生产数据 |
| 同文件、字段、筛选、精度与输出一致 | PASS | Arrow/DuckDB相同记录；SDK完整reader等值，默认bbox边界差异仍存在 |
| 不改变原系统运行/业务准入 | PASS | 无业务源码/API/Schema/Worker/账本/授权更改；最终integrity.json |
| 独立并发读取、异常退出及重新读取 | PASS | 两个真实子进程、exit73后同文件重新读取；不是Worker恢复验收 |
| 请求/内存/资源使用数据与多次对照 | PASS | 真实派生约31MiB，CPU/RSS、多次进程，原生OOM拒绝；非全球规模 |
| Python依赖树、基础许可、SBOM产物 | PASS | 10运行包、28工具包树，71组件SBOM和模型验证 |
| 当前固定候选满足生产漏洞门槛 | FAIL | 官方高危版本命中；OSV零结果不足以清除 |
| 完整静态原生闭包/资源许可/原生漏洞终审 | BLOCKED | 缺完整可信构建SBOM、静态版本及资产许可证据 |
| 真实Owner/SSO/来源授权/真实企业采集/生产业务 | NOT APPLICABLE | 未授权，未执行 |
| GB级/非Point实际样本、多平台/发布 | NOT RUN | 没有相应实测证据 |

## 技术选择

| 组件 | 决策 | 适用范围与限制 |
|---|---|---|
| PyArrow 23.0.1 | CONDITIONAL | 保留当前明文、已校验本地文件读取主方案；预读使用1，不能用本轮观察到停滞的双零配置。命中CVE-2026-92287版本范围，不能批准新增生产接管、KMS或分发；修复版26.0.0与项目`<24`约束冲突，需另行兼容评审，未自动升级。 |
| DuckDB 1.5.3 | REJECT（作为新接管候选） | 本轮确实复现默认GeoParquet→Arrow内部异常；只作为历史/比较环境保留，不推荐新接入选此旧维护版本。没有据此虚构其必然存在某个CVE。 |
| DuckDB 1.5.6 | CONDITIONAL | 当前cp314环境离线SQL/过滤/聚合/WKB直通已验证；必须设置`enable_geoparquet_conversion=false`后锁定配置、保留geo/CRS元数据映射和原业务围栏。未验证Spatial扩展、远程SQL/分布式场景或完整原生供应链。 |
| Overture官方overturemaps 2.1.1 | CONDITIONAL | 固定Wheel的CLI、公共reader本地I/O接缝、GeoJSON/GeoParquet writer已验证。网络、STAC及自动重试不能直接接入现有预算/发送围栏；SDK bbox严格不等号与现有包含边界不同，不能直接作为等价替代。依赖的PyArrow及原生许可限制共同适用。 |

不批准生产接管；不进入旧代码删除。可以保留原OvertureAdapter，未来仅讨论通用投影/读取/格式写出片段，继续自主控制来源权利、原企业身份与行业规则、Worker/唯一UsageLedger、UNKNOWN、原Key恢复、BusinessIngress、不可变回执及Windows身份。

## 数据、文件及Git

任务前已有11个未暂存修改及58个未跟踪文件，均属前序成果；本轮不清理、不重置。新增本轮prototype/evidence、6份正式MD及SBOM；唯一功能目录和对应派生文件按原生成器同步。详细前后状态、实际新增文件和允许的文档变更见`final-workspace.json`。

前后完整性检查覆盖499份保护文件、39份历史路径、31份原数据库、3份历史副本、74份模板、89项历史问题及23条禁用候选。最终摘要以`integrity.json`为准；没有打开原SQLite数据库执行查询/写入。旧OSS-01.2报告、原始失败记录和原型文件摘要不变。

数据库、API、生产依赖、授权/预算/来源配置变化：无；已有文件删除：无；Git提交/推送：无；HEAD/分支保持基线。公开样本准备使用过网络，不能写“真实外部请求全部为0”；正式业务采集/写入为0，测试Usage为不适用，没有人为创造Usage。

## 后续建议与负责人事项

建议审阅本轮高危漏洞和三组件CONDITIONAL限制，优先批准一个单独的PyArrow修复版兼容/供应链补验范围，明确是否允许调整现有版本约束。原生供应链和后续接管仍需独立批准。不建议现在进入生产替换，不自动启动OSS-01.3、旧代码删除或其他阶段。
