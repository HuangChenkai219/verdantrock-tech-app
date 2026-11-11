# D21 统一实施与验收报告

日期：2026-10-26。包括D21原任务及单一管理员治理补充指令。D20未提交成果与历史证据均保留；未修改原CSV接收、封存、BusinessIngress、Worker引擎或ManagementService双人审批实现。

**结论：未激活的单管理员治理契约与synthetic CSV装配定向通过；新制度未生效，真实入库闭环未通过。** 不再将增加第二名真实管理员作为默认方案。

## 1. 实际状态

| 项目 | 本轮结果 |
|---|---|
| 固定真实pending | `7a19d2d5-013a-4d61-9885-bc42ddd7bda4`、revision `0`；real_official_csv、原文件/投影摘要一致 |
| 原D20 Subject | `0f0cde22daf472be7ff2fbdc3ef36700caae8b6544d40b92dc9a38b0336ced49`，API及原服务重新读取后一致，未修改 |
| 真实来源观察 | 保持3条；2家历史已知企业，1家本轮历史检查未见。不等于3家全球净新增 |
| Single Owner政策 | `single_owner_governance.v1`提议契约已实现，active只能为false；未激活/未持久化真实政策 |
| 负责人实际身份 | 未绑定；当前工作区账号仍是fixture，不能作为真实Owner决定 |
| 治理迁移、来源批准、正式封存 | 均0；没有把旧草稿改为已批准 |
| Worker真实业务提交 | 0；真实CSV装配入口明确拒绝未激活治理 |
| 原真实隔离目标元数据 | 未初始化：原BusinessIngress必须绑定合法seal，不能填入伪造ID或“已准入”标志 |
| Windows新增业务记录/重启回读 | 未执行；没有本轮获准业务提交，不能借D19历史只读或synthetic测试宣布通过 |

初次API读取因原开发会话过期返回401；只通过原工作区管理器恢复相同范围的合法开发核验会话，随后读取成功。该fixture核验会话不是实际负责人身份，也没有用于批准、封存或业务提交。

证据：`evidence/d21/actual-state.json`。D20原审计43、原接收Key和旧synthetic分类保持不变，未重复上传、下载或接收。

## 2. 治理修订与必须确认的事项

制度正文与本轮计划见 `../docs/d21/SINGLE_OWNER_GOVERNANCE_PROPOSAL.md`。

已核实，通用审批的`self_approval_denied`和CSV的不同申请人/审核人约束直接来自本项目内部代码。现存ACRA许可记录未记载强制双人条款，但不能由此推断任何外部法律/合同均无此要求；外部双人要求或未知状态继续阻断。

提议仅让经确认的真实Owner在明确纳入的来源、封存和Worker范围内自决。系统强制拒绝不可覆盖；Sales/CRM/推送不在提议动作内。长期委托复用D18现有预算、范围、撤销和紧急停止，不能把开发单次GET批准变成常设权利。

需要负责人确认：纳入范围内允许同人申请/决定；真实Owner登记与验证方式；官方CSV可接受的来源证据标准；源审核、seal、Worker的独立动作；保留外部双人/未知要求阻断；旧对象以新增版本引用迁移、审计和撤销规则。建议采用一次性可信本机Owner登记，明确其证明级别，不要求第二人、不启用正式SSO、不提升fixture。

当前Windows授权面板还是旧M3流程，不能用它完成新制度的真实Owner审批。正式决定持久化、真实身份登记、新版本迁移/撤销及UI接线须在制度确认后集中实施；本报告不把离线契约描述为这些流程已经完成。

## 3. 已落地的最小代码

- `management/single_owner.py`：版本化提议、技术/权利/范围/预算/过期/撤销/紧急停止/未知回执的模拟检查；外部强制双人或未核实均阻断。无论检查是否满足，输出始终`executable=false`。不包含实际审批写入或身份签发。
- 同模块`derive_subject`：对旧Subject及revision校验后生成新的`single_owner_subject.v1`提议；保留完整旧Subject与其SHA引用，另绑定提议政策、校验及新增模块代码摘要。`migrated=false`、`approval_created=false`；不UPDATE旧对象。
- `worker/csv_composition.py`：复用原CsvReception/Provider/Registry、BusinessIngress、WorkerService与PublicationService。只允许synthetic测试seal；真实源在元数据DDL之前返回`single_owner_governance_not_active`，没有普通UI/API执行入口。
- synthetic装配在同一测试authority/原候选模型内初始化原BusinessIngress元数据并重新打开；不自动set_source_policy、不签发grant、不发布、不tick/执行采集。合法seal及当前审批revision/权利仍由原服务验证。

原真实目标没有合法seal时，原初始化器本就无法完成来源绑定。本轮证明装配路径可复用，保留真实目标为空；不是建立第二套数据库，也不是将“装配代码存在”认定为真实准入完成。

## 4. 定向验证及代码复核

仅运行新增治理/装配测试。初始缺模块17项失败；实现后首次16通过，另1项实际以原revision冲突安全拒绝，测试原本误期望ValueError，修正为原ApiError亦为拒绝后17项通过。

独立代码复核发现：恢复待对账对象存在时，原装配顺序可能先提交元数据再由PublicationService拒绝。新增synthetic反例确认失败后，改为在同一管理锁内、DDL前检查恢复阻断，保留后续原校验。最终18项通过，覆盖真实源保持关闭、撤销/revision拒绝、旧Subject不变派生、配额/过期/外部双人/身份阻断、装配重启及恢复失败不留下元数据。

日志：`red.txt`、`green.txt`、`green-final.txt`、`recovery-red.txt`、`tests-final.txt`；均是synthetic离线技术证据，不是实际负责人批准。无D1—D20全量重测、无真实来源执行、无新桌面构建。

## 5. 证据与边界保护

`proposed-subject.json`只是新制度提议；`governance-proposal-index.json`分别保存方案全文、契约与新提议Subject摘要，actual Owner保持未绑定。未创建服务器审批任务或迁移记录。原D20完整审核草稿及其SHA保持原样，过期的提议时间窗口没有延长/回填。新制度未来批准后，须以真实Owner和当前时间建立新的决定，不能复用旧未批准窗口。

正式三库、D20以前历史证据、原模板及旧synthetic保持保护；完整性结果见 `evidence/d21/integrity.json`。本轮新增源码没有纳入或改写旧处理版本，因此原D20 Subject仍一致。

本阶段仅按实际证据更新唯一功能目录与生成矩阵：新治理记部分实现、未接线、未激活；CSV原生历史范围不升级为新业务验收。正式发行、SSO、Sales、CRM转换、地图、E-teams和生产环境均未开放。

## 6. 停止边界

请先确认治理修订方案及Owner身份/来源证据规则。确认制度不等于批准本CSV封存或Worker业务写入；后续这些决定仍应绑定新版本、当前真实证据及同一隔离目标分别作出。

本轮在制度确认边界停止，不要求再找第二名管理员，不切换fixture代批，不实际迁移、不封存、不进行真实入库。待制度确认后集中完成剩余治理接线及一次真实授权闭环，不再循环生成同类准备报告。
