# 任务 5 验收报告：全球配置、行业关键词与搜索规划

验收日期：2026-10-12（Asia/Singapore）。项目：绿磐科技企业线索采集引擎。

## 1. 验收结论

**配置、规则、任务规划、CLI 和离线回归已完成；新增地区真实数据获取未通过。**

- 支持配置14个国家、15个行业，国家/地区 ID 自动生成，规则版本和历史可追踪。
- 实际核对5个城市/城市国家身份、4个行政区身份；缓存5份不同的行政多边形，其中1份已标记过时。
- 新加坡、吉隆坡、雅加达具备带来源的城市范围快照；新山缺市界、胡志明市旧边界阻止采集。
- 全部 **223 项自动化测试通过，0 失败**，其中原有168项继续通过，新增55项。
- 新加坡有界 OSM 试验实际发送 **1 次请求，HTTP 504**；没有取得可解析地点，没有新增企业，也没有重试或切换来源。
- 本任务 Google 请求 **0 次**。原有5条企业、27条 OSM 设施、38个 Google Place ID、人工复核和历史执行标记完整保留。
- 月度预算仍为 US$1；本任务 API 费用估算 US$0。现有费用账本累计预留 US$0.128，估算剩余额度 US$0.872；这不是 Google Cloud 发票或账户余额。

因此，本阶段不能声称新增地区已成功获取企业、已完成全球覆盖或发现了已核实客户。真实试验的剩余障碍为现有 Overpass 服务返回504；该响应不能进一步证明其内部故障原因。

## 2. 现有项目审计与复用

| 原有组件 | 审计结果与处理 |
| --- | --- |
| countries.yaml / regions.yaml | 原有 MY / Kuala Lumpur 保留；未重写其地区语义 |
| industries.yaml / taxonomy_map.yaml / scoring.yaml | 保留原行业判断、角色、排除词、v2 taxonomy/basic_category映射和评分；通过局部配置适配复用 |
| provider_keywords.yaml | 保留英文、马来语、中文来源词；全局词典记录旧规则来源及审核状态 |
| search_rules.yaml | 原扫描上限、2×2网格及评分门槛保留；新规划额度独立配置 |
| Overture / OSM / Google Provider | 复用适配器、请求限制、许可隔离、费用账本及幂等存储；没有增加新数据服务 |
| scanning.py | 复用行政多边形网格划分及旧任务记录；读取历史完成范围，防止同版本重复整区扫描 |
| classifier / storage / review / quality | 复用保守分类、来源ID幂等、模糊重复复核及独立核实维度 |
| Task4 enrichment | 保留字段证据、官网权限、人工审批、撤销；本阶段不访问企业官网 |
| Alembic / SQLite | 正式库0005升级0006；独立OSM库仍为osm0001 |

旧分类配置的规则哈希在迁移前后相同。没有删除或重建既有模块，没有新增依赖或覆盖此前未提交工作。

## 3. 新增模块与文件

```text
config/global_catalog.yaml                   国家/地区/行业/关键词/资源配置
src/verdantrock_leads/search_planning/
  catalog.py                                 Pydantic模型、稳定ID、层级、原子配置编辑/备份
  geography.py                               有界地名与行政边界获取、许可/校验/缓存
  rules.py                                   规则CRUD、签名去重、版本、频率、历史依赖
  planner.py                                 只读、按来源规划、范围/预算/额度/优先级
  executor.py                                单个免费来源任务、刷新校验、原子执行标记
  statistics.py                              地区质量、设施与企业分别统计
  cli.py                                     global命令入口
migrations/versions/0006_search_planning.py   增量数据库迁移
scripts/task5_seed_catalog.py                首次配置生成；拒绝覆盖已有配置
scripts/task5_prepare_geography.py           地名及边界核对；不查询企业/Google
scripts/task5_acceptance.py                  prepare/execute/verify，有界试验单次保护
tests/test_task5_catalog.py
tests/test_task5_geography.py
tests/test_task5_planner.py
tests/test_task5_cli_stats.py
tests/test_task5_resources.py
docs/plans/task5-search-planning.md
```

既有文件修改：主CLI注册`global`并使用UTF-8输出；`multi_source/http.py`记录数字HTTP状态和成功响应字节数；`types.py`、`overture.py`、`service.py`增加资源计量统计。`tests/test_enrichment_storage.py`的迁移head预期从0005更新为0006，并检查新增表。README增加操作说明，`.gitignore`增加配置备份目录保护。

