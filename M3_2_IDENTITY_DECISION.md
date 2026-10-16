# M3.2｜员工登录实施决策与接入门禁

日期：2026-10-16。遵守 Architecture Baseline v1.0、ADR-0001～0006；不修改 ADR。

## 1. 已确定的首版方案

依据公司负责人在本任务中的明确选择，首版采用：**企业微信自建应用统一扫码登录＋现有 M3 员工 UUID、RBAC、会话和审计＋可扩展 IdentityAdapter**。

公司初期约 5–10 人，首批员工已在现有企业微信组织内。无需另建员工密码体系或部署独立身份服务器。标准 OIDC Authorization Code＋PKCE 保留为扩展，**不用于假定企业微信具备 OIDC、ID Token、JWKS、nonce 或 PKCE 能力**。

这是身份实现选型确认；不等于生产应用配置、真实登录验收、生产启用或新增联网授权。

## 2. 实际实现

- `management/wecom.py`：`WecomSettings`、`WecomGateway` 协议、`WecomFlow` 和唯一允许装配的 `OfflineWecomGateway`。
- 配置只含 CorpID、AgentID 和精确 HTTPS callback；无 Secret 字段，无凭据文件、真实 token 获取或真实企业微信 HTTP 调用。
- 内部身份键为 `issuer=https://work.weixin.qq.com/corp/{CorpID}`、`subject=UserID`。issuer 是内部命名空间，**不是 OIDC issuer 声明**。复用原员工 UUID，不按姓名、昵称、地图地点或邮箱合并。
- 只允许已由管理员开通且 enabled 的员工建立原有一小时、服务端仅存摘要的会话。组织成员、外部联系人、扫码成功都不能自动创建软件账号或提升角色。
- 回调 state 随机、五分钟、单次；独立 HttpOnly/SameSite 浏览器绑定 cookie 防止仅持有 state 的其他浏览器完成登录。code 摘要以公司＋应用为范围持久化防重，兑换前消耗，不确定结果不重试。原始 code、cookie、会话 token 不入库。
- 每次受保护 API 使用都检查当前员工启用状态、当前 RBAC，以及注入的模拟成员查询结果。成员未知、读取错误、非已激活或 UserID 不一致均拒绝，并撤销该员工全部会话；恢复成员状态不能复活已撤销 token。
- 员工停用、角色/国家权限变更、主动登出、管理员撤销继续调用 M3.1 原能力。
- 新增 `/v1/auth/wecom/start`、`GET/POST /v1/auth/wecom/callback`，仅隔离 development/loopback 可用。不能同时装配企业微信与另一个登录入口来形成旁路。
- `management/oidc.py` 继续提供独立的 PKCE/state/nonce/issuer/audience 验证协调及 inert gateway。没有自行实现 JWT 签名算法，没有引入身份服务器。

**当前没有 live WeComGateway。非精确 Offline gateway 被拒绝，production 下所有受保护业务及登录仍返回 503 `production_identity_unconfigured`。** HTTPS callback 参数只用于配置/协议演练，`.invalid` 域名不是已部署回调。

## 3. 官方文档核查与证据等级

以下为相关官方核查入口。本轮通过独立文档检索工具尝试读取 98152、98176、90196、91039、90664；正文均未能提取，返回不可打开。91025 仅列作历史入口，未追加访问。限定官方域名的检索未返回可引用正文。未通过 shell 绕过 `CODEX_SANDBOX_NETWORK_DISABLED=1`，未调用企业身份接口。

