# M3｜lead-http.v1 HTTP 契约

日期：2026-10-15。遵循 Architecture Baseline v1.0、六项 Accepted ADR。

本契约包装 `lead-collection.v1` 和 `lead-worker.v1`。没有升级软件版本、架构基线、正式业务数据库或已有 Provider 协议。

## 1. 连接、版本与身份

- 默认地址 `http://127.0.0.1:8765`；配置文件可选择 localhost/IPv6 回环及端口。本阶段不对外网监听。
- `GET /v1/health` 提供 API、M1、M2 契约版本、运行模式及 `real_network_enabled=false`。
- `GET /openapi.json` 是机器可读契约；`GET /docs` 是无需外部 CDN 的本地入口。
- 已导出 `docs/api/lead-http.v1.openapi.json`：27 个路径、29 个业务操作、34 个 Schema。对象 Schema 位于 `components.schemas`。
- 受保护业务使用 `Authorization: Bearer <opaque-development-session>`。身份及角色只能由服务器身份配置决定。`X-Role`、自报员工、转发 Header 都不构成身份。
- 当前只有隔离开发身份，8 小时示例会话，服务端保存摘要。**production 默认模式没有公司身份提供方，受保护访问返回 503 `production_identity_unconfigured`。**

## 2. 公共封装

```json
{"api_version":"lead-http.v1","data":{"items":[],"limit":50,"offset":0,"total":0,"next_offset":null,"partial":false},"request_id":"server-generated-uuid"}
```

```json
{"api_version":"lead-http.v1","error":{"code":"revision_conflict","fields":[]},"request_id":"server-generated-uuid"}
```

不回显原始异常、请求正文、未知输入字段名或校验 `input/context`。响应使用 no-store、nosniff、no-referrer；不设 CORS 通配符。

列表 `limit=1..100`，`offset=0..10000`。total 为 null 表示有界读取无法证明总量，不能解释为 0。分页是实时投影，不承诺跨多次请求的一致数据库快照。M1 现有每来源最多读取 1000 条；Worker API 最多遍历 1000 条公开服务结果，到界标 partial/未知总量，不宣称全覆盖。日志使用 after_id / next_after_id 游标，过滤国家范围后仍可安全前进。

## 3. 线索、证据和地图

| 方法与路径 | 作用 |
|---|---|
| GET /v1/session | 当前员工、角色和国家范围 |
| GET /v1/leads | ACRA 候选列表；country_code、region、industry、review_status、provider=sg_acra、text；sort_by=id/company_name、sort_order=asc/desc |
| GET /v1/leads/{id} | 稳定 Lead ID 详情，返回 ETag |
| GET /v1/leads/{id}/evidence | 经同一字段投影的证据、许可、来源版本及确认状态 |
| GET /v1/map/places | 当前员工国家范围内地图对象的系统引用和地图输出权限 |
| GET /v1/leads/{id}/places | 已持久化的企业与地点关系及获准地点投影 |
| GET /v1/leads/{id}/suggestions | M1 建议入口；有尚未获 HTTP 使用权的 OSM 衍生建议时返回 rights_denied |

LeadResource：id、revision、entity_id、candidate_id、company_id、kind、provider、source_record_id、source_version、country_code、fields、industries、confirmations、来源及字段权限。entity_id 是登记身份的稳定引用，不是“已核实法人”结论；company_id 可以为 null。

**字段使用边界：**

- ACRA 候选通过 M1 原始 RightsGrant 和当前许可上限。当前可读公司名称，来源标识及系统规则/复核信息可追溯。原始 registration 字典不因公司名称许可被整体放行，返回 null；不提供原始 DTO、登记地址、联系方式。
- industries 是已有内部规则关联，不是已独立核实生产行业。production/factory/sales 等确认维度保持独立。
- OSM 当前硬上限为 `odbl` 隔离复核，未批准 HTTP/map display。API 仅给系统生成的对象引用、关系状态、固定许可/署名说明；名称、原始 ID、行业标签、版本、坐标、地址等阻断。地图端点存在不代表 OSM 已准入。
- Google 不进入这些查询，不提供 Google 地点内容、联系方式或任意 Place Details 通道。

MapPlace 增加 address、address_type、coordinate_accuracy、relationship_id/status。address_type 为 registered_address / operating_place / production_facility / unknown，默认 unknown。geometry 用 GeoJSON Point `[longitude,latitude]` 或 null；当前没有获准显示的可靠点位，所以返回 null。不得把注册主体、经营地点、疑似设施、已确认设施或销售客户互换。

## 4. 人工复核

| 方法与路径 | 作用 |
|---|---|
| GET /v1/reviews | 有界登记候选及关系复核投影，显示各确认维度 |
| GET /v1/reviews/registrations/{candidate_id}/history | 原 ACRA 审计的安全分页投影 |
| GET /v1/relationships | 已有关系、复核状态和审计 |
| GET /v1/relationships/{relationship_id} | 关系详情和 ETag |
| GET /v1/relationships/{relationship_id}/history | 关系审计分页 |
| POST /v1/reviews/registrations/{candidate_id} | action=confirm/reject/defer/undo，dimension=industry/production/factory/sales |
| POST /v1/reviews/relationships/{relationship_id} | action=confirm/reject/defer/undo；确认仍需 M1 独立证据 |

复核请求提供 reason 和必要独立证据，不接受 actor、operation_id、expected_revision 等客户端正文替代身份/请求头。actor 来自服务器员工身份。

