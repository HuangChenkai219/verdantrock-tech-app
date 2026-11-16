# M3.3｜企业微信官方协议核实

核查日期：2026-10-16，Asia/Singapore。身份选型维持企业微信自建应用；Architecture Baseline v1.0 和六项 ADR 不变。

## 1. 证据来源与状态

普通网页提取工具仍无法打开官方正文。本轮通过独立浏览器成功读取 **8 份公开官方文档**，核对页面标题、URL、更新日期及渲染文本指纹；没有访问公司管理后台、调用身份接口或使用第三方转载作为实施依据。

结构化摘要：[官方协议证据](../../identity/wecom-protocol-2026-10-16.json)。其中保存 URL、日期、SHA256 与事实摘要，不保存全文、示例 Secret、员工资料或公司凭据。指纹仅用于记录本轮观察，不是官方签名或未来不变保证。

M3.2 当时无法读取文档是历史事实，原报告保留。本轮结论在此补充，不改写历史验收。

## 2. 当前系统浏览器协议：confirmed

官方 [Web 登录组件](https://developer.work.weixin.qq.com/document/path/98152)，页面更新 2026-01-14：当前支持系统浏览器打开登录链接。首版选择链接方式，不嵌入 SDK、不开发桌面界面。

```text
https://login.work.weixin.qq.com/wwlogin/sso/login
    ?login_type=CorpApp
    &appid=<CorpID>
    &agentid=<AgentID>
    &redirect_uri=<URL-encoded HTTPS callback>
    &state=<one-time random state>
```

CorpApp 对应自建/代开发应用；本项目只实现已选定的公司自建应用场景，不切换服务商/SuiteID 登录。成功回调使用 `code` 和 `state`。迁移旧 `open.work.weixin.qq.com/wwopen/sso/qrConnect` 候选入口，保留原 API 路径和会话协议。

项目强制 state 和 HTTPS，是自己的安全要求；不能据此宣称官方协议是 OIDC，或附加未经证实的 PKCE、ID Token、JWKS 参数。OIDC 适配继续独立保留。

## 3. 身份兑换与公司绑定：confirmed

官方 [获取用户登录身份](https://developer.work.weixin.qq.com/document/path/98176)，更新 2026-04-29：服务端使用 HTTPS GET `/cgi-bin/auth/getuserinfo`，参数为 `access_token`、`code`。code 最大 512 bytes，仅能使用一次，未使用五分钟过期。

公司成员响应使用小写键 `userid`；非成员可能返回 OpenID/外部联系人标识，不能据此开通员工。可能出现的其他票据不属于本系统身份必要字段，全部不持久化。

**该响应不回显 CorpID，且取得 userid 本身不能证明应用可见范围。** CorpID 来自受信任服务端配置，通过该 CorpID＋对应应用 Secret 在固定官方 HTTPS 端点取得应用 token，再以此 token 兑换 UserID，形成公司绑定链。不能接受客户端自报 CorpID/token，也不能在报告里伪造服务器返回了 CorpID。

## 4. 成员读取与稳定身份：confirmed

[读取成员](https://developer.work.weixin.qq.com/document/path/90196)，更新 2025-03-06：`GET /cgi-bin/user/get` 需要应用对目标成员具有查看权限，受应用可见范围限制。必须在兑换后再读成员并核对同一 UserID。

状态定义：1 已激活；2 已禁用；4 未激活；5 退出企业。当前策略只接受 1；缺失、未知、接口失败、成员不一致均失败关闭并撤销已有会话。企业微信成员有效仍不代表软件账号已开通，软件角色继续由后台维护。

[创建成员的标识规则](https://developer.work.weixin.qq.com/document/path/90195)，更新 2025-07-25：UserID 为 1–64 bytes，由 ASCII 字母、数字及 `_ - @ .` 构成，首字符为字母或数字，唯一性忽略大小写。**本系统不调用创建成员接口**，只据此验证身份标识。

映射按 CorpID 命名空间＋不区分大小写的 UserID 解析，沿用既存员工 UUID，不重写原 subject、不按姓名合并。仅大小写不同的本地重复映射会拒绝登录，需管理员处理；新增员工 API 阻止这种别名重复。部门、生产/销售资格和审批权限不会由企业微信名称、部门或管理员头衔自动覆盖。

## 5. 服务端凭证与刷新：confirmed

[获取应用 access_token](https://developer.work.weixin.qq.com/document/path/91039)，更新 2024-03-26：服务端 `GET /cgi-bin/gettoken` 使用 `corpid`、`corpsecret`；token 按应用区分、只留后台、应缓存。有效期读取 `expires_in`，通常为 7200 秒，但可能提前失效。

实现只在内存保存脱敏对象，在到期前保守刷新；Secret 轮换可清除本地缓存。遇到 API 错误清空缓存并拒绝本次登录，**不自动重兑同一 code**；下一次独立登录可重新取 token。清理本地缓存不等于撤销企业微信官方 token，不能承诺 Secret 更换的即时服务端效果已实测。

Secret/token/code 在官方协议中作为 query 参数传递，因此必须屏蔽 URL、代理访问日志和 HTTP 调试；项目不改为未经官方支持的 Header 认证。

## 6. 应用设置、回调与可信 IP：部分 confirmed

[开始开发](https://developer.work.weixin.qq.com/document/path/98151)，更新 2023-03-30：自建应用需具有企业微信授权登录能力，在应用内设置授权回调域。域名/端口须精确匹配，不接受泛域名，管理端域字段不填 scheme/path。

[开发前必读](https://developer.work.weixin.qq.com/document/path/90664)，更新 2023-10-19：接口使用 HTTPS/UTF-8 JSON；文档所述时间之后的新自建应用需要在管理端配置可信出站 IP。现有公司的应用创建日期、开关、可见范围、可信域/IP、验证文件及其他实际限制 **unknown**，须由公司管理员核实。

项目使用精确 HTTPS callback 配置，隔离 HTTPS 请求若与配置不符则拒绝。测试中的 `https://testserver` 是进程内协议模拟，不是已签发 TLS 证书的真实回调。

## 7. 额度与费用

[访问频率限制](https://developer.work.weixin.qq.com/document/path/90312)，更新 2023-08-28：公开默认限额包括企业单接口每分钟 10,000 次、每小时 150,000 次，IP 单接口每分钟 20,000 次、每小时 600,000 次；文档说明可能调整。合法 code 的 `auth/getuserinfo` 不受其所述基础限额约束。

这些是公开默认规则，**不是本公司实际 entitlement、建议调用频率或免费证明**。当前账号认证条件、实际 API 权限/额度、认证费及可能增值收费仍需后台证据。本轮没有企业账单、身份调用或付费开通，不承诺费用为零。

## 8. 最终协议结论

- 当前扫码链接、兑换、成员状态、UserID、token 和回调域基本协议已有官方证据，足以编写并隔离测试 Gateway。
- 公司配置、真实 Secret 权属、回调可达性/TLS、实际额度/费用和真实员工身份尚未验证。
- 官方协议已核实不等于生产准入已批准；本轮真实身份 API 请求 **0**，生产登录仍关闭。
