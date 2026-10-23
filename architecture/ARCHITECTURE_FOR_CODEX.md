# 绿磐科技软件 · 架构参考（供 Codex）

> 本文件是 Codex 在后续开发中读取的架构基线。
> **代码是当前实现状态的最终依据；本文件与图只是对代码的可追溯描述。**
> 若发现文档与代码不一致，请以代码为准并更新架构文件，**不要**为了迁就架构图而修改运行代码。
>
> - 仓库：`https://github.com/HuangChenkai219/verdantrock-tech-app.git`
> - 分支：`main` ｜ 提交：`36d566a27d36eb3e06f6a2b8e8c5758c246dd353`
> - 生成时间：2026-10-21（Asia/Singapore）
> - 工作区：**dirty**；`src/verdantrock_crm/`、`src/verdantrock_material/` 及多条 D1.4/D2/D3 路由尚未提交。
> - 正式发行：**Deferred / Pending Owner Approval**。不得把未实现功能标记为完成。

## 1. 整体架构概述

绿磐科技软件是**本机（Windows 优先）运行的桌面应用**，采用四层结构：

```
Tauri 2 桌面宿主（Rust + WebView2）
  └─ React 前端（Vite + TypeScript + react-router）
       └─ Tauri IPC：api_read / api_review / api_export / api_crm / api_material / api_system / api_workspace / api_control / api_config
            └─ Rust 固定路径桥（只连 127.0.0.1，Bearer + 白名单）
                 └─ FastAPI（lead-http.v1，uvicorn，仅 loopback）
                      ├─ 线索采集引擎（verdantrock_leads）
                      ├─ 客户管理（verdantrock_crm）
                      ├─ 材料研发（verdantrock_material）
                      ├─ 系统设置/管理（员工、RBAC、配置、通知、审计）
                      └─ Worker 后台任务（独立进程：计划、运行、预算、心跳）
                           └─ SQLite 本地分库
```

关键点：
- 前端**不直接访问**后端，只经 `window.__TAURI_INTERNALS__.invoke(...)` 调用闭集命令。
- Rust 桥把命令映射为**固定** `/v1/*` 路径，拒绝任意 URL、方法、头（见 `desktop/src-tauri/src/bridge.rs` 的 `ReadRequest`/`WriteRequest`/`endpoint`）。
- 后端默认 `production` 模式启动即锁定；`development` 模式必须提供隔离根与隔离数据库（`src/verdantrock_leads/api/app.py` 的 `_check_settings`、`require`）。
- Worker 是独立进程，API 只发起计划/查询，不代其执行。

## 2. 核心模块职责与边界

| 模块 | 职责 | 代码位置 | 状态 |
| --- | --- | --- | --- |
| 工作台 | 五主导航入口；跨模块只读汇总 | `desktop/src/pages/WorkbenchPage.tsx`、`desktop/src/system/*` | 已接线（只读） |
| 线索采集 | 采集、标准化、分类、去重、评分、复核、导出 | `src/verdantrock_leads/{lead_collection,multi_source,b2b_sources,enrichment,scanning,runner,cleaning,dedupe,scoring,review}.py` | 核心链路已实现；真实采集默认关闭 |
| 客户管理 | 客户、联系人、跟进、商机、统计、CSV、线索关联 | `src/verdantrock_crm/{service,repository,models}.py`、`src/verdantrock_leads/api/crm_routes.py` | 工作区已实现，**未提交** |
| 材料研发 | 产品、项目、模板、配方、试验、文件版本、计划、成果 | `src/verdantrock_material/{service,repository,models}.py`、`src/verdantrock_leads/api/material_routes.py` | 工作区已实现，**未提交** |
| 系统设置 | 员工、角色、配置草稿、通知、会话、审计 | `src/verdantrock_leads/management/service.py`、`api/management_routes.py`、`api/auth.py` | 已实现（开发模式） |
| 后台任务 | 计划、运行、授权、预算、日志、恢复 | `src/verdantrock_leads/worker/{service,runtime,__main__}.py` | 已实现（fixture/受控） |

