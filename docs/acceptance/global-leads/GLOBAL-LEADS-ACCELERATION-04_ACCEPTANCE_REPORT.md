# GLOBAL-LEADS-ACCELERATION-04｜DEV_LOCAL 真实网页传输验收

2026-11-20（Asia/Shanghai）。**专项结论 CONDITIONAL。** 负责人授权的绿磐科技官网已完成一次性实网站点试验。现有 Worker 通过原 UsageLedger 结算 3 次真实 HTTPS GET，OSS-01.4 解析 2 个 HTML 页面，生成 6 条待审字段证据和 6 条复核记录。实际页面未发现 JSON-LD，真实重定向、网络失败恢复和独立标注准确率未评估。[机器验证](evidence/global_leads_acceleration_04/verification.json) · [真实请求记录](evidence/global_leads_acceleration_04/real-website-requests.json) · [字段证据](evidence/global_leads_acceleration_04/field-evidence.json)

## 1. 许可与测试范围

最初只读核验确认当前 Windows 用户匹配已登记的唯一 DEV_LOCAL Owner。DEV_LOCAL 的网站许可和可执行常设授权均为空，正式库的既有候选访问状态为 `unknown`、留存为 `denied`。随后负责人明确授权 `verdantrocktech.com` 的公开 HTTPS 页面用于本轮自动访问、解析和证据留存，明确排除子域、第三方、后台、登录、表单和访问控制绕过。隔离授权实际登记了 `/robots.txt`、`/` 和 `/technology/ccra-dt` 3 个精确路径，1 次运行，30 分钟，最多 3 次 GET，两个 HTML 页面，至少间隔 1 秒，费用上限为零。既有候选的状态未变。[来源许可](evidence/global_leads_acceleration_04/source-registration.json) · [一次性执行授权](evidence/global_leads_acceleration_04/authorization-registration.json)

