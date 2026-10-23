# 架构验证报告

- 生成时间：2026-10-21（Asia/Singapore）
- 工具：Archify 3.2.0（`C:\Users\Thoma\.agents\skills\archify`）
- 仓库：`https://github.com/HuangChenkai219/verdantrock-tech-app.git`
- 分支 / 提交：`main` / `36d566a27d36eb3e06f6a2b8e8c5758c246dd353`
- 工作区：**dirty**（含未提交修改与未跟踪文件）

## 一、验证方式

每张图都执行了完整的 `finalize`（含仓库证据校验、交付、严格静态 `check`、真实浏览器 `browser-check` 四道门禁）：

```powershell
node C:\Users\Thoma\.agents\skills\archify\bin\archify.mjs finalize <type> <spec.json> <out.html> --repo-root . --quality showcase --json
```

结果：**5/5 全部 `ok: true`，四道门禁全部 `pass`。**

## 二、逐图结果

| # | 类型 | 规格文件 | HTML | 规格 SHA-256 | HTML SHA-256 | 门禁 |
| --- | --- | --- | --- | --- | --- | --- |
| 01 | architecture | `specs/01-system-overview.architecture.json` | `diagrams/01-system-overview.html` | `ccccfa5ef9c2990444dd953a68264970c5aa9c2b5289b0925449aee6425088a3` | `49155e3b99507986b9b0651ef9db417c9d1b2fb8897a542d5a326fd201d02830` | ✅ validate / deliver / check / browser-check |
| 02 | architecture | `specs/02-runtime-architecture.architecture.json` | `diagrams/02-runtime-architecture.html` | `3e8133f58ef5b8be504a180671676a244d0fa050184abc23e4e10975e818aa28` | `26127ff7632db059bddd7970b97d9c237756de8b387b77cc9de009192e322639` | ✅ 全部 |
| 03 | architecture | `specs/03-module-architecture.architecture.json` | `diagrams/03-module-architecture.html` | `3b6c09d2b1c8dc3b35f0a5de11ae043e16193bc4e4794759ab28fe4d9088df3a` | `223d1d6ebff1034cd2ad4a4d10a2f9a98e66f7ff26b340485ef07bc86ce53e85` | ✅ 全部 |
| 04 | dataflow | `specs/04-data-flow.dataflow.json` | `diagrams/04-data-flow.html` | `8e4139e6ef7d6c5e92c5204a897bbeda95baa610c894cd99f97e32b27d46a061` | `9b2ccd7bdc66b11774f94083ce27abdd618e310a5837ecd6db99444c50b3b69b` | ✅ 全部 |
| 05 | architecture | `specs/05-integrations.architecture.json` | `diagrams/05-integrations.html` | `e607120b57bb9b271fa744daab9454b2d64cc93a3a2e29fac52e33810c41b647` | `e63b08c107e91a160716339256d1d5c5f2e21ae1c1af798f3a4cf72fa7ebd4b6` | ✅ 全部 |

- 每张图旁保留 `*.delivery.json`、`*.browser-check.json`、`*.finalize.json`、`*.finalize-summary.json` 回执，可追溯“该 HTML 由该 JSON 生成且通过浏览器校验”。
- 01 曾做一次仅位置调整（消除 1 处交叉），重跑证据在 `diagrams/review-2/`；最终 HTML 与 `01-system-overview.delivery.json` 的 `49155e3b...` 一致。

## 三、静态检查

- 所有 JSON 可被 Archify 正常读取、通过 schema 校验。
- 所有 HTML 为独立文件，可直接本地打开（无外部依赖、无构建步骤）。
- 节点/连线/边界/卡片数量均在 schema 约束内；文字在 1440×900 至 2048×1320 视口通过自动浏览器检查（无横向溢出、主题与 READY/Still 状态通过）。

## 四、证据与代码依据一致性

- 每张图的节点 `sources` 均按**当前提交（HEAD）**的文件与行号校验通过（`--repo-root`）。
- 关键断言与代码对应：
  - 桌面宿主与 IPC：`desktop/src-tauri/src/main.rs`、`bridge.rs`
  - 前端导航与路由：`desktop/src/config/nav.ts`、`App.tsx`
  - API 与鉴权：`src/verdantrock_leads/api/app.py`、`auth.py`
  - 采集/分类/去重/评分/存储：`runner.py`、`scoring.py`、`dedupe.py`、`storage.py`、`cleaning.py`、`scanning.py`
  - 来源接入：`multi_source/{overture,osm,google_places}.py`、`b2b_sources/acra/adapter.py`
  - Worker 入口：`worker/__main__.py`
  - 运行编排：`desktop/scripts/launch-d13.ps1`、`scripts/d1_3_desktop.py`
- 未提交模块（CRM、材料研发）不附“已提交行号”证据，只在图与文档中按工作区代码描述；这是本次唯一无法用 `--repo-root` 覆盖的部分。

## 五、已知限制

1. **工作区 dirty**：`src/verdantrock_crm/`、`src/verdantrock_material/`、`api/{crm,material,eteams,control,experience,field,planning,quality_profiles,runtime_status,source_diagnostics,source_routes}_routes.py` 等未提交；`--repo-root` 校验只覆盖已提交文件。
2. **未做感知视觉评审**：自动门禁通过不等于人工审美验收；本次 `visualReview` 为 `not-requested`。
3. **未验证生产/真实采集**：真实网络默认关闭；本报告不构成生产就绪或真实采集已开启的结论。
4. **沙箱限制**：在受限沙箱中 `finalize` 会因 `spawn EPERM` 失败；本次在放宽沙箱下完成。
5. **证据目录**：01 的二次调整证据在 `diagrams/review-2/`，与最终 HTML 绑定关系见该目录回执。

## 六、结论

- 5 张架构图、5 份 JSON 规格、5 份 HTML 均已实际生成并通过 Archify 四道门禁。
- 文件全部位于 `architecture/` 下，命名统一，未放入临时目录或插件目录。
- 未修改任何软件代码、依赖或 Git 配置；仅新增文档与图。
- 可作为长期维护的基准版本；后续更新方式见 `README.md`。
