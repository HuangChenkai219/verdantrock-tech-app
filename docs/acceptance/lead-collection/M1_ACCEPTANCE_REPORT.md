# M1｜离线工程验收报告

日期：2026-10-15（Asia/Singapore）。运行环境：既有Windows项目工作区与虚拟环境，Python 3.14.5。遵守Architecture Baseline v1.0及六项Accepted ADR。

## 1. 验收结论

**M1本轮获准的代码开发、离线业务流程、最小契约及已有真实资料只读接入验收通过。真实新加坡双来源关联与人工核实闭环尚未通过，等待新的有界试点授权和来源权限确认。**

没有用测试样本代替真实企业结果，没有因任务结束把Lead Collection MVP v1.0标为已完成。没有开始M2、M3、M4或D1。

| 验收项 | 本轮结果 |
|---|---|
| 最小统一应用服务/保留旧CLI | 已实现，离线与回归通过 |
| Country Source Router、多Provider用途/优先级/能力/许可/资源计划 | 已实现，只读Dry Run；真实执行始终阻断，无自动fallback |
| 企业/地点建议、独立证据、人工关系复核/撤销 | 已实现，隔离样本通过；真实关系0 |
| 登记候选分维度复核、幂等与撤销 | 复用原ACRA服务并提供统一命令，隔离测试通过；真实判断未修改 |
| 查询/筛选/证据/许可review导出与sales门禁 | 已实现；已有真实资料查询通过，导出测试仅使用隔离样本 |
| 最小业务契约 | lead-collection.v1已实现并说明，不是HTTP API或数据库升版 |
| 新加坡OSM实时覆盖/服务政策 | 未联网核实，当前pending/unknown，不能宣称具备已确认工业样本 |
| 新真实采集/企业人工核实 | 未执行；需要下一次明确审批 |

实施细节见 [M1_IMPLEMENTATION_REPORT](M1_IMPLEMENTATION_REPORT.md)，契约见 [M1_CONTRACT_SPEC](../../../M1_CONTRACT_SPEC.md)，试点边界与阻碍见 [M1_SG_SOURCE_TRIAL_PLAN](M1_SG_SOURCE_TRIAL_PLAN.md)。

## 2. 当前代码实际执行的测试

最终全量命令：

```powershell
.\.venv\Scripts\python.exe scripts/m1_offline_tests.py -q --basetemp=data/test_tmp/m1_verified_final --junitxml=data/diagnostics/m1_verified_final_tests.xml
```

**564 passed，0 failed，0 errors，0 skipped；225.77秒。** 原532项保留，新增32项；不是通过修改旧测试来适配新实现。证据：[最终JUnit](../../../data/diagnostics/m1_verified_final_tests.xml)。

针对性命令：

```powershell
.\.venv\Scripts\python.exe scripts/m1_offline_tests.py tests/test_m1_application.py -q --basetemp=data/test_tmp/m1_shard_green --junitxml=data/diagnostics/m1_targeted_delivery.xml
```

**32 passed，29.52秒**；证据：[M1针对性JUnit](../../../data/diagnostics/m1_targeted_delivery.xml)。另外实际执行了compileall、CLI leads --help、Git diff空白检查、查询/计划Schema JSON roundtrip及三库只读核验。Git仅提示既有Windows换行转换提示，无diff空白错误。

### 核心覆盖

- 登记与地图粒度、无坐标不造点、多条件筛选/有界分页、来源证据投影、无自动生产确认。
- 可靠标识/同名仅建议，默认只读、真实库写保护、关系许可unknown/到期、独立证据绑定及拒绝Google来源。
- 复用原复核/撤销、并发revision、命令重放/冲突、碰撞旧非JSON操作记录、版本变化停止确认。
- review/sales权限分别验证；销售正例仅在隔离库显式完成原业务批准后导出，未准入样本导出0；混入OSM拒绝、CSV公式注入与禁止覆盖。
- 原RightsGrant和当前配置上限双重检查；收紧OSM/ACRA配置后阻断旧内容复用；阻止把Google内容改名为ACRA；旧C试点范围不错误否定已验证A分片观察。
- Router稳定ID/Scope Hash、国家范围、用途/能力、来源禁用、优先级冲突、批次请求上限、无执行/授权副作用；计划与回执Schema分离。

所有新测试使用临时库/协议形状的虚构资料，明确不是本次真实企业发现。部分测试为验证既有正式门禁，在隔离库将协议样本标为non-synthetic；这种测试安排不改变样本的虚构性质，也未进入正式数据库。测试入口阻断真实HTTP、DNS及socket连接；没有关闭TLS、改变代理或修改沙箱禁网设置。

### 开发中发现的问题与处理

1. 首次全量从stdin运行，出现5个Windows spawn失败：
   - test_pbf_nodes_ways_relations_and_manifest_provenance
   - test_primitive_cap_is_not_full_coverage
   - test_local_import_is_idempotent_and_keeps_entities_separate
   - test_local_administrative_geometry_filter_and_mutation_guard
   - test_legacy_source_service_cannot_persist_synthetic_local_adapter

   原因由错误栈确认是子进程无法载入项目下的 `<stdin>`，不是已验证OSM协议失效。新增带主入口保护的离线测试脚本，原OSM解析器未修改。相关14项随后全部通过，最终全量也通过。首次失败记录保留于 [m1_full_tests.xml](../../../data/diagnostics/m1_full_tests.xml)，不改写为成功。
