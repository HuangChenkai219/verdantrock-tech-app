# D15 统一实施与验收报告

日期：2026-10-23（新加坡）。范围：ACRA响应兼容、安全诊断、待审证据交接与下一次精确申请。**离线技术修复已实施；本轮没有新的来源GET，没有新真实资料、正式封存、Worker业务提交或Windows新数据回读。** D14失败原因仍不能精确归因，真实修复效果等待另获批准的响应验证。

## 1. D14为什么停止，哪些仍未知

原始 `desktop/evidence/d14_trial/result.json` 和 progress 证明唯一一次GET已经完整返回HTTP200、2527字节、records7条。旧 `validate_response` 把success、result/resource_id、字段集合、字段描述键及limit等多个条件合并为 `datastore_schema_or_limit`，宿主再归类为 `response_schema_stopped`。没有保存具体检查项或原始正文，因此**本次具体失败条件尚无法确定**。

不能断言服务器返回了 `_id`、错误字段、错误数据集、错误筛选或不合格UEN，也不能判定7条等于7家新企业。SHA256只能校验相同字节，不能重建正文。旧result、申请、授权、意图、防重复记录、host-status和全部历史证据原样保留。

## 2. 协议依据与最小修复

只读访问了用户指定的[官方Datastore规范](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)及[CKAN字段/记录契约](https://docs.ckan.org/en/2.11/maintaining/datastore.html#fields)，没有访问数据查询端点。前者的OpenAPI定义必要响应结构，并允许附加属性；后者说明字段描述可扩展。它们不证明D14实际用了什么结构，也不提供新业务授权。

| 原条件 | 结论及当前处理 |
|---|---|
| success必须为True、result对象必须存在 | 保留；显式拒绝整数1、错误响应与错误类型 |
| resource_id必须精确匹配ACRA C | 保留；协议形状合格不代表来源身份合格 |
| fields必须恰好六项且描述只能含id/type/info | 过度约束。允许规范支持的描述扩展和已声明额外列；要求ID唯一、描述结构正确 |
| records字段集合必须恰好六项 | 分层处理：协议要求行对象/字段声明一致；业务要求六字段完整；额外已声明字段仅暂存内存并丢弃 |
| 系统_id | 作为额外已声明列可通过协议层，但绝不进入投影或充当企业身份。不声称D14确实返回了它 |
| limit / total | 原limit已经可缺省；没有“修复必填limit”这一成果。仍可缺省；出现时必须是整数且实际行数≤limit≤10，兼容CKAN记录的服务器收紧上限；total不作为全量成功数 |
| 字段顺序 | 原集合比较已允许无序；继续支持，不虚报为新修复 |
| 类型标签 / info / 其他元数据 | 类型标签只校验字符串形状，不猜测其业务含义；info等不传入业务，不记录任意标签值 |
| _links及其他附加元数据 | 规范允许时验证必要形状后忽略；不访问链接、不翻页 |

实现位置：`acra_datastore_schema.py` 管协议及结构诊断，`acra_datastore.py` 保留领域适配和许可权威。公开请求URL、数据集、六个请求字段、23951 / Local Company、单次/10行/256KiB/30s socket/35s wall等没有扩大。

## 3. 业务与安全门禁

仍通过原 `ACRAAdapter`、`rights_for`、`current_rights`。校验UEN结构、六字段存在/类型、企业类型、主SSIC、有效状态和日期；同响应重复UEN拒绝。UEN格式不是政府校验码或登记存在性的额外证明。任意记录失败，整个待审投影包不保存，不静默跳过以制造部分成功。

跨历史去重继续归原BusinessIngress事务，本阶段没有新真实包可做历史去重，数量保持未知。正式来源版本仍未知；`datastore-observation-sha256:` 表示本次观察完整性，不是官方发布日期。企业登记不是工厂、厂家资格或Sales资格。

原capture_authority文件、独立审批/有效期/双人身份、Worker发布及BusinessIngress均未放宽。原OfflineAcraTransport限制不变。没有新增Renderer网络、Shell、任意文件或执行入口。

## 4. 下次能留下哪些安全诊断

S000—S011分别定位大小、JSON、success、result、来源身份、fields、描述、records、字段一致性及可选元数据；B001—B007定位业务字段、SSIC、企业类型、UEN、重复及领域解析。基础官方结构是否合格与本地来源/业务约束分别记录，错误数据集仍可能具有合法JSON形状。

保留固定检查编号、JSON路径、实际类型、已知顶层/result键、已知字段ID/类型、可选字段存在性及行结构集合。未知键名和任意类型标签只记数量或redacted，防止它们携带个人信息/凭据；不保存行字段值、info内容、链接值、完整正文或敏感头。

诊断绑定本次批准请求ID、固定请求SHA、wire SHA、代码SHA、时间和保留截止；最多30天且不晚于当前grant到期。过期详情从只读status中屏蔽；不可变非业务审计回执保留，不改写历史证据。读取沿用既有 `tasks_read + SG` API门禁；无新公开读取接口。`execution_host.next_trial` 提供固定D15结果，顶层继续保留D14历史，不在线程中切换执行全局配置。

没有新增专用诊断UI或本轮原生窗口证据；既有来源页面仍显示D14已消耗状态。API可读不能写成新Windows诊断交互已验收。

## 5. 待审投影到正式入库：已验证与仍阻断

新增只读 `pending_review_manifest`：验证原批准/联网许可/意图/消耗/捕获窗口、当前保留期及字段权利；分别绑定wire SHA、projection SHA、intent SHA、result SHA和当前宿主SHA。双摘要联系来自受信宿主的捕获证明，不是用投影重建原文，也不是额外数字签名。

离线测试证明投影字节不能冒充原HTTP回执，篡改投影被拒绝，读取交接信息不会创建seal或回放请求。输出始终 `can_seal=false`、`business_authority_installed=false`。原接收器要求原始HTTP字节及独立capture审批，不能直接消费这个manifest。

合法后续契约应依次为：获准真实响应 → 宿主完整性证明 → 当前仍有效的待审投影 → **新的独立当前权利审核**（精确绑定两种hash、原观察时间、源身份、允许字段/用途、有效期与不同审核人）→ 专门的受审投影seal接收契约 → 原Provider/Worker发布与事务 → 查询及Windows重启回读。

**专门的投影seal接收契约尚未开放**。不能通过延长旧窗口、回填审批或给投影伪造原HTTP回执来接通。此次只验证安全交接信息和拒绝条件；已有synthetic原seal/Worker事务回归不等于真实桥接完成。原唯一问题 `D14-PENDING-PROJECTION-SEAL`继续UNRESOLVED。

## 6. 定向验证及代码复核

新测试全部明确为synthetic协议样本，不能称为D14真实正文重现。覆盖官方基本响应、_id、可选元数据缺省、无序描述、未请求字段丢弃、缺字段/类型/实体/SSIC/UEN/数据集/重复/错误响应、失败无seal及值泄漏、过期诊断、哈希交接、原授权不能重用。

RED/GREEN与最终结果保存在 `desktop/evidence/d15/`。初始测试有fixture导入/表名错误，纠正后保留red2；首轮71通过/1失败为沙箱禁止创建硬链接。API沙箱测试停于Python本机socketpair，未进入服务路由，已终止；faulthandler证据保留。独立本机测试审批后硬链接防护通过，103项定向测试通过；修正安全读取后108项通过（`verified-final.txt`）。其后只对根类型摘要精度及服务器收紧limit做最小修改，最终协议/封存/Worker子集64项通过（`schema-projection-final.txt`），不把先前108项称为这些最后修改后的全量重测。未重复22页或无关模块测试。

独立只读代码复核未发现Critical；发现诊断更早grant到期遗漏、D15读取入口声明不一致、非对象JSON根类型误报。已分别用失败测试复现并修正。安全读取与根类型修复后又进行受影响回归。没有用生产数据验证，不宣称生产就绪。

## 7. 下一次真实GET申请条件

`desktop/evidence/d15/request-proposal.json` 是新申请；保留原精确请求，新增安全诊断范围。`execution-binding.json` 分别固定**完整申请SHA**、URL SHA及当前执行代码SHA。绑定包含原宿主、领域解析器、协议诊断模块与固定D15 CLI；任何变更会阻断执行并需复核重新绑定。

`scripts/d15_acra_once.py`只为原宿主选定新的固定证据/投影目录和子进程入口，没有第二套HTTP执行器或Worker。默认只读status；无owner/network批准则在建立意图前拒绝；已有意图一律不能重试。D14原命令仍被原消耗记录阻断。

**READY_PENDING_OWNER_APPROVAL，can_execute=false**。本轮没有生成/登记负责人批准、Windows联网许可、一小时窗口或新请求意图。将来需明确批准新申请完整SHA及只限待审保存范围，再独立取得本机联网许可；正式seal和Worker业务处理还需另一项独立审批及上述契约。审批不会因为文档就绪或当前测试通过自动获得。

## 8. 完整性、覆盖与结论

185份受保护历史文件、正式三库在内的24个既有数据库、D14真实证据和原capture_authority均无变化；Workbuddy原模板74文件/26截图一致。前后hash/SQLite完整性见 `desktop/evidence/d15/integrity.json`；不得将本阶段授权代码变更误记为受保护历史变更。

唯一功能目录仍为 `docs/coverage/features.json`，受影响ID是 `SOURCE-ACRA-DATASTORE-CAPTURE`、`SOURCE-ACRA-RECEPTION`。不新增重复功能ID，不提升生产授权、旧原生证据或真实入库状态。派生矩阵按自动扫描及人工签名审核生成。

第一次目录门禁正确拒绝了将本轮txt后端测试日志直接挂到保留历史native状态的功能行。已移除这两项错误挂载，本轮后端日志由D15报告和目录review元信息引用，旧原生JSON断言保持不变；没有放宽扫描规则或将后端测试变成原生证据。最终render/check结果见 `coverage-render-final.txt` / `coverage-check.txt`，目录检查仍不代表业务验收。

阶段结论：**离线技术准备完成，真实兼容验证与业务入库仍待批准/契约**。没有新来源请求，无正式安装/签名/部署/macOS工作。下一步只审阅新申请与剩余seal契约，不自动采集。
