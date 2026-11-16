# 任务3.3｜Google Places Pro真实联网最终验收报告

日期：2026-10-11（Asia/Singapore）。状态：**已取得新的明确授权并完成三个Pro真实请求，均HTTP200；技术联网验收通过，已停止请求。**

**最终摘要：三个关键词分别返回20、20、8个不同Place ID；前两个有下一页，第三个无下一页。本轮恰好3次HTTP请求，费用保守估算US$0.096，月预算保持US$1。只保存Place ID及程序自身统计，未保存Google企业资料或衍生行业标签。现有Google ID由20增至38，原有Overture、OSM、人工复核及授权记录完整。111项离线回归通过。命中不等于有效客户，行业相关性和客户价值未据此确认。**

第1至14节保留**此前离线阶段**的配置、预检、测试与方案记录，包含当时“0次”“尚未授权”“20个ID”“104项测试”等历史值。**第15节为本轮真实联网及当前最终验收结果，第16节为新增Place ID主动查看入口。**

## 1. 现有实现审计

- Text Search端点为 `POST https://places.googleapis.com/v1/places:searchText`，认证变量为 `GOOGLE_MAPS_API_KEY`；进程变量优先，缺失时读取项目根 `.env`。
- 原 `ids`、`verification`、`discovery`、`contacts` 掩码及费用保留。Google Provider仍默认禁用，默认profile仍为ids，未启用收费搜索。
- Place ID单独存于 `provider_identifiers`；正式企业表、OSM独立库、人工复核及来源记录保持原数据。
- 预算配置未改：月US$1、每运行最多3请求、每日最多10请求、最小间隔2秒、超时30秒、0重试、响应上限8 MB。失败尝试也进入费用和次数预留账本。
- Task3.2最新证据确认真实HTTP200、20个不同ID、有下一页、只有1次请求；诊断ID `29dbf8ce-0339-482e-9373-0e7496a4accb`，本轮没有重跑其脚本。
- 行业配置已支持英文、马来语、中文、强弱关键词、排除词及生产商/经销商/承包商/零售商区分。本轮没有改动行业规则，也没有用Google数据训练或回归调优规则。

## 2. 新Pro查询配置与字段/SKU

新增profile为 `pro_validation`，Field Mask严格限定为：

```text
places.id,places.displayName,places.types,places.primaryType,places.businessStatus,places.attributions,nextPageToken
```

