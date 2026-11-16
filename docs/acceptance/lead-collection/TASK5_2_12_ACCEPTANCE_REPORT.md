# 任务5.2.12｜ACRA真实Metadata归档与三任务准备验收

日期：2026-10-15（Asia/Singapore）。Architecture Baseline v1.0及ADR-0001–0006保持Accepted，未修改架构文档或启动迁移。

## 1. 结论

**任务5.2.11真实Metadata连通性验收通过，归档完成；B/A/C新批次计划、保护入口和本机指南离线验收通过，等待新明确联网批准。**

本轮没有任何外部API请求、企业文件下载或正式数据库写入；新批次未prepare、未签发授权/执行ID、未创建claim或调用。532项完整离线回归全部通过。当前Codex仍声明禁止联网，不在此通道执行真实采集。

## 2. 真实验收归档证据

已逐份读取data/diagnostics/task5_2_11/下六份文件：authorization_plan.json、authorization.json、execution.json、claimed.json、call.json、result.json。计划/正式授权一致，四项身份ID关联一致，请求在授权有效期内。与用户提供指标相符：

| 真实指标 | 文件核对结果 |
|---|---|
| HTTP / actual_requests / synthetic | **200 / 1 / false** |
| status | metadata_validated |
| metadata_connectivity_passed | true |
| response_bytes / elapsed_seconds | 12,853 / 1.364 |
| Dataset ID | d_3a3807c023c61ddfba947dc069eb53f2 |
| source_version | **2026-10-14T17:16:54+08:00** |
| necessary_field_count / 实际映射数量 | 9 / 9 |
| 授权ID | acra_network_task5_2_11_191491c5-0581-4f94-8470-13c99b605b9e |
| 执行ID | 9dc0d8ce-4a8e-4376-b8a6-b010bb61a4e8 |
| 请求ID | 6d05ace3-caef-4c2a-a39a-42be79b2420e |
| 本次归档引起的新请求 | 0 |

独立本机PowerShell的环境身份由用户明确确认；回执证明固定官方GET、TLS/无重试约束下的非模拟调用，不宣称回执是进程链证明或第三方数字签名。九字段中UEN/登记日期的data_type为null，继续保持unknown。

已向 [TASK5_2_11_ACCEPTANCE_REPORT.md](TASK5_2_11_ACCEPTANCE_REPORT.md) 追加第9节真实验收，原报告字节前缀完整保留，之前Codex离线0请求与历史unknown结论没有改写。六份真实回执没有修改。result.json无databases_modified键；数据库未改结论通过stored_enterprises=0、固定Metadata执行范围和三库与任务11请求前全部表行哈希一致独立支持，未伪造该字段。

这一验收仅覆盖B Metadata连通性与结构，不表示企业CSV、A/C元数据、生产能力或销售资格通过，也不表示Codex禁网已解除。

## 3. 已准备的三个任务

| 执行顺序 | 分片 | Dataset ID | 条件 | 本轮执行 |
|---|---|---|---|---|
| 1（任务A） | B | d_3a3807c023c61ddfba947dc069eb53f2 | Primary SSIC23951 + Local Company | 未执行 |
| 2（任务B） | A | d_8575e84912df3c28995b8e6e0e05205a | Secondary SSIC23951 + Local Company | 未执行 |
| 3（任务C） | C | d_c0650f23e94c42e7a20921f4c5b75c24 | Primary SSIC23959 + Local Company | 未执行 |

固定业务Hash：d60635bd70889cc5cc69d623091e7616e003639f698f46791ec8e8b38e05fd76。机器计划authorization_granted=false、locked_scope_hash/source_version/task_id=null；不会将B已验证历史版本或A/C旧目录时间静默绑定到未来执行。

未来获批后，以新的acra_batch_task5_2_12_<UUID>/execution_id开始；B/A/C各一次当前Metadata计入总额度，全部结构通过后复用5.2.9生成确定性jobID及Scope Hash、一次锁定。下载前逐任务再比版本和结构；漂移、历史未完成ID冲突、许可/字段异常均停止，不换ID或覆盖旧任务。

当前只读目录显示：B disabled/schema_checked、A/C enabled/schema_checked；本轮未启用B。新入口允许B进入既有受控版本发现，只有真实结构校验后原bind_versions才能启用，不能靠入口跳过disabled或结构检查。

## 4. 拟批准资源边界

- 整批18次HTTP尝试，逐任务最多6次；初次Metadata也计入。
- 整批6次Poll，每任务2次；没有额外恢复额度。
- 每文件2MiB、3文件总6MiB；每任务处理20行、整批60行。
- 每任务标准组合：Metadata1 + Initiate1 + Poll最多2 + 下载前Metadata1 + CSV1。
- 使用现有目录证据，不另发Collection请求；逐任务顺序执行，现有12.1秒最小间隔，无自动失败重试或备用API。
- 预计官方API费用US$0；无Google或其他商业API，原预算不改。未核对官方账户实际账单。

持久化原子账本同时限制批次和任务，保留不确定预留，不能通过失败/新ID获取额外余额。文件及记录总上限由3个固定任务和每任务硬上限共同约束，不开放任意任务组合。

## 5. 代码检查与最小兼容修改

