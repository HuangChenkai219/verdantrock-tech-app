# D22-BUILD-UNBLOCK 人工环境证据登记与构建流程准备验收报告

## 任务信息、范围与结论

- 日期：2026-11-18；工作区：`D:\Thoma\Codex files\verdantrock-tech-app`。
- Git：`main` / `da99f8f4b417526aad25c5ca9f50497db986fe94`。
- **本轮流程准备交付：CONDITIONAL。人工原生Medium环境验证：PASS。实际Release构建：NOT RUN；没有EXE或候选SHA。**
- 本轮只登记新增人工证据、核对503份既有冻结输入并形成可实际执行的原生工具查询及离线构建方案。未执行候选工具、安装、构建或D22启动；未将前轮BLOCKED改为PASS。

## 实际完成

1. 阅读AGENTS、统一验收规范、前轮Release报告/源码清单/工具预检/依赖来源及D22-03可信运行方案。
2. 接收负责人Windows PowerShell 5.1截图及声明：`whoami /groups | Select-String 'S-1-16-'`实际显示Medium与`S-1-16-8192`。保存[原图副本](evidence/d22_medium_build/manual-medium-powershell.png)并校验与附件摘要相同。此项人工证据PASS，不要求本人重复执行。
3. 定向核对503份原源码与既有快照、原D22七库及不透明Owner Host文件摘要；保护已有未提交成果。不进行全机/全库重复审计，不读取封套内容、凭据或Token。
4. 生成[Medium构建恢复操作方案](D22_MEDIUM_BUILD_RECOVERY_PLAN.md)：一批只读原生工具查询；独立目录/数据复制/缓存准入；原Tauri离线构建；独立SHA核验及停止条件。
5. 更新原catalog与由原生成器生成的INDEX、必要需求登记/文档派生；不新增业务能力，不提升授权/E2E状态。
6. 首次只读核验既有离线包数据：Cargo全平台412个registry条目中271个归档SHA匹配、141个未找到、0个已找到归档摘要不匹配；不能据此认定141个均属Windows必需。npm136个非根条目中76个SRI匹配，其余60个均被OS/CPU限制排除于Windows x64，没有发现适用Windows x64或不限定平台条目的归档缺口。未执行npm/Cargo；安装闭包仍未验收。

## 技术变化与测试

没有业务架构、API、数据库Schema、生产依赖或配置变化。生产PyArrow不变。独立构建目录仍未创建；原503份快照复用，不生成第二批快照。正式候选来源/工具闭包仍需原生终端结果。

| 编号 | 实际检查 | 状态/范围 |
| --- | --- | --- |
| M01 | 负责人Medium原生PowerShell截图与声明 | PASS；人工证据，只证明该会话，非Codex或工具链 |
| M02 | 503份原文件/既有快照摘要 | PASS；沿用固定清单，非新功能测试 |
| M03 | 七库与Host摘要及Git保护 | PASS；见最终证据，不解密/重认证身份 |
| M04 | 第3节PowerShell批查询语法 | PASS；使用PowerShell 5.1解析器静态解析；未执行其查询主体 |
| M05 | 新报告本地链接、目录、catalog/INDEX、纯文档派生一致性 | PASS；见证据，不等同动态功能验收 |
| M06 | 负责人原生工具查询、工具准备及新目录创建 | NOT RUN；待本人按方案一次执行只读查询 |
| M07 | npm/Cargo/Tauri安装/帮助/构建、Release及双SHA | NOT RUN；没有Release产物 |
| M08 | 完整动态coverage inventory、pytest、GUI启动、Owner验证 | NOT RUN；本轮无业务修改且不执行原Low工具；历史UI/API清单仅供原生成器渲染，不算重测 |
| M09 | 既有Cargo/npm归档字节与固定锁对照 | CONDITIONAL；部分归档PASS，完整Windows构建闭包尚未取得实际工具证据 |

## 文件与证据

- 新增本报告、操作方案和 `evidence/d22_medium_build/` 内的定向记录脚本、基线、附件图、缓存字节核验、语法解析结果、最终核验及交付摘要。
- 修改仅限 `docs/acceptance/catalog.json`、`docs/acceptance/INDEX.md`、`docs/coverage/features.json` 的需求映射、`docs/coverage/SOURCE_MAP.json`、既有派生 `platform/generated/REQUIREMENTS_INDEX.md`。
- 没有删除/移动文件，没有新增依赖；准确路径及SHA见[delivery.json](evidence/d22_medium_build/delivery.json)。[核验结果](evidence/d22_medium_build/verification.json)含前后Git、定向摘要、本地链接结果；[原生5.1解析器检查](evidence/d22_medium_build/powershell-51-native-parser.json)为实际5.1.26100.9818的静态解析，不执行命令主体；先前宿主解析器返回7.6.9的两份记录也保留，不冒充5.1运行或失败记录。[缓存字节结果](evidence/d22_medium_build/offline-cache-data.json)。
- 开始已有56个tracked修改、1436个untracked（含先创建的本轮记录脚本；创建前沿用前轮1435）；暂存为空。最终数量详见核验JSON。未切换分支、提交、推送、清理或覆盖已有成果。

## 遗留项与下一步

用户Medium验证已关闭原生终端可用性缺口，不能据Codex仍Low判整台电脑无法构建。剩余缺口是**合格工具的具体可用路径和离线依赖闭包**。工具身份未知、原工具Low和网络条件未确认时，不能直接编译。

负责人下一步只需在已验证会话粘贴操作方案第3节的一整块只读命令并返回JSON；不需要重新执行RID命令。缺工具时再一次提交准确官方安装/下载方案；不擅自下载、安装或修改安全描述符。

本轮未修改原Owner/DPAPI/SID、数据库、业务源码、原项目ACL/MIC或历史报告证据；未执行任何采集、业务写入或重绑定。七库/Host及503输入是本轮实际摘要复核范围；历史全仓/全库完整性沿用前轮证据，未宣称本轮重新验证所有历史文件。**本轮停止于流程和证据准备，不宣称Release恢复通过。**
