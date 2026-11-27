# GLOBAL-LEADS-ACCELERATION-05｜ACRA 单一 Owner 授权适配与隔离接收验收

2026-11-20（Asia/Shanghai）。**专项结论 BLOCKED。** 已核验负责人给出的原 CSV，45,802,100 字节、原文件 SHA256 和重新解析的三条投影摘要均吻合。已补齐真实 CSV 字节门禁，并通过临时库核验单一 Owner、原 Worker、事务提交和失败恢复。真实 D22 缺少 Owner 登记，当前固定 EXE 与原 Host pin 不匹配，当前来源权利及可信分动作批准仍待审。真实封存、Worker 提交及入库回读均 **NOT RUN**。LRI-02 维持 **BLOCKED**。[机器验证](evidence/global_leads_acceleration_05/verification.json) · [原件核验](evidence/global_leads_acceleration_05/provided-original.json) · [当前本机核验](evidence/global_leads_acceleration_05/d22-preflight.json)

## 1. 当前身份、来源及目标绑定

| 核验 | 本轮结果 |
| --- | --- |
| Owner 与可信入口 | D22 的 Owner identity、policy、decision 各 0 条。3 条旧 Challenge 保留。`owner-host.json` 封套 SHA256 与历史核验相同，允许将当前固定 EXE 的 `893de9c3…` 与同一封套留证的 pin `0cdb46cd…` 对比，结果不匹配。`owner-bound` 和 `owner-session.dpapi` 均不存在。当前工具进程 RID 4096，现有启动器要求至少 8192。当前 SID/DPAPI 原生匹配 **NOT RUN**。未解密封套或读取、保存凭据。 [历史绑定留证](../d-series/evidence/d22_01/binding-verification.json) · [可信入口预检](../platform/OWNER-RESTORE-PREFLIGHT_ACCEPTANCE_REPORT.md) |
| 原始待审对象 | 固定 Pending `7a19d2d5-013a-4d61-9885-bc42ddd7bda4`、revision `0`、已登记来源版本 `2026-10-14`。存档文件声明 `45,802,100` 字节及 SHA256 匹配登记信息。投影摘要匹配，原解析器从六个许可列复核得到 3 条 SG 登记候选。原 Operation `d409faa9-0d23-46de-9312-e95e7b2e7446` 的回执只证明此前 CSV 接收，与本轮封存和执行授权分开。 [原范围](../lead-collection/LRI-02_AUTHORIZATION_SCOPE.json) |
| 原 CSV 与权利 | 首次在工作区和 Downloads 未定位原件。随后在负责人提供的 `D:\Thoma\Documents\ACRAInformationonCorporateEntitiesC.csv` 找到原件，并通过独立 SHA256、登记元数据及原解析器重读。3 条投影、六列和存档摘要一致。隔离路径引用门禁对真实字节 **PASS**；原 D22 尚未装配该引用。来源真实性和当前使用权仍需负责人签署。原截止为 2026-11-25 12:04:38.076735（Asia/Shanghai），未延长。 [首次检索](evidence/global_leads_acceleration_05/asset-discovery.json) · [实际字节及投影](evidence/global_leads_acceleration_05/provided-original.json) |
| 处理版本 | 原范围登记 `7cda4fdd…`。本轮代码改动前已为 `6eaaf639…`，补齐门禁后为 `f106bc9e…`。新签名必须明确绑定当前处理代码、政策和配置。未改原范围 JSON 或旧回执。 [摘要核验](evidence/global_leads_acceleration_05/d22-preflight.json) |
| 目标 A | D22 原目录的三个库仍在同一真实目录。Management `bound_path`、Worker `authority_path` 和历史 Worker authority ID 匹配，三库完好。目标 leads 仍空，未装配 BusinessIngress，保持 `isolation_validation_only`。正式库和 DEV_LOCAL 均为不同文件。正式库只读 `quick_check=ok`、外键违规 0。 [原目标矩阵](../lead-collection/LRI-02_TARGET_DATABASE_MATRIX.csv) |

## 2. 实际调整与复用

现有 `OwnerBusiness`、`OwnerCsvReception`、`OwnerCsvProvider` 已实现单人、分动作签署。保留原 `windows-owner-v1`、SID/EXE、DPAPI、HMAC、一次性 Challenge、Session、新鲜性、政策和源码摘要检查。`source_review`、`seal`、`worker_execution` 继续由同一负责人签署各自决定；Filtered Download 专用旧双人检查保留。[Owner 运行时](../../../src/verdantrock_leads/management/owner_runtime.py) · [旧网络协议](../../../src/verdantrock_leads/lead_collection/acra_reception.py) · [原授权材料](../lead-collection/LRI-02_OWNER_AUTHORIZATION_REPORT.md)

