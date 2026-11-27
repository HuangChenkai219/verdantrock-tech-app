# OSS-01.5.2｜ACRA C 分片有界试点

2026-11-24（北京时间）。**真实闭环验收 BLOCKED。** 已实现 C 分片三条件投影保护和指定执行 ID 的 Worker 入口，真实审批签发、API 请求、下载、暂存和人工复核队列均 **NOT RUN**。保留 OSS-01.5.1 与 LRI-02 历史结论。[机器核验](../../oss/evidence/oss_01_5_02/verification.json) · [未签发回执记录](../../oss/evidence/oss_01_5_02/source-receipt.json) · [九字段映射](../../oss/evidence/oss_01_5_02/field-mapping.json)

## 来源及许可

官方页面确认 `d_c0650f23e94c42e7a20921f4c5b75c24` 属 C 分片，共 53 列，页面显示 2026-11-16 更新。页面日期只作定位证据。API release/version、当前筛选接受情况和真实行数仍为未知。官方指南继续描述 initiate/poll 的 GET JSON 请求与 poll 签发的文件链接。[C 分片](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view) · [下载指南](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)

试点用途限内部研发、线索发现和人工复核，保留 ACRA、数据集、访问日期及许可链接的署名。个人数据、未获许可的第三方内容及背书暗示不在范围。九个字段仅登记为拟用来源投影，现行 `RightsGrant` 的业务事实字段 `company_name` 未扩大。行业代码及描述保留登记语义，不能据此确认主营产品、生产或工厂。实际 CSV 访问日期和文件 SHA256 尚无。[Singapore Open Data Licence](https://data.gov.sg/open-data-licence)

## 实施与现场阻塞

- [现有传输与解析](../../../src/verdantrock_leads/b2b_sources/acra/filtered_transport.py)新增显式 C 分片模式，固定九列，要求 `23951`、`Local Company`、`Live Company` 三个 EQ 条件。逐行再次验证条件，超过调用者上限即拒绝，试点最多 20 行、2 MiB、3 次 Poll、7 次请求，间隔至少 13 秒。旧默认投影和版本协议保持原样。沿用原 UTF-8、官方 poll 链接来源、防重定向、机密传递隔离及限量逻辑。
- [原 Worker](../../../src/verdantrock_leads/worker/runtime.py)的 `run_once(execution_id=…)` 定向走[原领取权威](../../../src/verdantrock_leads/worker/service.py)。仅通过参数化 SQL 匹配从未开始且无 pending 的指定 queued Run。复用原授权、租约、fencing 和回执，跳过全局 Recover 和调度。未在真实 DEV_LOCAL 创建试点 Run。
- 真实单 Owner 路径尚未接线。DEV_LOCAL 原 Owner 和会话只读核验通过。需要由同一有效 Owner 操作在原 Management 中记录三个可区分的决定，绑定新 scope、execution、来源许可及预算，再交给能验证这些记录的现有 Worker 发送路径。旧 `capture_authority` 承担六回执历史接收，仍要求独立审核，旧版本器的直接网络入口仍由 `worker_execution_required` 拒绝，现有 ACRA Worker Provider 仅接 OfflineAcraTransport。没有删除旧差异校验、放开 SyntheticTransport 围栏、直接调用历史真实试验脚本或补造审批。阻塞条件是新审批到真实发送和九字段候选接收尚未连通。

## 验证与保护

隔离测试覆盖定向领取、同一执行重放、无全局恢复、旧队列原样、三条件、严格行数、投影、既有 Usage/UNKNOWN 和候选接收。请求时间序列、实际 API 版本、下载字节、处理行数、真实 UEN 去重、真实候选写入和性能对照均未测，数值留空。只浏览官方说明和数据集页面，试点 API 和数据文件请求均为 0，没有签发 URL 或凭证输出。[JUnit](../../oss/evidence/oss_01_5_02/regression.xml)

核对真实 DEV_LOCAL、D22、正式库、原 Owner、两条 `queued`、一条 `needs_reconciliation` 和 Usage ID 1，结果见机器记录。本轮未启动真实 Worker 或 Scheduler、未使用旧 CSV 或历史授权、未更改源配置、未写入正式库、未提交或推送 Git。
