# D1.4-C 统一实施与 Windows 隔离验收

2026-10-18。结论：C2任务控制、C3授权审批与离线发布交接的主要桌面闭环通过。仅适用于Windows独立开发副本，**production_ready=false**。C1草稿验收保留；本轮没有正式生产身份、正式来源许可、真实采集、生产配置发布或正式授权签发。

## 实现与入口

| 能力 | 实际入口与行为 | 覆盖ID |
|---|---|---|
| 计划新建、编辑、重读 | 采集任务 → 新建；计划Drawer → 编辑；国家/地区/行业/用途、时区、时间、间隔、限额等提交现有PlanBody；服务器分配ID | WORKER-CREATE / UPDATE |
| 启用、暂停、手动触发 | 计划Drawer → 确认Modal → 后台命令；返回真实回执后刷新列表/详情/历史/预算 | WORKER-ENABLE / PAUSE / TRIGGER |
| 取消、安全恢复 | 运行详情Drawer；等待检查点可恢复/取消，未知外部请求仍unsafe_resume，不提供强行解锁 | WORKER-CANCEL / RESUME |
| 授权申请、双人审批、拒绝、撤销 | 数据来源原卡片布局保留，新增“来源授权与审批”Drawer；服务端RBAC/国家范围/非自批/状态机；批准仍为approved_non_executable | AUTH-REQUEST / DECIDE |
| 发布草稿、校验、审批、历史、差异 | 采集配置 → 配置发布与交接；管理员选择真实配置及revision；researcher可填写管理员提供的引用，配置目录权限不扩大 | AUTH-DRAFT / VALIDATE / DECISION |
| 发布、交接、对账 | 创建暂停Worker计划；独立handoff绑定合成授权并启用离线计划；独立reconcile只修复本地意图和权威回执，不重发外部请求 | AUTH-PUBLISH |
| 有效授权及预算 | 授权Drawer读取现有Worker权威授权目录；发布详情显示bound/revoked/needs_reconciliation和独立账本预算 | WORKER-AUTHORITY / BUDGET |
| 未知写入保护 | 新增api_control固定枚举；按真实员工ID持久保存最小待确认标记；同操作只发送一次，原回执查询后才解锁；原生层也抑制重复IPC | CONTROL-RECEIPT |

保存配置、业务批准、发布快照、离线交接和实际运行分别展示。直接Plan API仍拒绝provider写入；来源执行必须经过既有PublicationService编译及许可/预算/版本/证据门禁，不绕过M1–M3。次数限制由申请类型、有效期、频率和Worker权威授权共同计算，前端不签发次数/额度。

主要代码：`api/control_routes.py`补只读发现/列表/回执；`controls.rs`与原`bridge.rs`提供固定操作；`control-flow.ts`只管理投递；原有Python业务状态机和预算算法未重写。`d14c_environment.py`仅构成显式启用的开发组合根，精确使用AcraProvider + OfflineAcraTransport，独立protocol/management/worker/线索副本。

## API覆盖变化

已有任务7类命令、申请/审批/撤销、发布草稿/校验/决策/publish/handoff/reconcile均复用原公开API。

当前机器契约快照：`docs/api/lead-http.v1.d1_4c.openapi.json`。最小新增只读API：

- GET `/v1/control-schema`：现有Pydantic输入Schema及基于服务端PERMISSIONS计算的界面权限提示。
- GET `/v1/worker/operations/{operation_id}`：仅当前actor的既有Worker命令回执，并复核数据国家范围。
- GET `/v1/control-operations/{operation_id}`：仅当前actor的管理命令；publication重新读取当前状态。可选revocation_request_id仅管理员读取已经提交的权威撤销事实，返回authority_persisted而不冒称缺失的管理命令已经提交。
- GET `/v1/publications`：当前所有者/管理员的有界发布目录，逐行复核可见范围；未知总数保留null。

补充国家范围安全修正：授权申请目录逐行过滤国家；未校验发布草稿也按申请国家复核可见范围；服务层撤销在根权威操作之前检查种类和国家。跨国家管理员目录/草稿/服务撤销及原发布协议在最终针对性测试中复验；SG原生闭环未受影响，不重复全量页面。

两类跨库异常区别处理：明确的提交前4xx且确认无原命令回执可解锁；持久化发布意图/根撤销则显示真实部分状态。根已撤销但管理元数据未确认时，先查询权威回执，再明确执行既有撤销操作完成本地确认；没有新授权、预算恢复或外部重发。

## 实际验证与证据

最终原生记录：[e2e.json](../../../desktop/evidence/d1_4c/e2e.json)，脚本`desktop/scripts/verify-d14c.mjs`。运行真实Windows EXE及其WebView2，通过CDP操作实际表单/按钮，走受控Rust桥和localhost Python API；没有替换invoke或业务响应。最终记录completed=true、22条页面路径、pageErrors=[]，**最后一次完整运行不依赖失败片段的合并**。

