# M1.3.1｜验收报告

日期：2026-10-16。范围：受控传输代码、隔离验收、本机执行准备。

## 核心结论

**请求级门禁和隔离执行路径已实现；真实企业数据Execute仍保持准入阻断。** 本轮没有外部HTTP、正式授权签发、正式数据库写入或迁移。不能宣称已取得新加坡地图资料或完成真实双来源关联。

| 验收问题 | 结论 |
|---|---|
| 实际HTTP尝试是否逐次受限 | 新受控路径是；每次经既有唯一UsageLedger预留 |
| 接收字节是否硬限制 | HTTP响应实体读取及信用占用是；物理TCP/TLS/报头不是，授权未认可此定义时阻断 |
| 是否有不可监管底层远程读取 | 新入口没有native S3/远程URI读；原legacy路径未改，不能用于本试点 |
| 是否有可运行执行入口 | 有四阶段CLI，已用MockHTTP+真实本地Parquet执行；真实默认阻断 |
| 当前能否无条件正式采集 | 不能；缺实际版本/资产/许可及页脚最小化证据、新授权、计量定义及必要日额度审批 |
| 可否申请独立真实授权 | 可申请有条件24次包，先最多5次发现并暂停；不直接批准未知资产Range |
| M1/M3是否兼容 | 原服务/Schema未重写；隔离入库、建议、幂等、Review及实际M3地图端点已验证 |

## 实际验证证据

- `m1_3_1_red.xml`：实现前12项测试失败，确认门禁当时缺失。
- `m1_3_1_transport.xml`：12项请求/字节/权威路径基础验证通过。
- `m1_3_1_parquet.xml`：5项真实本地Parquet及受控Range验证通过。
- `m1_3_1_integration.xml`：9项隔离发现/准入/读取/版本验证通过。
- `m1_3_1_gates.xml`：30项扩展门禁通过。
- `m1_3_1_compat.xml`：62项新门禁、M2.1及M1.3兼容验证通过。
- 最终完整回归及完整性结论见本报告末尾追加的最终结果。

以上是不同轮次的重叠测试，不能相加，也不是新增真实企业样本。新增fixture全部明确synthetic；官方URL形状不证明mock内容来自官方。

隔离闭环实际执行：5个模拟发现请求 → 人工准入检查点 → 前置版本核对 → 实际本地Parquet解码且每Range记账 → 后置版本核对 → 旧标准化/入库 → 重复导入1次 → 名称建议/Review导出 → 实际M3 TestClient地图查询。没有自动确认关系、生产或销售。

## 数据保护

只读基线：`data/diagnostics/m1_3_1_before.json`；离线Preflight：`data/diagnostics/m1_3_1_preflight.json`。正式库版本保持0007/osm0001/acra_batch0002；5条Company、27条OSM、38个Google ID、7条ACRA候选、46条复核、33条字段证据及旧21项核实计划保留。最终hash核验见下文。

唯一既有源码修改是UsageLedger的可选事务回调；未修改既有采集器、配置、架构ADR、API契约、人工判断或预算记录。未来获授权Prepare的账本追加与本轮“零正式库写入”严格区分。

## 已确认的实质阻碍与最小下一步

离线实验确认：非选列联系方式统计可能位于Parquet页脚。不能靠九列投影或接收后删除证明未接收。当前实际资产页脚证据缺失，首个数据Range被阻断。

下一步应在新的明确批准下进行同一有界批次的发现，并取得/核对精确资产页脚证据；如果需要额外接收技术元数据中的非选列统计，必须先明确审批该接收边界。没有证据则继续停止，不扩大研究或盲目试探。

详见：IMPLEMENTATION_REPORT、TRANSPORT_BUDGET_REPORT、LIVE_READINESS、LOCAL_POWERSHELL_GUIDE（均为同前缀M1_3_1文件）。本任务后停止，不启动M3.1/M4或桌面软件。

## 最终实际结果

- **完整回归717 passed，0 failures/errors/skips，426.78秒。** 原685项保留，新增32项。证据：`data/diagnostics/m1_3_1_final_tests.xml`。
- 实际执行离线Preflight及CLI help；默认 `execution_ready=false`、网络环境prohibited。最终Scope Hash：`1d2c25a63c0efe53a07896a91fc881679434f21dbd25ca73c6b53ba6e108cf2d`，见 `m1_3_1_preflight_final.json`。早期离线预检文件保留，不拿它签发授权。
- 513个受保护原文件中仅UsageLedger的计划内修改发生变化；其余512个哈希未变，无缺失/意外修改。三份正式库整文件SHA256、全部表计数与版本一致，integrity_check=ok、FK错误=0；历史授权/预算/调用及六项ADR未变。证据：`data/diagnostics/m1_3_1_integrity.json`。
- 修改文件 `git diff --check` 通过，仅提示既有Git换行策略；未提交或推送。

### 独立标识的隔离闭环结果

机器可读证据：`data/diagnostics/m1_3_1_isolated_e2e.json`，synthetic=true、actual_external_http_requests=0。

| 指标 | 隔离模拟值，非真实SG结果 |
|---|---:|
| 模拟HTTP | 11（200×7，206×4） |
| 实体观察量 / 保守占用 | 5,574 / 5,574 bytes |
| Arrow解码累计 | 218 bytes |
| 扫描 / 目标地点 | 1 / 1 |
| 投影样本文件 | 431 bytes |
| 首次新增隔离地点 | 1 |
| 重导新增 / 重复 | 0 / 1 |
| 名称关联建议 | 1，仅辅助证据 |
| 独立确认生产 / 销售资格 | 0 / 0 |

该闭环使用真实本地Parquet编码/解码与实际SQLite操作，HTTP、许可及资产全部为fixture。新加坡真实地点采集仍为0，七条真实ACRA候选没有被匹配确认或改写。
