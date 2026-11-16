# M1｜新加坡双来源最小应用服务实施报告

日期：2026-10-15。遵循 Architecture Baseline v1.0 与六项 Accepted ADR；实施依据为用户批准的 M1 范围。本阶段不实施 M2/M3/M4/D1。

## 1. 交付结论

已实现可运行的 Python 应用服务和 `leads` CLI：配置/双来源计划、候选与地点查询、证据投影、关联建议、带证据的关联复核/撤销、登记候选分维度复核/撤销、review 导出及独立 sales 门禁。

**这次完成的是离线工程闭环和已有真实资料读取，尚未完成新的真实双来源业务验收。** 未发起 HTTP/DNS 请求，未下载 OSM/ACRA 数据，未创建生产授权，未修改真实库或已有人工判断。

## 2. 最小实现及复用

| 文件 | 实际职责 |
|---|---|
| `src/verdantrock_leads/lead_collection/contracts.py` | `lead-collection.v1` 类型、稳定 ID、查询/计划/执行回执及复核命令；不是 HTTP API 版本 |
| `lead_collection/router.py` | Country Source Router：国家/区域/行业/用途、能力、优先级、来源权限及已有配额的只读计划；不执行请求 |
| `lead_collection/bridges.py` | 兼容读取 ACRA 与 OSM；各自保持实体粒度、许可及原始 ID；只在该边界了解旧表格式 |
| `lead_collection/service.py` | 可供 M2/M3 调用的统一查询、证据、建议及合规导出服务 |
| `lead_collection/relationships.py` | 只保存关系引用的建议和审计；复用 ReviewItem/ReviewAction 与原 `apply_action` 的 note/undo |
| `lead_collection/registration_review.py` | 委托 ACRAService.review/undo_review，补命令幂等和并发版本检查；不另写行业或销售判断引擎 |
| `lead_collection/errors.py` | 白名单业务错误，隐藏数据库异常/原始内容 |
| `lead_collection/cli.py`、原 `cli.py` | 新增 `leads` 子命令，原命令继续保留；新入口没有 execute、调度或自动迁移 |
| `config/lead_collection.yaml` | SG 单区域离线计划、两种来源职责与优先级；OSM 条款未知、真实执行始终阻断 |
| `tests/test_m1_application.py` | 隔离库测试，阻断真实 HTTP/DNS；旧业务测试不改写 |

保留既有 ACRA Filtered Download/版本绑定/预算账本、OSMSource、UEN 去重、ACRAService、EvidenceManager、EnrichmentService、人工复核和原导出入口。没有重写 Provider、修改依赖、启用 Google/高德/百度、搭建 HTTP 服务或迁移数据库。

### 架构影响

这是 Accepted 架构要求的兼容门面细化，未改变旧 Provider 签名、数据所有权、唯一权威后台、预算消费或许可硬上限。未来业务模块只使用此类公开应用契约，不直接依赖采集 ORM。物理部署/操作系统/厂商、PostgreSQL 时机仍待定。

## 3. 数据和审核保护

- 所有默认连接使用 SQLite `mode=ro` 和 `query_only`；不会因查询初始化 ODbLStore 或运行 Alembic。
- 本阶段无需新增表：关联使用专用 `source_provider=lead_collection_link` 的新 ReviewItem 行，JSON 仅含候选/地点引用、来源版本、许可评审引用；不含 OSM 名称、坐标、地址或标签。
- 新关联使用独立复核行；不会把原候选复核事项改成地点关联，也不会覆写原判断。
- 读取和导出同时校验原记录RightsGrant与当前配置上限；旧C分片试点白名单不被误用为A/B既有合法观察的撤销令。OSM配置收紧也会阻断原有内容的读取。
- 写操作默认拒绝。显式 `--write-isolated` 也不能写项目现有三份真实库；路径规范化和 samefile 检查防止别名/硬链接绕过。仅用于已准备好的隔离副本，不自动复制或初始化数据库。
- 名称相似或 OSM 的 ref:uen 只生成内存建议。确认必须提供与具体 UEN/地点匹配、用途权利明确的独立证据，并由操作人明确决定。
- 关系确认不确认行业、生产、工厂、联系方式、采购需求或销售资格。登记维度复核分别委托既有服务，销售仍需原准入及已批准字段证据。
- API 尚未开发；当前是可信本机 CLI 操作者，不宣称已建立员工认证。M3 必须从认证身份注入 actor，不能把本机 actor 字符串当登录权限。

