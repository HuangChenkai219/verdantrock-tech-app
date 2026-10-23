# 线索采集模块（Lead Collection）

## 职责

从外部来源采集企业地点，完成标准化、行业分类、去重、评分，写入本地库，并提供人工复核、导出与受控对外投影。

## 入口与关键符号

| 位置 | 符号 | 作用 |
| --- | --- | --- |
| `src/verdantrock_leads/lead_collection/service.py` | `LeadCollectionService` | 查询、详情、复核、关系、投影的统一服务 |
| `src/verdantrock_leads/runner.py` | `run()` | 单次采集主流程（边界 → iter_places → classify → persist） |
| `src/verdantrock_leads/scanning.py` | `scan_region()`、`build_tiles()`、`coverage_report()` | 分块扫描与覆盖报告 |
| `src/verdantrock_leads/cleaning.py` | `normalize_name()`、`website_domain()`、`normalize_match_text()` | 标准化 |
| `src/verdantrock_leads/scoring.py` | `score_evidence()` | 行业匹配评分 |
| `src/verdantrock_leads/dedupe.py` | `decide()` | 去重决策 |
| `src/verdantrock_leads/storage.py` | `persist()`、`add_review()`、`record_assessment()` | 事务写入 |
| `src/verdantrock_leads/multi_source/service.py` | `search_source()`、`compare_sources()` | 多来源检索 |
| `src/verdantrock_leads/b2b_sources/acra/*` | `ACRAAdapter`、batch | ACRA 批量与版本绑定 |
| `src/verdantrock_leads/enrichment/*` | `EnrichmentService` | 企业资料补充 |

## 处理顺序（已确认）

1. 采集：`provider.iter_places(...)` 产出 `PlaceRecord`。
2. 行政边界过滤：`boundary.contains(lon, lat)`。
3. 分类 + 评分：`classify(...)` → `MatchResult`（含 `match_score`、`status`、`role`）。
4. 写评估：`record_assessment(...)`。
5. 低分/弱证据 → `add_review(...)`。
6. 否则 `persist(...)` → `dedupe.decide` → `same_source` / `merge` / `review` / `new`。
7. `review` 决策 → `add_review`。

## 数据

- 主表：`companies`、`business_locations`、`source_records`、`review_queue`、`industry_assessments`、`scan_jobs`、`scan_tiles`（见 `src/verdantrock_leads/models.py`）。
- 幂等：`source_records` 唯一约束 `(source_provider, source_record_id)`。
- 库：`data/leads.sqlite3`（主）、`data/osm_leads.sqlite3`（ODbL）、`data/acra_tasks.sqlite3`。

## 边界与状态

- 真实采集默认关闭（`real_network_enabled=False`）；需明确授权。
- 来源许可与字段策略在写入前校验（`multi_source/policy.py` 的 `require_central` / `require_fields`）。
- 评分只代表行业匹配，不等同企业真实性或商业价值。
- 部分能力（地图、关系申请、来源诊断、纯规划）有单独开关与未接线项，以 `docs/coverage/features.json` 为准。
