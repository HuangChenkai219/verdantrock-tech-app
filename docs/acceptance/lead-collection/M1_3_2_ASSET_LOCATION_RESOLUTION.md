# M1.3.2｜单资产定位障碍消除与最小补充调查方案

审查时间：2026-10-17T17:15:35.622174+08:00（Asia/Singapore）。本次仅本地审查与规划，外部HTTP **0次**。

## 1. 明确结论与当前身份

**WAIT：现有本地证据不足以把固定SG bbox可靠对应到一个精确Parquet对象，需要额外的有界调查。** 未发现明确禁止整个来源的证据，也未证明官方一定不存在空间索引，不能判定为BLOCK。未选第一个/最小/最大文件，未生成或签发TechnicalAdmission。

- 原Authorization ID：`m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`。
- 原Execution ID：`a7a21e88-7151-4204-a231-3a9eb7827dbb`。
- 原Scope：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`，本轮不生成新执行Scope或修改旧值。
- Release固定`2026-09-23.1`，SG / sg_west_tile8，bbox `[103.72613079999996,1.3299808999999998,103.84691169999996,1.40041635]`。
- 原状态waiting_metadata_admission；已有5/24次实际HTTP、446,417实体bytes；同UTC日已有Overture尝试5次，即时请求余量19次、实体余量33,108,015 bytes。本轮没有消费、重置、转移或预留这些额度。

## 2. 已审查的本地证据与发现

| 本地资料/能力 | 查到的内容 | 不能据此证明的事项 |
|---|---|---|
| 原权威provider_runs/provider_usage及真实执行目录 | 16个精确URL/Size/ETag、release、5次调用和三份文档；目录未截断 | 目录字段不含文件级空间范围；原STAC/目录响应未落盘，不能恢复未保留的子项href |
| 上轮四份报告、evidence.json及document_sections.json | 真实元信息、许可来源及待定点 | 派生审计JSON不是另一份独立空间索引 |
| src/verdantrock_leads/providers.py:45–75 | version只读取根catalog.latest；旧bbox读取通过Arrow S3FileSystem建立整个dataset、传入bbox谓词 | 没有持久化STAC树、每文件extent或对象版本索引；谓词不是服务端区域查询承诺，底层请求无法在旧路径逐一计量 |
| multi_source/overture.py | 旧兼容桥只预留一次logical extraction | 不能把它当作本次多对象定位的受控传输替代 |
| overture_controlled/trial.py及http.py | 根catalog、固定S3前缀列表、单资产白名单 | current_release只保留latest；parse_directory只保留URL/Size/ETag，未解析STAC子目录、Item、collection extent或asset spatial metadata |
| overture_controlled/parquet.py:98–125 | groups_in_bbox可利用一个已打开文件页脚中的四类bbox统计剔除不相交行组 | 它工作于资产已选定、footer已准入之后，不能在选文件之前凭空定位；缺统计会保留候选，不证明正命中 |
| RangeFile.cache | 单个读取器进程内的有限Range字节缓存 | 不是跨版本磁盘索引；本次真实技术Range为0，没有真实页脚缓存可复用 |
| data/geography及SGP boundary metadata | 新加坡行政边界资料，未引用Parquet对象 | 国家边界与官方文件分片之间没有自动对应关系 |
| 既有5条Overture source_records的source_url | 0条指向Parquet资产 | 旧地点ID/展示链接不能绑定当前16对象的release、size和ETag |
| 当前项目虚拟环境 | PyArrow已安装；overturemaps、duckdb未安装 | 不能声称本地官方客户端具有已验证的隐藏空间索引；未安装依赖或触发远程文件系统 |

针对data/diagnostics与data/geography的定位证据检查：327份UTF-8候选JSON/XML/TXT，单文件上限2MiB，跳过超限文件0份；排除测试、身份、管理及授权资料，不读取秘密。匹配这16个**精确文件名**的文本只有原discovery_review/evidence.json，它仍只是同一目录清单。另按文件名检查项目数据目录中的Parquet、catalog、manifest、index及metadata候选，未发现真实文件级空间映射。测试夹具和Mock端点均不作为官方证据。没有检查项目外所有用户/浏览器缓存，不宣称整台电脑绝无其他资料。

## 3. 还缺少的最小空间证据

至少需要一项可信、可复查的**文件级定位依据**：明确绑定release=2026-09-23.1、某个原清单精确URL及对应对象版本/ETag，并给出真实文件extent、行组空间范围或可验证的索引查询结果。若索引只给URL而未绑定版本，应有可靠对象身份补证；Size/ETag只能标识对象，不能证明地理范围。

只有空间范围支持与批准bbox相交，才有理由提出单资产候选；包络相交仍可能是假阳性，不证明存在实际SG地点或目标制造企业。确实的地点与业务匹配要在后续获准业务读取中验证，不强加“技术阶段之前必须先读到企业”的循环条件。

**目前无法建立该映射。** 全局/主题extent不等于每个asset的extent，不能把STAC支持bbox字段的一般规范当作Overture实际提供的文件级功能。不得推测文件part序号、UUID、大小、地理排序或名称C/A/B分片与SG位置有关。

补充的负面证据：现有parse_directory逐一处理该前缀所有Contents，不筛掉非Parquet对象；本次成功、未截断的清单中只有16个Parquet。因此在该次列举时点，没有列出同前缀的_metadata、_common_metadata或独立空间索引旁车文件。这个结论仅限该前缀和时点，不能排除其他目录或STAC级索引；无需为同一问题再次盲目列举该S3前缀。

### 官方访问路线的证据等级

- **已确认本地证据**：官方Places指南链接到根STAC，并展示官方Python Client/DuckDB按bbox提取的用法。
- **待验证**：根STAC是否含该release的子catalog/collection/Item、是否真的给每文件空间范围、是否含能定位本16个对象的索引。
- **不能假定**：存在可直接POST bbox的官方区域查询服务、存在某个固定spatial-index文件或每国分片、官方客户端只读取一个文件，或其内部Range能自动满足现有计量上限。
- 没有在本地取得真实子项href，因此不拼接`/2026-09-23.1/catalog.json`等猜测路径，也不把待验证URL列为已核实接口。

## 4. 最小许可补充：只覆盖技术检查

已保留CDLA完整正文与官方Places/Attribution副本，确认来源可能为CDLA-Permissive-2.0、Apache-2.0（Foursquare）及CC0-1.0（AllThePlaces）。原授权已明确接受有限原始Footer的内存接收风险，但不能替代许可。

**技术阶段的最小补充材料**：

1. 官方Apache-2.0正文，核对受许可内容的有限获取、内存处理及适用条件。
2. 本地Attribution已明确引用的Foursquare NOTICE全文，确认通知/转换声明与有无影响本次技术用途的具体附加说明；不预设其内容。
3. 保留当前release的官方来源许可声明和CDLA正文、hash，审核其是否足以覆盖候选文件所有可能来源的这次技术用途。无需先编造该文件逐来源条数或先读业务sources。

CC0官方来源标识已有本地证据；完整CC0条款细节仍未独立核实，可在确有影响时提出补充，但**不把未来CRM存储、营销、公开展示/导出或完整业务RightsGrant的所有材料倒置成有限技术检查的绝对前置**。不能因为细节未核就自动permitted；真实审核人须对限定技术用途作结论。

当前TechnicalAdmission只接受CDLA固定license_url，这不是“全文件只有CDLA”的证明。后续evidence_reference必须引用实际混合许可技术审核；现有字段能否充分表达该审核须由实际材料确认，不静默扩张模型或为通过校验改许可。业务RightsGrant继续在技术检查之后独立处理。

## 5. 建议提交的最小补充审批包：最多3次固定GET

**本次不执行、不签发、不分配新Authorization ID。** 以下是待用户单独批准的只读技术调查，不是原批次剩余19次的扩展用法。它旨在恢复遗漏的原始STAC可审查性，并补齐上述最小许可材料；不保证3次就能确定目标文件。

| 顺序 | 精确端点（GET，最多各1次） | 目的及本地依据 | 单响应实体上限 |
|---|---|---|---:|
| 1 | `https://stac.overturemaps.org/catalog.json` | 已有成功调用固定URL；这次原样保存JSON及hash，核对指定release的真实links/extent/assets，而非再次只取latest | 262,144 bytes |
| 2 | `https://www.apache.org/licenses/LICENSE-2.0` | 已下载官方文档中的真实链接；审核Apache正文 | 262,144 bytes |
| 3 | `https://opensource.foursquare.com/places-notice-txt/` | 已下载Attribution中的真实NOTICE链接；补技术用途通知证据 | 262,144 bytes |

