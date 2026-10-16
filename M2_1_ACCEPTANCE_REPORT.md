# M2.1｜真实 Provider 与 Worker 安全集成验收

日期：2026-10-15。Architecture Baseline v1.0 / 六项 Accepted ADR 未改动。

## 1. 结论

**M2.1 隔离接线与端到端验收通过。** Worker 已实际调用原 ACRA 引擎，不是另建模拟采集器；HTTP 使用明确的离线预置响应。唯一可消费预算仍在 Worker UsageLedger，ACRA 原日志保留协议审计与子执行约束。

**真实联网及 M2 最终生产业务验收尚未完成。** 本轮实际外部 HTTP=0、正式授权签发=0、正式每日联网任务=0；真实 Provider 默认不可执行。不能把以下模拟结果算作真实企业、工厂或销售客户。

## 2. 实际接线

Worker 到期 → 原 claim/授权/租约 → 受信 ProviderRegistry → 原 execute_with_versions → 原 execute_batch / FilteredDownloadClient → 原 CSV/SSIC/UEN/RightsGrant 暂存及复核 → 语义检查点与 ExecutionReceipt。

可信绑定只支持 sg_acra、明确单分片/单主次行业和隔离 Transport，不接受用户 URL、模块、函数或真实 requests.Session。未装配 Registry、未知 Provider 或 M3 JSON 都不能解除禁用。

来源/规则许可快照、Root Scope Hash、有效期、频率、日/单次/总请求和费用在原账本中校验。子授权是执行视图，不独立授予额度；没有复用任务 5.2.12 或其他历史剩余额度。

## 3. 独立进程实际运行证据

最终代码证据：

`data/diagnostics/m2_1_demo_10e6b0e4-1342-405b-bfc1-c5a1280c97c9.json`

命令：

```powershell
.\.venv\Scripts\python.exe scripts/m2_1_offline_demo.py
```

这是本地验收脚本，复用现有测试库初始化与预置响应，**不是正式 Worker 启动入口或真实授权签发工具**。

| 场景 | 实际结果 |
|---|---|
| 独立子进程到达持久化每日时间 | 自动领取并执行，completed |
| 正常执行 ID | 3a3d6488-b12a-5009-8ec7-5c5aa97b8fb5 |
| 隔离授权 ID | m2_fixture_095cc626-129a-41fa-bb82-774ff30807cf |
| 正常协议数据处理 | 1 条模拟 CSV 登记记录；复用真实暂存/复核代码 |
| 正常预算/审计 | 5 条 canonical reservations、5 条 ACRA 审计，5 条已结算映射 |
| 正常安全响应统计 | 4749 字节模拟协议/文件响应，不是真实网络流量 |
| 强制终止场景 | 元数据完成、下一个请求已预留时终止进程，保留 2 条请求预留和审计 |
| 新进程恢复 | needs_reconciliation，恢复 Transport 调用 0 次，不重新 Initiate |
| 演示子进程 | 均已停止，无正式调度或常驻进程遗留 |
| 正式库变化 | 无 |

先前一轮证据 `m2_1_demo_f2bf98fc-0897-4922-98e8-26ee61a72f9b.json` 保留，最终以以上 10e6... 证据为准。

请求预留是已消费的保守上界，不能据此声称发生了同数量真实 HTTP；本轮所有 Transport 都是 synthetic，真实外部请求为 0。

## 4. 行为与数据一致性验证