1. 新增 [scripts/task5_2_12_batch_trial.py](../../../scripts/task5_2_12_batch_trial.py)：独立薄入口，提供plan/preflight/prepare/execute/verify；仅plan/preflight/verify为当前允许阶段。真实prepare/execute同时要求新的批次批准确认、合法环境确认及无禁网声明；代理/CA政策不明确时阻断。
2. 修改 [scripts/task5_2_9_version_trial.py](../../../scripts/task5_2_9_version_trial.py)：将授权前缀/引用、测试证据位置/数量、旧B初始状态检查、初始化和额外保护路径提取为可配置常量。旧入口默认仍是Task9，原失败标记和三任务协议不变。新入口通过独立模块命名空间复用，**不改旧模块全局状态**。
3. 新入口使用独立Task12文件/ID，仅接受该前缀及有效UUID的批次授权；旧Task9/Metadata授权不能消费。新入口要求现有acra_batch0002，不调用初始化或迁移；未来prepare先备份三库，再登记新授权。
4. 新增 [tests/test_task5_2_12_batch_entry.py](../../../tests/test_task5_2_12_batch_entry.py)：8项入口/授权/范围/环境/历史隔离回归。

没有修改src/中的采集引擎、统一Provider契约、RightsGrant、行业识别、UEN去重或版本/预算安全协议；没有修改配置、凭据、SSIC映射、数据库或Accepted ADR。新代码仅在现有既定安全原则内适配未来受控本机执行，不是架构迁移。

## 6. 本机PowerShell流程与停止策略

完整步骤见 [TASK5_2_12_LOCAL_POWERSHELL_GUIDE.md](TASK5_2_12_LOCAL_POWERSHELL_GUIDE.md)。分为现在可运行的纯离线检查，以及**尚未授权、必须等待批准**的真实块。

未来获批后，从开始菜单独立启动PowerShell，在项目根目录使用现有.venv。先检查三库、RightsGrant、目录身份和测试证据，再分别确认已有负责人批准及合法出站HTTPS权限。prepare新建独立授权/执行ID与三库备份；execute才发HTTP；finally只读verify，输出安全结果。

成功、partial、waiting、失败及中断均保留原claim/账本；不能删除或重复execute。两Poll后等待保存Initiate身份，不新增Poll；超20行标partial，overall phase可能completed，必须看每任务status。下载前漂移不重新绑定；URL失效/超字节/未知权限不放宽。后续恢复要单独审阅和授权，当前入口不提供自动resume。

已将完整未来操作块在当前受限Windows PowerShell5.1中实际执行到离线预检；按预期以非零退出，**在确认提示、prepare和任何HTTP之前停止**。无新baseline/claim/授权生成。没有在合法联网通道中测试真实批次。

## 7. 实际测试与检查

- 新入口测试先失败（尚无独立入口），实现后定向10项通过（新8项 + 原Task9入口2项）。
- **当前代码完整回归：532 passed，0失败/错误/跳过，200.55秒（XML suite200.490秒）。** 见 [完整JUnit](../../../data/diagnostics/task5_2_12_tests.xml)。
- 完整回归包含原515项、Task11新增9项、Task12新增8项；测试使用Mock/临时库，整体阻断socket连接和Requests真实发送。模拟HTTP200不计为真实业务验收。
- 两个批次脚本编译通过；当前真实文件plan/verify命令成功；preflight本地offline_ready=true、测试532项，但环境network_permission=prohibited，所以返回2，正确拒绝进入真实步骤。
- PowerShell5.1不解析大小写同名环境JSON键，指南使用退出码，不删除代理或禁网变量。
- 未运行新企业数据API或重跑Task11，未使用Task9剩余17次额度。

## 8. 数据与历史完整性

| 对象 | 当前确认 |
|---|---|
| 正式企业 / OSM / Google Place ID | **5 / 27 / 38**，不变 |
| ACRA候选 / 复核 / 字段证据 | **3 / 42 / 33**，不变 |
| 企业核实计划 | **21项**，保留 |
| 三库revision | 0007 / osm0001 / acra_batch0002，不变 |
| integrity_check / FK错误 | 三库全部ok / 0 |
| 三库全部表行哈希 | 本轮前后一致，也与Task11真实Metadata请求前快照一致 |
| 历史授权/预算/调用/来源/人工判断 | 保留，不重置或覆盖 |
| Task11六份实际回执 | 原文件字节不变 |
| 新批次prepare / claim / HTTP | 未发生 / 未发生 / 0 |

本轮没有正式数据库变更，因此不执行迁移、备份恢复或数据库重建；未来实际prepare负责新备份。文档归档仅追加Task11报告，原文前缀校验保留。保护快照核对无非预期改动；详见 [完整性证据](../../../data/diagnostics/task5_2_12_preservation.json)、[三库只读审计](../../../data/diagnostics/task5_2_12_history_audit.json)。

## 9. 交付清单与剩余事项

- [TASK5_2_12_EXECUTION_PLAN.md](TASK5_2_12_EXECUTION_PLAN.md)：三任务、版本锁定、预算、状态和验收层次。
- [TASK5_2_12_LOCAL_POWERSHELL_GUIDE.md](TASK5_2_12_LOCAL_POWERSHELL_GUIDE.md)：完整本机步骤，实际执行块明确等待批准。
- 本验收报告；Task11原报告追加真实验收。
- [机器计划](../../../data/diagnostics/task5_2_12_plan.json)、[预检](../../../data/diagnostics/task5_2_12_preflight.json)、[Metadata归档证据](../../../data/diagnostics/task5_2_12_metadata_archive.json)、测试及保护证据。

**尚未取得新批次联网批准。** 当前可以提交受控方案供审阅，不能宣称B/A/C企业获取、跨规则真实UEN重复、合规新增候选、工厂/生产或销售资格已通过。本轮企业数据未执行，相关业务数量未知；新增企业/复核写入为0。

请审阅指南和计划后决定是否批准上述18次有界批次。批准后仍须在独立获准终端执行并回传安全结果，才能追加真实采集验收。本次工作到此停止，不自动执行批次、其他分片/行业、全国扫描、调度、泛微、云端或桌面开发。
