# D11 统一实施与验收报告

2026-10-23。**故障反馈与本地修复通过；新的真实来源获取及入库仍未通过。** 本轮没有任何新外部请求，包括政策网页、DNS/TCP探测和收费接口；没有复用D10授权。阶段完成后停止，等待审阅，不自动采集或提交commit。

## 1. D10超时：能够证明的范围

原始证据为 `evidence/d10_trial/{intent,attempt-consumed,request-result,integrity}.json`，原报告 `D10_REAL_TRIAL_RESULT.md` 保留。D11开始时的哈希见 `evidence/d11/before.json`，结束核验见 `evidence/d11/integrity.json`；没有清除、重建或改写防重试记录。

| 分类 | 结论与依据 |
|---|---|
| 确认事实 | 原批准窗口UTC05:17:31.166251至06:17:31.166251；本机13:17至14:17。父进程启动后约1.42秒，于05:17:32.584180独占写入attempt-consumed，再进入HTTPS流程。尝试1次，父进程35秒总体截止并终止自有子进程。 |
| 确认事实 | 原捕获器在SSL上下文建立、DNS/TCP/TLS连接和发送之前消耗授权。原代码没有阶段日志，stdout/stderr被丢弃；因此消耗记录不能证明POST已经到达远端。 |
| 确认事实 | 没有可验证HTTP状态、响应体、响应字节/哈希或对象数量。`request_sent=unknown`、`objects=null`；不能解释为0条成功查询。没有投影包、来源授权、配置交接、Worker执行或新入库。 |
| 有代码依据的诊断缺口 | 子进程socket超时34秒，父进程35秒还包含启动开销；实际剩余约33.58秒，父进程可能先杀进程，来不及保存socket异常。这解释了诊断信息为什么丢失，**不是网络超时根因**。 |
| 不能证明 | DNS失败、TCP不可达、TLS/证书失败、发送阻塞、公共实例排队/限流、远端计算、响应读取具体哪一步超时。没有证据判定Overpass宕机、SG无对象或查询错误。 |

`evidence/d11/local-network-config.json` 只记录**当前**本机代理开关和信任库：四个代理环境变量均未设置，WinINET代理/PAC开关未启用，默认CA数量44。没有输出代理地址或凭据，也没有连网验证。这不能证明D10时环境相同，不能证明端点TLS/网络正常，不能据此断言缺少代理就是根因。

固定查询SHA256仍为 `c78a0e401a21b98bc4a852b075a47043760477c7105ab417645ed043110d5b0b`，SG bbox仍为 `[103.72613079999996,1.3299808999999998,103.75632602499996,1.3475897624999997]`。授权消费与时间过期独立；即使原窗口尚未结束，也不可重试。

## 2. 已落实的代码修复

- 新增 `src/verdantrock_leads/lead_collection/trial_status.py`：只读固定历史提案与四份持久回执，分别校验SHA256、文件类型/大小/链接、查询摘要及bbox一致性。不是新授权账本，不接收Renderer路径。原提案的待批准字段由真实已消耗状态覆盖；不使用当前可变配置重新拼接旧请求。
- 复用 `GET /v1/experience/osm-trial`、原生固定 `osm_trial` 枚举及SG/`tasks_read`。缺失或篡改历史证据返回503 `trial_evidence_unavailable`，不回退成新提案；未认证401、readonly403、任意URL参数422保持有效。
- 原数据来源管理 → “真实多来源准备”页面，显示“已超时停止”、1次、35秒、可能已发送/响应未知、授权已消耗、无包、Worker未执行、本次新增入库0、需要新的独立授权。重试按钮disabled且没有执行handler。这个0只表示D10新增入库，不表示OSM全库没有记录。保留原表格、导航、布局及详情展开。
- 更新来源准备排序的真实前提和端点：ACRA新观察尚缺受控接收桥；OSM离线资产尚未确定，删除旧的可立即下载暗示。没有授予网络执行权限。
- `scripts/d10_trial_once.py` **仅增加未来阶段诊断**：DNS/TCP开始、TCP建立、TLS开始/完成、发送返回、响应头、读取和投影等固定阶段及时间戳，append+fsync；不记录请求内容、业务字段、代理或密钥。超时保存最后阶段，不改变固定端点、查询、消费fence、无重试及35秒硬截止。原修改前源码保存在 `evidence/d11/capture-before.py`。D11没有执行捕获器，**没有为过去补造阶段日志**，未来真实网络诊断尚未经实测。
- `scripts/d11_readonly_api.py` 仅启动本轮固定D10工作区的API，不启动Worker；宿主 `read_only_mode=True` 先于业务路由统一拒绝非GET。保留真实服务端身份/RBAC及非loopback网络禁用保护。旧配置即使允许写入，也不能影响本轮只读验收。合法新fixture会话通过原challenge/login取得，没有延长旧凭证。

