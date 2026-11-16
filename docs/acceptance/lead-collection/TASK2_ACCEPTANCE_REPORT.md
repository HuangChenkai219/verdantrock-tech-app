# 任务 2 验收报告（2026-10-09）

## 结论与真实数据

本阶段在原项目中完成行业识别、行政区分块覆盖、人工复核和独立质量评价。实际读取 Overture Places `2026-09-23.1` 与 geoBoundaries `MYS-ADM1-15666254`；最终规则的 2×2 分块任务 `0be78cad-cea6-4f55-ac5f-1bf36f576d95` 自然读完时，行政区多边形覆盖率为 **100%**，未完成范围为空。4 块共读取 bbox 记录 132,210 次（边界附近可能重复读取）；分块归属和行政边界过滤后为 **95,224 条地点**，与独立全框审计精确一致。4 块错误记录均为 0。完成的含义仅是本次 Overture 版本和边界下的读取范围完整，不代表地图收录了所有现实企业。

新规则在 95,224 条地点中保留 **6 条潜在线索/复核候选**：4 条命中任务 1 的来源 ID，1 条由本阶段首次全区扫描新入库（`Buildcon Concrete Matrade Plant`），1 条证据较弱的 `SegiNiaga Trading Precast` 只进入复核队列，其 `Trading` 被识别为经销角色而非生产商。另有 2 条被明确排除：`K and L Concrete Repair Sdn Bhd`（修补服务）和 `Concrete Imprint Empire`（压印服务）。这两条是规则排除判断，仍需人核实才可称为事实上的误判。正式数据库现有 **5 家企业、5 条来源记录、6 条开放复核事项**；人工确认行业相关、企业存在、联系方式、采购需求均为 **0**。不应将 6 条候选称为 6 家已验证客户。

## 任务 1 与任务 2 对照

| 指标 | 任务 1 | 任务 2 实测 |
|---|---:|---:|
| Overture 版本 | `2026-09-23.1` | 同版本，固定到扫描任务 |
| 扫描范围 | 单个全区 bbox，前 50,000 条即停止 | 2×2 行政多边形分块，4/4 自然读完 |
| bbox 候选读取 | 50,000 | 132,210 次；独立全框去重读取为 132,173 |
| 边界内地点 | 27,315 | 95,224 |
| 行业初筛/复核候选 | 4 | 6（其中 1 条仅复核，不入企业表） |
| 正式企业表 | 4 | 5（新增 1 家） |
| 开放人工复核 | 4 | 6（新增 2 条） |
| 已人工确认相关 | 0 | 0 |
| 本次相同来源重复 | 第二次任务 4 | 首次全区分块 4；最终规则复扫 5；单框复跑 4 |
| 分数 | 原 4 家均 42 | 原 4 家旧分仍为 42；独立新规则行业置信度为 46、58、68、85；新企业为 83 |

新增企业来自**覆盖范围扩大**：旧任务的 50,000 条上限只覆盖行政区内 27,315/95,224 条地点；本次读到了后续记录。新增数本身不能证明识别精确率提高。新规则还把 `Concrete Repair` 和 `Concrete Imprint` 从候选中排除，并新增弱证据复核入口。分数变化来自可配置证据权重和生产商/承包商冲突惩罚，**不是商业价值评分**；例如 83 分但证据不完整的记录仍处于 `review`。

## 任务 1 诊断与可复现性

完整诊断见 [TASK2_DIAGNOSTIC.md](TASK2_DIAGNOSTIC.md)，机器可读计数为 `data/diagnostics/task1_audit.json`，真实记录抽样为 `data/diagnostics/task1_samples.jsonl`。复现命令：

```powershell
.\.venv\Scripts\python.exe scripts\audit_task1.py --release 2026-09-23.1
```

冻结的旧规则放在 `config/baselines/`，不会随任务 2 修改。旧上限只读到 bbox 的约 37.8%，只触及行政区内地点的约 28.7%；前 50,000 条落在 4×4 诊断网格的 10 格，完整读取覆盖 16 格，因此存在明显读取顺序/空间偏差。边界内 3,239 条同时缺少 `taxonomy` 与 `basic_category`，其中 **3,238 条**未命中旧规则，另 1 条凭名称命中；不能把这 3,238 条都说成因缺分类而遗漏的客户。旧规则 95,217 条未匹配，91,979 条虽有分类仍未匹配；同样不能把大多数明显非目标地点算作漏检。名称非 ASCII 的记录有 7,597 条，存在语言与字符标准化风险。旧规则完整扫描会得到 7 条候选，其中 2 条为上述需排除服务，另外还有命名变体和分类冲突。