整批最多**3次尝试、786,432 bytes（768KiB）实体**，失败及未知均计次；单响应256KiB。预期费用US$0，仅公开访问估算，未核实际账单；收费、认证或Requester Pays即停。无企业行、无Parquet、无Range、无下载全数据；不翻页、不重试、不自动重定向、TLS必须验证。建议沿用connect=5s/read=10s、受控30s读取期限；不是对操作系统DNS等所有阶段的绝对墙钟保证。

### 与原Scope/账本的关系

- 原授权、Scope、Execution ID、5次已消费及等待状态不变。3个调查请求**不进入原run、不借原19次，也不在本轮签发任何可消费记录**。
- 后续若批准，应使用同一权威UsageLedger上的明确只读调查范围及精确URL白名单，独立审计并保留原业务run。不建立第二预算库，不通过复制原批准文件或修改旧run放行。
- 当前原ControlledHTTP/MetadataCampaign不能直接执行这份新调查：发现分项5次已用完、新许可URL不在原白名单、waiting_metadata_admission只允许获准单资产Range。需后续获批后的**最小独立调查入口适配及离线验证**，复用原传输/预算设计，不改旧Scope或解除门禁。本轮不实施该入口。
- 新调查的3次/768KiB必须得到额外明确许可，不冒称仍只有原32MiB总批准。公司同UTC日总上限仍24；若在当前5次的同日执行全部3次，账本累计8次，原业务run虽仍只用5次，但当天全局最多还可16次，不能再消费19次至总计27次。
- 不延长原M1.3.2有效期；原业务恢复仍须在2026-10-23 00:00:00+08:00前及全部原门槛内。新调查审批不自动恢复业务执行。