## 3. 替代来源比较与推荐

以下依据**现有代码、配置、历史许可和本地资产**，不是D11新联网核验。没有取得当前远端版本、资产大小、政策或报价；已存在适配器不等于新使用许可。

| 路线 | 实际可用程度 | 最小技术工作量与准入 | 预算/限制 |
|---|---|---|---|
| ACRA C新观察 | 7条SG历史真实登记资料及原隔离业务入库已验证；不能冒充新采集 | 现有FilteredDownloadClient含metadata/initiate/poll/版本重检/CSV及请求账本；新增有界接收并封存新观察到现有Provider协议。`AcraProvider`仍只接受`OfflineAcraTransport`，不得改标志绕过。当前政策、schema、字段与实际grant重新核验 | 建议硬上限0 USD，最多6请求/CSV2MiB/10行；不是可用性保证。当前只允许company_name业务投影，不自动扩大UEN/地址等用途 |
| 合法SG OSM小离线包 | 已检查的权威存储/资产登记没有可准入SG包；27条历史OSM为MY | 已有PBF解析器、国家多边形/地区过滤、行业标签、来源manifest及哈希；还缺真实SG资产URL/版本/许可/SHA和PBF→受审Provider包桥。manifest声明+哈希不能证明供应方可信 | 现有解析上限32MiB、默认100k primitives/30秒/256MiB RSS；不是已存在文件的实际大小。ODbL独立存储，不盲目下载大区域包 |
| Overture官方区域Parquet | 5条历史记录为MY，版本2026-09-23.1；不是SG第二来源，旧字段/观察版本绑定有阻碍 | 已有VerifiedRegionalParquet/locator，需明确官方part文件、release、空间范围、哈希和字段权利；没有当期资产/空间索引可用性证明 | 控制样本≤2MiB、最多20输出；不能以此声称官方全球文件本来就这么小，不进行全球盲下载 |
| Google Places | 既有代码与历史Place ID资产可检查，SG当前未获准；配置禁用、路由能力未开放 | 需合法project/key/billing/配额、SG配置、当期条款和字段保存许可；现有最保守范围为IDs-only，不能把名称/联系方式直接写CRM | 本地2026-10-09估值：IDs-only 0、TextSearch Pro约0.032美元/次、Enterprise约0.035、Details Pro约0.017；**不是当前官方报价**。本轮未产生费用、不启用 |
| 本地已有企业/地点资料 | SG ACRA7可在原许可范围重放；Overture5及OSM27为MY。未发现权威路径中其他已批准SG地点包 | 可复用现有历史查询/回执验证；无法解决新来源获取。未扫描用户整个磁盘，不能宣称本机不存在任何资料 | 0请求/0费用；重放不得计为新观察，不自动确认工厂、主体关系或Sales |

**建议优先ACRA最小新观察路线**，因为其权威企业登记→现有业务候选路径最短；先补齐受控接收桥再申请新窗口。它只能推进登记业务数据，不能替代“SG第二个独立地点来源”目标。如果负责人能提供来源明确、许可及哈希可核验的SG小离线包，则OSM离线路线可提前，避免再次依赖公共Overpass；没有该资产时不虚构下载URL或小文件哈希。Overture定位长期阻碍不再阻塞其他路线。中国、高德或其他登记来源没有新增准入。

## 4. 入库剩余最小条件

