# 任务 3 验收报告

完成日期：2026-10-10（Asia/Singapore）。在原项目内实现，没有重建企业数据库。

## 结论

已实现 Google Places New Text Search / Details、OSM、小范围 Overture 的统一来源接口，以及许可隔离、请求配额、预算、跨进程速率控制、来源统计、比较与 CLI。**Overture、OSM 已真实读取成功；Google 因未配置 API Key 未真实调用。** Google 的分页、掩码、错误、权限和配额通过离线 synthetic fixtures 验证，没有将模拟结果写入正式数据库。

最终自动化测试 **54 项全部通过，包含原有 16 项**；`uv pip check` 检查 26 个已安装包，均兼容。Windows 实际环境 Python 3.14.5，原依赖继续复用，没有引入 Google SDK、付费 AI、GUI 或云服务。原 11 张业务表与任务开始前的 SQLite 备份逐行一致，完整性检查 `ok`。

## 真实采集结果

| 来源 | 本次成功查询结果 | 行业候选 | 人工确认 | 持久化位置 |
|---|---|---:|---:|---|
| Overture | 有限读取 1,000 条；全部在行政多边形外，处理 0 条 | 0（本次有限读取） | 0 | 原库；未新增企业 |
| OSM | 每次返回 74 个要素，27 个代表点在行政区内，47 个在外 | 1；其余 26 条行业未明确 | 0 | 独立 ODbL 库，27 条要素 |
| Google | 未调用，缺少 `GOOGLE_MAPS_API_KEY` | 未评估 | 未评估 | 0 个真实 Google IDs |

Overture 实测 run `e737756f-36f0-4b3f-9862-7a656a6d9231`：版本 `2026-09-23.1`，读取上限 1,000，状态 `limited`，9.481 秒。排序偏差使前 1,000 条全部位于 bbox 内但在正式边界外；这不能用于推断整个地区的企业覆盖或行业数量。

OSM 首次成功 run `b2da27a5-4f61-49ce-8e7c-e4f479d2c127`：数据快照 `2026-10-10T04:14:06Z`，1 请求，25.465 秒；新增独立来源要素 27 条。相同范围复采 run `69458b85-53eb-47b5-834b-db10d63a2c87`：快照 `2026-10-10T04:18:04Z`，1 请求，17.352 秒；**新增 0，已有来源 ID 27**，要素表仍为 27 条。未把 node / way / relation 当作已经核实的独立法人。

