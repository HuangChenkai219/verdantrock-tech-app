# M3.3｜安全与隔离验收

日期：2026-10-16。结论范围：官方协议核实、Gateway 代码与隔离身份安全，不是正式 SSO 验收。

## 1. 实际能力与门禁

- 新版系统浏览器 CorpApp URL 已按官方证据实现；不是旧 QR 示例或 OIDC/PKCE 猜测。
- 固定官方 HTTPS token/identity/member 调用链已编码；应用配置指纹不一致拒绝，不接受客户端任意 URL/token/CorpID。
- 软件员工必须预开通，UUID 不因大小写规范化被替换；本地重复映射拒绝，不按名称、昵称或邮箱合并。软件角色、部门/国家权限及审批仍由后台控制。
- state/浏览器 cookie/code 摘要防重；五分钟及进程重启后失败关闭；不确定兑换不自动发送第二次。
- 成员非活跃/离职/未知、读取失败或本地停用时拒绝，原会话撤销与角色变更失效继续有效。
- HTTPS 回调与配置精确匹配；HTTPS 模拟请求的 cookie 为 Secure/HttpOnly。HTTP loopback 路径仅隔离演练，不能用于真实 SSO。
- Requests Session 访问串行化，token 刷新有锁，避免多员工线程共享可变 session 状态。
- 固定超时 `(connect=5s, read=10s)`；响应循环另检查 15s 处理期限，阻塞读仍受 read timeout 约束，不宣称严格 15s 总墙钟上限。
- 响应解析上限 32 KiB，禁止压缩/重定向/自动重试，拒绝非 JSON、重复键、NaN、非对象或 schema 异常。字节指标为响应体，不包含 TLS/headers，也不是网络接口总流量硬限额。
- token 按应用缓存，按服务端有效期提前失效；任何 API 错误清除缓存，新的独立登录才可再取 token。无身份/成员结果 stale-allow 缓存。

## 2. 凭据和日志

没有配置或读取真实企业微信 Secret；企业微信网关与预检不加载根 `.env`，该文件未修改。Secret/source/token 不入数据库或诊断文件，WireResult 和 SecretStr 表示脱敏。requests/urllib3 敏感调用日志在当前线程被拦截；HTTP debug 和 TLS key log 配置阻断真实传输；异常仅记录固定类别、numeric API code 和 HTTP 状态，不记录 errmsg/URL/headers/body/cookie。

原管理审计保存 safe identity_http 回执和登录/业务动作。非法审计枚举拒绝持久化；不以调试日志替代审计。代理/服务器/APM 的采集策略尚需实际部署检查，不能只因代码不打印就宣称整个运行环境绝无泄露。

`user/get` 没有本项目使用的服务器字段投影参数：接收有界响应后只提取 userid/status，其余字段在内存丢弃。没有额外请求敏感信息接口；不能把客户端丢弃字段描述成官方服务端未返回。

## 3. 已执行验证

### 专项

最终专项 **44 passed**，包括 31 个本轮用例及 13 个原 M3.2 企业微信用例；证据 `data/diagnostics/m3_3_final_targets.xml`。实际覆盖：

- 新 URL/参数、token 缓存和过期、公司配置绑定、API 错误清缓存且不重兑。
- 合法成员、外部联系人、未开通员工、非法 UserID、读取失败、成员退出及未知状态。
- 原 UUID/大小写映射、重复身份拒绝及管理员不能创建别名。
- 原会话、角色/账户失效、撤销、重放、生产 Gateway 未配置时拒绝。
- 精确 HTTPS callback、Secure cookie 和一次性状态。
- TLS参数、无重试/重定向、响应限制、错误分类、原始 URL 日志阻断、线程串行化、Secret/回执脱敏。

测试中真实 requests 发送方法被内存 Fake 替代；HTTPS TestClient 只模拟 scheme/cookie，不是证书或外网 TLS 握手。Mock marker 不等于真实企业身份。

### 独立进程集成