边界原则：
- 每个业务模块持有自己的 SQLite 库，经服务层访问，不跨模块直连 ORM。
- 线索到 CRM 的投影必须经显式接口（`crm_projection`），不自动准入。
- 外部来源访问只由后端适配器发起，前端不直连第三方。

## 3. 技术栈

| 层 | 技术 | 用途 | 依据 |
| --- | --- | --- | --- |
| 桌面 | Tauri 2.12.3（Rust） + WebView2 | 宿主、窗口、IPC、原生文件选择 | `desktop/src-tauri/Cargo.toml`、`tauri.conf.json` |
| 前端 | React 18.3 + Vite 6.4 + TypeScript 5.6 + react-router-dom 6.30 | 页面、路由、组件 | `desktop/package.json` |
| 后端 | FastAPI 0.133 + Starlette 1.0 + uvicorn 0.41 | HTTP API、鉴权、投影 | `pyproject.toml`、`src/verdantrock_leads/api/app.py` |
| 校验 | Pydantic 2.8 | 请求/响应/配置模型 | `pyproject.toml` |
| 持久化 | SQLAlchemy 2.0 + Alembic + SQLite | ORM、迁移、本地库 | `storage.py`、`alembic.ini`、`migrations/` |
| 数据 | PyArrow 18、rapidfuzz、shapely | Parquet 列投影、模糊匹配、地理边界 | `pyproject.toml`、`runner.py`、`dedupe.py` |
| 配置 | YAML（`config/*.yaml`） | 行业、地区、评分、来源策略 | `src/verdantrock_leads/config.py` |

## 4. 前后端通信方式

1. **前端 → Tauri**：`desktop/src/api/client.ts` 的 `api.read` / `api.write` 调用 `window.__TAURI_INTERNALS__.invoke("api_read" | "api_review", { request })`。
2. **Tauri → Rust 桥**：`bridge.rs` 用 `#[serde(tag="operation")]` 的 `ReadRequest`/`WriteRequest` 反序列化，`endpoint()` 映射为固定路径，`send()` 以 `reqwest` 连 `http://127.0.0.1:{port}{path}`，带 `Authorization: Bearer <token>`、`Idempotency-Key`、`If-Match`。
3. **Rust 桥 → FastAPI**：只接受 `desktop-connection.json`（`VERDANTROCK_D13_CONFIG`），校验端口、token、过期时间、`development_only`。
4. **响应契约**：`Envelope{api_version:"lead-http.v1", data, request_id}`；前端 `createClient` 校验 `api_version` 与分页字段。
5. **写操作**：`api_review` 只支持 `RegistrationReview` 闭集；其他写能力由各自模块命令（`api_crm`、`api_material`、`api_system`、`api_control`、`api_config`、`api_export`）承载，且各自有 `*_writes` 开关。
6. **身份**：开发身份为 SHA-256 token 哈希 + 过期时间；角色 `admin/researcher/sales/readonly`（`api/auth.py` 的 `PERMISSIONS`）。生产身份未配置。

## 5. 关键目录 ↔ 文件对应

