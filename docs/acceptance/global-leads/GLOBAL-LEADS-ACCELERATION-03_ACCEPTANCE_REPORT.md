# GLOBAL-LEADS-ACCELERATION-03｜Worker 网页传输与采集执行闭环验收

2026-11-20（Asia/Shanghai）。**专项结论 CONDITIONAL。** 在独立 SQLite 工作区验证真实 Worker 运行时执行固定合成网页，完整经过 `SafeWebsiteClient`、`EnrichmentService`、OSS-01.4、`FieldEvidence` 和人工复核。现有正式网页发送授权和执行围栏的组合缺失，真实传输 **BLOCKED**。真实网页、真实性能和原生界面 **NOT EVALUATED**。[机器验证](evidence/global_leads_acceleration_03/verification.json)

## 1. 原缺口与接入

Worker 原有 `claim`、租约和心跳，按明确的 `TaskSpec` 和服务器注册表调用 Provider。`UsageLedger` 预留在请求前检查授权有效期、来源、运行和每日限额、费用、急停及不确定状态。旧网页服务可以接收注入的传输函数。`SafeWebsiteClient` 默认网络入口仍被 `worker_execution_required` 拦截。D26 执行围栏当前接受固定合成路由和传输，现有 `StandingAuthorization` 的 `synthetic` 固定为真。国家 Router 对受控 Provider 做规划，未配置获准的正式网页发送路由。 [Worker](../../../src/verdantrock_leads/worker/runtime.py) · [UsageLedger](../../../src/verdantrock_leads/multi_source/usage.py) · [现有执行围栏](../../../src/verdantrock_leads/worker/execution_fence.py) · [国家路由](../../../src/verdantrock_leads/lead_collection/router.py)

```mermaid
flowchart LR
    A[Worker 领取原计划] --> B[租约、任务范围、站点许可]
    B --> C[EnrichmentService]
    C --> D[SafeWebsiteClient]
    D --> E[原 UsageLedger 预留与结算]
    E --> F[同站已批准合成响应]
    F --> D
    D --> C
    C --> G[OSS-01.4]
    G --> H[FieldEvidence 与人工复核]
    H --> I[持久收据及 Worker 检查点]
```

- `website_enrichment_fixture` 仅在显式构造的隔离注册表可选。固定 `WebsitePermission`、国家、站点、路径清单、内容摘要、配置和零费用。任务沿用现有站点访问及留存许可、公司来源检查和固定 `contact_evidence` 用途。既有调度器继续派发原计划。默认 CLI、API、Owner 和正式 Provider 组成未加入该注册表。
- 每个 URL 使用摘要作为本次执行的调用键。预留、账本状态、确认和检查点沿用现有工作流。已确认的固定字节可随任务恢复重放，无额外派发或计费。未确认结果保留原预留，标为 `needs_reconciliation`，同范围新任务也不能绕开。已知失败保存错误并终止，未增加自动重试。
- 用 Worker 执行 ID 对应 `EnrichmentRun`，证据写入原业务事务。提交时再次检查 Worker 权限与控制状态。若在业务提交后、Worker 完成检查点前中断，下一次继续处理同一提交收据。字段、人工复核和事实选择沿用旧模型，合成 Worker 强制关闭自动接纳。OSS-01.3、去重和 CRM 路径未涉及。

## 2. A–J 验收矩阵

| 项目 | 结果与证据 |
| --- | --- |
| A. Worker 网页传输 | **PASS（合成）**。使用 `Worker.run_once()` 从持久队列领取任务，再走原 Provider 注册表。 |
| B. SafeWebsiteClient | **PASS（合成）**。同站固定地址、robots、配额、响应长度、超时、404 和重定向用例均经过调用。所有重定向保持拒绝，目标域不被请求。私网及无效地址验证复用现有回归。真实 DNS、TLS 和重绑定行为未联网验证。 |
| C. EnrichmentService | **PASS（合成）**。Worker 使用固定站点授权，原 API 仍可使用原注入接口。请求失败和兼容回退写入 `EnrichmentRun`。 |
| D. OSS-01.4 | **PASS（合成）**。嵌套 JSON-LD、CP1252、Open Graph 和未知编码回退均经业务入口。Open Graph 提取继续作为观察，未扩展通过人审保存的字段范围。 |
| E. FieldEvidence | **PASS（合成）**。验证页面 URL、原字节 SHA256、JSON-LD 路径、规则及组件版本。法律后缀冲突未被采纳。 |
| F. 人工复核 | **PASS（合成）**。保存名称冲突复核条目，确认企业名称、人工身份和主档事实保持原值。 |
| G. 暂停、恢复及停止 | **PASS（合成）**。已结算请求在暂停和进程停止后不重新派发。取消后没有新请求或证据。证据提交后中断能恢复原收据。 |
| H. 请求预算和权限 | **PASS（合成）**。来源拒绝时零预留，超请求预算时阻止下一次发送，超限、超时和已知 HTTP 错误保留账本状态。未经允许的同站路径在预留前拒绝。 |
| I. 合成端到端 | **PASS**。先确认缺少接入模块时用例失败。终态回归 138 项通过，其中 17 项覆盖实际 Worker 网页链路。 [测试源码](../../../tests/test_website_worker.py) · [执行证据](evidence/global_leads_acceleration_03/regression.xml) |
| J. 性能和保护 | 文件 SQLite 同样输入对照与历史阶段指标并列。详见下一节。正式库、DEV_LOCAL 和 D22 保护对象按 SHA256 对照，Git HEAD 和暂存区保持原值。 [性能证据](evidence/global_leads_acceleration_03/performance.json) · [完整性验证](evidence/global_leads_acceleration_03/verification.json) |

