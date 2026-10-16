# M2.1｜ACRA 与 Worker 安全集成规范

日期：2026-10-15。Architecture Baseline v1.0 / ADR-0001–0006 保持 Accepted，原文不修改。沿用 lead-collection.v1、lead-worker.v1、lead-http.v1。

## 1. 接口与职责

`WorkerService(..., provider_registry=ProviderRegistry(AcraProvider(...)))` 是受信 Python 组合入口。只有受信服务器代码可以装配，不接受 HTTP 提交的模块、函数、URL、Session 或数据库路径。

Worker 负责到期、领取、心跳、取消、授权、预算与回执；AcraProvider 只包装原 `execute_with_versions → execute_batch → FilteredDownloadClient → ingest_csv`。原版本发现/锁定、字段映射、官方签发 URL、流式上限、SSIC、RightsGrant、UEN、观察和复核代码保留。

本阶段唯一可装配的 Transport 是 `OfflineAcraTransport`：只从预置字节读取，没有网络客户端。即使修改 enabled/synthetic/isolated_only，也不能让它访问网络；缺少受信 Registry 的普通 Worker、M3 管理接口和未知 Provider 仍拒绝 provider 执行。

```mermaid
flowchart TD
    D[持久化每日计划] --> W[Worker 领取及租约]
    W --> A[原 StandingAuthorization 与来源权限]
    A --> P[受信 ACRA 兼容适配层]
    P --> V[原两阶段版本发现与锁定]
    V --> L[Worker UsageLedger 唯一额度预留]
    L --> C[ACRA 调用审计及委托引用]
    C --> T[原 FilteredDownloadClient + 模拟 Transport]
    T --> I[原 CSV 校验 / UEN 去重 / 暂存]
    I --> R[持久化协议检查点及 Worker 回执]
    L --> U[中断或证据不一致: needs_reconciliation]
    C --> U
```

## 2. 确定性范围

TaskSpec 新增可选 `acra_selection={shard,dataset_id,side,code}`。未设置时按原字段计算 task_hash，避免改变既有任务范围；设置时选择进入 Scope Hash。每 Worker 计划只绑定一个明确分片和主/次行业组合，不自动生成其他组合。

SG、registry_identity、受支持的行业、已发现官方 Dataset ID、Local Company、九字段、活跃状态和资源限制均验证。M1 Country Source Router 提供现有国家/地区/行业/用途与准入配置；它的 offline/existing_records 计划不被当成网络授权。

**地理限制：** ACRA 是 SG 全国企业名称分片登记资料，不具备本查询的 bbox/经营地区过滤。sg_west_tile8 是应用规划上下文，不代表登记企业在该地图区域经营。正式策略必须明确接受 `SG_registry_name_shard` 的实际范围；若要求只获取某 bbox 内企业，应拒绝本路线，不能伪装已实现空间过滤。返回企业地点仍未知，不生成坐标。

## 3. 授权及唯一权威

### 当前可执行的隔离模型

继续使用原 synthetic=true StandingAuthorization，绑定 Worker authority_id、精确 task scope、有效期、频率、运行/请求/日请求/费用上限和许可快照。没有签发正式授权。

每 execution_id 派生稳定 `acra_batch_worker_<UUIDv5>` 子标识。原 ACRA VersionAuthorization 是该次执行的**非独立可消费协议视图**，保留原动态版本授权与锁定检查。不是第二份公司额度，也不继承任何任务 5.2.x 剩余额度。

原 ACRA calls / version_calls 仍保存协议状态；委托前缀的 reserve_version_call 必须通过 RequestAuthority。缺少受信 Worker 门禁时拒绝，不能把相同子授权直接交给旧独立执行入口消费。

### 正式策略的签发边界

新增 ProviderAuthorizationProposal，固定为 draft_non_executable / executable=false。包含 one_time/standing、唯一权威、Scope Hash、国家/应用地区/实际来源范围、用途、选择、行业、许可快照、有效期、频率、运行和总/日/单次请求/费用、版本策略。

one_time 必须 maximum_runs=1；standing 可在有效策略内产生多次运行，每次派生一个不另获额度的子执行。此模型**不是正式授权**，不能安装到 Worker；没有审批、签名或 live enable 接口。

正式签发需要未来公司认证管理员、经核实来源权限、公司唯一权威绑定、不可变审批记录、撤销和有界联网验收。M3 开发角色或客户端 JSON 不能完成签发。若后续改变安全模型，先按基线进行影响评估，而非修改旧 ADR。

### 每个请求