## 行业识别、数据质量和样本

规则现在使用英文、马来语、中文同义词及常见变体，对正向/排除词分别处理；Overture v2 `taxonomy` 和 `basic_category` 映射为具体行业或宽泛角色，结合名称中的工厂、供应、施工及零售信号。`ready_mix_concrete_supplier` 映射为经销角色，产品词 `Precast` 本身不再被当作生产商证据。`SegiNiaga Trading Precast` 在最终规则下为 **35 分、经销角色、P3、待复核**。证据、排除原因及包含引擎版本的规则哈希记录在 `industry_assessments` 和扫描日志中；两条排除证据也可在 `evaluation/task2_review_sample.csv` 查看。保守策略使生产商名称与承包商分类相冲突时进入复核，不自动确认为生产企业。人工复核没有编造设备、规模或采购信息。

`data/diagnostics/task2_quality.json` 及 [TASK2_QUALITY_REPORT.md](TASK2_QUALITY_REPORT.md) 是正式库的质量报告：5 家的行业匹配置信度为 46、58、68、83、85；身份识别置信度为 45–60；地理信息完整度为 80–100；联系方式观测完整度为 0 或 33，缺失字段单独列出并标为“未观测”；来源可信度为 60；来源更新时间在本次阈值下的新鲜度为 100。真实性置信指数为 49–65，证据权重覆盖 80/100；该指数不等于企业真实存在的人工证明。商业价值分数为 `null`。当前 5 家来源许可均能识别，但全部缺少人工行业和企业存在双重确认，因此**销售模式导出 0 条**。内部复核模式导出 5 条，待复核 CSV 导出 6 条。

从真实审计抽取 **32 条稳定 ID 样本**：31 条行业样本（旧候选 7、相关词未命中 10、模糊分类 7、缺分类 7）和 1 对高相似度疑似重复。现有人工可靠标签 **0**，因此 Precision、Recall、误判数、漏判数均为 `null`；规则 `review` 占行业样本 4/31。样本保留在 `evaluation/task2_review_sample.csv`，待人工填入判断、证据和操作人后才能作为回归基准。没有把 AI 或名称推测伪装成人工标准答案。

## 人工复核工作流

CLI 支持列表、详情及来源证据、确认相关/不相关/暂缓、四项独立核实、公开证据备注、撤销最新操作、CSV 导出/导入。详情同时展示首次发现时的 `original_evidence` 和当前规则哈希下的 `industry_assessment`；两者不一致时应以版本化评估判断当前规则，原始证据作为历史快照保留。操作记录含唯一操作 ID、操作者、原因、时间、状态前后值、证据 URL/说明；导入验证稳定 review ID、重复操作和预期状态，冲突事务回滚。人工确认行业相关不会自动确认企业存在、联系方式或采购需求。

在**正式数据库的隔离副本**上执行了 `scripts/smoke_review_cli.py`：`review show`、`decide relevant`、`verify existence`、`undo`、`review export`、`review import` 均成功，重复 CSV 导入被拒绝。原库 `review_actions` 仍为 0，没有擅自替用户对真实企业作人工判断。

PowerShell 常用命令：

```powershell
verdantrock-leads review list --status open
verdantrock-leads review show --id REVIEW-ID
verdantrock-leads review decide --id REVIEW-ID --action relevant --actor "复核人" --reason "公开证据显示混凝土生产" --evidence-url "https://example.com/source" --expected-status open
verdantrock-leads review verify --id REVIEW-ID --dimension existence --value confirmed --actor "复核人" --reason "公开登记核实"
verdantrock-leads review undo --id REVIEW-ID --actor "复核人" --reason "前次判断有误" --target-action-id ACTION-ID
verdantrock-leads review export --output exports\pending-review.csv --status open
verdantrock-leads review import --input exports\completed-review.csv
verdantrock-leads quality --output data\diagnostics\quality-next.json
```

其他 `irrelevant`、`defer`、`note` 和四项核实示例见 [README.md](../../../README.md)。