## 3. 性能、账本和失败恢复

复用上一阶段 5 类合成 HTML，首页大小 224–64,261 B。对照同一主机和同一组响应下的直接补全及 Worker；Worker 测量含领取、授权/预算检查、解析、提交和检查点。上一阶段记录约 1,545.726 ms/15 次，使用进程内 SQLite 保存点。此次使用隔离文件库，以同轮直接入口作为可比对照。大页主要由 HTML 注释填充，长可见文本与真实网页未评估。 [测量脚本](evidence/global_leads_acceleration_03/benchmark.py) · [上一阶段原始记录](evidence/global_leads_acceleration_02/performance-and-quality.json)

| 合成样本 | 直接补全中位耗时 | Worker 中位耗时 |
| --- | ---: | ---: |
| 常规 UTF-8，224 B | 230.68 ms | 623.75 ms |
| 嵌套 CP1252，455 B | 241.31 ms | 540.24 ms |
| 未支持编码，224 B | 234.69 ms | 614.75 ms |
| 部分 JSON-LD，273 B | 233.71 ms | 535.16 ms |
| 两页，首页 64,261 B | 315.04 ms | 672.94 ms |

每类交替量测三轮。18 个成功取得的 HTML 页面在两条路径的解析状态相同，12 页完整解析、3 页部分解析、3 页按旧解析回退。Worker 33 次合成 GET 对应 33 次预留，重复派发和费用均为零。平均每页由直接路径的 212.874 ms 增至 Worker 的 556.372 ms。独立单样本 `tracemalloc` 峰值最大值为 632,546 B 和 656,069 B，进程 RSS 未测。 [最终测量](evidence/global_leads_acceleration_03/performance.json)

首次 Worker 量测平均 891.105 ms/页，分析发现同一次普通页面任务在授权与租约复核时重复进行 23 次工作区文件身份检查。把完整文件核验保留在注册和任务执行入口，每次授权继续核对已解析的权威路径、站点和任务范围，新增工作区标识后拒绝执行的回归用例。复测 Worker 页均耗时下降约 37.6%。现存时间包括原行业配置读取、账本事务和检查点开销。 [首次量测与剖析](evidence/global_leads_acceleration_03/performance-before-path-check.json)

## 4. 修改清单与遗留事项

业务代码改动为 [`website_provider.py`](../../../src/verdantrock_leads/worker/website_provider.py)、[`worker/contracts.py`](../../../src/verdantrock_leads/worker/contracts.py)、[`worker/service.py`](../../../src/verdantrock_leads/worker/service.py)、[`enrichment/http.py`](../../../src/verdantrock_leads/enrichment/http.py)、[`enrichment/service.py`](../../../src/verdantrock_leads/enrichment/service.py)。本任务新增端到端测试、基准、验收报告及证据，并更新 catalog、INDEX、`ENRICH-EXTRACT` 和 Worker 相关覆盖追溯。沿用现有本地组件与运行依赖，无新增 Schema、数据库迁移、正式库写入或依赖安装。

Git 分支为 `main`，起始 HEAD 为 `da99f8f4b417526aad25c5ca9f50497db986fe94`。正式归档沿用 catalog，按指定 `global-leads` 路径登记。未提交或推送。前后文件清单、原未提交内容核对及账本证据见[机器验证](evidence/global_leads_acceleration_03/verification.json)。

1. **BLOCKED**。现有网页许可可判断访问及留存，但仓库未有可供当前 Worker 使用的真实网页授权和正式发送注册表。保持生产接入关闭。已批准合成路径可按计划范围运行，无逐请求人工审批。
2. **NOT EVALUATED**。未核实获准真实网页样本。实际外部 HTTP 请求、费用和正式入库均为零。真实域名 DNS/TLS 发送、真实数据精度、原生桌面和生产调度没有验收。
3. **LRI-02 BLOCKED**。ACRA 的原独立来源和存储批准状态保留。 [LRI-02 原验收](../lead-collection/LRI-02_ACCEPTANCE_REPORT.md)

任务完成后停止，等待负责人验收。
