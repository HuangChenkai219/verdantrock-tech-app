# LRI-02：新加坡首批来源与唯一目标授权准备验收报告

- 日期：2026-11-18；分支 main；HEAD da99f8f4b417526aad25c5ca9f50497db986fe94。
- 本轮完成离线核查、隔离契约复测和授权准备文件；**总体 BLOCKED，不满足完整 PASS**：负责人已选择原3条CSV投影及D22同目录隔离目标作为准备范围，但真实 Owner 未登记，来源权利尚待本人复核，未形成当前可信批准回执。
- 这份文件及授权 JSON 是准备资料，不是来源许可、Worker 授权、正式目标接管或生产写入批准。

## 1. 范围与实际完成工作

依据原[总审计](LEAD-REAL-INGRESS-AUDIT-01_ACCEPTANCE_REPORT.md)、[路线](LEAD-REAL-INGRESS-AUDIT-01_IMPLEMENTATION_ROADMAP.md)、[LRI-01](LRI-01_ACCEPTANCE_REPORT.md)、AGENTS和原Windows政策。只读核查真实源码、配置、历史回执和数据库，未初始化原 Store、未启动桌面/API/Worker，未做外部查询或下载。

本轮新建准备文档和独立审计/测试脚本，只更新统一catalog/INDEX与覆盖文档登记及派生输出。生产代码、API、Schema、生产依赖、授权配置、历史报告与问题ID不改。保留本轮开始前56个tracked修改及1022个未跟踪文件，暂存为空；完整差异及最终状态见交付清单，不能把旧成果算成本轮新增。

## 2. 唯一 Owner 与可信宿主

对298个现存候选/历史/工作区/保护副本数据库只读核查：相关Management中未发现owner_identity、owner_policy、owner_decision。D22有3条旧owner_challenge，不是身份登记或批准；历史D14的owner-approval文件也不是当前Single Owner政策。D22的owner-host.json存在，但本轮没有解密DPAPI、读取会话或获取SID凭证，不能将文件存在写成可信宿主已验证。

身份路径为Windows原生Owner面板 → 固定Rust桥 → 签名POST /v1/owner/control → OwnerRuntime。单一自然键windows-owner-v1及当前SID/EXE/政策绑定继续有效；新的合成测试确认第二次enroll不能创建第二个Owner。一个真实负责人自行完成身份及其业务决策，不设计第二管理员审批。

日常DEV_LOCAL仍指向66709c82工作区、端口57438，无Owner宿主；原D22指向d5cf0d0c工作区、端口41388，有宿主文件但未登记Owner。最后启动记录为2026-11-10，不能当作当前运行证据。当前快照未观察到verdantrock原生进程；TCP表查询受环境限制BLOCKED。未请求本机HTTP、未点击原生界面，当前UI实际回读为NOT RUN。详见[Owner准备报告](LRI-02_OWNER_AUTHORIZATION_REPORT.md)。

## 3. ACRA三条路径与推荐

| 路径 | 已核验事实 | 当前条件与建议 |
| --- | --- | --- |
| 人工CSV | 原pending 7a19d2d5…，声明文件45,802,100字节/SHA f9568775…；3条投影、唯一UEN、Local Company、23951、Live Company；原payload和投影摘要一致，当前原解析器/配置权利检查通过 | 保留期截至2026-11-25T04:04:38.076735+00:00，未过期不等于已经获准执行；已知16个CSV候选没有完整原文件匹配。优先提议复核现有待审投影，是否要求重新定位原件由本人确认；不伪装新下载 |
| Filtered Download | 历史6行→2暂存；真实GET JSON initiate/poll/download代码、计量镜像及六回执准入结构存在 | 当前默认网络路径由LRI-01拒绝；当前端点/条款/凭据/Schema未联网确认，没有新授权。只形成6请求/1poll/2MiB文件的待审上限，不执行 |
| Datastore | D14 HTTP200、2527字节、7条返回记录，response_schema_stopped、projection_saved=false、有效企业数UNKNOWN | 未取得完整原响应可复核实际字段差异；当前严格解析器结构可定位，具体兼容修复UNKNOWN。不是本轮主路径，不报告7家合格企业 |

