# 任务5.2.10｜ACRA网络诊断与最小恢复验收

日期：2026-10-14（Asia/Singapore）。核心依据：Architecture Baseline v1.0、Accepted ADR-0001–0006。

## 1. 验收结论

**离线环境审计、安全异常分类、单次受控入口和完整回归通过；真实Metadata连接恢复未执行、未通过验收。**

本轮PowerShell和直接Python进程均明确声明CODEX_SANDBOX_NETWORK_DISABLED=1。按用户“已证明禁网则停止”的条件，没有发出授权的那一次请求，也没有升权、清除限制、改代理/CA/TLS或切换出口尝试。当前障碍属于Codex执行环境的禁网声明，不能通过修改业务代码修复成获准联网。

历史5.2.9的底层根因仍unknown：当时仅保存network_error，无HTTP响应、无异常类型/errno。不能把当前环境证据追溯当成历史确定原因；没有据此认定防火墙、代理、DNS、证书或官方服务故障。

## 2. 本轮真实与离线指标

| 指标 | 实际结果 |
|---|---|
| 企业API真实HTTP尝试 | **0 / 授权最多1** |
| HTTP状态、服务器诊断、网络异常 | 未请求/NULL，无新的服务器或底层异常 |
| 环境诊断 | 两通道network_permission=prohibited；限制标志=1 |
| B当前Metadata版本/九字段结构 | 未取得；仅离线fixture解析验证 |
| Initiate/Poll/CSV/其他API | 0 |
| 返回企业 | 未测量/NULL，不能报告“查询成功返回0” |
| 新候选/人工复核/业务确认/销售客户 | 0，原有记录未改 |
| 新增费用 | US$0；接口预计免费，不声称已核对官方账户账单 |
| 相关回归 | 99 passed |
| 完整回归 | **515 passed，0失败/错误/跳过**，187.37秒（控制台）；XML suite187.313秒 |
| 原测试与新增 | 原480项保留 + 新35项 |
| 编译及原CLI | compileall与--help通过 |

没有用模拟HTTP200替代真实验收。所有测试阻断socket及真实Requests发送，fixture明确synthetic且使用临时文件/库；它们只证明请求结构、解析和安全保护的离线行为。

## 3. 两通道审计与确认修复

本轮两通道使用同一项目.venv Python3.14.5、同一工作目录；Requests2.34.2、urllib3 2.8.0、certifi2026.07.22一致。CA文件存在，TLS开启；8个代理环境变量和3个自定义CA变量未设置，WinINET代理/自动配置关闭。当前配置未显示代理或本地证书文件缺失，但没有真实TLS/DNS证据，不能证明全系统链路正常。

明确使用PowerShell7.6.5及login=false后离线工具正常启动；默认登录式通道未返回输出的根因仍unknown。没有修改系统Profile或重建Python/虚拟环境，也未将“离线工具能启动”理解为外网已恢复。历史文件没有完整解释器/prefix记录，因此历史两个通道的完全同一性未回填。

安全诊断现在由typed异常、允许OS码和有界因果链驱动，支持DNS、代理、TCP、证书验证、连接/读取超时、reset及unknown。普通SSLError不直接判定证书坏；SSL内部数字不误当权限拒绝；无可靠阶段就是unknown。旧network_error代码兼容，回执增加安全分类，不暴露原字符串、URL/头、Cookie/密钥/代理凭据或完整响应。

## 4. 新增/修改文件

新增源码与专用入口：

- [network_errors.py](../../../src/verdantrock_leads/b2b_sources/acra/network_errors.py)：typed因果链、固定分类及白名单输出。
- [network_environment.py](../../../src/verdantrock_leads/b2b_sources/acra/network_environment.py)：纯离线比较、禁网优先、无代理值输出。
- [metadata_diagnostic.py](../../../src/verdantrock_leads/b2b_sources/acra/metadata_diagnostic.py)：新独立单次授权、环境保护、持久化独占claim和调用预留、B九字段元数据验证；不操作三库。
- [task5_2_10_network_trial.py](../../../scripts/task5_2_10_network_trial.py)：preflight/prepare/execute/verify；execute没有批次/下载调用，不能以确认参数覆盖禁网。

修改：[errors.py](../../../src/verdantrock_leads/b2b_sources/acra/errors.py)、[transport.py](../../../src/verdantrock_leads/b2b_sources/acra/transport.py)、[filtered_transport.py](../../../src/verdantrock_leads/b2b_sources/acra/filtered_transport.py)。保留旧接口/协议及HTTP安全诊断；新增读流typed诊断、显式TLS、无重试与安全回执。未重新开发ACRA下载/SSIC/UEN引擎。

