# M3.3｜受控身份接入实施报告

日期：2026-10-16。阶段结论：官方协议与 Gateway 代码已补齐，隔离验收通过；正式扫码、公开 HTTPS 装配及生产访问未启用。

## 1. 实际代码

| 文件 | 改动 |
|---|---|
| `management/wecom_gateway.py`（新增） | ServerWecomGateway、固定官方 requests Transport、Mock Transport、服务端 Secret 引用、应用 token 缓存、白名单回执 |
| `management/wecom.py` | 新版 CorpApp URL；官方 UserID 规则；接纳 Server Gateway＋精确 Mock Transport；继续阻断 live Transport 装配 |
| `management/service.py` | 复用原会话的大小写等价 UserID 解析、保留 UUID、重复映射拒绝、员工新增别名保护、安全身份调用审计 |
| `api/app.py` | 仅增加受信 Mock Gateway 组合检查；生产默认拒绝未改变 |
| `api/wecom_routes.py` | HTTPS 请求精确匹配已配置 callback，Secure cookie 清除；旧 GET/POST 路径不变 |
| `scripts/m3_2_local_trial.py` | 兼容增加官方形状 Mock HTTP 分支，原默认行为及旧证据不改写 |
| `scripts/m3_3_local_trial.py`（新增） | 复用现有独立 API＋Worker 联调，强制新 Gateway＋Mock，不读取真实凭据 |
| `scripts/m3_3_wecom_preflight.py`（新增） | 只读离线配置/文档/环境检查，不读取 Secret 值，不联网 |
| `tests/test_m3_3_wecom_gateway.py`、`test_m3_3_wecom_transport.py`（新增） | 协议、成员、映射、缓存、审计、HTTP 失败、并发、回调和泄露防护 |
| `docs/identity/wecom-protocol-2026-10-16.json`（新增） | 八份官方文档的可追溯事实摘要 |
| `docs/api/lead-http.v1.m3_3.openapi.json`（新增） | 当前接口 Schema；不覆盖旧验收版本 |

代码目录均位于 `src/verdantrock_leads/`。复用 M3.1 EmployeeWrite、VerifiedIdentity、RBAC、登录会话、停用/撤销和审计；未另建账户、密码、角色或会话系统。复用已存在的安全网络异常分类，没有重写分类引擎、ACRA、Worker 或 Provider。

## 2. Gateway 的完成程度

`ServerWecomGateway` 已实现真实官方协议逻辑：gettoken → auth/getuserinfo → user/get。`RequestsWecomTransport` 的实际 requests 发送代码已实现，固定三个官方 HTTPS 端点，不接受客户端 URL、模块或 Header；超时、TLS、禁止重试/重定向、32 KiB 响应体上限及错误解析均可测试。

**真实传输代码存在，未实际发送，也未接入生产 API。** 当前 WecomFlow / create_app 只接纳 OfflineWecomGateway，或 ServerWecomGateway＋精确 OfflineWecomTransport。live 传输注入开发身份会拒绝，production 始终 `production_identity_unconfigured`。单独构造底层 Transport 不表示取得联网授权；不得从 Python 私有组件另行发出未授权请求。

没有新增“开启 live”HTTP 开关，没有签发正式执行授权。正式受控 HTTPS 验收组合仍需在公司参数、网络范围及联调批准后装配，不能仅填环境变量就宣称 production ready。

## 3. Secret 与缓存

默认 `EnvironmentWecomSecret` 只引用服务端进程的 `VERDANTROCK_WECOM_APP_SECRET`，惰性读取，不加载项目根 `.env`，构造时不读取值。未来可由同一 callable seam 接入公司批准的受保护 Secret 存储。

不持久化 Secret 或应用 token；SecretStr/WireResult repr 脱敏；token 按固定公司应用实例缓存并采用返回有效期，错误时清除而不自动重兑 code。内存字符串不等于加密/可清零存储，进程环境也不代替 OS ACL 或密钥设施，详见部署指南。

## 4. 身份与审计

公司绑定来自受信配置与官方 token 颁发链，而不是不存在的响应 CorpID 字段。成员 UserID 统一比较小写，但仍解析回唯一原有 subject/UUID；重复映射拒绝并撤销现有会话，管理员新增也不能制造大小写别名。

每次受保护业务访问重新核对员工/RBAC和成员状态，无成员 allow 缓存。状态未知或接口错误失败关闭。软件员工需事先开通，企业微信组织成员或管理员不会自动得到软件角色。

身份 HTTP 回执进入原管理审计：随机 request_id、操作枚举、状态、字节、耗时、numeric API code、固定错误类别及 synthetic。**它是身份安全审计，不是第二个财务预算或可消费授权账本。** M2 UsageLedger 和原 ACRA 账本权威不变。

## 5. 实际运行及测试

专项最终结果、独立 localhost API/Worker 证据、完整回归和三库核对见 [安全验收](M3_3_SECURITY_ACCEPTANCE.md)。Mock 身份 HTTP 和模拟 ACRA 一律标识 synthetic，不表示真实 SSO。

离线命令：

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
.\.venv\Scripts\python.exe scripts/m3_3_wecom_preflight.py
.\.venv\Scripts\python.exe scripts/m3_3_local_trial.py
```

后一条只创建新 `data/test_tmp/m3_3_*` 并启动 localhost/隔离 Worker，不是扫码联调 Execute，不使用任何历史额度。

本轮预检实际发现三个非敏感应用参数缺失、Secret 引用未配置、shell network prohibited；结果明确 `live_execution_ready=false`。公开文档浏览可用与企业 API 执行权限是不同通道，没有修改沙箱网络变量或更换网络出口。

## 6. 保留与边界

保留 lead-collection.v1 / lead-worker.v1 / lead-http.v1；当前仍 68 paths / 77 operations，不新增业务 HTTP 路径。无新增依赖、管理库迁移、正式数据库初始化、来源授权、Worker 启用、企业资料变更或 ADR 修订。

完成本轮后停止；真实 IdP、HTTPS 服务、正式环境权限和完整员工安全验收仍需批准，未开始 M4 或桌面开发。
