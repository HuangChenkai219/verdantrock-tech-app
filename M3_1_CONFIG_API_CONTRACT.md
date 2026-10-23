# M3.1 配置与设置 API

日期：2026-10-16；所有路径前缀 `/v1`，使用原统一 Envelope、错误码、Bearer 和并发规则。

## 配置操作

| 方法/路径 | 作用 |
|---|---|
| GET `/configuration-schema` | 获取七类值的 JSON Schema，供设置表单使用 |
| GET `/configurations?kind=country&limit=50&offset=0` | 按类型分页，最大 100 |
| POST `/configurations` | 新建，自动 UUID；Idempotency-Key 相同请求返回相同对象 |
| POST `/configurations/batch` | 1–20 项原子新增；一项失败全批不写入 |
| GET `/configurations/{id}` | 获取值、revision、ETag |
| PUT `/configurations/{id}` | 修改/启停；Idempotency-Key 与 If-Match 必需 |
| GET `/configurations/{id}/history` | 审计历史及修订号 |
| GET `/configurations/{id}/activation` | 返回保存状态和生产生效阻碍；当前 effective=false |
| GET `/configurations/operations/{operation_id}` | D1.4-C1新增只读回执：UUID操作key、管理员且仅本人；返回persisted/not_found，拒绝非配置命令，不执行重发 |

请求结构 `{"kind":"country","value":{"code":"SG","name":"Singapore","enabled":true}}`。

响应 data 结构：

```json
{
  "id": "服务器生成 UUID",
  "kind": "configuration:country",
  "owner": "员工 UUID",
  "revision": "0",
  "value": {"code":"SG","name":"Singapore","enabled":true},
  "created_at": "UTC ISO-8601",
  "updated_at": "UTC ISO-8601",
  "effective": false
}
```

上例为结构说明，不是实际业务结果。新建 201；更新 200；重复自然键或版本冲突 409；缺前置条件 428；非法参数 422；非管理员 403。

## 支持的配置值

| kind | 必要内容/规则 |
|---|---|
| country | 两位大写国家 code、name、enabled |
| region | country_code、稳定 key、name、province/state/city/district；可选 parent_id 与合法 WGS84 bbox |
| industry | key、name、P1–P3 对应 priority 1–3、enabled |
| keyword | 国家、industry、language、terms、exclusions；支持 en/ms/zh-CN 等语言结构，不接受任意业务字段 |
| search_rule | 国家、region、industry、明确 providers；不支持无边界组合 |
| provider | 已存在 Provider 标识、国家、可选地区/行业、priority、purposes、enabled；无 URL/代码路径参数 |
| execution_policy | 国家/地区/行业、M2 DailySchedule、daily_runs、requests_per_run、requests_per_day、budget_microusd |

当前可配置来源名仅 `sg_acra / osm / overture / google_places`，不注册新 Provider。启用期望值不会改变其运行准入状态。已有来源条件及未批准状态不变。

稳定自然键不能通过 PUT 改名；名称、关键词、优先级、启停等业务值可改。层级父节点须同国地区，创建后不能改换非空父节点引入循环。实际值通过 Pydantic 严格校验，不接受额外 JSON 参数。

所有记录由应用管理服务持久化；不同名称的自然键与随机 UUID 分开管理，重复 POST 幂等回放不再生成新 ID。并发编辑只允许匹配当前版本的一方成功。

## 保存、规划和执行分别管理

本轮配置为 **saved / not published**。不会改变现有 YAML、Router、已创建 Worker 计划或其 Scope Hash；没有“应用此配置即取得采集权限”的接口。国家新增成功也不意味着该国来源已完成准入。

生产规则发布到 Router/执行快照尚未启用。正式接入时必须检查地区边界、来源能力/许可、实际授权范围、预算和版本；必要时建立新计划，不修改旧 Standing Authorization。

当前实际计划管理继续使用已有 M3 API：

- `/worker/plans` GET/POST、`/worker/plans/{id}` GET/PUT。
- `/worker/plans/{id}/enable|pause|trigger`。
- `/worker/runs/{id}`、`/worker/runs/{id}/cancel|resume`。
- `/worker/history`、`/worker/logs`、`/worker/budget`。

M2 的计划历史、时区、夏令时、重复触发、实际请求/费用及检查点语义不变。API 继续拒绝创建真实 handler=provider 任务。每日次数/费用保存只是拟议策略，不能替代 M2 授权上限；没有第二套扣费账本。

## 个人资料与本地通知

`GET /me`、`PUT /me/profile`：本人资料、语言、system/light/dark 主题、合法 IANA 时区；不能更新角色或国家权限。

`GET /notifications`、`POST /notifications/{id}/read`：仅本人可见/标记已读。后端 `ManagementService.notify(employee_id,event,resource_id)` 只允许四种事件：task_completed、task_failed、authorization_expiring、budget_warning；同员工/事件/对象幂等。记录只含系统事件与 UUID，不包含 Provider 内容。没有邮件、短信、企业微信或持续后台通知消费器。

以上与 `docs/api/lead-http.v1.m3_1.openapi.json` 及 `/configuration-schema` 一起供后续桌面设置页面使用；本轮没有开发客户端。
