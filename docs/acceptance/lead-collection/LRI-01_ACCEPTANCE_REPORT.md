# LRI-01：真实执行边界与旧采集入口接管验收报告

- 日期：2026-11-17至2026-11-18（北京时间）；工作区：D:/Thoma/Codex files/verdantrock-tech-app。
- 任务依据：[LEAD-REAL-INGRESS-AUDIT-01_ACCEPTANCE_REPORT.md](LEAD-REAL-INGRESS-AUDIT-01_ACCEPTANCE_REPORT.md)、原实施路线、findings/source/full-chain矩阵及AGENTS。
- **结论：LRI-01技术边界验收通过；真实Provider网络接入、真实Owner治理和ACRA正式入库仍未验收。** 没有把技术拒绝当作真实采集成功。

## 一、目标、范围与方案

本轮只处理LRI-F01/F02：旧采集不能自行越过原Worker、原授权/预算或在拒绝前写下旧Run/claim。旧调用没有合法计划、当前操作者、原Operation和现代预留的完整绑定，不能安全地将旧参数“自动转换”为新任务。

采用批准方案B：旧实时调用在副作用之前明确拒绝；方案A沿用已有的原Worker受控入口。**没有新增把任意旧CLI自动转为Worker请求的桥，也没有新增真实网络Provider注册器。** 对已有合法计划，仍使用原Management/Publication、鉴权Worker API和原Operation Key执行；旧调用不能用enable_once、环境确认、测试标记或旧一次性授权取得新权限。

未新增Worker、账本、调度器、Owner、业务写入权威、数据库Schema、生产依赖或API路由；未改Worker/ExecutionFence/UsageLedger/BusinessIngress实现。保留来源解析、身份/许可、CSV零网络、UNKNOWN及并发锁规则。

## 二、修复的实际断点

1. sources search/google-test/details在读取边界、凭证或生成旧Run前拒绝；collect/scan（包括会联网的dry-run）返回固定worker_execution_required。
2. 旧search_source/planning不再默认创建在线适配器或独立任务；真正在线适配器不能冒充离线注入。中央库、当前桌面权威标记和OSM第二库在任何备份/claim/provider_runs写入之前核验。
3. 默认/标准HTTP Session、requests模块、标准bound/function/partial发送器被拒绝；Overture未固定STAC获取和原生S3工厂关闭，不能用一次arrow_extraction掩盖底层GET。
4. ACRA pilot/batch/version/diagnostic/metadata在旧授权claim之前拒绝；只读目录/预览不变。已有原Worker的OfflineAcraTransport和RequestAuthority继续使用原唯一消费事实，calls只作镜像。
5. Controlled Overture试验、footer及supplement在campaign claim之前拒绝；冷地理下载与旧官网默认wire也不会逃离预算边界。
6. 10个旧ACRA真实专用宿主execute、8个Google/Overture混合脚本实时分支和D14共享宿主父/子均已提前停用。D10源码属于499保护组，已精确恢复原SHA，保留原意图独占创建、已消费与过期门禁，不视为可再次运行的采集入口。prepare/status/verify及离线协议仍可用于读取/分析，不能重新激活实时采集。

```mermaid
flowchart LR
  Old[旧CLI / 试验宿主] --> Deny[无原批准计划和Operation：明确拒绝]
  UI[原桌面 / 鉴权API] --> M[原Management与Publication]
  M --> W[原Worker / Run / 租约]
  W --> F[原ExecutionFence与唯一UsageLedger]
  F --> T[明确合成传输或已批准的本地包]
  T --> R[原回执 / 检查点 / 原Key恢复]
```

实际接管矩阵共35个入口组/宿主记录，含真实文件、函数、行号和SHA；这不是35个新Provider。见 [entry-takeover-matrix.csv](evidence/lri_01/entry-takeover-matrix.csv)。

## 三、D10/D14/D15历史摘要与状态保护

先核对实际结果：D14为response_schema_stopped、projection_saved=false，7条响应记录不能算合格企业；d14_acra_capture/received-projection不存在。D15无执行目录和捕获包。没有当前有效真实投影依赖旧宿主摘要。

D14/D15本轮只停用execute/child；host_sha、verified_projection及其严格比较保持原实现，**没有增加旧digest豁免、改签审批或伪造六回执**。原宿主源码SHA由本轮baseline保留，原HTTP200/失败回执字节不变。源码修改后的新host_sha如实变化，旧执行批准不能授权新代码。

D10保护核验首次发现本轮增加4行造成摘要漂移，已只撤销这4行并按冻结SHA确认原换行字节后恢复；原保护基线不改。新测试核验实际已消费意图及过期时间，并在隔离意图中验证child在新attempt/HTTP之前拒绝。原源码不改，未来若需要替换该宿主必须独立迁移，不能清空旧意图重新授权。首次保护失败与精确恢复记录均保留。

