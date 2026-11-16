# 任务5.2.10｜ACRA网络传输诊断报告

日期：2026-10-14（Asia/Singapore）。遵循Architecture Baseline v1.0及Accepted ADR；未修改架构基线或来源/预算规则。

## 1. 最终诊断：已确认与unknown

**当前执行环境明确禁止外部网络；任务5.2.9当时的底层网络根因仍为unknown。**两个本轮离线进程均读到 CODEX_SANDBOX_NETWORK_DISABLED=1，network_permission=prohibited。按用户要求停止真实请求：没有升权、清除该标志、切换出口/代理、关闭TLS或改用浏览器发请求。

历史5.2.9只留下network_error、HTTP=NULL、0响应字节、diagnostic_json=NULL；没有底层异常类型/errno或历史环境快照。无法回填其DNS/代理/TCP/TLS阶段，也不能从本轮限制倒推当时必定由相同限制造成。0.009秒失败与当前限制可以构成后续排查线索，不能作为根因证明。不认定防火墙、代理、证书损坏、官方服务故障或零企业。

## 2. PowerShell与直接Python通道比较

本轮采用同一项目解释器执行纯离线探针；直接Python通道只做本地比较，不作为联网备用。

| 项目 | PowerShell通道 | 直接Python子进程 |
|---|---|---|
| Python解释器 | 项目 .venv/Scripts/python.exe | 相同绝对路径 |
| Python / prefix | 3.14.5 / 项目.venv | 相同 |
| 工作目录 | 当前项目根目录 | 相同 |
| Requests / urllib3 | 2.34.2 / 2.8.0 | 相同 |
| certifi | 2026.07.22，CA文件存在 | 相同 |
| HTTP/HTTPS/ALL/NO_PROXY（大小写共8项） | 均未设置 | 相同 |
| REQUESTS_CA_BUNDLE/CURL_CA_BUNDLE/SSL_CERT_FILE | 均未设置 | 相同 |
| Session | trust_env=False，verify=True，HTTPS retry.total=0 | 相同 |
| 网络限制标志 | CODEX_SANDBOX_NETWORK_DISABLED=1 | 相同 |
| 标准库入口 | Requests request/send和socket均为标准实现 | 相同 |

PowerShell实际版本7.6.5，来自Codex捆绑运行时；明确shell并使用login=false后，离线命令、测试及CLI能正常完成。最初默认登录式调用没有返回输出，未证明是用户Profile、启动脚本或哪个工具步骤导致；当前用户Profile文件未发现。未修改Profile、Python安装、虚拟环境、系统设置或网络安全策略。该变化恢复了可用的离线执行方式，**不是外网连接恢复**。

Windows WinINET注册表已只读核对：ProxyEnable关闭，无ProxyServer、AutoConfigURL或AutoDetect启用；不输出代理地址/凭据。没有检验所有系统网络出口或WinHTTP服务策略，因此不将上述事实推广为系统绝无代理/防火墙限制。CA文件存在不代表已验证远端证书链；本轮不做DNS解析、TCP拨测或TLS握手。

历史5.2.9只记录Python及Requests版本，没有完整解释器路径/prefix；当前两通道一致已验证，历史两通道是否完全一致仍无法仅凭旧文件确认。

证据：[PowerShell快照](../../../data/diagnostics/task5_2_10_powershell_environment.json)、[直接Python快照](../../../data/diagnostics/task5_2_10_direct_python_environment.json)、[比较及安全代理标志](../../../data/diagnostics/task5_2_10_environment_comparison.json)。这些均为离线读取，不是企业API请求。

## 3. 请求与Session离线核对

固定GET https://api-production.data.gov.sg/v2/public/api/datasets/d_3a3807c023c61ddfba947dc069eb53f2/metadata 。Dataset ID不变，不带企业查询、JSON正文、fields、filters或sort，不触发Initiate/Poll/CSV。URL/协议依据现有代码和此前B元数据HTTP200证据核对，没有重新访问外部文档。

