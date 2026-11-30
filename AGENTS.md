# 项目总基线与任务读取顺序

后续涉及绿磐科技软件的开发任务默认依次读取：
1. `AGENTS.md`；
2. [项目总基线](VERDANTROCK_PROJECT_MASTER_PLAN.md)；
3. [架构基线](docs/architecture/ARCHITECTURE_BASELINE.md)及相关 Accepted ADR；
4. [正式验收索引](docs/acceptance/INDEX.md)（必要时核对 catalog.json）；
5. `docs/coverage/features.json`及当前生成的[功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)；
6. 当前任务/模块对应的原始验收报告、限制和证据；
7. 相关源码、API、数据库契约及测试。

跨账号接管时，先依照[开发交接](docs/HANDOVER.md)核对当前任务、Git、实际运行状态和最新验收，再按本读取顺序进入对应模块。

总基线是项目导航及状态摘要，不能覆盖原始验收证据或 Accepted ADR；与最新正式验收冲突时，以原始证据及其适用范围为准，并注明依据更新总基线。证据缺失时保持 UNKNOWN/待核实，不推断通过。先核对已有能力，禁止重复实现。仅凭总基线不得执行真实网络请求、Owner/DPAPI/Host 操作或生产写入，仍须对应有效授权。

根目录总基线属于现用项目治理文档，在 `task_documents.py` 当前分类中登记并保留原位。新增任务计划和验收报告使用既有归档分类，验收报告在 catalog 登记并生成 INDEX。计划按实际需求关联已有或经批准的新功能 ID；历史验收与治理报告在 `features.json` 的 `requirements` 中按追溯材料登记，说明文档角色及适用范围。每次只审核受影响的映射和签名。模块状态以原验收证据更新，必要时同步总基线；补档与原报告、附件互链，并保留历史结论。

# 功能覆盖与持续同步约定

所有正式任务结束前，遵循 [统一验收报告规范](docs/acceptance/README.md)，自动按任务系列优先、业务模块其次选择已有分类，在 `docs/acceptance/<分类>/{TASK_ID}_ACCEPTANCE_REPORT.md` 保存唯一正式正文，并更新 [统一索引](docs/acceptance/INDEX.md)。用 `./.venv/Scripts/python.exe -B tools/doc_archive/archive.py path TASK_ID --module MODULE` 确认路径，维护catalog.json后运行同一工具的index命令。聊天不能替代报告；PASS、FAIL、BLOCKED、NOT RUN如实记录，保留首次失败及独立复测。Git 检查点按本文件的阶段版本管理规则执行。DOC-ARCHIVE-01负责人已精确批准136份历史报告单份迁移，旧路径／SHA通过 `docs/acceptance/platform/evidence/doc_archive_01/relocation-ledger.json` 与 `tools/doc_archive/relocate.py verify` 只读核验；旧保护基线不改，不把文档迁移证明用于业务、数据库或身份授权。负责人追加要求所有项目MD验收报告（含完整历史MD快照）只能在docs/acceptance内，当前总迁移138份；覆盖检查已加check-location硬门禁，目录外正式报告即失败。负责人进一步要求任务报告及配套MD（TASK/M/D实施、测试、审计、计划等）也集中，已追加迁移174份，总计312份旧文件位置；49份README/指令/许可证/现用契约规范不是任务报告，原位保留，见归档计划。feature_coverage只把动态MD输出到acceptance/platform/generated，CSV/JSON源位置不变；共同门禁同时执行task_documents.py check。以后不创建永久重复正文；未获准迁移的受保护报告暂由索引指原件，不强行移动。

遵循 [单人开发与 Windows 运行政策](docs/development/WINDOWS_DEVELOPMENT_POLICY.md)。双击统一启动器进入 `DEV_LOCAL_NORMAL`，`safe-start` 用于安全诊断，`worker-enabled` 用于隔离合成测试。使用同一个受绑定的本机 Owner，Mock 身份限合成环境。

保持本项目既有数据、身份、来源许可、RBAC及正式发行审批边界。Workbuddy 原目录只读，保留五主导航与22页面；未接线模块不能删除或伪装真实成功。

## 单一桌面与阶段版本管理

新增业务功能进入现有 Tauri/React 主窗口。先复用导航、标签页、面板、抽屉、现有 API 和权限。Windows 身份确认、文件选择等系统交互可由主窗口调用。独立诊断 UI 和临时构建只用于隔离验证。替代功能通过验证后，再撤掉旧日常入口并清理无独立价值的实现。历史证据、D22 档案、可验证回退包继续保留。

统一启动器使用现有指纹绑定装配一个活动 EXE，并保留可核验的上一版。有效 RightsGrant、常设授权、预算及执行范围内的 DEV_LOCAL_NORMAL 手动采集和已由 Owner 启用的计划执行可重复运行。新增范围须经既有权威核准。正式线索及由负责人主动发起的 CRM 转换继续检查相应去向权利、角色和业务事实。正式生产部署和发行独立批准。

中型任务完成相关测试后建立范围明确的本地 Commit。按负责人对当前阶段的批准及时安全推送，无需为同一已批准范围重复确认。提交和推送前须核查具体路径与全部待推送 Commit，隔离凭据、签名 URL、实际数据库、受限企业原文及本机产物。远程分叉时先保护本地并审查差异。默认使用快进推送，历史重写另行授权。已验收状态沿用原有证据。

