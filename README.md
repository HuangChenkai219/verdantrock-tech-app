# 绿磐科技企业线索采集引擎（任务 3）

Python CLI 核心程序。从 [Overture 官方 STAC](https://stac.overturemaps.org/catalog.json)发现版本，使用 PyArrow 对官方 Places Parquet 进行列投影和边界框过滤，再按 [geoBoundaries](https://www.geoboundaries.org/api.html) 行政区多边形过滤。行业规则、人工复核、质量评价、去重、持久化和任务执行分成独立模块。现已真实接通 Overture、OSM，并实现 Google Places New 适配器；Google 当前无 API Key，尚未真实调用。

## Windows PowerShell 初始化

在项目目录执行（Python 3.12 或更新的兼容版本）：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
verdantrock-leads init-db
pytest -q
```

现有 `data/leads.sqlite3` **不能删除或重置**。现在 `init-db` 自动通过 SQLite backup API 备份现有数据库、检查备份完整性后迁移；备份保存在 `data/backups/`。任务 3 使用增量迁移 `0003`、`0004`，OSM 使用独立数据库及 `osm0001` 迁移。

## 有限量真实采集与覆盖扫描

最快的真实数据连通测试：

```powershell
verdantrock-leads collect --country MY --region "Kuala Lumpur" --max-records 10 --max-scan-records 50000 --max-read-mb 128
```

这条命令有 50,000 条读取上限，**不能证明全区覆盖**。只预览、不写企业数据库：

```powershell
verdantrock-leads collect --country MY --region "Kuala Lumpur" --max-records 10 --max-scan-records 1000 --dry-run
```

完整覆盖需要分块扫描。首次运行可先限制块数，随后用返回的 job ID 恢复；只有数据源自然读完的块才算完成。

```powershell
verdantrock-leads scan --country MY --region "Kuala Lumpur" --grid-size 2 --max-tiles 1 --max-scan-per-tile 60000 --max-read-mb 128
verdantrock-leads scan --country MY --region "Kuala Lumpur" --job-id YOUR-JOB-ID --max-scan-per-tile 60000 --max-read-mb 128
verdantrock-leads coverage --job-id YOUR-JOB-ID
```

报告包含每块状态、尝试次数、边界内记录数、行政多边形已覆盖比例及未完成矩形。分块 bbox 可在边缘重复读少量地点；进入处理流程前按半开区间分配唯一分块。达到单块读取上限会标记 `partial`，恢复时重读该块并依赖来源 ID 幂等处理。`--max-read-mb` 限制解码后的 Arrow 字节，不等于精确网络传输上限。日志为 `logs/scan-<job-id>.log`。

## 行业规则和人工复核

`config/industries.yaml` 定义英文、马来语、中文同义词及排除词；`taxonomy_map.yaml` 把 Overture v2 的 `taxonomy`、`basic_category` 映射为具体/泛类信号；`roles.yaml` 识别生产商、经销商、承包商和零售商；`scoring.yaml` 设置行业证据权重。含糊或冲突证据进入复核队列，名称相似不自动合并。来源评分代表行业匹配，独立的质量模块评价身份、地理、联系完整性、来源、更新时间和人工状态；商业价值评分保留空值。

```powershell
verdantrock-leads review list --status open
verdantrock-leads review show --id REVIEW-ID
verdantrock-leads review decide --id REVIEW-ID --action relevant --actor "张三" --reason "公开产品页显示商品混凝土生产" --evidence-url "https://example.com/plant" --expected-status open
verdantrock-leads review decide --id REVIEW-ID --action irrelevant --actor "张三" --reason "企业仅提供修补施工服务" --expected-status open
verdantrock-leads review decide --id REVIEW-ID --action defer --actor "张三" --reason "资料不足" --expected-status open
verdantrock-leads review verify --id REVIEW-ID --dimension existence --value confirmed --actor "张三" --reason "查到公开企业登记" --expected-status confirmed_related
verdantrock-leads review note --id REVIEW-ID --actor "张三" --reason "补充公开信息" --evidence-url "https://example.com/source" --evidence-note "网页显示主营产品"
verdantrock-leads review undo --id REVIEW-ID --actor "张三" --reason "前次判断有误" --target-action-id ACTION-ID
verdantrock-leads review export --output exports\pending-review.csv --status open
verdantrock-leads review import --input exports\completed-review.csv
```

CSV 导入需要稳定 `review_id`、唯一 `operation_id`、`action`、`actor`、`review_reason` 和 `expected_status`；重复或状态冲突会使整批事务回滚。`industry_relevance`、`existence`、`contact`、`purchase_need` 四项独立。确认行业相关**不会**自动确认企业存在、联系方式或采购需求。

## 质量、样本及导出

```powershell
verdantrock-leads quality --output data\diagnostics\quality.json
verdantrock-leads sample build --audit-jsonl data\diagnostics\task1_samples.jsonl --output evaluation\new_review_sample.csv
verdantrock-leads sample evaluate --input evaluation\task2_review_sample.csv
verdantrock-leads export --output exports\review-leads.csv --mode review --min-score 0
verdantrock-leads export --output exports\sales-eligible.csv --mode sales --min-score 0
verdantrock-leads results --limit 10
verdantrock-leads logs --run-id RUN-ID
```

`sample build` 从真实 Overture 审计中抽取稳定 ID 的行业正例、关键词未命中、分类不明和高相似度疑似重复记录。人工填写 `human_label`、`label_evidence`、`reviewer` 后再评估。未形成完整可靠标签时，精确率、召回率、误判和漏判显示 `null`。不要用模拟数据填写正式标准答案。

`--mode review` 供内部核查，`--mode sales` 需要来源许可明确、人工确认行业相关且人工确认企业存在；目前没有任何企业达到销售导出条件。CSV 输出对公式前缀进行转义，不会覆盖已有文件，除非显式指定 `--overwrite`。

## 来源与局限

当前测试固定到 Overture `2026-09-23.1`，Places v2 已移除 `categories`；程序读取 `taxonomy` 和 `basic_category`，保留来源 ID、版本、每条 `sources` 元数据、许可和更新时间。Overture Places 可能包含错误、过时和重复地点，`confidence` 只描述地点存在信号。geoBoundaries 对本次马来西亚 ADM1 图层实际返回 **ODbL 1.0**，不同于 gbOpen 页面的一般许可描述；对外分发边界筛选数据库前应单独审查边界许可。来源许可未知的数据不会进入销售导出。

详细基线见 [TASK2_DIAGNOSTIC.md](TASK2_DIAGNOSTIC.md)，本阶段实际结果见 [TASK2_ACCEPTANCE_REPORT.md](TASK2_ACCEPTANCE_REPORT.md)，逐企业质量说明见 [TASK2_QUALITY_REPORT.md](TASK2_QUALITY_REPORT.md)。默认正式数据库、日志、导出分别位于 `data/`、`logs/`、`exports/`，均与测试及样本数据分开。


## 任务 3：多数据源操作（PowerShell）

已有虚拟环境可直接使用下面的 Python 路径，无需重新创建。当前托管环境由 uv 安装依赖，没有 pip 模块；可用 `uv pip check --python .\.venv\Scripts\python.exe --cache-dir .uv-cache` 检查依赖。全新标准 Python 虚拟环境可使用前面的 pip 初始化步骤。

```powershell
# 升级：自动备份现有库再迁移，不重建企业数据
.\.venv\Scripts\python.exe -m verdantrock_leads.cli init-db

# 可用来源、当前启用来源
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources list
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources list --enabled-only

# 最简单的真实 OSM 测试；服务可能返回 500/504，失败也消耗请求配额
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources search --provider osm --country MY --region "Kuala Lumpur" --max-records 100 --max-requests 1

# 有限量 Overture 接口验证；读取顺序可能使这批地点全部处于行政边界外
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources search --provider overture --country MY --region "Kuala Lumpur" --max-records 1000 --max-requests 1

# 查看统计、费用、已保留数据的跨来源对比（compare 不发网络请求）
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources stats
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources usage
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources compare

# OSM 证据与独立质量报告；不得将 ODbL 库直接并入正式企业库
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources osm-review --id node/12484115133
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources osm-quality --output data/diagnostics/osm-quality-next.json

# 字段许可检查与调用前估算（不调用 Google）
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources policy --provider google_places --field company_name --destination central
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources policy --provider google_places --field source_record_id --destination identifiers
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources estimate --operation search --profile contacts --requests 3

# 离线回归测试；每次使用新的临时目录，避免清理旧测试成果
.\.venv\Scripts\python.exe -m pytest -q --basetemp ".pytest-tmp/manual-$([guid]::NewGuid().ToString('N'))"
.\.venv\Scripts\python.exe scripts/verify_task3.py --output data/diagnostics/task3-verification-next.json
```

来源配置为 `providers.yaml`、`provider_limits.yaml`、`provider_field_policies.yaml`，关键词为 `provider_keywords.yaml`，OSM 标签为 `osm_tags.yaml`。适配器通过配置中的 Python 导入路径载入。来源启停、国家、地区、优先级、端点和限制均独立配置；国家或地区须同时在旧国家/地区配置中存在。未审查的来源不允许自动入库。原配置缺少新文件时仍可运行；新 sources 命令使用项目默认文件补齐。

Google 默认关闭，可在 YAML 中启用，或用 `--enable-once` 显式启用单次任务。开启 Google Cloud 项目、关联计费账户、启用 **Places API (New)**、创建并限制 API Key，请按 [官方设置指南](https://developers.google.com/maps/documentation/places/web-service/get-api-key)。服务器端 Key 应限制到该 API，并在适用时限制可信服务器出口 IP；Cloud Console 配额和预算告警仍需设置。本地预算只涵盖本程序账本。

只在当前 PowerShell 会话中设置 Key，输入不会写入命令历史或配置文件：

```powershell
$task3KeySecure = Read-Host "Google Places API Key" -AsSecureString
$env:GOOGLE_MAPS_API_KEY = [System.Net.NetworkCredential]::new('', $task3KeySecure).Password

# IDs-only 连接测试；最多一次请求
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-test --enable-once --max-requests 1

# 单个英语查询，最多一页；默认仅请求 IDs
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources search --provider google_places --enable-once --country MY --region "Kuala Lumpur" --query "ready mix concrete" --profile ids --max-pages 1 --max-records 20 --max-requests 1

# 配置内马来语关键词；只使用区域偏向时，要明确范围并非严格限制
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources search --provider google_places --enable-once --language ms --geo-mode bias --max-pages 1 --max-requests 1

# Details 诊断；无 places. 掩码前缀，仅输出统计，不打印原始详情
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources details --enable-once --place-id "REAL_PLACE_ID" --profile ids --max-requests 1

Remove-Item Env:GOOGLE_MAPS_API_KEY
Remove-Variable task3KeySecure
```

`discovery` 与 `contacts` profile 会分别提高费用等级；仅在明确需要临时字段时使用。CLI 不显示 Google 企业详情，也不执行 Google 行业打分或实体比较。后续合规即时展示可以使用 Python `GooglePlaces.details()` 的临时 DTO，并承担 Google Maps 标志及第三方署名要求。Key 不足以授权永久客户目录或衍生分析；详见 [TASK3_LICENSE_REVIEW.md](TASK3_LICENSE_REVIEW.md)。

单次/每日请求配额、月预算在 SQLite 中先预留再调用，跨进程共享；日/月窗口按 UTC。失败及重试不返还预算估计。请求速率也通过共享时隙控制；退出或崩溃留下的 reserved 记录保守占用配额。分页遇到配额中止仍可保留已取得的合法 IDs，并标明未完成。价格为 2026-10-09 官方付费档快照，不扣减可能存在的免费额度。

`max-records` 对 OSM 限制处理记录数，网络响应另由 8 MB 上限控制；它不是服务端全世界下载。OSM 方式只覆盖所选标签；ways/relations 用包围框中心作为代表点，不能据此声称整个设施位于行政区内。Overture 的统计请求单位是一次逻辑 Arrow 提取，内部 S3 GET 次数未量测。Google 排序搜索、OSM 标签查询、Overture 完整扫描的覆盖含义不同。

当前验收见 [TASK3_ACCEPTANCE_REPORT.md](TASK3_ACCEPTANCE_REPORT.md)。真实结果与 synthetic Pytest fixtures 分离；原有人工复核与销售导出操作仍保持独立的行业、存在、联系与采购需求状态。