FilteredDownloadClient继续使用既有协议，connect/read timeout=10/20秒、成功元数据最多65,536字节且有20秒消费时限；错误正文上限8KiB/3秒；零重试、禁止重定向、明确verify=True。trust_env=False保持原意，不为了连接而改网络出口。专用入口若发现代理或自定义CA环境设置，要求先核实既有安全策略，不静默忽略后发请求。原C/A成功下载方法和SSIC/UEN处理均未重写。

TLS握手、DNS可达性、官方响应结构/当前版本与九字段兼容性均没有新的真实结论；离线fixture可验证解析路径，不能替代真实HTTP200。

## 4. 安全异常分类及修改

| 分类 | 可接受证据 | 阶段 |
|---|---|---|
| dns_resolution_failure | socket.gaierror/urllib3 NameResolutionError及有界typed cause | dns |
| proxy_connection_failure | Requests/urllib3 ProxyError | proxy |
| tcp_connection_failure | ConnectionRefusedError/允许的拒绝或网络不可达OS错误码 | connect |
| tls_verification_failure | typed SSLCertVerificationError | tls |
| connect_timeout | typed ConnectTimeout/非NewConnectionError的ConnectTimeoutError | connect |
| read_timeout | typed ReadTimeout/ReadTimeoutError，包括流读取包装 | read |
| connection_reset | ConnectionResetError/允许的reset OS错误码 | 有HTTP后read，否则unknown |
| transport_error_unknown | 泛化ConnectionError、无确定原因的SSLError、未知异常 | 依据typed证据或unknown |

仅输出diagnostic_kind、类别/阶段、固定evidence枚举、允许的整数OS码、HTTP状态/是否已收到HTTP。不读取原始异常字符串来猜DNS或防火墙，不输出URL/请求头/Cookie/密钥/代理凭据/服务器正文。异常链最多24个对象，循环停止；SSL库内部错误编号不误当OS权限拒绝，NewConnectionError子类不误当ConnectTimeout。

原network_error外层代码和旧finish调用签名保持兼容。FilteredDownload调用账本写安全诊断；旧BoundedClient通过ACRAError.diagnostics提供同样安全投影。回执继续保留请求标识、操作/阶段和开始/结束/耗时，发生HTTP200后的读取错误与完全没有HTTP明确区分。单次入口记录operation_id/request_id并先持久化预留，任何失败不自动重试。

新增：network_errors.py、network_environment.py、metadata_diagnostic.py、scripts/task5_2_10_network_trial.py和两个测试文件。修改：errors.py、transport.py、filtered_transport.py。没有新增依赖、配置变化或数据库迁移。

## 5. 独立诊断计划与真实执行结果

生成新计划，planning_only=true：

- authorization_id：acra_network_task5_2_10_c696a0be-2474-445c-8f8b-09c784d47555
- execution_id：c3b51100-efb5-4e40-b356-a9cbcc34682a
- operation_id：7efae3a0-289d-4b7e-9811-5bc555e0e921
- request_id：a44af39b-92f6-4278-9793-d15a3ccbed43（预分配，尚未调用）

[独立未消费计划](../../../data/diagnostics/task5_2_10/authorization_plan.json)未转为claim。新的kind/ID命名空间拒绝历史三任务授权；固定单次guard阻止换新ID发送第二次请求。未改主/OSM/ACRA任务库，没有建立虚假的实际HTTP调用记录：call.json、claimed.json均不存在，专用verify报告actual_requests=0。若获准执行，call.json在HTTP前持久化预留并在结束追加安全回执；本轮没有进入该路径。

| 实际指标 | 本轮结果 |
|---|---|
| 真实HTTP尝试 | **0**，预检确认禁止外网后停止 |
| HTTP状态/响应字节 | 未请求/NULL；0 |
| 新网络异常类别 | 不适用，未进行新请求；预检理由为network_environment_prohibited |
| B当前元数据/版本/九字段 | 未取得、未验证 |
| Initiate/Poll/CSV/其他Provider | 均0 |
| 企业返回数 | 未测量/NULL，不是成功返回0企业 |
| 新企业/复核/业务确认 | 0，因未接收企业资料 |
| 费用 | 本轮新增US$0；免费官方接口未来估算US$0，账户账单未核对 |