官方咨询为可选证据补充，已明确的公开许可可直接作为审批参考。影响合法使用、额度准入或业务安全的未知项维持适用限制。咨询发送由负责人独立决定。

新增真实响应解析路径复用 `ResponseFingerprint` 与 `ResponseRejection`，在现有请求账本或接收检查点绑定执行、请求、HTTP 响应和解析器版本。完整响应先落盘指纹再解码，分段响应只标识实际接收的分段。结构证据只记录获准列名、类型、数量和稳定拒绝原因。原始响应留存独立执行来源权利、现行加密和到期清理规则。无可靠历史证据时保持 UNKNOWN。

## 跨账号开发与交接

- 个人账号、Business 账号及后续接手会话共用 `D:\Thoma\Codex files\verdantrock-tech-app` 和现有 GitHub 仓库。ChatGPT 与 Codex 的账号切换独立于软件内 Owner。沿用原项目、数据库、Owner、Worker Authority、账本、来源权利和历史任务。
- 项目规则、架构决策、实施进度、重大阻塞和验收标准均保存在现有项目文件。总基线用于导航，批准范围以现行规则及原始凭证为准。可变的当前检查点维护在 [docs/HANDOVER.md](docs/HANDOVER.md)，正式结果继续归档至原验收位置。
- 在可恢复的开发检查点更新交接。写明任务目标、完成和未完成范围、阻塞、已批准决策、已验证提交、未提交改动、测试、客户端版本、进程和运行模式、未完成任务、待对账请求及下一步。不得写入凭据、Owner Session、签名下载地址或受限业务原文。
- 同一工作区原则上只由一个 Codex 会话修改。切换前停止领取新的真实任务，核对既有事务已安全结束或留下可续接的持久状态。接管方先核验进程、数据库、Worker、任务、账本和对账状态。仍在执行的真实事务沿用原执行记录，禁止强制结束、重新提交或重复启动。
- 两个账号的插件、Skills、MCP 和模型可不同。优先用项目已有的本地工具、命令行、源码和文档；辅助工具可以替换。确有不可替代的依赖时才提示授权或安装，不改动全局模型、凭据或其他账号配置。

日常修改运行定向测试、必要构建和启动检查。中型任务与大型阶段集中执行下列覆盖和验收步骤，禁止逐小项重复生成报告或运行无关历史全量回归。

1. 审查新增/变更的用户业务能力、公开API、Worker/CLI操作及需求。内部函数不要求逐个按钮。
2. 对照桌面实际渲染入口、事件处理、原生枚举、服务端权限与业务回执，检查双向覆盖。
3. 更新唯一目录 `docs/coverage/features.json`：分别记录后端、UI、API接线、授权和E2E状态。更新已有ID；新能力才新增ID。未获独立证据的动作保持未验证。
4. 运行 `./.venv/Scripts/python.exe scripts/feature_coverage.py --inventory` 查看变化。**不得批量自动接受签名或把Mock按名字改为已接线**。逐项核对变化后更新目录映射及签名。
5. 执行受影响的业务/权限/异常回归；写操作含幂等、If-Match、不确定回执查询和审计；原生桌面闭环必须取得原生证据。HTTP 200、编译成功、路由存在和Toast不能代替业务验收。
6. 执行 `./scripts/check-feature-coverage.ps1 -Render`，再执行不带参数的同一命令，检查派生文档无漂移。若PowerShell脚本策略阻止，直接运行对应Python/pytest命令，不能降低系统策略。
7. 验收报告列出受影响功能ID、实际证据、仍未覆盖/Mock/因权限关闭/延期项。记录受影响的库和模板完整性。DEV_LOCAL 正常业务写入按目的权利和业务事务执行。自动计划由 Owner 明确启用。生产数据库写入按单独的生产授权执行。

详见 `docs/coverage/SYNC_PROCESS.md`。自动检查通过仅表示目录和变化审查完整，不授予生产权限，也不表示缺口已补齐。不得把历史验收当本次重测。Release 仍 Deferred / Pending Owner Approval。

## OSS 内部使用与成熟代码复用

负责人已将软件定位为绿磐科技同一公司内部员工使用，不以对外销售、公共SaaS或商业软件发行作为当前目标。后续OSS任务按[当前复用规范](docs/acceptance/oss/OSS_OPEN_SOURCE_REUSE_POLICY.md)、[总体实施规划](docs/acceptance/oss/OSS-01_IMPLEMENTATION_PLAN.md)和[R3-04内用重规划](docs/acceptance/oss/OSS-01.2-R3-04_INTERNAL_USE_REPLAN.md)执行；历史报告与旧规划保留，不追改结论。

优先调用成熟组件或按固定来源复制、修改、移植必要源码，保留许可证、版权、适用NOTICE、版本／Commit、原SHA及修改记录。不将假设的商业分发资格、未采用字体或资源的全量商业审计作为所有内部原型前置；实际带入的未知资产仍须核实。GPL、AGPL、MPL、LGPL及专有条款按实际复制、修改、链接、部署和网络交互分别判断，内部使用不构成全面豁免。代码许可不代替数据／网站条款。

严重漏洞、依赖冲突、Windows／Python兼容、来源授权、Single Owner、唯一UsageLedger、UNKNOWN原Key与预留／并发锁、发送围栏、跨库绑定和BusinessIngress门禁继续有效。技术等级、许可条件和实施授权分别记录；规划不授权生产升级、真实请求、旧模块删除或下一子任务启动。不得据此将历史BLOCKED／UNKNOWN改成PASS。
