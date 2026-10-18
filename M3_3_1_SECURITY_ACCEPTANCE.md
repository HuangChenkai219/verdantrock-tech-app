# M3.3.1｜环境准备与安全验收

日期：2026-10-16。结论：**隔离环境准备通过；公司 HTTPS 和真实企业微信身份验收未通过，等待公司配置及独立批准。**

## 1. 交付和实际改动

| 文件 | 作用 |
|---|---|
| `src/verdantrock_leads/management/wecom_trial.py` | 独立身份演练工厂、单研究员范围、单次浏览器发起、原 UsageLedger 五次预留、异常对账、公司只读预检 |
| `src/verdantrock_leads/management/wecom_gateway.py` | 在原调用点增加可选 `attempt_guard`，发送前预留、之后安全结算；原调用默认行为不变 |
| `scripts/m3_3_1_identity_preflight.py` | 不联网、不读取 Secret 原文的配置和正式三库只读检查 |
| `scripts/m3_3_1_https_rehearsal.py` | 实际本机 TLS + Mock 身份流程，生成独立诊断证据；不启动 Worker |
| `tests/test_m3_3_1_identity_trial.py` | 18 项关键隔离安全测试 |
| 本轮四份 `M3_3_1_*.md` | 环境、公司核验、独立申请和本验收说明 |

没有重写员工系统、Gateway 网络协议或 M1/M2/M3 服务；没有 Keycloak、员工密码、桌面代码、数据库迁移或 ADR 修改。旧 M3.3 未提交修改也保留，本轮未执行 Git commit/push。

## 2. 隔离身份入口控制

- 只允许已有 ServerWecomGateway + **精确的 OfflineWecomTransport 类型**。RequestsWecomTransport 即使配置齐全也被该工厂拒绝，生产 M3 业务访问仍拒绝。
- 按原 UUID/RBAC 开通模拟 researcher，身份按公司 issuer + 规范化 UserID 匹配，不按姓名/昵称/邮箱合并。非指定成员在会话创建之前拒绝。
- 只接受精确 HTTPS Host/callback；拒绝 HTTP、其他 Host 和客户端转发头；POST 要求同源 Origin。未来真实反向代理需要独立的信任评估。
- state 与浏览器 HttpOnly/Secure/SameSite cookie 绑定；一次 start 持久化占用，原 code/state 防重放继续使用；不在 URL/响应 JSON 输出软件 bearer。
- 软件会话仍由原 ManagementService 创建、验证、撤销；研究员探针无法执行管理员操作。
- 没有匿名员工/管理员初始化端点，无企业数据、Worker、预算签发或配置发布路由。演练里的离线 fixture 开通不是公司实际开通。
- no-store、no-referrer、禁止内容嗅探和严格 CSP；演练服务关闭 Uvicorn access log、proxy headers，不保存请求 URI/header/body/cookie。

## 3. 五次请求与审计

复用原 UsageLedger，范围和调用在同一个隔离管理文件中检查/预留；只在隔离库显式创建现有 `provider_usage` 表，未修改 management0001 或正式库版本。没有新增企业采集预算权威。

- 每次 wire 调用前原子预留，最多五次；失败、超限和未决预留不释放额度。
- 并发预留时未结算请求阻断其他发送；重新打开同一库保留次数，重复 Prepare 被拒绝。
- 进程中断或没有可靠 HTTP 状态进入 `needs_reconciliation`；安全回执保留固定类别，不重试。
- 确定失败停止；过期、员工范围变化或配置哈希不符在发送前拒绝。
- Gateway 原审计只接收固定字段；试验审计不包含 Secret/code/token/cookie/完整 URL。
- 本轮零成本 Mock 账目不构成真实费用核实，不签发可消费身份或企业采集授权。

## 4. 实际 HTTPS 运行（不是 Mock TLS）

最终诊断：`data/diagnostics/m3_3_1_https_e875c6fe-8070-45a2-8a16-96162fbee982.json`。

