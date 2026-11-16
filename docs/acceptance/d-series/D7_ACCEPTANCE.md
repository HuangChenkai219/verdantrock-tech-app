# D7 多来源结果持久化：实施与 Windows 隔离验收

日期：2026-10-21。结论：**专用隔离测试持久化闭环通过；真实来源业务入库尚未通过，阶段有限通过**。本轮已停止所属开发进程，不自动进入下一阶段。

## 实际交付

复用 D6 配置引用、编译、双人审批、发布及 Worker 协议。OSM 两条、Overture 一条固定合成记录通过真实 Worker 代码提交到专用测试表；真实 Windows EXE 读取运行回执、来源筛选列表、详情及批次溯源。停止并重新启动所属 supervisor/API/Worker 与 EXE 后，原记录和原回执仍可读取，没有重复执行成功操作。

返回 `ingested=true` 仅表示**目标测试分区已提交**，同时固定返回 `synthetic=true`、`storage_scope=synthetic_test`、`business_ingested=false`。没有向正式业务 Company、ACRA candidate、OSM record 或 CRM 主档写入测试结果。没有改动 `synthetic_import_denied`、正式三库或生产授权。

## 数据模型及事务

权威存储仍为当前工作区的 `leads.sqlite3` 与 `osm_leads.sqlite3`，没有第三套平行线索权威。新增的 `test_ingress_*` 是明确的测试命名空间，不是新的业务主档。原有业务模型、EvidenceManager 和三套正式数据库保持原义。

| 实体 | 测试存储映射与边界 |
|---|---|
| 原始来源观察 | `test_ingress_observations`，Provider/source ID/version 唯一；保存原 DTO、内容 hash、原 RightsGrant；新版本保留旧观察 |
| 来源许可 | `test_ingress_grants`，复用 RightsGrant，限定 synthetic-source-review、国家、版本、字段及有效期；CRM、CSV、B2B均明确denied；另有宿主显式几何存储许可，默认拒绝 |
| 规范化主体/法人标识 | `test_ingress_entities`，测试主体独立ID；姓名和地址不作为合并依据；只有同分区精确测试法律标识断言可共用主体，不证明真实法人 |
| 地点 | `test_ingress_locations`，不同来源记录保留独立地点；同址不同主体不合并；原坐标只作已准许的测试存储，不开放HTTP几何读取 |
| 待复核候选 | `test_ingress_candidates`，稳定测试候选ID，`pending_test_review`；无Sales资格、无业务企业指针，不进入原人工复核状态机 |
| 来源关系 | `test_ingress_links`，批次→观察→候选；这是来源声明，未充当已确认的企业经营地点证据；不自动写 EvidenceManager |
| 批次/回执/审计 | `test_ingress_batches/receipts/audit`，批次绑定查询、版本、规范化内容；原 execution ID 是回执键；提交时间、执行授权引用、内容hash及结果同事务保存 |

OSM 原始数据、主体、地点和观察只写入 `osm_leads.sqlite3` 的测试分区，不能与 Overture 的中央测试主体合并。原 ODbL HTTP 硬上限保留，名称、地址、坐标及行业不经新列表泄露；内容搜索、排序和总量筛选先使用同一许可投影，避免用隐藏字段匹配结果推断内容。

每个目标分区采用 `BEGIN IMMEDIATE`，记录、候选、关联、回执和审计原子提交。重复 execution ID 必须具有相同内容/计划；不同执行的相同来源版本只返回存储重复，不增加主体或地点。Provider扫描、Provider内部去重/拒绝与存储重复分别计数，不能混成实际采集数。新版本保留原始来源观察；身份变化要求复核，不静默迁移主体。

跨 Worker 库不声称分布式原子事务：先在 Worker 提交无源内容的 intent 检查点；持有 Worker 权威写锁复核租约、授权、取消、范围、许可后，提交目标库事务；最后记录完成检查点。目标提交后中断，恢复只读取原 execution 回执并核对内容hash，不重新调用持久化。intent存在而目标无回执时进入 `needs_reconciliation`，停止自动重试；没有目标成功回执就不显示已入库。Worker运行状态与目标提交状态分开展示。

