# D1.4-A API覆盖变化与未接线边界

日期：2026-10-18。接口权威为当前M1/M3源码及三个v1契约；[D1.3清单](D1_3_API_COVERAGE.md)保留其验收时只读范围。

| 接口 | 当前接线 | 边界 |
|---|---|---|
| POST /v1/reviews/registrations/{candidate_id} | confirm/reject/defer；后端允许的最近动作undo | 既有API；industry/production/factory；固定原生api_review；后端身份/RBAC、If-Match与Idempotency-Key；销售不开放 |
| GET /v1/reviews/registrations/{candidate_id}/capabilities | 新增，表单动作/维度/版本/撤销入口 | 服务端投影现有规则；无权限返回空动作与阻断原因；不承诺confirm证据已合格 |
| GET /v1/reviews/registrations/{candidate_id}/operations/{operation_id} | 新增，不确定结果查询与重载恢复 | 同操作者/候选/国家；仅查原幂等日志，not_found仍锁定，不自动POST |
| GET /v1/reviews/registrations/{candidate_id}/history | 既有，审计表/完整详情/撤销引用 | actor、UTC时间、理由、证据URL、action_id、reverses_action_id；有界批次，total未知保留未知 |
| GET /v1/leads、/{id}、/{id}/evidence | 保留，写入结果后刷新列表/详情/审计 | 来源许可与blocked_fields不变；行业/生产/工厂确认分开，不升级销售资格 |
| D1.3其他GET | 保留只读；原生实调回归 | Worker计划、运行、日志、预算等不增加执行权限 |

现在原生桥共18类固定GET操作与1类登记复核POST。POST成功Envelope.data增加operation_id，兼容现有字段；ETag/修订机制继续原规则。OpenAPI快照：`../docs/api/lead-http.v1.d1_4a.openapi.json`，旧快照保留。

仍Mock/未接线：工作台、采集总览/配置/数据源、CRM五页、研发六页、设置业务等19页；本机外观偏好照常有效。导出、E-teams同步、批量确认、关系写入、企业提升/销售审批、计划创建/启停/执行/审批、地图底图与真实Provider仍未开放。任务/日志保持已接入只读。原全部22页不删减。

被拒绝不是Mock：无身份401、readonly/sales角色403、版本或幂等冲突409、证据/参数422、无可撤销动作409；超时/断连/状态不一致保持待查询，绝不以Toast假成功替代。