现有Provider DTO、审批、事务、幂等、回执、RBAC、RightsGrant、独立ODbL分区、查询和原生桥继续复用，没有建立第二套Worker/数据库。

1. **取得合格真实输入**：受单独批准的有界采集，或身份/版本/hash/许可可核验的SG本地包。当前没有。
2. **新ACRA观察的接收桥**：有界接收→真实schema/版本验证→不可变source observation→原Provider/Worker。不能把旧7条复制成新观察，不能将现有offline类型限制放宽成任意网络transport；技术门禁仍未完成。
3. **PBF替代桥**：现有PBF Candidate不能直接伪装为D10 HTTP投影包；需要保留真实文件hash/provenance和坐标语义，复用原人工许可/配置审核。普通PBF不能提供不存在的Overpass wire hash。
4. **实际权利及独立审批**：每记录国家、字段、用途、有效期及来源版本绑定；有公开ODbL不代表统一候选/商业使用已获准。OSM保留独立数据处理；关系另需association许可。Worker完成与目标事务成功分别显示。
5. **真实提交证据**：使用原key查不确定回执，已提交ID经Tauri查询与重启回读。现在只有故障回执的重启验证，没有新的真实数据提交可供验收。

旧 `D10-ODBL-CLI` 入口白名单兼容问题保留：新ODbL目标有额外事务表，旧CLI不应通用save绕过。现有受控HTTP查询不是该旧CLI已修好的证据；它不阻断本轮故障状态修复。

## 5. 下一次试运行的待批准申请

完整有界申请为 `evidence/d11/next-trial-proposal.json`，状态 **PENDING_TECHNICAL_GATE_AND_OWNER_APPROVAL / can_execute=false**。不是执行授权，也没有安装一小时窗口。

拟限 **SG、ACRA C、primary SSIC 2025=23951、Local Company**；最多6个GET：当前官方许可、固定dataset metadata、initiate-download、poll-download一次、metadata版本重检、仅该官方poll签发且通过既有来源校验的单个CSV。两个Filtered Download GET携带相同固定JSON body，与现有客户端一致，实际接口语义仍需获准执行时确认；不自动切换HTTP方法。具体URL、9列和过滤条件已写入JSON。CSV动态URL尚未取得，申请明确委托范围为现有 `validate_download_url` 的官方/受委托S3/CloudFront规则，不能人工指定任意URL、跟随跳转或转发API密钥；不接受此委托时应在下载前停止等待精确资产批准。

上限：CSV2MiB/10行，总响应3MiB，每请求30秒硬截止、合计270秒（含至少12.1秒间隔），0 USD，不开启收费/新key；不自动重试，不第二次poll，不切备用源/数据集。取得当前合法凭据有额外条件时必须另批，缺失即停。许可不确认、HTTP/TLS失败、poll未就绪、版本变化、空结果、超限或未知提交均停止。仅保存既有grant允许的company_name及必要身份/版本/证据引用，最长30天或grant到期，以先到为准；其余未经许可字段不落业务库。不做Sales、CRM、正式库写入或自动关系确认。

**必须先完成第4节接收桥安全审查，再由负责人独立批准，之后才开启新窗口。** 同版本记录只算重复，不制造新观察。若批准申请政策/返回URL规则不被认可，可改为提供合法离线文件，但需补齐实际资产URL/版本/SHA；JSON中OSM替代项这些值为null，当前不可执行。

成功验收采用同一隔离工作区真实Worker→事务回执→Tauri列表/详情/来源审计→停止所属服务→重启原工作区回读已提交ID；断网/超时不盲目重发。不存在新数据时只能报告失败/重复，不要求造出正向结果。

## 6. 本轮Windows及针对性证据