## 6. 历史状态与完整性

原authorization_id acra_batch_task5_2_9_82c7ebd2-9b92-442d-a4cc-84675af00b55、execution_id ca018975-172a-49f5-90ff-7c6dc7a60bfd、claimed标记和固定Hash保留。version_batch=failed、error=network_error、locked_hash=NULL；三条selection无版本快照/job绑定，首次metadata那条call无HTTP响应。此为发现阶段网络失败，不是版本漂移，也不标成已完成。原18次上限中1次保守消耗，剩余17次不复用。

519个受保护旧文件哈希不变；三库全部表的行哈希一致，integrity_check=ok/FK错误0。5正式表记录、27OSM、38Google ID、3ACRA候选、42复核、33字段证据和21核实计划保持。正式/OSM/任务库revision仍0007/osm0001/acra_batch0002；原授权/调用/来源观察/人工判断、配置、凭据、预算及Accepted架构文档未改。

证据：[历史只读审计](../../../data/diagnostics/task5_2_10_history_audit.json)、[完成后的保护核对](../../../data/diagnostics/task5_2_10_preservation.json)。没有库写入，无必要迁移，也未用备份恢复来回滚记录。

## 7. 实际测试

先观察20项新增功能测试失败，再实现分类；单次入口等新增测试也先失败后修复。SSL编号及HTTP200+失败envelope误判均增加回归后修复。

- 相关离线回归：**99 passed**。
- 最终完整回归：**515 passed、0 failed、0 error、0 skipped**，控制台187.37秒（原480+新35）。
- compileall及原CLI --help：通过。
- 当前专用preflight/prepare/verify：实际运行，无HTTP/库写入。

测试进程显式阻断socket connect/create_connection和Requests HTTPAdapter.send，HTTP200/错误皆为标记synthetic的临时fixture，独立JSON账本/临时库不进正式数据。结果只证明离线功能，不把mock200写作连通恢复。

[相关XML](../../../data/diagnostics/task5_2_10_related_tests.xml)、[完整XML](../../../data/diagnostics/task5_2_10_final_tests.xml)。

## 8. 后续最小恢复方案

当前**不具备重新执行三任务的条件**。先由公司确认一个允许出站HTTPS的执行环境，例如公司批准的本地终端/执行主机；保持相同虚拟环境、工作目录、TLS与代理/CA安全策略。不能在当前沙箱手动清除禁网标志或另换通道试探。

在获准环境先运行以下离线命令，不发请求：

~~~powershell
.\.venv\Scripts\python.exe scripts\task5_2_10_network_trial.py preflight
.\.venv\Scripts\python.exe scripts\task5_2_10_network_trial.py verify
~~~

确认环境与实际出站许可后，建议另行明确授权一次相同B Metadata GET（1尝试、0重试、0其他操作）。使用新的独立授权/执行记录及有界入口，不复用Task5.2.9的17次，不删除旧claim，不覆盖或直接自动消费本轮未执行计划；过期计划不能被当成恢复授权。仅缺少禁网标志并不证明已获网络许可，专用入口还要求明确确认执行环境权限，该确认不能覆盖禁止声明。

HTTP200+官方ID/九字段/版本合法后才认定Metadata连通通过。若仍失败，按新安全分类保存证据再定向处理：DNS核查获准解析，proxy核查公司代理，typed TLS核查批准CA，连接/读取超时核查相应阶段；unknown不猜根因，也不发第二次。只在连通和结构通过后另行批准最新版本三任务采集；本轮不启动它。

附加检查：git diff --check报告既有README.md:273行EOF多余空行；该文件与本轮基线字节相同，未作无关修复。当前任务9个Python文件及两份报告的独立行尾空白/报告链接检查通过。此项原有仓库格式问题不报告为已修复或全仓diff检查通过。