[来源对照矩阵](LRI-02_SOURCE_SELECTION_MATRIX.csv)分开可用性、授权、完整性、成熟度、成本和后续条件。当前官方法律/接口新鲜性为NOT RUN，本轮只继承2026-10-12等历史官方资料及配置URL，未将配置reviewed_at或expires_at=null当作今天外部许可已复审。

CSV明确maximum_requests=0、maximum_daily_requests=0、Usage=N/A，不人为生成网络Usage。原登记只接受固定f956…文件、2026-10-14版本；任意新CSV不是已获准输入，后续换文件须合法接收与受控登记。6列供筛选/身份/来源证据，业务fact只company_name；UEN是注册主体标识，不是工厂/销售证明。未知列47未提升为允许保存或导出字段。

## 4. 唯一目标识别与建议

| 目标 | 实际记录 | 当前判断 |
| --- | --- | --- |
| data/leads.sqlite3 | 5 companies、5 locations、5 source records，7 ACRA候选/观察；无business_ingress_meta | 历史真实主库，非空、受保护；仅作为未来正式接管候选B。不能清空，不能用原空库初始化直接接管，当前生产授权UNKNOWN/无证明 |
| D8 250104c4…/leads.sqlite3 | 2候选/2观察、1本地receipt/2links，真实保留数据 | 既有隔离业务历史；receipt production_authorized=false、new_collection=false；不重用旧批准或换authority_path |
| DEV_LOCAL 66709c82…/leads.sqlite3 | 业务0；原Worker13 Run、1 reserved fixture Usage | 日常合成开发，只读保留原预留；不是本次真实目标 |
| 原D22 d5cf0d0c…/leads.sqlite3 | 业务0，无ingress初始化；Management保留真实CSV pending；原Worker9计划/14 Run、Usage0 | **负责人已选择A作为后续零网络隔离准备范围**，与原OwnerCSV代码固定同目录一致；未批准执行或生产写入 |

[目标数据库矩阵](LRI-02_TARGET_DATABASE_MATRIX.csv)逐库登记绝对路径、已有ID/绑定、计数、SHA、receipt、Worker及Windows证据范围。非Worker库没有authority_path时如实记N/A，不拿文件哈希伪装数据库原生ID；副本中的旧路径原样保留，未激活任何副本。298库元数据检查不表示298个可选正式目标。

**本轮没有选定或接管唯一正式库。** 负责人在本轮聊天明确选择原3条人工CSV投影及D22同目录隔离目标，见[选择记录](evidence/lri_02/owner-selection.json)。JSON的source_selected和target_selected据此登记，但Owner/policy/approval及有效起止仍为空，production_target_selected为空、executable=false；聊天范围选择不替代可信Windows身份或签名业务授权。A只准备后续隔离验证；B保持未选定，须在后续独立审阅非空历史接管与正式写入批准。

## 5. 授权范围准备与执行拒绝

[授权范围JSON](LRI-02_AUTHORIZATION_SCOPE.json)覆盖Single Owner、SG/ACRA具体产品数据集、6个输入字段、company_name事实/导出建议、registry_identity用途、原保留期、原文件/投影/处理摘要、原Management/Worker/候选目标、零网络预算，以及网络备选的准确六步GET序列与限额。有效期必须由本人指定，并同时受原pending、来源权利、政策和决策最早到期日限制，不能重置旧保留期。

原OwnerBusiness将目标绑定在同一root/leads.sqlite3，Worker绑定authority_id/authority_path及scope hash；OwnerCsvProvider检查当前决策/政策/来源/配置和最终准入锁，撤销或漂移不能沿用旧批准。真实Standing管理仍是独立准入范围：现D26.2清单限定synthetic fixture，不能从JSON草案变成真实ACRA长期授权。

