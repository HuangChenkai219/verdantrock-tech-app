# 架构清单（Architecture Inventory）

> 对应提交：`36d566a27d36eb3e06f6a2b8e8c5758c246dd353`（`main`）。工作区 dirty。
> 状态图例：✅ 已实现并有代码依据 ｜ 🟡 部分实现/受开关约束 ｜ 📝 仅规划或未接线 ｜ ❓ 未验证

## 一、运行组件

| ID | 组件 | 类型 | 职责 | 代码依据 | 状态 |
| --- | --- | --- | --- | --- | --- |
| desktop-shell | Tauri 2 桌面宿主 | frontend | 窗口、IPC、导航白名单、启动诊断 | `desktop/src-tauri/src/main.rs`、`tauri.conf.json` | ✅ |
| react-spa | React 前端 | frontend | 五主导航、页面、表单、面板 | `desktop/src/main.tsx`、`App.tsx`、`config/nav.ts` | ✅ |
| rust-bridge | Rust IPC 桥 | backend | 闭集 IPC→HTTP、Bearer、写开关 | `desktop/src-tauri/src/bridge.rs` | ✅ |
| fastapi | FastAPI 后端 | backend | 路由、鉴权、投影、错误边界 | `src/verdantrock_leads/api/app.py` | ✅ |
| worker | Worker 后台任务 | backend | 计划、运行、授权、预算、日志 | `src/verdantrock_leads/worker/{service,runtime,__main__}.py` | ✅ |
| supervisor | 隔离 dev Supervisor | backend | prepare/serve、进程监管 | `scripts/d1_3_desktop.py` | ✅ |
| launcher | PowerShell 启动脚本 | external | 启动入口 | `desktop/scripts/launch-d13.ps1` | ✅ |
| sqlite | SQLite 存储 | database | 企业/来源/复核/任务 | `src/verdantrock_leads/storage.py`、`models.py` | ✅ |

## 二、业务模块

| 模块 | 主要入口 | 子模块 | 状态 |
| --- | --- | --- | --- |
| 工作台 | `desktop/src/pages/WorkbenchPage.tsx` | `desktop/src/system/workbench*.ts` | ✅ 只读汇总 |
| 线索采集 | `src/verdantrock_leads/lead_collection/service.py`（`LeadCollectionService`） | `runner.py`、`scanning.py`、`cleaning.py`、`dedupe.py`、`scoring.py`、`multi_source/`、`b2b_sources/acra/`、`enrichment/`、`review.py` | ✅ 核心链路；真实采集默认关闭 |
| 客户管理 | `src/verdantrock_crm/service.py`（`CrmService`） | `repository.py`、`models.py`、`api/crm_routes.py` | 🟡 工作区实现，未提交 |
| 材料研发 | `src/verdantrock_material/service.py`（`MaterialService`） | `repository.py`、`models.py`、`api/material_routes.py` | 🟡 工作区实现，未提交 |
| 系统设置 | `src/verdantrock_leads/management/service.py`（`ManagementService`） | `api/auth.py`、`api/management_routes.py`、`oidc.py`、`wecom*.py`、`publication.py` | ✅ 开发模式；生产身份未配置 |

## 三、外部集成

| 集成 | 方向 | 代码依据 | 状态 |
| --- | --- | --- | --- |
| Overture（STAC + Parquet） | 读 | `multi_source/overture.py`、`overture_controlled/` | ✅ |
| OpenStreetMap（ODbL 独立库） | 读 | `multi_source/osm.py`、`osm_local.py`、`odbl_store.py` | ✅ |
| Google Places（IDs/Pro） | 读 | `multi_source/google_places.py`、`google_pro_trial.py`、`google_validation.py` | ✅ 受预算/授权约束 |
| ACRA 企业登记 | 读 | `b2b_sources/acra/` | ✅ 批量/筛选/版本绑定 |
| 企业微信（WeCom） | 登录/回调 | `api/wecom_routes.py`、`management/wecom*.py` | 📝 离线流程，未配置生产 |
| OIDC | 登录/回调 | `api/oidc_routes.py`、`management/oidc.py` | 📝 离线流程，未配置生产 |
| E-teams | 映射预览 | `api/eteams_routes.py`（未提交） | 📝 仅预览，无连接/投递 |

## 四、数据存储

| 存储 | 路径 | 内容 | 约束 |
| --- | --- | --- | --- |
| 主库 | `data/leads.sqlite3` | companies / business_locations / source_records / review_queue / industry_assessments / scan_jobs / scan_tiles | 不得删除/重置 |
| OSM 库 | `data/osm_leads.sqlite3` | ODbL 地点 | 与主库隔离 |
| ACRA 任务库 | `data/acra_tasks.sqlite3` | 批量任务/版本 | 独立迁移 |
| 开发隔离 | `data/test_tmp/d1_3_*` | leads/worker/management/crm/material 副本 | 仅隔离环境 |

## 五、架构图 ↔ 规格

| 图 | HTML | JSON 规格 | 类型 |
| --- | --- | --- | --- |
| 01 总体 | `diagrams/01-system-overview.html` | `specs/01-system-overview.architecture.json` | architecture |
| 02 运行 | `diagrams/02-runtime-architecture.html` | `specs/02-runtime-architecture.architecture.json` | architecture |
| 03 模块 | `diagrams/03-module-architecture.html` | `specs/03-module-architecture.architecture.json` | architecture |
| 04 数据流 | `diagrams/04-data-flow.html` | `specs/04-data-flow.dataflow.json` | dataflow |
| 05 集成 | `diagrams/05-integrations.html` | `specs/05-integrations.architecture.json` | architecture |

## 六、已知未覆盖

- CRM / 材料研发的“已提交行号”证据：因未提交，图中不附来源行号；代码位置见 `docs/`。
- E-teams、WeCom、OIDC 的生产接线：未实现，仅离线/预览。
- 正式身份、正式库迁移、Worker 多租户：未确定。
- 真实采集/生产授权：默认关闭，未做本次验证。
