# M3｜统一 HTTP API 验收报告

日期：2026-10-15。依据 Architecture Baseline v1.0、六项 Accepted ADR。

## 1. 结论

**M3 隔离开发技术验收通过。** 已交付可独立启动、实际调用、后端鉴权并复用 M1/M2 的 HTTP API。桌面客户端可开始契约生成及隔离联调；本任务未启动桌面开发。

本结论不等于正式员工身份上线、真实地图来源准入或 Worker 每日联网采集通过。当前 production 无身份提供方时拒绝受保护访问，真实 Provider 仍禁用。没有新增企业、生产能力确认或销售资格。

## 2. 实际实现及复用

- `/v1` 共 27 个路径、29 个操作；OpenAPI 及 34 个对象 Schema 已导出到 docs/api/lead-http.v1.openapi.json。
- 企业列表/详情/来源证据、国家/行业/状态/来源筛选、有界分页和全体有界结果排序。
- 地图对象及关联地点接口，区分字段阻断、位置未知、关系状态和来源署名，不生成坐标或把地图点当法人/工厂。
- M1 复核、否决、暂缓、撤销及审计，服务端注入员工身份，保留证据、权限、版本及事务门禁。
- Worker 计划、启停、触发、运行/历史、取消/恢复、预算和授权只读。通过公开 WorkerService 操作，不暴露内部表、claim、租约或账本原始操作。
- 四角色、国家范围、统一错误/分页、Idempotency-Key、ETag/If-Match、重启后幂等和并发保护。

源码/文件职责见 M3_IMPLEMENTATION_REPORT.md；完整请求与安全规则见 M3_API_CONTRACT.md、M3_SECURITY_REPORT.md。

## 3. 实际进程与 HTTP 验证

最终冻结代码证据：

`data/diagnostics/m3_smoke_8ab6eb45-e5fa-4df0-849c-2b62bdecf695.json`

此前一轮相同隔离闭环证据保留：

`data/diagnostics/m3_smoke_e9d36851-bfcf-4cf4-8395-2fc2e3004138.json`

使用现有 `.venv`，在获准的本机执行通道启动独立 uvicorn 进程，地址 `http://127.0.0.1:18765`。Windows 受限通道曾在 asyncio 的回环 socketpair 初始化阻塞，未把该失败当成 API 业务失败或外部网络恢复；获准通道仅用于本次允许的回环验证。

最终脚本记录 20 项真实回环 HTTP 操作，另有启动健康探针；不是外部企业 HTTP 调用。health/OpenAPI 200，未认证查询 401，线索/详情/证据/地图/审计 200，计划创建 201，触发 202，执行后状态查询 200。每项状态、响应字节和调用耗时见最终 evidence.events。

实际读取七条已有 ACRA 候选的隔离副本，SG 地图资料仍为 0。复核暂缓及撤销仅写入隔离副本。新建模拟计划并由受信本地过程安装 `synthetic=true` 的零请求隔离授权，独立 Worker 进程执行三步任务，最终 completed；HTTP 不提供这种授权的正式签发入口。

两个 API 演示进程均已停止，没有后台服务或调度遗留。

| 指标 | 本次结果 |
|---|---|
| 外部企业 API 请求 | 0 |
| 新下载企业资料 | 0 |
| 新增正式企业/活跃登记候选 | 0 / 0 |
| 新增正式人工复核动作/销售资格 | 0 / 0 |
| 本机隔离独立 API + Worker | 真实进程执行通过 |
| 模拟任务 | completed，3 步，synthetic=true |
| 正式常设授权签发/正式每日采集 | 0 / 未启用 |

## 4. 测试结果

最终命令：

```powershell
.\.venv\Scripts\python.exe scripts/m3_offline_tests.py -q --basetemp=data/test_tmp/m3_release_gate --junitxml=data/diagnostics/m3_release_gate.xml
```

**637 passed，0 failed，0 errors，0 skipped；pytest 输出 245.98 秒。** XML 记录 245.917 秒。包含原有 616 项及 M3 新增 21 项。运行入口阻断外部 HTTP/DNS，允许 Windows asyncio 必需的回环连接，没有删除或覆盖网络限制变量。

新增测试验证了：四角色/过期/未认证/伪造身份、production 拒绝、国家范围、撤权后字段投影、OSM 地图阻断、复核和撤销、不同维度防越权、持久化重放、并发提交、启停 ABA、waiting 恢复/取消、私有 Worker 接口阻断、Provider/路径注入、错误脱敏、正文/查询限制、超过首个服务页的分页和离线 Schema 导出。

开发中确实先复现了缺失 API、跨维度撤销、ABA 和跨国家日志等失败，再修复并回归。早期被网络守卫阻断的 asyncio 环境实验及中间失败不是成功证据；以最终全量 XML 和最终进程证据为准。旧 CLI `--help` 正常启动。

## 5. 正式数据与历史保护

依据 `data/diagnostics/m3_before.json` 和 `data/diagnostics/m3_integrity.json`：正式三库执行前后 SHA256 相同，integrity_check=ok、foreign_key_check=0、Alembic 版本不变。

| 数据 | 前后均为 |
|---|---:|
| 正式 companies | 5 |
| OSM records | 27 |
| Google provider_identifiers | 38 |
| ACRA 活跃登记候选 | 7 |
| review_queue | 46 |
| field_evidence | 33 |
| 正式库版本 | 0007 / osm0001 / acra_batch0002 |

本次以真实当前库为准：42 项历史复核加任务 5.2.12 新增 4 项，合计 46 项；没有回写成旧数量。旧授权、预算、来源观察、人工判断和历史调用均随整库指纹保留，21 项历史核实计划未改动。

执行前采集了 478 个已有受保护文件的指纹。仅四个现有源码发生预期修改：M1 service/registration_review，M2 service/store；检查集内历史配置、架构、授权和验收 JSON/文档没有更改或删除。依赖清单另作本任务必要追加，未覆盖工作区原有无关修改。没有修改凭据、远程推送或发布。

新增 worker0002 迁移仅用于**新建隔离库**的命令日志；正式三库及旧 Worker 演示库未迁移。旧 worker0001 保持原 M2 兼容，M3 管理命令在旧版本上拒绝，不偷偷升级。

## 6. 尚未完成的实际业务验证

1. 正式公司身份服务、SSO/账号撤销、部门及客户分配未实施；生产业务访问继续关闭。
2. SG OSM 来源准入和合法地图内容显示仍待解决；当前没有真实跨来源关联或可靠工厂坐标验收。地图 HTTP Schema 已实现，受限字段正确阻断。
3. M2 真实 Provider 执行回调尚未接线，未签发正式常设授权，未开启每日联网任务。
4. 真实销售客户准入、企业存在/工厂/联系方式等独立人工核实没有因本次 API 被自动通过。
5. Windows 本机进程已实测；macOS 客户端、跨机器共享部署、正式 TLS/身份集成尚未验证。

## 7. 桌面及 M4 准备

客户端可使用 OpenAPI、稳定对象 ID、版本/状态、后端角色权限和命令前提完成隔离联调。M4 前优先处理正式身份接入、真实 Worker Provider/授权闭环和地图使用权/真实数据验证；服务器位置、操作系统和厂商继续 Undecided。

本任务到此停止，没有自动启动 M4、D1、正式调度、迁移或部署。
