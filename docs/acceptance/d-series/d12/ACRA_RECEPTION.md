# D12 ACRA接收桥技术说明

2026-10-23。这是已取得资料的受控接收与封存接口，不是网络执行授权，也不是另一套采集器、身份系统或线索数据库。

## 接口与存储

`receive_capture(management, actor, key, responses=六份bytes, policy=CapturePolicy, config_dir=...)` 仅供可信宿主调用。Renderer没有上传路径、任意URL、选择身份/来源标志、封存写入或联网执行命令。

六份输入严格依次对应：官方许可、C metadata、initiate、poll、重检metadata、poll签发CSV。固定GET、两份请求体fingerprint、URL SHA、HTTP状态200/200/201/201/200/200、完整标记、每份字节数和SHA逐项验证；元数据最大各256KiB，initiate/poll各64KiB，CSV2MiB，合计3MiB，最多10行、1次poll。仅接受完整成功输入，不把超时/未知状态当空结果。哈希证明字节一致性，不单独证明远端真实性。

复用 `audit_metadata`、`parse_projected_csv` 与原配置：dataset固定 `d_c0650f23e94c42e7a20921f4c5b75c24`、C、SSIC2025 primary23951、Local Company；两次版本/模式一致、发布日期不晚于观测时间。九列只用于既有登记DTO和校验；对外业务字段facts只有company_name，没有引入地址、电话、邮箱、坐标。无效/过多/截断/空输入拒绝，不静默补齐数据。

原 `RightsGrant` 来自原配置，不签发新grant。封存前和目标提交时逐项比较当前配置、国家、身份种类、字段、用途、reviewed_at和expires_at。合成测试明确 `synthetic=True/protocol_review=synthetic_fixture`，真实来源声明必须有独立的现有 `authorization_request` 批准：非本人申请、SG/登记用途/混凝土行业、精确版本、总额度6、日额度至少6、0费用、与宿主审阅的负责人参考一致，原窗口当前有效。该批准本身是non-executable，不能替代负责人外部请求授权或来源真实性核验。修改两个声明标志仍不足以准入。

封存复用现有管理库的 `objects/commands/audit`，kind=`acra_observation_seal`，服务端UUID、revision0、payload SHA、原source_request_id与只含哈希的六份回执。原始CSV/完整metadata/签名下载URL/凭据不保存。没有新增业务主库。该记录没有HTTP编辑入口；任何revision或摘要变化均拒绝。

同一原key由已有管理事务幂等返回原结果；真实批准以natural key绑定单一seal，不能换批次反复消费同一批准。`capture_receipt(management,actor,key)` 可独立读取本人的原接收回执元数据，无需重发输入，也不因字段许可到期而重封。无效接收使用已有审计记录固定失败码，不记录原始内容。

## Provider、Worker与候选

`AcraReception` 从管理服务读取固定capture_id；宿主 `ReceivedAcraProvider/ReceivedAcraRegistry` 是显式封闭装配，没有transport。原 `AcraProvider` 和 `OfflineAcraTransport` 类型限制保持原文不变。新增 DTO scope/strategy `approved_acra_observation` 严格绑定登记身份、版本、观测时间、字段、grant、来源证据和synthetic标志。

配置编译、独立审批、发布、Worker source policy和执行授权仍走现有M3流程，plan的请求与费用限额均为0。网络捕获账本与此处离线Worker处理不是同一笔费用/请求，不把测试的六份回执记为六次真实HTTP。

目标复用 `BusinessIngress`、`ACRAService.stage`、`acra_candidates/acra_observations`、审计及 `commit_batch`。仅新空隔离库可初始化本接收模式；附加 `business_ingress_source_mode` 将测试/真实范围锁定，不能切标志混库。旧D8工作区的单快照meta不自动迁移或重绑定，正式三库不迁移。测试工作区保留原M1 schema，所有候选明确synthetic，`business_ingested=false`，不是新业务权威。

相同来源ID/版本且登记内容相同，只增加批次追踪、计duplicate，不重复建候选/观察；不会因为再次观测时间变化就造新版本。同版本不同内容拒绝，新版本且观测时间更新保留旧观察和原判断，并登记需要重新核验；不自动确认工厂、Sales或客户资格。

Worker先落持久intent，目标事务原子提交候选/观察/链接/审计/回执，之后完成Worker检查点。目标已提交但Worker未完成时只查原执行ID回执；原intent存在且无可信结果时保持needs_reconciliation，不盲目再写。已提交回执的元数据查询不依赖过期的执行权利；未提交操作则重查当前源批准/字段grant/租约/预算。真实捕获批准到期会阻断新提交，即使另一个处理批准仍有效。

## 桌面与仍关闭的边界

新增只读 `GET /v1/experience/acra-reception`，要求SG+tasks_read；Rust固定 `acra_reception` 枚举，不接受URL、path、actor、grant、capture_id或synthetic覆盖。前端复用原来源管理→真实多来源准备，显示封存、版本、许可、运行、目标回执、实际新增/更新/重复及测试/业务区别。原任务、列表、详情和来源证据入口继续使用，API失败不回退Mock。

`FilteredDownloadClient` 已补强：包括data.gov.sg的文件都必须是本次poll签发；实际requests.Session文件下载使用新建无API认证、cookies、默认密钥头或环境/netrc的会话，TLS验证、零重试和禁止跳转保持；测试替身不访问网络。原请求reserve/finish账本不变。

当前正式协议是否仍支持GET+JSON body不能离线确认。未来真实捕获宿主还需装配六步持久请求账本、实际回执哈希、当前政策/合法身份，以及申请中的每请求30秒/总270秒硬截止和合计3MiB发送端预算；原客户端的socket超时不能冒充该完整执行器。D12只提供接收端校验与封存/处理链路，未创建或启动真实执行入口。

因此原D11申请未改写，D12审核副本 `desktop/evidence/d12/next-trial-proposal-reviewed.json` 保留全部范围与 `can_execute=false`，状态为 `PENDING_PROTOCOL_CONFIRMATION_AND_OWNER_APPROVAL`。没有新真实样本，不能宣布真实业务入库或技术执行完全就绪。
