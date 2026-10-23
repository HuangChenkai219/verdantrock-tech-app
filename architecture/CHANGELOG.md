# 架构变更记录（CHANGELOG）

格式：日期 ｜ 提交 ｜ 变更摘要 ｜ 受影响文件。

## 2026-10-21 · 初始基线（36d566a）

**类型**：初始建立架构文档系统

**变更**：
- 新增 `architecture/` 目录与长期维护结构（README、Codex 参考、清单、CHANGELOG、校验报告、history、docs）。
- 新增 5 张 Archify 架构图（JSON 规格 + 独立 HTML）：
  - `01-system-overview`（architecture）
  - `02-runtime-architecture`（architecture）
  - `03-module-architecture`（architecture）
  - `04-data-flow`（dataflow）
  - `05-integrations`（architecture）
- 识别并记录：Tauri 2 + React + Rust 桥 + FastAPI + Worker + SQLite 分层；Overture/OSM/Google/ACRA 为已接入来源；WeCom/OIDC 为规划；E-teams 仅预览。
- 记录工作区 dirty 状态：`src/verdantrock_crm/`、`src/verdantrock_material/` 及多条 D1.4/D2/D3 路由未提交；CRM/材料图不附“已提交”来源行号。

**受影响**：全部新建文件。无代码、依赖、Git 配置改动。

---

## 更新模板

```markdown
## YYYY-MM-DD · <主题>（<短提交>）

**类型**：新增模块 / 修改接口 / 数据流变化 / 边界变化 / 修复描述

**变更**：
- 变更点 1（引用真实文件/符号）
- 变更点 2

**受影响**：
- 图：`specs/xx.json` → `diagrams/xx.html`（已重新 finalize）
- 文档：`ARCHITECTURE_FOR_CODEX.md` / `docs/xx.md` / `architecture-inventory.md`
- 未变化：明确列出保留原样的文件
```
