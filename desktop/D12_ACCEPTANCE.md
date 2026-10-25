# D12 统一实施与验收报告

2026-10-23。**ACRA接收桥、原审批/Worker事务和Windows合成隔离闭环通过；新的真实ACRA获取/业务入库未验证。技术就绪结论仍为 PENDING_PROTOCOL_CONFIRMATION_AND_OWNER_APPROVAL，can_execute=false。** 本轮没有外部请求、收费、正式写入、历史授权复用或真实Sales/CRM准入。完成后停止，不提交commit或自动采集。

## 实施结果

1. 实现 `acra_reception.py`：受控六步结果→metadata/dataset/schema/版本/SSIC/完整性验证→只含许可投影的不可变管理seal。原管理服务提供UUID、幂等、事务审计和原key查询；不是复制历史7条ACRA制造新采集。无公共文件上传或通用HTTP接口。
2. 新封闭 `ReceivedAcraProvider/ReceivedAcraRegistry` 复用原PublicationService、M3配置/独立审批和Worker。原 `AcraProvider/OfflineAcraTransport` 没有改写，也没有开放真实transport。
3. 复用M1候选/观察与BusinessIngress事务，新增仅用于新空隔离库的来源模式锁。测试明确synthetic_test、business_ingested=false；同版本内容重复不造观察，同版本冲突拒绝，新版本保留历史。未知提交保持锁定，已提交目标用原执行回执恢复。
4. 新只读API及Rust枚举 `acra_reception` 接线至原来源页面；显示来源/版本、封存验证、许可、Worker状态、目标提交及新增/更新/重复数量。原列表、详情、运行日志可回读，测试与历史真实/新封存来源有独立标签。外部采集按钮保持disabled。
5. 既有Filtered Download客户端定向加固：所有文件必须由本次poll签发，真实文件会话不继承API凭据/cookies/密钥头/环境认证，继续TLS校验、零重试、禁止跳转。原request reserve/finish继续权威。

具体接口、权利、事务和存储说明见 [ACRA接收桥技术说明](../docs/d12/ACRA_RECEPTION.md)。没有新增平行业务库、Worker、身份或授权签发系统。

## 验收证据与边界

| 检查 | 实际结果 |
|---|---|
| 核心受影响回归 | `evidence/d12/targeted-final.txt`：32 passed，覆盖接收/批准/Worker/API、D8事务兼容和原transport拒绝；没有重复D1—D11全量测试 |
| 接收回执与版本 | `receipt-version-tests.txt`：2 passed；到期后原接收key只读恢复、同版本冲突拒绝、新版本保留旧观察 |
| 批准边界 | `authority-tests-final.txt`：4 passed；六回执不能用1/5额度、当前窗口到期及行业范围不符拒绝，6额度有效谓词通过。使用伪批准字典，没有真实source seal或业务授权 |
| 客户端安全 | `transport-tests-final.txt`：20 passed；新的委托/凭据隔离、原客户端边界及原Provider协议链路；全部HTTP为本地替身 |
| Windows debug构建 | `build.txt`：TS/Vite与Tauri debug/no-bundle成功；既有大chunk警告未阻断。无安装器、签名、macOS或部署 |
| Rust | `rust-tests-final.txt`：33 passed，含新增枚举固定只读、任意覆盖拒绝。首次链接器Temp错误留在`rust-tests.txt`，复用项目链接临时目录后解决，没有降低系统策略 |
| 原生核心流程 | `e2e-initial.json` + `e2e.json`：真实EXE/WebView2→固定Rust→Python/API/Worker；研究员申请、管理员独立批准、发布/交接、手动触发、目标提交、列表/详情/来源证据、EXE/API/Worker重启回读、权限/任意枚举拒绝、CRM准入拒绝；10项明确检查true，无页面JS异常 |
| 原生失败与恢复 | `attempt-2026-10-23T07-49-09-012Z.json`保留：测试脚本在来源准备Tab查找主Tab按钮超时。修正Tab选择后用原request_id继续，没有重新创建申请或盲目重复写入；安全修复后尾部仅回读原已提交ID，不重放审批/触发 |
| 数据完整性 | `integrity.json`：正式三库、原D10工作区7库、原D10/D11证据与防重试记录匹配阶段前哈希；原模板74文件/26截图匹配保护基准。新D12库单独检查，不改写旧资料 |
| 覆盖 | 更新唯一`docs/coverage/features.json`，由生成器输出矩阵，Render与无参数门禁日志为`coverage-render.txt`和`coverage-check.txt`；不是生产或真实采集许可 |

上述测试记录含针对性补验和重叠，不相加当作独立业务覆盖率。原生正向数据为1条明确合成ACRA格式样本；目标提交1、重复0、新观察更新0，business_ingested=false。同版本重复/冲突/新版本、回滚、未知事务、原intent恢复由针对性后端测试分别验证，不借原生总完成标志声称全部动作都有原生正向证据。

