# D16 统一实施与验收报告

日期：2026-10-24（新加坡）。**专用受审投影封存桥已实施，原Provider/Worker/BusinessIngress可复用。本轮仅离线synthetic技术验收；没有新的真实GET或真实候选入库。下一步停在D15原申请的负责人及独立Windows联网审批边界。**

## 本轮真实结果与未知项

| 验收项 | 实际范围 |
|---|---|
| 封存桥技术阻塞 | 新协议 `datastore_reviewed_projection`，独立当前业务审批，不将投影冒充原始响应 |
| 新ACRA GET | 0；未调用真实端点、无重试/分页/备用请求 |
| 新HTTP/Schema验证 | 未执行，不复用D14的HTTP200当本轮通过 |
| 有效新真实记录 | 未知，尚未取得新响应；不是“已验证0条合格” |
| 真实待审投影 / 正式封存 | 0 / 0 |
| Worker真实业务提交 | 0；synthetic事务技术结果另计 |
| Windows真实列表/详情/重启回读 | 未执行；只验证既有桌面使用的查询API与服务对象重新打开 |
| D14失败具体原因 | 仍未知，原始正文不可恢复；历史7行不是本轮新资料 |
| 正式数据库/历史证据/模板 | 前后完整性见 `evidence/d16/integrity.json` |
| 生产、CRM、Sales、E-teams | 未授权、未启用 |

## 专用契约与权限分离

`src/verdantrock_leads/lead_collection/acra_projection.py` 的真实入口 `receive_pending_projection` 只能从固定D15宿主读取材料，调用方不能提供URL、路径、上传正文或real标志。沿用 `verified_projection` / `pending_review_manifest` 对原申请、owner/network批准、意图、唯一尝试、执行结果、捕获窗口和当前保留期的验证。本轮真实目录不存在，因此该入口实际只能拒绝。

双摘要保持独立：wire SHA标识已丢弃原始响应，projection SHA标识允许保存的六字段投影；二者联系来自受信宿主的捕获证明，不声称能以投影还原原始响应，也不声称新增了数字签名。新review subject绑定来源、wire/projection/request/intent/result/host摘要、观察时间、保留期、当前RightsGrant、用途、允许字段及当前处理代码摘要。

新的业务封存审批复用现有 `AuthorizationRequest` / `decision`，没有新身份、许可账本或审批数据库。必须：

- SG / sg_acra / registry_identity / ready_mix_concrete_manufacturer，`one_time`，外部请求/每日请求/费用全部为0。
- `source_version`精确绑定wire观察，`license_reference`为 `acra-projection-review-sha256:<subject SHA>`。
- 申请及批准发生在捕获之后，批准当前处理窗口不超过一小时，保存期仍有效；不回填旧窗口、不延长旧捕获授权。
- 当前审核人是有效SG admin，与申请人不同；现有审批必须 approved_non_executable，审批revision必须匹配。Worker再次读取时还校验当前员工状态、审批revision及撤权。
- 原 `capture_authority` 函数保持逐字一致，仅为新protocol使用单独的 `projection_authority`。旧Filtered/Datastore原始字节契约保留。

`receive_synthetic_projection` 是明确命名的隔离测试入口，永久标记synthetic；没有能把它切换到real的参数。其原Worker目标模式为 `synthetic_test`、`business_ingested=false`，不能视为真实来源或CRM客户。

## 事务、回执和并发保护

封存仍写入现有 `acra_observation_seal` 对象，由 `ManagementService._command` 原子提交seal、操作审计及command回执，不增加数据库迁移。审批与当前权利在同一管理事务中复核；来源意图自然键防止换Key重复封存，同Key通过原幂等机制返回原回执，错误revision/内容冲突/重复身份拒绝。

格式、哈希、字段、保留期、权利和审批的ValueError拒绝沿用安全失败审计，不保存源字段值。故障回滚不得留下seal、command成功回执或成功审计。未知结果使用原 `capture_receipt` / BusinessIngress receipt查询，不盲目重发。

代码复核指出依赖摘要遗漏，已把实际实体转换、字段权限判断、配置解释、模型和归一化代码加入明确的处理清单；Worker许可版本引用同一摘要。旧审批不能用于改变后的解析或权限代码。

