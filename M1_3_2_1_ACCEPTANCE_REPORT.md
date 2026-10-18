# M1.3.2.1｜离线测试及验收报告

日期：2026-10-17。**当前只做单GET调查准备，没有真实请求、正式授权签发或正式库追加。**

## 1. 验收结论

技术入口已实现；真实运行仍WAIT，需用户批准本次固定单GET/256KiB、必要账本追加、技术用途和零费用条件，以及实际操作人的独立本机网络权限。当前Codex禁网，Execute默认关闭。

唯一URL为`https://stac.overturemaps.org/2026-09-23.1/catalog.json`。严格1次GET/262144实体bytes，TLS开启、无重试/重定向/跟随/HEAD/Range，统一UsageLedger和共享UTC日24次，旧授权和已消费额度不能复用。

## 2. 实际离线测试

最终选定回归 **137项，137通过、0失败、0错误、0跳过，191.55秒**；其中新调查24项，既有相关113项。不是重新运行全仓全部测试，也不将开发期间预期RED失败计为最终成功。

```powershell
.\.venv\Scripts\python.exe -B scripts/m3_offline_tests.py -q tests/test_m1_3_2_1_release.py tests/test_m1_3_2_supplemental.py tests/test_m1_3_2_metadata.py tests/test_m1_3_1_transport.py tests/test_m1_3_1_parquet.py tests/test_m1_3_1_trial.py tests/test_m1_3_2_authorization_completion.py --basetemp=data/test_tmp/m1321_regression --junitxml=data/diagnostics/m1321_regression.xml
```

最终JUnit：`data/diagnostics/m1321_regression.xml`。使用既有离线保护脚本阻断外部DNS/socket和真实Provider HTTP；Windows asyncio需要的本机回环不属于企业API请求。

覆盖成功接收与原始证据、精确URL/版本、字节上限、HTTP/格式异常、过期/许可/费用门禁、请求前预留、日额度、防重及并发领取、落盘中断后新进程核验/禁止重发、原业务/补充调查状态不变、全量links/assets及扩展属性保留、无空间证据不提升、三隔离库Prepare/备份/Execute/Verify。

Mock明确标synthetic，复用已保存公开技术文档作为不可变夹具，不是新采集。只读正式Preflight实际Exit Code=0，source_evidence_verified=true、investigation_registered=false、execution_ready=false。

实际Windows PowerShell **5.1.26100.9711** 下运行Preflight退出0，指南5个PowerShell命令块全部完成语法解析；4份本轮相关源码AST检查通过。没有执行真实authorize、Prepare或Execute。

## 3. Scope与历史

- 新计划Scope：`592e37fad08d2d58ae23e85b613c9c9919369ebafb6fecf5c775b8b1913a050c`；没有签发本次真实Authorization ID/Execution ID。
- 原业务Scope、Authorization ID、Execution ID和waiting_metadata_admission状态均不变；原真实调用5次/446417 bytes。
- 已完成补充调查Scope及completed_pending_review不变，3次/109089 bytes；真实原件SHA/调用22–24仍一致。
- 当日Overture快照8/24、日余量16；新计划若未来获批执行一次，仍须发送前重查，不是已预留。
- 本轮新增HTTP0，Parquet/Registry/企业API0，技术和业务准入0。

## 4. 数据库与兼容性

三库只读完整性均ok、外键错误0，本轮前后SHA实测相同：

| 正式库 | 版本 | SHA256 |
|---|---|---|
| leads.sqlite3 | 0007 | `984db1c81c28136dc70505e80285a6268c31caa7f4af3a388513b7b8d05bc761` |
| osm_leads.sqlite3 | osm0001 | `e68dc8a611762ea39466be955399c414fb4dfcef00878bbb637319a4cef7ab96` |
| acra_tasks.sqlite3 | acra_batch0002 | `5ea3e76008cd7399d4ff5bc7f1e06052deeb0426b2ae97ee805b4ce74c4dc31d` |

当前正式企业5、OSM27、ACRA候选7、Google ID38、复核46、字段证据33、provider_runs18、provider_usage24。未修改企业、人工判断、生产或销售资格。

仅对旧supplemental调查模块增加兼容的可信profile配置，旧默认值与Scope保持；M1/M2/M3业务实现和契约、UsageLedger、ControlledHTTP实际wire reader及六项ADR不变。没有第二预算权威，也没有启用正式调度或员工登录。

本轮449个既有文件的保护快照中，仅`supplemental.py`发生预期兼容修改，其余448个hash不变，包含所有旧报告、正式库、历史授权/原件、架构、配置和其余源码/测试。新增为本次5份交付文档、1个独立profile模块、1个CLI、1个测试文件；本次正式授权/执行目录均不存在。没有覆盖工作区原有无关修改或提交/推送Git。

兼容回归覆盖旧传输/Parquet/技术检查、M1导入关联及M3投影等相关链路；未重跑完整Worker/所有HTTP API测试，不把接口未变声称为M2或M3又完成一次全业务验收。STAC解析执行最小受支持结构校验和证据整理，没有下载远程schema或自动验证所有第三方扩展语义。

## 5. 直接回答

| 问题 | 结论 |
|---|---|
| 是否具备真实调查技术条件 | 代码和隔离流程已准备；合法独立环境/新批准/用途与费用确认仍待满足，当前不允许真实执行 |
| 是否严格1次GET | 是，固定caps、操作/精确URL白名单、唯一持久化预留/领取；重复Prepare/Execute不能续额 |
| 是否存在隐藏HTTP | 本新入口未引入远程文件系统或隐含探测；只经原ControlledHTTP发送一个GET；不把此结论扩张为所有旧Provider均无其他IO |
| M1/M2/M3是否兼容 | 应用契约未改，相关旧链路通过本轮选定回归；不是重新完成真实联合业务验收 |
| 原始授权/数据库是否保留 | 本轮只读核验，无迁移、无修改旧Scope/状态/账本 |
| 还需批准什么 | 精确单GET范围、实体/日额度及原账本必要追加、技术使用/零费用确认、实际操作人及独立环境权限；不含footer/业务许可 |

文件索引：[实施](M1_3_2_1_IMPLEMENTATION_REPORT.md)、[范围与申请草案](M1_3_2_1_AUTHORIZATION_DRAFT.md)、[本机指南](M1_3_2_1_LOCAL_POWERSHELL_GUIDE.md)、[后续决策标准](M1_3_2_1_NEXT_DECISION.md)。完成离线工作后停止，等待用户审核。
