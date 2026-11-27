# OSS-01.5.2.16｜ACRA C 权利审批与真实执行前置条件验收

2026-11-27（北京时间）。**CONDITIONAL。原 Owner 会话已恢复，权利与留存实现进入隔离验收。正式 RightsGrant 待 Owner 确认实际部署事实并完成 Windows 原生审阅。真实试点仍为 BLOCKED。**

| 验收项目 | 结论 |
| --- | --- |
| DEV_LOCAL 原 Owner | 已恢复。Owner `31d5cc98-770e-4e9d-ae15-114c393627d8`、Worker Authority `c7cc8a61-a438-4d6f-97a0-4fa16f7cfa26` 与历史绑定一致。仅新增一条会话和一条审计，旧会话、命令及授权记录保留。 |
| 权利修订及撤销 | 复用 Management 命令日志、审计和现有 RightsGrant。批准及撤销追加记录，重放取原回执，校验部署绑定及当前修订。原型默认拒绝。 |
| 九字段逐值筛查 | 先校验结构、筛选及哈希，再筛查个人标识、私人联系方式、地址线索和非标准行业内容。整批拒绝存疑或越界数据。允许正常法人登记名称包含疑似人名或品牌字样。 |
| 分层留存 | CSV、Metadata、候选及复核各自计算期限。过期即时拒读，支持受控清理和幂等回执。候选仍有效时允许继续显示，原文件到期后仅显示可用摘要及到期状态。 |
| 缓存与备份 | API `no-store`，新版界面定期重验并隐藏过期或失去确认的内容。试点内容备份和恢复权限关闭。系统级备份、WebView2 物理残留和 SSD 擦除未实测。 |
| 实际部署地域 | 固定磁盘，已检查同步根未见覆盖专用目录。物理国家、自动远程备份与外部支持仍由 Owner 核实。 |
| 实际隔离 API | 使用实际 DEV_LOCAL 绑定在进程内只读验证。Owner 与空候选列表 200，随机详情 `403 acra_candidate_rights_unverified`，无会话 401。新前端构建与 Node 测试通过，原已绑定 EXE 保留。 |
| 实际 RightsGrant 和执行授权 | 数据权利 PENDING OWNER REVIEW。执行授权 NOT ISSUED。真实候选接收及真实发送保持关闭。 |

## 权利及数据范围

