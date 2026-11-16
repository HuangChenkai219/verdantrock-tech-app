# 绿磐科技软件 · 架构文档系统

本目录是「绿磐科技内部管理软件」（`verdantrock-tech-app`）的架构可视化与长期维护基线。所有内容由 Archify 生成并校验，供开发、评审与 Codex 后续开发时参考。

## 快速开始

直接双击或用浏览器打开 `diagrams/` 下的 HTML 文件即可离线查看（无需服务器、无需联网）：

| 视图 | 文件 | 说明 |
| --- | --- | --- |
| 软件总体架构 | [diagrams/01-system-overview.html](diagrams/01-system-overview.html) | 桌面/前端/通信/后端/业务/存储/外部/信任边界 |
| 前后端运行架构 | [diagrams/02-runtime-architecture.html](diagrams/02-runtime-architecture.html) | 启动顺序、IPC→HTTP、隔离存储 |
| 核心业务模块架构 | [diagrams/03-module-architecture.html](diagrams/03-module-architecture.html) | 线索采集 / 客户 / 材料 / 工作台 / 设置 |
| 数据流架构 | [diagrams/04-data-flow.html](diagrams/04-data-flow.html) | 来源→采集→分类评分→去重存储→输出 |
| 模块依赖与外部集成 | [diagrams/05-integrations.html](diagrams/05-integrations.html) | 内部接口、数据库依赖、外部服务与规划项 |

图中节点可悬停/点击查看说明、代码来源与关联关系；右上角可切换主题与 Live/Still 动效。

## 目录结构

```
architecture/
├── README.md                    # 本文件：查看、使用与更新说明
├── ARCHITECTURE_FOR_CODEX.md    # Codex 开发时的架构参考（关键）
├── architecture-inventory.md    # 组件/文件/状态清单
├── CHANGELOG.md                 # 架构变更记录
├── validation-report.md         # 本次生成与验证报告
├── diagrams/                    # 可直接打开的独立 HTML（每图一个文件）
├── specs/                       # 可再次修改的 Archify JSON 规格（每图一个）
├── docs/                        # 分模块技术说明
└── history/                     # 重要架构快照
```

- **每张架构图 = 一个 HTML + 一个 JSON 规格**，二者文件名一一对应。
- `diagrams/` 同时保留 Archify 的 `*.delivery.json`、`*.browser-check.json`、`*.finalize*.json` 校验回执，用于追溯“这张图确实由该 JSON 生成并通过浏览器校验”。
- 不要把 `node_modules`、构建产物、`.venv` 等纳入本目录。

## 让 Codex 使用这些文档

1. 先读 [ARCHITECTURE_FOR_CODEX.md](ARCHITECTURE_FOR_CODEX.md)，它给出整体架构、模块边界、通信方式、关键目录映射、约束与风险。
2. 需要定位实现时，按其中「代码定位表」里的真实文件路径与符号跳转。
3. 修改代码前，按其中「变更影响检查清单」核对受影响的模块、接口、数据流与安全边界。
4. 需要视觉核对时，打开对应 `diagrams/*.html`，并对照 `specs/*.json` 中节点的 `sources`。

> 约定：**代码是当前实现状态的最终依据**；本目录是对代码的可追溯描述。若图与代码不一致，以代码为准，并更新架构文件（而不是反过来改代码去迁就图）。

## 以后如何更新

1. **先读现有文件**：不要重新生成全部内容，先看 `specs/*.json` 与 `architecture-inventory.md`。
2. **对照代码重新检查**：重点看入口、路由注册、依赖清单、`config/`、迁移脚本与 `docs/coverage/features.json`。
3. **识别变化**：新增/删除/迁移的模块、变化的依赖与接口、变化的数据流、变化的信任边界。
4. **只改受影响的图**：在对应 `specs/*.json` 上就地修改（保持文件名与输出路径稳定）。
5. **重新校验**：对修改过的图执行一次完整 finalize（见下），确认 `ok: true` 且四道门禁全过。
6. **记录变更**：更新 `CHANGELOG.md`；重大结构调整在 `history/` 留快照。
7. **更新清单与说明**：同步 `architecture-inventory.md` 与 `docs/`。

### 本地校验命令（在项目根目录执行）

Archify 安装在 `C:\Users\Thoma\.agents\skills\archify`，命令形如：

```powershell
node C:\Users\Thoma\.agents\skills\archify\bin\archify.mjs finalize architecture `
  architecture/specs/01-system-overview.architecture.json `
  architecture/diagrams/01-system-overview.html `
  --repo-root . --quality showcase --json
```

- `dataflow` 类型把 `architecture` 换成 `dataflow`。
- 若同一输出路径已有旧的浏览器证据，加 `--out-dir architecture/diagrams/review-<n>`，避免证据冲突。
- 在受限沙箱中 finalize 可能因 `spawn EPERM` 失败；需在允许子进程的环境中运行。
- 校验只看**当前提交**（`--repo-root` 会按 `HEAD` 的提交字节校验来源行号）。未提交文件的来源行号无法通过该校验，这是本仓库当前“工作区未提交”状态下的已知限制，详见 [validation-report.md](../docs/acceptance/platform/architecture-history/validation-report.md)。

## 版本与来源

- 仓库：`https://github.com/HuangChenkai219/verdantrock-tech-app.git`
- 分支：`main`
- 本次对应提交：`36d566a27d36eb3e06f6a2b8e8c5758c246dd353`
- 生成时间：2026-10-21（Asia/Singapore）
- 工作区状态：**dirty**（存在未提交修改与未跟踪文件，尤其是 `src/verdantrock_crm/`、`src/verdantrock_material/` 与多条 D1.4/D2/D3 路由）

> 说明：由于工作区包含未提交代码，图中部分模块（CRM、材料研发）按其**工作区实际代码**描述，但不附“已提交行号”证据；这些模块的代码位置记录在 `docs/` 与 `architecture-inventory.md` 中。详见校验报告。