- 原 `OwnerBusiness` 验证存档投影及声明，实际授权前缺少对当前原始文件的复验。现在真实 CSV 的审核、封存授权、执行封存、Worker 准备和最终写事务门禁都核对独立登记的大小和 SHA256。受信 D22 可通过 `owner-csv/original-path.txt` 引用同盘的绝对本地 CSV 路径；默认命名为 `owner-csv/<登记 SHA256>.csv`。验证拒绝路径别名、缺失或不符。原投影解析和保留期检查继续生效。本轮只在临时目录验证引用，未在实际 D22 创建引用或复制原件。 [Owner 业务](../../../src/verdantrock_leads/management/owner_business.py) · [CSV 接收](../../../src/verdantrock_leads/lead_collection/owner_csv.py)
- `BusinessIngress` 在同一 Management 最终准入锁内复核原件后才执行新写入。已提交的恢复沿用原 Target Receipt 和检查点，原件校验不改变只读回执查询。修正 Single Owner 的存档 CSV 来源标签，新封存与新回执明确是原 CSV 留存数据接收，`new_collection=false`。未改旧记录。 [入库权威](../../../src/verdantrock_leads/lead_collection/business_ingress.py) · [检查点恢复](../../../src/verdantrock_leads/worker/batch_commit.py)
- 入库范围仍为 SG、`sg_acra`、原 C 分片、Local Company、Primary SSIC 23951 和有效公司状态。只有 `company_name` 可作为下游业务事实，其他五列继续作为身份或来源依据；地址、个人资料、工厂推断、导出、CRM 和销售资格在本轮无授权。复用原 CSV Parser、ACRA Adapter、SQLite 事务、Worker 和 UsageLedger，无新增依赖或数据库。

## 3. 回归及实际执行

| 项目 | 结论 |
| --- | --- |
| 单一 Owner、第二 Owner 拒绝、默认拒绝、SID/EXE、Challenge、政策漂移 | **PASS（隔离契约）**。真实负责人身份认证 **NOT RUN**。 |
| Pending、分类、元数据、字段、用途、国家及保留期 | **PASS（隔离契约）**。原始文件字节和 3 条真实投影只读比对通过。当前来源和使用权批准 **BLOCKED**。 |
| 原 Worker、原事务回滚、幂等、Target Receipt 恢复与 UNKNOWN | **PASS（隔离契约）**。确认旧回执恢复无需再执行 `target.persist`，未知结果不得重发或替换原 Operation。实际 D22 任务、回执和待审库回读 **NOT RUN**。 |
| 测试数量 | 原 LRI-02 31 项重新执行，另覆盖 5 项原件门禁测试与 5 项既有恢复／故障节点，共 41 项。真实来源与临时 Fixture 结果分别记录。 [JUnit](evidence/global_leads_acceleration_05/regression.xml) · [执行选择器](evidence/global_leads_acceleration_05/regression-command.json) |
| 网络与数据 | 外部 HTTP 0，实际 Usage **N/A**。D22 Worker 仍为 14 条历史 Run、0 Usage；正式库及受保护数据库前后摘要一致。未调用 `execute_seal` 或 `execute_worker`，未创建实际授权、封存、Worker Run、Target Receipt 或真实数据。 |

## 4. 停止位置与负责人操作

当前停止在可信身份确认之前。现有固定 EXE 不能通过原 Host pin，直接启动无法完成登记。先恢复符合 D22 Host/EXE 绑定的可信启动链，并在该受信配置中引用已核验的原 CSV。恢复后，唯一需要负责人亲自完成的是从 Explorer 打开可信 D22 原生入口，在同一 Windows 会话内完成一次身份登记或续验、当前政策及来源权利复核，再分别签署来源审核、封存与 Worker 决定。直到这些决定成立前，目标 A 不发生写入。获准后的影响限目标 A 的登记候选及待审证据，零网络。原期限届满则停止。

本报告、证据、定向源文件及验收索引变化见[机器验证](evidence/global_leads_acceleration_05/verification.json)。未提交或推送。等待负责人验收。
