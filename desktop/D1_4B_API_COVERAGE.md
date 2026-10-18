# D1.4-B API与桌面覆盖变化

2026-10-18。复用现有M3业务API，接续B已存在的最小只读历史/回执扩展；没有新增任意HTTP入口。当前API清单仍83项，路径存在不代表全部桌面接线。

| API | Rust/桌面入口 | 当前状态 |
|---|---|---|
| GET /v1/exports/capabilities | export_capabilities → 合规导出Modal | 真实角色、国家、字段许可和禁止列 |
| POST /v1/exports | api_export create → 申请后台导出 | Review真实完成；Sales独立失败回执；202不是自动业务成功 |
| GET /v1/exports | exports → 本人历史Table/分页 | 操作者/时间/范围/状态/条数/失败 |
| GET /v1/exports/{id} | export_detail → 选中作业 | 所有权、状态、有效期、摘要、署名/用途 |
| GET /v1/exports/history | export_history → 本人尝试 | 包括申请/下载的拒绝和失败；仅本批 |
| GET /v1/exports/{id}/history | export_audit → 作业审计 | 真实后台记录；仅本批 |
| GET /v1/exports/operations/{operation_id} | export_operation → 查询操作结果 | 按员工/原key隔离，无回执仍锁定 |
| GET /v1/exports/{id}/download | api_export save内部固定调用 | 用户选位置后复验身份/当前许可/资格/摘要；下载幂等审计，字节不发给React |

`api_export status` 查询同进程原生本地保存回执，不新增HTTP接口。导出创建/下载沿用Idempotency-Key与服务端commands；原复核仍沿用If-Match。创建新作业不杜撰版本参数；下载内容改变409、到期410、权限403、缺身份401、输入422、服务断连/超时均保持真实错误。

公开管理服务只在显式B隔离模式装配；员工/配置/授权/发布/调度写接口未开放。源许可、字段投影、独立销售准入继续由Python权威判断，前端没有第二套资格规则。不直接访问SQLite，不让Mock会话决定API角色。

更新功能：EXPORT-REVIEW/SALES/HISTORY/RECEIPT/DOWNLOAD/SAVE/FILTERS；REVIEW-REJECT/DEFER补独立原生证据；IDENTITY-DEVELOPMENT/SHELL-CONNECTION回归。生产授权仍not_authorized或blocked，EXPORT-CLEANUP仍missing。见 [唯一目录](../docs/coverage/features.json) 和 [验收证据](D1_4B_ACCEPTANCE.md)。

仍未接线：销售审批本身、关系写入/批量确认、补全、任务配置/真实调度、规则/来源设置写入、真实地图和SSO；CRM、材料研发、工作台等原模板页面仍Mock/未接入。原有D1.3三页查询与A复核继续接线，没有把未实现模块标成可用。