所有复核命令必须携带 `Idempotency-Key` 和带双引号的 `If-Match`。重发必须保留原键、原正文和原修订前提。原 M1 事务、来源版本、证据、RightsGrant、RelationshipPermission、审计和撤销门禁继续执行。

撤销必须明确原动作实际维度，不能用 industry 请求撤销 sales 决定。研究人员不能操作 sales 维度。确认行业不确认存在、生产、工厂、联系方式或销售资格。

```http
POST /v1/reviews/registrations/<candidate-id>
Authorization: Bearer <development-session>
Idempotency-Key: <new-command-uuid>
If-Match: "0"
Content-Type: application/json

{"action":"defer","dimension":"industry","reason":"等待独立业务证据"}
```

## 5. Worker 管理

| 方法与路径 | 作用 |
|---|---|
| GET/POST /v1/worker/plans | 查询/创建计划；新计划默认 disabled |
| GET/PUT /v1/worker/plans/{plan_id} | 详情/修改定义 |
| POST /v1/worker/plans/{plan_id}/enable | 启用隔离计划，真实 Provider 不可启用 |
| POST /v1/worker/plans/{plan_id}/pause | 暂停新领取；运行中的停止按 M2 安全点处理 |
| POST /v1/worker/plans/{plan_id}/trigger | 幂等排队，HTTP 202 仅表示 queued |
| GET /v1/worker/runs/{execution_id} | 当前状态、内容受限检查点及执行回执 |
| POST /v1/worker/runs/{execution_id}/cancel | 请求取消，不承诺运行中已经停止 |
| POST /v1/worker/runs/{execution_id}/resume | 仅恢复允许的 waiting；保留原 ID、期限和账本 |
| GET /v1/worker/history | 可按 plan_id 分页查看运行历史 |
| GET /v1/worker/logs | execution_id、after_id、limit；白名单事件，不返回原日志正文 |
| GET /v1/worker/budget | 管理员查看原唯一权威账本的保守请求/费用预留 |
| GET /v1/worker/authorizations/{id} | 管理员只读隔离授权；不提供正式签发、绑定或重置接口 |

PlanBody 沿用 scope/provider/handler/schedule/limits/timeout/fixture_steps。HTTP 不接受本地数据库路径；local_query 输入路径由受信服务器配置注入。provider handler 一律拒绝，只能创建 fixture 或 sg_acra 的隔离处理计划。未接线的真实 Provider 不能通过 JSON、管理员角色或新请求键启用。

创建要求 Idempotency-Key；其他命令还要求 If-Match。计划 revision 是不透明 HTTP 修订摘要，definition_revision 是 M2 内部整数定义修订，不能混用。启停变更也推进定义修订，避免 ABA。HTTP 使用新 WorkerService.management_command，在同一个原子事务中校验、调用原服务并保存重放回执。

新隔离 Worker 库 revision=worker0002。旧 worker0001 仍可用原 M2 接口读写；M3 管理命令返回 schema_version，**不会自动升级旧库**。本任务没有迁移正式库或旧隔离演示库。

外部状态：queued/running/completed/partial/blocked/waiting/needs_reconciliation/failed/cancelled/skip_unchanged。needs_reconciliation 详细状态以 run.status 为准，原 lead-collection.v1 回执可能投影为 blocked。恢复后 receipt 可仍是上一次 waiting 回执，不能当成新的完成结果。

不暴露 claim、lease_owner/token/until、fencing token、原始 spec_json、SQL、UsageLedger、强制重试、来源批准或真实授权签发。

## 6. 权限与错误

| 角色 | 读线索/地图/复核记录 | 修改复核 | 读任务 | 管理任务 | 预算/授权 |
|---|---|---|---|---|---|
| admin | 是 | 包括 sales，但保留原业务门禁 | 是 | 是 | 是，只读 |
| researcher | 是 | 行业/生产/工厂及关系 | 是 | 否 | 否 |
| sales | 是 | 否 | 否 | 否 | 否 |
| readonly | 是 | 否 | 否 | 否 | 否 |

所有资源还受服务器 country scope 限制，不存在通过自报角色扩大范围的接口。部门/客户分配仍是未来可扩展的资源范围，当前未实现完整 CRM 分配。

| HTTP | 典型稳定错误码 |
|---|---|
| 401 | unauthenticated |
| 403 | forbidden、scope_forbidden、development_loopback_only、rights_denied、real_network_disabled、authorization_missing/expired/revoked/scope、source_rights、request_budget/cost_budget |
| 404 | not_found |
| 409 | revision_conflict、operation_conflict、source_version_changed、scope_changed、unsafe_resume、no_reversible_action |
| 413 | request_too_large（正文最多 64KiB） |
| 422 | invalid_input、独立证据等原业务校验失败 |
| 428 | precondition_required |
| 500 | internal_error |
| 503 | production_identity_unconfigured、schema_version、database_unavailable |

输入拒绝未知正文/查询字段、重复查询参数、非 JSON 写入、超限分页和无效 UUID。错误 fields 只从服务端白名单产生。没有自动 HTTP 重试或来源切换。

## 7. 兼容性

客户端启动先检查 health.api_version，再使用导出的 OpenAPI Schema 生成 TypeScript 类型。新增可选字段在 v1 内兼容；破坏字段含义、权限或命令语义需新版本及架构影响评估。客户端遇到未知状态/错误应显示安全提示，不推断采集成功。

本任务没有新增导出 HTTP 通道，原 M1 review/sales 导出及独立准入门禁保持不变；不得在客户端把查询 JSON 保存成绕过导出权利的销售名录。