| 目录/文件 | 作用 |
| --- | --- |
| `desktop/src-tauri/src/main.rs` | Tauri 入口、命令注册、窗口安全（导航白名单、禁新窗口） |
| `desktop/src-tauri/src/bridge.rs` | IPC→HTTP 桥、路径白名单、写开关、导出下载 |
| `desktop/src-tauri/tauri.conf.json` | 窗口、CSP、capabilities、前端产物 |
| `desktop/src/{App.tsx,main.tsx,config/nav.ts}` | 路由、挂载、五主导航 |
| `desktop/src/api/*` | 连接、契约、各业务面板与表单 |
| `desktop/src/pages/*` | 工作台、线索、客户、材料、设置页面 |
| `src/verdantrock_leads/api/app.py` | FastAPI 应用、路由、鉴权、错误边界 |
| `src/verdantrock_leads/api/__main__.py` | `python -m verdantrock_leads.api serve/schema` |
| `src/verdantrock_leads/lead_collection/service.py` | `LeadCollectionService`：查询、详情、复核、关系、投影 |
| `src/verdantrock_leads/multi_source/service.py` | `search_source`、来源运行/对比 |
| `src/verdantrock_leads/b2b_sources/acra/*` | ACRA 元数据、筛选下载、批量、版本绑定 |
| `src/verdantrock_leads/enrichment/*` | 企业资料补充（联系人、行业、证据） |
| `src/verdantrock_leads/worker/*` | 计划、运行、授权、预算、日志、恢复 |
| `src/verdantrock_leads/management/*` | 员工、角色、配置发布、OIDC/WeCom 流程 |
| `src/verdantrock_crm/*` | CRM 服务、仓储、模型 |
| `src/verdantrock_material/*` | 研发服务、仓储、模型、文件校验 |
| `config/*.yaml` | 行业、地区、评分、来源许可、字段策略 |
| `data/*.sqlite3` | 正式本地库（**不得删除/重置**） |
| `scripts/d1_3_desktop.py` | 隔离 dev 环境的 prepare/serve/api/worker/stop |
| `desktop/scripts/launch-d13.ps1` | 开发启动入口（prepare → supervisor → EXE） |
| `docs/coverage/features.json` | 唯一功能覆盖目录（后端/UI/API/授权/E2E 状态） |

## 6. 数据处理与存储逻辑

线索主链路（`runner.run`）：
1. `provider.iter_places(...)` 产出 `PlaceRecord`（Overture Parquet / OSM / Google / ACRA）。
2. 行政边界过滤（`boundary.contains`）。
3. `classify(...)`：行业分类 + 评分（`scoring.score_evidence`），产出 `MatchResult`。
4. 写 `industry_assessments`（`record_assessment`）。
5. 低分或弱证据 → `add_review`（`review_queue`）。
6. 否则 `persist(session, record, match)`：
   - `dedupe.decide` 判定 `same_source` / `merge` / `review` / `new`；
   - 写 `companies`、`business_locations`、`source_records`；
   - `review` 决策进入复核队列。
7. API 只返回字段授权范围内的 `LeadResource`；未授权字段进 `blocked_fields`。
8. 导出/CRM 投影受来源许可与人工确认约束。

存储：
- 正式库：`data/leads.sqlite3`（主）、`data/osm_leads.sqlite3`（ODbL）、`data/acra_tasks.sqlite3`（ACRA）。
- 开发隔离：`data/test_tmp/d1_3_*`（leads/worker/management/crm/material 副本 + `desktop-connection.json`）。
- 幂等：`source_records` 有 `(source_provider, source_record_id)` 唯一约束；复核项按 `(provider, record_id, reason)` 唯一。

## 7. 已确认的架构约束

1. 仅 loopback：API 与桥只绑 `127.0.0.1`；`_check_settings` 拒绝 production 下的裸启动。
2. 生产身份未配置前，`require()` 返回 `production_identity_unconfigured`（503）。
3. 真实采集默认关闭（`real_network_enabled=False`）；不得自动开启。
4. 正式库不得删除/重置；测试必须用隔离副本；`protect()` 保护路径。
5. 写操作需 `Idempotency-Key` + `If-Match`（除显式例外）；复核/导出/配置/控制/CRM/材料/系统各有独立开关。
6. 来源许可与字段策略在写入前强制校验（`require_central`、`require_fields`）。
7. 前端不得接收任意 URL/方法/头；桥只做闭集映射。
8. 原生桌面闭环必须有原生证据；HTTP 200、编译成功、路由存在、Toast 不能替代业务验收。
9. Release 仍 Deferred / Pending Owner Approval。