原生工作区 `0a5b5ed2-edfb-43e7-9c0f-fb2912e0efed`，封存ID `2acdfdc7-df86-478d-89cd-a2ee9b54a5cb`。样本来自新增固定synthetic fixture，不是正式7条历史ACRA，也不是新外部获取。公司主档未创建，Sales仍pending。截图在 `evidence/d12/screenshots/`；首次/修复后JSON、失败日志与D10/D11历史保留。

开发EXE：`artifacts/windows/verdantrock-desktop-d12.exe`；SHA256 `a370b4a7240640fe77de770c8fb64f0e779310b2f4053d6635618b650d66a8fc`。Python服务为独立工作区源码；后续接收批准/下载安全修复不改变EXE。原生提交证据与修复后的原回执查询分开保存；代码许可指纹变化会使旧fixture发布快照失效，新执行必须按原门禁重新审批，不能后台改版本绕过。现有原提交数据仍可回读。

## 独立审查处理

一次独立只读审查提出两项Important，均已修复：固定6份回执必须有足够的总/日额度；真实捕获批准在封存及每次提交重检时仍须有效，不能靠另一个Worker处理批准绕过到期。原已提交回执查询保持独立。新增批准谓词先失败后通过；没有新的独立完整分支复审，也不把静态审查当运行证据。

自身客户端复核另补了poll委托与凭据隔离测试/修复。失败和RED记录保留。没有以关闭权限、扩大grant或修改synthetic/production标志换取通过。

## 下一次申请核对

原 `evidence/d11/next-trial-proposal.json`保持原文与SHA不变；审核副本为 `evidence/d12/next-trial-proposal-reviewed.json`。保留 SG、ACRA C、primary SSIC2025=23951、Local Company、最多6GET/1poll、CSV2MiB/总3MiB/10行、0 USD、无重试/跳转/扩大范围、隔离内部用途，无CRM/Sales/生产写入。

本地客户端确实使用GET+JSON body，但本轮不联网，**无法确认当前正式远端协议仍一致**。不同HTTP方法、备用源或增加政策/状态请求都不能自行替换进这份申请。下载URL只认官方poll本次签发且通过现有允许来源校验的单个URL；签名参数不落日志，不转发API凭据。

接收端已有完整验证与封存/处理路径；真实捕获端还需将申请的六步持久账本、实际响应哈希、合法身份/当期政策、每请求30秒及总体270秒硬截止和总响应预算装配到受批宿主。当前客户端的socket超时与离线接收校验，不能冒充这个完整真实执行器。取得真实资料和许可后，仍须独立封存审核、配置/Worker审批，不能从状态页面一键开放。

因此未标记READY_PENDING_OWNER_APPROVAL，更未改can_execute为true。新真实资料的Provider适配、业务候选提交及Windows真实回读仍未取得证据。旧D8源绑定工作区不自动迁移；现有模式只初始化新空隔离目标，历史资料合流需审查原绑定和同来源版本，不重封旧资料宣称新采集。

## 新加坡第二来源

结合原权威存储/配置/许可记录和本地资产检查，仍没有来源、版本、许可、SHA均可确认的SG OSM小包。27条MY历史OSM与5条MY Overture不作为SG样本；SG行政边界只是几何，不是地点包。未进行全盘搜索或新下载。

资产定位建议：优先负责人已有的合法供应方/自有导出小包，先补实际源URL、对象快照版本、下载/提取时间、文件SHA和ODbL许可/署名；新加坡覆盖和目标bbox需可核验。PBF遵循现有32MiB解析上限，投影样本最多20，不能伪造Overpass wire hash，PBF到受审Provider的桥仍是旧问题。当前URL/version/SHA均未知，审核副本明确null；无合格文件时不阻塞ACRA，也不虚构资产。

## 功能覆盖、遗留及运行

新增 `SOURCE-ACRA-RECEPTION`，后端/只读UI接线、synthetic原生证据、真实采集和生产权限分别记录。`WORKER-RETAINED-INGRESS`、`SOURCE-SG-OSM-TRIAL`保持原证据范围；新增来源/Worker状态不提升旧采集、质量或生产状态。控件只读刷新、导航和禁用执行分别标记，不手改生成矩阵。

唯一台账 `docs/d6/issues.json`保留全部旧项。接收桥本地子问题关闭，D11合并问题的PBF/真实准入余项保留；当前协议、真实捕获装配、合法样本/真实业务验收、旧源绑定合流仍登记未解决。D10超时历史不重新调查、不重试。五导航/22页结构由扫描检查，本轮不宣称逐页原生重测。

本机运行：`./desktop/scripts/launch-d12.ps1 -Role admin`，在已有工作区中选择上述D12测试工作区。HMR使用 `-Dev -WorkspaceId 0a5b5ed2-edfb-43e7-9c0f-fb2912e0efed`；现有管理器取得合法新开发会话，不延长旧凭证，关闭EXE不停止共享后台，通过管理器只停止所属进程。`scripts/d12_prepare.py`只用于一次新fixture准备，不要为日常恢复重复建库。Release和正式身份继续待批准。

下一步限于审阅并处理台账中的最小捕获装配/协议核验条件；不自动开始新采集或其他业务阶段。
