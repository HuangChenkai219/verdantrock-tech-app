# OSS-STRATEGY-01 开源复用策略调整与 R3 后续任务重规划验收报告

## 1. 基本信息

日期：2026-11-17（Asia/Shanghai）。任务性质：原则、文档与规划调整，不是生产组件替换。分支 `main`；HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`。本任务编号用于归档，不改变原OSS任务ID或历史问题ID。

原始证据：[oss_strategy_01](../../oss/evidence/oss_strategy_01/)。[基线](../../oss/evidence/oss_strategy_01/baseline.json)记录既有工作区及历史文件SHA；[最终完整性](../../oss/evidence/oss_strategy_01/final-integrity.json)记录实际文件变化。最终结论以本报告及实际检查结果为准。

**最终交付：CONDITIONAL。** M1–M4策略与规划工作已完成，19项覆盖门禁单元测试、12项文档专项核对通过，当前覆盖和位置检查通过。附加执行的旧迁移总校验存在一项既存FAIL（`.gitattributes`与更早归档快照不同）；没有修复或掩盖该旧差异。本次生产／历史数据保护核验通过；实际组件集成及生产替换均NOT RUN。

## 2. 目标、授权与策略差异

负责人明确软件仅供绿磐科技内部员工使用，不对外销售、不作为公共SaaS或商业软件发行。目标是优先复用成熟实现，降低重复开发，而非取消许可证和安全管理。

| 项目 | 原先规划 | 本次前向策略 |
|---|---|---|
| 统一前置 | 大量精力用于未来商业发行的字体、DLL、全产品履约材料 | 先验证实际技术价值；仅对拟用代码及实际部署方式检查适用条件 |
| 复用方式 | 偏重组件接入与供应链调查 | 明确允许后续获批任务复制、修改、移植成熟源码，保存来源和修改记录 |
| 许可判断 | 商业再分发问题频繁成为整个路线阻断 | 技术适合性、许可条件、执行授权三者分开；GPL／AGPL等按真实触发方式判断 |
| 安全门禁 | 已有漏洞、原生闭包和兼容性问题 | 仍保留实际拟用链路的必要检查；不因内部或离线自动放行 |
| 历史结论 | R1／R2部分通过；R3严格证明、未知资产和商业准入受阻 | 原文及证据保留；只调整未来任务适用范围，不变更历史FAIL／BLOCKED／UNKNOWN |

本轮未授权业务代码改动、生产依赖升级、数据库写入、字体／DLL修改、真实来源、生产接管、自动Git提交或后续子任务。

## 3. 实际检查资料与架构

读取并建立摘要的OSS历史MD共25份，包括OSS-01.0、01.1、01.2，R1／R2实施、测试、安全和决策，R3-00／01／02／03／04及04-01与配套规划／字体报告。逐文件路径、SHA及标题见[基线清单](../../oss/evidence/oss_strategy_01/baseline.json)。补充资料及关键结论见[审阅记录](../../oss/evidence/oss_strategy_01/reviewed-inputs.json)。

同时检查AGENTS、统一验收规范、catalog／INDEX、features及生成流程、Windows政策和Accepted架构基线；读取生产依赖声明、实际包METADATA、`providers.py`和受控Overture本地读取调用。现有系统已部分使用PyArrow，不存在本轮从零实现Parquet解析的理由。

保留Tauri2／React、Python／FastAPI、SQLite三库；不引入第二套调度、身份、授权或预算。Single Owner、来源权利、行业／企业身份、准入、UsageLedger、UNKNOWN、发送围栏、原Key恢复和BusinessIngress是业务核心，继续自主控制。

## 4. 实际交付与组件评价

- [当前复用与来源登记规范](OSS_OPEN_SOURCE_REUSE_POLICY.md)：内部使用情境、A–D体系、适用许可义务及最小复用台账。
- [OSS总体实施规划](OSS-01_IMPLEMENTATION_PLAN.md)：保留原路线ID，按技术收益推进局部复用与受控接管。
- [R3-04后续重规划](OSS-01.2-R3-04_INTERNAL_USE_REPLAN.md)：清楚替代旧规划的未来前置条件，原历史文件不变。
- [37项组件登记](../../oss/component-evaluation.json)：33个历史专项候选及4个相关组件；采用等级A 2、B 12、C 12、D 11，分别记录技术等级、许可、版本／Commit、复用方式、技术价值、安全／兼容条件和集成难度。等级不表示已安装或已集成。

未发现另一份独立现行OSS总体实施计划；既有总体路线分布在OSS-01.1及R3-04历史报告中。因此新增当前总体规划和明确的前向重规划，通过AGENTS和原统一索引指向它们，避免改写已验收历史正文。

历史版本及维护信息不是本轮最新上游版本查询。除已追溯的候选Arrow源码Commit外，其余未核实Commit明确UNKNOWN；实际生产包版本由METADATA读取，候选版本由既有固定材料确认。未重新做33个仓库的全量成熟度、CVE或许可证终审，也未将仓库级许可当全部文件许可。

## 5. R3-04后续调整与验收标准

| 任务 | 新目标 | 必要前置与验收 |
|---|---|---|
| 04-02 | 最小离线源码复用与价值原型 | 独立批准；同文件／schema／bbox／limit对照、来源许可登记、无联网和业务写入；没有净收益可保留原实现 |
| 04-03 | 受控适配及必要安全／兼容性闭环 | 02有价值、具体修改范围获批；保留DTO、来源、资源限制、预算／UNKNOWN、围栏；实际依赖关键漏洞和冲突不得跳过 |
| 04-04 | 内用接管、适用许可履约及退役准备 | 03关键条件关闭及独立批准；Windows／后端一致、历史和单一权威、回退、实际义务落实；旧代码删除另批 |

全量未知字体商业授权、假设对外DLL分发、全产品商业履约包不再是纯读取函数原型的普遍前置。实际带入的字体或DLL仍需定向许可；未确定交付范围的571资产没有被声称已排除。R3-01严格C层构建证明、R3-02原生严重风险未由此关闭。没有开始上述子任务。

## 6. 许可证及来源管理

保留实际版本的许可证、版权、适用NOTICE、固定Commit／文件SHA、复制位置及修改差异。GPL内部私用与对外传递分开；AGPL修改版远程网络交互可能触发源码提供；MPL、LGPL和运行库例外按覆盖文件及实际链接／部署判断。内部使用不是所有许可的豁免，独立业务代码也不因同包机械承担全部第三方义务。

本轮只读查询GNU、Mozilla、Apache官方许可资料，公开查询记录及获取限制见[许可资料记录](../../oss/evidence/oss_strategy_01/license-source-review.json)。未接触账号、Token或付费API，未联系作者或接受条款。没有查询或调用真实企业数据源；公开文档访问不是线索采集。详细规则及官方链接见[规范第3节](OSS_OPEN_SOURCE_REUSE_POLICY.md#3-内部使用许可证判断)。

## 7. 实际验证

正式检查结果见[检查记录](../../oss/evidence/oss_strategy_01/validation-results.json)；每项命令及退出码独立保留。不把历史功能测试计为本轮新运行。

| 检查ID | 实际执行 | 最终结果 |
|---|---|---|
| DOC-01 | 原 `archive.py check-location --summary` | PASS；1035份MD扫描快照，目录外正式报告0 |
| DOC-02／03 | 原 `task_documents.py check`、`verify` | PASS；任务文档位置及既有迁移内容核验 |
| DOC-04 | 原 `relocate.py verify` | **FAIL**；仅`.gitattributes`与旧归档广义快照不同；499／39／31／3组无摘要错误 |
| DOC-05 | `pytest tests/test_feature_coverage.py -q`，独立临时目录和XML | **19 PASS，0 FAIL**；不访问业务库，不运行Provider |
| DOC-06／07 | 原 `feature_coverage.py --render`及不带参数的复查 | PASS；159功能、1858控件、215 API、719源码、364需求文档；功能状态未提升 |
| DOC-08 | `git diff --check`，既有CRLF规则 | PASS |
| POL-01～12 | 37组件完整性、33原候选覆盖、字段、权限、旧报告、目录、签名、链接与依赖声明核对 | **12 PASS，0 FAIL** |
| 完整性核验 | 当前基线逐文件与历史保护组独立比对 | PASS；无非允许变更，本地链接无失效 |

8项命令检查最终7 PASS、1 FAIL；12项文档专项核对12 PASS。19项pytest节点属于DOC-05内部测试，不再与命令层统计相加；重复生成和复查不增加唯一测试数。原XML、首次日志及独立复查均保留。

首次DOC-06／07因新INDEX尚未更新活动需求签名而失败；人工核对新增目录行后仅更新权威签名，使用原生成器复查通过，没有放宽检查器。DOC-04不重跑、不改旧基线或白名单；[差异调查](../../oss/evidence/oss_strategy_01/known-baseline-discrepancy.json)记录其旧／新摘要。当前`.gitattributes`与本轮、R3-04规划、04-01及当前HEAD摘要完全相同，故能确认不是本轮引入；不猜测原历史变更原因，也不把本轮完整性PASS替代旧总校验FAIL。

执行前未识别旧`relocate.py verify`会回写历史`relocation-integrity.json`的副作用。发现后将[新观察](../../oss/evidence/oss_strategy_01/legacy-relocation-verification-observation.json)保存在本任务目录；核对当前HEAD对象与任务前原SHA完全相同后，精确恢复原字节（SHA `30eec310bac249c7c5f828c861f8c90eacd0531174c1c93d8d19564e481a93e6`）。没有使用checkout／reset，没有修改检查器或保护基线，最终逐文件比较确认历史结果文件不变。

本轮业务、Windows原生、Arrow／DuckDB功能或性能测试均 **NOT RUN**，因为未改变相应代码；没有把旧18项功能或字体18项检查重复计数。相关严重新漏洞排查亦未在本规划任务重做，不能解释为漏洞已清零。

## 8. 文件及生产保护

新增4份MD、组件JSON和本任务非MD证据／只读验证辅助脚本。仅修改AGENTS新增策略段及原catalog／INDEX、features需求文档映射和原生成器派生文件。实际SHA和精确列表见[交付清单](../../oss/evidence/oss_strategy_01/delivery-manifest.json)。没有删除、移动或覆盖历史报告。

8份最终改变的既有文件为：`AGENTS.md`、`docs/acceptance/catalog.json`、`docs/acceptance/INDEX.md`、`docs/acceptance/platform/generated/REQUIREMENTS_INDEX.md`、`docs/coverage/features.json`、`docs/coverage/inventory.json`、`docs/coverage/SOURCE_MAP.json`、`docs/coverage/check-result.json`。其余本轮新增内容均在本报告所列OSS文档／登记及专属证据目录。没有数据库、Schema、API、运行配置、生产锁文件或第三方资产的净变化。

开始前已有7份活动目录修改、572份未跟踪文件、暂存为空。基线命令统计573未跟踪，其中1份为本任务刚新增的只读审计脚本；该差异已说明，不将其混入前序成果。原业务文件、生产依赖及锁、数据库、候选文件、89项历史问题和来源配置均纳入既有文件或保护摘要比对。AGENTS不在499保护组，修改属本次明确授权；旧历史清单原文不改。

最终仍为同一分支／HEAD，暂存区及索引字节不变，最终8份tracked修改（原7份活动文件继续保留，另加AGENTS），未跟踪总数以[最终Git清单](../../oss/evidence/oss_strategy_01/final-integrity.json)为准。3613份既有文件逐项检查，非允许变化0；25份历史OSS MD完整保留；499保护文件、39路径基线、31数据库、3副本、68原PE、生产PyArrow756文件及571原字体均匹配原摘要。没有Git提交、推送、切换、清理或暂存。

## 9. 未完成事项与结论边界

当前生产PyArrow仍23.0.1，`pyarrow>=18,<24`未改，其已知安全问题没有被修复或放行。候选26.0.1相关实际原生版本／漏洞与兼容性条件、独立构建证明和部分来源Commit仍需按实际采用范围处理。DuckDB和Overture的历史离线通过不代表完整项目接管通过。

字体最新9／55／507投影及商业分发BLOCKED保留；无需现在继续全量商业审计，但未来实际带入未知资产不能忽略权利。真实Owner、SSO、来源准入及生产授权均不在本轮验收。

**M1–M4交付已完成；总体CONDITIONAL的保留条件是已如实登记的旧归档总校验FAIL，不是要求先恢复全量商业分发审计。** 该既存差异不等于新增组件技术缺陷；其是否另行对账由负责人决定，本任务没有擅自修复或使之变为PASS。

本报告不授予实际集成或生产资格。建议负责人审阅新目标与04-02范围后单独批准最小离线复用原型；无需因假设商业发行而先完成全部字体审计。后续如实际采用新二进制，相关安全和兼容性条件仍必须满足。至此停止，不启动04-02／03／04或其他OSS阶段。
