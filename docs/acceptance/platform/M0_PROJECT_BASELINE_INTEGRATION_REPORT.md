# M0：软件总项目基线接入与一致性审计

- 日期：2026-11-19（Asia/Shanghai）；分支 main；HEAD `da99f8f4b417526aad25c5ca9f50497db986fe94`。
- 最终结论：**PARTIAL：文档接入完成；D22-05原始证据和旧归档分类门禁仍待解决。**
- 只做文档读取、摘要保护、文档修订和归档检查；没有运行桌面、API、Worker或真实Provider，没有操作Owner/DPAPI/Host，没有安装工具、修改业务源码、数据库、依赖或清理/提交Git。历史验收不是本轮重测。

## 1. 总基线检查结果

根目录总基线已读并修订为1.1。状态词汇区分PASS/CONDITIONAL/PARTIAL/BLOCKED/NOT RUN/UNKNOWN/未授权，方向正确；总导航不代替原始证据。已纠正LRI-02状态并补充现有隔离能力，未凭推测增加业务进度。企业规模、研发产品等产品目标作为输入需求保留，不视为部署事实。

## 2. 架构一致性

读取docs/architecture/ARCHITECTURE_BASELINE.md及adr/0001至0006全文。单公司模块化后台、稳定API客户端、独立受控Worker、多来源能力契约、主数据/字段许可、SQLite保留及渐进存储六项摘要一致。部署、正式迁移、最终跨平台框架仍未决；Tauri是当前Windows实施路线，不等于最终跨平台批准。ADR原文及基线的“当前尚未实现”属于2026-10-14历史快照，不能覆盖后续验收；本轮未修改这些文件。

## 3. 正式验收索引及路线核对

已解析完整catalog/INDEX，原始报告按实际路径读取，而非按简称推定不存在。

| 项目 | 原始证据与判断 | 本轮处理 |
|---|---|---|
| LRI-01 | lead-collection/LRI-01_ACCEPTANCE_REPORT.md：技术边界通过，旧入口副作用前拒绝，不等于任意旧CLI自动转Worker；真实Provider/Owner/正式入库未验 | 保持技术通过边界 |
| LRI-02 | LRI-02_ACCEPTANCE_REPORT.md：BLOCKED；原3条CSV投影与D22同目录隔离A目标已选为准备范围，真实Owner、权利复核、签署批准缺失；不是正式库接管 | 修正PLANNED错误，附原文导航 |
| LRI-03—09 | 原IMPLEMENTATION_ROADMAP中的依赖与总基线一致；03依赖02，04依赖01/02/03，05依赖04，06/07依赖01/02/05，08依赖05及06或07，09依赖08；未找到独立正式验收 | 保持PLANNED，不判定已执行 |
| D22-05 | 仓库路径/正文搜索未找到独立报告，catalog/INDEX无该任务；输入称负责人提供完整截图，但本轮没有该附件原件 | 保留CONDITIONAL和全部限制，明确未经独立核实，不能伪造原报告补档 |
| E2/Host/Medium | D22-03选择Release，不选择893de9c3…Debug作为最终pin；D22-BUILD-UNBLOCK只确认人工Medium会话及准备，Release NOT RUN；LRI-02仍阻断真实Owner | 总基线增加路线选择冲突待核实；不修改Host、不复制/启动E2 |

D22-05摘要的PDB、资源、11份源码对应、Low继承、安全描述符数量、Host摘要及历史Git计数均不是本轮运行取证。局部E2摘要可与LRI-02历史清单交叉引用，但不足以证明D22-05全部结论。不能把“B方案优先”作为已经取代D22-03的批准。

## 4. 功能矩阵核对

读取features.json及当前platform/generated/FEATURE_MATRIX.md、docs/coverage/FEATURE_MATRIX.csv。唯一源有159个功能ID；完整分层统计见evidence/m0/feature-summary.json。后端123 implemented、19 partial、12 missing、5 not_applicable；UI 80 wired、25 partial、10 blocked、37 missing、2 mock、4 local_only、1 legacy；E2E 41 historical_native、56 partial_historical_native、52 not_verified、8 backend_tests_only、2 local_only。数量是目录盘点，不是本轮功能测试通过数。

全球采集已有配置、查询、复核、计划/Worker、预算等技术能力；真实长期自动采集、真实多来源正向入库/净新增及生产权限不得升级。CRM主档/跟进/商机及研发产品/项目/配方/试验等已有隔离持久化和部分原生验收，不是只有Mock页面。D2/D3原报告明确未接线和原生未独立验证动作继续保留。桌面Windows壳已存在，macOS/SSO/正式发行仍未验收或待批。

