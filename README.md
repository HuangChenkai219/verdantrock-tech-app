## Windows 日常开发

双击 [Windows 开发启动器](desktop/scripts/launch-windows-dev.cmd)，进入 `DEV_LOCAL`。首次建立合成测试工作区，后续复用。API、隔离会话和桌面窗口均通过检查后结束启动。三种运行模式、受信 Owner 启动边界和验收节奏见 [单人开发政策](docs/development/WINDOWS_DEVELOPMENT_POLICY.md)。下方为各阶段历史记录。

> ACRA官方CSV接收已接线；本轮真实封存/业务提交仍未授权。参见 [统一验收](docs/acceptance/lead-collection/ACRA_CSV_ACCEPTANCE.md)。历史开发启动：`./desktop/scripts/launch-acra-csv.ps1`。原D15/D17申请和已消耗证据不变，当前处理代码需重新审核绑定。

## 2026-10-25 D18：自主采集控制隔离开发版

[统一实施与验收](docs/acceptance/d-series/D18_ACCEPTANCE.md)｜[功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。已在原Worker和现有桌面接入多国家一键任务、独立自动调度、运行暂停/继续/停止、范围化离线委托、共享预算、紧急门禁及持久回执。Windows原生主流程与重启回读已取得证据，真实Provider和生产许可仍未开放；synthetic不计真实净新增。运行 `./desktop/scripts/launch-d18.ps1 -Role admin` 或 `-Role researcher` 恢复D18持久工作区，关闭窗口不停止后台。D17精确GET继续待独立批准，不因D18放行。以下为历史阶段记录。

## 2026-10-24 D17当前检查：停在真实GET审批边界

[D17统一报告](docs/acceptance/d-series/D17_ACCEPTANCE.md)｜[本轮预检](desktop/evidence/d17/preflight.json)。D15原申请SHA、URL、捕获与D16投影处理代码绑定一致；新的负责人批准、独立Windows联网许可和执行窗口尚未取得，can_execute=false。本轮真实GET/待审投影/封存/Worker提交均未发生，有效记录数未知，未进行Windows新数据回读。D14已消耗批准不复用；先获精确GET/待审保存批准，真实subject存在后再独立审封存与Worker。后续自主采集要求仍在目录，来源稳定后集中实施，不因本次准备检查授予生产权限。以下为历史时点记录。

## 2026-10-24 线索采集长期运行需求补充（仅登记）

[产品要求、架构澄清及集中实施安排](docs/product/LEAD_COLLECTION_DAILY_OPERATIONS.md)｜[当前路线图](docs/acceptance/platform/DEVELOPMENT_SEQUENCE_AND_NEXT_TASK.md)｜[唯一功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。日常目标为集中来源授权与RBAC范围内的自动/一键采集，无需员工每次向负责人申请；D13—D16单次请求仅为开发试运行模式。D16真实ACRA闭环仍优先，来源稳定后集中完善自主采集、任务控制与后台运行，统一Windows验收。本次只评估并登记，未开发这些新增能力、未新增联网或生产授权。以下为历史交付记录，不据其时点文字扩展当前权限。

当前D12（2026-10-23）：[统一实施与验收](docs/acceptance/d-series/D12_ACCEPTANCE.md)｜[ACRA接收桥技术说明](docs/acceptance/d-series/d12/ACRA_RECEPTION.md)。受控六步结果封存、既有审批/Worker/M1事务和Windows合成隔离重启回读已通过；没有新的真实采集或业务入库。原ACRA transport限制、正式三库和历史证据保持。当前协议、真实捕获宿主装配和独立外部授权仍待完成，can_execute=false。开发启动 `./desktop/scripts/launch-d12.ps1 -Role admin`，选择D12测试工作区 `0a5b5ed2-edfb-43e7-9c0f-fb2912e0efed`；不重复建库。以下为历史交付记录，不覆盖当前边界。

D11历史阶段（2026-10-23）：[统一实施与验收](docs/acceptance/d-series/D11_ACCEPTANCE.md)。D10唯一真实OSM尝试35秒超时、授权已消耗，无可验证响应/投影包/真实入库；D11已把持久回执接入Windows来源页面，禁止重试，补充未来阶段诊断。没有新外部请求。ACRA新观察为推荐路线，但受控接收桥和独立批准仍是前置门禁，详见报告及 `desktop/evidence/d11/next-trial-proposal.json`；不宣称SG第二来源或生产就绪。D11开发EXE与API只读查看方式见报告，正式发行继续待批准。以下为历史交付时点，不覆盖当前状态。

D10准备阶段（2026-10-23、首次真实尝试之前）结论：**READY_PENDING_EXTERNAL_APPROVAL**。已完成有界 OSM 包接收/既有审批与 Worker/独立 ODbL 事务的本地技术准备，以及 Windows 待批准界面与历史查询验证；当时没有执行新的外部采集，没有真实新加坡 OSM 入库或生产授权。详见 [D10统一报告](docs/acceptance/d-series/D10_ACCEPTANCE.md) 和 `docs/d10/SOURCE_LICENSE_REVIEW.md`；随后获准的一次真实尝试及超时见 [真实试运行结果](docs/acceptance/d-series/D10_REAL_TRIAL_RESULT.md)。原工作区 `9bb9baac-ea99-49d5-bf5a-73ed8f400d63` 继续保留。

## 最新阶段：D9 真实多来源适配与交叉核验（2026-10-22）

[统一实施与验收](docs/acceptance/d-series/D9_ACCEPTANCE.md)｜[唯一功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。阶段有限通过：历史真实ACRA通过Windows审批、Worker入库和重启回读；5条Overture/27条OSM真实MY历史资料完成待准入DTO适配，没有伪造SG第二来源或真实匹配。新增来源准备Tab和许可优先交叉核验；原许可/字段/ODbL/Sales边界保留，真实联网、收费与生产写入仍未授权。运行 `./desktop/scripts/launch-d9.ps1 -Role admin`，选择D9工作区 `3078ca80-8476-4c1c-b822-41707f007c39`；具体证据、阻碍与有限采集批准提案见报告。以下为历史记录，不覆盖本阶段边界。

## 最新阶段：D4 持久工作区、工作台与系统设置（2026-10-20）

[统一实施与验收](docs/acceptance/d-series/D4_ACCEPTANCE.md)｜[唯一功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。核心Windows隔离闭环通过，阶段有限通过；原D3资料可在合法新开发会话下恢复，Worker恢复时暂停，不重放历史任务。工作台读取真实分模块数据；个人资料、通知已读、会话撤销与管理员只读审计已接线。运行 `./desktop/scripts/launch-d4.ps1 -Role admin`，从“管理工作区”选择已有资料或创建新资料；关闭窗口不停止后台，通过该管理器停止所属服务。CRM CSV原生保存/取消受本机应用授权超时影响仍缺完整证据；未宣称全功能或生产就绪。Release继续Deferred / Pending Owner Approval，本轮停止待审。下文为历史交付记录。

## 历史阶段：D3 材料研发（2026-10-19）

[统一实施与验收](docs/acceptance/d-series/D3_ACCEPTANCE.md)｜[重要遗留](docs/acceptance/d-series/D3_OPEN_ISSUES.md)｜[功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。独立产品/项目、指标模板/配方/试验、受控文件版本、计划任务、成果及实际统计已形成Windows隔离核心闭环。启动 `./desktop/scripts/launch-d13.ps1 -Materials -Role admin`，创建新空研发副本；旧数据保留，原库继续运行与会话有效期限制见报告。文件原生上传、保存/取消与历史版本独立hash已验证；复杂预览、删除/回滚、科研判定和成果发布未接线。D2部分验收及原有问题保留，未授予生产身份，不开始新阶段或Release。

## 历史阶段：D2 客户管理（2026-10-19）

[统一验收](docs/acceptance/d-series/D2_ACCEPTANCE.md)｜[重要遗留](docs/acceptance/d-series/D2_OPEN_ISSUES.md)｜[生成覆盖矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。独立CRM客户/联系人、跟进、商机、统计与导出生成已完成Windows隔离闭环。双向线索关联正向目前仅后端fixture验证，历史7候选仍被准入阻断；本机CSV保存证据不完整，阶段为部分通过，不宣称生产就绪。启动 `./desktop/scripts/launch-d13.ps1 -Crm -Role admin` 创建空CRM新副本。正式三库/历史/原模板不变，无真实采集。当前停止待审，Release仍Deferred / Pending Owner Approval。下文为历史阶段记录。

## 最新阶段：D1.5 线索业务补齐（2026-10-18）

[统一实施验收](docs/acceptance/d-series/D1_5_ACCEPTANCE.md)｜[重要遗留](docs/acceptance/d-series/D1_5_OPEN_ISSUES.md)｜[生成覆盖矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。真实筛选排序、复核汇总、关系申请/审计/复核、来源诊断、纯规划、只读质量及工作台已按各自证据接入；质量正向样本/来源额度等仍部分或阻断，不宣称全功能或生产就绪。启动 `./desktop/scripts/launch-d13.ps1 -Experience -Role admin`。正式三库、历史7候选与原模板不变，真实Provider请求0。当前停止待审。历史同名D1.5发行已独立归Release，继续Deferred / Pending Owner Approval；下文为历史时点记录。

## 当前桌面阶段：D1.4-C Windows隔离闭环

C2任务控制与C3审批/离线发布交接已完成主要原生验收，见 [统一实施与验收](docs/acceptance/d-series/D1_4C_ACCEPTANCE.md)。开发启动：`./desktop/scripts/launch-d13.ps1 -ControlWrites -Role admin`。真实采集、生产授权与Sales正向准入未开放；Release仍Deferred / Pending Owner Approval。

# 绿磐科技企业线索采集引擎（任务 4 企业资料补充引擎）

> **D1.4-C1配置接线（2026-10-18，当前）**：[Windows隔离验收](docs/acceptance/d-series/D1_4C1_ACCEPTANCE.md)｜[实施](docs/acceptance/d-series/D1_4C1_IMPLEMENTATION.md)｜[API范围](docs/acceptance/d-series/D1_4C1_API_COVERAGE.md)｜[开发启动](desktop/README.md)。七类配置草稿已通过真实新增/编辑/重读、409/403、批量、历史及未生效反馈验证。正式三库、原模板、Worker计划/执行历史不变，无真实外部采集；保存不发布或授权。覆盖目录已同步，本轮停止等待审阅，不开始C2/C3或Release。以下为先前阶段记录。

> **D1.4-B恢复交付（2026-10-18，当前）**：[Windows隔离验收](docs/acceptance/d-series/D1_4B_ACCEPTANCE.md)｜[实施与安全边界](docs/acceptance/d-series/D1_4B_IMPLEMENTATION.md)｜[开发启动](desktop/README.md)｜[更新功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)。Review合规申请、历史/回执、下载和原生主动保存已形成真实闭环；Sales独立资格不足保持拒绝，reject/defer已补原生证据。65项Python、22项前端、8项Rust及实际EXE端到端通过；功能门禁见覆盖目录。保留既有未提交改动，正式三库和原模板不变，无真实外部采集。当前停止等待审阅，不启动C或Release。以下B在途/未启动文字保留其历史时点。

> **功能覆盖审计（2026-10-18，当前）**：[全量功能矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md)｜[逐控件CSV](docs/coverage/CONTROL_MATRIX.csv)｜[审计验收](docs/acceptance/platform/AUDIT_REPORT.md)｜[持续同步机制](docs/coverage/SYNC_PROCESS.md)。后续每个D1.4子任务和新模块必须更新唯一功能目录并执行 `./scripts/check-feature-coverage.ps1`。D1.3/A保留已验收范围；D1.4-B已有后端在途改动和测试记录，**桌面导出尚未接线、未取得原生验收**。本次完成覆盖审计后停止，不自动续做B/C。下方“B未启动”等为当时历史记录，不能覆盖此状态。Release仍 Deferred / Pending Owner Approval。

> **最新实现（2026-10-18）**：D1.4-A人工复核已完成Windows隔离闭环验收，见 [报告](docs/acceptance/d-series/D1_4A_ACCEPTANCE.md) 与 [开发启动](desktop/README.md)。仅开发副本可复核/撤销，正式数据与销售资格不变；D1.4-B未启动，D1.5 Release继续Deferred / Pending Owner Approval。下方D1.4“下一阶段”为该细分任务实施前的计划记录。

> **当前执行基准（2026-10-18，负责人调整）**：以 Windows 本地长期开发为主。D1.1/D1.2 外壳及 D1.3 隔离只读集成已完成技术验收；下一开发阶段为 D1.4 线索业务联调，随后完善采集、真实来源、地图、调度、配置与人工审核，再逐模块推进 CRM、材料研发、工作台和设置。每个模块先形成 Windows 本机业务闭环，持续沿用并优化 Workbuddy UI。**D1.5 正式打包和跨平台发行：Deferred / Pending Owner Approval**，移入 Release 阶段，未取消，也不阻挡业务开发。正式发行/部署须负责人明确批准；本次仅更新计划。下方 2026-10-17/16 为历史决定，冲突时以本节为准。

当前入口：[路线图](docs/acceptance/platform/DEVELOPMENT_SEQUENCE_AND_NEXT_TASK.md)｜[D1阶段计划](docs/acceptance/platform/desktop/D1_DELIVERY_PLAN.md)｜[Windows开发与联调命令](desktop/README.md#windows-长期开发约定)｜[D1.3验收](docs/acceptance/d-series/D1_3_ACCEPTANCE.md)｜[延期登记](docs/acceptance/platform/DEFERRED_ISSUES_REGISTER.md)。开发 EXE 不代表正式发行；生产身份、来源许可、唯一授权/预算账本和正式数据隔离要求继续有效。

> **最新开发基准（2026-10-17）**：先完成 [M4-Lite 桌面准入](docs/acceptance/platform/M4_LITE_ACCEPTANCE_REPORT.md)，经用户确认后进入 [D1 五阶段](docs/acceptance/platform/desktop/D1_DELIVERY_PLAN.md)；生产完整验收另列 M4-Production。Workbuddy 模板是正式视觉/交互基准，优先源码复用，原目录只读。[模板审计](docs/acceptance/platform/desktop/WORKBUDDY_ARCHITECTURE_AUDIT.md)｜[功能缺口矩阵](docs/acceptance/platform/desktop/BUSINESS_FEATURE_GAP_MATRIX.md)｜[延期问题](docs/acceptance/platform/DEFERRED_ISSUES_REGISTER.md)。下条2026-10-16为历史顺序，不能据此重复展开来源调查或自动启动开发。

> **当前开发顺序（2026-10-16 用户决定）**：M1 真实双来源 → M2 受控真实自动采集验证 → M3 业务 API 联合验证 → M4 核心业务验收 → Windows/macOS 外壳 → 正式企业微信登录与最终生产安全验收。身份真实接入暂缓，生产访问继续拒绝。详见 [当前阶段顺序与下一项任务](docs/acceptance/platform/DEVELOPMENT_SEQUENCE_AND_NEXT_TASK.md)；本决定不授权联网、部署或运行下一阶段。

Python CLI 核心程序。从 [Overture 官方 STAC](https://stac.overturemaps.org/catalog.json)发现版本，使用 PyArrow 对官方 Places Parquet 进行列投影和边界框过滤，再按 [geoBoundaries](https://www.geoboundaries.org/api.html) 行政区多边形过滤。行业规则、人工复核、质量评价、去重、持久化和任务执行分成独立模块。现已真实接通 Overture、OSM；Google Places New 已通过IDs-only及任务3.3三个关键词Pro真实联网验收，现保存38个Place ID。搜索命中不是已确认客户，Google企业内容不写入CRM。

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

详细基线见 [TASK2_DIAGNOSTIC.md](docs/acceptance/lead-collection/TASK2_DIAGNOSTIC.md)，本阶段实际结果见 [TASK2_ACCEPTANCE_REPORT.md](docs/acceptance/lead-collection/TASK2_ACCEPTANCE_REPORT.md)，逐企业质量说明见 [TASK2_QUALITY_REPORT.md](docs/acceptance/lead-collection/TASK2_QUALITY_REPORT.md)。默认正式数据库、日志、导出分别位于 `data/`、`logs/`、`exports/`，均与测试及样本数据分开。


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

Google 适配器会自动读取项目根目录 `.env` 的 `GOOGLE_MAPS_API_KEY`，不依赖启动时所在目录。使用 `python-dotenv` 解析，支持引号、注释及 UTF-8 BOM；不执行命令，也不展开 `${变量}`。进程环境变量优先，显式设置为空时不会回退到文件。只读取所需密钥，不把其他 `.env` 项写入进程环境，不显示或记录密钥。Python 直接调用适配器时同样生效；需要其他文件位置时可传入 `GooglePlaces(transport, dotenv_path=...)`。

`.gitignore` 忽略 `.env` 与 `.env.*`，仅允许无密钥的 `.env.example`。请勿使用 `git add -f` 添加真实 `.env`。下面两条仅检查 Git 路径状态，不读取密钥，也不调用 API：

```powershell
git check-ignore -v -- .env
git ls-files -- .env
```

也可只在当前 PowerShell 会话中设置 Key，输入不会写入命令历史。**以下 `google-test`、`search`、`details` 命令会发出真实 API 请求，仅在授权联网测试后执行：**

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

`discovery` 与 `contacts` profile 会分别提高费用等级；仅在明确需要临时字段时使用。CLI 不显示 Google 企业详情，也不执行 Google 行业打分或实体比较。后续合规即时展示可以使用 Python `GooglePlaces.details()` 的临时 DTO，并承担 Google Maps 标志及第三方署名要求。Key 不足以授权永久客户目录或衍生分析；详见 [TASK3_LICENSE_REVIEW.md](docs/acceptance/lead-collection/TASK3_LICENSE_REVIEW.md)。

单次/每日请求配额、月预算在 SQLite 中先预留再调用，跨进程共享；日/月窗口按 UTC。失败及重试不返还预算估计。请求速率也通过共享时隙控制；退出或崩溃留下的 reserved 记录保守占用配额。分页遇到配额中止仍可保留已取得的合法 IDs，并标明未完成。价格为 2026-10-09 官方付费档快照，不扣减可能存在的免费额度。

`max-records` 对 OSM 限制处理记录数，网络响应另由 8 MB 上限控制；它不是服务端全世界下载。OSM 方式只覆盖所选标签；ways/relations 用包围框中心作为代表点，不能据此声称整个设施位于行政区内。Overture 的统计请求单位是一次逻辑 Arrow 提取，内部 S3 GET 次数未量测。Google 排序搜索、OSM 标签查询、Overture 完整扫描的覆盖含义不同。

当前验收见 [TASK3_ACCEPTANCE_REPORT.md](docs/acceptance/lead-collection/TASK3_ACCEPTANCE_REPORT.md)。真实结果与 synthetic Pytest fixtures 分离；原有人工复核与销售导出操作仍保持独立的行业、存在、联系与采购需求状态。

### 任务 3.1：一次真实 Google 验收

`verification` profile 仅请求 `id`、`displayName`、`types`、`attributions` 和下一页标志；Text Search 为 Pro 档，首档付费估算 US$0.032/次。`has_next_page` 仅保存布尔值，不保存分页令牌。Google 行业判断和实体比较仍不绕过现有许可护栏；疑似重复数量为未知（NULL），不能当作零重复。

```powershell
# 离线预检：不调用 Google、不显示 Key
.\.venv\Scripts\python.exe scripts\validate_google_task3_1.py
# 查看已记录的真实验收及费用：不追加请求
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources stats --provider google_places
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources usage --provider google_places
```

任务 3.1 验收脚本设有持久化单次执行标记，防止重复调用；本次真实请求已用完，请勿删除标记来重试。后续联网必须再次授权。HTTP 错误诊断只输出允许的固定错误码（Key 无效、服务未启用、计费未启用、Key 限制），不输出 Google 错误正文、任意 metadata 或密钥。详细结果见 [TASK3_1_ACCEPTANCE_REPORT.md](docs/acceptance/lead-collection/TASK3_1_ACCEPTANCE_REPORT.md)。

### 任务 3.2：HTTP 400 离线诊断

```powershell
# 只做本地序列化检查，使用模拟 Key，不发送请求、不写正式数据库
.\.venv\Scripts\python.exe scripts\diagnose_google_task3_2.py
```

诊断脚本没有真实执行参数。错误链路可以安全报告 HTTP 状态、白名单 Google 标准状态、ErrorInfo reason/domain、BadRequest 已知字段路径及固定修复建议；未知值以 `unknown` 标记或省略。读取错误正文最多8 KB，只在内存中使用，不输出或保存 message、description、metadata、密钥和地点内容。服务层在写日志和运行统计前再次过滤诊断数据。HTTP 400 本身不能证明 Key 无效。

本阶段不修改请求 URL、搜索参数、预算或原执行标记。新的真实复测需要用户单独明确授权，使用新的独立任务记录；见 [TASK3_2_ACCEPTANCE_REPORT.md](docs/acceptance/lead-collection/TASK3_2_ACCEPTANCE_REPORT.md)。

## 任务3.3：Google Pro 离线预检

新增 `pro_validation` profile，仅用于MY/Kuala Lumpur的三个批准关键词，单关键词、单页、最多20条，禁止Details和重试。Google仍默认禁用；本轮已按独立授权执行3次真实Pro请求，全部HTTP200，授权已消耗。历史任务及批次标记不可删除或复用，后续收费调用须有新的明确授权。

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-pro-preflight
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources estimate --profile pro_validation --requests 3
.\.venv\Scripts\python.exe scripts\preflight_google_task3_3.py
```

上述命令均不发送Google HTTP请求。名称、类别、primaryType、businessStatus及署名只存在内存DTO，不进入CLI、CSV、日志或企业库；只有Place ID允许持久化。企业级Google衍生CRM评分、跨来源匹配未执行。详见 [任务3.3最终报告](docs/acceptance/lead-collection/TASK3_3_ACCEPTANCE_REPORT.md)。

### 主动打开已存Google Place ID

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-ids --limit 20
# 用列表中主动选择的一个ID替换占位符
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-open --place-id "已存Place-ID"
# 仅显示官方URL，不打开浏览器
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-open --place-id "已存Place-ID" --url-only
```

仅通过官方Maps URL打开单个系统浏览器页面，无API Key、不请求Details、不获取或保存页面内容。Google无法解析ID时可能回退通用搜索；浏览器查看不授予将企业详情复制到永久CRM的权利。

## 任务 4：企业资料补充与字段复核

新增独立 enrichment 服务、受控官网解析、业务联系信息识别、字段证据、冲突处理、审批及撤销。数据库已备份并安全迁移至 0005；33 项原有字段补建来源证据，原企业及复核内容未变。

```powershell
.\.venv\Scripts\python.exe -X utf8 -m verdantrock_leads.cli enrich list
.\.venv\Scripts\python.exe -X utf8 -m verdantrock_leads.cli enrich quality
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich --help
```

先确认网站身份、自动访问许可和长期字段使用权利，再执行 `enrich run`。默认最多4页/5次请求/512KiB每响应/2秒间隔，禁止递归、JS、私网及重定向。配置在 `config/enrichment.yaml`；默认不自动更新档案。Google受限内容不作为补充来源，OSM设施保持独立。

真实5条Overture和1条OSM候选中，只有1条已有集团网站，其条款尚不支持本项目商用存储，其他记录缺少网站。本轮没有新增真实联系方式或已确认销售客户；没有新增Google请求。完整回归168项通过。实际结果、PowerShell复核步骤和局限见 [TASK4_ACCEPTANCE_REPORT.md](docs/acceptance/lead-collection/TASK4_ACCEPTANCE_REPORT.md)。

## 任务 5：全球配置与搜索规划

新增 `config/global_catalog.yaml` 和独立 `search_planning` 服务层，保留旧 YAML 的业务含义。配置包含14个国家、15个行业；有边界的可规划城市范围为新加坡、吉隆坡及雅加达。GeoNames 居住地与行政城市分别标记，不能据地名点推导行政边界。新山缺市界，胡志明市边界为旧快照，均阻止执行。

```powershell
# 以下命令只读取本地数据，不访问企业数据源、不读取 Google Key
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global countries
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global areas --country MY
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global city-search --country ID --query Jakarta
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global industries
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global keywords --country VN --include-pending
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global rules list
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global dry-run --country ID --city Jakarta --industry ready_mix_concrete_manufacturer --provider osm --max-tiles 1
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global stats --country MY --city "Kuala Lumpur"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global --help
```

规则的新增/修改/复制使用 UTF-8 JSON 文件；完整操作示例见 [任务5报告](docs/acceptance/lead-collection/TASK5_ACCEPTANCE_REPORT.md)。`global rules generate` 将规则保存到数据库，`global plan/dry-run` 本身只读。`global run --dry-run` 重新校验已存规则；去掉此参数才执行单个有界免费来源任务，Google 在此入口始终被禁止。真实执行前会重新检查当前配置、配额、频率和预算，并原子保存不可复用的执行标记。

优先级数字越小越先处理；行业 P1/P2/P3 参与额度排序。每日/每周/每月只是规划资格时间，没有启动调度服务。当前上限为单任务100条、1次逻辑请求、8MiB读取、零重试、并行1；Overture内部S3请求数未测量。OSM只查询已有设施标签，无法代表所有行业/企业。

本轮新加坡真实试验仅发出1次免费OSM请求，返回HTTP504，未取得企业数据；没有重试或Google调用。历史企业、人工复核和38个Google Place ID均保留。完整验收、边界许可和测试证据见任务5报告。请保留 `data/diagnostics/task5_*` 执行保护及备份；`data/geography` 边界缓存不提交Git，迁移到另一台机器时需要按来源重新获取。

## 任务 5.1：来源可靠性与 B2B 数据源研究

新增小型本地 `.osm.pbf` 模式、资源/许可预检、对象版本保护和历史证据保留；安装可选依赖 `.[test,osm-local]`。Overpass 故障分类及恢复建议保持历史授权不可复用，不自动轮换端点。8 个供应商产品的官方资料、权限未知状态和选型评分独立于企业评分；商业接口目前仅离线 DTO/字段权限/示例，没有真实客户端或正式入库授权。

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources health
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources vendors
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources quality-report
```

以上命令只读、不发企业 API 请求。PowerShell 本地文件预检、Dry Run、权限和恢复步骤见 [任务5.1操作说明](docs/acceptance/lead-collection/TASK5_1_OPERATIONS.md)，结论见 [验收](docs/acceptance/lead-collection/TASK5_1_ACCEPTANCE_REPORT.md)、[供应商比较](docs/acceptance/lead-collection/TASK5_1_PROVIDER_COMPARISON.md)、[真实数据质量](docs/acceptance/lead-collection/TASK5_1_DATA_QUALITY_REPORT.md)。本轮未下载真实地区PBF、未复测新加坡、未启用商业服务；合成原生解析结果与真实库存严格分开。
# 任务 5.2：ACRA 新加坡登记候选

ACRA 适配器与 UEN 暂存、SSIC 版本映射、字段许可、人工审批和任务4补充接口已加入现有项目。当前阶段只完成离线预检，真实查询需要新的明确授权。

```powershell
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra preflight
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra search-preview
.\.venv\Scripts\python.exe -m verdantrock_leads.cli acra candidates
```

详细步骤见 [ACRA 操作说明](docs/acceptance/lead-collection/TASK5_2_OPERATIONS.md)，阶段验收见 [任务5.2报告](docs/acceptance/lead-collection/TASK5_2_ACCEPTANCE_REPORT.md)。新配置为 `config/acra.yaml` 和 `config/acra_ssic.yaml`。数据库通过备份后的 Alembic 0007 添加暂存表，原有地图来源和预算保持不变；登记候选不等于已确认销售客户。


## D5 Windows 隔离开发版

来源真实诊断、规划参数和安全查询入口已整合；完整来源/补全许可及生产发行仍未开放。统一依据见 [D5实施与验收](docs/acceptance/d-series/D5_ACCEPTANCE.md)，功能状态以 [生成矩阵](docs/acceptance/platform/generated/FEATURE_MATRIX.md) 为准。启动：`./desktop/scripts/launch-d5.ps1 -Role admin`，在持久工作区管理器选择合法隔离工作区。


### D7 Windows test persistence (2026-10-21)

`./desktop/scripts/launch-d7.ps1 -Role admin`：选择`D7 validated test persistence · synthetic only`。固定OSM/Overture批次已在测试分区持久化并完成Windows重启回读；`business_ingested=false`，真实来源业务入库尚未验收。详见[统一报告](docs/acceptance/d-series/D7_ACCEPTANCE.md)。正式发行仍Deferred / Pending Owner Approval。


## D13 真实来源准备（有限技术通过）

[统一报告](docs/acceptance/d-series/D13_ACCEPTANCE.md)；[来源核验](docs/acceptance/d-series/d13/SOURCE_REVIEW.md)。已只读核查当前Datastore/Filtered协议和BBBike目录；新增单GET专用封存适配与PBF文件证据桥，复用原Worker/M1/ODbL。Windows测试观察事务及重启回读通过，真实API/PBF获取和新业务提交尚未执行。独立待批申请：`desktop/evidence/d13/request-proposal.json`；不复用旧授权，不自动下载/收费/生产写入。开发EXE `desktop/artifacts/windows/verdantrock-desktop-d13-sources.exe`，从原工作区管理器选择D13测试工作区 `ef151835-3b43-4867-a554-b74925266a2d`。Release仍Deferred / Pending Owner Approval。


## D14 ACRA单次执行宿主准备

[统一报告](docs/acceptance/d-series/D14_ACCEPTANCE.md)。固定复用D13申请，新增单次耐久意图、独立owner/network核验、父/子35秒截止与256KiB保护；`./.venv/Scripts/python.exe scripts/d14_acra_once.py --status`仅查询状态。当前未安装真实批准、未创建请求意图、未发GET或业务入库。待审投影不是原HTTP正文/正式seal，原封存批准窗口不变；普通UI不提供外部执行入口。批准步骤及业务衔接缺口见报告，Release仍Deferred / Pending Owner Approval。


### D14获准首次真实GET结果

2026-10-23 20:00 SGT，原申请获独立批准并实际执行唯一GET：HTTP200、完整2,527字节、records7条；严格schema未通过（response_schema_stopped），授权已消耗，禁止重试。未保存投影、未封存/Worker入库、无新Windows业务回读。详见[D14统一报告](docs/acceptance/d-series/D14_ACCEPTANCE.md)及 `desktop/evidence/d14_trial/result.json`。开发版只读状态文案已修正，编译不代表原生业务验收。下一步先离线补充结构诊断，再独立审查新请求；不扩大条件或沿用批准。
# D15 当前状态

ACRA Datastore 已分离协议结构与业务准入校验，增加无行值结构诊断及独立下一次请求目录。D14具体失败字段因无原文仍未知；本轮未执行新的GET。新申请 `desktop/evidence/d15/request-proposal.json` 和代码绑定仅 READY_PENDING_OWNER_APPROVAL；原D14授权已消耗。待审投影转正式seal仍阻断，未授予Worker、CRM、Sales或生产权利。详见 [D15统一报告](docs/acceptance/d-series/D15_ACCEPTANCE.md)。Windows继续使用既有开发启动器；本轮不安装、不发行、不宣称新的原生回读成功。

D16（2026-10-24）：专用受审投影封存契约已接原管理事务/Provider/Worker；独立当前审批、双摘要、代码/配置绑定、拒绝审计及撤权提交串行保护仅做synthetic技术验证。本轮新GET/真实封存/业务提交均未执行，复用D15原申请停在负责人及Windows联网许可边界。见 [D16统一报告](docs/acceptance/d-series/D16_ACCEPTANCE.md)。

D19（2026-10-25）：最终Windows开发版已修复所属API启动/清理反馈，并增加官方CSV“用户选择、实际摘要展示、独立确认”两步接收。运行 `./desktop/scripts/launch-d19.ps1`；[统一报告](docs/acceptance/d-series/D19_ACCEPTANCE.md)。原synthetic资料不晋升；新真实接收等待用户主动选择确认，封存与Worker业务提交仍需独立当前批准。原生只读及重启证据不代表真实新增入库。Release仍Deferred / Pending Owner Approval。

D20（2026-10-26）：新回执 `7a19d2d5-013a-4d61-9885-bc42ddd7bda4` 已确认为独立 `real_official_csv`，本次3条有效待审观察中2条UEN已见于历史库。未重复接收；审核材料已绑定真实摘要，独立批准、封存及Worker提交仍为0。完整行值材料保留在原隔离工作区，见 [D20统一报告](docs/acceptance/d-series/D20_ACCEPTANCE.md)。D5窗口标题是静态保留文案，不代表运行了旧EXE或迁移工作区。

D21（2026-10-26）：[单一负责人治理修订方案](docs/acceptance/d-series/d21/SINGLE_OWNER_GOVERNANCE_PROPOSAL.md)待确认，不再默认要求增加第二名真实管理员。版本化提议契约和原CSV装配工厂已完成18项synthetic定向验证，均未激活真实执行；原D20 Subject、草稿和审批规则保持不变。真实Owner绑定、决定持久化/UI接线及迁移在制度确认后集中实施，见 [D21统一报告](docs/acceptance/d-series/D21_ACCEPTANCE.md)。

D22（2026-10-26）：已按确认制度实现Windows本机Owner登记、版本化政策、分动作审批/撤销、原回执恢复及原Worker接线。运行 `./.venv/Scripts/python.exe -I -X utf8 scripts/d22_windows.py`；仅启动固定原隔离工作区和开发EXE。当前Owner/政策/真实批准/seal/Worker业务提交均未发生；本人须在系统设置→账号管理完成操作。26项新增定向合成测试通过、原API实际就绪，原生交互受应用控制授权超时限制，不能据此宣称真实入库成功。见[D22统一报告](docs/acceptance/d-series/D22_ACCEPTANCE.md)。Release仍Deferred / Pending Owner Approval。

## 正式验收档案

历史与新任务验收统一从 [分类索引](docs/acceptance/INDEX.md) 检索，遵循 [Markdown 归档规范](docs/acceptance/README.md)。新报告保存到 `docs/acceptance/<分类>/`；历史受保护原件继续保留，归档副本及原路径的对应关系见索引。
