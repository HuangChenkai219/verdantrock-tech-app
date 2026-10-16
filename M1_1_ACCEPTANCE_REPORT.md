# M1.1｜试点准入与执行准备验收

日期：2026-10-15。基线：Architecture Baseline v1.0 / 六项Accepted ADR。**本轮真实外部HTTP/DNS请求0；不修改正式数据库或既有人工判断。**

## 1. 验收结论

离线审查、准备入口和隔离业务流程验证完成；**真实来源准入未通过，当前不能进入一次正式采集**。原因是运营方当前用途政策unknown、服务端白名单输出未核实、尚无新真实请求授权及正式来源写入准入，当前Codex环境也明确禁网。

不以这些阻断推翻M1成果，不把Execute的阻断当作真实HTTP失败或0地点响应。后续先批准有限文档核查/提供当前证据，再确定最小协议及单次请求方案。

## 2. 实际代码与复用

| 新文件 | 功能 |
|---|---|
| `lead_collection/trial_preparation.py` | 精确两标签/bbox草案、确定性草案hash、只读预检、独占准备包及历史指纹验证、阻断Execute；离线白名单响应验收并复用adapt_osm |
| `scripts/m1_1_trial.py` | Preflight/Prepare/Execute/Verify，本机PowerShell安全JSON输出；异常仅白名单代码，不打印原始错误 |
| `tests/test_m1_1_trial_preparation.py` | 22项离线用例，覆盖范围、非必要字段拒绝、尾部检查、partial、非法响应、草案幂等/篡改与不联网门禁、Windows控制台编码、预检失败退出码 |

原OSMSource、Transport、UsageLedger、Router、M1应用服务、复核/撤销/导出不重写。没有修改旧业务代码、配置、架构文件或数据库结构；没有新增第三套权限或预算系统。

真实HTTP执行与账本装配**未实施**，因来源/投影准入未过而停止该路线；不是宣称所有四阶段已经具备正式网络执行能力。Prepare产生proposal_id，未伪造实际授权/执行ID。未来获得批准后须复用既有账本及独占一次性执行机制，不从本草案取旧额度。

## 3. 当前既有真实资料

| 指标 | 当前值 / 解释 |
|---|---|
| 正式企业主档 | 5，原有记录，不是7个登记候选自动升级 |
| ACRA活跃候选 | 7（主23951三条、次23951一条、主23959三条） |
| OSM既有要素 | 27，均非SG |
| SG样本 / 关联建议 / 持久化M1关系 | 0 / 0 / 0 |
| 独立生产/工厂确认 | 0 / 0；unknown不解释为企业不存在 |
| 本轮新增销售资格 | 0；七候选sales=pending |
| Google Place ID / 复核事项 / 字段证据 | 38 / 46 / 33，全部保留 |
| 历史企业核实计划 | 原有21项文件/记录保留；本轮未把文档核实清单冒充新执行任务 |

七候选逐项核实建议见执行计划。当前无独立证据支持它们在bbox内经营，未强行关联或缩小/替换区域。未重新下载ACRA、未复用任何历史额度。

## 4. 实际验证与测试

运行：

```powershell
.\.venv\Scripts\python.exe scripts/m1_offline_tests.py tests/test_m1_1_trial_preparation.py tests/test_m1_application.py -q --basetemp=data/test_tmp/m1_1_integrated --junitxml=data/diagnostics/m1_1_targeted_integrated.xml
.\.venv\Scripts\python.exe scripts/m1_offline_tests.py -q --basetemp=data/test_tmp/m1_1_delivery --junitxml=data/diagnostics/m1_1_delivery_tests.xml
```

针对性初版：**53通过**（当时21新增 + 32原M1），29.56秒。随后在操作指南核对中新增预检失败退出码用例，先复现失败，再修正退出码；最终22项新增用例随全量运行。中间585项通过记录保留于 `m1_1_final_tests.xml`，不冒充最后改动后的结果。最终结果及历史保护结果见下方追加核验。

测试采用网络阻断入口，临时数据库与合成响应；不是新加坡真实地图结果。既有M1用例重新覆盖建议、独立证据确认/否决/暂缓、重复命令、撤销、状态重读、review导出与sales拒绝。没有将合成OSM/ACRA夹具计入真实数量。

过程发现PowerShell旧编码页不能打印版权符号，已先复现失败再修复新CLI的JSON转义；原适配器未改。初始缺模块红测和编码红测保留，不冒充最终通过。实际CLI的Execute仅用于阻断检查，没有发送请求。

## 5. 来源与待审批事项

已确认：本地配置指向原端点、所有候选端点pending、旧输出可能接收贡献者/任意标签、现有ODbL隔离/去向硬门禁、地理缓存可重现。

未知：运营方现行政策、SG目标设施覆盖、七候选与地点关系、服务端精确白名单输出、最终用途授权。参考链接和**5页面/最多5次的拟议文档访问计划**见来源报告；未访问、未发送支持邮件。

继续真实采集需依次通过：来源/用途证据 → 最小协议和严格资源验证 → 最终范围hash → 新单次授权/执行账本与获准工作库 → 获准联网本机。若不通过，停止OSM路线，另报同国Overture评估，不自动切源。

## 6. M2/M3影响

`lead-collection.v1`、实体/地点/关系/任务ID语义、复核命令及销售门禁均不变。本轮准备包属于试点内部工件，不冻结成新公共API或授予常设授权。M2仍需持久化Worker/常设授权；M3仍需员工认证、API去向权利和可呈现字段评审。此次来源准入未知不阻止它们按既定契约继续设计，但**不构成启动M2/M3的批准，也不补齐MVP真实双来源验收**。

## 7. 后续最小动作

请先审阅来源报告列出的有限文档核查计划，或提供当前运营政策/投影协议的可靠快照。未取得这一步证据前，不建议直接批准旧查询的一次真实请求。本轮完成后停止，不启动其他阶段。

## 8. 最终核验记录

- 最终代码完整回归：**586 passed，0 failures，0 errors，0 skipped，257.87秒**。原564项保留，新增22项。证据：`data/diagnostics/m1_1_delivery_tests.xml`。
- 三份正式库均integrity=ok、foreign_key_errors=0，文件SHA256与本轮执行前一致；revision仍为0007 / osm0001 / acra_batch0002。
- **446个既有受保护文件无变化**：覆盖旧业务源码/测试/脚本、配置、架构、历史报告、授权、诊断JSON及三库。原有21项核实计划仍在；本轮不迁移、不备份恢复、不重置标记。
- 完整性证据：`data/diagnostics/m1_1_before.json`、`m1_1_integrity.json`；只读预检：`data/diagnostics/m1_1/preflight.json`。
- 四阶段入口已实际运行检查：Preflight成功、Prepare生成独立草案、Execute返回安全阻断、Verify检查草案及历史一致；**未生成实际authorization_id/execution_id或HTTP调用账本记录**。
- 新工件仅为三份Python文件、四份本任务报告和本轮诊断/测试/草案工件；没有修改已有业务文件。`lead-collection.v1`及六项ADR指纹保留。
- 真实HTTP尝试0，企业CSV/ACRA/Google请求0，新SG地图数据0；不存在真实OSM响应或跨来源关联验收。来源版本未发现，保持null；不能用离线合成响应里的版本冒充真实版本。

本轮通过的是**离线准备与保护机制验收**；来源服务/许可/最小协议准入、真实地图获取和真实业务关联均仍待完成。物理部署、Worker调度、桌面框架及后续开发顺序不变更。