本阶段数据库表由Alembic建立；目录配置层与CLI分离，服务可由未来API直接调用。

## 4. 国家、地区与边界的实际状态

### 国家配置

14个ISO国家代码：**SG、MY、ID、VN、TH、PH、CN、AU、AE、US、CA、DE、FR、IT**。

国家模型包含名称、ISO2/ISO3、UUID、语言偏好、启用、优先级、搜索状态及来源。ID由ISO2派生；显示名称变化不会改变ID。未准备地区的国家仍是`needs_configuration`，不能据此认定已具备全国采集范围。

### 地名和层级

现有目录共73条地域身份：4个`admin`、4个`city`、1个`city_state`、64个`populated_place`。新加坡以城市国家直接归国家；其他城市可归相应行政区，同一行政范围的城市和行政区分别保留身份。

5个城市身份：Singapore、Kuala Lumpur、Johor Bahru、Jakarta、Ho Chi Minh City。4个行政区身份：Kuala Lumpur联邦直辖区、Johor、Jakarta、Ho Chi Minh City。

新加坡GeoNames真实国家文件包含1,979条地理要素，本次按行政驻地/主要聚居地筛选得到65条可导入身份：1条已有城市国家、64条新增聚居地。**64条聚居地并不是64个行政城市**，也没有自动赋予搜索多边形。导入明确标记不构成完整国家地名覆盖。四个可能冲突的次级别名（loyang、pasir ris、serangoon、tampines）未自动绑定，需要复核，没有据别名合并不同地点。

GeoNames稳定记录ID用于城市身份，实际来源许可为CC-BY-4.0，保留GeoNames署名及来源URL；其行政代码按该来源的FIPS体系处理，未改称ISO行政代码。支持名称搜索、语言名称、别名、父级过滤、选全部/部分城市、批量启停与优先级。重复来源ID导入保留已核对的边界及用户设置；歧义名称需要稳定ID。

### 行政多边形

| 范围 | 来源层级 / 年份快照 | 原始许可 | 核对与执行状态 |
| --- | --- | --- | --- |
| Singapore | SGP ADM0 / 2016 | Open Data Commons Open Database License 1.0 | 多边形有效，source_snapshot；可规划有界OSM |
| Kuala Lumpur | MYS ADM1 / 2017 | 同上 | 多边形有效；旧Overture同版本完成扫描不重做 |
| Johor州 | MYS ADM1 / 2017 | 同上 | 州界有效，**不能代替Johor Bahru市界** |
| Jakarta Special Capital Region | IDN ADM1 / 2017 | 同上 | 多边形有效；范围为该行政区，非整个大雅加达 |
| Ho Chi Minh City | VNM ADM1 / 2008 | Public Domain | 旧多边形几何有效，但时效标记stale，阻止执行 |

五份不同多边形关联8个地区对象；6个地区对象的几何快照可用（含共享范围的行政区/城市），2个HCM对象过时。可用城市范围数量为3，其中新增2个（SG/Jakarta）；新山仍未配置市界。

边界元数据保存来源URL、boundaryID、构建版本、原始许可、规范化许可、署名、来源更新时间、代表年份、bbox、SHA256、验证状态及缓存路径。当前官方图层构建版本为2023-12-12，不能误称为2026年现行边界。GeoNames胡志明市记录已反映2025年调整，2008年多边形没有相应保证，故不使用它作为当前市界。

所有矩形来自来源多边形的包围框和网格；矩形不等于行政区域，处理时再次按多边形过滤。新缓存缺失、摘要不符、过时、许可未知或几何无效均阻止执行。

