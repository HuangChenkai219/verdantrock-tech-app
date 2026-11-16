# 任务5.2.11｜联网执行环境确认与真实 Metadata 阶段性验收

日期：2026-10-15（Asia/Singapore）。遵守 Architecture Baseline v1.0 及 Accepted ADR-0001–0006；未改变架构原则、部署方式或授权/预算安全模型。

## 1. 验收结论

**当前环境确认和本机执行准备完成；真实Metadata连通性未验收，等待用户在合法联网的独立本机PowerShell执行一次。**

本轮Codex实际HTTP尝试 **0**。Python进程及由Codex启动的Windows PowerShell子进程均明确检测到 CODEX_SANDBOX_NETWORK_DISABLED=1，network_permission=prohibited。没有删改网络标志、升权联网、禁用TLS、修改代理/CA或切换网络出口；没有调用其他网站/Provider，也没有进行DNS/TCP探测。

Codex中的Windows进程仍属于受限执行通道，不能因程序名是PowerShell就视为用户独立终端。当前工具没有一个已确认许可的独立用户终端会话可直接控制；因此按用户指定的替代流程交付完整本机指南，而非再次模拟联网或持续重复离线回归。

## 2. 最终使用/待使用的执行环境

| 项目 | 本轮实际确认 |
|---|---|
| 执行通道 | Codex受限工具子进程；直接Python及子Windows PowerShell均受限 |
| 本机独立PowerShell | 尚未由用户执行，权限未验证；不是本轮真实联网通道 |
| Python | 项目.venv/Scripts/python.exe，3.14.5，base_prefix D:/Python |
| cwd / 虚拟环境 | 项目根目录 / 项目.venv；两子通道一致 |
| Windows PowerShell子进程 | 5.1.26100.9711，-NoProfile -NonInteractive，仅运行离线preflight |
| Requests / urllib3 / certifi | 2.34.2 / 2.8.0 / 2026.07.22；CA文件存在 |
| 声明的网络策略 | CODEX_SANDBOX_NETWORK_DISABLED=1；明确禁止 |
| 代理/自定义CA | 8个代理变量、3个CA变量在当前进程未设置；未改任何值 |
| TLS / 重试 / 跳转 | 继续verify=True / 0 / False；连接10秒、读取20秒 |
| 当前是否具备合法外网执行条件 | **否**；不存在可据此证明DNS/TCP/TLS远端健康的新证据 |

环境标志缺失也不自动等于允许：独立终端须由公司/设备策略确认出站HTTPS权限，再明确确认执行。指南与程序都不会通过 --environment-authorized 覆盖禁网声明。

安全离线快照：[Python预检](../../../data/diagnostics/task5_2_11_preflight.json)、[PowerShell预检](../../../data/diagnostics/task5_2_11_powershell_environment.json)。两者不保存密钥/代理值。默认工具PowerShell启动曾未及时返回，随后使用明确的Windows PowerShell -NoProfile完成纯离线审计；没有将工具启动问题认定为外网故障原因。

## 3. 本轮真实联网结果

| 指标 | 本轮结果 |
|---|---|
| 授权范围 | 仅ACRA B，d_3a3807c023c61ddfba947dc069eb53f2，官方Metadata GET，最多1次 |
| 真实HTTP尝试 | **0 / 1** |
| HTTP状态 / 新网络异常类别 | NULL / 未发生实际尝试；停止原因是环境策略prohibited，不是DNS/TLS错误 |
| 本次真实source_version | NULL，未获取，不以旧缓存版本代替 |
| 九字段真实校验 | 未执行；只有现有解析器的离线fixture测试 |
| Metadata连通性恢复 | **未证实，未通过真实验收** |
| 企业数据返回/筛选 | 未执行、数量未知，不能把网络未执行理解为返回0企业 |
| Initiate / Poll / CSV / 三任务批次 | 全部0 |
| 新增费用 | 本轮无请求，估算US$0；官方接口预计免费，未声称核对账户账单 |

任务5.2.9历史仍为首次版本发现失败：旧network_error没有原异常类型、errno或HTTP响应。底层根因仍unknown，当前禁网证据不能追溯证明历史一定是DNS、代理、防火墙或证书故障。此次不重开这些已完成的异常分类开发。

## 4. 复用与最小修改

未重写网络分类、Transport、Filtered Download、SSIC规则或UEN去重。

