# M4-Lite｜桌面外壳准入验收报告

日期：2026-10-17（Asia/Singapore）。适用 Architecture Baseline v1.0 和六项 Accepted ADR。**结论：READY_FOR_DESKTOP_SHELL；同时存在 DEFERRED_NON_GATING；production_ready=false。** 可以提交D1开工审批，本轮未开发桌面外壳、未宣布正式生产就绪。

## 1. 本轮实际结果

| 验收项 | 实际证据与结果 | 范围限制 |
|---|---|---|
| 既有合法数据与API | 新建隔离副本；localhost 独立API实际GET查到7条真实ACRA历史候选；详情、证据、建议、复核列表、地图、计划、历史、预算/安全日志可读 | 本轮新采集0；SG OSM/Overture地点均0；无真实SG关系确认 |
| 合规导出 | 同一副本M1应用服务实际Review导出7、Sales导出0；保留ACRA许可及署名 | 这7条是本地应用服务导出，不冒称7条均走了管理HTTP导出；未确认生产/销售 |
| 配置到结果闭环 | m3_2_local_trial实际API子进程+独立Worker：配置→审批→双人发布→固定快照→到期Mock ACRA→查询1→HTTP Review导出1 | synthetic=true，5次**模拟**协议请求，外部HTTP0；模拟身份，不是企业微信真实登录 |
| 定时与恢复 | m2_offline_demo独立进程在2026-10-17T12:31:26Z到期触发、读取旧7条；防重复、skip_unchanged；真实终止fixture进程后从step1恢复到step6且6次唯一效果 | 不是每日正式联网；没有签发常设正式授权 |
| 不确定请求 | m2_1_offline_demo正常5次Mock预算预留；另一个进程在2次预留时终止，恢复为needs_reconciliation，恢复wire尝试0 | 无自动重复发起、不回补额度；实际Provider网络仍禁用 |
| 生产拒绝 | 新启默认production localhost服务；无身份和开发admin凭证访问业务均503 production_identity_unconfigured；开发未认证401、越国/角色403 | 未关认证；无公网监听；真实SSO继续暂缓 |
| 关联/复核/许可/预算 | 原M1/M2/M2.1/M3/管理/发布的选定核心回归通过；包括关联确认/撤销、修订幂等、RightsGrant、CSV公式、费用及未知请求门禁 | 合成样本不计为真实企业关系或生产厂；没有全量安全审计声明 |
| 桌面接口 | 实际OpenAPI68路径/77操作，三个v1契约保持；API可启动、health、优雅停止；Worker独立持久化 | 无现成Tauri IPC/桌面打包/macOS实机；无WS/SSE；详见最小契约 |

## 2. 新鲜执行证据

全部为本轮重新运行，未用历史测试数量代替验收：

- [本地真实历史数据API](../../../data/diagnostics/m4_lite_a07d57fd-c810-40cc-9d01-e55e255e82f9.json)：完成于2026-10-17 UTC；7候选、Review7、Sales0、生产拒绝、正式三库未改。
- [M3.2业务闭环](../../../data/diagnostics/m3_2_e2e_m3_2_trial_b3cbd877-b97b-4a9c-abdf-86d4e4b8bd5b.json)：24次localhost业务操作记录，Mock ACRA5、Review1，独立进程运行。
- [Worker定时/检查点](../../../data/diagnostics/m2_demo_29392fc9-4da1-4306-a6a1-070ea67228bb.json)：定时执行0a5bf1a6-ba54-5d45-a366-3da07e56e552；故障fixture执行f28a6ceb-3fc5-5fbd-b1cb-759f83dc914f。
- [Provider对账恢复](../../../data/diagnostics/m2_1_demo_5abe14d4-ae55-4518-871a-7357818d26d3.json)：受控模拟协议，不确定请求恢复0次重发。
- [核心回归JUnit](../../../data/diagnostics/m4_lite_regression.xml)：**205项，205通过，0失败，0错误，0跳过；334.99秒**。包含新增6项准入分类测试，不重复累计6为211；本轮未运行整个项目全部用例。
- [汇总判定及三库检查](../../../data/diagnostics/m4_lite_final_evidence.json)：8项门槛全部true，blocking_issue_ids为空，production_ready=false。该分类基于上述证据，不签发任何执行授权。

回归命令（从项目目录，所有数据库使用临时库）：