核对来源：[geoBoundaries API](https://www.geoboundaries.org/api.html)、[SGP ADM0元数据](https://www.geoboundaries.org/api/current/gbOpen/SGP/ADM0/)、[MYS ADM1元数据](https://www.geoboundaries.org/api/current/gbOpen/MYS/ADM1/)、[IDN ADM1元数据](https://www.geoboundaries.org/api/current/gbOpen/IDN/ADM1/)、[VNM ADM1元数据](https://www.geoboundaries.org/api/current/gbOpen/VNM/ADM1/)、[GeoNames导出规范](https://download.geonames.org/export/dump/readme.txt)。

## 5. 行业与多语言关键词

15个行业按用户要求配置：

- P1：商品混凝土、搅拌站、预制构件、管桩、混凝土管、GGBFS粉磨、矿渣粉、矿物掺合料。
- P2：水泥制造、水泥粉磨、水泥制品、干混砂浆。
- P3：建材制造、建材供应、建筑材料经销。

每项具有中英文名称、优先级、关键词组、同义词、排除词、适用国家、版本、启用及业务角色。配置通过`legacy_industry_id`复用已有分类类别；新细分行业是**任务选择范围**，不是人工确认的生产能力。新增独立分类仍需在可编辑的旧行业/分类配置中建立相应映射，无需修改核心代码。

共247条关键词配置（包含正向词和排除词、跨行业复用条目）：

| 语言 | 数量 | 使用状态 |
| --- | ---: | --- |
| 英语 en | 122 | 旧规则保留或已核对行业术语 |
| 中文 zh | 76 | 旧规则保留 |
| 马来语 ms | 45 | 旧规则保留 |
| 印尼语 id | 1 | pending_review |
| 越南语 vi | 1 | pending_review |
| 泰语 th | 1 | pending_review |
| 菲律宾语 fil | 1 | pending_review |

236条为`legacy_approved`（沿用旧配置，**不表示有独立人工准确率标签**），7条为`reviewed`，4条为待审核翻译。德语、法语、意大利语、阿拉伯语仅预留语言结构，没有声称已完成词典。

使用NFKC、大小写及空白标准化去重。国家词和地区覆盖词分层管理；待审核翻译不参与可执行搜索。每条规则最多选择3个正向词，避免无限组合。执行使用计划已选的正向词，继续保留排除词和来源分类信号。承包、维修、零售与生产商不因单个宽泛词自动转为已核实生产企业。

## 6. 规则与Search Planner

规则支持生成、JSON手动创建/修改、复制、批量启停、关联检查删除、重复签名及无效引用检测。UUID自动生成，编辑递增版本并保存快照，删除为保留历史的墓碑。已执行规则拒绝删除。国家、地区或行业有配置、规则或历史数据依赖时拒绝移除，不删除历史企业。

任务输出包含task_id、rule_ids/version/configurations、地区/行业范围、语言关键词、来源、版本、估算费用、资源限制、优先级、状态及阻止原因。相同空间来源的多个行业合并为一次有界读取；同一行业不同词选择合并保留所选词。

数字优先级越小越先处理，国家、地区、规则及行业P1/P2/P3共同参与排序；**先排序，再分配额度**。停用规则列入`excluded_rules`，不阻塞启用规则。频率为manual/daily/weekly/monthly，保存last_run_at和next_eligible_at；来源最小间隔独立检查。频率字段仅决定规划资格，没有后台定时执行。

| 来源 | 规划方式 | 执行护栏 |
| --- | --- | --- |
| Overture | 固定release的空间网格读取、taxonomy/名称等分类 | 缺版本或历史同版本已完整完成则阻止；实际为逻辑提取单位，内部S3 GET数未知 |
| OSM | 既有设施标签+有界矩形，按多边形后筛选 | 单请求、响应/超时限制；返回完整所选标签不等于全部企业覆盖 |
| Google Places | 有限已审核关键词、IDs-only预览 | 始终requires_new_google_authorization；global执行器无条件拒绝Google |

默认限制：计划最多30项、网格4×4/最多16个相交块、单次选1块、每任务100条、计划最多3,000条、每来源计划1次逻辑请求、读取8MiB、并行1、零重试。既有来源每日额度与月预算继续约束执行。Overture字节限制为解码数据量，不能视为所有S3网络字节。

执行前重新读取已存规则、范围、预算、频率及配置哈希；参数不一致拒绝执行。SQLite事务原子占用task_id，失败/取消也保留标记；相同任务不能再次运行。保留旧扫描恢复能力，新规划器不会通过清除旧标记实现重试。

ODbL来源边界用于新Overture中央长期存储的组合许可仍需专项审阅，当前保守阻止该新路径；没有追改旧记录或将所有gbOpen图层错误标为CC-BY。OSM结果仍留独立ODbL数据库。[OSM许可与署名](https://www.openstreetmap.org/copyright)。

## 7. 实际Dry Run结果（零企业数据源请求）

完成真实CLI调用后，比对两份数据库文件SHA256，**文件字节完全不变**。诊断：`data/diagnostics/task5_cli_dry_runs.json`。

| 地区 / 来源 | 预览任务 / 可执行 | 主要原因 |
| --- | --- | --- |
| SG Singapore / OSM，试验后 | 1 / 0 | 来源频率限制；已有请求记录保留 |
| MY Kuala Lumpur / Overture | 1 / 0 | legacy_scan_already_completed；ODbL组合存储待审阅 |
| MY Johor Bahru / OSM | 1 / 0 | boundary_unavailable，不使用州界替代 |
| ID Jakarta / OSM | 1 / 1 | 仅预览1块、100条/1请求；**没有执行** |
| VN Ho Chi Minh City / OSM | 1 / 0 | 过时边界不可用 |
| MY Kuala Lumpur / Google | 3 / 0 | requires_new_google_authorization，没有调用或加载Key |

新加坡/雅加达各有15个与来源多边形相交的4×4网格；选1块时其余14块列入未选择范围。吉隆坡新网格16块，只读预览不重做旧2×2扫描。计划始终不把单块、记录上限或小范围返回作为全行政区覆盖证明。

在真实试验前，保存的4条新加坡OSM规则合并生成1个ready任务；预计100条、1请求、8MiB、US$0，试验后规则资格时间更新。

## 8. 新加坡唯一一次有界真实试验

| 项目 | 实际证据 |
| --- | --- |
| 数据源 | 既有OSM Overpass配置，无付费来源 |
| Endpoint | https://maps.mail.ru/osm/tools/overpass/api/interpreter |
| 授权 | 用户任务5中的有界免费新地区试验；独立单次保护记录 |
| Task ID | 97c6271e-3330-525d-b9d6-debd00e75216 |
| Provider Run ID | 040a5d25-0743-49a1-a37e-3c23226d4ea6 |
| 开始 / 结束（UTC） | 2026-10-12 09:03:55.993253 / 09:03:57.674393 |
| 地区来源 | SGP-ADM0-21272760，2016快照，ODbL-1.0 |
| 选择方式 | 来源多边形4×4网格中，西半区与多边形交集最大的块，索引8 |
| bbox（西/南/东/北） | 103.7261308 / 1.3299809 / 103.8469117 / 1.40041635 |
| 资源上限 | 100处理记录、1请求、8MiB成功响应、30秒、零重试 |
| 行业范围 | 商品混凝土、搅拌站、预制构件、水泥制造；网络查询使用已有OSM标签 |
| 请求 / HTTP | **1 / 504** |
| 安全错误 | api_http_504，status=stopped，data_available=false |
| 返回 / 处理 / 行业候选 / 新增 / 重复 | 均为0条已取得数据；**不是已证明该区域无企业** |
| 耗时 / API费用估算 | 1.675秒 / US$0 |
| 有效实际覆盖 | 没有取得可解析数据；所选块未完成，另外14块未请求 |

成功响应字节计量为0；504错误响应及底层网络字节未量测，不能声称没有传输任何数据。没有再次请求、分页、备用接口、Google或企业官网请求。

单次标记：`data/diagnostics/task5_free_trial_claimed.json`；原计划：`task5_sg_plan.json`；真实结果：`task5_real_trial.json`。最后代码复核的修复只进行离线验证，**未篡改原试验计划或复跑请求**。

## 9. 地区质量报告与基线比较

读取既有正式数据和历史运行记录，未重新查询吉隆坡。

| 指标 | Kuala Lumpur既有Overture | Kuala Lumpur既有OSM | Singapore本次OSM |
| --- | ---: | ---: | ---: |
| 原始地图数量 | 某完成扫描132,210条读取，其中95,224条在来源行政界内 | 某成功标签查询74条，其中27条保留在范围内 | 未取得数据 |
| 行业候选 | 同一扫描6条候选，去重后正式企业5条 | 1条候选，另26条未匹配设施 | 0条已取得候选 |
| 企业主体 | 5 | 未确定，27条是设施记录 | 未确定，无新增设施 |
| 待复核 | 33项关联开放复核；全库复核条目39 | 27条行业状态unknown | 无新增 |
| 行业 / 存在人工确认 | 0 / 0 | 0 / 0 | 0 / 0 |
| 已确认有效客户 | 0 | 0 | 0 |
| 有网站 / 电话 / 邮箱字段 | 1 / 1 / 0（5条的20% / 20% / 0%） | 1 / 0 / 0（27条中） | 不适用 |
| 本任务企业/设施新增 | 0 | 0 | 0 |

网站/联系方式完整度仅表示字段存在，**不是许可可用、联系已核实或采购需求确认**。行业和企业存在维度也分别保留；未提升任何旧复核状态。某条集团网站在任务4的独立存储权限仍待解决。

三个历史Overture扫描作业各保留4块完成记录，来源版本2026-09-23.1；不能把三次读取相加当作独立企业数。历史OSM首次保留27条，重复成功运行记录显示27条来源重复、0新增；本任务不重跑该验证。历史完成范围只代表该版本和所选字段/规则，没有证明整个真实市场召回。

地区统计保存来源、版本、bbox、错误、计量限制与未完成范围，文件为`data/diagnostics/task5_regional_statistics.json`。缺少完整人工标签，Precision/Recall保持NULL。既有业务数据的评分没有变化。

## 10. 数据库迁移、备份与历史保护

正式库0005 → **0006**，只新增：

- `planning_rules`：规则主键、唯一签名、作用域索引、版本、频率及配置。
- `planning_executions`：唯一任务ID、作用域索引、状态、统计和安全错误码。
- `planning_rule_history`：规则外键、版本快照、修改时间。

现有4条规划规则、4条版本快照、1条真实执行。OSM库仍为osm0001，27条记录及27条评估不变。

迁移前备份（均已检查可读及integrity）：

```text
data/backups/task5_before_053c2ba9-0506-486d-bbb9-7921686f0b27_leads.sqlite3
data/backups/task5_before_053c2ba9-0506-486d-bbb9-7921686f0b27_osm_leads.sqlite3
data/backups/pre_migrate_20261012_170327_3c467876.sqlite3
```

对迁移前全部旧表行在内存计算摘要，最终检查全部旧行仍存在：5企业、5地点、5来源、39复核条目、22行业评估、3旧扫描作业、12扫描块、33字段证据、33事实及其他执行/许可数据。旧公司核实和复核动作数量保持0，历史记录未重置。

正式库与OSM库：`PRAGMA integrity_check=ok`，`foreign_key_check`均0错误。38个Google ID未丢失；旧Google及Task4执行标记文件摘要相同。US$1预算、Google配额模型及旧分类哈希一致。

证据：`task5_preservation_baseline.json`、`task5_migration.json`、`task5_final_preservation.json`。真实库、测试库及模拟响应隔离。`.env`和所有`data/`、日志、配置备份不进入Git；本任务没有输出密钥，没有提交或推送。

## 11. 实际自动化验证

| 阶段 | 实际结果 |
| --- | --- |
| 开始前完整基线 | 168通过，0失败，28.34秒 |
| 实现中回归 | 曾发现旧迁移head预期0005；改为当前0006并追加表断言，其余旧语义保留 |
| 初次完整实现 | 214通过，0失败，61.08秒 |
| 只读最终代码复核 | 发现停用规则联动、正向词执行范围、优先级额度分配3项问题 |
| 复核回归先复现 | 9项测试按预期失败；包括大小写选择、同类词合并与四种优先级 |
| 修复后规划测试 | 28通过，0失败，25.24秒 |
| **最终完整回归** | **223通过，0失败，68.81秒** |
| 真实CLI只读预览 | 6组调用均退出0，数据库文件字节不变，无企业来源请求 |
| 真实历史完整性 | 两库ok、旧行/标记/哈希保留、预算不变 |

最后命令：

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest -q --basetemp data/test_tmp/task5_final --junitxml data/diagnostics/task5_final_tests.xml
.\.venv\Scripts\python.exe -X utf8 scripts/task5_acceptance.py verify
```

测试覆盖国家/地区模型、父级与别名、稳定ID、多语言及审核、区域导入、白名单下载与LFS重定向、几何/许可/摘要、规则CRUD和历史、冲突、生成上限、优先级、关键词范围、Dry Run只读、预算、Google禁止、参数篡改、唯一执行标记、HTTP状态计量和错误处理、旧来源和补充引擎回归。模拟响应仅验证代码，没有作为真实企业结果或人工标签。

当前Windows Python运行版本为3.14.5；解释器偶尔输出自身路径探测提示，但全部测试和CLI正常退出。本阶段没有改变依赖，未重新从互联网安装全部包。

## 12. PowerShell操作示例

在项目根目录使用既有虚拟环境：

```powershell
# 最简单只读测试：不会联网或写企业库
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global dry-run --country ID --city Jakarta --industry ready_mix_concrete_manufacturer --provider osm

.\.venv\Scripts\python.exe -m verdantrock_leads.cli global countries
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global areas --country MY --kind admin
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global city-search --country MY --query Johor
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global keywords --country VN --include-pending
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global rules list
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global stats --country MY --city "Kuala Lumpur"
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global stats --country SG --city Singapore
```

结构化修改示例（由操作人另行执行，自动备份目录配置；不会发送企业查询）：

```powershell
# 使用列表显示的稳定ID生成输入JSON，避免手填ID
$task5Countries = .\.venv\Scripts\python.exe -m verdantrock_leads.cli global countries | ConvertFrom-Json
$task5Singapore = $task5Countries | Where-Object code -eq 'SG'
$task5Singapore.priority = 1
$task5Singapore | ConvertTo-Json -Depth 10 | Set-Content -Encoding utf8 data/task5_country_edit.json
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global country set --input data/task5_country_edit.json

# 先保存规则，再生成预览；这里只编辑规则，没有采集请求
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global rules generate --country ID --city Jakarta --industry ready_mix_concrete_manufacturer --provider osm --frequency manual --max-records 100
.\.venv\Scripts\python.exe -m verdantrock_leads.cli global plan --country ID --city Jakarta --industry ready_mix_concrete_manufacturer --provider osm --max-tiles 1 --output data/task5_jakarta_preview.json
$task5Preview = Get-Content -Raw -Encoding utf8 data/task5_jakarta_preview.json | ConvertFrom-Json
$task5Task = $task5Preview.tasks | Where-Object task_status -eq 'ready' | Select-Object -First 1
if ($task5Task) {
  .\.venv\Scripts\python.exe -m verdantrock_leads.cli global run --plan-file data/task5_jakarta_preview.json --task-id $task5Task.task_id --dry-run
}
```

`global run`去掉`--dry-run`后会真实请求免费来源，因此本阶段未执行上例的真实运行。Google不允许通过此命令执行。已有任务失败标记不删除，原新加坡单次试验脚本不可再次运行；未来再次测试需新指令和可审阅的新计划。

`country/area/industry set`读取完整JSON；`keyword-set`记录language/status/evidence；`rules edit/copy`读取修改JSON，重复组合拒绝保存。目录删除检查依赖，规则删除保留墓碑。`geo-load`是有界GeoNames网络导入，`boundary-fetch`是真实地理元数据/图层获取，不是Dry Run；单图层超出上限则拒绝，不默认下载全球地理库。

## 13. 当前限制

1. 新加坡本次唯一企业数据请求失败504；没有新增国际企业验证结果，不能判定服务已稳定可用。
2. 14国是配置支持，并非14国行政区/城市完整导入，更不是全球企业覆盖。当前只实际导入新加坡筛选地名。
3. 多数边界代表较早年份；几何/来源核对不等于确认2026年所有行政调整。新山缺市界，HCM需更新后的可靠边界。
4. 印尼/越南/泰国/菲律宾译词各1条待审，其他欧洲/阿拉伯语词典尚未建立；未审词不执行。
5. 15个细分规划行业仍通过原保守粗分类输出。OSM网络标签也未逐一覆盖15种生产设施；不能据选择行业认定结果必为相应工厂。
6. 同空间任务合并多个规则时采用共同的较严资源限制，并要求参与规则均符合频率；不同更新资格可能暂时阻止合并任务，可选择单一规则范围规划。
7. ODbL边界与Overture中央存储组合目前阻止新执行，等待权利范围审阅；旧合法来源元数据完整保留。
8. 单请求、单块、100条只是试验限制；没有完成全部15块，不自动分页/续扫。新执行标记保守占用已尝试任务；不自动恢复失败请求。
9. S3内部请求、错误响应字节、进程峰值内存未完整计量。月预算是系统保守账本，非云账单。
10. 缺完整人工标签，不计算精确率、召回率，不将行业搜索命中认定为客户或采购需求。
11. 缓存和真实库不提交Git；在新机器运行前需恢复真实数据库/配置对应的边界缓存或重新有界获取。仅克隆代码会因缓存缺失安全阻止执行。

## 14. 下一阶段建议（本轮未实施）

- 先按新指令为单个小范围安排独立OSM服务可用性复测，保持请求额度；确认错误/范围后再决定是否增加来源，不自动扩展城市。
- 获取新山真正市界和HCM调整后的可靠边界；逐来源核对ODbL与企业库的组合使用方式。
- 由当地语言人员审核4种待核译词，并对生产商、供应商、承包商样本分别标注；积累可信回归标签后评价规则质量。
- 在现有Task4权限及字段证据框架下补充独立企业身份、官网和业务电话/邮箱，优先正式企业公开资料或具有商用CRM授权的数据服务。
- 只有来源权利、身份和人工相关性足够时才转为可长期管理的客户字段；Google继续作为受限地图发现/主动查看入口。

本任务到此停止，没有启动每日调度、全球扫描、泛微同步、云部署或桌面软件开发。