- 修改 [metadata_diagnostic.py](../../../src/verdantrock_leads/b2b_sources/acra/metadata_diagnostic.py)：既有单次诊断授权ID接受task5_2_10或task5_2_11前缀；new_authorization增加受限task选择，默认仍为5_2_10。固定B/GET/一次/24小时/独占claim/账本及全部环境保护保持不变。
- 新增 [task5_2_11_metadata_trial.py](../../../scripts/task5_2_11_metadata_trial.py)：薄CLI，复用既有executor/解析/预检，只允许preflight/prepare/execute/verify；固定本任务输出目录。新入口拒绝旧10授权、修改范围、过期计划与已claimed任务，不能切换数据集/目录或启动下载。
- 本任务preflight在明确禁网时返回2，便于PowerShell在prepare前停止；未发现禁网时仍只报告unconfirmed，必须独立确认网络权限。
- 新增 [test_task5_2_11_metadata_entry.py](../../../tests/test_task5_2_11_metadata_entry.py)：9项回归，覆盖新旧身份隔离、旧默认兼容、计划不覆盖、禁网、过期、不扩范围、单次回执及PowerShell退出码。
- 新增 [本机PowerShell完整指南](TASK5_2_11_LOCAL_POWERSHELL_GUIDE.md)：项目虚拟环境、新任务授权/执行、一次请求和只读核对；不需要API Key，不改安全配置。

入口输出不使用原异常字符串；网络/HTTP诊断继续使用5.2.10已验证的白名单分类。固定官方URL、最大65,536字节、10/20秒超时、无重试/跳转，企业永久存储关闭。

Windows PowerShell5.1的ConvertFrom-Json会拒绝包含HTTP_PROXY/http_proxy等大小写同名键的预检JSON，已通过离线执行观察到。指南不依赖该解析：显示JSON，使用程序退出码停止；未因此修改网络策略。一次代码编辑的字符串转义错误已在回归中发现并修正，最终验证无此错误。

## 5. 新独立授权与历史保护

**当前Codex没有prepare或execute本任务正式计划。** 预检和verify不创建正式授权、claim或调用。这样不会在禁网环境生成即将过期的可执行计划；用户按指南在获准终端确认权限后运行prepare，生成全新task5_2_11授权ID、execution_id、operation_id和request_id，再通过原executor在HTTP前持久化调用预留。

这些新记录固定存放 data/diagnostics/task5_2_11/。不读取或消费任务5.2.10未执行计划，不复用5.2.9剩余17次。计划24小时有效；已存在/过期/中断时停止，不删文件、改时间、换ID或重置claim。已预留但结果不明的调用保守视为消费一次，不能重试。

| 受保护数据 | 当前确认 |
|---|---|
| 正式企业 | 5，不变 |
| OSM要素 | 27，不变 |
| Google Place ID | 38，不变 |
| ACRA候选 | 3，不变 |
| 人工复核 / 字段证据 | 42 / 33，不变 |
| 独立核实计划 | 21项，不变 |
| 三库revision | 0007 / osm0001 / acra_batch0002，不变 |
| 三库integrity_check / FK错误 | 全部ok / 0 |
| 三库文件字节与所有表行哈希 | 本轮前后一致 |
| 旧5.2.9任务/授权/调用/claim | 全部保留；未重置、续跑、重绑定或标成功 |
| 旧5.2.10授权计划 | 字节不变，未消费 |
| 公司配置/凭据/预算/Accepted架构 | 未修改 |

保护基线包含286个既有文件；唯一预期改动为上述metadata_diagnostic.py，其余285个不变。保护核对不包含运行生成的缓存。无数据库结构变更或写入，不进行迁移、恢复或重建，不用恢复备份取得额度。

证据：[三库只读审计](../../../data/diagnostics/task5_2_11_history_audit.json)、[前后保护核对](../../../data/diagnostics/task5_2_11_preservation.json)。仅保存表计数/行哈希及安全状态，不输出企业或凭据原文。

## 6. 实际自动化验证

- 首轮7项新测试如预期失败：缺少新task参数/独立入口；完成最小实现后通过。
- PowerShell禁网预检退出码测试先失败（原为0），修正为2后通过。
- **最终相关回归44 passed，0失败/错误/跳过，2.96秒。** 范围：本任务9项 + 任务5.2.10两文件35项。见 [JUnit](../../../data/diagnostics/task5_2_11_tests.xml)。
- 测试使用临时目录和synthetic响应，并阻断socket及真实Requests HTTPAdapter发送。HTTP200 fixture只验证离线行为，不算真实请求或业务成功。
- 历史515项完整回归是任务5.2.10的既有结果，本轮没有重复运行整套515项，不将“515+9”冒称本轮全量通过。按用户要求只运行最小变更相关测试。
- Windows PowerShell5.1实际子进程运行新preflight返回2、prohibited，无prepare/claim/HTTP；新入口verify确认0请求、claimed=false、call/result=null。

## 7. 用户下一步与成功判据

按 [本机PowerShell完整指南](TASK5_2_11_LOCAL_POWERSHELL_GUIDE.md) 从开始菜单独立打开终端，确认合法HTTPS权限后复制完整命令块。该流程只执行一次Metadata，不自动继续任何采集；有禁网/代理CA政策不明确/已有标记时停止。当前聊天不能替您确认该独立终端的权限或代替实际执行。

