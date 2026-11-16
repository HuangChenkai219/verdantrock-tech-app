# M3.1 验收报告

日期：2026-10-16。范围：员工认证适配、业务配置、导出、审批、资料及本地通知；隔离开发验收。

## 结论

**本次隔离开发验收通过。** 已实现可运行的管理业务 API，并通过独立 localhost 进程完成闭环。**不等同于正式员工 SSO、真实采集授权、每日联网调度或 Lead MVP 最终商业验收。** 正式 IdP 未决定，生产访问继续关闭。

## 验收矩阵

| 要求 | 实际证据/边界 |
|---|---|
| API 启动调用 | 独立 Uvicorn 进程，localhost 真实 HTTP；55 路径/63 操作，原 27/29 全保留 |
| 认证/权限 | 一次性 fixture 身份、哈希会话、后端四角色/国家范围；未认证/越权 401/403，生产 503 |
| 员工停用/权限变化 | 隔离测试及进程演示；旧会话立即拒绝；最后启用管理员不能被停用/降级 |
| 配置 | 七类持久化 CRUD/启停、UUID/自然键、批次原子性、乐观锁；保存不等于生效 |
| Provider 保护 | 无任意 URL/函数参数，无实际准入变更；真实 handler=provider 仍被 API 阻断 |
| 额度/预算 | 配置只是拟议政策；M2 原授权、Scope Hash 与唯一账本保持权威，不建立可消费的第二套额度 |
| 合规导出 | Review/Sales 角色分离、M1 字段与销售门禁、公式注入防护、过期/所有权、下载复验 |
| 审批/撤销 | 非执行审批的原因/操作人/修订/历史可追溯；无正式授权签发 |
| M1/M2/M3 | 针对性测试覆盖受管员工的线索、复核/撤销、地图许可投影及 Worker 计划创建/暂停/历史 |
| 通知/资料 | 本人偏好及本地记录/已读；无外部消息推送，未启用持续事件消费者 |

## 独立进程结果

最终代码真实本机回环证据：`data/diagnostics/m3_1_isolated_e2e_1975a4d9-bee8-4628-98b4-ac51c3e7ce82.json`。之前成功的演示回执保留，未覆盖。

- 31 次已记录业务调用：200×24、201×2、202×2、预期拒绝 401×2、403×1。
- OpenAPI 与健康等待额外通过回环访问；**外部 HTTP=0**。
- 历史 ACRA 候选 7 条，在隔离副本读取；Review 导出 7 条，1737 字节；Sales 导出 0 条。
- 审批 executable=false；员工停用后原会话被拒绝；API 子进程已停止。
- 身份及所有管理动作均是隔离验证，不是真实员工登录或新企业采集。

首轮独立进程演示的测试调用器错误地把预期 401 当作有 data 的成功 Envelope，已修正并重跑成功。针对性测试也识别并修正了两处测试样例问题；未放宽业务校验。额外回归发现登出幂等键缺少会话绑定，已加入会话哈希摘要，避免新会话静默重放旧登出回执。

## 测试

- 完整回归批次：**742 passed**，616.80 秒，失败/错误/跳过均 0：`data/diagnostics/m3_1_full_final.xml`。
- 在该批次启动后追加了登出幂等边界用例；先复现失败，再修复通过。最终完整管理模块回归：**26 passed**，94.68 秒，失败/错误/跳过均 0：`data/diagnostics/m3_1_management_final.xml`。
- 将两份 JUnit 按 classname + case name 去重，并与当前 `--collect-only` 列表逐项核对：**743 个不同用例全部覆盖，无缺失/额外项**。这是分批验证，不宣称单次 pytest 输出 743；不把 742+26 误计为 768。
- 核对记录：`data/diagnostics/m3_1_regression_summary.json`、`data/diagnostics/m3_1_collection.txt`。原有 717 项包含在完整回归中。
- compileall 与限定文件 git diff --check 已执行通过。
- 所有 API 测试使用临时库、本机回环或 TestClient，入口禁止外部 DNS/HTTP。

## 数据保护

正式三库、所有旧企业/人工结论、授权/预算、Scope Hash/版本快照/claimed 标记均未作为测试写入对象。初始化管理库和所有演示修改仅在 `data/test_tmp` 下。

执行前只读快照：`data/diagnostics/m3_1_before.json`；最终对比：`data/diagnostics/m3_1_integrity.json`。

- **三份正式数据库逐字节 SHA-256、revision、全部表计数与执行前一致**；integrity_check 均 ok，foreign_key_check 均 0。
- leads.sqlite3：0007；正式旧企业 5、ACRA 候选 7、Review 46、字段证据 33、Google Place ID 38、历史 ACRA run 6/call 10。
- osm_leads.sqlite3：osm0001；OSM 要素 27，未新增 SG 地点。
- acra_tasks.sqlite3：acra_batch0002；jobs 8、grants 4、calls 23、version_batches 2、version_calls 16，全表计数及哈希保留。
- 本轮核实 Review 实际为 **46 条**，沿用此前归档后的真实状态，不用更早任务中的 42 条代替当前证据。
- 560 个既有受保护文件中 557 个不变，仅 3 个预期源码文件变化：api/app.py、api/auth.py、worker/service.py。既有架构、YAML、迁移脚本、来源/授权/执行诊断 JSON、历史报告及旧 Schema 均未变化。
- 本次功能无需来源 API Key，未输出、更改或提交真实密钥；正式迁移 0、外部请求 0、正式授权签发 0、正式调度启动 0。没有恢复旧备份、重置执行标记或复用旧额度。

Review 导出 7 条、Sales 导出 0 条是本次隔离副本在当前门禁下的输出；不把未知生产业务认定为不存在，也没有新增销售资格或人工确认。

## 交付索引

- [实施报告](M3_1_IMPLEMENTATION_REPORT.md)
- [认证与 RBAC](../../../M3_1_AUTH_AND_RBAC_SPEC.md)
- [配置与设置契约](../../../M3_1_CONFIG_API_CONTRACT.md)
- [导出与审批](../../../M3_1_EXPORT_AND_APPROVAL_SPEC.md)
- [M4 准备情况](M3_1_M4_READINESS.md)
- `docs/api/lead-http.v1.m3_1.openapi.json`

本轮不启动 M4、桌面外壳、正式 SSO、真实来源执行或调度。
