# 任务 1 验收报告（2026-10-09）

## 已完成

- 建立模块化 Python 采集引擎：独立的配置、地理边界、Overture 适配、分类评分、去重、SQLAlchemy 持久化、任务编排和 CLI。
- 从 Overture 官方 STAC 发现最新版本；通过官方 S3 GeoParquet 按边界框和必要列读取 Places v2 数据；通过 geoBoundaries 马来西亚 ADM1 多边形复筛。
- SQLite 六张核心表、Alembic 初始迁移、来源 ID 幂等写入、保守的模糊去重与复核队列。
- 六类可编辑 YAML 配置、任务日志、CSV 导出和 pytest 测试。数据/日志/导出目录与测试临时目录分开。

## 项目结构

- `src/verdantrock_leads/`：业务代码；`runner.py` 可供未来 FastAPI 服务层调用。
- `config/`：app、countries、regions、industries、search_rules、scoring 六类配置。
- `migrations/`：Alembic 版本化迁移。
- `tests/`：离线自动化测试。
- `data/`：真实 SQLite 数据库（未纳入版本控制）。
- `logs/`：每次运行日志（未纳入版本控制）。
- `exports/`：人工审核 CSV（未纳入版本控制）。

## 实际验收记录

| 检查 | 结果 |
|---|---|
| Windows Python 3.14 虚拟环境安装项目与测试依赖 | 成功；26 个包安装 |
| CLI 启动、Alembic `init-db` | 成功 |
| Pytest（最终检查） | 6 项通过，包括空库初始迁移和 CSV 公式注入防护 |
| 真实 Overture 版本/字段 | 读取 `2026-09-23.1`，Places v2 的 `taxonomy`、`basic_category` |
| 第一次真实采集 | 扫描 50,000 条 bbox 候选，22,685 条位于行政边界外，4 条行业初筛通过、4 条新企业、4 条待复核、0 错误 |
| 重复运行相同任务 | 新企业 0、重复来源记录 4、错误 0 |
| 日志与资源上限复验 | 第三次相同任务新增 0、重复 4；日志记录 31,844,513 解码字节和任务耗时 |
| CSV 导出 | `exports/kl-leads.csv`，4 条未核实记录（导出阈值 40） |
| Dry Run | 不创建企业数据库；100 条和 10,000 条上限的真实读取均成功 |

第一次任务 ID：`69c62dc9-c05a-420e-82bf-46b35592e8e3`。第二次任务 ID：`1bbaa5fd-e2bb-43b9-aa61-f7bc9a5d2232`。日志复验任务 ID：`7bc2d6d6-5942-4976-ad8e-43a5fe20f307`。最终数据库为 4 个 companies、4 个 business_locations、4 个 source_records、4 个 review_queue 事项。

导出的四条名称分别为 Builcon Concrete, Kuchai Lama Plant；Ytl Batching Plant；Batching Plant TASEK CONCRETE Sdn Bhd；Unipati Concrete Sdn Bhd Sg Besi Plant。它们只是地图地点线索，不能据此认定公司法人、生产能力或采购意向。四条评分都是 42，状态为 `unverified`，需要人工核实。

## 已知限制与许可

- Overture 当前区域覆盖和行业分类不足以可靠识别所有目标企业。可解释规则刻意将单一名称信号保留在复核状态。
- `max_download_mb` 限制解码后的 Arrow 批次大小，并非精确网络流量上限。S3 远程 Parquet 的实际流量还受行组和网络协议影响。
- geoBoundaries API 对马来西亚 ADM1 返回的实际许可为 **Open Data Commons ODbL 1.0**，不同于其 gbOpen 一般 CC BY 4.0 描述。项目只在运行时读取该边界并记录许可、边界 ID 与 URL；对外分发边界筛选形成的数据集前，应评估署名与衍生数据库义务。
- 来源 `sources[].license` 如为空，则保存 NULL。联系方式缺失同样保存 NULL。未做官网抓取或联系人验证。
- 当前只有 SQLite 和 Overture 实际接通；PostgreSQL、其他数据源、企业管理系统接口、调度与桌面 UI 属下一阶段。

## 重新运行（PowerShell）

```powershell
.\.venv\Scripts\Activate.ps1
verdantrock-leads init-db
verdantrock-leads collect --country MY --region "Kuala Lumpur" --max-records 10 --max-scan-records 50000
verdantrock-leads export --output exports\kl-leads.csv --min-score 40
verdantrock-leads results --limit 3
pytest -q --basetemp=.pytest-tmp
```

## 下一阶段建议

先做人工核实工作流和来源质量标注，再考虑更多合规数据源、更多地区与当地语言规则，以及服务层接入。不要直接把当前未核实线索用于自动外联。
