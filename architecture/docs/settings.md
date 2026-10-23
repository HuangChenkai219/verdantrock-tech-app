# 系统设置与身份权限（Settings & Management）

## 职责

员工账户、角色与权限、配置草稿与发布、通知已读、会话撤销、审计；并作为 CRM/材料研发的员工权威。

## 入口与关键符号

| 位置 | 符号 | 作用 |
| --- | --- | --- |
| `src/verdantrock_leads/api/auth.py` | `Principal`、`DevelopmentIdentity`、`PERMISSIONS`、`authenticate()` | 开发身份与 RBAC |
| `src/verdantrock_leads/management/service.py` | `ManagementService` | 员工、角色、配置、通知、审计 |
| `src/verdantrock_leads/api/management_routes.py` | 路由 | `/v1/me`、`/v1/employees`、`/v1/roles`、`/v1/configurations`、`/v1/authorization-requests`、`/v1/audit` |
| `src/verdantrock_leads/management/oidc.py` | `OidcFlow` | OIDC 离线流程 |
| `src/verdantrock_leads/management/wecom*.py` | `WecomFlow` 等 | 企业微信离线流程 |
| `src/verdantrock_leads/management/publication.py` | `PublicationService` | 发布/审批 |
| `desktop/src/pages/settings/*` | 页面 | 账户、外观、通知、线索设置、登录 |

## 角色与权限（源码）

```
admin:      read, review, sales_review, tasks_read, tasks_write, budget, administration, approval_request
researcher: read, review, tasks_read, approval_request
sales:      read
readonly:   read
```

## 边界与状态

- 生产身份未配置：`production` 模式下 `require()` 返回 503。
- 开发身份仅用于隔离环境；token 只存 SHA-256 哈希，不存明文。
- 配置保存 ≠ 发布；发布/授权/审批为独立流程。
- 企业微信/OIDC 只有离线流程与配置检查，未接入生产。

## 已知风险

- 角色与写开关分散在 `PERMISSIONS`、桥的 `*_writes`、路由 `require()`，需同步。
- 配置发布、审批与 Worker 授权的边界需持续核对。
- 通知/审计为开发模式能力，生产语义未定。
