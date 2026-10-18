# M3.3｜公司企业微信与可信验收环境配置指南

日期：2026-10-16。本指南是接入准备，不是部署、Secret 录入或真实扫码授权。尚未修改公司后台。

## 1. 管理员在公司后台核实

1. 在**现有公司组织**选用或新建公司自建应用，不选第三方/服务商模式。记录可信 CorpID、该应用 AgentID、负责管理员；不要以应用名称推断身份。
2. 设定应用可见范围为本次参加联调的员工；确认应用已启用、有网页授权登录能力及目标成员读取权限。不为本系统索取个人手机、个人邮箱、头像或外部联系人权限。
3. 依据官方 [开始开发](https://developer.work.weixin.qq.com/document/path/98151)，进入应用内“企业微信授权登录”，设置授权回调域。实际菜单差异以当前公司控制台为准。
4. 回调使用 `https://<公司批准的登录域名>/v1/auth/wecom/callback`。后台域名字段不填协议或路径，不用泛域名，域名/端口与回调精确一致。推荐 HTTPS 默认 443 并在 URL 中省略端口，避免不一致。
   当前项目配置只接受省略端口或显式 443；不把官方支持端口匹配误写为本项目已经支持任意 HTTPS 端口。
5. 按控制台完成 OAuth 可信域名/网页授权回调域及域名所有权验证。是否需要验证文件、备案/主体一致性、企业认证或特定开通条件，以实际后台及官方提示确认；当前未访问公司后台，不能断言已满足。
6. 按 [官方开发要求](https://developer.work.weixin.qq.com/document/path/90664) 核实可信 IP，把**将来后端的真实固定出站 IP**加入批准名单；不填员工电脑随机 IP、不关闭 TLS、不绕过网络策略。没有选定后端前该参数保持待定。
7. 提供本次员工的稳定成员 UserID，由软件管理员在原员工系统预开通 UUID、角色、国家及资源权限。企业微信成员或企业微信管理员不会自动获得软件管理员权限。
   如公司后来变更或重新分配 UserID，须先停用旧软件账号并审核映射；本次官方证据不能证明账号标识跨删除/重建永不复用。不得按姓名自动迁移或把旧员工权限转给另一人。
8. 在后台核实实际额度、认证状态与可能费用，提供不含 Secret 的截图/文字证据。公开默认 API 频率不替代公司实际权限或费用确认。

## 2. 服务端参数与 Secret

准备以下服务端变量（仅说明名称，不在本轮写入真实值）：

| 名称 | 用途/保管 |
|---|---|
| `VERDANTROCK_WECOM_CORP_ID` | 公司组织 ID，管理员核对 |
| `VERDANTROCK_WECOM_AGENT_ID` | 对应自建应用 ID |
| `VERDANTROCK_WECOM_REDIRECT_URI` | 精确受信任 HTTPS callback |
| `VERDANTROCK_WECOM_APP_SECRET` | 仅后端服务身份可读的应用 Secret |

`EnvironmentWecomSecret` 不加载项目根 `.env`；现有 Google key 配置不参与企业微信认证。也可由服务端提供同一 `SecretStr` callable 接入公司批准的密钥设施，不预选云厂商或产品。

**不要把 Secret 发到聊天、客户端、命令行参数、PowerShell 历史、`setx`、profile、Git 或诊断 JSON。** 由批准的服务托管/凭据设施注入服务进程，限制运行账户、可读者、备份和日志权限。进程环境中的值仍是内存凭据，不等于 OS 持久加密；管理员/调试器可见性和备份保护必须单独审查。

轮换时先走公司审批，安全替换服务端 Secret，清理 Gateway 本地 token 缓存或重启受控进程；再重新验收。不要假设清缓存就撤销了官方 token。成员/角色/软件会话撤销仍使用原后台机制。

## 3. 最小可信运行环境

| 要素 | 最低条件 |
|---|---|
| HTTPS | 公司控制 DNS/域名、有效受信证书、精确回调；从参与员工系统浏览器可访问 |
| 域名验证 | 根据公司控制台完成；若要求外部验证文件，另批受控路径，不能临时暴露管理 API |
| 服务进程 | 公司控制的单个模块化 Python API 验收进程，Gateway 作为组件；不新建身份服务器/微服务 |
| API 连接 | 回调和受保护 API 的可信关联明确；受信反向代理/Host/forwarded headers 白名单，不信任客户端自报角色 |
| 网络 | 批准固定官方 `login.work.weixin.qq.com`、`qyapi.weixin.qq.com` 与公司回调；服务器可信 IP；浏览器静态资源域按安全审查确定 |
| 凭据 | 服务端私有 Secret 注入和每应用 token 缓存；无客户端 Secret/token |
| 初始化 | 单独批准身份验收库及首个管理员的受控开通，记录操作者/依据；不能使用匿名公开 bootstrap |
| 存储 | 独立隔离身份验收库、OS ACL、备份/恢复演练、恢复后会话撤销及权威对账；不覆盖正式三库 |
| 日志 | 禁止 query/body/header/cookie、HTTP debug、TLS key log、APM 局部变量抓取；仅安全回执和原操作审计 |

最终服务器位置、OS、云厂商仍 **Undecided**。受控身份验收环境不是生产部署，不可承接正式业务写入、执行授权或每日采集。即使 TLS/网络可达，也不能自动打开生产访问。

当前 API 组合仍仅接受 loopback/隔离身份，**还需在后续明确授权后装配专用可信 HTTPS 验收入口**；现有代码不能只靠修改 enabled 或 synthetic 把真实传输塞入开发模式。

## 4. Windows PowerShell 离线检查

```powershell
Set-Location 'D:\Thoma\Codex files\verdantrock-tech-app'
.\.venv\Scripts\python.exe scripts/m3_3_wecom_preflight.py
.\.venv\Scripts\python.exe scripts/m3_3_local_trial.py
```

第一条不读取 Secret 值、不联网；第二条只使用固定 Mock 身份和原 Mock ACRA，创建临时库，实际运行 localhost API/独立 Worker，不能代替扫码。Secret 缺失是当前预期，不要为运行模拟脚本填真实值。

当前预检：CorpID、AgentID、redirect URI 缺失；Secret 变量未配置；网络权限 prohibited；`live_execution_ready=false`。不要清理沙箱变量、代理或旧执行标记重试。

## 5. 未来系统浏览器交接

1. 桌面客户端让**系统浏览器先访问公司控制的 HTTPS 登录发起页**，由该浏览器获得 HttpOnly/Secure/SameSite cookie；不能在桌面 HTTP 客户端种 cookie 后假设另一浏览器会共享。
2. 后端生成一次性 state 和绑定，再跳转官方 CorpApp 页面。回调校验精确地址、state、cookie、期限和一次性 code。
3. 后端完成官方 token/成员验证与预开通检查，沿用原 UUID/RBAC/session。
4. 将来桌面端使用短期、单次、绑定客户端实例的交接票据与后端换取软件会话；票据消费/重放及过期由后台控制。不在 URL 放软件 bearer、WeCom Secret 或 app token，不使用姓名做身份关联。
5. 当前开发 callback 的 JSON bearer 仅用于隔离测试；**正式发起页、跨浏览器/客户端交接及真实 TLS 尚未实现/验收**。本轮不开发桌面壳，也不把以上准备描述为已完成客户端功能。

## 6. 批准前需要公司反馈

请在后续审阅中确认：非敏感 CorpID/AgentID、拟用 callback 域名、应用可见范围/成员读取许可、可信出站 IP、首批试验 UserID 与软件角色、服务端 Secret 保管方案、实际费用/认证条件，以及独立身份验收环境和联网范围。Secret 本身仅在受保护服务端配置。

确认后再按 [真实登录准入](M3_3_LIVE_LOGIN_READINESS.md) 申请有界联调。本指南没有 Execute 命令或联网授权。