历史 Owner 审阅的 ACRA C 分片 `d_c0650f23e94c42e7a20921f4c5b75c24` 限定 Primary SSIC `23951`、`Local Company`、`Live Company`。九字段依次为 `uen`、`entity_name`、`entity_type_description`、`entity_status_description`、`registration_incorporation_date`、`primary_ssic_code`、`primary_ssic_description`、`secondary_ssic_code`、`secondary_ssic_description`。用途仅限本机公司内部研究、商业线索发现和人工复核。原业务字段 `company_name` 继续遵守原权利。注册地址、联系方式、CRM、企业主库、导出与对外分发维持禁止。已查阅官方许可、API 条款及来源说明。适用开放许可覆盖非个人及可许可的内容，个人数据、未获授予第三方权利及署名例外仍适用。筛查是准入控制，疑义批次可保留非内容摘要。[历史审批](../../oss/evidence/oss_01_5_029/owner-review-receipt.json) · [九字段权利矩阵](../../oss/evidence/oss_01_5_0215/rights-matrix.json) · [Singapore Open Data Licence](https://developers.data.gov.sg/open-data-licence) · [API 条款](https://developers.data.gov.sg/privacy-and-terms) · [ACRA Open Data Initiative](https://www.acra.gov.sg/resources/open-data-initiative/)

`rights_revisions.py` 将来源许可、公司数据使用权、Windows 登录与任务执行授权独立处理。修订绑定当前 Management 审批命令和同事务审计、候选/协议路径、各 Authority、九字段和筛查修订。批准命令通过本机既有 Windows Owner 重验，默认拒绝对话框。实际候选与协议库为 `acra_candidate0001` / `acra_batch0003`，旧 `acra_batch0002` 保留。现有业务库及历史审阅无需迁移。RightsGrant 批准可用于后续合法候选访问，真实采集仍需新的单次定向授权。

## 留存、撤销及备份

本机草案上限为原始 Metadata 30 日、获准投影 CSV 72 小时、隔离候选 30 日、复核理由 30 日、最小非内容审计 365 日，内部审阅期最多 90 日。均属本项目的建议值，以适用的更早限制为准。Session 到期影响登录，采集授权到期影响该任务的发送，候选访问按当前数据权利和自身期限独立判定。原始 CSV 先通过结构和内容筛查，再进入 DPAPI 封套，写入后读回校验。候选库清除受限内容与理由，协议库清除获准到期的 Metadata 正文，封套走原清理入口。不可变回执保存非内容身份与摘要；没有验证 365 日跨库归档轮转或历史审计物理删除。隔离验收没有对已装配但空白的实际业务侧库运行清理。同步客户端检查无法覆盖所有外部备份和远程支持安排。[留存治理证据](../../oss/evidence/oss_01_5_0216/retention-lifecycle-verification.json) · [地域核验](../../oss/evidence/oss_01_5_0216/deployment-region-assessment.json)

## 来源额度及执行预检

官方 Dataset Downloads 每 10 秒公开、Developer、Production 限额分别为 2、4、10 次。下载指南另列每分钟 5 次。官方是否跨端点共用两类窗口、文件请求是否纳入、UTC 日上限及账户余量均为 UNKNOWN。已核对进程、项目和工作区 `.env`、用户及机器环境，未发现配置的 API Key。公开档有已发布的无 Key 限额，当前无需以申请 Production Key 作为本机权利审批条件。未来执行应按适用限制、能够掌握的同源请求、接受的剩余风险和停止机制单独复核。[官方限流](https://guide.data.gov.sg/developer-guide/api-overview/api-rate-limits) · [官方下载指南](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)

新模式以同一个 Worker UsageLedger 为准。Metadata、Initiate、Poll 和文件 GET 统一纳入本地共享窗口。在原子预留和发送前核查滚动 10 秒/2 次、60 秒/5 次及至少 13 秒起始间隔。每执行 5 API、1 文件 GET、2 Poll、2 MiB、20 条记录、零费用和零自动重试。试点内源级 UTC 日 6 次预留是公司策略。失败及 UNKNOWN 保留在原账本。新预算与历史授权隔离。429 或网络结果未知时停发，完整六次路径首尾至少 65 秒。[额度证据](../../oss/evidence/oss_01_5_0216/quota-policy-verification.json) · [真实试点预检](../../oss/evidence/oss_01_5_0216/pilot-preflight.json)

## 回归与保护

Python 定向与关联回归 227 项、Node 136 项、文档治理 19 项，最终均为 0 失败。前端 TypeScript/Vite 构建完成。首次分层留存测试的异常类导入路径已修正，首次失败与最终回归各自归档。合成测试覆盖权利审批/撤销、错误绑定、个人内容拒绝、DPAPI 读回、独立到期和清理、共享限流、候选幂等、UNKNOWN 恢复、旧版本兼容和安全启动。

未评估本轮真实 ACRA 采集、新 Windows 二进制及实机原生批准。102 项保护对象中 98 项 SHA256 一致。四项预期变化为当前 Management 会话及审计追加、启动连接指针更新和两份架构补充。原 EXE、历史报告、D22、历史账本与其他业务库未变化。Git HEAD 和暂存区一致。真实外部请求、下载、Worker、Scheduler、Recover、执行授权、候选写入、正式企业库、CRM 写入及官方咨询发送均为 0。[机器验收](../../oss/evidence/oss_01_5_0216/verification.json) · [回归 XML](../../oss/evidence/oss_01_5_0216/regression.xml) · [首次测试失败](../../oss/evidence/oss_01_5_0216/initial-failure.xml) · [变更清单](../../oss/evidence/oss_01_5_0216/file-changes.json)

## 一次性 Owner 审阅

审阅需填写 DEV_LOCAL 实际处理和存储国家，并确认候选与证据目录的云同步、远程备份和外部支持安排。若确认为本机单独处理，从仓库目录运行 `./.venv/Scripts/python.exe -B scripts/dev_acra_c_rights.py --approve --country <实际 ISO 两位代码> --attest-local-only`，由 Owner 在默认拒绝的原生窗口审阅并确认。存在外部处理时先核对该路径及相应数据使用条件。未发生真实确认，未生成批准回执。独立运行 `./.venv/Scripts/python.exe -B scripts/dev_acra_c_rights.py --preflight` 查看绑定、当前权利及本机预算。英文咨询合并了权利、备份、额度与版本一致性问题，待负责人审阅。[权利审阅预览](../../oss/evidence/oss_01_5_0216/owner-review-preview.json) · [官方英文咨询草稿](OSS-01.5.2.16_OFFICIAL_INQUIRY_DRAFT.md)