| 官方入口 | 待核实内容 | 本轮结论 |
|---|---|---|
| [企业微信 Web 登录](https://developer.work.weixin.qq.com/document/path/98152) | 当前扫码入口、CorpApp 参数及回调协议 | unknown，待管理员浏览器核对 |
| [原扫码登录说明](https://developer.work.weixin.qq.com/document/path/91025) | 历史 qrConnect 与当前方式的关系 | 候选方案，不标记已核实 |
| [获取用户登录身份](https://developer.work.weixin.qq.com/document/path/98176) | `/cgi-bin/auth/getuserinfo`、`userid`、code 期限/一次性规则 | 离线候选解析协议，真实字段待核实 |
| [读取成员](https://developer.work.weixin.qq.com/document/path/90196) | 可见范围、读取权限、status、成员删除及敏感字段 | 未完成官方独立核查 |
| [获取应用凭证](https://developer.work.weixin.qq.com/document/path/91039) | Secret、access_token 生命周期与缓存 | 仅列出未来 gateway 职责，未实现真实获取 |
| [企业内部开发](https://developer.work.weixin.qq.com/document/path/90664) | 可信域名/IP、应用权限与管理设置 | 以公司管理后台实际配置另行核验 |

检索曾出现第三方转载和旧版 `/user/getuserinfo`、`UserId` 示例；**未将其当作当前官方协议证据，也未做大小写猜测兼容**。当前 inert 演练使用固定 `qrConnect` 参数和小写 `userid` 候选结构，无法据此宣称官方当前协议已验收。协议不一致必须拒绝，而非按名称或 OpenID 回退。

状态：**身份选型 confirmed；隔离协调逻辑 tested；官方当前协议/企业配置/费用 unknown；生产接入 blocked。**

备用浏览器文档读取工具在本机启动阶段也失败，未取得网页内容。不能把工具故障解释为企业微信服务不可用或公司应用配置错误；这些均未通过真实身份请求验证。

## 4. 正式接入前公司需确定/提供的参数

1. 公司可信 CorpID、自建应用 AgentID；应用管理员、可见范围及首批允许开通的软件员工 UserID 清单。不要在聊天、文档或 Git 中提交 Secret。
2. 公司控制的 HTTPS 域名、精确回调 URL、证书与反向代理可信边界、服务端固定出站 IP（如果应用政策要求）；物理服务器位置、OS、服务商仍 Undecided。
3. 企业微信管理后台扫码/网页授权设置、域名所有权验证方式、可信域名/IP、应用成员读取权限、应用可见范围。最小读取身份和状态，不主动索取手机、个人邮箱、头像、个人二维码等。
4. 服务端 Secret 保管设施、访问权限、轮换负责人、token 缓存与失败关闭策略。客户端不得持有 Secret、企业 access_token；URL/query、网关访问日志、错误和监控必须屏蔽 code/token/secret。
5. 实际成员校验频率和撤销时效：当前 mock 是每次 API 即时检查。正式需根据接口权限、额度确定有界新鲜度、失败关闭和经验证事件通知策略，不能承诺未实现的实时推送。成员状态未知时不允许使用过期的 allow 缓存。
6. 首个管理员的线下受控开通方式、离职流程、部门/资源权限配置及审计保留策略。企业微信管理员身份不自动变成本软件管理员；不自动同步或覆盖部门权限。
7. 公司后台实际显示的企业认证、接口许可/额度、登录能力条件和可能收费。**本轮没有可靠官方费用证据，不能承诺免费**；无新增付费资源或真实身份请求。
8. 系统浏览器到服务端 HTTPS callback，再到未来客户端的一次性安全会话交接方案。当前 loopback 演练返回 JSON bearer；不得直接把该开发机制当作正式桌面 token 回跳方案。

## 5. 正式验收清单

在以上参数及网络范围获批后，接入固定官方 gateway，进行真实员工扫码；确认 CorpID/UserID、有效成员、应用可见范围、管理员预开通、角色越权拒绝、员工停用、成员失效、会话撤销、重放及审计。还需验证 TLS、Secure cookie、HTTPS 回调、系统浏览器绑定、日志脱敏及异常时失败关闭。

通过前保留 production deny。无需重批六项 ADR，但真实身份配置、部署和有界联网仍需独立批准。
