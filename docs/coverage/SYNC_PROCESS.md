# 全功能覆盖审计与持续同步机制

2026-10-18。适用于每个 D1.4 子任务及后续 CRM、材料研发、工作台、系统设置模块。

## 唯一维护源与阅读入口

`features.json` 是唯一人工维护目录；功能按稳定ID关联需求、Python服务、API、UI入口、权限、证据及归属任务。`controls`逐项保存AST定义的绑定、状态与审核签名；`apis`、`cli`、`sources`、`requirements`分别绑定业务功能。`user_requirements`保存本对话新增的明确要求摘要，不能捏造历史需求。

以下文件均由目录和实时扫描生成，不另维护一套状态：

- `FEATURE_MATRIX.md` / `.csv`：按业务能力阅读；CSV含全部19项字段。
- `CONTROL_MATRIX.csv`：原模板及桌面逐控件证据，含事件、禁用属性、上下文、独立控件状态和关联功能完整字段。通过功能ID关联复合/动态控件的多个业务动作；不将一段map定义误计为每个运行实例都已测试。
- `API_MAP.md`、`CLI_MAP.md`、`SOURCE_MAP.json`：接口、命令、模块/公开符号、需求文档的追踪依据。
- `BACKEND_UI_GAPS.md`、`UI_UNWIRED.md`、`REQUIREMENT_GAPS.md`、`PRIORITIES.md`：三向缺口和归属视图。
- `inventory.json`、`check-result.json`：最新渲染时的静态快照和自动检查结果；这些不是业务成功回执。

原 `docs/desktop` 的2026-10-17模板审计为历史基准；D1.3/A验收原文与证据保留。当前状态以本目录的源码核对为准。

## 状态语义

| 维度 | 可用状态及边界 |
|---|---|
| 后端 | implemented / partial / in_progress / missing / not_applicable；业务实现不等于当前启动器已装配 |
| UI | wired / partial / mock / local_only / missing / blocked / legacy；容器、本地排序和外观不授予业务权限 |
| API接线 | wired / partial / not_wired / blocked / not_applicable；必须从事件一路追踪原生枚举到公开服务 |
| 权限/许可 | 按功能文字说明真实边界；旧CLI不保证经过M3 RBAC；Mock固定admin不是实际角色 |
| 生产授权 | not_authorized / blocked / not_applicable；本机制不接受自动升级authorized |
| E2E | historical_native / partial_historical_native / backend_tests_only / local_only / not_verified；独立于接线状态 |

历史原生证据使用JSON路径和值核验，文件存在不够。矩阵能写“已接线、该动作未取得独立原生证据”；审计时的reject/defer缺证已在D1.4-B单独补证，不能借此推导其他动作通过。地点数量已接不等于地点详情和地图已完成。Review与Sales必须独立判断；生产身份、销售资格和来源许可不从验收状态推导。

## 每次功能变化的操作

1. 实现前查受影响ID和既有缺口。需求/接口有变先记录契约与权限影响，保持M1/M2业务权威。
2. 运行只读扫描：`./.venv/Scripts/python.exe scripts/feature_coverage.py --inventory`。读取新增/删除/签名变化、控件处理函数和动态菜单上下文。
3. 开发者逐项审核变化，更新目录中的功能状态、绑定、问题、任务、源码签名。禁止用脚本把全部新控件默认为wired；禁止复制旧JSON通用成功标志冒充新功能证据。变更后“尚未验证”是正常状态。
4. 执行与改动有关的单元/契约/权限/异常测试；业务闭环取得真实隔离持久化与审计证据。仅声明覆盖实际测过的动作、数据条件、平台和版本。写入结果不确定时先查询回执，禁止盲目重发。
5. 生成派生报告：`./scripts/check-feature-coverage.ps1 -Render`。生成器先校验绑定，不会接受变化签名；修好映射和证据后才能生成。
6. 执行 `./scripts/check-feature-coverage.ps1` 只检查，作为本机交付门禁。每次验收列出ID、证据、未覆盖项与延期。当前未配置远程CI，不新增部署/远程推送；此单命令可由未来CI调用。

PowerShell脚本受系统策略限制时直接执行：

```powershell
./.venv/Scripts/python.exe -m pytest tests/test_feature_coverage.py -q --basetemp=.pytest-tmp/coverage-gate
./.venv/Scripts/python.exe scripts/feature_coverage.py --render
./.venv/Scripts/python.exe scripts/feature_coverage.py
```

需要现有 `.venv`、Node和 `desktop/node_modules/typescript`；不安装新依赖。默认检查不修改文件、不打开数据库、不运行API/Worker、不访问外网；`--render`只写审计派生文件。`--inventory`只更新快照，不更新任何审核绑定。

## 自动检查及其限制

TypeScript AST提取原生输入、按钮、链接、事件控件、共享Table/Modal/Drawer/Tabs和菜单对象。签名覆盖定义与处理表达式，源码指纹另覆盖整个TS/TSX、CSS资源、Rust桥/权限、Python、配置、开发脚本与工程入口。OpenAPI实时装配时不启动服务或应用lifespan，不注入身份；DTO变化也触发复核（当前采用全components指纹，可能保守地影响多条API）。Python AST索引公开符号并展开字面量循环中的CLI定义，不能解析的动态表达式会显式列出。

2026-10-18 D1.4-B补强：额外扫描desktop/scripts的Python/PowerShell/MJS、Rust build.rs、desktop/tests的test.mjs及D1.4/覆盖门禁测试，防止启动器/原生测试修改漏审。新增项逐文件关联已有功能ID，未改变证据、签名或状态门禁标准。

未知/删除/变化控件、API、CLI、源码或需求文档、失效映射、伪需求引用、矛盾状态、无业务API却声明wired、Mock借用原生证据、证据JSON路径不符、派生文档漂移均使检查退出非零。静态路由检查核对当前桌面与原模板的五导航/22页定义；源码变化仍须做受影响的原生回归，路由清单不证明运行成功。

已知缺口是正常未完成状态，不让整个检查永远失败。**检查通过只说明覆盖记录和审查门禁成立，不能得出“软件全功能已完成”。** 不自动判断业务语义、所有动态实例、隐藏键盘分支、设计保真、真实来源质量或生产授权。人工仍须审查功能映射和证据相关性；源码指纹不能证明某个字段被实际展示。新型动态注册机制需扩展扫描器并加反例测试，不能静默排除。

本次 `--integrity` 额外比对 `protection-baseline.json` 中审计开始时的209份业务源码、正式三库，以及既有原模板74文件/26截图基准。它用于证明**本轮只读审计未改变业务**，不是未来允许改业务后的固定前置条件。未来功能开发仍须各自生成正式库/原模板前后快照，不能为了通过检查覆写历史保护基线；本机日常门禁不带该参数。

只覆盖当前可访问项目文档和本对话显式需求；无法恢复未保存的全部历史聊天，不能宣称不存在任何未知需求遗漏。架构参考契约、草案和未来演进必须标为计划/部分实现，不能当成已完成或新的执行授权。