1. 原 ACRA 事务检查该操作、版本阶段及子执行上限。
2. 先检查上一响应的持久化协议证据，再由 Worker UsageLedger 原子检查租约/取消/授权/来源、总/日/单次量和费用，预留一条额度并标记 external_pending。
3. 保存 Worker 预留与 ACRA call ID 的一对一引用，然后提交 ACRA 协议审计记录。
4. 登记已提交审计引用后，原 Transport 才能尝试一次请求。
5. 先记录响应安全统计，继续保持 pending；只有元数据快照、initiate 身份、poll 状态或完成的业务导入证据持久化后才结算。
6. 最终本地事务一起保存 Worker 结果、计数检查点和已结算状态。

UsageLedger 是唯一可消费权威；ACRA 日志的局部上限只是更严格的协议断言，不能赋予新额度。五条 canonical reservations + 五条镜像是五次模拟尝试，不能相加成十次。费用 ACRA 估算 USD0，不代表核对真实账单。

日额度沿用 M2 UTC 日界；调度时区仍为 IANA 时区。常设授权总量跨每日子执行累计，不因新子 ID 重置。原独立历史 ACRA 授权保持历史含义，不自动转换或导入 Worker 额度。

## 4. 跨库一致性与对账

没有使用普通三库事务冒充原子提交。Worker 预留、ACRA 协议日志、企业暂存分别提交；网络本身也不能纳入 SQLite 事务。

采用先预留、不可退款、持久化引用、语义检查点和失败关闭：

| 中断位置 | 行为 |
|---|---|
| Worker 已预留，ACRA 尚未提交 | 保留已消费上界；needs_reconciliation；不发请求、不退款、不重建任务 |
| ACRA 已预留但未取得可靠响应 | needs_reconciliation，不自动再次 Initiate/下载 |
| Initiate 返回状态但业务确认结构不合法 | 不能证明副作用；needs_reconciliation |
| 企业库导入与侧库观察可能只完成一部分 | 保留 UEN 幂等与原记录，needs_reconciliation，不重下文件 |
| 最终结果/检查点已提交，Worker 结束前退出 | 租约回收后读同一执行的缓存回执，不再次请求或重复入库 |
| 两次 Poll 仍未就绪 | waiting，保留原 Initiate/子授权；resume 不补充 Poll，也不重新 Initiate |

M3 可只读查看 canonical_reservations、mapped_calls、mirrored_calls、settled_calls、response_bytes、reconciliation_required 和安全 last_error。mapped 不证明 ACRA 日志已提交；mirrored 仅表示已确认写入审计的引用。未结算状态不解释为 0 家企业。

没有强制清除 pending、改 claimed、退款、恢复旧备份或通用 force-retry 接口。正式运行前还需审批过的人工对账流程，比较同一请求引用、ACRA 阶段、UEN/观察与入库结果，保留差异审计。无法证明的请求继续保持不确定。

## 5. 版本与失败

首次 Metadata 计入预算；用原元数据映射生成确定性任务和 Scope Hash。初始版本持久化后、Initiate 前执行 Worker pinned/discover_then_lock 检查；下载前仍由原 ACRA 再查元数据。锁定后漂移在 CSV 前停止，不自动重新绑定。

来源许可配置、规则和路由快照变化使原授权不再匹配；下一安全点拒绝。撤销/过期阻止后续请求，已发出的请求不能假装撤回，回执仍留存，必要时进入对账。

已完整接收但超过行处理上限的样本为 partial；不可靠或不完整的文件拒绝导入，不把截断文件当完整 CSV。known_total_records=null 表示未知总量，不能宣称全国覆盖。

## 6. M3 兼容和存储

- 路径/操作仍为 27/29，三契约名称不变。
- PlanBody/PlanResource.spec 增加可选 acra_selection；RunResource 增加可选 provider_execution。
- 旧请求省略新字段时不把默认 null 加入持久化命令摘要，保留 M3 幂等重放语义。
- 当前增量 Schema：docs/api/lead-http.v1.m2_1.openapi.json；M3 原冻结 Schema 保留不覆盖。
- API 仍不能创建/启用真实 Provider 或安装 Registry、Transport、正式授权；只读状态不需要装配 Provider。
- 新隔离 Worker 库升级至 worker0003，新增两个委托引用表；没有 ACRA/正式库结构迁移。旧 worker0001/0002 原接口保持兼容，不自动升级。

不暴露预算事务、token、私有方法、SQL、数据路径、签发 URL、密钥或来源原始响应。
