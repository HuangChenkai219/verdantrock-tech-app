# 任务 4 验收报告：企业身份核实与联系方式补充

日期：2026-10-12（Asia/Singapore）。项目：`D:\Thoma\Codex files\verdantrock-tech-app`。

## 1. 验收结论

**基础补充引擎与离线功能验收通过；真实企业资料质量尚未达到销售档案要求。**

实际处理既有 5 条 Overture 企业记录及 1 条独立 OSM 设施候选，不能认定为 6 家不同法人。仅 1 条已有网站字段，指向集团网站；该网站没有建立本项目商用资料存储的许可依据，其余候选缺少网站。没有为了增加数量而降低身份、许可或人工复核门槛。

本阶段新增 Google 请求 **0 次**，新增付费服务费用 **US$0**。38 个 Place ID、历史授权及执行标记全部保留。未进入后续开发阶段。

## 2. 现有项目与数据审计

| 项目 | 开始状态 | 结束状态 |
|---|---:|---:|
| 正式 companies | 5 | 5 |
| business_locations | 5 | 5 |
| Overture source_records | 5 | 5 |
| 原人工 review_queue 条目 | 6 | 6 条原记录全部保留 |
| 新增字段复核条目 | 0 | 33 |
| 人工 review_actions | 0 | 0 |
| company_verifications | 0 | 0 |
| OSM 元素 | 27 | 27，数据库文件字节未变 |
| OSM 行业候选设施 | 1 | 1 |
| Google Place ID | 38 | 38 |
| Google 历史调用账本行 | 6 | 6 |
| 正式库迁移版本 | 0004 | 0005 |

五条 Overture 记录保留各自来源元数据，其许可检查结果为 `CDLA-Permissive-2.0`。旧行业评估、去重依据、任务、分块、原始复核行和 Google 账本未变。原分数仍为 4 条 42 分、1 条 83 分，未因本阶段功能开发而加分。

OSM 的 `node/12484115133` 具有已有生产设施标签信号，但没有网站字段。保持 `ODbL-1.0` 独立范围及 © OpenStreetMap contributors 署名；没有将它并入正式企业表，也没有推断其与任何 Overture 记录的法人或工厂关系。

## 3. 模块与文件

新增 `src/verdantrock_leads/enrichment/`：

| 文件 | 职责 |
|---|---|
| `models.py` | 有界 Pydantic 提案、网站许可、字段证据、档案字段关联、操作及运行模型 |
| `config.py` | 独立 YAML 校验与访问上限 |
| `discovery.py` | 既有网站及人工网站适配器、可扩展 WebsiteDiscovery 接口 |
| `http.py` | 公网 HTTPS、DNS 固定连接、TLS、robots、限流及响应限制 |
| `extractor.py` | HTML 语义、Organization JSON-LD、同源必要页面选择 |
| `contacts.py` | 通用业务邮箱、公司电话及格式校验 |
| `resolver.py` | 名称、现有地址/电话及国家信号的身份解析；新企业/新工厂进入复核 |
| `industry.py` | 生产、设备、经销、施工、零售及设施公开声明判断 |
| `evidence.py` | 许可校验、幂等证据、冲突、审批、操作记录及撤销 |
| `service.py` | 可复用业务接口、字段提案、独立人工核实及合规导出 |
| `runner.py` | 有上限试点、每企业事务、取消后停止与保留已提交任务 |
| `quality.py` | 实际运行指标、有效许可与销售导出资格 |
| `cli.py` | 与现有 CLI 集成 |

其他新增文件：`config/enrichment.yaml`、`migrations/versions/0005_company_enrichment.py`、`scripts/pilot_enrichment_task4.py`、3 个 `tests/test_enrichment_*.py`、本报告、实施计划。

修改文件：主 `cli.py` 注册命令；`review.py` 保留不同队列中的独立核实状态并阻止过期撤销；`migrations/env.py` 注册新元数据；`pyproject.toml` 显式声明直接使用的 urllib3/certifi；`README.md` 增加操作说明。此前任务的未提交修改完整保留，没有提交或推送 GitHub。

## 4. 备份与迁移

迁移仅新增 6 张表：`website_permissions`、`website_actions`、`field_evidence`、`company_facts`、`field_actions`、`enrichment_runs`。具有公司/地点关联、证据指纹唯一约束、字段范围唯一约束及必要索引。

迁移前通过 SQLite backup API 备份并检查完整性：

- `data/backups/task4_before_229aa842-e30f-4178-9586-f1d5a4019b22_leads.sqlite3`
- `data/backups/task4_before_229aa842-e30f-4178-9586-f1d5a4019b22_osm_leads.sqlite3`
- 现有 migrate 服务另建 `data/backups/pre_migrate_20261012_151413_627c409d.sqlite3`