D15原status路径会先检查执行binding，在实测中已出现reviewed_code_or_proposal_changed；现状态查询复用原next_trial_status，只读且can_execute=false。D14原status继续读取历史失败结果。本轮新增测试核对旧结果摘要不变，并未通过重发请求修复Schema。

## 四、授权、预算、幂等与恢复证据

| 验证范围 | 结果 | 证据与限制 |
| --- | --- | --- |
| 默认未授权旧调用 | PASS | 请求/DB/claim/凭证陷阱位于被拒绝调用之后；无enable_once旁路 |
| 标准HTTP模块/Session/绑定与partial包装 | PASS | 不把标准真实发送器当fixture；未知恶意Python代码/文件篡改不属于该兼容性边界 |
| 原Worker领取/并发/租约 | PASS | 本轮重新运行原M2及D26.4契约，含独立进程竞争 |
| 来源未授权、预算不足、当前权限撤销 | PASS | 原围栏与原价格/预算准入，不创建第二消费事实 |
| 自动开关、手动触发、暂停/继续/停止 | PASS（隔离后端） | 原测试覆盖，不代替本轮Windows原生点击 |
| 同Operation、Run和Usage重放 | PASS | 新success/timeout两份原ID快照；重开后一个Run/Usage，无第二交接 |
| UNKNOWN | PASS（合成） | 原预算和并发占用保留，不释放、不换Key、不自动重发 |
| 真实请求、真实费用、正式入库 | NOT RUN | 本轮禁止；synthetic计数不是实际账单 |

新快照在runs/acceptance-final-02中，明确标记FIXTURE / SYNTHETIC，记录原Operation/Run/Plan/Usage、原引用、状态及重开前后交接次数。隔离测试库允许合成写入；正式数据库没有测试写入。零网络CSV依旧Usage不适用，没有人为增添Usage。

## 五、旧功能兼容性

线索/历史任务/来源诊断/预算读取、字段及国家过滤、Google ID-only保留规则、离线OSM/PBF、原ACRA协议Worker和ASGI接口均有本轮定向回归。来源解析/分类、独立ODbL存储、人工准入和原回执逻辑保留。未修改React/Rust，原页面/固定原生桥的文件摘要保留；Windows页面连接取得的是静态桥与后台契约证据，**未声称新取得原生点击/真实数据回读**。

两份旧单元测试随接口收口精确适配：Google协议先解码固定内存batch再交给离线暂存，保留所有ID-only/不泄露原断言；官网旧raw-wire测试改验拒绝发生在TLS/流读取之前，明确停用默认发送。没有删测试、放宽真实来源许可或移除预算断言。

旧一次性真实宿主的正向历史验收不代表现退役入口仍可执行，其原始报告及失败证据保留。本轮未重跑所有历史正向宿主脚本测试，不宣称历史全量回归通过。若未来将这些用例纳入全量CI，应按“退役拒绝+独立协议/历史回读”契约整理，不能重开旧发送能力使旧测试变绿。

## 六、本轮测试与首次失败

最终唯一业务/兼容测试：**365项，365 PASS、0 FAIL、0跳过**。详见test-summary.json。目录覆盖的19项检查另外统计，不重复计为业务用例；后续原生/真实授权不在数量内。

本轮最终XML选择acceptance-final-02、worker-contract-01、final-compat、client-compat-final；OSM14项复测与final-compat重叠，不重复计入。所有RED、中间错误和复测XML/日志保留。包括：最初临时目录父路径缺失、错误函数名；拒绝前副作用复现；离线stats仍访问已移除HTTP实例；标准模块/claim/第二库漏点；AST夹具缺__package__；以及退役wire的旧测试合同。修复测试装配不降低断言，行为修复保持最小范围。

受限沙箱中的早期组合测试停滞/未形成完整XML，compatibility-01、02和core-final-01不推断PASS；部分进度日志保留。Windows asyncio/TestClient与PBF子进程在本机回环权限下复测，进程仍拦截非回环DNS/连接及Requests真实发送；一次loopback-check通过。其授权不构成真实Provider请求批准。

P2/P3跨平台发行、无关性能及全量历史预算算法NOT RUN；未制造额外真实来源数据。历史D/OSS旧结果未重复计入本轮。

原check-feature-coverage.ps1已分别以Render和无参数方式通过，归档位置、任务目录、19项覆盖检查及派生漂移检查均通过。附加全工作区git diff --check为FAIL：4份活动JSON的CRLF被Git报告为行尾空白；48份本轮源码/测试文件的独立diff检查为PASS。原始输出见[whitespace-review.json](evidence/lri_01/whitespace-review.json)。未为消除此非业务格式告警而全仓转换换行或修改Git检查设置；该项不计入365项业务测试。

## 七、文件、Schema、API、依赖与Git

实际修改48份既存源码/测试文件，主要是提前拒绝与隔离目标检查；完整逐文件before/after SHA见source-change-register.csv。新文件为test_lri_01.py、本报告及本任务独立证据；活动catalog/INDEX和原功能覆盖目录由原工具同步。文件准确清单与SHA见delivery-manifest.json。