补上D26.6.3.2和D26.6.3.3：前者离线源码/合成技术通过；后者18故障节点最终合成集成通过、17次故障子进程退出；均不表示整体D26.6、旧EXE、Windows原生、真实Owner/Provider或生产通过。旧FAIL、BLOCKED和限制未改。本次不修改feature ID/签名或生成矩阵，不将任一状态提升。

## 5. 开发计划与延期台账

已读DEVELOPMENT_SEQUENCE_AND_NEXT_TASK.md和DEFERRED_ISSUES_REGISTER.md。前者最新交付追加为D18，不能当作覆盖D26/LRI的最新总进度；后者头部D2等“最新”与后文D3—D7追加并存，早期“CRM/研发无后端”只能解释为历史状态。总基线已添加解释及最新证据导航，不重写历史任务正文。当前优先级/阶段建议不授权开始下一任务。

## 6. 实际改动与读取规则

1. AGENTS.md：仅在原有内容前增加总基线及七步读取顺序、原证据优先、冲突更新及无操作授权规则；原正文逐字保留。将根总基线明确分类为现用治理文档，保留原位。
2. VERDANTROCK_PROJECT_MASTER_PLAN.md：修正LRI-02、补D26.6与已有模块能力、D22-05来源限定、实际路径和原验收阅读步骤；末尾列明修订依据。
3. catalog.json与生成INDEX.md：登记M0唯一正式报告；保留已有条目。
4. 新增本报告及evidence/m0/证据，不创建重复正式正文。archive.py path M0 --module platform建议M0_ACCEPTANCE_REPORT.md；本次按负责人明确指定文件名采用M0_PROJECT_BASELINE_INTEGRATION_REPORT.md，存于同一platform分类并登记。

## 7. 验证与保护

本轮技能：using-superpowers（流程选择）及verification-before-completion（按实测结果交付）。不涉及实现/构建，业务pytest、原生GUI、真实Owner、来源请求及生产验收均NOT RUN。

- 修改前对4494份Git可见已有文件逐份SHA256登记，见before.json；包含tracked与untracked，不删除或重置。它不等于忽略目录、外部Workbuddy或全库重新验收。
- 定向检查及最终Git/文件摘要对照见verification.json；只允许本节列明的文档变化。原ADR、验收正文及其他Git可见源码摘要保持由最终对照判断。
- 初次task_documents.py check为FAIL：根总基线未在历史静态retained_non_reports清单，详见checks.json。该清单属于历史迁移证据，本轮不改它或检查脚本以制造通过。根文件按负责人要求保留，本轮报告在acceptance内。
- 完整动态inventory/Render及业务覆盖回归NOT RUN：本轮未改功能/源码/签名，不执行无关业务扫描或更新既有派生状态。只做文档归档、链接、JSON、矩阵和完整性定向核对。

## 8. Git前后状态

修改前main/上述HEAD；已有tracked修改56项、untracked文件1453份，完整untracked逐文件清单及暂存状态见before.json（实际计数以JSON为准）。结束状态、已有文件变化与新增路径见verification.json。没有切分支、commit/push、清理工作区或覆盖无关成果；本轮差异不能用git diff HEAD全量冒充。数据库、API、Owner配置和依赖无本轮编辑；不将历史数据库哈希复核冒充本轮全库检查。

## 9. 尚未解决事项与最终验收

| 验收项 | 结论 |
|---|---|
| 总基线接入AGENTS及既有原规则保留 | PASS（文档） |
| 六项ADR摘要与批准边界 | PASS（只读文档核对） |
| LRI状态/依赖及已有模块遗漏修正 | PASS（报告范围） |
| D22-05与原始证据逐条一致 | BLOCKED：缺原报告/截图及证据定位 |
| D22-03/05路线是否有正式取代关系 | UNKNOWN：不得按任务编号推断批准 |
| 旧归档任务资料分类门禁 | FAIL：新增根治理文件尚未纳入静态清单 |
| 业务/原生/真实来源/生产运行 | NOT RUN；本任务不授权 |

总体PARTIAL。需要负责人补齐D22-05原始材料位置并审阅路线关系；归档检查以后应通过独立授权维护现用治理文档的分类机制，不能改写历史迁移证据。本轮完成文档工作后停止，等待负责人验收，不自动启动任何后续任务。

## 最终定向复核补充

4494份既有文件复核：变化仅为AGENTS、总基线、catalog、INDEX四份允许文档；缺失0、其他变化0。矩阵159行与159个功能的后端/UI/生产授权/E2E状态逐项一致；三份活动文档的显式本地Markdown链接无缺失；INDEX与生成器一致；main/HEAD/空暂存保持。AGENTS原正文首次字节匹配失败，进一步按原BOM/换行组合核对并恢复匹配原SHA的正文后缀；不将首次失败抹除。最终状态见verification.json。正式报告位置初检扫描1051份MD、目录外正式报告0，PASS；task_documents静态分类FAIL保留，详见checks.json。
