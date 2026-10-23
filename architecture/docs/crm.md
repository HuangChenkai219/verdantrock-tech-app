# 客户管理模块（CRM）

> 状态：**工作区已实现，未提交**。本文件按工作区实际代码描述；`--repo-root` 证据校验未覆盖该模块。

## 职责

管理客户、联系人、跟进记录、商机、统计、CSV 导出，以及与线索的双向关联（需人工/准入规则）。

## 入口与关键符号

| 位置 | 符号 | 作用 |
| --- | --- | --- |
| `src/verdantrock_crm/service.py` | `CrmService` | 客户/跟进/商机/统计/导出/关联服务 |
| `src/verdantrock_crm/repository.py` | `CrmRepository` | SQLite 仓储 |
| `src/verdantrock_crm/models.py` | 数据模型 | 客户/联系人/跟进/商机 |
| `src/verdantrock_leads/api/crm_routes.py` | 路由 | `/v1/crm/*` 读写 |
| `desktop/src/crm/*` | 前端 | 客户页面客户端与组件 |
| `desktop/src/pages/customers/*` | 页面 | 概览/数据库/跟进/商机/分析 |

## 数据与边界

- 独立库：开发隔离环境中的 `crm.sqlite3`；正式库迁移策略未确定。
- 员工权威来自 `ManagementService`（`employee_directory`），不另建身份。
- 线索投影经 `lead_projection` 显式接口，不自动准入；历史候选可能被准入规则阻断。
- CSV 导出受本机应用授权与超时影响，部分证据不完整（见 `docs/coverage/`）。

## 已知风险

- 未提交：无法在 `HEAD` 上校验来源行号；更新架构图时需重新评估。
- 跨模块耦合：依赖 `management` 与 `lead_collection` 的公开服务。
- 线索→CRM 正向准入仍受限制，未宣称生产就绪。