新目标地点为 [Macro Dimension Concrete](https://www.openstreetmap.org/node/12484115133)，OSM ID `node/12484115133`。来源 tags 为 `man_made=works`、`product=concrete`、`name=Macro Dimension Concrete`、`addr:housenumber=Lot 296`。映射为混凝土生产设施，行业规则分 100、P1；证据为具体产品分类、名称中的 concrete、生产角色。没有网站、电话或邮箱；没有设备、规模或采购需求信息。OSM 要素更新时间是 `2025-01-08T09:59:50Z`，本次发现时间不能替代它。行业高分不表示企业存在或采购需求已核实。© OpenStreetMap contributors，ODbL 1.0；见 [许可说明](https://www.openstreetmap.org/copyright)。

新候选来自**独立 OSM 的产品标签证据**。在已保留的 5 家 Overture 企业中未观察到名称与官网域名同时一致的记录；不能据此断定完整 Overture 数据中不存在它。跨源比较的参考集合只有已保留企业，现有数据不足以估计整个地区的来源召回率。

## 与任务 2 比较

| 指标 | 任务 2 | 任务 3 |
|---|---|---|
| Overture 完整基线 | 行政边界内 95,224；4/4 分块自然完成 | 原基线与扫描状态完整保留；本次另做限量接口验证 |
| Overture 行业候选 | 6（其中 1 条仅复核） | 原结果保留；本次 1,000 条读取未命中 |
| 正式企业 / 来源 | 5 / 5 | 5 / 5，逐行不变 |
| 原正式库待复核 | 6 | 6，逐行不变 |
| OSM 独立要素 | 无 | 27；1 条目标候选，26 条工业信息不足 |
| OSM 人工复核入口 | 无 | 27 条可查看原始证据；均为 unknown，其中目标候选 1 条 |
| 已确认相关 / 存在 | 0 / 0 | 0 / 0 |
| 自动去重 | 来源 ID 幂等、保守企业合并 | OSM 真复采 27 重复、0 新增；跨来源不自动合并 |
| 来源对比 | Overture 单源 | Overture 与 OSM 可依法比较；Google 实体比较未执行 |

历史基线 job 为 `0be78cad-cea6-4f55-ac5f-1bf36f576d95`。本阶段没有再次完整遍历 95,224 条；比较报告载入该固定版本的历史覆盖证据。OSM `exhaustive_selected_query=true` 仅表示此次所选标签的矩形查询返回完整，`full_administrative_coverage=false`。ways/relations 用 bbox 中心作为代表点；是否整个设施在行政区内仍未知。

原 5 家最新历史行业置信度仍为 46、58、68、83、85，旧企业表中的 4 个 42 分未改写。新增同义词、RMC/readymix、cementitious materials、马来语扩展以及生产设备企业排除词；制造、贸易、承包、装修及零售继续使用可解释角色/排除规则。规则哈希随配置改变。最终配置对已保存的 **27 条真实 OSM 数据离线回放**，仍为 1 候选、0 规则待定、0 排除；回放没有调用 API 或改写原始记录。哈希见验收证据 JSON。

没有可靠人工标签，Precision、Recall、误判和漏判数量仍不可计算；数量增加不能证明准确率提高。

## 配额、费用与网络错误

累计账本：Google **0** HTTP 请求；OSM **8** 尝试（2 成功、5 HTTP 失败、1 网络失败，分布于两天，每天均未超过 5）；Overture **1 次逻辑 Arrow 提取**，内部 S3 GET 次数未量测。估算 API 费用合计 **USD 0**。缺少 Google Key 的停止发生在配额预留和网络调用之前。

Private.coffee 曾返回 HTTP 500，备用 `maps.mail.ru` 间歇返回 504；首次沙盒尝试受网络限制，一次早期 HTTP 失败仅记录通用错误代码。程序没有把失败当作零命中或完整覆盖。达到当日上限后停止，日期窗口以 UTC 计算；第二天在同样低配额下获得真实 OSM 数据。

默认 Google：每次最多 3 请求、每天 10、每月 USD 1；CLI 搜索默认收紧到每次 1 请求，0 自动重试。每次发送前事务性预留，失败、重试和崩溃未完成的预留保守占用费用；共享时隙在 SQLite 内分配，多个进程也受间隔控制。Google 字段档费用与限制见 [TASK3_LICENSE_REVIEW.md](TASK3_LICENSE_REVIEW.md)。应用账本不能控制同一 Google 账户中其他应用的消费。

## 数据安全与迁移

备份：`data/backups/task3_pre_0003_20261009_200552.sqlite3`；自动迁移另保存 `pre_migrate_20261009_201220_456c5d8a.sqlite3` 与 `pre_migrate_20261010_121238_a74311bb.sqlite3`，均检查完整性。

正式库 `0002 → 0003 → 0004`：新增 `provider_runs`、`provider_usage`、`provider_identifiers`，随后添加共享请求时隙。原 11 张业务表完整保留，包含 5 企业、5 地点、5 来源、6 复核、22 历史行业评估、3 扫描任务、12 分块，人工操作为 0。OSM 新库使用单独 Alembic `osm0001`，包含要素、规则评估；拒绝将其他已有业务数据库当成 OSM 库。

硬策略拦截 Google 内容进入正式库、旧 collect/scan、CSV、评估及复核队列；Google ID 不关联公司。只持久化系统自己的任务参数/统计与允许的标识。OSM 不进入正式企业表。字段策略可收紧，部分字段配置会整条拒绝全记录写入，不静默保存被禁字段；没有自动清理或改写旧数据。原 CSV 公式注入防护保留。真实企业内部复核 CSV 导出 **5 条**，销售合规模式 **0 条**（未具备人工行业及存在双重确认）。

## 测试与质量报告

实际执行：最终交付测试 `python -m pytest -q --basetemp .pytest-tmp/task3-delivery-tests --junitxml data/diagnostics/task3_pytest.xml --tb=short`，**54 项通过，失败 0、错误 0**。JUnit XML 已保存；此前完整运行亦为 54 passed（9.69 秒）。覆盖原 16 项，以及配置兼容、存储策略不可放宽、Google 分页/截断/部分页面恢复、Details、各档 Field Mask、缺 Key、HTTP 403/429/500、异常正文及 Key 不泄露、单次/每日/月预算、共享速率时隙、OSM 标签转换/缺字段/独立迁移、真实来源结构的幂等、跨来源保守匹配、未知覆盖不可当作零重合、字段策略与旧入口、未知真实性及商业价值不打分。新增测试使用 synthetic fixtures 和独立临时库。

`scripts/verify_task3.py` 实际执行并保存 `data/diagnostics/task3_acceptance_evidence.json`，11 原表比较全部 `identical=true`，`PRAGMA integrity_check=ok`、版本 `0004`、正式库非 Overture 来源 0、Google IDs 0。依赖检查改用 uv，因为托管虚拟环境未安装 pip；26 包兼容，CLI 已实际启动、搜索、查看策略/费用/详情及导出。

数据报告：`task3_quality.json` 为原企业库；`task3_osm_odbl_quality.json` 为独立 ODbL 数据（27 条未人工确认，真实性和商业价值指数 `null`）；`task3_acceptance_evidence.json` 汇总实际请求、固定基线、覆盖、来源对比和当前规则回放。OSM 原始 tags、字段出处、版本及更新日期在独立库可查。工业标签宽泛的 26 条维持未知行业状态，没有当成目标客户。源 run 日志在 `logs/source_<UUID>.json`。

独立审查返回了一项字段策略绕过问题，已用失败测试复现并修复。审查子任务之后因模型额度中断，未完成全量独立审查；其余为作者自行复查与回归测试，不能声称已完成独立第三方审核。

## 文件与运行

新增 `src/verdantrock_leads/multi_source/`：`types`、`config`、`policy`、`registry`、`http`、`usage`、`google_places`、`osm`、`overture`、`odbl_store`、`quality`、`service`、`cli`。新增 5 个 provider/关键词/标签 YAML、正式迁移 0003/0004、独立 OSM 迁移、`tests/test_task3.py`、离线验收脚本及许可报告。修改旧 `cli/config/storage/runner/scanning/rules`、行业词典、项目描述及 README。适配器可按导入路径扩展，新的永久存储来源还须审核并扩展许可/存储策略；不会默认为未知来源授予写库权限。

最简单的真实数据重试：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources search --provider osm --country MY --region "Kuala Lumpur" --max-records 100 --max-requests 1
```

不联网验证已有成果：

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources compare
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources osm-review --id node/12484115133
.\.venv\Scripts\python.exe scripts/verify_task3.py --output data/diagnostics/task3-next-check.json
```

Google Cloud 开通、计费、Key 限制、安全设置环境变量、英文/马来语查询、即时 Details、预算预估及人工复核命令见 [README.md](../../../README.md)。当前没有 Key，无法验收 Google 网络响应和账户实际账单；模拟测试不替代这两项验收。

## 局限与下一步

OSM 端点不稳定、工业产品标签不完整、代表点不等于设施轮廓；跨源识别只有少量保留企业且联系方式缺失，因此无法确认真实独有企业数或来源召回。OSM 复核入口现可查看证据，尚没有与正式企业复核操作自动合并；跨许可数据合并须先明确 ODbL 义务。Google 标准条款限制永久目录和某些衍生用途，当前只完成受限接口与安全边界。原托管 Python 启动偶尔打印解释器路径警告，但实际测试/CLI 成功；全新环境可按 README 的标准 Python 初始化。

建议先由业务人员核实 Macro Dimension Concrete 与原有 6 条复核事项；随后在许可允许的应用中完成 Google 小额连接验证。若评估其他商业企业数据服务，先确认长期保存、商用、导出、CRM 与逐字段来源权利，再以人工标签小样本比较。当前证据不足以推荐采购某一供应商。阶段已停止，没有启动定时调度、界面、全球扫描、云部署或 e-teams 对接。