实际原生成功：新建/修改计划并重新读取持久化值；启用/暂停；安全恢复至completed；取消至cancelled；暂停触发403；陈旧版本409；不安全恢复409；自批403；第二管理员批准申请及发布；发布暂停计划；离线handoff；手动触发后完成5次合成协议请求；权威撤销；延迟提交回执不重发；相同原生IPC只发送一次；readonly403和缺身份401；reject/defer复核及Review导出回归；1440×900主验证与1280×800抽查。

本轮离线协议新增1条明确synthetic候选，原7条历史候选继续可查、销售资格不变。Review导出真实包含当前隔离候选，未用Mock补齐字段。正式三库始终未修改。

| 检查 | 结果 | 证据 |
|---|---|---|
| 受影响M3 API / M3.2发布、许可、预算、回执恢复 | 39 passed（含早期2个新控制测试及既有协议回归）；最终新增控制/根撤销/离线组合另行5 passed | backend-tests.log / recovery-tests-final.log |
| 前端投递/表单/复核/导出测试 | 39 passed，其中新增控制流7项 | frontend-tests-final.log |
| Rust固定枚举、重复投递、受控CSV保存 | 10 passed | rust-tests-final.log |
| TypeScript/Vite + Windows debug/no-bundle | 通过；已有大chunk提示登记延期 | windows-build-final.log |
| 最终国家范围及发布协议安全复验 | 22 passed：包含6项新控制/组合/范围测试及既有M3.2发布用例 | scope-and-publication-final.log |
| 原生完整闭环与22页 | completed=true，无页面异常 | e2e.json / e2e-run.log / screenshots |
| 完整性与最小权限 | 三库SHA一致、模板74文件/26截图/9CSS一致；5个隔离库integrity=ok、FK无错误；无token/SQLite入包 | integrity.json |

测试过程的失败日志保留：任务Modal过早关闭已修复；来源页连接栏测试定位和初始化等待已修正；离线元数据列名不匹配已按原解析契约修正，没有降低门禁。原始C1/B证据不覆盖。代码审查发现的正常拒绝锁死、根撤销部分提交和researcher配置引用入口均已修复，并添加针对性测试。

最终EXE：`desktop/artifacts/windows/verdantrock-desktop-d14c.exe`。

SHA-256：`8969dc4e0f6e08a53f32a409c26c2f172f1cb9b526169159bd0076154f354ac3`。

## 实现、证据和许可分别记录

- **已实现并取得原生证据**：上述计划CRUD/控制、申请批准、发布批准/校验/publish/handoff、撤销、主要权限拒绝、超时、去重、A/B回归。
- **已接线，独立原生证据不完整**：授权/发布的reject正向动作、reconcile故障正向收尾、根撤销后管理提交故障的UI修复、researcher手工配置引用、新发布的版本差异Tabs逐分支；底层审批、恢复、权限和故障测试已执行。矩阵保留partial_historical_native，不能借approve推断reject已实测。
- **业务准入不足保持关闭**：生产配置、真实Provider网络、正式授权、Sales正向导出、正式员工身份。fixture批准不构成业务许可。
- **Mock/未接线/延期**：来源卡片的配额/连接概览仍显式演示，连接按钮仅说明未接线；批量计划启停、日志导出、真实地图、多时段发布、全局Worker进程心跳、完整审计跨页、逐字段发布diff，以及CRM/研发/其他模板模块。不是为每个内部函数增设按钮。

## 持续开发与停止点

启动新隔离环境：`./desktop/scripts/launch-d13.ps1 -ControlWrites -Role admin`；第二管理员为`admin2`，仅从宿主指定fixture会话，不在React切换/提升角色。前后端热更新继续沿用现有Vite/Tauri开发工作流；不需要正式安装包。关闭桌面不停止共享后台；只按启动器返回目录停止其拥有的开发进程。本轮验收环境已安全停止，fixture令牌不随EXE交付。

唯一功能目录为`docs/coverage/features.json`；按实际控件/接口/源码逐项映射，分别标记接线、证据和生产授权。覆盖目录当前为139项功能、1443个控件定义、88个API操作、421个源码文件、189份需求文档；17项覆盖测试和Render门禁已通过。运行inventory、Render和只检查门禁；新增动态控件记录其多个运行上下文，不将一个map当作每个分支都已验收。后续任务可继续按连续开发策略，在大阶段统一取证。

未启动下一业务阶段。Release、macOS、安装器、签名、公证、自动更新及生产部署继续 **Deferred / Pending Owner Approval**。