针对“最后一次verify后至目标commit前”的撤权窗口，已先用synthetic并发测试复现，再对新协议增加 `AcraReception.admission_guard`。它使用原管理库的 `BEGIN IMMEDIATE`，不写管理数据，持锁直到目标事务完成；撤权提交因此只能在入库校验前或目标提交后发生。BusinessIngress只新增条件包装，原入库方法和旧协议行为继续复用。不宣称解决所有数据库、所有旧协议或任意文件配置变更的通用跨库事务问题。

## 定向技术证据及边界

本轮测试材料全部标记synthetic。覆盖有效投影、原始/投影摘要分离、来源/请求/哈希错误、过期、错误角色、字段不足、审批revision、重复Key/换Key、撤权、处理代码漂移、未知捕获状态、seal事务回滚、拒绝审计、原Worker提交、未知target提交的原回执恢复、既有查询/详情/来源API以及服务对象重开回读。

首轮15项有14项通过，撤权summary分支因ApiError/ValueError不兼容失败，已修复；后续17项核心测试通过。首组API/Worker统一定向28项通过。独立只读代码复核未发现明确Critical，提出处理依赖摘要遗漏、失败审计覆盖和Worker撤权证据范围；按失败测试修复依赖及审计，并增加事务并发验证。最终修复组33项通过（`desktop/evidence/d16/final-tests.txt`）。其后补充完整ACRA配置值绑定，拒绝已批准后active_statuses等策略漂移，5项受影响封存/Worker/撤权/恢复复测通过（`policy-fix-tests.txt`）；不将33项称为末次配置检查修改后的重复全测。RED证据与此前失败日志均保留，不删除或替换为成功记录。

没有执行22页检查、完整D12—D15历史回归或新Tauri原生操作；没有构建安装器、签名、macOS、生产部署或正式SSO。查询API通过只说明与已有桌面接口兼容，不能替代Windows原生真实回读证据。

## D15原申请的最终执行前检查

只读 `scripts/d16_preflight.py` 复核并记录：

- 原申请完整SHA256仍为 `c30b95df9799359cd6e4ce2e53907e7a441797c4f9a74b1fe0fafe00852a4894`。
- URL SHA仍为 `11abaed12abeac4888a44344a03ba60fae0622041ab80d0a45684a1a9d7a741f`。
- 捕获代码SHA与D15原binding一致；新增处理代码SHA另列在 `evidence/d16/preflight.json`，不覆盖D15历史绑定。
- ACRA C、primary23951 AND Local Company、单GET、10行/256KiB、30秒socket/35秒总体、0USD及零重试/跳转/分页/备用保持不变。
- 没有新owner批准、独立Windows联网许可、有效窗口、请求意图、真实投影、seal审批或Worker写入审批；D14旧授权已消耗。

状态：**READY_PENDING_OWNER_APPROVAL / can_execute=false**。不需要重新制作申请或放大范围。下一步需明确批准该完整文件SHA对应的GET及待审保存范围，再独立取得Windows联网许可并设定新窗口。取得合法投影后，用新subject申请独立封存批准；只有批准有效才调用封存桥。Worker仍需原配置、发布、独立审批、权限/预算/版本门禁，封存不会自动启动或赋予权限。

由于当前没有新捕获，真实subject尚不能生成，不能预先批准未知内容的seal，也不能提前安排真实Worker写入。本报告不构成外部访问或业务写入批准。

## 功能覆盖、完整性与必要阻塞

复用功能ID `SOURCE-ACRA-RECEPTION`、`SOURCE-ACRA-DATASTORE-CAPTURE`、`WORKER-RETAINED-INGRESS`。新增受控接收为host-only，普通UI没有上传原文/任意文件或直接GET/封存执行入口。原只读来源状态与线索查询API保留；本轮不提升已有native状态或生产权限。

唯一台账 `docs/d6/issues.json` 中 `D14-PENDING-PROJECTION-SEAL` 的“缺少专用契约”技术子项按本轮隔离证据标记已实现；父项保持 `READY_PENDING_EXTERNAL_APPROVAL`，真实GET、Schema验证、合法投影、独立业务批准和原生真实回读仍由原问题追踪，不删除历史阻塞或将READY视为业务完成。

前后保护覆盖217份历史文件及原有24个SQLite数据库；原capture_authority函数摘要单独比对；Workbuddy原模板74文件/26截图不变。仅D16授权范围内的源码及测试/报告/派生矩阵发生变更，D14/D15真实证据与申请不变。最终检查见 `integrity.json`、`coverage-render.txt`、`coverage-check.txt`。

本轮停止于审批边界。正式源入库及Windows真实闭环未通过，不用synthetic成果替代。
