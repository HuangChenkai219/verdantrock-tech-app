# SG-ZERO-COST-SOURCE-01 Single Owner 审核机制修订验收

2026-12-11（北京时间）。**治理修订 PASS；准备阶段保持 APPROVAL_READY。真实试点和证据审查均为 NOT RUN，真实质量保持 BLOCKED。** 本次属于 SG-ZERO-COST-SOURCE-01 的治理修订，沿用原候选文件、来源审计与准备阶段结果。执行分支为 `dev/lead-collection`，修订基线 `64089ac52bf222ed76d30f237b455aaa90b13a7d`。 [试点准备报告](SG-ZERO-COST-SOURCE-01_PREPARATION_REPORT.md)

## 一、确认的事实和审核顺序

公司负责人明确确认，绿磐科技自项目开始始终只有一位真实 Single Owner，当前没有第二位真实管理员或符合该试点权限的独立审核人。先前材料中的双人审核条件来源于初始试点设计，现记为 `NOT_APPLICABLE`。原设计与前序证据保留供追溯。账号、代理角色、程序校验或自动化测试不代表额外人工审核人。

现行 **Single Owner Controlled Evidence Review** 保留原 36 个编号，每组 12 个，RMC、GRINDING、PHC_PC 各组预设 6 个独立证据正例、4 个反例及 2 个边界。全部样本仍为空白占位。既有分层、企业与场所粒度、证据标准、对照指标、分母和质量停止条件沿用。历史 36 个盲测样本与统计仍独立，未参与本次修订。

| 阶段 | 可核验记录 |
| --- | --- |
| 先冻结样本范围 | 保留 36 个编号、类别和核验标准，固定观察窗口与获权用途，记录有效样本不足。 |
| 独立取证 | Single Owner 在接触预测、候选或 A/B 结果前，按字段核验身份、UEN、企业角色、真实工厂和运营方、设备、产品、生产状态及获权联系方式。每项保留来源 URL、名称、证据日期、获准原文摘录及文件 SHA256，重要事实尽量由独立上游交叉核实。 |
| 冻结真值 | 记录批次、真值版本及 SHA256、冻结时点和首次查看系统输出的时点。不能证明先冻后看的样本单列并排除出主对照；新证据以审计修订补录，保持原主对照。 |
| 对照并裁决 | 沿用原 A/B 指标。增加结果披露项，包括净新增可信字段、错误归属、企业和工厂识别准确率、获权联系方式有效性以及 Owner 各阶段的实际复核时间。证据不足为 `UNKNOWN`，矛盾证据为 `CONFLICT`。身份明确、证据充分、事实有效且获权方可标记 `VERIFIED`。 |

将来对照结果须明示人工审核人数为 1，披露证据选择和抽样局限、同一人两阶段产生的记忆及判断偏差。自动检查只用于确认冻结时序、来源、摘要、权限和统计；不计算或报告两位评审者之间的一致性。 [机器试点计划](evidence/sg_zero_cost_source_01/pilot_36_sample_plan.json)

## 二、门禁逐项核验

- `real_execution` 保持 `NOT RUN`，`authorizes_execution=false`，`owner_approval=null`。单人审核的治理已确立，实际收件、执行和用途仍待原 Single Owner 批准。
- `verified_quality`、`crm_export_cross_border`、真实来源执行、收件检查点和静态产品接线保持 `BLOCKED`。未开放 CRM、正式线索、跨境传输、导出、备份或云同步。
- ACRA、BCA、GeBIZ、OSM 和 Overture 的来源及字段许可、引用和候选文件均沿用原审批包。新 CSV 文件数量、字节和行数、算力、14 天最大留存及所有原上下限保持一致。原 7.2–12 人时估算按一个人两阶段计算，冲突补证沿用原 1–3 人时。 [审批包](evidence/sg_zero_cost_source_01/source_approval_packet.json) · [成本](evidence/sg_zero_cost_source_01/cost_estimate.json)
- 本次未发起真实来源访问或文件下载，未操作账号、正式数据库、生产依赖、CRM 和 WorkBuddy 工作树，未推送。前轮 106 项合成回归是准备阶段的历史记录，本轮用文档及数据一致性检查验收治理变更。

## 三、归档与可追溯证据

修订 [项目规则](../../../AGENTS.md)、[项目总规划](../../../VERDANTROCK_PROJECT_MASTER_PLAN.md)、[数据治理](../../architecture/DATA_GOVERNANCE.md#42-single-owner-单人证据审查) 和 [交接](../../HANDOVER.md)，同一验收任务行保留准备报告并登记本轮修订，不重复登记来源研究任务。 [机器核验证据](evidence/sg_zero_cost_source_01/single_owner_review_revision.json) · [正式验收索引](../INDEX.md)

Obsidian 追加确认事实、现行流程和交接状态，保留前轮提案及其时点，增加与本报告的双向链接。 [开发与数据质量规则](obsidian://open?vault=%E4%B8%AA%E4%BA%BA%E7%9F%A5%E8%AF%86%E5%BA%93&file=%E8%BD%AF%E4%BB%B6%E9%A1%B9%E7%9B%AE%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%2F00-%E9%A1%B9%E7%9B%AE%E7%AE%A1%E7%90%86%2F%E9%A1%B9%E7%9B%AE%E5%BC%80%E5%8F%91%E4%B8%8E%E6%95%B0%E6%8D%AE%E8%B4%A8%E9%87%8F%E8%A7%84%E5%88%99%202) · [软件总体规划与开发路线](obsidian://open?vault=%E4%B8%AA%E4%BA%BA%E7%9F%A5%E8%AF%86%E5%BA%93&file=%E8%BD%AF%E4%BB%B6%E9%A1%B9%E7%9B%AE%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%2F01-%E9%9C%80%E6%B1%82%E4%B8%8E%E8%A7%84%E5%88%92%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%E6%80%BB%E4%BD%93%E8%A7%84%E5%88%92%E4%B8%8E%E5%BC%80%E5%8F%91%E8%B7%AF%E7%BA%BF) · [运行交接](obsidian://open?vault=%E4%B8%AA%E4%BA%BA%E7%9F%A5%E8%AF%86%E5%BA%93&file=%E8%BD%AF%E4%BB%B6%E9%A1%B9%E7%9B%AE%2F%E7%BB%BF%E7%A3%90%E7%A7%91%E6%8A%80%E8%BD%AF%E4%BB%B6%2F05-%E7%89%88%E6%9C%AC%E4%B8%8E%E9%83%A8%E7%BD%B2%2F%E5%BD%93%E5%89%8D%E5%BC%80%E5%8F%91%E4%BA%A4%E6%8E%A5%E4%B8%8E%E8%BF%90%E8%A1%8C%E6%A3%80%E6%9F%A5%E7%82%B9)
