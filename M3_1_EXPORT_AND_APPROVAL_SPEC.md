# M3.1 合规导出与审批规范

日期：2026-10-16。应用管理记录不构成新的企业或预算权威。

## 1. 导出 API

| 方法/路径 | 语义 |
|---|---|
| POST `/v1/exports` | 根据明确国家/来源和筛选申请；Idempotency-Key 必需，返回 202 和持久化作业 |
| GET `/v1/exports` | 只看本人的作业；分页最大 100 |
| GET `/v1/exports/{id}` | 本人作业状态/时效/安全失败码/统计回执 |
| GET `/v1/exports/{id}/download` | 本人、当前有效角色与来源字段权限复验后下载；记录下载审计 |

请求示例（不是实际结果）：

```json
{
  "mode": "review",
  "query": {"country_code":"SG","provider":"sg_acra","limit":100},
  "expires_in_seconds": 900
}
```

筛选复用 M1 LeadQuery，必须指定国家、`sg_acra` 或 `overture` 来源，offset=0，最多 100 条；M1 的读取截断或超限门禁保留。不接受用户输出路径、文件名、任意字段投影或导出原始 DTO。

作业状态 processing/completed/failed。当前是有界、同步生成的作业回执：**202 不表示成功，必须看 value.status 和 receipt**，没有为不必要的小型导出另建 Worker 引擎。

Review：仅 admin/researcher；Sales：仅 admin/sales。员工角色检查后仍必须通过 M1 当前及存储 RightsGrant、来源硬上限、synthetic 限制和逐企业 Sales 准入；员工有 sales 角色不代表所有企业均可销售导出。未批准企业可以产生合法的 0 行 Sales 文件。

Overture 仍需额外 map_review_csv 权限，Sales 禁止；OSM/Google 内容不能通过改请求 mode/provider 绕过原限制。电话号码、邮箱、地址等未获字段授权的内容不被这个 API 增补。

## 2. 文件、时效与权限变化

- 每次生成使用服务端 UUID 路径，CSV 公式转义复用 M1；客户端无法指定路径。
- 初次投影后保存作业统计和 SHA-256，删除 CSV；不建立长期 CSV 缓存。
- 下载重新调用 M1 导出到临时目录，重新验证当前字段许可、企业状态和 Sales 准入；临时文件随后删除。
- 新投影摘要若与原作业不一致，返回 `409 export_changed`，需申请新导出；权限已撤销返回来源门禁错误。
- 时效 60–3600 秒，默认 900；过期 `410 export_expired`。跨员工访问 404，即使对方是其他管理员也不能读该文件。
- 状态未完成 `409 export_not_ready`。拒绝与失败不持久化原始异常、Provider 响应、密钥或企业内容到操作日志。

Windows 崩溃可能留下不可下载的孤立临时文件；本轮没有实现后台清扫。正式运维需加入受限目录清理及磁盘策略，不应把删除预算或授权标记当作清理方法。

## 3. 审批流程

| 方法/路径 | 作用 |
|---|---|
| POST `/v1/authorization-requests` | admin/researcher 提交拟议 one_time/standing 申请 |
| GET `/v1/authorization-requests` | 管理员查看申请；研究人员仅本人 |
| GET `/v1/authorization-requests/{id}` | 读取当前请求和修订号 |
| POST `/v1/authorization-requests/{id}/decision` | 管理员 approve/reject/revoke；必须原因、If-Match、Idempotency-Key |
| GET `/v1/authorization-requests/{id}/history` | 查看操作人、时间、结果、审批原因及状态历史 |
| GET `/v1/authorizations` | 读取 M2 的实际授权目录和按有效期/撤销标志计算的状态；不是申请列表 |
| GET `/v1/worker/authorizations/{id}` | 原 M3 授权详情接口，保留其 fixture ID 校验 |
| GET `/v1/worker/budget` | 读取唯一 M2 账本的实际消耗 |

申请包含国家、地区、行业、用途、指定 Provider、有效期、总/每日请求、费用上限、最小间隔、来源版本及许可依据。所有日期带时区，非法范围拒绝。管理员不能批准自己的申请。

状态：`pending → approved_non_executable / rejected`；pending 或 approved_non_executable 可 revoke。批准后 `executable=false`、`authorization_id=null`、`effective=false`。

**这些记录不是可消费的 Standing Authorization，不调用 install_authorization、不绑定计划、不向任何旧账本充值。** 撤销是撤回这条非执行审批，不声称已撤销不存在的正式执行授权。真实授权签发/撤销须由未来正式准入流程调用唯一执行权威，并完成在途请求、撤销及对账验收。

## 4. 审计与一致性

审批值和修订不可通过普通 PUT 改写；只允许闭合决策动作。当前范围不变、历史操作保留，原企业人工结论不受影响。日志不含原始外部响应或预算私有事务。

管理库命令、幂等回执及成功审计在同库事务内保存。失败命令回滚后追加安全失败记录。M1 导出读企业库、M2 授权目录读 Worker 公共服务：没有跨库写入预算的事务，也不声称多个 SQLite 事务天然原子。

配置变更不会扩张旧申请或旧执行授权。管理员只有业务权限，没有绕过来源许可或实际费用限制的权限。
