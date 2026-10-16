# M2.1｜实现报告

日期：2026-10-15。本轮仅真实 ACRA 引擎的隔离接线，不启用真实联网或正式授权。

## 1. 已实现

独立 Worker 可通过受信 Registry 调用现有 ACRA 两阶段版本绑定、Filtered Download、CSV 校验及 UEN 暂存流程。每日到期、授权、唯一预算、协议检查点、统一回执和 M3 状态读取均已接通；没有另建采集器。

当前装配只接受不具备网络能力的 OfflineAcraTransport，原 mode=isolated_only、synthetic=true 及 M3 的真实 Provider 禁用门禁保留。正式授权策略仅是不可执行草案，不存在正式签发或打开真实网络的开关。

## 2. 新文件

| 文件 | 职责 |
|---|---|
| worker/acra_provider.py | 受信 ProviderRegistry、原 ACRA 执行器包装及纯离线 Transport |
| worker/provider_accounting.py | 唯一 Worker 账本与 ACRA 审计引用、语义结算和安全状态 |
| worker/authorization_policy.py | 不可执行正式策略草案，区分一次与常设授权 |
| worker_migrations/versions/worker0003_provider_bridge.py | 新隔离库的委托引用及请求映射，不是新预算表 |
| tests/test_m2_1_provider.py | 实际协议路径、预算、版本、幂等、权限、恢复及 API 验证 |
| scripts/m2_1_offline_demo.py | 独立子进程定时执行、强制中断与恢复验收 |
| docs/api/lead-http.v1.m2_1.openapi.json | 本轮兼容新增字段后的 27 路径 / 29 操作 / 35 Schema |

## 3. 现有文件的最小修改

- worker/contracts.py：可选分片/行业选择及安全事件码；不设置选择时保留旧 task_hash。
- worker/service.py / runtime.py：受信 Registry 注入、原授权/账本守卫及 Provider 调度；默认仍拒绝。
- worker/store.py / management.py：新隔离版本 worker0003 的兼容识别，不自动迁移旧库。
- acra/version_binding.py / batch_executor.py：委托请求必须通过 Worker 门禁；原协议及局部上限继续执行；响应增加安全记账通知。
- api/contracts.py / app.py：仅新增可选字段及旧请求幂等摘要兼容，未新增私有控制接口。

没有修改原 ACRA CSV/SSIC/UEN/人工复核算法、公司主数据、Provider URL、来源许可配置、API Key 或 Accepted ADR。

## 4. 实际复用

`AcraProvider.execute` 调用原 execute_with_versions，后者继续调用 execute_batch / FilteredDownloadClient / ingest_csv / RegisteredCodeService。原来源权利、九字段、主次 SSIC、Local Company、活跃状态、行业关联、UEN 去重与复核队列保留。

Worker 原计划、日历、Scope Hash、StandingAuthorization、claim、租约/心跳、取消、恢复、UsageLedger 和 receipt 保留。ACRA 子视图只能在该 Worker 执行下使用，不独立获得额度。跨库缺口以持久化 pending 和对账阻断处理，不承诺原子提交或外部 exactly-once。

M1 Country Source Router 继续校验配置的地区/行业/用途准入；LeadCollectionService 保留企业资料查询桥。ACRA 全国名称分片不是 sg_west_tile8 内的空间过滤，实际来源范围在规范中单独声明。

## 5. 证据与边界

本轮独立进程运行和完整回归证据见 M2_1_ACCEPTANCE_REPORT.md。所有新业务资料均为隔离模拟，不计入真实候选或销售客户。原任务 5.2.12 真实成果保持历史含义，没有再次联网验证或使用剩余额度。

正式进入每日联网仍需正式身份/授权签发、真实 Transport 准入、有界联网验收及人工对账操作流程，见 M2_1_LIVE_READINESS.md。本轮没有开始 M1.3、M3.1、M4 或桌面开发。