新增测试：[test_task5_2_10_network.py](../../../tests/test_task5_2_10_network.py)、[test_task5_2_10_metadata_trial.py](../../../tests/test_task5_2_10_metadata_trial.py)。覆盖8类异常、脱敏、嵌套/循环、SSL编号、收到HTTP后读取失败、固定GET/TLS、旧授权拒绝、独立ID、一次guard、当前禁网、环境差异、200失败envelope/九字段兼容及CLI。

新证据及报告均以task5_2_10命名，新建未覆盖旧材料：环境快照/比较、三库行哈希审计、保护核对、99/515项JUnit及本报告和 [诊断报告](TASK5_2_10_NETWORK_DIAGNOSTIC_REPORT.md)。没有依赖、配置或架构文件变更。

## 5. 授权与历史完整性

仅生成独立、未消费计划：[authorization_plan.json](../../../data/diagnostics/task5_2_10/authorization_plan.json)。

- authorization_id：acra_network_task5_2_10_c696a0be-2474-445c-8f8b-09c784d47555
- execution_id：c3b51100-efb5-4e40-b356-a9cbcc34682a
- operation_id：7efae3a0-289d-4b7e-9811-5bc555e0e921
- request_id：a44af39b-92f6-4278-9793-d15a3ccbed43（预分配未请求）

planning_only=true，claimed=false，真实调用账本0条（call.json不存在），未增加SQL任务库grant/call。Mock单次执行只在临时目录证明HTTP前持久化预留及换ID不能绕过保护，本轮正式目录未进入该路径。不能将计划视为已执行授权或HTTP证据。

| 历史对象 | 本次前后 |
|---|---|
| 正式companies / OSM要素 / Google ID | 5 / 27 / 38，不变 |
| ACRA候选 / 人工复核 / 字段证据 | 3 / 42 / 33，不变 |
| 独立核实计划 | 21项，不变 |
| 三库迁移版本 | 0007 / osm0001 / acra_batch0002，不变 |
| integrity_check / FK错误 | 三库ok / 0 |
| 三库全部表行哈希/文件字节 | 全部一致 |
| 任务5.2.9 | 原授权/执行/claimed/调用/固定Hash保留；failed + network_error，locked_hash=NULL |
| 旧版本选择 | 三项均未锁定/绑定，未改成成功或版本变化 |
| 旧授权剩余17次 | 未使用、未转移到本任务 |
| 受保护旧文件 | **519个哈希不变**，包括配置、凭据、预算、历史证据及Accepted架构 |

无必要迁移/库写入，没有删除企业、人工判断、来源观察或既有授权；也没有通过恢复旧备份重新取得额度。保护证据见 [preservation.json](../../../data/diagnostics/task5_2_10_preservation.json)。

## 6. 当前是否可以重跑三任务

**不能。**当前执行环境禁网，B最新Metadata没有真实响应；三任务版本锁定和后续企业数据仍未验收。515项离线通过不证明Metadata/企业查询恢复。不得复用Task5.2.9旧授权、剩余17次或失败标记，不能自动Initiate。

建议由公司确认具备出站HTTPS权限的执行环境后，先另行批准并记录一次同范围B Metadata诊断；保留TLS、代理/CA要求，不手动移除沙箱禁网标志。只在真实HTTP200、官方Dataset ID/版本/九字段合法后，才提出新的三任务有限采集授权。若出现typed网络/HTTP错误，保留安全诊断并停止，绝不自动第二次。

## 7. 本轮可重复的离线操作

在项目根目录的PowerShell：

~~~powershell
# 纯离线环境/请求构造检查，不发网络请求
.\.venv\Scripts\python.exe scripts\task5_2_10_network_trial.py preflight

# 查看是否存在实际claim/call；本轮为false/0
.\.venv\Scripts\python.exe scripts\task5_2_10_network_trial.py verify
~~~

本轮prepare已经创建计划，重复prepare会安全拒绝，不删除/覆盖该计划。execute不属于当前环境下可继续执行的步骤；计划也有有效期，未来不能把过期计划当授权。本轮已按禁网条件停止真实请求。

本次到此结束：不重启任务5.2.9批次，不开展其他分片/行业、全国扫描、调度、桌面、云部署或泛微同步。

附加检查：git diff --check报告既有README.md:273行EOF多余空行；该文件与本轮基线字节相同，未作无关修复。当前任务9个Python文件及两份报告的独立行尾空白/报告链接检查通过。此项原有仓库格式问题不报告为已修复或全仓diff检查通过。