测试schema版本为2，首次初始化必须显式执行，已存在schema拒绝覆盖。启动器验证版本、绑定路径、库完整性与模式；旧测试schema不会自动升级。失败迁移回滚不破坏原表。首轮开发中产生的schema1工作区和失败证据保留；当前验收使用新schema2工作区。

## 桌面与 API 接线

- 原线索库增加固定来源筛选（默认仍为ACRA）、测试持久化标签和批次溯源；原运行日志增加持久化候选跳转。保留 Workbuddy 五主导航、22页面及现有组件，没有重建页面。
- `GET /v1/leads` 最小扩展固定 `sg_acra/osm/overture/all`；原详情、证据与编译结果接口读取真实存储及原回执。Rust只增加固定来源enum，不开放任意URL、路径、Shell或通用数据库访问；原生能力授权未新增。
- API新增可选存储范围/回执元数据。对 D6 OpenAPI 的192个操作逐项比较：191相同，只有线索列表provider参数变化；DTO变化仅LeadResource、MapPlace。见 [契约比较](../../../desktop/evidence/d7/contract-diff.json) 与 [D7快照](../../api/lead-http.v1.d7.openapi.json)。全components签名变化不提升历史业务或授权状态。
- CRM预览明确返回 `synthetic_test_not_business_eligible`，无预填资料；业务字段复核拒绝测试命名空间，即使来源ID与业务记录碰撞也不能读取业务许可或修改企业字段。行业显示同时核验当前/原字段权利；几何不从retention推导为可读取。

## 实际验证证据

| 检查 | 结果与证据 |
|---|---|
| Windows原生闭环 | [e2e.json](../../../desktop/evidence/d7/e2e.json)，11项检查为true，0页面未捕获异常；审批/发布/触发均实际UI操作，Python API和Worker均为本机所属进程；screenshots为实际WebView2截图 |
| 重启读取 | 同一测试工作区、同一EXE，重启API/Worker/EXE后精确核对原批次回执；从日志跳转候选详情；原7条ACRA仍可查询 |
| 本次核心与HTTP回归 | [backend-targeted-final.txt](../../../desktop/evidence/d7/backend-targeted-final.txt)：21 passed，含真实SQLite重开、重复/并发、版本历史、回滚、字段/国家/期限拒绝、未知intent、提交后中断恢复、原查询与ODbL拒绝；[跨来源分区测试](../../../desktop/evidence/d7/cross-provider-test.txt)：1 passed，验证相同测试标识也不能跨ODbL合并 |
| 受影响字段安全回归 | [security-final.txt](../../../desktop/evidence/d7/security-final.txt)：43 passed，包含D6字段复核及D7拒绝，和上述用例有重叠，不累加为独立总数；其后新增的查询投影用例由21例覆盖 |
| 前端及Rust | [frontend-final.txt](../../../desktop/evidence/d7/frontend-final.txt)：25 passed；[rust-tests-final.txt](../../../desktop/evidence/d7/rust-tests-final.txt)：31 passed |
| 构建 | [build-r2.txt](../../../desktop/evidence/d7/build-r2.txt)：TypeScript/Vite/Tauri debug no-bundle成功；保留首次链接器临时文件错误，改用项目内可写临时目录后成功；>500kB chunk提示仍在 |
| 启动schema | [startup-schema.json](../../../desktop/evidence/d7/startup-schema.json)：当前schema通过；首轮旧测试schema安全拒绝，不自动修改 |
| 覆盖门禁 | 唯一目录features.json生成，最终以 [check-result.json](../../coverage/check-result.json) 与本轮coverage日志为准；检查通过不等于业务全覆盖或生产许可 |

最终独立开发EXE为 `artifacts/windows/verdantrock-desktop-d7-r2.exe`，SHA-256：`9221c1f3a6e388255438b1c19f934493fc0e05874c47c3882b5ace84c1ce0411`。首次失败构建后误复制的旧二进制已明确重命名为stale-build-unused，未用于验收。