## 迁移、文件与测试

项目目录结构：`src/verdantrock_leads/`（可复用业务层与 CLI）、`config/`（YAML 与冻结基线）、`migrations/versions/`（Alembic）、`scripts/`（审计及隔离 CLI 烟测）、`tests/`（离线自动化测试）、`evaluation/`（真实未标注样本）、`data/`（正式 SQLite、备份和诊断 JSON）、`logs/`（任务日志）、`exports/`（内部核查 CSV）。未创建界面或云端组件。

原库迁移前由 SQLite backup API 保存为 `data/backups/leads-before-task2-20261009-181616.sqlite3`，副本及升级后正式库 `PRAGMA integrity_check` 均为 `ok`。Alembic 从 `0001` 升至 `0002`；新增来源元数据列及 `company_verifications`、`review_actions`、`industry_assessments`、`scan_jobs`、`scan_tiles`，没有重建或覆盖原 6 张核心表。原 4 家企业与 4 条来源 ID 均仍存在，原 4 家 `match_score=42` 不变。任务 2 额外运行了有上限的真实复采，任务 ID `35d7d4fe-a52c-4247-a827-b95690b9ff6d`：读取 50,000 条，候选 4，新增 0，重复来源 4，错误 0，耗时 126.123 秒。最终规则分块任务的覆盖 JSON 为 `data/diagnostics/task2_coverage.json`，日志为 `logs/scan-0be78cad-cea6-4f55-ac5f-1bf36f576d95.log`；再恢复已完成任务，4 块的 `attempts` 仍全为 1，未无意义重读。数据库中保留 3 个不同规则哈希的扫描任务，便于比较迭代，不把规则修改后的重扫当作同一任务的重复扫描。

修改：`classifier.py`、`cleaning.py`、`config.py`、`models.py`、`providers.py`、`runner.py`、`scoring.py`、`storage.py`、`cli.py`、现有 YAML；新增 `scanning.py`、`review.py`、`quality.py`、`evaluation.py`、`rules.py`、`config/roles.yaml`、`config/taxonomy_map.yaml`、Alembic `0002`、诊断脚本、CLI 烟测脚本、32 条真实样本与 `tests/test_task2.py`。原项目路径及六张核心表继续使用。导出文件为 `exports/task2-review-queue.csv`（6 条）、`exports/task2-review-leads.csv`（5 条）和 `exports/task2-sales-eligible.csv`（0 条）。

Windows Python 3.14.5 虚拟环境中，依赖已安装，CLI 可启动。`pytest -q --basetemp=.pytest-tmp` **16 项通过**，包括原任务 1 测试、全新迁移、行业多语言与排除、分块暂停/恢复/幂等、上限不算完成、模糊去重保守处理、复核撤销与导入冲突、未知许可导出门槛、样本指标规则。真实 Overture、边界、数据库、导出和 CLI 烟测均已实际执行。`data/`、`logs/`、`exports/` 下的真实成果与离线测试临时库分离。

## 许可、局限与后续建议

Overture `sources[]` 逐条保留 dataset、license、update_time、record_id 等来源信息。此次行政区内记录的首来源许可为 CDLA-Permissive-2.0 91,361、Apache-2.0 3,371、CC0-1.0 492；未来若来源未知会标记并阻止销售导出。geoBoundaries 该图层 API 实际返回 **ODbL 1.0**，而 gbOpen 通用页面描述 CC BY；本项目记录实际图层许可及边界 ID，对外共享或构建衍生数据库前应审查其义务。本阶段没有官网批量爬取或 Google Maps 抓取。参考：[Overture Places 指南](https://docs.overturemaps.org/guides/places/)、[Places v2 字段](https://docs.overturemaps.org/schema/reference/places/place/)、[geoBoundaries API](https://www.geoboundaries.org/api.html)。

已知限制：地图地点不等于法人实体；行政区内现实工厂可能未被 Overture 收录；5 家记录均未人工核实；32 条样本未获人工标准答案，无法声明精确率或召回率改善；多语言词典仍可扩充。下一阶段应先由业务人员核实样本和 6 条复核事项，计算有标签评估指标，再依据误判/漏判扩充行业规则与合规数据源；暂不启动全球大规模搜索、桌面界面或企业管理系统正式同步。
