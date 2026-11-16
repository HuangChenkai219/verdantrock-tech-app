# 绿磐科技企业软件｜正式架构批准验收报告

日期：**2026-10-14**（Asia/Singapore）。范围：架构文档批准、基线固化与治理；不实施代码。

## 1. 最终验收结论

**六项修订后的核心架构原则已正式Accepted，Architecture Baseline v1.0建立。**批准依据：公司软件负责人已明确确认六项核心架构原则；来源为本会话正式批准任务。六项逐一核对未发现与批准范围的实质冲突。

Accepted不表示具体选型、功能实现、真实API验收、迁移/调度启用、部署或软件发布。当前只有文档治理完成；用户先审阅本报告，再决定后续开发顺序。

## 2. 六项状态与批准范围一致性

| ADR | 最终状态 | 原创建日期 | 正式批准日期 | 范围核对 |
|---|---|---|---|---|
| [ADR-0001](../../architecture/adr/0001-single-company-modular-backend.md) | Accepted | 2026-10-14 | 2026-10-14 | 一致；实施未决事项单列 |
| [ADR-0002](../../architecture/adr/0002-desktop-and-shared-api.md) | Accepted | 2026-10-14 | 2026-10-14 | 一致；实施未决事项单列 |
| [ADR-0003](../../architecture/adr/0003-worker-and-controlled-execution.md) | Accepted | 2026-10-14 | 2026-10-14 | 一致；实施未决事项单列 |
| [ADR-0004](../../architecture/adr/0004-country-router-and-provider-contract.md) | Accepted | 2026-10-14 | 2026-10-14 | 一致；实施未决事项单列 |
| [ADR-0005](../../architecture/adr/0005-enterprise-master-and-rights.md) | Accepted | 2026-10-14 | 2026-10-14 | 一致；实施未决事项单列 |
| [ADR-0006](../../architecture/adr/0006-storage-and-deployment-evolution.md) | Accepted | 2026-10-14 | 2026-10-14 | 一致；实施未决事项单列 |

| 核心范围 | 核对结论 |
|---|---|
| 0001：内部单租户、模块化Python、共享唯一权威、模块独立、渐进拆服务 | 与批准一致；物理部署不固定，无SaaS多租户/订阅/公众注册 |
| 0002：Windows/macOS统一客户端、版本化API、后端业务、密钥/数据库隔离与权限验证 | 与批准一致；Tauri 2仅优先验证，Electron备用，未决定最终框架 |
| 0003：独立Worker、队列/检查点/恢复/幂等、统一授权额度、版本保护、单次与常设授权 | 与批准一致；范围内无人值守原则已接受，实际参数/调度时间未定，旧标记不重置 |
| 0004：Router、多来源职责分工、层级优先级、真实质量评价与统一插件契约 | 与批准一致；新源准入/预算/权限/质量必须核实，高德/百度disabled，无无限调用/永久内容权利 |
| 0005：法人/集团/分支/设施/地点/账户、稳定ID、独立确认、字段证据及可撤销合并 | 与批准一致；来源约束覆盖所有数据去向，旧企业不自动转确认法人，地图点不确认工厂 |
| 0006：保留SQLite、优先PostgreSQL、Repository/UnitOfWork、历史保留及唯一数据/额度权威 | 与批准一致；迁移时间/部署方案待定，不能多库消费同份授权 |

每份ADR保留原始创建日期、背景、完整原决策正文、替代方案及影响。新增批准日期、明确批准来源、核心范围、未决实施事项与Proposed→Accepted记录；正文技术参考不被整体自动批准。六份ADR的批准前/Accepted指纹记录在 [基线](../../architecture/ARCHITECTURE_BASELINE.md)，用于可追溯核对。

## 3. 架构基线

名称及版本：**Architecture Baseline v1.0**；标识verdantrock-enterprise-architecture-v1.0；正式批准日期2026-10-14。基线记录六项ADR、核心原则、暂不实施能力、未决事项、现采集包与未来平台关系、模块/Provider接口要求、变更流程及文档索引。

本版本仅为设计治理版本：pyproject软件版本、现有运行API/Provider协议及三库迁移revision均未改；没有创建Git Release、标签、安装包或发布记录。指纹不是数字签名或第三方时间证明。

## 4. Undecided Implementation Decisions

- 本地/公司服务器/云/混合物理部署，实际服务器OS、服务商和运行地域。
- Tauri/Electron最终选择及真实Windows/macOS技术验证。
- PostgreSQL正式迁移时间、结构与切换/回滚方案。
- Standing Execution Authorization的实际频率、期限、范围、请求/费用/资源额度及正式调度启用时间。
- Provider Quality Profile的正式权重、实际评分/排名和可靠真实样本。
- 尚未验证来源及其具体产品/字段/商用/CRM/导出/地域/期限授权。
- CRM、市场分析、销售、研发、采集等业务模块的具体开发顺序。
- 原文具体框架/传输/队列/Schema及方法签名参数仍需实施任务验证，不由核心批准自动定案。

