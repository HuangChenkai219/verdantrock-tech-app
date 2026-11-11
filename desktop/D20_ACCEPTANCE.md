# D20 统一核验与验收报告

日期：2026-10-26，新加坡时间。核验代码基线：`bc68711db4c53385f41844e71fd4bc2c710aaa35`。本轮只读核验、离线审核材料与覆盖更新；未改CSV解析器、Worker、身份体系或数据库模型。

**结论：真实CSV待审接收及候选核验通过；独立审核尚未批准，正式入库闭环未通过。** 不将HTTP200、有效候选、离线校验或已登记真实分类视为正式封存/Worker成功。

| 环节 | 实际结果 |
|---|---|
| 指定新回执 | `7a19d2d5-013a-4d61-9885-bc42ddd7bda4`，revision `0`，`real_official_csv`、`synthetic=false` |
| 新接收资料数量 | 已有1份完整待审接收；本轮重复接收、上传、下载均0次 |
| 有效真实候选 | 本次实际投影3条；非旧synthetic改标 |
| 去重 | 投影内重复/冲突0；当前隔离目标库为空；3个UEN中2个已见于正式历史库，1个未见于本轮检查范围 |
| 独立来源审核 | 已生成绑定真实证据的离线草稿；服务器匹配申请0、批准0，未代签/代批 |
| 正式封存 | 对应本回执0份 |
| Worker业务提交 | 对应本回执0条；本轮未调用业务写入 |
| Windows新增线索与重启回读 | 未执行；没有本次获准提交的新线索，不能宣布原生业务闭环通过 |

## 1. 回执、原Key与来源证据

固定localhost API健康、当前会话、CSV目录、指定回执及原Key查询均真实返回。当前admin会话具有SG范围，回执owner与当前员工一致；只读调用原ManagementService再次交叉核验。

- 原接收操作ID：`d409faa9-0d23-46de-9312-e95e7b2e7446`；原回执`completed`，返回指定pending ID。命令结果与当前对象一致。
- 接收成功审计：ID `43`，action `acra_csv_pending`，revision `0`，2026-10-26 12:04:52 SGT；这是接收成功，不是封存或业务提交成功。
- 文件：45,802,100字节；SHA256 `f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547`。
- 投影SHA256：`f64a4c77127717f01c3660f001a6341842c1c6ee2fc71cbfedf658cc343fa135`。
- pending payload SHA256：`cfaf9dd5c67b24f5f9129679509fb4cc92ac5ec3facb5d620ad75b97a25d623d`。
- 官方C数据集：`d_c0650f23e94c42e7a20921f4c5b75c24`；声明更新2026-10-14、下载2026-10-25 13:17 SGT。文件及声明与登记资产匹配；本轮未重新读取原CSV，也未新增官方联网核查。
- 来源类型仍为`user_attested_not_independently_verified`。结构、摘要及审计完整，不等于独立官方来源审核已经完成。
- 旧pending `90e223e1-efcd-4e9c-91b2-b864c29fb018`仍为`synthetic_fixture`，与新回执ID、分类及审计严格分开。

证据：`evidence/d20/api-read.json`、`receipt-review.json`、`runtime-and-dedup.json`。

## 2. 实际候选与质量结论

从新pending的实际投影经原`_pending_records`及当前RightsGrant重新验证，3条均满足UEN格式、SSIC `23951`、`Local Company`、来源快照状态`Live Company`；无投影内重复UEN。**状态来自2026-10-14数据快照，不声称已经联网确认今天的登记状态。**

| 审查编号 | 本次快照规则 | 历史UEN核对 | 业务结论 |
|---|---|---|---|
| C1 | 通过 | 正式历史库已有，同UEN同名 | 已知企业的新来源观察，不计为全球净新增企业 |
| C2 | 通过 | 正式历史库已有，同UEN同名 | 已知企业的新来源观察，不覆盖原人工结论或历史观察 |
| C3 | 通过 | 本轮检查的历史库未发现 | 待审候选；不保证全球从未存在，不保证Sales资格 |

完整UEN、名称、行业、状态和拟封存3条观察明细位于原隔离工作区的 `d20-review/approval-draft.json`，不在版本控制证据中复制实际行值。保留期与原pending一致，截至2026-11-25 12:04:38 SGT；材料索引保存摘要与路径。没有另建业务数据库。

扫描审计：141,022行＝141,015行不符合现有行业/类型范围＋4行非在营排除＋3条有效投影；invalid/personal_scope_excluded/duplicates/conflicts均0，未知列47列，未保存未知值。被排除行的逐条名称未进入原待审投影，本轮不重新读取原文件，不能虚构4条被排除企业的明细。

当前隔离目标 `leads.sqlite3` 的候选数0，因此目标内无UEN冲突；正式历史库候选7条，其中2条与本次一致。不同工作区不自动合并，不将目标库为空描述为全局没有重复。企业、经营地点、工厂及Sales状态仍独立；3条生产/工厂确认为unknown，Sales为pending。

## 3. 当前许可与独立审核材料