实际执行 `0004 → 0005`；未重建、清空、替换旧数据库。原企业及地点字段逐行保持相同。复核队列新增行后总哈希自然变化，因此另外逐行检查了全部 6 条原记录，均未改变。

补建 **33 项既有 Overture 字段证据**及档案关联，保留原来源记录 ID、版本、提取时间与许可。状态为 `source_observed`，不是本次新发现或人工核实。原 `http://www.ytl.com/` 字段未修改；仅网站候选使用 HTTPS，未声称已验证 HTTPS 官网。

## 5. 工作流与信息判断

1. 仅选择现有独立、许可明确的 Overture 企业；OSM 保持独立候选清单。
2. 优先采用既有网站，缺失则待发现；人工可添加独立提供的网站。商业发现及登记服务仅预留接口，没有付费调用或搜索引擎网页爬取。
3. 网站身份确认、自动访问权限、长期字段存储权限分别记录。许可未知时不提取并保存网站字段。
4. 有许可时先检查 robots，再读取主页及主页中少量 About/Products/Services/Contact/Factory/Facilities 同源链接，不继续递归。
5. 综合结构化名称、国家、已有地址/电话及页面一致性判断；单独域名相似和集团网站不能确认具体候选身份。国家冲突会阻止提取。
6. 产品出现不等于生产商；生产商不等于拥有具体工厂。设施字段只记录明确的第一方公开经营声明，仍不自动确认所有权、设施地点或法人身份。
7. 每字段保存最少必要事实、准确页面 URL、观察时间、许可依据、置信度及复核状态。不会保存完整 HTML、截图、脚本或图片。
8. 冲突不静默覆盖；确认冲突需显式选项。字段审批与企业存在、行业、联系方式和采购需求这四个人工维度独立。
9. 默认 `auto_apply: false`。即使启用，只允许已人工确认网站、有效许可、达到配置阈值且无冲突的少数网站/联系方式字段更新；仍不确认联系可达性或采购需求。
10. 所有字段更新有操作及证据关联，可撤销；后续修改会阻止过期撤销。已否决身份或撤销权限的网站证据不能继续批准或销售导出，仍可拒绝待审提案。

官网组织地址不自动变成候选工厂地址；需要操作员选择正确 `business_location_id`。新企业及新工厂只给出复核判定，不自动创建或合并。OSM 候选尚无网站，本轮没有开发将 ODbL 资料转入正式 CRM 的通道；未来独立 OSM 补充需沿用单独存储适配器。

## 6. 网络、隐私与安全限制

默认每企业：4 页、5 个 HTTP 请求（包含 robots）、单响应 512 KiB、请求间隔至少 2 秒、12 秒请求时间配置、最多 5 家正式企业试点。DNS 等待最多 3 秒，连接及单次读取另有超时；流式读取检查总时长，实际退出可能包含正在进行的一次有上限读取。取消后停止试点，失败不自动重试。

仅 HTTPS/443 公网地址；拒绝凭据、URL 控制字符、查询参数、私网/环回/链路本地地址和 Google 内容源。校验全部 DNS 结果后直接连接其中验证过的 IP，并保留原域名 TLS SNI、证书主机名校验和 Host。拒绝所有重定向，避免跳转和再次 DNS 解析造成 SSRF；不使用环境代理、登录、验证码绕过或 JS 执行。

