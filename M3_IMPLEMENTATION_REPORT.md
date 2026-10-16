# M3｜实现报告

日期：2026-10-15。实现以 Architecture Baseline v1.0、六项 Accepted ADR、M1/M2 应用服务为边界。

## 已实现

新增可启动的 FastAPI HTTP 层，`python -m verdantrock_leads.api serve`。27 个 `/v1` 路径、29 个操作，另有本地 OpenAPI/文档入口。包括候选查询/排序/分页/证据、地图受限投影、复核/撤销/审计、Worker 计划/触发/历史/取消/恢复/预算和授权只读。

建立服务器控制的四角色开发身份和国家范围。默认 production 缺少真实认证时关闭业务访问；不把开发会话、客户端角色或管理员身份当成来源授权。默认不开启任何真实联网 Provider。

最小业务模型、响应和错误、ETag/If-Match、持久化 Idempotency-Key、Schema 和桌面连接资料已提供。原 CLI 保持兼容。

## 文件及职责

| 文件 | 作用 |
|---|---|
| src/verdantrock_leads/api/__init__.py、app.py | 组合根、HTTP 路由、身份调用及字段投影 |
| api/contracts.py | lead-http.v1、分页、错误、地图、计划及运行模型 |
| api/auth.py | 仅开发身份、角色及安全身份比较 |
| api/__main__.py | 回环服务启动及离线 Schema 导出 |
| lead_collection/service.py | 兼容扩展：安全详情/登记审计读取；有界数据先排序再分页 |
| lead_collection/registration_review.py | 撤销必须匹配原动作维度，保留原事务和证据门禁 |
| worker/management.py、worker/service.py | 同事务调用既有管理方法，持久化命令重放和审计；启停推进修订 |
| worker/store.py | 兼容读取 worker0001/worker0002，不自动迁移旧库 |
| worker_migrations/versions/worker0002_management_commands.py | 仅新隔离库创建 worker_commands，非业务主档/预算库 |
| tests/test_m3_api.py | 隔离 API 与权限、并发、来源边界测试 |
| scripts/m3_offline_tests.py | 阻断外网，允许本机回环的完整回归入口 |
| scripts/m3_prepare_local.py | 只读复制既有资料到新隔离目录，生成开发身份及新 Worker 库 |
| scripts/m3_api_smoke.py | 独立 API 进程、实际回环调用和独立 Worker 验收 |
| docs/api/lead-http.v1.openapi.json | 可直接生成 TypeScript 类型的静态 Schema |
| pyproject.toml | 增加 FastAPI/Starlette/uvicorn，测试 extras 增加 httpx |

测试版本：CPython 3.14.5、FastAPI 0.133.1、Starlette 1.0.1、uvicorn 0.41.0、httpx 0.28.1，沿用 Pydantic 2。新增依赖从已有本机 uv 展开缓存离线安装，没有访问包服务或企业 API。

## 复用情况

所有查询/复核调用 LeadCollectionService。关联仍由原 RelationshipPermission、RightsGrant、M1 版本检查及审计处理；没有新增主体表、自动合并或生产确认逻辑。

所有任务管理调用 WorkerService，新增公开 management_command 负责原子命令壳；内部复用原 create/update/enable/trigger/cancel/resume。没有通过 HTTP 访问 claim/lease/UsageLedger。账本仍是原 Worker 唯一权威，不创建第二费用中心。

worker0002 是隔离状态管理的追加迁移，仅随新库创建验证；旧正式数据与旧 worker0001 不隐式升级。

## 实际运行与限制

独立 uvicorn 进程与独立 Worker 进程完成真实本机 HTTP 闭环；企业数据来自既有资料的隔离副本，Worker 业务执行为明确 synthetic 的三步本地任务，不是外部采集。新 API 不下载 ACRA/OSM/Google 数据。

现有七条 ACRA 候选可查询；SG OSM 样本仍为 0。API 地图对象/关联 Schema 已可用，但现有 OSM 权限仍阻断内容显示，不宣称已具备真实地图点位或真实跨来源企业确认。

完整测试、实际进程证据和正式数据保护结果见 M3_ACCEPTANCE_REPORT.md。身份提供方、正式网络执行、地图显示准入及共享部署仍待后续决定；本阶段没有进入 M4 或桌面开发。