上述事项与Accepted核心原则分别管理。本次没有批准新来源访问、企业内容入库、执行额度或常设运行配置。

## 5. 文档更新清单

新建：

- [ARCHITECTURE_BASELINE.md](../../architecture/ARCHITECTURE_BASELINE.md)：v1.0批准记录、范围、未决事项、变更治理和六项指纹。
- 本 [ARCHITECTURE_ACCEPTANCE_REPORT.md](ARCHITECTURE_ACCEPTANCE_REPORT.md)：正式批准验收。

修改的既有文档：

- [adr/0001-single-company-modular-backend.md](../../architecture/adr/0001-single-company-modular-backend.md)
- [adr/0002-desktop-and-shared-api.md](../../architecture/adr/0002-desktop-and-shared-api.md)
- [adr/0003-worker-and-controlled-execution.md](../../architecture/adr/0003-worker-and-controlled-execution.md)
- [adr/0004-country-router-and-provider-contract.md](../../architecture/adr/0004-country-router-and-provider-contract.md)
- [adr/0005-enterprise-master-and-rights.md](../../architecture/adr/0005-enterprise-master-and-rights.md)
- [adr/0006-storage-and-deployment-evolution.md](../../architecture/adr/0006-storage-and-deployment-evolution.md)
- [adr/README.md](../../architecture/adr/README.md)
- [CONTRACTS.md](../../architecture/CONTRACTS.md)
- [DATA_GOVERNANCE.md](../../architecture/DATA_GOVERNANCE.md)
- [EVOLUTION_PLAN.md](architecture/EVOLUTION_PLAN.md)
- [README.md](../../architecture/README.md)
- [SYSTEM_ARCHITECTURE.md](../../architecture/SYSTEM_ARCHITECTURE.md)
- [VALIDATION.md](architecture/VALIDATION.md)：仅追加第7节正式批准核验，旧检查/结果保持原文。

检查但未修改：[AUDIT.md](architecture/AUDIT.md)，保持原检查日期、数据事实和历史验收边界；根README.md无当前架构状态声明，也保持原文。架构README第6节及VALIDATION第1–6节仍有历史Proposed描述，已明确为批准前记录，不作为当前状态。

## 6. 文档一致性与数据保护结果

| 实际检查 | 结果/边界 |
|---|---|
| 六项状态、原创建日期、批准日期及依据 | 6/6一致，全部Accepted；创建/批准日期均2026-10-14 |
| ADR原正文与历史保留 | 原上下文、决策、替代方案、影响正文保持；新增批准/状态记录 |
| 六项核心批准范围与未决选型 | 各ADR和基线分别列出，无实质冲突、无默认部署/最终桌面选型 |
| 16份架构Markdown本地链接、围栏、行尾空白 | 检查通过；Mermaid未做图形渲染，不声称客户端/功能测试 |
| 六项Accepted快照与基线SHA256 | 一致，批准前指纹另列；无业务/凭据原文摘要输出 |
| 非架构业务文件保护 | 498个既有文件逐一字节哈希一致；源码/配置/历史报告/授权/预算/日志等未改 |
| 三份正式来源/任务SQLite | 文件SHA256均不变；没有读写迁移或重新执行完整性查询，既往结果仍为历史证据 |
| 凭据保护 | .env字节不变；没有显示、记录或保存密钥原文/片段，摘要仅内存比较 |
| 业务代码修改 | **0**；无Python/Provider重构或依赖/配置变更 |
| 企业数据API/费用/调度/迁移/部署 | **0请求、0新增费用、未启用、未执行** |
| 自动化业务测试 | 本次未运行pytest/构建；历史480项不作为本次新测试结论 |
| Git | 无提交、推送、标签、Release或发布 |

保护检查是当前字节比较，不宣称复测企业数据或新运行系统功能。AUDIT保持字节相同，VALIDATION仅追加；根历史验收和diagnostics中的原证据未删除、覆盖或重新生成。

## 7. 后续架构变更规则

后续Codex先读 [基线](../../architecture/ARCHITECTURE_BASELINE.md) 和相关ADR；一般基线内业务功能只按任务实施，不必重批整个架构。数据所有权、新独立微服务、Provider契约、授权/预算安全、主数据语义、来源许可、后台权威、重大数据库迁移或固定物理部署须先影响评估。

重大变更新增Proposed ADR，经批准后接受；若取代旧决策，明确Supersedes/Superseded关联及日期，保留旧正文、批准依据/日期与基线历史，不直接覆盖。原v1.0保留批准时范围/指纹，后续基线采用新版本记录变更。架构决策批准与实际联网、迁移、部署、调度和发布授权始终分开。

## 8. 下一阶段实施准备与停止

共同架构原则、接口/数据边界、历史保留规则和影响评估机制已具备文档依据。尚未开始共享接口、员工账号、常驻Worker、PostgreSQL或桌面实现；具体选型/业务顺序也没有被本报告决定。

**本次到此停止，等待用户审阅本正式批准报告后选择后续任务。**不自动创建实施计划、执行企业查询、采集全国分片、启动每日调度、部署云服务、迁移数据库或开发桌面。
