# D22-03｜D22 正常启动写入批准清单

本清单是拟议授权范围，当前未获执行授权、没有执行原库写入。来源：[源码定位](evidence/d22_03/source-evidence.json)、[本轮只读状态](evidence/d22_03/current-d22-readonly.json)、[D22-01 旧写入面](evidence/d22_01/startup-write-surface.json)。

## 1. 必要的 Management 登录管理写入

复用原 `d4_workspaces.refresh_session → ManagementService.challenge/login/verified_session`。这是原隔离员工的页面会话，不是 Windows Owner 身份认证或业务授权；不改变员工、角色和国家范围。新会话不能突破 Owner 签名、RBAC 或启动只读围栏。

| 目标 | 具体允许的变化 | 限制 |
| --- | --- | --- |
| `management.sqlite3/challenges` | challenge 删除已过期的登录挑战；插入本次登录 state_hash；login 消费本次挑战 | 不是 `objects` 中的 Owner challenge，禁止清理原 Owner challenge |
| `management.sqlite3/sessions` | 为原员工插入本次原一小时会话 | 不改旧会话、员工/Owner identity；不续写或伪造 Owner 会话 |
| `management.sqlite3/audit` | 追加 login 成功/失败审计 | 仅追加，不改旧行；对应 SQLite AUTOINCREMENT/页/WAL 变化属于该事务物理结果 |
| 原七库 schema/bindings | 只读校验存在、版本、authority_path | 不创建/迁移/安装治理，不调用 Store.create 或隐式 bind 写入 |

当前 challenges=0、sessions=40、audit=62，原 Owner challenge 对象为3、Owner identity=0、政策=0。一次成功登录通常留下 sessions +1、audit +1，临时登录 challenge 创建并消费；重试/失败须如实保留，不把失败后仍存在的新会话当成未发生。

允许登录管理写入后，Management 文件 SHA 将正常变化；验收应比较允许表的新增记录与其他历史行逐行摘要，不能还要求整个库 SHA 不变，也不能通过快照回滚恢复旧 SHA。

## 2. 必要的文件管理写入

仅原 D22 固定工作区及受保护控制目录：本次 `desktop-connection.json` token/expiry 更新；原 d4 registry 中该固定工作区的 last_used/role/selected_id、原 operation pending/completed 回执；start/run locks、`d4-run.json`、`d4-runs/<原管理运行ID>/` 日志/stop/receipt；WebView 用户数据与窗口位置记录。

共享 registry 只是兼容性登记，不作为 D22 信任依据；可信 layout 必须验证固定 ID/原数据目录身份，不采信 Low 可改的任意路径或角色。只更新本次工作区和操作，不覆盖其他工作区。DEV_LOCAL 的固定配置和数据库不改。新 supervisor run_id 是生命周期 ID，不是新 Worker Run/Operation/Usage；报告必须区分。

错误诊断不得包含 bearer、nonce、密码、SID 明文、DPAPI cleartext。停止失败只能处理有 PID/创建时间/参数/运行 ID 归属证明的进程，不杀未知服务。

## 3. Worker 启动写入结论：本次恢复不需要

实际 `d4_workspaces.internal_child` 调用 `worker_child(initialize=False,idle=True)`，但 D18/D22 标记会进入 `Worker(...before_poll=refresh_owner_registry).serve()`，**idle=True 不足以保证不领取/恢复/执行旧队列**。此外 D18 composition 默认调用 `CollectionControlService(bind=True)`，可有配置绑定写入。

因此仅批准原管理器的 **Owner 启动 API-only profile**：原 Worker 数据与服务查询继续复用，不派发轮询子进程，不启动另一 Worker，不切换队列权威。页面显示执行暂停，不伪装 Worker 正在执行。查询控制服务只复用已有 `bind=False` 构造能力；缺已有字段就 BLOCKED，不补种。

本次批准清单中 Worker 数据库写入为 **0**：不 `tick/claim/recover/trigger`，不新增 Run、Usage、Operation、事件、lease/heartbeat 或检查点，不触动 RESERVED/UNKNOWN。原 Worker 后续恢复轮询与真实请求/业务入库均需要独立范围，不能藏在“必要运行管理”中。

## 4. Owner、本地接口及业务边界

启动恢复默认只准查询原 Owner `status/materials/receipt` 等已列明的只读操作。它们使用 POST 传输，不能简单把所有 POST 都认定写入，也不能全放开 `/v1/owner/control`。复用原 DTO/HMAC/回执查询，对未列明动作默认拒绝。

以下均不属于正常启动批准：Owner enroll/reauth/activate_policy、来源 review/授权、封存/执行、Publication publish/reconcile、CSV 接收、ACRA 请求、预算预留/释放/退款、Worker 队列控制、CRM/研发/导出等业务写入。前端按钮和原生 IPC 也保持相同拒绝范围，避免仅靠后端失败阻止本机文件副作用。

本人原生验收可以先观察原 CredUI 窗口并取消，不输入凭据给 Codex。**当前尚未登记 Owner，若要求完成真实登记/续验，必须另行明确本人操作的授权范围**；不能把重绑或启动批准等同于身份登记。无需第二名管理员。

## 5. 实施验收和失败规则

- 在合成原结构库追踪实际 SQL，确认只出现本清单登录事务；Worker/业务库拒绝写入，未知表/DDL/新绑定直接失败。
- 原库实施后保留首次启动失败、重试和每次新会话证据；对账登录管理新增与原行连续性，其他七库/账本/授权与原摘要一致。
- 健康检查必须归属于原管理器验证的 API 子进程，不能仅看端口或 HTTP 200。
- 中断后沿原生命周期/重绑操作回执查询，不换 Worker Run/Usage 重发。
- 本轮上述动态验证均 **NOT RUN**；只读源码与原库检查不能冒充未来 SQL/GUI 验收。