关系持久化权限是附加评审门槛，不是授权凭证生成器。缺省 unknown 即拒绝；用户操作授权不替代 ODbL/ACRA 或独立证据的使用权。正式库可写准入须在未来明确批准的试点中单独审查，本轮没有放开。

## 4. 真实资料只读结果

证据：`data/diagnostics/m1_offline_validation.json`。读取程序阻断 HTTP、DNS 和 socket 连接，实际/被阻断的网络尝试均 0。

| 指标 | 实际结果 | 含义 |
|---|---:|---|
| 现有 ACRA 活跃登记候选 | 7 | 全部 staged，独立生产/工厂/销售未确认 |
| 现有 OSM 要素 | 27 | 历史地图要素；不是 27 个客户 |
| 其中 SG OSM 要素 | 0 | 当前没有新加坡地图样本，不能推断当地没有工厂 |
| 7 个候选的可用关联建议 | 0 | 目前缺少同国地图样本 |
| 持久化 M1 关系 | 0 | 本轮未向真实库写入关系 |
| 新确认生产企业/销售资格 | 0 / 0 | 不把登记行业升级为生产/客户事实 |

任务5.2.12的15调用、3 Poll、22处理行、4新增候选及 C partial 已在原最终报告中归档；本轮没有再次执行。现有7候选含2026-09及2026-10的观察版本，不能把历史观察版本当成今天的官方最新版本。

## 5. 操作入口（项目根目录 PowerShell）

以下均不联网。先使用现有虚拟环境：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads plan
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads query --country SG --provider sg_acra
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads query --country SG --provider osm
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads suggest --candidate-id 3765fa0f-98d8-47ad-8a54-083ee55d45f4
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads relationships
```

查看证据使用 query 返回的 `id`，不将 UEN 当作内部对象 ID：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads evidence --id "query返回的id"
```

review 导出只含获得适当权利的 ACRA 名称、系统状态和必要来源元数据；不导出 UEN、SSIC、地址、OSM 字段或关系。默认不覆盖已有文件：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads export --country SG --provider sg_acra --mode review --output data/exports/m1_registry_review.csv
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads export --country SG --provider sg_acra --mode sales --output data/exports/m1_registry_sales.csv
```

这些是供用户选择执行的命令，本轮没有对真实候选生成上述 CSV。当前 sales 应为0；review 导出不是已确认客户目录。

隔离库已具备原0007/OSM结构时可操作审核：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads --database "隔离副本路径" --osm-database "隔离OSM副本路径" --write-isolated propose --candidate-id "候选ID" --place-id "地点ID" --permission-json "许可评审JSON路径"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads --database "隔离副本路径" --osm-database "隔离OSM副本路径" --write-isolated review --command-json "关系复核JSON路径"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli leads --database "隔离副本路径" --osm-database "隔离OSM副本路径" --write-isolated review-registration --command-json "登记维度复核JSON路径"
```

实际 JSON 契约见 [M1_CONTRACT_SPEC](../../../M1_CONTRACT_SPEC.md)。不提供把未知许可直接改为 permitted 的生产示例；必须先完成用途评审。

## 6. 交付边界

离线测试结果及数据保护最终检查见 [M1_ACCEPTANCE_REPORT](M1_ACCEPTANCE_REPORT.md)。真实试点及明确阻碍见 [M1_SG_SOURCE_TRIAL_PLAN](M1_SG_SOURCE_TRIAL_PLAN.md)。后续只等待本机试点审查，不自动推进 M2/M3 或桌面开发。
