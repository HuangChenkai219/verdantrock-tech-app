# OSS-01.2-R3-04-01 字体资产授权闭环验收报告

## 1. 基本信息与最终结论

任务：OSS-01.2-R3-04-01 Font Rights Closure。日期：2026-11-17（Asia/Shanghai）。工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。分支main，HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`。证据目录：[r3_04_01](../../oss/evidence/oss_01_2_r3/r3_04_01/)。

**本轮调查交付：CONDITIONAL；全部字体授权闭环及商业分发核准：BLOCKED。** 511项原UNKNOWN已完成本轮有界调查与独立处置登记；4项有内容级支持的条件许可路径，507项仍UNKNOWN。未新增PASS。原9项PASS、51项CONDITIONAL完整保留，新增条件项不代表当前包已履约。

| 最终字体状态 | 数量 |
|---|---:|
| PASS | 9 |
| CONDITIONAL | 55（原51＋新增4） |
| BLOCKED（字体许可决定） | 0 |
| UNKNOWN | 507 |
| 总数／内容组 | 571／569 |

商用核准门禁与许可状态分别记录：尤其glenyn仍UNKNOWN，但有商用需联系作者的明确待处理线索；没有取得许可，因此不能分发核准。未把缺证推断为全部侵权，也未把调查完成写成571项都可商用。

详细调查：[OSS-01.2-R3-04_FONT_RIGHTS_REPORT.md](OSS-01.2-R3-04_FONT_RIGHTS_REPORT.md)。本报告不验收04-02～04，不解决既有Microsoft、严格构建证明和原生安全问题。

## 2. 目标、范围与执行依据

实际读取AGENTS、统一验收及覆盖规范、[R3-04规划](OSS-01.2-R3-04_IMPLEMENTATION_PLAN.md)、[规划交付](OSS-01.2-R3-04_ACCEPTANCE_REPORT.md)、[R3-03验收](OSS-01.2-R3-03_ACCEPTANCE_REPORT.md)，解析其最终资产决定、最终风险矩阵、许可登记、569组及原始证据。R3-03完整目录文件建立摘要、JSON读取，前序manifest保持原样。

本轮只调查字体来源、许可、使用与未来交付范围，形成建议和新证据。没有修改生产依赖、业务源码、数据库、API、Schema、Worker、UsageLedger、BusinessIngress、Single Owner、UNKNOWN或发送围栏；没有安装包、导入／执行候选模块、真实采集、作者联系、购买或条款接受。

已批准范围内匿名公开查询实际发生，不能称全任务零网络。源码与数据源实际业务采集没有发生。

## 3. 基线与历史保护

[baseline.json](../../oss/evidence/oss_01_2_r3/r3_04_01/baseline.json)冻结3455份既有文件、571资产、569组和原9／51／511精确成员。开始时Git已有7份修改的活动目录文件、414份未跟踪文件，暂存为空；全部作为前序成果保留。

核验499保护文件、39路径基线、31原数据库、3历史副本、68原PE、生产PyArrow756文件及前序交付清单。已批准文档归档使用原字节还原映射核验；数据库／非报告按物理SHA核验，不改变任何保护基线。没有打开SQLite连接或执行迁移。

生产PyArrow23.0.1和`pyarrow>=18,<24`不变。89项问题及23条禁用来源不改；前序R1、R2、R3-00～03、规划阶段的报告、SBOM、首错和原资产不覆盖。

## 4. 实际完成工作

1. 逐路径验证571原文件SHA、大小、569组及原状态集合。
2. 静态检查项目调用、生产venv、候选元数据／CLI／资源加载与打包声明，逐字体记录三类环境。
3. 对511项原UNKNOWN读取原始头部／来源／版本／衍生线索并进行有界来源和许可核查，按六类调查家族分工，不假定工具MIT覆盖全部资产。
4. 固定维护者集合及figlet.js树，417项在至少一个树中取得精确Git blob交叉匹配；来源身份不当成许可。
5. 取得15份同一冻结tag带完整BSD许可的同名字体，严格对照：4份内容绑定通过、其余11份不足以按本规则提升。
6. 独立登记glenyn商用联系线索、benjamin作者站点精确副本、Lucida法律说明、ZIP底层字体不明与其他未决问题。
7. 形成571条权利记录、571条交付范围记录及511条处置提案，权限、义务、当前履约及最终分发资格分别判断。

**实际调查511／511**指每项已完成声明的有界流程和处置，不是已认证所有原作者权利，也不是511个独立作者网站均已访问。详细范围和查询限制在[字体调查报告](OSS-01.2-R3-04_FONT_RIGHTS_REPORT.md)及[调查摘要](../../oss/evidence/oss_01_2_r3/r3_04_01/investigation-summary.json)中明确记录。

## 5. 四项条件路径与507项未决

`banner.flf`、`bubble.flf`、`mnemonic.flf`、`script.flf`的冻结官方tag带许可版本，与原件的格式头（仅注释行数除外）、原注释前缀、完整字符数据严格一致；许可版本具有完整BSD三条款及免责声明。未来须按适用条款保留版权、全文和非背书材料，现有副本及交付履约仍未整改，故仅CONDITIONAL。

比对保留CRLF→LF以外的全部内容，包括结尾空行和可选参数。没有因为名称一致或大部分字符相同就推广许可；`slant`等参数差异和`shadow／standard`字符差异仍保留，`term`也未因粗略比较相同而提升。

4项证据及SHA：[counterpart-comparison-reviewed.json](../../oss/evidence/oss_01_2_r3/r3_04_01/counterpart-comparison-reviewed.json)。全部原511项的去向：[font-decision-transitions.json](../../oss/evidence/oss_01_2_r3/r3_04_01/font-decision-transitions.json)。不修改R3-03原决定或用新投影覆盖旧风险矩阵。

507项UNKNOWN包括未确认的原来源／授权、转换或派生作品、仅允许修改的文字、底层字体不明及实际内容不能严格绑定的情况。glenyn未取得商用确认；benjamin作者站点与原件一致但没有授权；Lucida材料的商业使用等条款不能自动覆盖所有转换／分发场景；6x10的公有领域声明未改写为CC0。

## 6. 使用范围和排除／替换建议

生产项目venv未观察到pyfiglet／OvertureMaps安装记录或字体目录，限定业务源码未发现字面量调用；不据此认证所有EXE或未来包排除字体。隔离候选571项均实际存在；OvertureMaps2.1.1声明pyfiglet依赖，CLI无子命令时使用slant横幅；通用pyfiglet默认standard。

| 未来交付分类 | 数量 | 解释 |
|---|---:|---|
| 拟纳入 | 0 | 未有负责人明确的最终范围 |
| 已明确排除于具体交付物 | 0 | 未有实际文件BOM支持排除 |
| 尚未确定 | 571 | 不由源码无命中或bundle关闭推定排除 |

[font-scope.json](../../oss/evidence/oss_01_2_r3/r3_04_01/font-scope.json)保留每项上下文、调用行号、原SHA与证据。

511项独立[处理提案](../../oss/evidence/oss_01_2_r3/r3_04_01/font-disposition-proposal.json)全部未执行：优先确认是否需要官方CLI／全部字体；对于slant、standard提出明确文字横幅或带许可版本／已有许可字体备选；不需要的未决字体提出精确未来排除，确需原设计则建议负责人决定是否获取特定许可。

每条提案有调用影响、CLI／默认行为、候选授权证据、未来离线兼容／BOM／通知测试和回退安排。仅使用API不自动移除依赖；删除文件、修改元数据或调用均须另行批准。本轮没有字体或代码变更；未来排除也不把原UNKNOWN改成PASS。

## 7. 数据结构、文件与架构变化

新增本验收和配套字体报告，均在`docs/acceptance/oss/`。非MD证据在本任务r3_04_01目录，包含：

- [font-rights.json](../../oss/evidence/oss_01_2_r3/r3_04_01/font-rights.json)：571条许可／权限／义务／证据／未决记录。
- [font-source-verification.json](../../oss/evidence/oss_01_2_r3/r3_04_01/font-source-verification.json)：47个HTTP观察及复用来源。
- [font-scope.json](../../oss/evidence/oss_01_2_r3/r3_04_01/font-scope.json)：三类环境与未来范围。
- [font-disposition-proposal.json](../../oss/evidence/oss_01_2_r3/r3_04_01/font-disposition-proposal.json)：511项未执行提案及备选。
- [schema-definitions.json](../../oss/evidence/oss_01_2_r3/r3_04_01/schema-definitions.json)：字段定义、枚举、范围和读取约定。
- 原响应、固定blob文本、对照、基线、首次失败、复核、命令及最终摘要。

仅更新原catalog／INDEX、features.json本轮需求与两份报告映射及原生成器派生资料。沿用`SOURCE-OVERTURE`、`WORKSPACE-DEVELOPMENT`，不提升159项业务功能状态、原生证据或生产授权。不建新Worker、许可数据库或第二套验收索引；无业务源码、依赖、锁、数据库、API、配置、资产的修改、删除或移动。

实际交付用途、路径、字节数及SHA见[evidence-index.json](../../oss/evidence/oss_01_2_r3/r3_04_01/evidence-index.json)和[delivery-manifest.json](../../oss/evidence/oss_01_2_r3/r3_04_01/delivery-manifest.json)。

## 8. 实际验证、首次失败与复核

本轮F01-C01～C18共**18项唯一证据／权限边界／字段检查，18 PASS／0 FAIL**，逐项结果见[validation.json](../../oss/evidence/oss_01_2_r3/r3_04_01/validation.json)；独立复核见[independent-review.json](../../oss/evidence/oss_01_2_r3/r3_04_01/independent-review.json)。这18项是本轮静态证据检查，不是R2历史18个运行功能ID。原目录的7条命令及文档修订后复核均成功；命令、门禁及日志见[command-results.json](../../oss/evidence/oss_01_2_r3/r3_04_01/command-results.json)。不将字体数量、请求数、门禁重复命令或旧19项coverage测试计为新增功能测试。

首次失败保留：PowerShell把两个通配路径作为字面参数交给rg，得到Windows路径错误；改用实际目录和rg过滤后完成只读搜索，见[first-failure-record.json](../../oss/evidence/oss_01_2_r3/r3_04_01/first-failure-record.json)。受限网络首次DNS失败、本机匿名查询后的真实200／404／连接／TLS错误均独立保存。figlet.js初猜LICENSE返回404，根据树中真实LICENSE.txt获取固定blob成功，没有创建占位材料。

首次字符比较和保留结尾的严格复核均保留：前者不是最终许可决定；后者发现term的结尾差异，因此只支持4项条件映射。没有降低规则以增加通过数，也没有覆盖失败响应。

独立只读复核重新计算571项身份、原9／51集合、511项覆盖、15份对照及6271处显式文件／SHA引用（129个不同文件），未发现严重或重要问题。主代理另在字段核对中修正草稿Lucida线索数量18→20，记录于[review-corrections.json](../../oss/evidence/oss_01_2_r3/r3_04_01/review-corrections.json)；没有更改任何字体决定或证据标准。

| 未执行项 | 状态／原因 |
|---|---|
| 候选字体渲染、CLI、PE执行与安装 | NOT RUN；明确禁止 |
| 生产或正式数据库测试／真实采集 | NOT RUN；本轮无授权 |
| R2性能、CVE行为及完整预算测试 | NOT RUN；不重复未受影响的历史验证 |
| 新生产安装包、真实商业发布 | NOT RUN；未来范围未确定，分发核准BLOCKED |
| 作者联系、付费许可、法律条款接受 | NOT RUN；需要负责人另外批准 |
| 04-02～04及生产替换 | NOT RUN；未启动 |

## 9. 验收标准逐项核对

| 标准 | 本轮判断与限制 |
|---|---|
| 571原路径及569内容组 | 全部核对；不合并路径或改变SHA |
| 511原UNKNOWN逐项调查／处置 | 511项有记录；有界调查不等于权利链全部认证 |
| 9 PASS／51 CONDITIONAL保护 | 原记录、成员和适用范围不改 |
| 所有提升有内容级证据 | 仅4项转CONDITIONAL，严格对照及完整许可可追溯；0新增PASS |
| 商用／修改／二进制分发分别判断 | font-rights逐字段记录，未知不推断为允许 |
| 未获可靠授权者保留UNKNOWN | 507项仍UNKNOWN；没有按年龄、MIT或公开下载放行 |
| 未闭环对象有未来方案 | 511条含条件留用／排除／替换／特定许可建议，全部未执行 |
| 文档、索引与本地链接 | 原工具门禁及最终JSON核验作为实际判据 |
| 生产、历史及Git保护 | 最终摘要逐文件比对；不重签基线、不提交Git |
| 完整商用授权闭环 | BLOCKED；507项及履约、实际包范围未闭合 |

## 10. 最终完整性、遗留问题和停止点

前后文件／数据库／保护组、原9／51集合、571资产、生产756文件、历史manifest、Git分支／HEAD／暂存索引及活动目录允许变化，统一见[final-integrity.json](../../oss/evidence/oss_01_2_r3/r3_04_01/final-integrity.json)。既有7项活动目录变更与历史不可变内容分开；已有未提交成果均保留，无暂存、提交或推送。

仍需负责人决定未来实际交付范围、是否保留官方CLI及任意字体选择，以及是否另行批准精确通知／打包调整、替换或特定作者许可申请。无论是否不再分发某字体，其原始UNKNOWN都应继续保留。

本阶段没有取得全字体或全产品商业分发资格，没有解决原生安全／构建或Microsoft阻断。调查资料和4条条件路径可以供负责人审阅，不能据此生产接管。

**本轮完成后停止，等待负责人审阅；不启动R3-04-02，不删除或替换任何字体，不接受条款或实施商业分发。**