| 验收行为 | 结果及证据范围 |
|---|---|
| 每日计划进入 Provider 路径 | 独立进程实际通过 |
| 唯一权威预算 | 正常五对一一映射；多每日子授权共享总量，达到 6 条后新执行拒绝，未重置额度 |
| 正常企业处理 | 原引擎完成模拟 UEN、行业、法人、状态、字段权利、暂存、观察及复核 |
| 初始 pinned 版本 | 在 Initiate 前阻断不符版本，仅消费一次模拟 Metadata |
| 下载前版本漂移 | CSV 前停止，无新增候选 |
| 已完成检查点恢复 | 中断后读同一回执/检查点，保持五次模拟尝试，无第二次下载或重复主体 |
| 不确定请求 | 实际进程终止与异常模拟都进入 needs_reconciliation，不发送第二次尝试 |
| 跨库提交缺口 | Worker 已预留而 ACRA 未提交时保留额度，模拟 Transport 0 次；不声称跨库原子性 |
| Initiate 确认不合法 | 不把 HTTP 201 当成功或普通可重试失败，进入对账 |
| 企业库/侧库处理异常 | 保留不确定性并进入对账，错误不包含原始业务文本 |
| Waiting/Poll | 两次 Poll 未就绪保留原身份，resume 不重新 Initiate 或增加 Poll |
| 重复导入 | 同一模拟 CSV 本地重复导入新增候选 0；次日相同版本只观察元数据、skip_unchanged，主体仍 1 |
| Partial | 完整模拟 CSV 含 21 行，处理 20 行，partial；重复 UEN 仍只有 1 个主体，known_total_records=null |
| 授权过期/撤销/许可变化 | 阻止首次或后续请求，不清理已有额度/记录 |
| M3 状态与日志 | 既有接口读取计划、回执、预算和安全日志；新增可选 provider_execution 对账投影，无 token/路径泄漏 |

以上业务样本均为隔离模拟，不能证明真实跨分片重复、当前官方版本、现实生产设施或销售资格。原任务 5.2.12 的真实数据保持历史证据，未重新采集。

## 5. 自动化与兼容性

最终命令：

```powershell
.\.venv\Scripts\python.exe scripts/m3_offline_tests.py -q --basetemp=data/test_tmp/m2_1_release_gate --junitxml=data/diagnostics/m2_1_release_gate.xml
```

**660 passed，0 failed，0 errors，0 skipped；pytest 输出 369.60 秒。** 包含原有 637 项和本轮新增 23 项。外部 DNS/HTTP 被测试入口阻断；获准回环只用于现有 M3 进程内 API 测试，没有删除网络限制环境变量。

采用 test-driven-development，先复现缺失接线、pinned 检查过迟和新增字段改变旧幂等摘要等失败后修复；最终按 verification-before-completion 核对完整结果。测试数量不是企业数据接入成功的替代证据。

三项契约名称不变；M3 路径/操作仍为 27/29。增加两个可选字段，不开放 Provider 私有控制。旧 HTTP 命令省略新字段时保留原摘要。新 Schema `docs/api/lead-http.v1.m2_1.openapi.json` 有 35 个组件，原 M3 冻结 Schema 及报告不覆盖。

## 6. 数据与历史保护

`data/diagnostics/m2_1_before.json` 与 `m2_1_integrity.json` 的三库 SHA256 相同；integrity_check=ok、foreign_key_check=0，原迁移 revision 不变。

| 正式历史对象 | 前后数量 |
|---|---:|
| companies | 5 |
| OSM 要素 | 27 |
| Google Place ID | 38 |
| ACRA 候选 | 7 |
| review_queue | 46 |
| field_evidence | 33 |
| 业务/OSM/ACRA 任务库版本 | 0007 / osm0001 / acra_batch0002 |

502 个已有文件进入保护核对。只有九个预期源码文件修改，见实施报告；核对集内架构、旧授权、验收材料、预算及来源观察证据未删除或修改。21 项历史核实计划保留。

仅**新隔离 Worker 库**使用 worker0003 追加两个引用表；没有迁移正式三库、旧 Worker 演示库或恢复旧备份。无正式数据库写入，因此没有借备份恢复重获额度的操作。

## 7. 达到 M2 最终业务验收前的缺口

1. 正式公司身份、管理员签发与审批审计尚未实施；正式策略仍是不可执行草案。
2. 真实 Transport 的受信准入/装配未启用；不能仅改 isolated_only、synthetic 或 enabled。
3. 仍需新的有限真实 HTTP 授权，验证实际版本、速率、断线与真实企业处理，而非以本轮模拟替代。
4. 需要明确的人工对账/最小恢复操作流程；当前只读展示和保守阻断，不提供强行重试。
5. 实际唯一权威运行环境、迁移/备份及正式调度启用需独立批准；物理部署继续 Undecided。

详细准入条件见 M2_1_LIVE_READINESS.md。本轮已完成获准代码、隔离端到端和准备工作，到此停止；不进入 M1.3、M3.1、M4 或桌面开发。
