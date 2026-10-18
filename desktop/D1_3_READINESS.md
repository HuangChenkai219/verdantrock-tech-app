# D1.3 准备清单（启动前历史快照）

2026-10-18更新：以下正文保留为D1.2结束时的历史准备记录。D1.3本轮已实施的实际范围和证据以 `D1_3_IMPLEMENTATION.md`、`D1_3_ACCEPTANCE.md` 为准；不将原准备事项全部视为已完成。

当前宿主无业务命令、HTTP桥、文件权限、Python sidecar或认证接线；D1.3 不应以现有演示会话作为API身份。

- 冻结并核对 `lead-collection.v1`、`lead-worker.v1`、`lead-http.v1`，以当前68路径/77操作OpenAPI及真实源码为准。
- 明确可信连接地址、契约/模式检查；核对health与Worker状态，403/401/503及断连分别显示，不扩大CORS。
- 决定受限原生HTTP桥或精确Origin传输；每个新命令单独授权，不能添加通配HTTP、Shell或任意文件路径。
- 在新隔离数据目录和短时开发身份中，只读查询7条旧ACRA副本；正式库保持原样，MapPlace与登记候选分离，total=null及blocked_fields不补造。
- DTO/ViewModel与原界面薄适配，逐项替换Mock后才取消该项演示标识；真实业务回执才能显示业务成功，客户端admin不产生RBAC权限。
- 后续修改命令验证Idempotency-Key、If-Match、超时结果未知与needs_reconciliation；D1.3不自动扩大到D1.4。
- 若启动Python子进程，仅管理自身拥有的隔离API/Worker，关闭客户端不停止共享后台；不封装企业密钥、正式SQLite或可消费授权账本。
- 正式企业微信SSO、真实Provider/地图、CRM/研发服务、Sales准入、安装器签名/更新另验。

本次没有执行可选的只读API试接，以确保外壳交付止于D1.2；既有M4-Lite证据不重新归为本轮API验收。