| 检查 | 本轮结果与证据 |
|---|---|
| Python回执/篡改/缺失503/权限/诊断/旧捕获安全边界 | `evidence/d11/targeted-final.txt`：17 passed；`readiness-tests.txt`：既有来源准备6 passed。均非真实采集成功证据 |
| Windows开发构建 | `evidence/d11/build.txt`：TS/Vite与Tauri debug/no-bundle成功；原有chunk体积警告非阻断，未制作安装器 |
| 原生执行 | `evidence/d11/e2e.json`：8个具体检查true、completed=true；真实EXE/WebView2→固定Rust→Python。故障显示、禁用重试、刷新、readonly拒绝、固定枚举、API所有非GET拒绝、EXE/API重启回执保留；无页面JS异常。无Worker/真实采集，数据写入路径没有重跑 |
| 运行截图 | `evidence/d11/screenshots/real-timeout-receipt.png` 与 `timeout-after-restart.png`；初次复验文件另存initial，不覆盖原D10证据 |
| 开发EXE | `artifacts/windows/verdantrock-desktop-d11.exe`；SHA256 `017ee8b1a8c03049eff8dee5a6b82ca81be1e1af21fb749a431b52de16108293`，保留旧EXE，不是正式发行 |
| 数据保护 | `evidence/d11/integrity.json`：正式三库与D10副本6个业务库哈希不变，10库readonly integrity_check均ok；management仅合法fixture新会话变化。D10五份原始JSON哈希不变，原模板74文件/26截图不变，无正式WAL/journal |
| 审查 | 一次独立代码审查提出只读宿主和历史提案绑定两项，均已修复并复查关闭。没有把审查当运行证据 |
| 覆盖门禁 | 更新唯一 `docs/coverage/features.json`，生成矩阵；Render后再执行无参数门禁，实际日志见 `evidence/d11/coverage-render.txt`、`coverage-check.txt`。通过只表示记录/变更审查一致，不代表真实采集或生产授权 |

本轮只复验来源状态及受影响安全路径，不重复D1—D10、CRM/研发、全部页面截图或27050历史副本的全量检查。五主导航/22页结构由覆盖扫描核对，不宣称本轮逐页原生重测。

受影响功能ID：`SOURCE-SG-OSM-TRIAL`（真实已消耗回执已原生接线）、`SOURCE-SG-OSM-CAPTURE`（仅未来诊断本地测试，实际采集仍失败）、`SOURCE-DIAGNOSTICS`（准备条件准确化）；`SOURCE-ACRA`、`SOURCE-OSM`、`SOURCE-GOOGLE`及其他来源功能保持原缺口，不借状态读取提升其采集/入库等级。

## 7. 本机查看与停止

固定D10工作区 `9bb9baac-ea99-49d5-bf5a-73ed8f400d63` 继续保留。仅需查看时，项目终端生成一个新UUID，运行：

```powershell
$d11Run = [guid]::NewGuid().ToString()
./.venv/Scripts/python.exe scripts/d11_readonly_api.py prepare --run $d11Run
./.venv/Scripts/python.exe scripts/d11_readonly_api.py serve --run $d11Run
```

第二终端设置 `VERDANTROCK_DEV_ROOT` 为项目绝对路径、`VERDANTROCK_DEV_ROLE=admin`、`VERDANTROCK_D13_CONFIG` 为 `data/test_tmp/d1_3_9bb9baac-ea99-49d5-bf5a-73ed8f400d63_d11_admin/desktop-connection.json` 的绝对路径，然后启动上述D11 EXE；不要运行D10捕获脚本。若共享后台正在使用该工作区，prepare拒绝，不代停共享进程。结束时关闭自己的EXE，并在prepare输出的本次 `api.stop` 路径写入停止标记，仅停止该自有API。自动针对性原生复验入口为 `desktop/scripts/verify-d11.mjs`，使用本机已有Playwright依赖。

## 8. 遗留与阶段结论

UI误导和证据读取缺口关闭；未来分阶段诊断代码已实现并经本地测试，**过去网络根因依旧不可证，未来真实诊断未实测**。新SG地点包、PBF接收桥、ACRA新观察接收桥、当期官方政策与实际授权、真实Worker入库/重启及可靠跨来源关系仍未完成，记录在唯一 `docs/d6/issues.json`，不删除D6—D10历史项。

本轮没有新来源资料、Sales资格或生产权限，不能宣布SG第二来源业务通过。Release、正式SSO、macOS、安装器、签名、更新和生产部署仍延期。后续只在审阅决定后，优先补齐上述最小技术门禁，再申请精确来源授权。