## 8. 尚未确定的架构决策

- 生产身份提供方（OIDC vs 企业微信 vs 其他）与正式 RBAC 落地方式未定。
- Worker 的正式调度/多租户/并发模型未定；当前为单机轮询 + 租约。
- CRM/材料研发的正式库迁移策略与跨库一致性未定。
- 线索→CRM 的准入规则与历史候选处理未定（当前部分被阻断）。
- E-teams 的目标 schema、连接方式与投递协议未定（仅映射预览）。
- 外部来源的正式许可/费用/配额策略未完全落地。

## 9. 已发现的耦合与风险

- **未提交代码风险**：CRM/材料研发与多条路由未提交，架构图只能按工作区描述，`--repo-root` 证据校验无法覆盖这些文件。
- **跨模块投影耦合**：`api/app.py`、`crm_routes.py`、`material_routes.py` 依赖 `management` 与 `lead_collection` 的公开服务，改签名会连锁。
- **桥的写开关分散**：`bridge.rs`、`d1_3_desktop.py` 的 `read_only` 中间件、各路由的 `require(...)` 三处共同决定写权限，易漂移。
- **身份双轨**：开发身份（`DevelopmentIdentity`）与管理服务身份并存，`require()` 里分支选择，需保持“单身份流”约束。
- **真实网络默认关闭**：任何“真实采集”验证必须先取得明确授权，且不能把 fixture 当真实证据。
- **功能覆盖漂移**：`docs/coverage/features.json` 与代码需持续同步；不得批量接受签名或把 Mock 改为已接线。

## 10. 变更影响检查清单

修改代码前请逐项核对：

1. **入口与路由**：`desktop/src-tauri/src/main.rs` 的命令注册、`src/verdantrock_leads/api/app.py` 的路由与依赖。
2. **契约**：`api/contracts.py`、`desktop/src/api/contracts.ts`、`bridge.rs` 的 `ReadRequest`/`WriteRequest` 是否同步。
3. **鉴权与角色**：`api/auth.py` 的 `PERMISSIONS`、`require()`、桥的 `*_writes` 开关。
4. **数据模型与迁移**：`models.py`、`migrations/`、`worker_migrations/`、`acra_batch_migrations/`；正式库不得重建。
5. **来源许可**：`config/b2b_providers.yaml`、`provider_field_policies.yaml`、`source_reliability.yaml`、`multi_source/policy.py`。
6. **数据流**：采集 → 分类 → 去重 → 存储 → 复核 → 输出；确认指标/日志/回执。
7. **前端状态**：`desktop/src/api/*` 的面板与 `desktop/src/pages/*`；确认只读/写路径与错误展示。
8. **功能覆盖**：更新 `docs/coverage/features.json`，运行 `scripts/feature_coverage.py --inventory` 与 `scripts/check-feature-coverage.ps1`。
9. **架构文档**：若模块/接口/数据流/边界变化，更新对应 `architecture/specs/*.json` 并重新 finalize；更新 `CHANGELOG.md`。
10. **安全**：不得在日志/文档/图中泄露 API Key、密码、Token、个人敏感信息。

## 附：运行与验证命令（参考）

```powershell
# 开发启动（Windows 隔离环境）
./desktop/scripts/launch-d13.ps1 -Role admin
# 停止所属环境（不要直接杀共享服务）
./desktop/scripts/launch-d13.ps1 -StopDirectory "<d1_3_...目录>"

# 后端 API（开发）
python -m verdantrock_leads.api serve --settings <settings.json> --identities <identities.json>

# Worker（独立进程）
python -m verdantrock_leads.worker --database <worker.sqlite3> serve

# 功能覆盖检查
./.venv/Scripts/python.exe scripts/feature_coverage.py --inventory
./scripts/check-feature-coverage.ps1 -Render
```
