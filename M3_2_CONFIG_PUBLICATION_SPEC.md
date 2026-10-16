# M3.2｜受控配置发布契约

日期：2026-10-16。`lead-http.v1` 的兼容性增加；不修改旧配置文件或旧执行快照。

## 1. 应用边界与支持范围

`PublicationService` 组合现有 ManagementService、CountrySourceRouter、WorkerService 和 M2.1 ACRA Provider。当前只允许**隔离 SG ACRA Registry Identity**，精确装配原 `AcraProvider + OfflineAcraTransport`。未准入地图/商业 Provider、任意 URL/模块/函数都不能通过发布启用。

国家、地区等配置仍使用 M3.1 CRUD，保存成功保留 `effective=false`，含义是没有启用正式网络。发布不改写 YAML 或所有未来任务的全局配置；创建新的、有来源依据的执行快照。新地理范围必须已有可信 Router 配置证据，不能把随意输入的 bbox 当作正式区域准入。

## 2. 请求与快照

`PublicationDraft`：

- `configurations`：6–20 个 `{id: UUID, revision: 数字字符串}`，必须包含 country、region、industry、search_rule、provider、execution_policy。可附多语言 keyword，语言不能重复。
- `authorization_request_id`：已批准、未过期的业务申请 UUID。
- `selection`：复用 ACRA `FixedSelection`，Dataset/SSIC/primary-or-secondary 等按原契约验证。
- `limits`：原 M1 `PlanLimits`，不可越过执行策略或批准申请。

校验 country/region/industry/purpose 一致、配置 enabled、版本未漂移、可信区域、Provider 能力/许可、原 M2 Provider scope、预算和频率。当前支持每天一个指定时间点，`every_days` 可保留多日间隔；不支持一天多时段，显式拒绝而非悄悄降级。

关键词被保存在审计快照中；ACRA 仍使用精确 SSIC，不把关键词变成新的服务端查询。Router 的已有数据读取计划与 Worker 的实际执行计划分别记录；首次没有登记候选不等于禁止合法的首次采集。其余许可/能力阻断仍有效。

ACRA 当前请求按国家数据集分片、SSIC 和法人类型筛选，**没有本次 bbox/厂址过滤能力**。region 是计划的关联上下文，不证明某登记企业位于该工业区；发布不会生成地址或坐标，也不会将登记记录冒充区域内工厂。

不可变快照包括配置值及 revision、申请及审批 revision、Router 计划、Worker TaskSpec、原 `task_hash`、源权限版本、配置 hash、snapshot hash、`execution_mode=isolated_acra_protocol` 和 `real_network_enabled=false`。既有 source-version discover/lock 保留。

## 3. 状态与操作

`draft → validated → approved/rejected → publishing → published`。

审批者必须是另一位管理员；申请者不能自批。后续配置编辑使待发布版本冲突，但不能改变已发布计划。发布先持久化本地意图，再通过 M2 公开管理命令创建 **paused** 计划。只有独立 handoff 可在现有权威事务内绑定模拟授权并启用隔离计划。

| API | 权限/作用 |
|---|---|
| POST `/v1/publications` | admin/researcher 创建草稿，201 |
| GET `/v1/publications/{id}` | 所有者/管理员，快照、状态、执行门禁 |
| GET `/{id}/diff` | 当前配置 revision 差异，旧快照不变 |
| GET `/{id}/history` | 本次发布审计 |
| POST `/{id}/validate` | 校验并生成快照 |
| POST `/{id}/decision` | 管理员 approve/reject，需原因与非自批 |
| POST `/{id}/publish` | 创建暂停 Worker 计划 |
| POST `/{id}/handoff` | 仅隔离模拟授权衔接 |
| POST `/{id}/reconcile` | 修复本地意图/权威回执衔接，不重发外部请求 |

写操作要求 `Idempotency-Key`，除创建外要求原样 `If-Match: "revision"`。重放同 key/body/precondition 返回原结果，不允许拿同一 key 改参数。所有接口复用当前员工启用、角色、国家权限和安全错误结构。

## 4. 事务与恢复

管理库与 Worker 库没有分布式原子事务。本地 `publishing` 意图及稳定 `root_operation` 作为 outbox；M2 自己的命令日志、计划和授权事务是执行权威。若 Worker 已提交、管理库未确认，保持 pending/needs_reconciliation；重用同一权威命令回执完成确认，不能新建额度或重发企业请求。

已有外部请求不确定、版本变化、源权利变化、预算不足仍由原 M2.1 协议停止。`reconcile` HTTP 入口只能修复发布/绑定的本地确认，不能解锁未知外部请求。

## 5. 兼容与限制

旧 lead-collection.v1、lead-worker.v1、lead-http.v1 和旧 API 保留；生产仍拒绝身份访问。没有新的预算表、正式库迁移、生产配置发布或真实授权。未来扩展 Provider/新地区编译时，应使用同一发布服务的能力和许可校验，不能从配置 CRUD 绕过准入。

机器契约：[M3.2 OpenAPI](docs/api/lead-http.v1.m3_2.openapi.json)。M3.1 历史 Schema 未覆盖。