原生验收包括失败后的续测，`continued_from` 保留所有attempt链。首轮schema1的原生操作因未知回执停住；schema2重做后两来源实际提交、查询及重启均成功，CRM预览因独立装配遗漏test scope最初返回404，修正后仅续测读取与拒绝，不重放已完成写入。保留失败截图和日志。一次包含未受影响Worker用例的过宽回归在72例进度后中断，未取得完整结论（backend-final.txt），未将其计为通过；最终改为明确受影响的定向测试。

## 完整性和真实来源判断

[integrity.json](../../../desktop/evidence/d7/integrity.json) 对比本轮不可覆盖的before.json：正式三库SHA-256不变，27,022个既有隔离数据库逐文件hash不变，15份历史EXE不变，原Workbuddy 74文件及26截图不变。新工作区原7条候选、观察、人工历史、业务Company/地点/来源记录均逐行不变；既有OSM记录不变；CRM和研发对象仍为空。正式及新库integrity/FK检查通过，OSM原始记录未写入中央库，所属进程已停止，实际请求账本为0。此网络结论针对任务所属进程与账本，不是整机抓包。

[历史样本核查](../../../desktop/evidence/d7/historical-scope.json) 确有7条非合成ACRA登记候选，保留的RightsGrant允许名称范围的内部使用/保留；另有5条历史Overture记录。**不是“没有真实记录”**。但当前D6 ProviderBatch强制synthetic，历史ACRA属于已有M1持久化体系；本轮没有把旧记录伪装成新的Worker输出、重新签发来源许可或在新适配器中开启真实业务写入。历史Overture也没有本轮新的正式字段/用途准入。故不能把本次测试存储通过写成真实Provider业务入库已验证。

## 遗留状态与下一阶段

原 [65项台账](../../d6/issues.json) 全部保留；D6-MULTISOURCE-INGRESS、D6-PROVIDER-CONTRACT、DI-032新增D7范围评审和测试子项证据，父问题未因测试通过而整体关闭。

1. **隔离测试持久化：已完成并取得原生证据。** 只覆盖固定SG合成OSM/Overture，另有同法人多地点、同址不同主体、并发和拒绝的后端证据。
2. **真实业务来源持久化：尚未验证。** 需将真实Provider DTO、既有许可/来源分区、M1候选及EvidenceManager连接到受控Worker事务；不能直接复用测试表充当正式线索。真实跨来源法人/地点匹配及关联审批也未由本次测试证明。
3. **仅技术适配：** ACRA历史M1入库能力保留；OSM/Overture固定离线样本已测试持久化；Google仍是原字段掩码/预算等适配代码，未收费调用。没有新增高德/中国登记或其它真实来源接线。
4. **外部依赖：** 真实来源版本、用途/保存/字段权利、有界请求或离线包仍须独立批准；不因技术闭环批准生产采集。当前测试许可到期后读取字段/写入会关闭，不能延长旧凭证或把测试许可改称生产授权。
5. **后续开发：** 真源新观察/同版本内容更新语义、跨库未知intent人工终态、完整真实候选准入和来源关系审计、许可撤销后的保留/清理策略、成熟地图底图及Sales正向原生链。正式SSO、发行和部署继续延期；本轮不自动实施。

## Windows 开发版启动

项目根目录运行：

```powershell
./desktop/scripts/launch-d7.ps1 -Role admin
```

选择 **D7 validated test persistence · synthetic only**（`3274de18-78b4-4d4b-807c-2171fd3691fa`）。使用宿主重新取得合法开发会话；测试许可不是员工生产授权。不要选择首轮失败schema1工作区试图覆盖升级。

沿用Vite/Tauri开发入口：

```powershell
./desktop/scripts/launch-d7.ps1 -Dev -Role admin -WorkspaceId 3274de18-78b4-4d4b-807c-2171fd3691fa
```

此HMR入口沿用既有流程，本轮未另行取得完整HMR验收。开发EXE是本机debug版本，不是正式安装器；不覆盖历史EXE，不使用Cargo可能带硬链接的输出直接管理工作区。