六回执网络接收的旧capture_authority仍要求reviewed_by与批准owner不同；本轮没有将这个旧双人规则伪装成Single Owner已支持，也不要求公司凭空增加管理员。当前版本化Single Owner适配明确是Owner CSV协议，不能直接套到Filtered网络回执。网络备选继续BLOCKED，未来如需采用必须单独证明受控单Owner接线或审阅精确契约差异，不能删除旧校验。原测试中的多actor只属于隔离旧协议回归，不是本人的操作流程要求。

UNKNOWN继续保留原Usage、预留和并发锁；未查到receipt不是确认未发送。已提交事实不得删除；原Key恢复不再次persist，不换Run或Operation重发。CSV本身没有网络Usage，不将N/A当作缺账。

## 6. 实际测试、首次失败与限制

本轮重新执行 **31项唯一隔离契约，{'PASS': 31}**：单Owner、未签名/未认证、SID/EXE证明、一次性挑战与过期、政策/决策撤销和修订、来源/国家/用途/字段/预算约束、原CSV Worker零请求、历史授权种类拒绝、目标事务回滚和保护。真实身份/真实许可/当前网络/正式入库和Windows点击NOT RUN。历史LRI-01的365项不重复计入本轮。

输入分类分别为29项FIXTURE / SYNTHETIC、2项RETAINED_REAL离线重放（D8测试读取原主库保留记录，写入独立临时目标）；没有LIVE_REAL_FETCH。对现有CSV投影的只读校验另属USER_PROVIDED_REAL，不冒充新获取或生产入库，也不额外计入31个pytest节点。

授权测试首轮在Windows受限回环处停滞，保留部分日志，无完整XML、不推断通过；同一断言在本机回环权限下复测，运行器继续拦截外部DNS/连接和Requests发送。OS TCP表观察首次RuntimeError记录为FAIL，后续只读观察仍BLOCKED，未改系统权限或用HTTP探测代替。原始[首次记录](evidence/lri_02/first-attempts.json)、[测试结果](evidence/lri_02/test-results.json)、[命令](evidence/lri_02/command-results.json)均保留。

文档登记辅助脚本首轮因多余右括号SyntaxError未执行写入，按systematic-debugging定位后仅修正该语法，register-02复测通过。该辅助失败不抹除，也不计入31个业务契约节点；生产代码未因此修改。

298库使用mode=ro&immutable=1/query_only检查；全部无非空WAL，quick_check=ok、foreign_key_check无违反，读前后摘要一致。没有复制、迁移、初始化原库。临时fixture库和离线重放目标与正式库分离。原归档/覆盖门禁Render及无参数检查均通过，19个唯一覆盖用例通过，重复运行不累计。保护499/39/31、历史副本及R/OSS/LRI交付按原基线和本轮4062文件基线核对通过；298库最终SHA无变化，LRI-01的48份源码修改也保持原交付SHA。只有7份活动目录/覆盖文件发生本轮允许的更新，实际记录见final-integrity.json。

所选隔离bundle的leads、management、worker三个原路径与已存绑定一致、文件链接数均为1，见[target-identity-review.json](evidence/lri_02/target-identity-review.json)。另识别到旧迁移副本保留同一DEV_LOCAL authority_id，但其authority_path仍指原库、与副本位置不符；它们是未激活的历史演练副本，不是本轮建立的第二权威，不能修路径启用。本轮只做元数据比较，没有将其当Store运行验收。

## 7. 验收标准逐项核对