2. 权限边界测试发现当前配置收紧后旧许可仍可能被直接使用，已补双重约束。
3. 真实资料只读复测发现旧rights_for仅允许C试点，不能用于重发A/B历史记录的许可；已改为在原记录绑定grant上叠加当前权限上限，新增A分片兼容回归。没有修改旧配置或扩大历史grant。
4. 旧操作ID碰撞时可能解析非JSON证据，已在解析前检查关联对象，返回固定operation_conflict。

期间一次未完成的回归在修正A分片兼容问题时中止，不作为验收依据。中间561项通过也不冒充最终代码结果；本报告采用最后564项完整运行。

## 3. 既有真实资料的实际读取

证据：[m1_offline_validation.json](../../../data/diagnostics/m1_offline_validation.json)。真实含义是“读取既有真实资料”，不是“本次新请求获取数据”。该检查有显式网络阻断，HTTP请求和阻断触发数均0。

| 指标 | 实际值 |
|---|---:|
| 正式companies | 5 |
| ACRA活跃登记候选 | 7 |
| 全部既有OSM要素 / SG要素 | 27 / 0 |
| Google Place ID | 38 |
| M1新真实关联建议 / 持久化关系 | 0 / 0 |
| 本轮新增企业/候选/复核/字段证据 | 0 / 0 / 0 / 0 |
| 新独立生产/工厂/销售确认 | 0 / 0 / 0 |
| 本轮新HTTP / 新授权 / 正式迁移 | 0 / 0 / 0 |

7条ACRA候选全部staged、未关联正式Company，身份/行业/生产/设施和销售不能因名称或登记SSIC升级：

| 候选 | 登记主/次行业 | 下一步独立核实重点 |
|---|---|---|
| ALLIANCE CONCRETE SINGAPORE PTE. LTD. | 23951 / 41009 | 准确UEN、当前实际产品、具体工厂与经营法人关系 |
| CONCRETE INDUSTRIES PTE. LTD. | 23951 / 无 | 登记身份与当前经营、描述缺失/冲突信号及生产地点 |
| CHINA YONGSHENG LIMITED | 23951 / 08101 | 法人/集团与实际经营主体、工厂及当前产品证据 |
| AUTO LEAN PTE. LTD. | 41001 / 23951 | 施工/后张工程与混凝土生产的区别 |
| CEMAC TONG (PRIVATE) LIMITED | 23959 / 64202 | 控股描述与实际制造主体的区别 |
| CEMENTONE (S) PTE LTD | 23959 / 41009 | 描述缺失；制造/施工/经销角色、真实设施 |
| CPP GLOBAL PRODUCTS PTE LTD | 23959 / 22215 | 描述缺失；产品、材料、制造与销售角色 |

每家均须分别核实官网归属、可使用业务电话/邮箱、生产/工厂及销售准入；当前未知不表示不存在或无价值。原21项独立核实计划保留，本轮未把文档清单冒称为新增系统任务。

任务5.2.12既有15HTTP/3Poll/3CSV、22处理行/4新候选、C partial及本地重放均保留为历史证据；本轮没有重新下载或再次导入。没有真实跨分片相同UEN或SG跨来源关联样本，不宣称已真实验证这些场景，也不计算Precision/Recall。

## 4. 数据、授权与配置完整性

开发前记录 [m1_before.json](../../../data/diagnostics/m1_before.json)，只读复核结果 [m1_integrity.json](../../../data/diagnostics/m1_integrity.json)。

- 310份既有配置、架构、授权、诊断及三库文件前后SHA256一致；本轮新增M1文件不计为历史文件变更。
- 三库integrity_check均ok、foreign_key_check错误0，全部原表行数与基线一致。
- 正式库保留0007、OSM保留osm0001、ACRA任务库保留acra_batch0002；没有新增Alembic revision或正式迁移。临时测试库按原迁移创建不等于正式库迁移。
- companies/locations/source_records仍5/5/5；ACRA候选/观察7/7；复核46、字段证据33、company_facts33；OSM27、Google ID38不变。
- review_actions/company_verifications/acra_actions仍0/0/0；没有新增人工判断或客户资格。
- ACRA任务库jobs/grants/calls仍8/4/23，version_batches/selections/calls仍2/6/16；原任务、claimed、授权、Scope Hash与预算记录未重置。
- 原Provider配置、Google US$1预算、来源许可策略与已接受ADR不变；仅新增M1离线配置，未启用新地区实时采集。
- 没有读取/打印密钥内容，没有commit/push、部署、客户端或调度操作。

## 5. 已知限制与下一步审批

1. 当前SG OSM样本为0，无法证明推荐窗口已有目标设施或匹配七候选；服务政策本地记录pending。试点计划明确区分可靠边界证据与缺少设施覆盖证据。
2. 既有out meta center可能附贡献者信息及含个人联系信息的tags；最小返回/允许接收范围未评审前不能直接执行。不用“先接收再删”替代用途审核。
3. 关系/登记写操作仅开放给隔离副本；正式关系写入须另批，不能靠命令开关解除真实库保护。当前没有员工身份服务，M3再接入。
4. M1计划不创建真实执行授权；未来请求必须重新绑定精确标签/范围、来源使用权、版本及持久化账本。M2常设授权、Worker和M3 HTTP尚未实施。
5. 当前聚合查询最多每来源1000条，不是大规模跨库查询平台；OSM API/导出不自动放开，review CSV刻意不包含全部登记字段或地图内容。

**下一步应审阅单次SG OSM试点及前置使用权/覆盖证据，而不是立即启动M2/M3。** 如获准，拟最多1次HTTP、1MiB、100要素、失败不重试，ACRA复用已有7候选；具体前置门槛见试点计划。当前未授权，不执行。真实业务门槛通过后再按已批准路线进入后续阶段。

本阶段交付后停止。