### 保存、成功与停止条件

逐次先持久化预算预留，原样保存有界响应、官方精确请求标识、实体量、状态和SHA256；若有ETag/Last-Modified则如实记录，缺失不补造。对STAC只解析允许的JSON结构，保存原文供复查；文档只读文本，不执行HTML脚本或访问嵌入资源。任何不合格结构、超限、HTTP非200（包括3xx）、未知请求或安全问题停止调查，不自动试其他URL。

根catalog若已经提供真实文件级映射，离线校验对象与范围后再提交候选。**若只提供子项href，本次不自动跟随**：记录确切href、rel、节点ID、来源hash及为何可能帮助定位，形成下一步精确请求清单。当前没有这些真实href，不能捏造“已可执行”的后续STAC路径或预先授出同域通配符。

若没有任何可用映射/子项，则明确记录该路线未解决定位，不把200当作PASS，不无限继续抓文档。Apache或NOTICE审核也可能要求停止，不默认为宽松。

**最小可执行下一步骤**：用户审核这3个已定位的固定端点与上述独立调查边界；批准后先完成最小入口适配/离线验证，再由获准环境执行一次调查并保存原件。当前报告本身不构成联网授权。若用户已拥有合法取得的官方原STAC/索引副本，可先提供本地文件，优先离线审核并减少实际请求。

## 6. 单资产约束的结构性问题与未来建议（仅提案）

现有顺序是“先选择一个文件 → 获准读其footer → 才能看文件内bbox统计”。当缺少外置索引时，这构成**定位上的结构性循环**；不是所有国家都能靠一个文件或少数Range定位。现有16对象的组织方式未知，不能据此证明某国必在一个文件，或证明单资产访问一定不可行。

不能用试16份footer解决当前限制：即使每对象只读3次，也达48次Range，并违反单资产及技术3次上限；同样不能运行旧Arrow全目录bbox扫描，冒称只算一次HTTP。

后续独立变更可采用通用于各国的两段式规划，**不在本次实施**：

1. **资产定位阶段**：独立受控元数据能力，优先官方versioned index/STAC实际提供的文件extent；不存在官方索引时，只能在另获批准后建设来源可追溯的技术索引，或评估真正提供有界区域结果的服务，不能假定这些服务已经存在。
2. **稳定定位证据**：按provider/dataset/release/object URL/ETag或可信版本/checksum记录extent、CRS、精度、来源及验证时间；空间摘要只存获准技术信息，不保存无关列的原始统计或敏感值。旧索引不得套到新ETag/版本。
3. **区域选择计划**：bbox查询索引后生成0/1/N资产的明确计划及不确定性；若需多资产，先提出独立的数量、Range、字节、许可和解码上限，由用户审批，不把当前M1.3.2自动变成多文件授权。
4. **执行阶段**：仍走现有ControlledHTTP、唯一账本、版本锁定、RightsGrant、MapPlace及关系审核；不重写适配器、不按国家拆微服务、不引入第二预算权威。Country Source Router只选择具备经验证定位能力的路径，不失败后无限换源。
5. 如调整统一Provider契约、授权语义或共享数据所有权，先按Baseline v1.0作架构影响评估及必要ADR；本报告不是Accepted ADR修改或新能力实施批准。

## 7. 对M1–M4及当前交付的影响

| 阶段 | 实际影响 |
|---|---|
| M1真实双来源 | SG地图地点及真实跨来源关系验收仍WAIT；7条ACRA候选及既有M1契约保留，不伪造关联 |
| M2 | 已有Worker/ACRA隔离集成不受影响；来源无关准备可另行授权，不因地图定位推翻调度器；真实采集仍需相应正式准入及有界验收 |
| M3 | 既有业务API/地图Schema不变，来源无关代码可按后续任务推进；无真实地图样本时不声称已验真实地图数据链路 |
| M4 | 可准备已有隔离接口场景，但M1/M2真实业务证据缺口不能用模拟覆盖；是否调整实施顺序由用户决定，本轮不启动M4 |

桌面及正式SSO顺序保持用户既定安排，不因本报告启动开发/部署；生产访问仍关闭。

本轮没有业务代码、配置、ADR、授权或数据库修改，也不进行业务全量测试。只读核对仍为5次、446,417 bytes，原三库与上轮审核SHA256一致。集中安全证据见[data/diagnostics/m1_3_2_asset_location_resolution_evidence.json](../../../data/diagnostics/m1_3_2_asset_location_resolution_evidence.json)；本轮输出仅本报告及该审查证据，不含个人操作身份。

**结束状态：WAIT，现有单资产建议为空，新增HTTP=0，TechnicalAdmission=0。完成后停止，等待人工审查。**
