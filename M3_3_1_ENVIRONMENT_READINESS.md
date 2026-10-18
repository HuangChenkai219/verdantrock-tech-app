# M3.3.1｜企业微信身份验收环境准备

日期：2026-10-16。遵守 Architecture Baseline v1.0、六项 Accepted ADR 及既有 M1/M2/M3 契约。物理部署位置、服务器操作系统和服务商仍为 Undecided。

## 1. 结论

**安全的隔离准备已完成；公司 HTTPS 环境未配置，真实登录入口未开放，当前不能执行扫码。** 可以提交本报告所列的附条件申请，尚不具备批准后立即联网的全部条件。不得将测试证书、Mock 成员或环境变量语法校验认定为公司后台配置已确认。

本轮真实企业微信 API 请求 **0**，浏览器授权页请求 **0**；没有签发正式身份联调授权、企业采集授权或 Standing Authorization。生产业务访问保持拒绝。

## 2. 已有能力与本轮最小改动

| 能力 | 实现及验证范围 |
|---|---|
| 官方 CorpApp 协议、固定三个官方端点 | 复用 M3.3 八份官方证据，不重复联网研究 |
| 原员工 UUID、RBAC、会话、审计、停用 | 复用 ManagementService 和 WecomFlow，保持 IdentityAdapter / VerifiedIdentity 契约；不建立员工密码体系 |
| ServerWecomGateway | 复用令牌缓存、Secret callable、安全网络分类；只增加可选的可信 attempt_guard，旧调用方式兼容 |
| 独立身份验收组合 | 新增 `management/wecom_trial.py`：只接受原 ServerWecomGateway + OfflineWecomTransport；真实 Transport 无法通过该工厂 |
| 请求上限 | 原 UsageLedger 在隔离身份库内持久化预留；每个试验最多五次，不确定预留阻断继续；不是 M2 企业采集预算 |
| 浏览器接入路径 | GET start → Secure/HttpOnly/SameSite cookie → callback → 原软件会话 cookie → me / 越权探针 → logout；响应正文和 URL 不返回软件 bearer |
| 外部扫码跳转 | **未启用**。演练 start 只显示本地说明，不重定向企业微信 |
| 桌面交接 | 保留登录/回调稳定路径；未来客户端的一次性交接票据尚未实施，本轮不开发桌面 |

独立工厂只提供 `/health`、`/v1/auth/wecom/start`、`/v1/auth/wecom/callback`、`/v1/me`、`/v1/identity/admin-probe`、`/v1/auth/logout`。没有业务查询、配置发布、授权、Worker、员工开户或 OpenAPI/文档端点。原 M3 API 仍为 68 路径 / 77 操作，未添加上述独立演练路由。

## 3. 当前公司环境实际状态

只读预检证据：`data/diagnostics/m3_3_1_preflight.json`。

- CorpID、AgentID、redirect URI 三个服务端配置变量当前缺失；没有读取 Secret 原文，Secret 变量当前也未配置。
- 当前 Codex 子进程网络权限为 `prohibited`；没有清理限制变量、修改代理或尝试外网。
- 公司域名、DNS 控制权、受信证书、应用启用/可见范围、成员读取权限、出站 IP、实际费用及额度均为 **unknown**。
- 没有访问公司企业微信控制台，没有添加应用、填写域名或录入凭据。
- 公司 Secret 的正式保管方案、运行账户及 NTFS/POSIX 权限尚待确认；环境变量存在不等于已安全保管。

逐项提交依据见 [配置核验表](M3_3_1_WECOM_CONFIG_CHECKLIST.md)。禁止将 Secret、证书私钥、code、token、cookie 发到聊天或写入配置核验表。

## 4. 实际 HTTPS 演练证据

最终记录：`data/diagnostics/m3_3_1_https_e875c6fe-8070-45a2-8a16-96162fbee982.json`。

- 实际 Uvicorn HTTPS，仅监听 `127.0.0.1`；使用临时本机测试证书。
- 客户端保持证书链与主机名校验，只将该测试证书作为本次客户端信任；没有修改系统信任库。
- TLSv1.3；七次回环 HTTP 状态依次为 **200 / 200 / 200 / 200 / 403 / 200 / 401**。
- 五次身份 wire 调用全部为 Mock，独立试验状态 `completed`。
- 已验证原 UUID、研究员角色、管理员操作拒绝、登出后旧会话拒绝，以及安全审计。
- 本机 HTTPS 客户端不是人的系统浏览器；未发生真实扫码。**没有验证公司公有证书、公司域名、外部可达性、443 部署或真实成员身份。** 演练使用临时本机端口和明确的本机 Host，不可作为公共回调部署配置。

初次演练记录也保留，未覆盖；本报告采用最终代码的上述记录。

最终全量离线回归 **830 项通过**（543.85 秒，0 失败/错误/跳过）。最终历史核对 `data/diagnostics/m3_3_1_final_integrity.json` 确认正式三库与历史授权等证据不变；详情见 [安全验收](M3_3_1_SECURITY_ACCEPTANCE.md)。

## 5. 最小可信公司验收拓扑（尚未部署）

`员工系统浏览器 → 公司批准的 HTTPS 登录域名:443 → 独立身份验收进程 → 固定 qyapi 官方端点`

身份验收进程只使用独立管理数据库及单个预开通研究员，不装配正式 M1/M2 业务服务，不运行 Worker。正式三库不挂载为可写路径。该环境并非生产部署。

优先使用进程直接 TLS，避免未经审查的转发头；若公司选择反向代理，须单独核实代理信任、精确 Host/路径、源站访问控制和日志脱敏，不能直接沿用拒绝全部 forwarded headers 的演练工厂。入口防护由公司运行环境限制参与者访问，匿名健康状态不能成为管理员初始化入口。

TLS 私钥与 Secret 由公司批准的服务账户/凭据设施保管，只在服务端读取；应用 token 只在 Gateway 内存缓存。证书续期、Secret 轮换、备份访问权限与恢复后撤销软件会话分别审查。最终部署位置不在本轮选定。

## 6. 本机可复核步骤

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
.\.venv\Scripts\python.exe scripts/m3_3_1_identity_preflight.py
.\.venv\Scripts\python.exe -c "import runpy; runpy.run_path('scripts/m3_offline_tests.py',run_name='offline_guard'); runpy.run_path('scripts/m3_3_1_https_rehearsal.py',run_name='__main__')"
```

第二条只生成独立的模拟身份库和测试证书，实际使用本机 TLS；需要本机 `openssl`。测试私钥在演练结束时删除，证书未导入系统。外网守卫保持启用。不要为演练提供真实 Secret；不要把这些命令视为真实 Execute。

## 7. 真实装配与授权边界

本轮不提供可执行的真实 Serve/Execute 开关。现有演练工厂**即使填齐环境变量仍拒绝 RequestsWecomTransport**。公司配置和证书证据齐备、负责人批准后，才可受控装配独立真实身份入口，复用本轮试验范围锁定、预留及对账逻辑，并验证 real/synthetic 回执策略；不能简单修改 enabled/synthetic 或在开发模式注入真实网关。

首次申请与停止规则见 [联调计划](M3_3_1_LIVE_TRIAL_PLAN.md)。真实组装、公共 HTTPS 与真实扫码仍待验收，生产访问不会因本轮准备通过自动开放。
