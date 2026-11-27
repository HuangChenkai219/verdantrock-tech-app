# OSS-01.5.2.17｜ACRA C 真实采集、候选接收与人工复核验收

**真实候选闭环 BLOCKED。** 2026-11-28，北京时间。原 DEV_LOCAL Owner 在统一 Windows 主窗口分别批准数据使用权和一次性执行。定向 Worker 完成真实前置 Metadata、Initiate、一次 Poll 和文件 GET。588 字节文件在候选接收前被 `invalid_ssic` 拒绝，定向任务已结束。候选和人工复核均为 0。见[机器核验](../../oss/evidence/oss_01_5_0217/verification.json)。

## 权利、范围与准入

- 实际 RightsGrant 为 ACTIVE，修订指纹载于机器证据，完整修订及两项 Owner 回执由本机 Management 保管。权利修订到期为北京时间 2027-02-26 01:29:31。执行决定另存，限定单次、10 分钟授权窗口、单一 Plan／Execution／Operation 与固定 Worker Authority。任务结束不撤销长期权利。
- 范围为 SG、ACRA C、`d_c0650f23e94c42e7a20921f4c5b75c24`、Primary SSIC 23951、Local Company、Live Company。使用已核定的九字段、最多 20 条和 2 MiB。去向仅为 `acra_candidate0001` 与 `acra_batch0003` 绑定的中国本机专用侧库。保留采集失败的原 Run、Usage 和审批。
- Owner 确认物理处理和存储均在中国本机，无云同步、远程内容备份或外部处理。现场检查为固定盘，未发现注册同步目录重叠。留存上限为 CSV 72 小时、Metadata／候选／复核理由各 30 日、内部权利审阅 90 日、最小非内容审计 365 日，均受更早的适用截止限制。
- Singapore Open Data Licence 允许在许可约束下商业使用及衍生处理，仍须署名并排除个人数据及未获授权的第三方权利。本地逐值筛查发生在加密留存之前，存疑或越界的整批仅记录许可内的诊断。内部权利审阅沿用 ACRA／data.gov.sg 署名、用途和去向边界。见 [Singapore Open Data Licence](https://developers.data.gov.sg/open-data-licence)、[API 服务条款](https://developers.data.gov.sg/privacy-and-terms)、[ACRA Open Data Initiative](https://www.acra.gov.sg/resources/open-data-initiative/)及[中国个人信息保护法](https://www.cac.gov.cn/2021-08/20/c_1631050028355286.htm)。
- 无 Key 公开路径已实际返回官方响应。本次本机计入全部 API 和文件请求，滚动 2 次／10 秒、5 次／60 秒，最少间隔 13 秒，5 API 加 1 文件 GET，最多 2 次 Poll，付费和自动重试均为 0。官方跨端点分桶、签名文件是否共享窗口和官方 UTC 日上限仍为 UNKNOWN。本机 UTC 日上限 6 次，保守限流与异常停止继续生效。见[官方 API 限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits)及[下载协议](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)。

## 真实执行账本

| 阶段 | 实际请求 | HTTP | 响应字节 | 结果 |
| --- | ---: | ---: | ---: | --- |
| 前置 Metadata | 1 | 200 | 12,865 | 53 列、固定九字段和身份通过 |
| Initiate | 1 | 201 | 103 | 已确认 |
| Poll | 1 | 201 | 1,833 | 官方返回文件 URL，未持久化 URL |
| CSV 文件 GET | 1 | 200 | 588 | 接收成功，解析拒绝 |
| 后置 Metadata | 0 | — | — | 按文件门禁停止 |

实际为 3 次 API 加 1 次文件 GET。4 次均在原 UsageLedger 结算，最短起始间隔 15.524 秒。已批准执行的额度记账余量为 2 API、0 文件。本机当日累计 4 次，剩余共享容量不足以批准新的完整路径。未重试、未再下载、未启用 Scheduler、未运行全局 Recover。实际费用为 0。

前置 Metadata 的官方更新时间为 `2026-11-16T02:11:01Z`，官方独立 Dataset Version 仍为空。前置原始 Metadata 及许可内证据留在本机协议库。后置观测、有效文件检查点、最终 Snapshot、SourceReceipt 和 CandidateReceipt 均未生成。此轮未达 `observed_metadata_stable`。见 [ADR-0007](../../architecture/adr/0007-acra-c-observed-content-binding.md)。

CSV SHA256 为 `d2155e7d6db57c15d807b8fe9ab65cdcc7c900c12dd15ef72a0ab3681f809626`。拒绝触发于 `secondary_ssic_code` 非空但不符合五位数字的校验。拒绝的原值和全文件行数无法从现有最小证据恢复，实际通过筛查数也无法确定。有效接收为 0。严格拒绝发生在原始文件可留存性核验前，因此无 CSV DPAPI 封套。零候选来自拒绝，合法零记录事务未发生。

## 工程修复与验证

- 复用现有传输、账本、候选事务和审阅 UI。在主窗口设置中加入独立单次执行确认。持久审批绑定两种 Scope Hash、当前权利、固定路径和预算。专用侧库仍验证迁移来源，实际写入后以已审计的库结构、专用权限标识和固定来源行重新核验，保留对真实候选复核的独立权限。没有新增公开 API 或改动历史迁移。见[单次执行门禁](../../../src/verdantrock_leads/worker/observed_live.py)、[侧库校验](../../../src/verdantrock_leads/b2b_sources/acra/observed_stores.py)及[现有协议](../../../src/verdantrock_leads/worker/observed_acra.py)。
- ACRA 明确次要业务活动为可选，已登记行业代码为五位。双阶段模式现复用项目既有空值识别规则，仅在次要代码是已识别缺失标记且次要描述也缺失时按空值处理。主 SSIC、固定九字段、三项筛选、行数、字节及内容筛查门禁保持原约束。非五位代码、未知标记或缺码却有正常描述仍拒绝。新增结构化拒绝字段、位置和列数，继续排除原值。官方公开资料未证明此次原值具体是哪种标记。见 [ACRA SSIC 指南](https://www.acra.gov.sg/register/business/choosing-reserving-a-business-name/finding-the-right-ssic-code/)及[固定投影校验](../../../src/verdantrock_leads/b2b_sources/acra/pinned_csv.py)。
- 合成 HTTP 边界覆盖 6 次路径、非零及合法零记录持久回执、非法次要代码、超权内容、HTTP 429、撤权后关闭内容访问、专用侧库重开及幂等清理。实际运行与隔离测试分别统计。首次合成链路发现测试时钟晚于真实系统时间引起的旧账本时钟门禁，使用受控历史时钟完成复测，原生产限流没有放宽。见[定向源码测试](../../../tests/test_acra_c_observed_live_bridge.py)和[验收证据](../../oss/evidence/oss_01_5_0217/verification.json)。
- Python 定向回归 81 项通过，另独立复测权利到期清理 1 项和 SAFE_START API 2 项通过。默认沙箱内两个 API 用例的 Windows socketpair 无法启动，隔离复测只允许本机测试通信，外部 HTTP 仍由测试夹具阻断。最终桌面构建成功，Node 136 项和 Rust 52 项通过。正式报告位置、统一索引与功能覆盖门禁通过。见[定向回归](../../oss/evidence/oss_01_5_0217/regression.xml)。
- Windows 原生使用同一个启动器和主窗口。新构建进入工作台与线索采集设置，原 Owner 会话复用。实际权利审批和真实执行授权由 Owner 在本机确认。重开应用后，原生界面从持久账本读回 `invalid_ssic` 及预算阻断，已加载的专用候选页为空。人工复核为 NOT EVALUATED。旧已验证构建保留作回退。

## 数据保护与剩余动作

对照 103 个入场文件摘要，4 个经授权的对象变化为 EXE 启动配置、Management、Worker 账本及新版独立协议库。其余 99 个摘要一致，包含原候选库、旧协议库、正式数据库、D22、旧 EXE、基线和历史报告。原 Owner 和有效 Session 复用。两条旧排队 Run、一个待对账 Run 和七条旧 Usage 当前仍可查。实际 Worker／Management 文件已变化，旧行未建立本轮逐行前置摘要。正式企业库写入 0，CRM 写入 0。原始材料、凭据、Session、内容型回执及私有配置均留在本机。受版本控制的启动配置仅更新项目相对路径和 EXE 指纹。

可选的历史业务源码指纹核验仍报告 82 处差异。与本轮入场 Git 清单比对后，差异集合一致。历史指纹未修改，本轮保护对象使用本轮入场摘要独立核验。

Git 开始基线由本地与 GitHub 独立读取交叉核对。对应的远端同步结果、提交和扫描见[同步核验](../../oss/evidence/oss_01_5_0217/git-sync-result.json)。

当前需要保持本次运行终态。最短下一步是在本机共享窗口与日预算都可覆盖完整路径时，由原 Owner 用新的一次性执行授权验证已离线覆盖的解析变更。可复用仍有效的 RightsGrant。任何新尝试均不沿用本次 Execution ID、授权、URL 或文件额度。只有实际非零候选事务及 Owner 本人复核落盘后，完整真实闭环才可转为 PASS。