`scripts/m3_3_local_trial.py` 实际运行 Uvicorn localhost 和独立 Worker，复用原配置审批/发布/ACRA/Review 业务链。身份使用 ServerWecomGateway＋Mock HTTP，企业采集使用原 Mock ACRA。首轮与最终代码重跑证据均保留在 `data/diagnostics/m3_3_e2e_*.json`。

最终含角色/国家越权及登出验证的证据：`data/diagnostics/m3_3_e2e_m3_3_trial_99c94ece-ff57-4ba6-8532-62c0aec7f3c8.json`。29 项实际 loopback HTTP 操作；28 次身份 Mock 调用（token 1、identity 2、member 25）；原 ACRA Mock 请求 5。运行 completed，合成候选查询 1、合规标识的 Review 导出 1；三库相同，外部身份/企业请求 0。身份安全回执不与 M2 预算消费相加。

### 完整回归

第一轮完整回归 811 passed。随后停机路径复核发现回执在响应不存在时掩盖 SystemExit，新增红灯测试复现并修复；该中断回归单独通过（`data/diagnostics/m3_3_interrupt_green.xml`）。最终代码重新完整回归：**812 passed，0 failed/errors/skipped，耗时 578.23 秒（9 分 38 秒）**。证据 `data/diagnostics/m3_3_final_full.xml` 含 812 个不同用例；原 780 个加本轮 32 个，不把多次运行或专项数量相加当作全量覆盖。

```powershell
.\.venv\Scripts\python.exe scripts/m3_offline_tests.py -q --basetemp=data/test_tmp/m3_3_final_full --junitxml=data/diagnostics/m3_3_final_full.xml
```

compileall 已完成、退出 0；新 Schema 仍 68 paths / 77 operations，实际 JSON 与 M3.2 完全相同，旧 Schema 未覆盖。

开发中用红灯测试分别复现旧扫码 URL、混合大小写旧账号访问失败、审计枚举缺口、并发 session、HTTPS 绑定和对象 repr 泄露合成 token；修复后专项通过。红灯/中间 XML 保留，所有涉及值均为合成标记。

## 4. 历史完整性

基线 `data/diagnostics/m3_3_before.json` 记录 610 个既存文件及正式三库完整快照。最终核对已写入 `data/diagnostics/m3_3_integrity.json`。

必须保留且本轮没有业务写入：正式企业 5、OSM 27、Google IDs 38、ACRA 候选 7、复核事项 **46**、字段证据 33、既有核实计划、历史人工判断和全部授权/预算/Scope/claimed。46 是当前实际库口径，非更早任务的 42。

主库 0007、OSM osm0001、ACRA acra_batch0002；管理测试库仍 management0001，无迁移。没有恢复旧数据库来取得额度。

最终三库 SHA256、迁移版本、全部表计数与任务开始时完全相同；integrity_check 均 ok，foreign_key_errors 均 0。610 个既存文件中 605 个完全相同、5 个是本轮预期代码/演练脚本修改；未预期差异和缺失均 0。旧架构/六项 ADR、许可配置、历史报告、授权/预算/Scope/claimed、人工判断和观察记录保持原样。

## 5. 正式验收未完成项

真实公司后台、Secret、成员身份、实际 API 权限/费用、有效 HTTPS 证书和回调可达性、可信出站 IP、实际扫码/角色/离职/撤销，以及正式受控登录装配尚未验收。当前 API 拒绝装配真实传输，production 503 不变。

企业微信客户端“退出登录”不等同于成员“退出企业”；本轮实现的是本软件登出、软件停用/撤销和成员状态失效，没有假设标准 OIDC 单点注销协议。

本轮真实身份/企业 API 请求 **0**，真实扫码 **0**，正式授权签发 **0**。发生的外部访问仅为获准的公开文档研究，不能计为身份联网验收。

## 6. 阶段结论

**M3.3 本轮代码、协议核实和隔离验收通过。** 官方协议已取得可靠证据，真实 Gateway 的协议与传输代码已实现并通过隔离验证；正式启用未获准且未发生。真实 SSO 仍未通过业务验收，具体公司操作及最小有界申请见配置指南和 LIVE_LOGIN_READINESS。完成后停止，不启动 M4、采集或桌面开发。