按2026-10-11核对的[官方Text Search字段列表](https://developers.google.com/maps/documentation/places/web-service/text-search)：

| 字段 | 所属收费档 |
|---|---|
| `places.id`、`places.attributions`、`nextPageToken` | Essentials IDs Only |
| `places.displayName`、`places.types`、`places.primaryType`、`places.businessStatus` | Pro |
| 完整组合 | Text Search Pro，按请求中最高字段档计费 |

没有通配符，没有电话、官网、评论、评分、照片、地址或坐标字段；没有Enterprise字段。本profile没有Details掩码，试图请求Details会在发送前拒绝。

`primaryType`、`businessStatus`映射为内存Candidate的 `primary_type`、`business_status`，缺失保持NULL，不根据缺失推断停业或不存在。字段名称及响应结构参照[官方Place资源定义](https://developers.google.com/maps/documentation/places/web-service/reference/rest/v1/places)。名称、分类、经营状态和署名不进入CLI结果、日志、CSV或永久企业库。

## 3. 离线预检实际结果

预检时间：2026-10-11 15:13:30 UTC / 23:13:30 Asia/Singapore。

| 检查项 | 实际结果 |
|---|---|
| Key来源 | 项目根 `.env`；当前进程无同名变量，无覆盖或冲突 |
| Key格式 | 非空、常见格式检查通过；未输出Key、片段或摘要 |
| 认证请求头 | 在内存中验证与已加载Key一致，只输出布尔值 |
| JSON | 使用requests的实际PreparedRequest序列化，未发送HTTP；三个关键词结构均通过 |
| 参数 | `en`、`MY`、pageSize20、locationRestriction矩形；无pageToken、无locationBias、无多余内部参数 |
| 原吉隆坡范围 | 从成功Task3.2的授权记录提取，并核对证据/授权诊断ID及HTTP200标记；不下载新边界、不猜坐标 |
| 两份SQLite | integrity_check均为 `ok`，只读打开，不迁移、不重置 |
| Google历史请求/ID | 3次历史尝试、20个已有ID，未增加或更新 |
| 永久内容阻断 | 硬性策略仍只允许Google source_record_id进入identifiers；YAML通配符不能放宽上限 |
| 本轮授权/联网 | 未取得新的Pro授权，实际请求0 |

范围仍为西南 `(101.6151785, 3.033554200000026)`、东北 `(101.7591999, 3.2443252)`。矩形可能含行政边界外区域；本掩码不请求Google坐标，不进行Google坐标派生的行政区点面判断。

证据：[本轮预检JSON](../../../data/diagnostics/task3_3_preflight_1dd0968c-671c-4e1a-8484-02f228c52215.json)。输出只有用户定义的查询参数、自有调用统计和安全状态，没有Google企业内容。运行时阻断socket连接、DNS及requests.send。

## 4. 三个关键词：真实结果尚未取得

| 拟请求关键词 | 本轮实际请求数 | HTTP状态 | 返回地点数 | 下一页 | 行业判断 |
|---|---:|---|---|---|---|
| ready mix concrete Kuala Lumpur | 0 | 未调用 | 未知 | 未知 | 未执行 |
| precast concrete manufacturer Kuala Lumpur | 0 | 未调用 | 未知 | 未知 | 未执行 |
| cement grinding plant Kuala Lumpur | 0 | 未调用 | 未知 | 未知 | 未执行 |

预检中三个本地空响应仅用于完成请求准备流程，不是Google实际空结果。历史20个IDs-only命中不能填入这张Pro结果表。

## 5. 行业核验的可解释边界

以下为未来取得合规实时结果后的判断口径，**不是本轮得到的企业结论**：

| 状态 | 所需证据及限制 |
|---|---|
| 搜索命中 | 仅表示搜索返回地点，不直接计为有效客户 |
| 可能行业相关 | 名称及特定类别提供有限信号，不能直接认定生产商或生产能力 |
| 证据不足 | 通用establishment/point_of_interest类别、模糊名称、字段缺失或信号冲突 |
| 明显不相关 | 合规实时检视中明显属于装修、零售、餐饮等；不能将受限字段或其企业标签写入CRM |
| 已通过独立证据人工确认 | 业务人员通过有权使用的独立企业资料确认，并记录来源和证据；不能仅转录Google内容充当独立来源 |

`primaryType`可补充主类别，`types`通常比关键词多一类信号，但均可能宽泛。`businessStatus=OPERATIONAL`只是来源对经营状态的描述，不证明法人与工厂身份、产能、粉磨设备、采购需求或联系方式真实。

搜索关键词可能同时命中厂家、供应商、承包商或零售店；没有本轮真实结果，不能断言某类偏差已经发生，也不能判断哪个词“过于宽泛”。水泥类词不能区分熟料生产、水泥粉磨、销售或一般加工，仍需独立业务证据。

## 6. Google许可、展示及未执行的分析

[Google标准条款3.2.3](https://cloud.google.com/maps-platform/terms)限制导出、缓存、保存企业内容和创建基于Google内容的衍生内容；[Places特定条款](https://cloud.google.com/maps-platform/terms/maps-service-terms)允许无Google地图使用，但不是永久CRM存储授权。项目未取得额外企业目录、衍生客户评分或跨源合并授权。

因此，本轮以及当前默认服务路径：

- 不做Google企业级跨来源匹配、自动合并、行业打分、独立样本标签生成、受限名称列表或衍生CRM数据库。明确状态为 `not_performed`，不使用匿名化或改写规避限制。
- 服务层只保存允许的Place ID及系统自己的次数、费用、错误码、返回数和分页是否存在等运行统计；不记录分页令牌内容。
- API返回的名称、types、primaryType、businessStatus、attributions只能在内存DTO中保留；不对正式企业字段执行分类/更新。
- 本阶段没有Google内容展示器，CLI只输出安全统计，实际实时展示未执行。后续如使用合规展示渠道，须遵守Google Maps署名及第三方attributions要求，不能把内容发到永久报告或终端日志再声称是临时展示。

[Places政策](https://developers.google.com/maps/documentation/places/web-service/policies)明确Place ID可无限期保存，并规定Google Maps及第三方署名。当前隔离是程序技术限制，不把用户API调用授权解释成Google数据存储权利。

## 7. 既有独立来源：实际数据与数量粒度

以下仅只读统计本地既有数据，没有新采集：

| 项目 | Overture | OSM | Google历史IDs-only |
|---|---|---|---|
| 现有数量 | 5个企业主体、5条Overture来源记录 | 27个node/way等地图要素 | 20个不同Place ID |
| 目标行业信号 | 4个企业42分、1个83分；评分不是人工标签 | 1条matched/review行业候选评估 | 未取得行业字段，无法判断 |
| 已确认行业相关 | 本轮无人工确认，正式review_actions为0 | 独立库industry_confirmed为0 | 未执行 |
| 网站字段非空 | 1个企业 | 1个要素 | 未请求 |
| 电话字段非空 | 1个企业 | 0 | 未请求 |
| 邮箱字段非空 | 0 | 0 | 未请求 |

网站/电话的“非空”不等于已核实，也不证明它们一定属于工厂。OSM一个工厂可能对应多个要素，Google地点可能是门店或分支，Overture入库企业已做保守去重；这些数量不能直接比较客户覆盖。

**Google是否发现原来源未发现企业：未执行企业级跨源比较，无法确认。完整区域召回率、精确率：没有完整人工标签，不计算。** 本轮不生成新的Overture/OSM实体重叠结论。

## 8. 数据来源能力与存储权利

| 来源 | 地图发现与身份证据 | 联系方式与成本 | 长期管理条件 |
|---|---|---|---|
| Overture | 适合区域批量提取；taxonomy/basic_category及名称信号可不足，分块及扫描上限影响覆盖；Place不等同法人 | 数据可能有官网、电话、邮箱；字段缺失不补造，存在下载/处理成本 | 核查每条sources及实际许可。当前5条记录均为CDLA-Permissive-2.0；不能推定其他记录许可完全相同 |
| OSM | man_made=works、industrial、product等标签能表示设施；覆盖依赖编辑情况，中心点不等于精确厂址 | website/contact等标签可能存在，公共接口有资源限制；本地实际多数无联系方式 | 可在ODbL条件下持久保存；来源署名及适用的共享义务需保留，继续隔离而非直接并入专有库 |
| Google Places | 搜索排序和主类别可辅助实时发现；本轮Pro效果尚未验证 | 本Pro掩码不返回官网电话；这些字段需要Enterprise档；邮箱没有本次标准地点字段路径 | 当前只长期保存Place ID；Pro或Enterprise付款不获得永久CRM内容许可 |
| 合适企业数据服务 | 企业身份、母子公司及设施覆盖取决于产品，需要样本验收 | 可采购联系方式/工厂信息，但须核实字段授权和价格 | 合同明确商用CRM、长期保存、字段级使用、导出、更新、终止后保留及数据来源权利后才接入 |
| 官方企业资料/人工核实 | 适合确认主营业务、工厂、法人与分支关系 | 官方公开业务联系可逐项核实，不默认个人联系适用 | 网站许可、访问规则及资料使用权分别记录；人工输入也须有独立证据和合法来源 |

Overture当前主题许可与字段参照[官方Places指南](https://docs.overturemaps.org/guides/places/)和[许可归属](https://docs.overturemaps.org/attribution/)，不同来源可能涉及CDLA、Apache或CC0等，不沿用单一全局假设。OSM依据[版权与ODbL说明](https://www.openstreetmap.org/copyright)；公开使用衍生数据库可能触发共享义务，不能仅凭本地SQLite隔离声称免除全部义务。

## 9. 后续长期企业线索方案（仅方案，未开发）

建议沿用独立来源的可持久管理链路，将地图发现、身份核实、联系补充及存储授权分别判定：

1. **来源登记与许可闸门**：为每个Provider/数据产品登记条款版本、有效期、商用/CRM/导出许可、署名、衍生及更新要求。许可未知进入隔离复核，禁止销售导出。Google来源继续ID/调用统计路径，不作为永久CRM字段种子。
2. **区域候选发现**：通过Overture及独立ODbL设施索引找到候选，保留release、原source ID、设施位置与原类别。Overture实体和OSM要素分层展示与去重，不直接把多个要素计为多家公司。
3. **身份与设施确认**：用可授权的企业数据服务、官方企业介绍/工厂资料、业务人员独立核实确认法人、品牌、分支及工厂。一家企业多个设施沿用companies/business_locations结构。未知生产角色保持待核实。
4. **联系补充**：对已确认主体，从许可允许的官方资料、授权数据服务或企业直接提供信息补充官网、公开业务电话和邮箱。先做少量人工核实，记录页面/文档/沟通日期及使用依据；不默认所有公开网页都可无限采集。
5. **逐字段证据**：未来使用字段事实表记录company/location ID、field_name、value、provider、source_record_id、证据URL/许可允许的摘录、采集及核实时间、操作人、许可状态、可信度。存储原文或页面快照也要先确认许可，不默认长期保存全文。
6. **质量与业务分离**：沿用行业相关性、身份、地理、联系完整性、更新时间和人工状态维度；商业价值另外计算，不因缺少电话就否定高相关工厂，不把行业确认当成需求确认。
7. **采购服务验收**：先取得书面字段及CRM存储授权，取少量目标行业样本，检查法人/设施粒度、错误联系、覆盖和更新成本。合同未确认或样本未人工标注，不承诺覆盖率或购买效果。

未来试点产出应为有独立来源证据、明确字段许可及人工状态的客户档案。此次未开发官网爬虫、第三方付费数据Adapter、字段事实表迁移或自动联系系统。

## 10. 预算、额度与保守估算

根据[2026-10-11核对的官方计费表](https://developers.google.com/maps/billing-and-pricing/pricing)，Text Search Pro首档为US$32/1,000次，官方表列免费月用量5,000次。本程序**不假设账户尚有免费额度**，按首个付费档保守预留：

| 项目 | 数值 |
|---|---:|
| 每次Pro估算 | US$0.032 |
| 最多三次估算 | **US$0.096** |
| 当前月预算 | US$1.000 |
| 当前月账本保守预留 | US$0.032 |
| 当前月账本余额 | **US$0.968** |
| 若三次全部执行，预计累计预留/余额 | US$0.128 / **US$0.872** |
| 本轮实际新增请求/费用 | **0 / US$0** |
| 今日UTC账本尝试数/剩余额度 | 2 / 8（每日上限10） |

历史总请求3次，与今日UTC请求2次不是同一统计窗口。以上余额属于本程序账本，不是Google账户实际余额，不包含外部应用调用，实际发票未获取。未来调用前须重新检查额度，不用本次静态余额替代原子预留机制。

## 11. 自动化测试与实际执行结果

先新增测试并观察缺失profile、字段和预检模块导致失败，再实施；新发现的重试配置风险也先观察失败再修复。新profile在发送前拒绝带重试的Transport，既有profile行为保持兼容。分页令牌类型检查提前，避免20条达到处理上限时遗漏格式检查。

最终完整离线测试：**104 passed，0失败、0错误、0跳过，10.59秒**，原86项加18项本轮测试（含参数化）。[本轮最终JUnit](../../../data/diagnostics/task3_3_pytest_final.xml)。

覆盖Pro精确掩码/SKU、JSON序列化、一词一页、地区/关键词扩张阻断、nullable字段及无效单条、预算/次数上限、403诊断、禁止重试、分页类型、Google内容存储/日志/CSV硬性阻断、已有ID保留、只读预检及不足预算、配置冲突。执行时额外阻断网络，不以fixture模拟HTTP成功作为真实验收。

CLI预检已实际运行并通过；证据脚本检查历史标记、数据库、Key及预算文件字节未变。`git diff --check`通过（仅已有CRLF提示）。一次尝试使用 `python -m verdantrock_leads`失败，因为该包没有__main__入口；随后使用既有正确入口 `python -m verdantrock_leads.cli`成功，无须改动启动架构。

## 12. 本轮新增/修改文件与数据安全

新增：

- `config/google_validation.yaml`：三个固定关键词与MY/Kuala Lumpur、单页20条、0重试、禁止Details的计划；文件不授予联网权限。
- `multi_source/google_validation.py`：校验计划、读取已验证bbox、只读预算/完整性、实际请求准备；没有HTTP发送或真实执行函数。
- `scripts/preflight_google_task3_3.py`：阻断网络、保留历史文件、只读真实来源汇总，独占创建新的预检证据文件。
- `tests/test_task3_3.py`：18项新增离线用例。
- 本报告及预检/JUnit证据。

修改：

- `multi_source/google_places.py`：新增Pro掩码、内存字段、单页profile检查、禁止重试及分页令牌类型校验。
- `multi_source/types.py`：新增内存字段（repr隐藏）及Pro搜索范围校验。
- `multi_source/cli.py`：新增 `sources google-pro-preflight`，估算支持新profile。
- `config/providers.yaml`：仅增加validation_profile选项；Google仍禁用，默认ids未变。
- `README.md`：本轮离线操作及许可边界说明。

本轮没有数据库结构变更、迁移、正式企业写入或备份恢复，不清空数据库。预检前后两份数据库、`.env`、预算配置及历史真实执行标记/证据字节一致；20个ID、人工复核结果均保留。`.env`被Git忽略且未跟踪，没有提交或推送。

[最终安全核对](../../../data/diagnostics/task3_3_final_safety.json)再次确认Google历史总尝试仍为3、ID仍为20、本轮新增真实尝试0；未在正式数据库、OSM数据库、JSON日志及诊断JSON中检出当前Key，只保存布尔状态。

## 13. PowerShell离线复现命令

在项目根目录运行：

```powershell
# 最简单的只读预检：不会发送Google请求
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-pro-preflight

# 查看最多三次Pro请求费用，仍不联网
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources estimate --profile pro_validation --requests 3

# 网络阻断的证据脚本；每次创建新的预检记录，不覆盖历史
.\.venv\Scripts\python.exe scripts\preflight_google_task3_3.py

# 测试仅使用独立fixture数据库
.\.venv\Scripts\python.exe -m pytest -q --basetemp .pytest-tmp/task33-review --tb=short
```

## 14. 当前验收结论、待授权执行范围与局限

**离线阶段通过；本阶段真实Pro企业发现、行业相关性及跨源新增能力尚未验收。** Task3.2的IDs-only连通性通过结论保留，不能扩展为当前Pro档真实成功结论。

等待用户新的明确授权后，才执行下列已可检查的计划：

- 仅上述三个词，各最多1次POST、最多20条第一页，总最多3次。
- 每个真实调用创建独立任务ID及授权记录，发送前备份与保留既有标记；不得复用已消耗的Task3.2授权。
- 相同原吉隆坡矩形，精确Pro掩码，不请求Details、不翻页、不重试、不变Key和安全限制、不增US$1预算。
- 使用原子账本预留，遇请求/预算上限立即停；出现错误只报告安全reason/字段路径，停止批次，不自动试探其他参数。
- 只保留允许的ID及程序运行统计。企业级衍生评分/跨源CRM分析继续标为未执行，除非获得适用的额外来源权利；即使有用户联网授权也不能绕过许可。

由于当前未提供合规内容展示渠道，尚不能交付含Google企业名称的临时人工核验；终端、聊天及永久报告不是默认不留存渠道。后续若需该核验，先确定符合署名与留存条款的使用方式，或取得有相应企业数据权利的服务。真实结果数量也不足以证明线索质量改善，需独立来源人工证据。

按用户第5节要求，本轮完成可审查的离线代码、测试与报告后停止等待Pro请求授权；不自动开始更多搜索、调度、泛微接入、云端或桌面开发。

## 15. 获新授权后的真实Pro批次（当前最终结果）

### 15.1 独立授权与请求执行

用户明确批准三个固定关键词依次各最多一次真实Pro请求，每次第一页最多20条、零重试、禁止Details、总预留不超过US$0.096，任何失败立即停止整个批次。本轮按该授权执行，不复用历史Task3.2标记。

- 批次ID：`e2afb3f7-8929-44ad-a6ae-b4f88220247f`。
- [批次授权及防重复标记](../../../data/diagnostics/task3_3_pro_batch_authorization.json)，真实调用前独占创建；标记已使用，不可删除或复用。
- [批次真实结果](../../../data/diagnostics/task3_3_pro_batch_evidence.json)。
- 完成时间：**2026-10-11 15:34:38 UTC / 23:34:38 Asia/Singapore**。
- 使用原吉隆坡矩形、既有 `pro_validation` 掩码及第3节JSON结构。Key仍来自项目根 `.env`，无进程覆盖；未修改Key、Cloud安全限制、配置预算或频率限制。

每次发送前重新读取当日UTC次数、当月费用及配置完整性，并由既有SQLite原子账本在发送时再次预留；运行时将该关键词的请求上限收紧为1，重试为0。每次正式数据写入前创建独立SQLite备份并检查完整性。

| 关键词 | 独立诊断ID | 实际运行ID |
|---|---|---|
| ready mix concrete Kuala Lumpur | `ad1d1c61-1cff-4146-84b5-710241cbffc1` | `11c36b4d-e975-4035-b3a6-aa99646e2d75` |
| precast concrete manufacturer Kuala Lumpur | `aa059c90-a799-4840-81d7-8da408422149` | `5c44d80f-8f46-4ae9-9d3d-20b23c6d747e` |
| cement grinding plant Kuala Lumpur | `1255719d-4029-4405-beb3-86adf359b81f` | `85417554-008b-463b-b923-6d2241eb1547` |

独立授权文件：

- [商品混凝土查询授权](../../../data/diagnostics/task3_3_pro_ad1d1c61-1cff-4146-84b5-710241cbffc1_authorization.json)。
- [预制混凝土查询授权](../../../data/diagnostics/task3_3_pro_aa059c90-a799-4840-81d7-8da408422149_authorization.json)。
- [水泥粉磨查询授权](../../../data/diagnostics/task3_3_pro_1255719d-4029-4405-beb3-86adf359b81f_authorization.json)。

每个授权文件记录独立任务ID、原范围、掩码、0重试、无Details及当时的额度检查；相应 `*_evidence.json`记录真实安全统计，`data/backups/task3_3_pro_before_<诊断ID>.sqlite3`保留调用前备份。

### 15.2 真实HTTP与第一页结果

| 关键词 | HTTP | 请求数 | 返回ID | 不同ID | 下一页 | 达到20条上限 | 新增持久化ID | 运行耗时 | 估算US$ |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| ready mix concrete Kuala Lumpur | **200** | 1 | 20 | 20 | 有 | 是 | 0 | 1.222秒 | 0.032 |
| precast concrete manufacturer Kuala Lumpur | **200** | 1 | 20 | 20 | 有 | 是 | 14 | 1.442秒 | 0.032 |
| cement grinding plant Kuala Lumpur | **200** | 1 | 8 | 8 | 无 | 否 | 4 | 2.175秒 | 0.032 |
| 合计 | 三次成功 | **3** | **48个命中** | 每词如上 | 未读取下一页 | 前两词受单页截断 | **18** | **4.839秒** | **0.096** |

耗时为程序记录的每次搜索运行总耗时，含限速等待、账本及ID保存等，不冒充Google服务器纯处理时延。操作脚本整体执行约8.63秒，另含预检、备份及完整性检查。

三个响应均为合法JSON对象，places数组不超过20，所有ID合法；返回的名称、types、primaryType、businessStatus、attributions（如存在）通过内存结构校验。nextPageToken只保留是否存在，不存其值。**没有翻页、重试、Details或第四次请求。** 错误码均为NULL，无错误响应可分类。

前三个搜索累计48次地点命中，存量ID总数为38，新增18个。商品混凝土这次20个ID全部已在此前20个ID存量中；后两次分别增加14、4个ID。这里只做允许保存标识的幂等处理，不能把跨关键词相同ID或新增ID理解成公司主体去重、独立客户确认或原来源新增客户。

前两词的 `limited/truncated=true` 表示有下一页而未读取，不代表调用失败。第三词单页8条且无下一页，`completed/truncated=false` 也不证明吉隆坡所有相关企业已被覆盖；搜索是排序结果，不是行政区穷举。

### 15.3 与此前IDs-only的技术差异

| 项目 | Task3.2最新IDs-only | 本轮Pro |
|---|---|---|
| 相同部分 | POST Text Search (New)、MY/Kuala Lumpur原矩形、en、MY、pageSize20、第一页 | 保持相同 |
| Field Mask | id、nextPageToken | 增加displayName、types、primaryType、businessStatus、attributions；共7项 |
| 请求计划 | 单个商品混凝土词，1次 | 固定三个词，各1次，共3次 |
| SKU/保守单次费用 | text_search_ids / US$0 | text_search_pro / US$0.032 |
| 成功响应校验 | ID及分页结构 | 另验证所返回Pro字段的结构，字段值仅在内存中使用 |
| 长期存储权利 | 仅Place ID及程序统计 | 相同；Pro收费不增加永久企业内容/CRM授权 |

真实HTTP200证明本轮Pro掩码与现有凭据可使用，不只是历史IDs-only成功或模拟HTTP200。没有测试Enterprise、Details或其他关键词权限。

### 15.4 可评估与不可评估的业务结论

本轮已证明：这三个查询均能成功获得地点标识，前两词有未读取结果；能合规保存ID并保持数据隔离。

以下**未执行/无法验证**，不能填作0或声称已通过：

- 命中中有多少是真正的商品混凝土生产商、预制构件厂、水泥粉磨企业，或偏向零售、装修、承包商。
- 名称/主类别是否足够识别生产角色，是否存在明显不相关企业，关键词是否宽泛或存在遗漏。
- 企业真实存在、工厂与法人关系、产能设备、采购需求、官网电话邮箱真实性。
- Google相对Overture/OSM新增了哪些企业、企业级重叠/重复、召回率、精确率或商业价值改善。

当前标准许可和硬性策略不将Google名称、类别和经营状态派生为永久行业标签或CRM评分，也不做企业级跨源匹配。仅有结构校验，不将Google类别视为人工标准答案。业务相关性需可授权的独立来源证据；主动Google Maps查看也不是复制地点内容到CRM的许可。

### 15.5 费用、额度和数据安全

- 本轮实际3次Pro请求，账本保守预留 **US$0.096**，未超过授权上限。当前官方首个付费档为US$32/1,000次，本程序不假设账户剩余免费额度；[官方计费表](https://developers.google.com/maps/billing-and-pricing/pricing)。实际Google发票未核实。
- 历史总尝试由3增至**6**；历史保守累计估算由US$0.032增至 **US$0.128**。US$1预算保持不变，账本估算余额为 **US$0.872**。
- 原有Google ID及first_seen全部保留，ID总数20→38；重复发现的ID正常更新last_seen，不新增重复ID。
- [完整性与历史保持证据](../../../data/diagnostics/task3_3_pro_preservation.json)：两份SQLite的integrity_check均为 `ok`，Overture/OSM/人工复核及非Google业务表保持一致；历史Google运行、账本记录及授权文件完整。
- `.env`、provider配置、预算、策略、查询计划及所有历史授权/标记执行期间未改动；只有新增本次Google运行、费用、ID及安全证据。正式企业仍5个，review_actions仍0。
- [最终安全检查](../../../data/diagnostics/task3_3_pro_final_safety.json)：三个运行账本各1次，检查后新增真实调用0；当前Key未出现在检查的数据库、JSON日志及证据中；三个真实运行日志没有受限企业资料字段。
- 没有保存Google名称、分类、经营状态、第三方署名内容或衍生行业标签至数据库、CSV、日志及报告，也没有爬取Google Maps页面。

### 15.6 自动化回归与新增代码

真实批次结束后运行全量离线回归：**111 passed，0失败，11.59秒**，原104项加7项本轮新增测试。[最终JUnit](../../../data/diagnostics/task3_3_pro_pytest_final.xml)。运行时阻断socket、DNS和requests.send；浏览器测试使用模拟打开函数，没有发起Google页面请求。模拟响应仅作为代码验证，不替代第15.2节真实结果。

[回归后再次只读核对](../../../data/diagnostics/task3_3_pro_post_regression.json)确认真实尝试总数仍6、批次后新增调用0、非Google业务数据仍与第一次调用前备份一致，两份SQLite完整性仍为ok，111项测试无失败、错误或跳过。`git diff --check`及本轮新模块/脚本编译检查均通过。

新增测试覆盖：保存ID的官方URL、非法/未存ID拒绝、url-only不打开、显式打开一次、浏览器错误脱敏、CLI路径、真实请求结构保护、同一调用不重复、批次首错停、每词独立授权、三次US$0.096上限、额度不足零请求、历史批次标记不覆盖。

新增代码：

- `multi_source/google_pro_trial.py`：单次请求/响应校验、批次防重复、逐次授权及首错停机制。
- `scripts/validate_google_task3_3.py`：本轮明确授权的真实操作脚本，逐次配额检查/原子预留、每次备份、独立安全证据及数据保持检查；默认仍只离线预检。
- `multi_source/google_maps_link.py`：只从已存ID生成官方URL，用户主动打开单个浏览器页面。
- `tests/test_task3_3_real.py`：7项本轮新增测试。

修改 `multi_source/cli.py` 添加google-ids/google-open，更新README及本报告。没有新增数据库迁移或外部客户同步。

### 15.7 下一阶段实施建议（仅建议）

1. 继续把Google当作用户主动地图查看入口，CRM写入链路仍使用独立许可来源，不能将Google页上的信息抄写后改标为官网或人工来源。
2. 从已有Overture和独立ODbL设施候选中选少量行业样本，由业务人员用有权使用的官方资料、企业直接提供资料或合适的授权企业数据服务核实法人、主营行业和设施；保留逐字段证据及时间。
3. 对可长期管理的主体单独补充官网、公开业务电话和邮箱。核实来源使用条款、业务联系方式性质及CRM/导出许可，不默认公开网站支持无限自动采集。
4. 企业数据服务先核查合同的长期CRM、字段存储、导出/更新及终止后保留权，再做小样本覆盖/准确性验收；不因Google Pro付费就直接复制联系方式。
5. 在独立人工标签足够后评价行业规则，区分身份真实性、联系方式核实、行业相关性和采购需求，保持公司/工厂多地点结构。仍不宣称完整区域召回率。

**当前最终验收：三个固定关键词的Pro真实联网、合法响应解析、单页/预算限制、ID幂等存储、历史数据保护及离线回归通过。业务有效客户数量、行业准确率和跨来源新增客户未评估，不能用48次搜索命中或38个存量ID替代。该授权批次已结束，不再发起真实请求。**

## 16. Place ID用户主动查看入口

依据2026-10-11核对的[官方Maps URL规范](https://developers.google.com/maps/documentation/urls/get-started)，Search URL使用 `api=1`、必需query及可选query_place_id；带Place ID时优先解析ID。Maps URL不需要API Key。

本项目生成：

```text
https://www.google.com/maps/search/?api=1&query=Google+Maps&query_place_id=<已存Place-ID>
```

query使用程序自有的固定通用文本“Google Maps”，不依赖受限企业名称；如果Google不能解析ID，可能回退到通用搜索，不能误认已找到该企业。URL由标准库编码，固定https及google.com，拒绝非法ID和未存ID，不能注入其他站点或命令。

PowerShell操作：

```powershell
# 列出已有Place ID，只输出允许保存的标识
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-ids --limit 20

# 将下面的占位符替换为上一步选择的一个ID，主动在系统浏览器打开
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-open --place-id "已存Place-ID"

# 只生成URL，不打开浏览器
.\.venv\Scripts\python.exe -m verdantrock_leads.cli sources google-open --place-id "已存Place-ID" --url-only
```

此操作不调用Places API、不消耗程序的Places额度、不抓取页面，不自动批量打开。由Google Maps网站展示并署名内容，系统不取回、复制或保存企业详情；浏览器查看不改变内容使用及CRM限制，参照[Places政策](https://developers.google.com/maps/documentation/places/web-service/policies)。未额外改变或绕过服务条款。

实际已用一个真实存量ID验证URL构造（只输出检查布尔值）；没有替用户自动打开网页。打开分支和CLI入口已通过模拟浏览器测试，`browser_open_requested=true`只表示已交给浏览器，不证明网页加载或企业存在。

本轮所有真实搜索、代码、回归及报告已经完成。立即停止，不扩展全球搜索、调度、泛微同步、桌面界面或其他阶段。