先单独核验 robots 和公开首页。robots 返回 HTTP 404，现有客户端按缺少 robots 文件处理。首页 200，公开链接指向同域产品页，未发现独立使用条款链接。只读核对官网源码确认产品路由，未发现网站条款或隐私路由。响应识别为 Vercel 托管。核对了 Vercel 的负载、安全措施和禁用行为条款，本轮按站长授权开展自有站点的低频连通性与页面验证，使用同域公开 HTML。JS、图片、字体、第三方资源和表单端点均未请求。仍保留现有 3xx 一律拒绝的规则。 [Vercel 可接受使用政策](https://vercel.com/legal/acceptable-use-policy) · [Vercel 服务条款](https://vercel.com/legal/terms)

## 2. 执行接线与数据边界

- 使用已登记 Owner 的 Windows 绑定及现有 Management 只读检查，通过同一 Owner 创建隔离 Worker 的单次授权记录。授权按执行、来源、精确路径和有效期绑定。隔离 Worker 复用原计划、领取、租约、暂停、停止、请求预留、状态结算和检查点。应用默认启动路径、D22、D26 合成常设围栏及原有合成 Provider 保持各自的装配。 [受控试验入口](../../../scripts/dev_local_website_pilot.py) · [实际发送注册](../../../src/verdantrock_leads/worker/dev_website.py) · [原唯一账本](../../../src/verdantrock_leads/multi_source/usage.py)
- `SafeWebsiteClient` 先验证同域 HTTPS、robots、访问次数及间隔。Worker 预留账本、复核授权和控制状态、记录发送意图后，复用原有 DNS 公共地址验证、固定 IP 与域名 TLS 验证、无重试及有界响应读取。每个精确 URL 对应本次执行唯一请求键。真实响应保留状态、字节数、SHA256 和时间，随后确认原预留。出现不能确认的结果时保留原请求与预留状态，拒绝自动重发。 [客户端](../../../src/verdantrock_leads/enrichment/http.py) · [Worker 授权与生命周期](../../../src/verdantrock_leads/worker/service.py)
- 网站关系和采集结果保存在独立的 `website-evidence.sqlite3`。现有补全服务接收真实字节、执行 OSS-01.4，并调用原 `EvidenceManager` 生成待审资料。企业种子只表示由负责人指定的站点主体，国家保留未知，无登记号、地址坐标或证实的法人身份。正式客户、身份和主档事实写入均为零。 [补全服务](../../../src/verdantrock_leads/enrichment/service.py) · [字段证据权威](../../../src/verdantrock_leads/enrichment/evidence.py)

## 3. 实网结果与性能

| Worker 请求 | HTTP | 响应字节 | 请求阶段耗时 |
| --- | ---: | ---: | ---: |
| `/robots.txt` | 404 | 10,841 | 1,508.247 ms |
| `/` | 200 | 31,360 | 1,256.594 ms |
| `/technology/ccra-dt` | 200 | 129,775 | 2,388.900 ms |

Worker 回执 `synthetic=false`，3 个不同 URL 各 1 次已确认预留。预留间隔 1.577 和 1.336 秒，费用为零。Worker 以外另有 2 次有记录的来源预检 GET，未计作 Worker 实测。两页均解析成功，识别 Open Graph 及标题，记录公开描述的来源和位置。6 条待审证据包含 2 条名称、2 条产品、1 条网站和 1 条业务角色。网站和两条名称保留字段级结构化定位与解析版本；另 3 条来自旧可见文本规则，现有证据定位到来源页，逐元素定位缺失。未提取获准企业电话、邮箱或地址。实际样本尚无独立真值，不能以 2/2 解析成功率替代准确率。[请求和账本状态](evidence/global_leads_acceleration_04/real-website-requests.json) · [解析结果与逐条证据](evidence/global_leads_acceleration_04/field-evidence.json)

完整 Worker 耗时 6.758 秒，含 robots、授权、账本、解析和 SQLite 提交，折合每个 HTML 页面 3.379 秒。上轮 556.372 ms/页为历史合成基准。输入、网络、限频及样本量有差异，本轮不计算性能增减比例。真实内存峰值未量测。[性能与质量](evidence/global_leads_acceleration_04/web-evaluation.json) · [上轮合成基线](evidence/global_leads_acceleration_03/performance.json)

## 4. A–M 验收

| 项目 | 结果 |
| --- | --- |
| A. DEV_LOCAL Owner 授权复用 | **PASS**。已有 Windows Owner 支持一次登记，无身份新增、交互重登或逐次审批。 |
| B. 真实网页发送注册 | **PASS**。一次性、精确路径注册，只在独立 DEV_LOCAL 试验装配启用。 |
| C. SafeWebsiteClient 真实 HTTP | **PASS**。3 次真实 HTTPS GET。 |
| D. DNS/TLS | **PASS**。公共 IP 验证及固定 IP 的目标域证书验证成功。私网与错误地址拒绝由离线安全回归覆盖。 |
| E. 域名及路径 | **PASS**。真实请求全部匹配确切允许表，离线验证拒绝其他域、子域和未列路径。 |
| F. 重定向 | 离线规则 **PASS**。实际样本无 3xx，真实重定向 **NOT EVALUATED**。 |
| G. UsageLedger | **PASS**。真实预留 3 笔，均已确认，费用 0。 |
| H. OSS-01.4 | 两页真实解析 **PASS**。实页 JSON-LD 与独立准确率 **NOT EVALUATED**。 |
| I. FieldEvidence | 真实待审证据保存 **PASS**。旧规则衍生字段的逐元素定位 **NOT EVALUATED**。 |
| J. 人工复核 | **PASS**。6 条独立复核记录，无自动确认法人、合并或客户写入。 |
| K. 重复请求及失败恢复 | 一次性授权重放拒绝 **PASS**，零新增请求；真实网络失败恢复 **NOT EVALUATED**。 |
| L. 测试数据库隔离 | **PASS**。独立 Worker 库与证据库，既有 DEV_LOCAL、D22 和正式库摘要一致。 |
| M. 原有回归 | **PASS**。原 138 项与新增 3 项合计 141 项全部通过。 [回归结果](evidence/global_leads_acceleration_04/regression.xml) |

## 5. 文件与停止状态

修改了 Worker 契约、服务、实际网页注册、HTTP 客户端、补全服务和单次试验入口，并新增隔离测试。正式报告、验收目录、索引及覆盖映射已登记，正式授权和生产功能状态按原级别保留。16 个受保护数据库的 SHA256 前后相同。D22、Owner Host、既有 EXE 和阶段 03 验收证据保持原值，Git `main` 的 HEAD 和暂存区一致，未提交或推送。完整清单见[机器验证](evidence/global_leads_acceleration_04/verification.json)。

本轮只验证负责人指定官网的两个公开页面。LRI-02 继续 **BLOCKED**。一次性授权已消费，等待负责人验收。