| 标准 | 状态 | 依据 |
| --- | --- | --- |
| 唯一Owner契约与未授权默认拒绝 | PASS（隔离技术） | 本轮XML；不代表真实登记 |
| 当前真实Owner身份/政策/批准 | BLOCKED | 数据库没有当前真实记录，宿主可信性未人工验证 |
| 首批来源及合法范围已由本人明确 | PASS（准备范围选择）/BLOCKED（合法执行） | 已选原3条CSV投影与隔离目标；外部权利和可信签名尚未核验 |
| 国家/字段/用途/时间/预算范围准备 | PASS（草案完整）/BLOCKED（实际授权） | JSON明确提议与null待定字段，未启用 |
| 唯一目标 | PASS（隔离A准备范围）/BLOCKED（正式目标） | 负责人选择原D22隔离目标；没有正式库接管或写入批准 |
| Worker/账本/围栏与历史完整性 | PASS（哈希/只读核验） | 4062既存文件及298库核验，无生产源码/数据库变化 |
| 报告/索引/覆盖 | PASS（原门禁） | 索引、归档及19项覆盖通过，不提升业务feature状态；最终链接/交付哈希另见validation |

关联既有功能：SOURCE-ACRA、ACRA-FILTERED、SOURCE-ACRA-CSV、SOURCE-ACRA-RECEPTION、GOVERNANCE-SINGLE-OWNER、WORKER-RUNTIME、WORKER-AUTHORITY、WORKER-BUDGET、WORKER-RETAINED-INGRESS。文档登记不新增业务能力，不改历史问题ID、状态或验收。

## 8. 开源复用与后续边界

后续任务遵循现有[内部复用规范](../oss/OSS_OPEN_SOURCE_REUSE_POLICY.md)。技术堵塞先查成熟实现，优先现有Arrow、标准CSV/JSON、OSM/PBF、RapidFuzz与原Worker；采用前登记官方仓库、固定版本/Commit、原SHA、所复用函数、许可/版权/NOTICE、修改和维护成本、Windows/Python兼容与实际对照测试。内部使用不免除适用GPL/AGPL等义务，代码许可不替代数据使用权。本轮没有新增依赖或迁移Provider，也不让商业分发全量字体审计挡住有价值的内部代码复用。

LRI-03需本人确认来源/原件证明、有效权利和选择，合法包/当前pending身份映射及当前hash再验；LRI-04需同一Owner/源/原Worker与选择目标的准入，保留原ID并验证原receipt事务/恢复，正式非空目标另行批准；之后才是同目标Windows回读/复核和真实自动时隙。未授权部分不能靠开源Reader替换补齐。

## 9. 需负责人集中决定的事项

1. 来源/隔离目标准备范围已选择，不重复要求批准。仍需本人完成来源真实性和当前使用权复核；原完整CSV未定位，必要时找回45,802,100字节/SHA f956…原件。原保留期到期不自动续期。
2. 隔离A已选，正式B未选；若今后要求历史主库正式接管，再审阅非空库方案及写入范围。
3. 本人经原可信Windows入口完成身份和具体政策/范围决策，并指定有效时间、保存和导出范围；不提供密码/PIN/Token给Codex。
4. 只有放弃/补充零网络路径时，再审阅备选Filtered的准确请求/数据/许可/时间/费用范围。本任务不请求或默认获得该授权。

完整手动流程见Owner报告。**本轮到此停止，LRI-03未启动。**

## 附件

- [Owner身份与集中操作准备](LRI-02_OWNER_AUTHORIZATION_REPORT.md)
- [来源矩阵](LRI-02_SOURCE_SELECTION_MATRIX.csv) / [目标矩阵](LRI-02_TARGET_DATABASE_MATRIX.csv) / [范围草案](LRI-02_AUTHORIZATION_SCOPE.json)
- [数据库原始核查](evidence/lri_02/database-audit.json) / [当前CSV投影验证](evidence/lri_02/csv-pending-verification.json)
- [源码/历史证据位置及SHA](evidence/lri_02/code-and-history-index.json) / [未闭合项](evidence/lri_02/gap-matrix.json)
- [最终完整性与Git](evidence/lri_02/final-integrity.json) / [交付清单](evidence/lri_02/delivery-manifest.json) / [交付自检](evidence/lri_02/validation.json)
