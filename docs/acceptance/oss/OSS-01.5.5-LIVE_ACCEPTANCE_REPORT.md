# OSS-01.5.5-LIVE｜新加坡业务结项验收

**结论为 BLOCKED。** 已交付新加坡范围内的配置、调度、故障处置、评分及正式去向接线。实际工作区继续读回 4 个 ACRA 登记主体。现有地图地点、真实匹配、官网、正式线索及 SG CRM 客户均为 0。需要合适来源资产、相应字段权利和真实业务见证才能结项。

## 本轮实施

- ACRA 按数据集、SSIC 和主次行业字段分别校验权利，Router 与 Worker 使用同一约束。保持原 C 模式和 A、Others 的独立适配。新分片可显式声明允许的 Metadata 类型发现范围。已观测 Schema 指纹仍绑定单一数据集，CSV 前后证据保持可追溯。追加兼容范围时，旧观察的原适用期限仍受撤销及留存控制。[ACRA 集合](https://data.gov.sg/collections/2/view) · [SSIC 2025 官方分类](https://www.singstat.gov.sg/-/media/files/standards_and_classifications/industrial_classification/ssic2025report.pdf)
- 常设授权可审阅一至四个时段，期限最多 90 日并受来源权利更早到期约束。旧授权默认每日一次。持久 UTC 时隙防重，重启且仍在有效执行窗口时按原批次继续尚未开始的子任务。不同分片的未确定发送结果可按原执行 ID 核对并保守终结，原预算、回执和结果继续保留。
- 地图使用已固定摘要的新加坡真实行政轮廓、独立的本机渲染和许可过滤的地点投影，展示年份、署名及许可。地图没有道路图层，本轮未调用公开瓦片服务或外部地理编码。[行政轮廓元数据](https://www.geoboundaries.org/api/current/gbOpen/SGP/ADM0/) · [OSM 数据许可](https://www.openstreetmap.org/copyright)
- 双评分配置接入系统设置，复用 YAML 默认值、单一 Owner 和 Management 审计。支持两个权重、行业优先级、应用词、阈值、规则版本及审计历史。可按现行有效证据和配置重算投影。配置版本可重新读取，尚无逐企业的历史评分快照。
- 明确区分显式 `normal` 和 `safe-start`，沿用原桌面入口及既有身份。正常模式将主窗口正式线索与 CRM 转换接到现有应用服务。正式线索、CRM 两种权利用原生窗口集中审阅，最小字段为经核实的企业登记名称及 UEN。此次实际工作区仍无已批准去向。正式线索准入继续检查独立商业相关性及身份冲突。真实 CRM 创建或关联需负责人主动操作。

## 重大遗留与验收矩阵

| 优先级及能力 | 本轮证据 | 结项条件 |
| --- | --- | --- |
| P0 ACRA 全国分片 | 27 个已登记。A、C 与 Others 复用历史真实事务证据。24 个仍缺本轮逐数据集真实 Schema 和执行事务。 | 配置、审批及逐批取证，合法零记录只证明该次事务。 |
| P0 行业覆盖和容量 | 十个代码的主次匹配离线编译验证，二侧可规划。现有实际权利仍为主要行业 23951。 | 批准相应字段侧和行业。真实多代码及任一侧的跨批运行仍待验收。 |
| P1 初始及增量规模 | 沿用 Filtered Download 和既有文件检查点。每日 30 次为内部请求上限，最多 5 个按最坏额度预留的子任务。 | 27 分片同一查询至少需 6 个 UTC 额度周期。10 行业两侧拆分最多 540 个子任务、3240 次预留，至少 108 个额度周期。持久跨周期队列、增量跳过及完整覆盖证明仍缺。 |
| P0 实际地图地点、道路及融合 | 行政轮廓已进入构建。可用真实地点为 0。既有 OSM PBF 接收链可复用。 | 整区 BBBike PBF 标称 37 MB，已超现有 32 MiB 接收上限。可选更小区域按相同许可、接收和来源规则核验。SLA 道路公告 307.9 MB，未下载。需要获准候选及实际道路资产。 [BBBike 数据目录](https://download.bbbike.org/osm/bbbike/Singapore/) · [BBBike 区域提取](https://extract.bbbike.org/) · [SLA 道路资料](https://data.gov.sg/datasets/d_10480c0b59e65663dfae1028ff4aa8bb/view) |
| P0 关联、官网及证据 | 实际双来源一致 0，官网 0。复用既有匹配、关系读取和字段证据。 | 接入新隔离候选的关联、拒绝、解除、复核写入口，建立适用官网来源权利，再做真实样本标注和证据采集。 |
| P1 商业与可信度评分 | 权重独立，规则版本留痕并可重读，校验重复提交和过期会话。 | 真实融合样本评分校准、逐企业历史结果及产品专用规则管理仍待完成。 |
| P0 正式线索与 CRM | SG 正式线索、客户均为 0。桌面与本地 API 权限接线完成。隔离测试覆盖关联、幂等、回滚、重启。 | 核实业务证据及去向权利，验证真实准入、负责人转换和重启。自动准入、完整状态和字段导出仍有缺口。 |
| P0 手动、自动联合采集 | ACRA 单来源沿用原常设授权，自动计划当前关闭。多时段、共享账本和有限恢复经隔离验证。 | 真实 OSM／官网 Worker 及同一次任务的多来源执行、联合 Scheduler 实际触发尚未通过。 |
| P1 暂停、恢复、停止与异常 | 继续复用既有批次控制。按原执行 ID 的受控网络异常与重启恢复通过隔离验证。 | 实际运行中的暂停、恢复、停止，以及跨日分批续接仍需验证。 |
| P1 运行与后台 | 新统一 EXE 已构建并用原 Owner 启动。原生地图、评分与授权设置、CRM 总览可访问。两种 API 配置读回通过，回退副本已核验。 | 关窗背景模式、Windows 登录启动和重启恢复未结项。统一工作台部分未装配统计仍显示早期 SAFE_START 提示。 |
| P0 真实全业务闭环 | 4 个已有登记主体可读，真实地点、匹配、官网、正式线索及 SG CRM 客户均为 0。 | 至少完成一个有实际地点、官网、准入与负责人转换凭证的闭环，并用其他真实样本补充验证。 |

## 运行边界与证据

官方 Filtered Download 指南公布逐字段筛选及下载步骤。保持现有保守共享窗口。任意组合查询、官方日上限及 COMPLETE 所需覆盖证据仍未确认。完整 CSV 及 Datastore Search 保留待比较，既有九字段权利不包含接收 53 列原文。本轮未增加真实请求或费用。Google Places 保持关闭，Overture 保留补充来源用途。[Filtered Download 指南](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [官方 API 限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits) · [新加坡开放数据许可](https://developers.data.gov.sg/open-data-licence)

11 份已知本机业务、来源、管理和历史数据库的内容摘要在只读核验前后相同。真实候选保留原权利和到期约束。覆盖状态和本地测试见 [机器核验](../../oss/evidence/oss_01_5_05_live/verification.json)。ACRA、来源、地图、评分、CRM 和运行权限均保留独立结论。此结项仍处于新加坡工作范围。

## 续作记录 · 2026-11-29

**结项仍为 BLOCKED。** 上述首次验收内容和结论保留。此次完成了真实开源地图文件接收、道路提取及 Windows 原生地图显示，并在同一数据文件中取得一条真实目标场所样本。

| 事项 | 续作结果 | 仍需真实验证 |
| --- | --- | --- |
| OSM 文件接收 | 实际收到 39,083,260 字节。首次清单与资产校验和不一致，丢弃临时文件。第二次匹配来源公布的校验值，另固定 SHA-256。专用上限为 64 MiB，其他本地来源继续适用既有上限。批准后的投影和回执读回后，临时完整 PBF 已删除。 | 现有原生接收是首次受权接收。来源周期更新和旧版本留存还需验证。 |
| 新加坡实际道路 | 从同一份 PBF 截取新加坡官方边界内的主要道路。处理 3,418,774 个节点或路径原语，显示精选 6,500 条道路线段、14,782 个顶点。真实原生窗口显示道路和 ODbL 署名。 | 本地图层是主要道路展示子集，完整街道及导航范围未验收。 |
| 经营地点及融合 | 4 个现有 ACRA 登记主体未得到精确同名的已标记目标地点。原 Owner 在主窗口批准独立 ODbL 权利，1 个真实建材供应场所及 1 条接收回执已提交。关闭并重新打开主窗口后，仍可查看真实地图标记及来源详情。新增确认、拒绝、解除及冲突复核运行于原 Owner 和既有关系日志，记录引用及证据版本。 | 场所与登记企业的关联需要独立证据。当前新增真实关联和官网补全为 0。 |
| 正式准入与 CRM | 正式准入可读取明确获准且已复核的 OSM 商业相关性依据，原 ODbL 字段不写入正式表或 CRM。 | 目前本轮真实正式线索、CRM 转换为 0。后续仍需真实匹配样本、相应去向权利及负责人主动转换。 |
| ACRA 全分片和额度 | 27 个登记数据集均可进入同一个审阅流程。新增配置保持权限检查。合成验证原批次跨 UTC 日等待并续接，额度恢复后只领取未开始分片，保留原任务 ID、账本和 UNKNOWN。 | A、C、Others 保留历史真实证据。其余 24 个尚无真实采集事务。本轮没有批准新行业、提高日预算或请求 ACRA。真实多行业、增量和跨日运行仍未验收。 |
| 规模路线 | 当前可用的保守路线仍是 Filtered Download 加跨日队列。完整 53 列资料需要独立许可及临时处理核验。另一候选路线为扩大行筛选范围、保持九列的单分片投影，再顺序本机筛选；请求优势需实际验证。Datastore Search 的分页接口仍缺当前项目采用所需的跨页一致性证据。 | 无新的国家、供应商或完整 CSV 接收获准。官方每日上限仍不明确。 |
| 真实正常模式及后台 | 修复正常模式的可信监听校验。原生窗口显示调度宿主运行、现有自动计划关闭、定向 Worker 空闲。启用 Windows 登录启动可通过原 Owner 审阅，当前未登记。关窗未获准继续运行时停止领取新分片。 | 联合自动任务、关窗持续及 Windows 注销重登尚未实机验证。 |

逐企业历史评分快照、产品专用规则、自动准入和完整跟进及字段导出仍留在重大遗留清单内。新样本可以在地图定位，其名称是地点标签，尚无可核实的法人 UEN 或官网关系。当前仍不能验证销售线索进入 CRM 的真实业务闭环。

首次验收记录的 11 份数据库再次核对。独立本机 ODbL 库发生了有回执的实际写入，其余 10 份数据库摘要一致，包含正式企业库、CRM、Worker、管理、既有候选库和协议库。

[BBBike 新加坡目录](https://download.bbbike.org/osm/bbbike/Singapore/) · [源资产校验清单](https://download.bbbike.org/osm/bbbike/Singapore/CHECKSUM.txt) · [OpenStreetMap 许可及署名](https://www.openstreetmap.org/copyright) · [Filtered Download](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [Datastore Search](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset) · [续作机器证据](../../oss/evidence/oss_01_5_05_live/continuation.json)

## 续作记录 · 2026-11-30

**结项仍为 BLOCKED。** 新加坡 OSM 实际新增 2 个目标场所，累计 3 个。新包已经原 Owner 审阅并提交，独立 ODbL 库保留 2 份真实接收回执。统一 Windows R3 客户端通过原启动器进入正常模式，启动后本机 API 读回 3 个有权场所及 4 家历史登记主体。[覆盖扩展证据](../../oss/evidence/oss_01_5_05_live/coverage-expansion.json)

| 事项 | 本次可核实结果 |
| --- | --- |
| OSM 获取和筛选 | 从原新加坡目录重新收到经发布校验值核验的 39,083,260 字节 PBF，SHA-256 与上次一致。扩展了可解释的建材业标签及有经营者的场所识别。地理范围检查前命中 9 次，其中 4 次因缺少足够场所身份排除，5 条境内合法观察折叠为 3 个稳定地点。现有样本无网站标签。所有合格地点均已纳入，无截断。发布源和项目筛选范围以外的全国覆盖未知。道路仍是已验证的 6,500 条主道路展示子集。 |
| 实际企业身份 | 公开行业目录及企业官网交叉支持 1 个场所作为定向核验样本，对应名称的候选数据集为 P。另一既有登记主体已取得公开企业与经营地址证据，PBF 没有对应地点。主窗口已实测从真场所打开登记企业建议。当前真实确认关联 0，应用官网补全 0，正式线索 0，SG CRM 客户 0。现有实际去向权与网站适用范围仍需补齐。 |
| ACRA 定向及批量路线 | 编译并隔离测试单分片、固定九字段、精确名称或 UEN 的 Datastore 请求，限制返回 2 条以报告歧义。B 分片的原九字段数据权及常设执行均已读回原 Owner 回执。主窗口只发起一次手动 B 批次。历史 A、C、Others 加本次 B，共 4 个分片具备真实事务证据。扩大行范围仍需相应数据权、真实响应大小及完整性证据。 |
| B 分片真实验收 | 查询主行业 SSIC 23951、Local Company、Live Company。5 次请求均结算，HTTP 顺序为 200、201、201、200、200。前后均识别 53 列源 Schema 及 9 列投影，观察一致。188 字节 CSV 为表头及 0 数据行，文件检查点、版本快照和 SourceReceipt 已持久化。CandidateReceipt 已提交 0 行，覆盖完整性 UNKNOWN。中心账本当日使用从 10 增至 15，剩余 15，费用 0，无未决请求，定向 Worker 退出至空闲。 |
| 正常模式与回归 | 本机调度宿主已运行，自动采集关闭，定向 Worker 空闲，后台和登录启动关闭。构建统一 R3 Windows 客户端，保留 R2 回退副本。5 个定向测试文件共 53 项通过。真实自动联合任务、实际生命周期、跨日续接、后台及重启调度仍待验证。 |
| 跨账号接管 | 更新现行项目规则并加入单一交接记录。接管时核对本地仓库、身份、进程、任务、账本及最新验收，避免重入真实事务。原有任务和结项标准继续有效。 |

当前 23 个分片仍缺真实事务证据。P 是下一项可定向验证的分片，精确查询及行业适用范围仍须取得有效权利与执行准入。公开资料核实仅建立候选线索，仍需可复用的软件证据及真实审批。Overture 现有配置仅覆盖原获准范围，新加坡 Places 资产及适用权利未启用。大规模九字段投影和完整文件路径仍待实际准入及容量验证。

[交接记录](../../HANDOVER.md) · [OSM 来源和署名](https://www.openstreetmap.org/copyright) · [ACRA B 目录](https://data.gov.sg/datasets/d_3a3807c023c61ddfba947dc069eb53f2/view) · [ACRA P 目录](https://data.gov.sg/collections/2/datasets/d_181005ca270b45408b4cdfc954980ca2/view) · [BCA 预制建材公开目录](https://www1.bca.gov.sg/docs/default-source/docs-corp-news-and-publications/publications/for-industry/buildability-series/standard_prefabricated_building_components_lowres.pdf) · [官方搜索契约](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset) · [Overture 署名要求](https://docs.overturemaps.org/attribution/)

## 续作记录 · 多行业执行与补充来源

**结项保持 BLOCKED。** 日常统一启动器默认进入 `DEV_LOCAL_NORMAL`。显式 `safe-start` 仍可用于诊断，`worker-enabled` 用于隔离合成测试。R4 由原 Owner 工作区启动，通过主窗口及本机接口读回四个登记主体、三个真实 OSM 场所和两份原接收回执。自动计划关闭，调度宿主运行，定向 Worker 空闲，后台和登录启动关闭。生产部署和发行沿用独立授权。

| 工作线 | 实施与验收 |
| --- | --- |
| P 分片精确身份 | 沿用原真实场所及公开交叉线索，从官方目录核对 P 数据集。新增九字段投影、元数据内外列映射、单一名称或 UEN、单侧行业范围及歧义检查。返回额外列、行业不一致、身份无法验证或内容不适用均拒绝。本轮仅验证受控夹具。现有部署尚无 Datastore 专用的原生签发、计量发送和候选入库链，P 实际请求 0。 |
| Overture 新加坡 | 真实读取 `2026-11-18.0` 官方 STAC 资产索引。16 个 Places 分片中只找到一个相交分片，原片覆盖跨境范围，有 732,082,173 字节及 5,677,840 行。新增受控新加坡 GeoParquet 导入，可按授权版本、区域、数量和字段进行本地批式读取，精确行政边界裁剪，保留逐条数据来源和适用许可，排除联系方式。仍需获准的区域与列投影、当前权利回执和实机接收。真实 Places 内容请求 0，新增真实场所 0，直接 OSM–Overture 配对待接线。 |
| ACRA 批量规模化 | 在统一主窗口集中选择多个行业和主次字段，支持手动与计划的组合授权和执行。现行 Filtered Download 使用多个独立 `EQ` 子任务，核验分片、代码及匹配侧。每个子任务有独立执行键，共享原账本和跨 UTC 日批次。计划设置沿用原 Owner 启停、时间和状态校验。真实宽行九字段投影仍需要扩大行范围的处理权、正式发送路径、运行大小和截断证据。本轮未发起新的行业数据采集，实际事务仍为 A、B、C 和 Others 四个分片。 |
| 官网与销售闭环 | 增加获准 HTTPS 页面和商业字段范围校验，融合投影接入稳定 Enterprise ID。实际官网来源执行权和留存依据仍待核实。已确认关联、应用官网补全、正式销售线索和 SG CRM 客户均为 0。 |

定向回归见机器证据。另有一个 D6 旧 ACRA 夹具仍传入现行 `sg_acra` 模型拒绝的关键词。两项正式线索 HTTP 路由用例在本轮组合测试中停滞，未计为通过。历史数据、运行配置和真实请求的证据分别保留。

[本轮机器证据](../../oss/evidence/oss_01_5_05_live/identity-and-scale.json) · [官方 Datastore 参数](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset) · [官方下载参数](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [Overture 资产索引](https://stac.overturemaps.org/2026-11-18.0/collections.parquet) · [Overture 署名](https://docs.overturemaps.org/attribution/)

## 续作记录 · P 分片精确核验

**结项保持 BLOCKED。** 已装配统一 Windows R5，在原 Owner 的 `DEV_LOCAL_NORMAL` 会话打开专用原生审阅。审阅同时呈现新增 P 数据使用范围和本次一次性执行，分别留下审计记录。Worker 在原共享账本内最多发送一次元数据和一次 Datastore 请求，仅在原九字段、单一稳定标识或精确名称和获准行业侧内处理。候选回执保存 JSON 查询证据及验证摘要。单次身份查询与行业批量覆盖独立计数，仍有 4/27 分片具备实际行业批次事务证据。

首轮由原 Owner 确认后，P 数据权生效。元数据 HTTP 200，12,872 字节，九字段契约核验通过。Datastore HTTP 200，1,639 字节，格式校验失败。2 次真实请求均已结算，费用为 0，无待对账请求。无 CandidateReceipt 和新增候选。原响应未保留，首次拒绝的具体字段或应用错误无法从现有证据恢复。修复已知次要 SSIC 缺失标记在适配前的校验顺序，并记录固定错误类型和脱敏结构信息。精确范围、行业证据及内容筛查仍严格核验。

修复后 Python 定向验证 13 项通过，Rust 验证 56 项通过。覆盖 `SOURCE-ACRA-DATASTORE-CAPTURE`、`SOURCE-ACRA`、`WORKER-RUNTIME`。R5 构建和主窗口打开已核验，R4 可回退。自动计划、后台和登录启动保持关闭。P 数据权可复用，重新发送需要本次复测的 Owner 执行确认。Overture 尚待区域资产授权，实际企业关联、官网补全、正式线索和 CRM 转换均待完成。

[P 核验证据](../../oss/evidence/oss_01_5_05_live/p-exact-lookup.json) · [开发交接](../../HANDOVER.md)

### 复测及响应契约修复

原 Owner 通过统一主窗口授权第二次单次核验，继续使用已生效的 P 数据权。两次真实请求均为 HTTP 200，元数据和 Datastore 分别为 12,872 与 1,639 字节。两份完整响应均先写入独立 SHA-256 检查点，再记录脱敏结构，之后才进入业务解析。原始响应未保存。两次请求已结算，费用为零，UTC 日预算剩 26 次，无待对账。Datastore 返回一条具有精确九列键的记录，但九项字段描述均缺可识别的 `id`，本次未提交候选。

用 data.gov.sg 官方文档的非 ACRA 公开示例确认显式投影可返回空字段描述。新增兼容只接受九个空对象，且必须有非空、键集精确、各值及范围均通过校验的行作为列名证据。混合描述、额外字段和无法独立证明列名的零记录继续拒绝。真实业务结项仍为 BLOCKED。 [官方接口文档](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)

原 Owner 通过统一主窗口批准修复后的单次复测。第三次两阶段均为 HTTP 200，两份响应均有解析前完整指纹及结构检查点。实际收到九个空字段描述和一条精确九列记录。通过企业筛选、值校验、权利校验及隔离事务后，提交一份 CandidateReceipt 和一条真实登记观察，主窗口已读回。两次请求结算，费用为 0，日预算余 24，无待对账。P 增加一项真实精确身份验证，行业批次保持 4/27。43 项定向测试通过，含空字段描述的隔离候选事务另行复验通过。地点关联、网站字段留存及正式去向继续按独立证据与对应权限办理。

### 共用响应留证及规模化补充验证

**结项保持 BLOCKED。** `source_response_fingerprint.v1` 统一记录 HTTP 状态、规范媒体类型、字节数、完整 SHA-256、解析器与契约版本、执行和 Usage ID。JSON、过滤下载 CSV 及 Overture 分段读取采用该契约。CSV 与 JSON 已用断言验证指纹先于解码，脱敏结构只保存获准键名、类型、缺项和计数。拒绝采用固定阶段和错误码。不可证明完整的响应不生成完整指纹。首轮 P 格式失败的具体根因仍为 UNKNOWN。

第四次 P 实机执行由原 Owner 单次批准，沿用现有 P 权利。HTTP 状态均为 200，响应分别为 12,872 与 1,639 字节。新版结构和完整指纹均已持久化。结算两次、费用零、没有待对账。复测确认与原观察相同，只生成本次事务回执，原候选及复核状态保留，重启后主窗口读回该候选。当前有一个 OSM 地点建议，待 Owner 检查原登记观察。官网补全、正式线索和 CRM 未发生本轮写入。

Overture 官方相交资产 HEAD 声明 Range 支持并返回 732,082,173 字节总长，探测没有接收实体正文。稀疏范围读取复用预算、ETag、PyArrow 嵌套列、安全统计裁剪和 Shapely，独立计量实际 HTTP 实体字节与输出字节，并采样进程 RSS。隔离测试证明能跳过域外组及联系人页。真实新加坡 Places 范围及字段权利仍待 Owner 核准，实时 Worker 发送入口仍待接线。本轮没有接收跨境原片或新加坡 Places 正文。

data.gov.sg 官方公开非 ACRA 样例经 Initiate、Poll、GET 实测。无行过滤、仅指定列返回 66 行和 335 字节，同列两个不同 `EQ` 返回表头和 0 行。该实证支持继续评估九字段宽投影和本地多行业筛选，不能据此推断 ACRA 全量完整性、真实体积或许可。宽投影已有容量受限的本地流式校验，实际 ACRA 宽范围接收权、响应上限和完整性仍待验证。真实行业范围仍为 4/27。

D6 旧夹具改用既有显式登记行业范围，并修复离线公共过滤器误以地图关键词排除已筛选 ACRA 数据的问题。原两项正式线索 HTTP 路由用例在受限 Windows 沙箱的 Python 回环 socketpair 初始化前停滞。在正常本机回环权限下原断言通过。定向回归按不同测试文件分组统计为 40、16、7 项，共 63 项。

补查历史 Overture 传输用例 `test_no_native_s3_session_retries_or_proxy_secret_logging`，该用例直接调用裸 `live_session()`，被既有 Worker Gate 以 `worker_execution_required` 拒绝。对照 `4973e37` 源码确认该拒绝早已存在。本次保留该失败用例和生产门禁，重测应使用正式 Worker 发送入口。

[本轮机器证据](../../oss/evidence/oss_01_5_05_live/response-and-scale.json) · [官方过滤下载契约](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset) · [公开样例](https://data.gov.sg/datasets/d_f74e5ee9575e98ba439bee67e8f9b097/view) · [Overture 发行索引](https://stac.overturemaps.org/2026-11-18.0/collections.parquet)

### P 原登记观察人工复核

复用已入库的 P 原候选和来源回执。本次没有重发该企业登记请求。原 Owner 的 `evidence_usable` 决定已持久化，复核动作、操作 ID、版本、原候选、快照和来源回执绑定均在本机核对。统一 Windows 主窗口显示一项可审阅的 OSM 地点建议且无身份冲突。已预填政府公开名录链接，等待 Owner 对地图位置与运营场所作最终确认。[政府名录](https://file.go.gov.sg/migrant-worker-dormitories.pdf) · [企业设施页面](https://pohcheong.com/plants-facilities.html)

关联前，后端和主窗口读回商业价值 40/100、数据可信度 55/100。当前无已确认地点，正式线索预检返回 `commercial_evidence_missing`，P 的正式线索与 CRM 去向均未获准。企业官网仅用于人工交叉核对，未采集其页面内容入应用，未确认可自动提取及留存的授权依据。正式线索、官网字段与 CRM 均未写入，结项仍为 BLOCKED。[本轮机器证据](../../oss/evidence/oss_01_5_05_live/owner-review.json)