本次pending保存的RightsGrant与当前配置一致：SG、legal_entity、业务字段仅`company_name`，允许内部保存并要求来源署名；不保存地址、个人资料或未许可字段。六个登记身份输入只用于原受控准入/证据流程，不自动扩大通用业务字段或销售权利。独立审核仍须核实实际来源、用途、保留期限和字段范围；现有配置不能替代本次审核。

当前审核subject SHA256：`0f0cde22daf472be7ff2fbdc3ef36700caae8b6544d40b92dc9a38b0336ced49`。

- 处理代码SHA256：`1dd305d7827e8bbf52268c1369d4f017c8821ae88c3c6efd27a15a1abea6eb00`。
- 配置SHA256：`746b5165aa8676f95bba72d187baeb084649fa938c0a9472f928a21b6e7108a3`。
- 权利SHA256：`cd34a089422cd3d1fa7cd93ac265c16f265f2ab5d47f8fb438102bac4b6b7d85`。

`evidence/d20/approval-draft-index.json`绑定上述subject、pending revision、双摘要、原Key及私有完整材料摘要。草稿通过原AuthorizationRequest模型验证，**DRAFT_NOT_SUBMITTED_NOT_APPROVED**，没有服务器申请ID或审批结果；没有反复新建审批任务。

提议仅SG / sg_acra / registry_identity / ready_mix_concrete_manufacturer / 本文件版本，一次性零联网审核，request/daily request/cost均0。草稿窗口为生成时起45分钟，仅是提议，不是已生效批准；实际提交前须读取同一pending与最新subject，使用新的当前不超过1小时窗口，禁止回填或延长旧审批。

当前存在另一个启用的admin技术账号，但其issuer仍是隔离fixture。**账号存在不等于有第二名真实人员已经审核**；不能由代理切换fixture账号制造独立审批。需要由合法账号的实际操作者提交申请，并由不同的有效SG管理员独立审核；seal执行者须与原契约要求的审核人一致。

## 4. Worker与目标库的剩余条件

继续复用`official_csv_reviewed`、ManagementService、PublicationService、CsvAcraProvider/Registry、WorkerService及BusinessIngress，没有新建平行实现。

本工作区尚无绑定本回执的来源批准或seal。原D18启动器仍装配离线演练Provider；目标库虽为空且使用原权威候选模型，但尚无`business_ingress_meta`及`business_ingress_source_mode`，不能直接调用Worker即视为真实入库。

批准后仍需按顺序完成：当前独立来源审核 → 原封存事务及原Key回执 → 同一现有隔离目标的受控BusinessIngress初始化/CSV源装配 → 绑定真实seal与现行配置的发布/独立业务执行批准 → 原Worker事务 → API与Windows列表/详情/来源及重启回读。本轮未初始化、切换、发布、审批或触发执行。

拟处理3条来源观察中2条为历史已知企业，不能以“隔离目标新插入3条”宣称“3家全球新增”。实际新增/更新/重复须由获批原事务回执分别确认。不会写正式三库，也不会自动开Sales、CRM或E-teams。

## 5. Windows及进程归属

实际运行EXE为 `desktop/artifacts/windows/verdantrock-desktop-d19.exe`，SHA256 `1c5c4884fc259a919ef06ecfb95f14bd27bac009239c9a17503d7f701a977670`；与D19最终构建一致。

“绿磐科技 · D5 隔离开发工作区”是 `desktop/src-tauri/tauri.conf.json:16` 保留的静态窗口标题，**并不是当前工作区名称或版本判定依据**。实际目录仍为 `data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1`，管理器run nonce/创建时间/命令归属已核对，API端口41388；management0001绑定同目录，Worker authority `5075ac3c-534a-4fb4-b5f6-b38974996244` 也绑定原目录。没有迁移工作区。

本轮窗口处于最小化，未取得新的原生交互证据；没有业务提交，因此未执行或宣称新增线索与重启回读。D19历史只读原生证据只保留原历史范围，不冒充D20业务验收。

## 6. 定向检查与保护

`validation-checks.json`的9项只读/离线检查通过：pending完整性/revision、独立真实分类、实际3条规则验证、API与服务subject一致、投影篡改拒绝、保留期过期拒绝、pending不能冒充approval、原申请模型校验、无绑定批准或seal。拒绝检查使用内存副本及只读连接，不改真实对象，不伪造成功审批；没有重跑D1—D19全量测试或重建EXE。

`integrity.json`：469份正式数据/历史证据/旧D19成果摘要不变；24个受保护SQLite的integrity及foreign_key检查通过；原模板74文件、26截图不变。本轮不修改正式三库、历史授权或synthetic对象。功能目录与生成矩阵单独更新，不把覆盖门禁作为业务通过证据。

## 7. 人工操作与停止边界

请先审阅原隔离工作区 `d20-review/approval-draft.json` 的完整材料，重点确认来源声明、字段用途、3条观察及两条历史重复。没有独立当前批准前，保持待审；不需要重新选择/上传/下载CSV。

后续需要两类独立决定：合法不同审核人批准准确来源subject并允许封存；取得绑定真实seal、同一隔离目标与当前发布的Worker业务提交批准。两者均未取得，本轮在此停止。真实业务写入和Windows原生回读成功之前，不宣布完整入库闭环或生产就绪。
