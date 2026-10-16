# M3.1 员工认证与 RBAC 规范

日期：2026-10-16；HTTP 契约保持 `lead-http.v1`。

## 1. 身份决策

正式公司身份提供方：**Undecided**。生产模式任何受保护业务请求继续返回 `503 production_identity_unconfigured`。注入测试身份、fixture Adapter 或客户端自报角色都不能解锁生产模式。

推荐下一步验证标准 **OIDC Authorization Code + PKCE**，使用成熟服务端认证库及受信任 IdP；OAuth 2.0 本身不等同于员工身份认证。当前未安装或宣称实现生产 OIDC 协议，没有自行编写 JWT 签名验证器，也没有通过外部请求核实某厂商能力。

| 待决定项 | 最小决策内容 |
|---|---|
| IdP | 公司已使用的员工目录、账号生命周期、MFA、离职停用、管理员恢复和审计能力 |
| OIDC 运行参数 | 固定 issuer、client、audience、签名算法/JWKS、重定向 URI、state/nonce/PKCE、时钟容差、密钥轮换 |
| 桌面登录 | 系统浏览器、PKCE、受控回调；不把客户端秘密或 Provider 密钥放入桌面包 |
| 会话策略 | 过期、重新认证、管理员敏感操作升级验证、撤销和 IdP 登出行为 |
| 企业微信 | 后续验证企业身份接口或受信身份桥接，不假定其等同标准 OIDC，不通过邮箱/昵称自动合并身份 |

最终选择不涉及固定物理部署位置、操作系统或云服务商。

## 2. 已实现的隔离适配

`IdentityAdapter.consume(code) -> VerifiedIdentity(issuer, subject)` 是受信身份边界。正式实现必须完成协议校验后才返回该对象，不能直接相信客户端 JSON。

本轮只提供 `FixtureIdentityAdapter`：服务器/测试代码预先注册随机一次性凭证（5 分钟有效），不存在 HTTP 凭证签发或自报角色接口。`create_app` 的管理模式仅接纳这个明确的隔离实现；生产 Adapter 尚不能启用。

登录流程：

1. `POST /v1/auth/login {}` 创建最多 5 分钟的随机 challenge；最多 64 个未过期 challenge。
2. `POST /v1/auth/callback {state, code}` 消费一次性 challenge 与服务器注册的 fixture code。
3. 按 issuer + subject 解析已存在、启用的员工，不自动创建/提升员工。
4. 返回 1 小时有效的随机不透明 Bearer；数据库仅保存 SHA-256 摘要。

该流程是**隔离联调替身**，不是已通过 OIDC 认证的真实登录。生产 OIDC 的浏览器授权跳转、PKCE、nonce 和 ID Token 验证仍待选定 IdP 后实现及验收。

每次受保护请求读取当前员工角色和国家范围。停用、角色或国家权限变化撤销全部旧会话；资料/主题变化不提升权限。支持本人登出、本人全部会话撤销、管理员撤销指定员工会话。

## 3. 角色权限

| 操作 | admin | researcher | sales | readonly |
|---|---|---|---|---|
| 合法线索/地点/本人资料 | 是 | 是 | 是 | 是 |
| M1 复核（销售准入除外） | 是 | 是 | 否 | 否 |
| M1 销售准入复核 | 是，仍受 M1 门禁 | 否 | 否 | 否 |
| Worker 计划写入/预算 | 是，仍受 M2 门禁 | 否 | 否 | 否 |
| Worker 状态/历史 | 是 | 是 | 否 | 否 |
| 员工/配置管理及审计 | 是 | 否 | 否 | 否 |
| 执行授权申请 | 是 | 是 | 否 | 否 |
| 审批/拒绝/撤销 | 是，禁止批准自己申请 | 否 | 否 | 否 |
| Review 导出 | 是 | 是 | 否 | 否 |
| Sales 导出 | 是 | 否 | 是，仍受逐企业销售准入 | 否 |

部门、客户分配及更细的数据范围尚未新增；不把现有国家权限当作完整部门隔离。角色集及权限由服务端固定配置，不提供客户端任意权限编辑器。

## 4. 写入控制与审计

写入要求 `Idempotency-Key`；更新/决策/撤销要求带引号的 `If-Match`。创建操作及登录 challenge/callback 不要求虚构的旧版本。登录使用一次性机制，不保存明文 token 以支持响应重放。

员工 ID 是持久化 UUID；issuer + subject 唯一且不可通过更新改写。至少保留一个启用管理员。角色与国家权限修改需要管理员身份，并记录操作人、对象、时间、结果和修订号；失败业务命令也只记录安全错误码。

不接受 X-Role、X-Employee、自报 actor 或第三方核心密钥。Cookie 登录、开发固定 Header、fixture code 都不是生产认证。旧 M3 DevelopmentIdentity 仅保留隔离兼容；一旦注入管理服务，不能用旧身份令牌回退绕过员工停用。

API 保留 localhost、JSON 大小限制、无通配 CORS、无原始请求/错误日志及 no-store 安全头。正式运维仍需另行落实 TLS、反向代理、密钥管理、登录限速和安全审查，不能把隔离登录演示当作生产安全认证完成。
