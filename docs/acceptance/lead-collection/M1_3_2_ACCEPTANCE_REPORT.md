# M1.3.2｜离线准备验收

日期：2026-10-16。依据Architecture Baseline v1.0及六项Accepted ADR。

## 1. 核心结论

**技术元数据阶段已实现并通过隔离验证，可提交一次有条件、最多24次HTTP的真实批次申请。当前尚未批准联网，真实Execute仍阻断。**

本轮实际外部HTTP=0、真实footer=0、真实地图获取=0、正式可消费授权=0。不能声称新加坡双来源真实业务验收已完成。

## 2. 对交付要求的逐项结论

| 要求 | 结论 |
|---|---|
| 头4/尾8/有限footer真实代码路径 | 已实现，真实本地Parquet＋Mock206测试；footer<=2MiB |
| 唯一UsageLedger | 复用原provider_runs/provider_usage，原子请求/字节预留；无新表/预算库 |
| 技术最多3、发现最多5、整批最多24 | 新阶段在原预留事务内检查；计数不因恢复/换ID重置 |
| Range/ETag/If-Match/206/长度 | 复用原ControlledHTTP；没有自动重试、重定向或全文件fallback |
| PyArrow远程旁路 | 新阶段只解析本地BytesIO；业务仍用原RangeFile，native S3拒绝测试通过 |
| 敏感接收默认拒绝 | 无独立证据及预期hash或未来明确原始内容批准时，0个文件Range |
| 技术不等于业务许可 | 两个独立准入检查点；未知/混合权利或不合格metadata不放行数据 |
| 额外统计不留存 | 只存存在性/数量/hash，不写raw footer、未知值至日志/企业库/CSV/API |
| 历史Scope与授权 | 旧M1.3.1类/Scope/记录保留；M1.3.2有新稳定ID及不同Scope |
| 来源及结构 | 当前真实release、资产、许可、九字段、footer和可处理row group仍unknown |
| 真实入口 | CLI已具备四阶段＋单独技术/业务参数；必须新批准/合法本机网络，当前不执行 |
| 企业关系/生产/销售 | 没有真实新增确认；缺证据保持unknown/pending |

## 3. 实际离线业务结果

最终代码证据：`data/diagnostics/m1_3_2_offline_e2e_013a5fcc-14e2-4a1c-b1e3-aee8d71212b3.json`，synthetic=true、actual_external_http_requests=0。

| 指标 | 实际隔离结果 |
|---|---:|
| 只读复制的真实既有ACRA候选 | 7 |
| Mock HTTP | 14（发现5、技术3、版本2、业务Range4） |
| Mock实体观察 / 保守占用 | 9,312 / 9,312 bytes |
| Mock footer | 3,726 bytes，九字段兼容 |
| 扫描 / 合格模拟地点 | 1 / 1 |
| 首次新增 / 本地重导新增 / 重复 | 1 / 0 / 1 |
| Review导出 | 1条模拟地点 |
| M3地图接口 | 200，明确synthetic |
| 与七候选关联建议 | 0，没有强行创建关系 |
| 独立真实关系 / 生产 / 销售新增 | 0 / 0 / 0 |

另有纯fixture测试形成一条模拟建议，验证确认缺独立证据被拒、暂缓、撤销、地图读取与导出。它不是上述真实七候选的关联结果，也不是人工确认真实企业。

## 4. 测试与修复记录

- `m1_3_2_red.xml`：新模块实现前22项失败，保留红灯证据。
- `m1_3_2_targets2.xml`：59项通过，包含旧受控HTTP/Parquet/业务流程。
- `m1_3_2_final_targets.xml`：61项通过；`m1_3_2_verify.xml`：30项通过，包含只读对账。它们重叠，不能相加。
- 额外结构审查以本地Parquet复现：带点的额外根字段被误当子字段、外部列块路径未阻断。`m1_3_2_structural_red.xml`两项失败，补上新阶段拒绝后`m1_3_2_structural_green.xml`两项通过；旧读取器未重写。
- 一次开发中全量运行在审查修复时主动中止，不作为通过证据。最终冻结业务源码全量：**862项通过，0失败/错误/跳过，618.06秒**，证据`data/diagnostics/m1_3_2_final_full.xml`，862个不同用例，原830项保留＋新增32项。
- 为让对账单测不依赖正式数据库，随后仅完善其隔离版本表夹具，未改变业务源码。最终新增阶段32项再次全通过（55.85秒），`data/diagnostics/m1_3_2_final_isolated.xml`；它与862项重叠，不相加。首次夹具缺版本表的失败已修正，没有放宽业务校验。

全量命令：`.\.venv\Scripts\python.exe scripts/m3_offline_tests.py -q --basetemp=data/test_tmp/m1_3_2_final_full --junitxml=data/diagnostics/m1_3_2_final_full.xml`。最终新阶段命令同入口、指定`tests/test_m1_3_2_metadata.py`及独立临时路径。没有通过重复联网取得验证证据。

所有测试使用Mock、临时数据库和外网阻断守卫。本轮没有以模拟许可/官方URL形状证明真实来源准入。现有身份测试只作回归，真实企业微信继续暂缓。

## 5. 正式数据与审计保护

开始快照`data/diagnostics/m1_3_2_before.json`：634个既有文件及正式三库。最终核对`data/diagnostics/m1_3_2_integrity.json`：**631个原文件哈希不变，3个预期包内修改，0缺失/非预期修改；三库整文件SHA-256、版本及全部表计数完全一致，integrity=ok、FK错误=0**。文件也记录最终源码hash与两份测试统计。

只允许本任务三处既有包内修改：`budget.py`、`trial.py`、`__init__.py`，新增metadata模块、两个脚本、测试及本轮五份报告。M1/M2/M3/身份代码、配置、Accepted ADR、旧授权/调用/报告不改。

应保留实际数量：正式企业5、OSM27、Google ID38、ACRA7、复核46、字段证据33、21项旧核实计划及全部观察/人工动作。本轮无正式迁移、账本写入、企业关系或资格修改。

未来获准真实执行才允许原权威账本的本次增量。新Verify对usage与请求日志一一对账，历史行校验仅排除本次run，旧授权/已消费额度仍纳入保护；不会声称两个分库有天然原子提交。

## 6. Scope、剩余条件与停止

最终Scope：`0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`，与旧M1.3.1不同；未来从实际Preflight生成，不复制开发中较早hash。没有创建可消费授权文件。

执行前仍需：新批准、实体字节定义/日额度/必要审计追加的明确许可、技术原始内容接收依据、获准本机外网、当前官方发现、精确资产及独立业务RightsGrant。结构不兼容或row group超过资源时停止，不保证24次就能获取目标地点。

交付：[实现报告](M1_3_2_IMPLEMENTATION_REPORT.md)、[元数据安全](M1_3_2_METADATA_SAFETY_REPORT.md)、[授权包](M1_3_2_AUTHORIZATION_PACKAGE.md)、[PowerShell指南](M1_3_2_LOCAL_POWERSHELL_GUIDE.md)。本轮完成后停止，等待明确批准；不执行真实采集，不启动M2/M3/M4新阶段、正式SSO或桌面开发。
