# LRI-02：唯一 Owner 身份、授权和集中操作准备

本文只整理原有机制与本人后续流程，不是身份认证、授权批准或Worker业务操作回执。真实Owner状态BLOCKED；不设计第二名真实管理员。

## 实际核查结果

原Owner宿主工作区为`data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1`，management.sqlite3的bound_path和worker.sqlite3的authority_id/authority_path均保留。Owner身份、政策、决策记录为0，旧owner_challenge为3；owner-host.json存在，owner-bound及owner-session.dpapi不存在。未解密宿主或会话文件，也没有读取desktop-connection/token、系统密码、PIN或私人Token。这里只对本机已核查库作结论，不猜测仓库外身份。

DEV_LOCAL是另一个66709c82工作区（57438），并不装配Owner；D22配置41388。原生进程未观察到，TCP表读取BLOCKED；没有通过启动器、API或UI制造“当前在线”结果。原EXE文件存在且已登记SHA：当前debug为893de9c3…，D22历史artifact为5691f50c…；文件存在或版本名不能代替DPAPI/SID/EXE绑定证明，不能随意换用某个EXE。

实际入口：`desktop/scripts/d22-launch-from-explorer.cmd` → `scripts/d22_windows.py` → 原受控工作区和EXE；`scripts/d22_environment.py::compose_owner`仅在宿主装配后创建原OwnerRuntime。原`OwnerGovernancePanel`使用固定Rust签名桥和`POST /v1/owner/control`。原`load_host_binding`校验DPAPI当前Windows用户、工作区及SID；native证明和敏感操作由负责人本人Windows认证完成。

原OwnerRuntime只允许唯一`windows-owner-v1`，SID/EXE证明、HMAC原始body、单次90秒challenge、payload摘要、有效Owner会话和当前政策共同校验。会话1小时、敏感操作新鲜性5分钟；可在同一有效窗口集中处理，但每项原业务决定仍指向自己的对象/Operation，不能把一次身份认证当所有来源/目标永久批准。登记已存在时只能reauth，不再enroll第二Owner。

当前政策同时绑定`docs/d22/GOVERNANCE_POLICY.md`摘要及`d22_environment.code_sha()`源码摘要，政策修订、过期、撤销或当前employee变更会拒绝。`OwnerBusiness._subject`绑定原pending/file/projection/config/rights/processing SHA；`OwnerCsvReception._validate`再次查决策、政策、来源和保留期；最终Management准入锁串行化撤权与Target提交。真实常设授权不能由当前仅支持synthetic fixture的Standing界面声明或旧一次性文件自动获得。

## 给负责人一次集中审阅的材料

负责人已明确选择A作为准备范围：原D22保留的3条人工CSV投影→同目录隔离leads，见[原始选择](evidence/lri_02/owner-selection.json)。这不是Windows可信身份、来源权利审查或执行批准。详见[来源比较](LRI-02_SOURCE_SELECTION_MATRIX.csv)、[目标比较](LRI-02_TARGET_DATABASE_MATRIX.csv)和[范围草案](LRI-02_AUTHORIZATION_SCOPE.json)。B是未来非空历史主库接管候选，保持未选定。

来源pending为7a19d2d5-013a-4d61-9885-bc42ddd7bda4；原接收Operation d409faa9-0d23-46de-9312-e95e7b2e7446仅供查询原接收回执，不能拿来签发新执行。完整文件SHA f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547；原投影3条，保留至2026-11-25T04:04:38.076735+00:00。建议SG、ACRA C、23951、Local Company/Live、registry_identity、业务事实company_name及许可身份元数据、零HTTP/零网络Usage、独立人工复核；企业登记不证明工厂、销售资格或西区地理位置。

本人尚需复核原CSV真实性及当前许可依据，并明确是否需先找回原完整文件、保存期限、company_name导出范围和有效时间。来源/隔离目标不重复询问；范围JSON中其余null、false和BLOCKED字段不会由本任务补成批准。

## 后续本人操作顺序（本轮不执行）

1. 先确认已审阅源码、当前EXE、正常Windows完整性和原DPAPI宿主绑定可通过。通过普通Explorer可信入口启动；若RID不足、EXE/SID/绑定不符或健康未就绪，停止该流程并保留诊断，不重写owner-host、不运行fix_rebind、不新建身份或清空库。
2. 在原Owner管理页面由本人操作登记（不存在时）或续验（已存在时），密码/PIN只输入Windows原生凭据窗口。Codex不接触凭据，不代填proof，不取出DPAPI密钥。记录状态/公开回执而不保存Bearer或私密会话。
3. 本人阅读原治理政策并对当前政策摘要、代码摘要和明确期限作决定。授权国家仍仅SG；不要借activate_policy扩大外部来源或正式写入范围。
4. 在后续获得该中型任务授权后，按原对象先形成当前CSV subject，再由本人核对source_review、seal及执行的精确范围。身份认证窗口可复用，来源、封存和Worker决定仍是原有独立动作；不要求另一名管理员。
5. `execute_seal`会写原Management，`execute_worker`会初始化隔离Ingress、发布计划并排队，不能把它们当“只看状态”。它们不在本轮授权准备的已完成事项内；待LRI-03/LRI-04具体批准后再执行，正式库生产写入仍另行批准。
6. 查询沿用原Operation和原回执；遇UNKNOWN保留原Key、预留和锁，不重新点击创建替代任务。新来源、字段、用途、费用、目标或处理代码发生变化时重新审阅对应对象，历史一次性批准不变成长效许可。

## 后续技术任务必须继承的开源复用要求

遵循[现有OSS内部复用规范](../oss/OSS_OPEN_SOURCE_REUSE_POLICY.md)：先评估成熟解析器/下载器/字段映射/地理计算，优先现有Arrow、标准CSV/JSON、OSM/PBF、RapidFuzz和原Worker，不另造数据库、账本或调度器。实际采用时记录官方仓库、固定版本/Commit、原文件SHA、复用函数、许可/版权/NOTICE、修改范围、Windows/Python兼容、维护成本及实际对照测试。许可证条件与技术可行性分别判断，GPL/AGPL等按实际使用模式履约；内部使用不授权任何外部数据或跳过严重漏洞。未选择字体的商业分发审计不作为通用内部原型前置。

本轮没有引入依赖、修改Provider或启用任何来源。LRI-03开始前须审阅本次BLOCKED项；不自动开始。

原始依据：[Owner状态](evidence/lri_02/owner-state.json)、[工作区配置白名单](evidence/lri_02/workspace-audit.json)、[运行观察](evidence/lri_02/runtime-snapshot.json)、[源码和历史索引](evidence/lri_02/code-and-history-index.json)、[本轮测试](evidence/lri_02/test-results.json)。