```powershell
.\.venv\Scripts\python.exe -B scripts/m3_offline_tests.py -q tests/test_engine.py tests/test_task5_2_acra_service.py tests/test_m1_application.py tests/test_m1_3_overture.py tests/test_m1_3_api.py tests/test_m2_worker.py tests/test_m2_1_provider.py tests/test_m3_api.py tests/test_m3_1_management.py tests/test_m3_2_publication.py tests/test_m3_2_identity_lifecycle.py tests/test_m4_lite_acceptance.py --basetemp=data/test_tmp/m4_lite_regression --junitxml=data/diagnostics/m4_lite_regression.xml
```

验收脚本开发时先观察新增6测试因缺实现失败，再通过。localhost探测中纠正了验收调用方的两处契约错误：研究员读取全局日志应被403、地图不能额外传country_code。修正探测参数/身份并保留相应拒绝检查；**没有为通过测试放宽业务门禁**。

## 3. 历史和数据库保护

执行前468个既存文件指纹已记录；只有4份当前导航/阶段文档获准追加新决定，另464份受保护既存文件（含原业务源码、配置、架构/ADR、测试、历史授权/证据与正式库）无变化。既有工作区本来有未提交修改，本轮不覆盖或归因于本轮、不自动提交推送。

| 数据库 | 原revision | integrity / FK | 前后SHA256 |
|---|---|---|---|
| leads.sqlite3 | 0007 | ok / 0 | 984db1c81c28136dc70505e80285a6268c31caa7f4af3a388513b7b8d05bc761 |
| osm_leads.sqlite3 | osm0001 | ok / 0 | e68dc8a611762ea39466be955399c414fb4dfcef00878bbb637319a4cef7ab96 |
| acra_tasks.sqlite3 | acra_batch0002 | ok / 0 | 5ea3e76008cd7399d4ff5bc7f1e06052deeb0426b2ae97ee805b4ce74c4dc31d |

保留：正式companies5、OSM27、Google标识38、ACRA候选7、复核46、字段证据33；provider_runs18/provider_usage24；ACRA任务库grants4/calls23/version_calls16。全文件哈希一致同时保护旧行及其人工判断/核实计划，不把历史授权剩余量变成新额度。未迁移、恢复或重建正式数据库。

新写入仅data/test_tmp隔离库及本地诊断证据、文档与验收脚本。无新正式授权、TechnicalAdmission、业务RightsGrant、来源HTTP、真实身份请求或费用；外部请求0。HTTP记录中的Mock次数不能加到真实请求数中。

## 4. 新增文件和现有成果

- 新增 `scripts/m4_lite_acceptance.py`：隔离副本/localhost探测、准入分类；`tests/test_m4_lite_acceptance.py`：不允许P0/缺证据/生产状态冒充通过。
- 新增本报告、M4_LITE_ACCEPTANCE_PLAN、M4_LITE_DESKTOP_CONTRACT、DEFERRED_ISSUES_REGISTER。
- 只为当前状态追加README、DEVELOPMENT_SEQUENCE_AND_NEXT_TASK、LEAD_MVP_DELIVERY_PLAN、DESKTOP_SHELL_READINESS；保留2026-10-15/16历史正文与历史验收证据。
- Workbuddy原模板只读审计，74个非node_modules文件前后无变化；62源文件，22业务路由，26截图；tsc只读检查退出0。不重构M1–M3，也不修改六项ADR。

## 5. 模板与下一阶段

六份桌面审计/方案：

1. [模板架构审计](desktop/WORKBUDDY_ARCHITECTURE_AUDIT.md)
2. [页面与交互清单](desktop/WORKBUDDY_PAGE_INTERACTION_INVENTORY.md)
3. [业务缺口矩阵](desktop/BUSINESS_FEATURE_GAP_MATRIX.md)
4. [UI一比一还原](desktop/UI_PARITY_PLAN.md)
5. [前后端集成](desktop/DESKTOP_BACKEND_INTEGRATION.md)
6. [D1阶段计划](desktop/D1_DELIVERY_PLAN.md)

模板可直接复用React/TS/CSS和所有模块页面；必须适配API接线、字段/状态语义、隔离身份、受控文件/进程/权限。CRM、研发页面不删，但没有后端的部分明确演示。缺失证据/撤销/审批/审计入口先提最小补充建议，不未经批准重设计。

**下一项：用户审阅后批准D1.1/D1.2，在独立工作副本复用模板并建立最小Tauri2壳。** 当前只有Windows本机/浏览器证据；Windows Tauri/macOS均未桌面实机验收。正式SSO、真实地图/来源/无人值守采集、部署/运维等见12项延期登记，恢复须另获批准。

M4-Lite 已满足桌面准入最低要求。M4-Production 未完成；不能把本结论写为Lead模块全球真实覆盖完成、生产企业已核实或全系统Production Ready。本轮至此停止，不自动开始D1/M4-Production或追加来源调查。
