# M3.3.1｜公司企业微信配置核验表

日期：2026-10-16。未进入公司控制台。本表不是授权记录；所有公司项目当前均 **unknown**。仅凭公开文档、格式检查、截图存在或环境变量存在，不能填为 confirmed。

## 1. 公司管理员逐项核实

| 项目 | 状态 | 应核实的实际内容 | 提供的非敏感证据 |
|---|---|---|---|
| CorpID 与 AgentID | unknown | 唯一公司组织、自建应用 ID、对应 Secret 的归属；不得从应用名称推断 | 后台核对记录及操作者/时间，Secret 必须遮盖 |
| 应用状态与可见范围 | unknown | 应用启用；仅本次研究员及必要管理员可见；参加人确在范围内 | 应用状态和范围审核记录 |
| 企业微信授权登录 | unknown | 当前自建应用具备网页/扫码登录能力；使用官方 CorpApp 流程 | 登录配置页审核记录 |
| 授权回调域/可信域 | unknown | 公司控制域名，精确域名与端口；按控制台完成所需验证 | 域名所有权、控制台配置及验证结果 |
| HTTPS callback | unknown | `https://<公司批准域名>/v1/auth/wecom/callback`；有效证书、完整链、主机名、有效期、可达性 | 证书公开元数据及公司批准的验证结果；不提供私钥 |
| 成员读取权限 | unknown | 该应用 Secret 可查询目标 UserID；有效激活成员，失败时拒绝 | 权限/可见范围依据；实际 API 验证另行授权 |
| 可信出站 IP | unknown | 验收服务的真实固定出站 IP 已获公司批准并按后台要求配置 | 网络管理员/企业微信设置记录 |
| 实际额度、企业认证、费用 | unknown | 账号当前权限、额度、认证/开通条件及可能费用；不能由公开默认频率推定免费 | 管理员确认及适用后台说明 |
| Secret 保管 | unknown | 仅服务端受保护注入；专用运行账户、可读者、轮换、备份/调试/日志策略 | 机制及责任人说明；绝不提交 Secret 原文或片段 |
| 单个预开通员工 | unknown | 可信 CorpID + 成员 UserID → 既有员工 UUID；普通 researcher，无自动开户/管理员提升 | 操作者、原 UUID、权限范围和开通依据，放受控内部记录 |
| 独立身份验收环境 | unknown | 进程、数据路径、服务账户、只开放必要路径；正式三库不可写 | 运行环境审批、ACL 和备份/恢复方案 |
| 日志链路 | unknown | TLS 终止、反向代理、WAF、APM、应用、系统崩溃报告全部避免敏感 URL/参数/header/body | 配置审查和脱敏验证记录 |

企业微信只提供身份依据。加入企业微信、应用可见或扫码成功均不自动授予软件权限。软件部门/角色、国家权限、采集审批和导出授权继续由原后台控制。

## 2. 已确认的官方协议依据

复用 `docs/identity/wecom-protocol-2026-10-16.json` 中的八份 M3.3 官方文档证据，本轮没有再次访问页面，也没有据此宣称公司后台已配置。

- [网页授权登录设置](https://developer.work.weixin.qq.com/document/path/98151)：公司自建应用授权回调域配置，域名和端口按实际后台核对。
- [网页扫码登录](https://developer.work.weixin.qq.com/document/path/98152)：`login_type=CorpApp`、`appid=CorpID`、`agentid=AgentID`、编码后的 redirect_uri 和随机 state；本项目不假定 OIDC/PKCE。
- [授权码取得身份](https://developer.work.weixin.qq.com/document/path/98176)：一次性 code 换取 `userid`，不能接受非成员 `openid`；响应不回显 CorpID，信任来自服务端公司/应用凭据链。
- [成员读取](https://developer.work.weixin.qq.com/document/path/90196)：有效成员及应用可见范围；只接受明确的活动状态，未知、离职或读取失败均拒绝。
- [应用 token](https://developer.work.weixin.qq.com/document/path/91039)：对应自建应用的服务端 token 缓存，不放客户端；缓存失效不自动重兑 code。
- [开发要求与可信 IP](https://developer.work.weixin.qq.com/document/path/90664)、[公开频率](https://developer.work.weixin.qq.com/document/path/90312)：不是公司当前额度或费用保证。
- [UserID 标识规范](https://developer.work.weixin.qq.com/document/path/90195)：稳定映射按标识而非姓名，大小写按既有实现规范化。不得自动合并不同 UUID。

## 3. 安全提供参数

| 服务端名称 | 本轮检查 |
|---|---|
| `VERDANTROCK_WECOM_CORP_ID` | 缺失；未展示值 |
| `VERDANTROCK_WECOM_AGENT_ID` | 缺失；未展示值 |
| `VERDANTROCK_WECOM_REDIRECT_URI` | 缺失；未展示值 |
| `VERDANTROCK_WECOM_APP_SECRET` | 变量不存在；不读取原文，不自动加载根 `.env` |

不要在 PowerShell 命令行、历史、`setx`、Git、客户端、普通 JSON 或截图中提供 Secret、token、code、cookie、证书私钥。非敏感参数可提交审批记录；敏感值仅由批准的服务端凭据设施注入。现有 Google Key 与本次企业微信配置无关。

## 4. 公司完成后的核验顺序

1. 管理员核对组织、应用、单个成员与软件原 UUID，记录准确时间/操作者。
2. 确认验收域名、证书与运行服务账户，配置回调域及必要验证。
3. 网络管理员确认合法出站 HTTPS 和可信 IP，确定浏览器授权页面/静态资源范围。
4. 审核 Secret 保管、账号实际费用、权限、日志及独立身份库访问控制。
5. 提交新联调申请与固定 Scope Hash；负责人明确批准后才装配真实身份试验。

本表未完成前不能执行真实扫码。不要清除沙箱限制、放宽 TLS、扩大成员范围或删除旧执行标记来通过核验。
