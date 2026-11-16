# M1.3.2 SupplementalDiscovery｜离线验收报告

日期：2026-10-17（Asia/Singapore）。**离线工程验收通过；真实执行准入 WAIT。** 本轮真实外部 HTTP 0 次，没有创建真实授权文件、登记或消费请求额度；没有执行原业务 Prepare/Execute、Parquet Range 或数据库迁移。

## 1. 实际交付与测试

完成独立调查模型、精确三 URL GET 入口、原唯一 UsageLedger 门禁、原件与审计保存、有限 STAC 解析、只读 Verify、安全摘要导出及 PowerShell 5.1 流程。修改仅为现有预算/传输/登记流程的兼容钩子和必要异常修复，没有第二个预算权威。

最终选定相关回归：**113 项测试，113 通过、0 失败、0 错误、0 跳过，111.24 秒**。其中新调查专用 30 项，既有相关用例 83 项；这是本轮实际执行的相关回归，不冒称已重新运行全仓测试。开发中的 RED/修复过程和一次未完成的受限通道运行不计为最终通过证据。

最终命令：

```powershell
.\.venv\Scripts\python.exe scripts/m3_offline_tests.py -q tests/test_m1_3_2_supplemental.py tests/test_m1_3_2_metadata.py tests/test_m1_3_1_transport.py tests/test_m1_3_1_parquet.py tests/test_m1_3_1_trial.py tests/test_m1_3_2_authorization_completion.py --basetemp=data/test_tmp/m132_supplemental_verified --junitxml=data/diagnostics/m132_supplemental_verified.xml
```

最终 JUnit：`data/diagnostics/m132_supplemental_verified.xml`。前后保护核对：`data/diagnostics/m132_supplemental_integrity.json`。这些本地证据均在 Git 忽略目录。6 份本轮相关源码的 AST 解析、4 份交付文档链接/代码围栏检查、5 个 PowerShell 5.1 命令块语法解析和相关 Git diff 空白检查通过。

本轮测试均使用 Mock Sender、临时数据库和本地离线保护脚本；保护脚本拒绝外部 DNS、socket 和真实 requests 发送。关键证据：

- 六种精确 URL 变体拒绝、Range 拒绝；每 URL 一次、三次上限、逐请求持久化预留。
- 单实体 262144 / 总实体 786432 字节门禁，原五次 + 另十九次历史使当天达24后拒绝新发送。
- TLS 校验、禁重定向、无自动重试；302/403/429/压缩/超长响应和未知状态均停止。
- 超时/连接异常不泄露原始异常字符串；字节占用保持，对账前不重复发送。
- 过期/延长有效期、篡改批准字段、重复登记和双线程并发执行保护。
- 原行、Scope、Execution、状态不变；全局 bbox/首文件不能自动选资产。
- 原件与旁车共同篡改、分析篡改、响应后保存中断均被识别。
- 三个隔离数据库备份、Mock 完整闭环、历史行 hash、来源库 hash 和完整性检查。
- 原有技术元数据、受控传输、Parquet、业务处理/关联/API及授权补全相关回归。

已实际使用 **Windows PowerShell 5.1.26100.9711** 启动只读新 preflight，Exit Code=0，无外部请求。没有把 Mock 200 当作官方响应。

## 2. 真实状态和限额关系

| 指标 | 本轮核验结果 |
|---|---|
| 原授权 | `m1_3_2_91e7dfe6-bf4b-4c9d-8296-71be6dd63233`，不变 |
| 原执行 | `a7a21e88-7151-4204-a231-3a9eb7827dbb`，不变 |
| 原 Scope | `0ee4c26ea0b63e4001c917e4fc5083b8f411f5ab286a5ec702ed87de90338aab`，不变 |
| 原 release/状态 | `2026-09-23.1 / waiting_metadata_admission` |
| 原真实调用 | 5次 HTTP200，446417实体bytes；未新增或改写 |
| 新调查真实调用 | 0次、0bytes；真实授权/执行目录均不存在，尚未登记 |
| 调查新 Scope | `a9864b727e1a60f45b94b4fd4a447a8fd405c18b8b2e2b3329a4a7f436c58cd3` |
| 同UTC日已用/日上限 | 5 / 24；当前快照日余额19，不代表未来预留 |
| 若后续本调查执行满3次 | 同日累计最多8/24，当日余量最多16；原run仍5，不转移额度 |
| 新调查拟用资源 | 3次GET、768KiB总实体、256KiB/响应；无Range/企业行 |
| 真实网络环境 | 当前Codex prohibited；没有移除限制或切换出口 |
| 来源准入 | TechnicalAdmission=false；Business RightsGrant=false |

新调查和原业务均使用现有 `data/leads.sqlite3` 同一 UsageLedger。新独立 Scope 和待人工登记的调查授权不会延长原截止 `2026-10-23T00:00:00+08:00`。

## 3. 正式三库和历史保护

只读 `integrity_check=ok`，三库外键错误均0；前后文件 SHA256 完全一致：

| 库 | 版本 | SHA256 |
|---|---|---|
| leads.sqlite3 | 0007 | `f37776b6e303032b130f253e4f22b8c58fcbd678a202d7509edcb85bff26c0c5` |
| osm_leads.sqlite3 | osm0001 | `e68dc8a611762ea39466be955399c414fb4dfcef00878bbb637319a4cef7ab96` |
| acra_tasks.sqlite3 | acra_batch0002 | `5ea3e76008cd7399d4ff5bc7f1e06052deeb0426b2ae97ee805b4ce74c4dc31d` |

保留5条正式企业、27条OSM要素、38个Google Place ID、7条ACRA候选、46条复核、33条字段证据，以及所有来源观察、旧授权和预算。未修改人工确认、生产或销售资格。正式 provider_runs 仍17、provider_usage仍21，新调查无登记行。

264个本轮保护快照中的既有文件无删除；只变动三个预期源码 `budget.py/http.py/trial.py`，其余历史文档、配置、架构、授权证据、旧脚本和三库 hash 未变。新增文件详见 [实施报告](M1_3_2_SUPPLEMENTAL_IMPLEMENTATION_REPORT.md)。未覆盖工作区原有其他修改，未提交或推送 Git。

## 4. 准入判断与尚未完成项

- **PASS：离线受控入口和风险验证。** 可以提交本轮材料供用户审阅，并在符合许可的独立本机环境确认后使用单次调查入口。
- **WAIT：真实调查。** 尚需实际操作人确认、网络许可依据、有效期、私密授权文件和新登记；本轮没有自动签发或执行。
- **WAIT：SG单资产定位及混合许可。** 没有新的真实 STAC/Apache/NOTICE；未来即使三个HTTP200，也只代表资料取得，不是许可结论。若只给下一层href，需另行精确审批，不跟随。
- **关闭：原业务技术准入、业务许可、真实Footer、企业地图采集和正式入库。** 不解锁 M2/M3/M4 或桌面开发。

后续唯一入口见 [本机指南](M1_3_2_SUPPLEMENTAL_POWERSHELL_GUIDE.md)，授权字段和共同日额度见 [授权计划](M1_3_2_SUPPLEMENTAL_AUTHORIZATION_PLAN.md)。本轮完成后停止。