机器人规则按 User-Agent 检查，并尊重可支持的 Crawl-delay/Request-rate；不可解释的 robots 或过大的等待要求转人工。robots 是访问规则，**不会赋予商业存储权利**。[RFC 9309](https://www.rfc-editor.org/rfc/rfc9309)

邮箱只保留通用业务前缀、语法及官方网站域名一致性信号；电话采用 E.164 形式及马来西亚国际区号规则。明显个人/手机联系人标签被排除，无法识别的电话标签保守舍弃。这可能漏掉企业合法业务手机号。没有 SMTP 验证、拨号、营销消息、邮箱 DNS/MX 实测；格式正确不代表有效可达。

日志/运行表只保存自有指标与安全代码；不保存任意异常正文。CSV 复用公式注入防护。Google 来源仍受原硬隔离护栏保护；许可明确的来源也不能通过标签改写洗入 Google 内容。[Google Places 政策](https://developers.google.com/maps/documentation/places/web-service/policies)

## 7. 首批真实试点结果

试点 ID：`229aa842-e30f-4178-9586-f1d5a4019b22`。完成：2026-10-12 15:14:14（UTC+8）。

| 候选（保留原名称） | 来源 | 结果 |
|---|---|---|
| Ytl Batching Plant | Overture | 缺少网站，`awaiting_discovery` |
| Builcon Concrete, Kuchai Lama Plant | Overture | YTL 集团网站候选；`permission_denied` |
| Unipati Concrete Sdn Bhd Sg Besi Plant | Overture | 缺少网站，`awaiting_discovery` |
| Buildcon Concrete Matrade Plant | Overture | 缺少网站，`awaiting_discovery` |
| Batching Plant TASEK CONCRETE Sdn Bhd | Overture | 缺少网站，保留原电话，未新增验证 |
| Macro Dimension Concrete | OSM | 缺少网站；独立 ODbL 发现待办，未创建正式企业 |

通过文档浏览真实检查了 YTL 官网及官方条款。其信息使用授权限定于非商业/个人等用途，本项目的商用 CRM 再利用依据尚未建立，因此存储状态记录为 denied、自动访问许可为 unknown；不能把公开可浏览当成该项目的使用授权。没有将集团总机、地址、企业名称或业务资料复制为候选工厂的新字段。[YTL 官方条款](https://www.ytl.com/termsconditions/)

**程序真实试点：官网提取 HTTP 请求 0 次。** 官网及条款浏览属于独立许可核查，不是补充客户端的实际提取成功证据。SSRF/TLS/解析链路通过离线注入测试，尚无本阶段获得授权的真实官网资料提取成功案例。

| 指标 | 实际结果 |
|---|---:|
| 企业/设施候选记录 | 6（5+1，法人去重未知） |
| 既有网站候选 | 1；本轮新发现 0 |
| 人工确认网站 | 0 |
| 补充引擎成功访问的网站 | 0 |
| 新提取企业资料 | 0 |
| 新电话 / 新邮箱 | 0 / 0 |
| 新确认行业相关 / 企业身份 | 0 / 0 |
| 需人工处理候选 | 6 |
| 本轮字段冲突 | 0（未获取新官网字段） |
| 可继续保存的既有字段证据 | 33 |
| 人工审批字段 / 可进入新正式销售档案企业 | 0 / 0 |
| 联系可达性 / 真实工厂所有权 / 商业价值 | unknown |

这些零值表示本轮“新增或已确认”的数量，不表示企业不存在、无需求或无商业价值。没有真实标签或可提取资料，无法计算身份识别准确率、行业识别精确率或区域召回率。

## 8. PowerShell 操作

在项目根目录使用现有虚拟环境。先查看真实清单和结果，不产生网络请求：

```powershell
.\.venv\Scripts\python.exe -X utf8 -m verdantrock_leads.cli enrich list
.\.venv\Scripts\python.exe -X utf8 -m verdantrock_leads.cli enrich quality
.\.venv\Scripts\python.exe -X utf8 -m verdantrock_leads.cli enrich show --company-id "3df87190-041f-4cb5-9d48-2a891b6623d2"
.\.venv\Scripts\python.exe -X utf8 -m verdantrock_leads.cli enrich evidence --company-id "3df87190-041f-4cb5-9d48-2a891b6623d2"
.\.venv\Scripts\python.exe -X utf8 -m verdantrock_leads.cli enrich conflicts --company-id "3df87190-041f-4cb5-9d48-2a891b6623d2"
```

以下以占位符说明日常人工操作；必须基于实际独立资料及使用依据填写，不能用这些命令自行制造许可或核实结论。

```powershell
# 添加独立取得的网站候选；这不赋予访问或存储权限
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich website --company-id "企业ID" --url "https://真实官网域名/" --actor "操作人" --reason "独立提供渠道及对应企业依据"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich verify-website --website-id "网站ID" --actor "操作人" --reason "名称、地址、业务及集团关系核对依据"
# 只有取得适用权限后登记；当前 YTL 条款不足以如此登记
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich permit --website-id "网站ID" --actor "操作人" --basis "实际授权及商业字段存储依据" --terms-url "https://真实官网域名/许可页面" --access permitted --storage permitted
# 独立单企业执行；最多4页，不绕过许可
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich run --company-id "企业ID" --website-id "网站ID"
# 小规模既有候选；上限5家，不包含新的城市
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich pilot --limit 5 --output "data\diagnostics\新的试点文件.json"
# 人工补充公开业务字段，稳定 evidence_id 返回后审批
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich propose --company-id "企业ID" --field email --value "实际业务邮箱" --source-url "https://独立来源域名/contact" --rights-basis "实际长期使用依据" --actor "操作人"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich submit --evidence-id "证据ID"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich decide --evidence-id "证据ID" --action accept --actor "操作人" --reason "核对依据"
# 冲突更新另加 --resolve-conflict；拒绝/延后使用 reject/defer
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich undo --action-id "操作ID" --actor "操作人" --reason "纠错原因"
# 企业维度独立确认；不会同时改变其他维度
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich verify-company --company-id "企业ID" --dimension industry_relevance --value confirmed --actor "操作人" --reason "独立行业核对依据" --evidence-url "https://独立来源域名/about"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich status --company-id "企业ID"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli enrich export --output "exports\新的已审企业档案.csv"
```

`verify-company` 还支持 existence/contact/purchase_need；复核撤销沿用原 `review undo --id ...`。地址提案必须指定 `--location-id`。`export` 为逐字段长表，关联 evidence_id，仅导出公司行业/存在均人工确认且当前字段批准、许可仍有效的内容。已有文件拒绝覆盖。

本次实际执行销售档案导出至 `exports/task4_reviewed_sales.csv`，结果 0 家、仅表头，符合当前未审核状态。原 Google Place ID 主动查看入口仍保留。

## 9. 自动化测试与真实数据分离

原基线：**111 passed，12.53 秒**。首次默认 pytest 临时目录创建遇到环境权限错误，改为项目内独立 `--basetemp` 后全部通过，没有改变产品逻辑来绕过失败。

最终完整回归：**168 passed，0 failed，26.99 秒**（111 原有测试 + 57 新测试）。实际运行命令：

```powershell
New-Item -ItemType Directory -Force data\test_tmp | Out-Null
.\.venv\Scripts\python.exe -m pytest -q --basetemp data\test_tmp\新的独立测试目录 --junitxml=data\diagnostics\新的测试结果.xml
```

测试覆盖：HTML/JSON-LD、通用业务联系信息、个人号码舍弃、身份/国家冲突、产品与实际设施区分、SSRF/混合 DNS、TLS 固定参数、重定向、超时/体积/页面上限、robots、许可及身份撤销、冲突/稳定 ID/过期操作/跨会话撤销、逐页面证据、字段审批 CLI、迁移备份、旧 Place ID 保留、CSV 公式注入和取消提交。

测试只使用独立临时数据库和合成 HTML/网络注入。**这些成功解析的邮箱、电话及公司名称不是本次真实企业资料，也没有写入正式数据库。** 最新 JUnit：`data/diagnostics/task4_pytest_delivery_final.xml`。

## 10. 验收证据与完整性

- 真实试点：`data/diagnostics/task4_real_pilot_229aa842-e30f-4178-9586-f1d5a4019b22.json`。
- 最终回归后逐行保存检查：`data/diagnostics/task4_final_preservation.json`。OSM 备份与现库所有表行内容相同；SQLite backup 文件本身的字节比较不是源文件保留判据。试点期间的原 OSM 文件前后字节检查另记录为相同。
- 唯一试点标记：`data/diagnostics/task4_real_pilot_claimed.json`；保留，不通过删除它重新执行。
- 正式和 OSM 数据库迁移前后 `PRAGMA integrity_check` 均为 `ok`。
- 原企业、地点、来源、各类历史任务、人工核实状态、评估及 Google ID/账本全部保持原值；新增证据和运行表不冒充历史数据。
- 凭据文件、Google 配额、预算、字段隔离配置、旧授权和执行标记在试点期间保持相同。没有读取并输出 Key，没有将凭据加入 Git；`.env` 仍被忽略且未跟踪。
- 独立代码审查提出的问题均通过可复现回归测试修复：网站身份否决后的旧提案、OSM 配置路径、撤销许可后的拒绝操作、销售统计与导出一致性。

## 11. 局限与下一步建议

1. 需要独立提供其余候选的官网及企业身份资料，或接入明确授予商用发现和 CRM 存储权利的企业数据服务。没有自动搜索引擎爬取或付费网站发现服务。
2. YTL 需另行取得适用商用许可/明确使用依据，并核对具体工厂及集团关系；集团主页不能替代工厂身份。
3. 官方资料提取功能已离线验证，但没有合法授权的真实提取样本。因此暂不能证明实际联系方式补充效果或匹配准确率。
4. 仅处理静态 HTML/有限 Organization JSON-LD。JS、图片、PDF、复杂多语叙述、被保护页面和重定向网站转人工；规则支持有限的明确业务表述，可能漏判。
5. 无 DNS/MX、联系可达性、工商法人登记或工厂所有权自动核验。人工作出判断需独立证据，采购需求始终独立。
6. OSM 设施仍在独立 ODbL 范围；若为其补充官网，应提供独立 ODbL 补充适配器或独立取得的企业身份来源，不能以当前候选标签直接构造专有 CRM。
7. 后续可先由业务人员提供可使用的公司资料，建立 20–30 条独立人工标签后评估身份与行业规则；许可档案、字段冲突和工厂关联均保留审计。当前不计算缺乏标签的准确率或召回率。

**本阶段停止于补充引擎、受许可约束的首批试点和验收报告。未开始全球扫描、每日调度、界面、云部署、营销消息或泛微对接。**