受影响源码的既有功能映射：ACRA-BATCH、ACRA-FILTERED、ACRA-PROMOTE、ACRA-VERSION、COVERAGE-GOVERNANCE、DATA-BACKUP、ENRICH-DISCOVER、LEGACY-COLLECT、LEGACY-EXPORT、LEGACY-LOGS、LEGACY-REVIEW、OVERTURE-ADMISSION、PLAN-EXECUTE、PLAN-GEOGRAPHY、PLAN-STATS、QUALITY-CLASSIFY、QUALITY-REPORT、REVIEW-SALES、SCAN-TILES、SOURCE-ACRA、SOURCE-ACRA-DATASTORE-CAPTURE、SOURCE-ACRA-RECEPTION、SOURCE-COMPARE、SOURCE-GOOGLE、SOURCE-OSM、SOURCE-OVERTURE、SOURCE-USAGE、WORKER-BUDGET。另以原契约回归WORKER-AUTHORITY和WORKER-RUNTIME。共享文件映射不代表其中全部功能重新验收；各功能对象的授权、原生和E2E状态保持原样，未批量提升。

没有修改数据库Schema/API路由/生产配置/依赖锁/来源许可/预算/Owner政策；没有升级PyArrow。未修改worker/service.py、runtime.py、execution_fence.py、provider_accounting.py、UsageLedger和BusinessIngress实现。

开始main / da99f8f4b417526aad25c5ca9f50497db986fe94，8个既存tracked修改、888个原未跟踪、暂存为空。baseline在首个本轮helper后记录独立状态，不能把全部未跟踪文件视为本轮新增。原有成果未清理、未切分支、未暂存/提交/推送。最终准确Git状态和保护结果见final-integrity.json。

正式三库、31库保护组、23库额外核验、499保护文件、39路径基线、3迁移副本、历史报告/证据、89问题与23禁用候选均以原摘要核对；不重签历史基线。未把当前源码授权修改假称为“源码完全未改”。

## 八、验收标准逐项核对

| 条件 | 判定 | 依据 |
| --- | --- | --- |
| 旧实时入口不绕过唯一Worker和预算 | PASS（本轮支持入口范围） | 默认/标准客户端、实际在线adapter、旧脚本父子均拒绝；无新许可标志 |
| 可安全委托的入口受控接管 | PASS（复用已有入口） | 已批准计划继续通过原Worker/API/Operation执行；旧参数缺合法绑定不隐式转发 |
| 不能安全委托者明确拒绝 | PASS | worker_execution_required；不创建替代Key/Run/Usage |
| 离线和历史只读保持 | PASS（定向范围） | PBF、记录、ID-only、预算、状态与API复测；不包含退役真实host正向执行 |
| 幂等、并发、控制与UNKNOWN | PASS（隔离合成） | 原契约重跑+两份原ID重开快照 |
| 无未授权真实发送/正式写入 | PASS（本轮执行记录） | 测试外网拦截、正式库摘要；没有真实Provider调用 |
| 原生产数据/权限/依赖/历史证据 | 以final-integrity最终核验为准 | 任何非预期漂移均不得判通过 |

## 九、遗留问题与下一阶段依赖

LRI-F01的“受控执行边界”与F02的“旧入口默认拒绝/单一消费权威”完成本轮技术收口，**不将D6-PROVIDER-CONTRACT等更广历史问题关闭**，唯一问题台账ID/状态不变。F01的真实网络Provider组成仍须后续按来源单独准入，当前ExecutionFence只接合成传输的事实没有改变。

距离ACRA真实正式入库还需要：唯一Owner本人当前身份/政策与精确来源/目标授权；合法当前版本/字段/许可/接收包；Single Owner封存/Publication及原Worker绑定；获准唯一目标的非空历史安全接管；同一target receipt的Windows回读/复核；最后验证真实自动时隙。Filtered/Datastore/人工CSV/保留数据必须分开，登记SSIC不当作工厂或客户证明。

LRI-02可以交负责人审阅，但本轮不启动。真实请求、生产目标与依赖升级均需各自明确授权。没有自动启动LRI-02/03、R3-04-03或任何下一任务。

## 附件

- [旧入口/原Worker矩阵](evidence/lri_01/entry-takeover-matrix.csv)
- [源码修改清单](evidence/lri_01/source-change-register.csv)
- [唯一测试及全部尝试](evidence/lri_01/test-summary.json)
- [授权/预算/原ID与UNKNOWN验证](evidence/lri_01/authorization-budget.json)
- [独立静态复核](evidence/lri_01/review.json)
- [实施范围与决策](evidence/lri_01/design-and-rulings.json)
- [实际命令与原日志](evidence/lri_01/commands.json)
- [最终保护与Git核验](evidence/lri_01/final-integrity.json)
- [完整交付清单](evidence/lri_01/delivery-manifest.json)