真实通过必须取得：actual_requests=1、synthetic=false、HTTP200、metadata_connectivity_passed=true、正确B Dataset ID、真实source_version与九字段映射兼容，并有elapsed_seconds/response_bytes。错误时保留安全类别/字段，不发送第二次。

执行后回传程序安全输出或 result.json/call.json，以便追加真实验收章节；不要提供.env或原始响应。文件只有计划/claim而无结果时也先回传，不重新执行。

## 8. 是否可恢复B/A/C三任务

**当前不能认定已具备真实恢复条件。** 受限环境仍禁网，B Metadata未取得新响应；A/C也未在此任务执行。即使后续单次Metadata成功，也只说明该环境可连B并解析结构，不能自动消费旧批次额度；完整三任务仍需独立明确授权、当次版本发现/锁定及各分片结构校验。

本次到此停止。未开展其他分片、企业CSV、全国搜索、调度、云部署、桌面或泛微同步。

最终补充核对：两处生产Python文件编译通过；文档本地链接及代码块闭合检查通过。将指南完整命令块在当前受限Windows PowerShell5.1中执行，按预期在preflight之后以非零退出，未进入Read-Host/prepare/execute，本任务正式目录未创建。相关授权辅助源码严格只有前缀正则、可选task参数和ID构造三行变化；其余源码内容与本轮前一致。三库在该操作之后再次只读核对仍完全一致。


## 9. 2026-10-15追加：独立本机PowerShell真实联网最终验收（任务5.2.12归档）

**最终结论：任务5.2.11的B分片Metadata连通性及九字段结构验收通过。** 上述第1–8节保留为Codex离线准备时的历史阶段事实；本追加章节记录随后用户独立终端的真实结果，不改写历史失败或先前0请求事实。当前Codex环境没有为本次归档重新请求接口。

用户确认本次在独立Windows PowerShell、获准出站HTTPS的环境执行。已实际读取并核对 data/diagnostics/task5_2_11/ 的 authorization_plan.json、authorization.json、execution.json、claimed.json、call.json、result.json：四项身份ID相符，计划与正式授权一致，请求时间在授权有效期内。执行环境的独立性依据用户确认；回执本身并不提供操作系统进程链证明。

| 指标 | 真实文件证据 |
|---|---|
| authorization_id | acra_network_task5_2_11_191491c5-0581-4f94-8470-13c99b605b9e |
| execution_id | 9dc0d8ce-4a8e-4376-b8a6-b010bb61a4e8 |
| request_id | 6d05ace3-caef-4c2a-a39a-42be79b2420e |
| 开始时间（新加坡） | 2026-10-15T15:39:03.752487+08:00 |
| HTTP / actual_requests / synthetic | 200 / 1 / false |
| status / connectivity | metadata_validated / metadata_connectivity_passed=true |
| 响应字节 / 传输耗时 | 12,853 bytes / 1.364秒 |
| Dataset ID | d_3a3807c023c61ddfba947dc069eb53f2 |
| 验证版本 | 2026-10-14T17:16:54+08:00 |
| 九字段映射 | necessary_field_count=9，与9个实际映射一致 |
| Initiate / Poll / 企业CSV / 暂存 | 全部未执行；stored_enterprises=0 |
| 官方API费用估算 | US$0；没有账户账单核对证据 |

execution.json限定官方GET Metadata、TLS开启、无重试/重定向、最多一次；call.json仅含这一次metadata调用，HTTP200及字节/耗时与result.json一致。记录了9个必要原始列名与B专属c_*映射；uen和incorporation_date类型为null，保留unknown，不补造类型。

result.json本身未包含databases_modified键；未写企业库的结论另由stored_enterprises=0、只调用Metadata的执行计划，以及本轮三库全部表行哈希与任务5.2.11请求前快照完全一致共同支持。5条正式企业、27条OSM、38个Google ID、3条ACRA候选、42条复核、33条字段证据与21项核实计划保留。旧授权、历史失败、claimed及Scope Hash没有重置。本次仅追加文档，不修改六份真实回执或消费任何历史额度。

此成功只适用于该时间、该独立执行环境和B Metadata；不证明Codex禁网已解除，也不代表Filtered Download、A/C元数据、三任务企业获取、实际生产业务或销售资格已经通过。B版本是已验证的历史快照；下一批次仍须分别重新确认B/A/C当前元数据，按两阶段机制生成并锁定执行Scope Hash。

归档核对：[安全证据汇总](../../../data/diagnostics/task5_2_12_metadata_archive.json)。没有重跑5.2.11，新的三任务仅形成待审批计划，另见TASK5_2_12_ACCEPTANCE_REPORT.md。