| 项目 | 实际结果 |
|---|---|
| 服务监听 | 127.0.0.1 临时端口，仅本机 |
| TLS | TLSv1.3；测试客户端验证证书和主机名 |
| 证书 | 临时本机测试证书；未改系统信任，测试私钥结束后删除 |
| health / start / callback / me | 200 / 200 / 200 / 200 |
| 研究员管理员探针 | 403 |
| logout / 旧会话 | 200 / 401 |
| localhost HTTPS 请求 | 7 |
| Mock 身份 wire 尝试 | 5，持久化 completed |
| 真实企业微信 API / 浏览器授权 | 0 / 0 |
| 原 UUID / RBAC / 审计泄漏检查 | 通过 |
| 公司公有 HTTPS、真实扫码 | **未验证** |

运行使用 `scripts/m3_offline_tests.py` 的外网阻断守卫：禁止外部 DNS/socket 与 Provider HTTP，仅本机 HTTPS 可用。没有关闭 TLS、删除禁网环境变量或变更网络出口。

## 5. 自动化测试证据

- 测试先因新模块缺失失败；保存 `data/diagnostics/m3_3_1_red.xml`。
- 首轮目标回归发现测试把过期时间写到错误层级，改为模拟时间超过已锁定期限；没有放宽业务校验。初次失败报告保留。
- `data/diagnostics/m3_3_1_trial_tests.xml`：18 / 18 通过。
- `data/diagnostics/m3_3_1_final_targets.xml`：63 / 63 通过，包含原身份与传输回归。
- 最终代码全量回归：`data/diagnostics/m3_3_1_full.xml`，**830 项通过，0 失败、0 错误、0 跳过，543.85 秒**；830 个不同用例。包含原 812 项及新增 18 项。

最终命令：`.\.venv\Scripts\python.exe scripts/m3_offline_tests.py -q --basetemp=data/test_tmp/m3_3_1_full --junitxml=data/diagnostics/m3_3_1_full.xml`。使用允许本机测试运行的执行通道，外网仍由测试守卫禁止；没有因此开放真实 Transport。

测试覆盖五次上限/重新打开持久化状态/并发、未决请求、模拟进程中断、服务端失败不重试、未知或停用成员无会话、HTTPS/Host/CSRF/重复 callback 参数、禁用真实 Transport、范围漂移、过期和 Secret 不读取。没有执行真实强杀进程或真实身份请求；Mock 身份不计为真实 SSO。

## 6. 正式历史保护

开始快照：`data/diagnostics/m3_3_1_before.json`，613 个既有文件及正式三库只读状态。阶段核对为 `data/diagnostics/m3_3_1_integrity.json`；回归后的最终核对为 `data/diagnostics/m3_3_1_final_integrity.json`，记录 SHA-256、各表数量、版本、integrity/FK 检查、既有文件差异和已测试源码哈希。

最终结果：**612 个既有文件哈希不变，1 个预期 Gateway 修改，0 丢失、0 非预期差异；三份正式数据库 SHA-256、所有表计数和版本完全一致，integrity 均为 ok，外键错误均为 0**。Architecture Baseline、六项 ADR、M3.3 历史报告及既有授权/调用证据未改写。

预检实际历史口径：正式企业 5、OSM 要素 27、Google Place ID 38、ACRA 候选 7、复核事项 **46**、字段证据 33；不是沿用较早的三候选/42 复核数字。21 项历史核实计划、全部观察、人工判断、原授权/Scope Hash/账本和历史失败记录均须保持。

本轮写入只发生于新建隔离演练库、测试目录和新诊断文件。没有真实数据库迁移、覆盖、恢复或重新取得历史额度；没有修改企业生产确认或销售资格。

## 7. 尚未通过的验收与下一步

公司 CorpID/AgentID、应用/成员范围、回调域/证书、出站 IP、账号实际权限/费用、Secret/运行账户保护仍 unknown。公司级日志链、受控开通、公共 HTTPS 和真实员工扫码尚未验证。

可以提交**附条件的首次联调申请**，尚不能执行。公司完成 [核验表](M3_3_1_WECOM_CONFIG_CHECKLIST.md)，审阅 [有界计划](M3_3_1_LIVE_TRIAL_PLAN.md) 并明确批准后，才可装配真实身份验收环境。当前代码没有真实 Serve/Execute 开关；后续装配仍需验证，不能靠改标志解禁。

单员工真实试验将来也不能替代全员停用/离职、权限变化、正式生产安全及恢复验收。本轮到此阶段停止，不启动 M4、企业采集或 Windows/macOS 软件外壳。
