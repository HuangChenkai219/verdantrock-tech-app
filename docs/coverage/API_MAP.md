# 当前公开 API 到功能映射

基于当前 create_app().openapi()，没有发送请求或启动服务。路由已注册不表示 D1.3 隔离启动器已配置对应服务；管理/导出目前 management_unconfigured。

| 操作 | 功能 ID |
| --- | --- |
| GET /v1/health | SHELL-CONNECTION |
| GET /v1/session | IDENTITY-DEVELOPMENT, SHELL-CONNECTION |
| GET /v1/leads | LEAD-LIST, LEAD-ADVANCED-FILTER |
| GET /v1/leads/{id} | LEAD-DETAIL |
| GET /v1/leads/{id}/evidence | LEAD-EVIDENCE |
| GET /v1/map/places | MAP-QUERY |
| GET /v1/leads/{id}/places | LEAD-PLACE-READ |
| GET /v1/reviews | LEAD-GLOBAL-REVIEWS |
| GET /v1/reviews/registrations/{id}/history | LEAD-REVIEW-READ |
| GET /v1/relationships | LEAD-RELATION-READ |
| GET /v1/relationships/{id} | RELATION-DETAIL |
| GET /v1/relationships/{id}/history | RELATION-DETAIL |
| GET /v1/leads/{id}/suggestions | LEAD-RELATION-READ |
| GET /v1/reviews/registrations/{id}/capabilities | REVIEW-CONFIRM, REVIEW-REJECT, REVIEW-DEFER, REVIEW-UNDO |
| GET /v1/reviews/registrations/{id}/operations/{operation_id} | REVIEW-RECEIPT |
| POST /v1/reviews/registrations/{id} | REVIEW-CONFIRM, REVIEW-REJECT, REVIEW-DEFER, REVIEW-UNDO, REVIEW-RECEIPT |
| POST /v1/reviews/relationships/{id} | RELATION-REVIEW |
| GET /v1/worker/plans | WORKER-PLANS |
| POST /v1/worker/plans | WORKER-CREATE |
| GET /v1/worker/plans/{id} | WORKER-PLANS |
| PUT /v1/worker/plans/{id} | WORKER-UPDATE |
| POST /v1/worker/plans/{id}/enable | WORKER-ENABLE |
| POST /v1/worker/plans/{id}/pause | WORKER-PAUSE |
| POST /v1/worker/plans/{id}/trigger | WORKER-TRIGGER |
| GET /v1/worker/runs/{id} | WORKER-HISTORY, WORKER-CHECKPOINT |
| POST /v1/worker/runs/{id}/cancel | WORKER-CANCEL |
| POST /v1/worker/runs/{id}/resume | WORKER-RESUME |
| GET /v1/worker/history | WORKER-HISTORY |
| GET /v1/worker/logs | WORKER-LOGS |
| GET /v1/worker/budget | WORKER-BUDGET |
| GET /v1/worker/authorizations/{id} | WORKER-AUTHORITY |
| POST /v1/auth/login | IDENTITY-LOGIN |
| POST /v1/auth/callback | IDENTITY-LOGIN |
| POST /v1/auth/logout | IDENTITY-SESSIONS |
| POST /v1/me/sessions/revoke | IDENTITY-SESSIONS |
| GET /v1/me | IDENTITY-PROFILE |
| PUT /v1/me/profile | IDENTITY-PROFILE |
| GET /v1/employees | IDENTITY-EMPLOYEES |
| POST /v1/employees | IDENTITY-EMPLOYEES |
| GET /v1/employees/{id} | IDENTITY-EMPLOYEES |
| PUT /v1/employees/{id} | IDENTITY-EMPLOYEES |
| GET /v1/roles | IDENTITY-EMPLOYEES |
| POST /v1/employees/{id}/sessions/revoke | IDENTITY-SESSIONS |
| GET /v1/employees/{id}/history | IDENTITY-AUDIT |
| GET /v1/configuration-schema | CONFIG-COUNTRY, CONFIG-REGION, CONFIG-INDUSTRY, CONFIG-KEYWORD, CONFIG-SEARCH_RULE, CONFIG-PROVIDER, CONFIG-EXECUTION_POLICY |
| POST /v1/configurations | CONFIG-COUNTRY, CONFIG-REGION, CONFIG-INDUSTRY, CONFIG-KEYWORD, CONFIG-SEARCH_RULE, CONFIG-PROVIDER, CONFIG-EXECUTION_POLICY |
| GET /v1/configurations | CONFIG-COUNTRY, CONFIG-REGION, CONFIG-INDUSTRY, CONFIG-KEYWORD, CONFIG-SEARCH_RULE, CONFIG-PROVIDER, CONFIG-EXECUTION_POLICY |
| POST /v1/configurations/batch | CONFIG-BATCH |
| GET /v1/configurations/{id} | CONFIG-COUNTRY, CONFIG-REGION, CONFIG-INDUSTRY, CONFIG-KEYWORD, CONFIG-SEARCH_RULE, CONFIG-PROVIDER, CONFIG-EXECUTION_POLICY |
| PUT /v1/configurations/{id} | CONFIG-COUNTRY, CONFIG-REGION, CONFIG-INDUSTRY, CONFIG-KEYWORD, CONFIG-SEARCH_RULE, CONFIG-PROVIDER, CONFIG-EXECUTION_POLICY |
| GET /v1/configurations/{id}/history | CONFIG-REVISION |
| GET /v1/configurations/{id}/activation | CONFIG-REVISION |
| POST /v1/authorization-requests | AUTH-REQUEST |
| GET /v1/authorization-requests | AUTH-REQUEST |
| GET /v1/authorization-requests/{id} | AUTH-REQUEST |
| POST /v1/authorization-requests/{id}/decision | AUTH-DECIDE |
| GET /v1/authorization-requests/{id}/history | AUTH-DECIDE |
| GET /v1/authorizations | WORKER-AUTHORITY |
| POST /v1/exports | EXPORT-REVIEW, EXPORT-SALES, EXPORT-FILTERS |
| GET /v1/exports | EXPORT-HISTORY |
| GET /v1/exports/capabilities | EXPORT-REVIEW |
| GET /v1/exports/history | EXPORT-HISTORY |
| GET /v1/exports/operations/{operation_id} | EXPORT-RECEIPT |
| GET /v1/exports/{id} | EXPORT-HISTORY |
| GET /v1/exports/{id}/history | EXPORT-HISTORY |
| GET /v1/exports/{id}/download | EXPORT-DOWNLOAD |
| GET /v1/notifications | NOTIFY-INBOX |
| POST /v1/notifications/{id}/read | NOTIFY-INBOX |
| GET /v1/audit | AUDIT-GLOBAL |
| POST /v1/publications | AUTH-DRAFT |
| GET /v1/publications/{id} | AUTH-DRAFT |
| GET /v1/publications/{id}/diff | AUTH-DRAFT |
| GET /v1/publications/{id}/history | AUTH-DRAFT |
| POST /v1/publications/{id}/validate | AUTH-VALIDATE |
| POST /v1/publications/{id}/decision | AUTH-DECISION |
| POST /v1/publications/{id}/publish | AUTH-PUBLISH |
| POST /v1/publications/{id}/reconcile | AUTH-PUBLISH |
| POST /v1/publications/{id}/handoff | AUTH-PUBLISH |
| POST /v1/auth/oidc/start | IDENTITY-OIDC |
| POST /v1/auth/oidc/callback | IDENTITY-OIDC |
| POST /v1/auth/wecom/start | IDENTITY-WECOM |
| POST /v1/auth/wecom/callback | IDENTITY-WECOM |
| GET /v1/auth/wecom/callback | IDENTITY-WECOM |
