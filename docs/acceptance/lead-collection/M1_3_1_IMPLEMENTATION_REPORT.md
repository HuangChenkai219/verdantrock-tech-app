# M1.3.1｜实现报告

日期：2026-10-16。Architecture Baseline v1.0及六项Accepted ADR不变。本轮仅离线开发、隔离验证；外部HTTP、正式授权、正式库写入均为0。

## 实质交付

已实现独立的受控试点路径，**不再把一次 Arrow extraction 当作一次真实HTTP**：

1. `budget.py`：复用既有 UsageLedger、provider_runs、provider_usage。调用额度、最大实体字节预留、pending请求及使用记录在同一个SQLite事务提交。未新增预算数据库或表。
2. `http.py`：固定官方HTTPS地址、精确资产/ETag白名单；禁止重定向、自动重试和非identity内容编码；TLS验证开启，沿用正常环境代理，不修改网络限制。原始错误、请求头、Cookie、代理凭据和响应错误正文不记录。
3. `parquet.py`：向 PyArrow 提供受控Python随机访问文件。只获取获批页脚/文件标记及九字段的物理列块；不构造S3FileSystem、不传远程URI、不启用预取/多线程。非选列间隙返回本地零填充，不读取这些列的数据页。
4. `trial.py`：固定新加坡矩形、单次版本发现、发现后人工准入检查点、精确资产锁定、下载前后版本核对、原标准化/分类/入库、重复导入及Review导出。没有确认法人经营关系、工厂或销售资格。
5. `scripts/m1_3_1_trial.py`：Preflight / Prepare / Execute / Verify四阶段入口。当前Preflight只读；Prepare需要新的显式授权文件，Execute仍受环境和来源准入阻断。

## 最小修改清单

新增包：`src/verdantrock_leads/multi_source/overture_controlled/`，包含 `__init__.py`、`budget.py`、`http.py`、`parquet.py`、`trial.py`。

唯一修改的既有源码：`multi_source/usage.py`，增加可选 `reservation_recorder`，在原预留事务内记录请求身份。默认None，原调用方式不变；回调失败时整笔预留回滚。

新增三份测试：`tests/test_m1_3_1_transport.py`、`tests/test_m1_3_1_parquet.py`、`tests/test_m1_3_1_trial.py`。新增实施计划：`docs/plans/2026-10-16-m1-3-1-controlled-overture.md`。

没有修改 OvertureAdapter、分类匹配引擎、RelationshipService、M3 MapPlace、Provider配置、ADR或数据库迁移。

## 与现有业务衔接

数据路径直接调用既有 `adapt_overture`、`classify`、`LeadCollectionService.import_map_sample`、建议与Review导出。M3读取同一M1服务投影，无第二套主数据。正式运行时预算只允许写既有 `data/leads.sqlite3` 权威账本；下载业务结果写独立隔离副本。备份中的账本不能被当成新的真实预算权威。

当前试点单个获审资产，最多100地点；S3目录即使列出更多资产，也不会自动循环下载。目录截断/仅选择部分资产时不声称完整覆盖。

## 不能跳过的准入边界

- 计量对象为HTTP响应实体；非TCP/TLS/报头总流量。未来授权须显式接受这个定义，否则Prepare拒绝。
- 原日限额5保留。若要单日进行24次HTTP，必须在新授权中明确 `daily_http_limit=24` 和 `approve_daily_http_limit_override=true`；本轮未设置、未签发。
- Parquet页脚可能含非选列统计值。精确资产/ETag、页脚安全证据及页脚hash缺失时，不发出该资产的首个Range请求。当前官方资产没有这项证据。
- 解码前采用保守展开上界；无法证明满足16MiB的row group直接拒绝，不能用压缩大小冒充解码大小。可能因此无法处理真实发布文件；尚未实测，不能保证一定取得地点。

当前状态及具体下一步见 `M1_3_1_LIVE_READINESS.md`；实际测试结果见验收报告。
