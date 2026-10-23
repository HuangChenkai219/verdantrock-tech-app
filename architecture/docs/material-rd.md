# 材料研发模块（Material R&D）

> 状态：**工作区已实现，未提交**。本文件按工作区实际代码描述；`--repo-root` 证据校验未覆盖该模块。

## 职责

管理产品、项目、指标模板、配方、试验、受控文件版本、计划任务、成果与统计。

## 入口与关键符号

| 位置 | 符号 | 作用 |
| --- | --- | --- |
| `src/verdantrock_material/service.py` | `MaterialService` | 研发业务服务（含文件校验/解码） |
| `src/verdantrock_material/repository.py` | `MaterialRepository` | SQLite 仓储 |
| `src/verdantrock_material/models.py` | 数据模型 | 产品/项目/模板/配方/试验/文件/计划/成果 |
| `src/verdantrock_leads/api/material_routes.py` | 路由 | `/v1/material/*` 读写与下载 |
| `desktop/src/material/*` | 前端 | 页面、组件、表单、校验 |
| `desktop/src/pages/material/*` | 页面 | 概览/产品/试验/文件/计划/成果 |

## 数据与边界

- 独立库：开发隔离环境中的 `material.sqlite3`。
- 员工权威来自 `ManagementService`（`employee_directory`）。
- 文件上传/下载经 `MaterialService` 的扩展名、Office/图片校验与大小限制；桥的 `download_material` 只允许白名单 MIME。
- 正式库迁移、复杂预览、删除/回滚、科研判定与成果发布未接线（见 `docs/coverage/`）。

## 已知风险

- 未提交：无法在 `HEAD` 上校验来源行号。
- 文件库与业务库的一致性、跨库事务未定义。
- 部分 UI 为演示数据（`desktop/src/material/demo/*`），不能当作已验证业务闭环。
