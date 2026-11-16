# D9 统一实施与 Windows 隔离验收

日期：2026-10-22。结论：**有限通过：历史真实 ACRA 的 Worker 业务入库闭环通过；Overture/OSM 真实历史 DTO 适配及准入阻断通过，尚未形成真实新加坡第二来源的业务入库/交叉确认。** 新联网采集、收费调用及生产写入均未执行、未授权。

## 实施结果与真实来源边界

| 来源/能力 | 本轮完成与证据 | 尚未完成 |
|---|---|---|
| ACRA | 复用 D8 引擎，在唯一新 D9 验收工作区完成真实桌面申请→独立审批→发布校验→批准→暂停计划→交接→手动触发→Worker→原 M1 候选事务→查询/证据/批次→重启原回执。7条历史真实资料可适配，精确C分片 primary23951选择2条 | 历史资料离线重放，不是新采集；无生产库写入、工厂认定或Sales批准 |
| Overture | 5条真实历史记录适配到现有 ProviderRecord/Batch；保留原身份、release、观察时间、CDLA逐记录元数据与证据引用；原始字段保留在内存 Candidate 上下文，许可字段投影为空 | 全部为MY、release 2026-09-23.1；5条企业字段均晚于来源观察时间，不能声称字段属于该来源版本；当前 map/RightsGrant/关联用途准入未完成，未接入真实地图 Worker 业务提交 |
| OSM | 27条真实历史记录适配到同一协议；保留 source ID、对象版本1/2/3/5/6/8、观测时间与ODbL归属，有限输入/输出和内存检查 | 全部为MY，没有历史SG点；保留独立ODbL存储，通用HTTP字段、商业派生关系及中央导入不开放；真实地图 Worker 交接保持拒绝 |
| Google Places | 检查现有字段掩码、ID保存硬上限、分页和预算账本；界面提供一页IDs-only准备方案，未调用凭据/传输 | 无新请求、无项目额度/实时价格验证；费用只是本地代码口径，不保证免费，不签发执行权 |

`source-audit.json` 是对原正式库的只读审查及内存适配摘要，没有复制未授权字段到新业务候选或报告。所有地图 DTO `synthetic=false` 只表示历史真实来源；另有 `retained_local_pending_admission`、`business_admission_missing`、空 fields/geometry/destinations，**真实不等于可使用**。它们不能靠修改synthetic标识进入D7测试分区或ACRA业务入库路径。

新模块 `retained_places.py` 没有网络传输、权限签发、通用文件接口或平行持久化引擎。它复用原 Candidate 和 Provider 协议；不重复开发 D7/D8 事务。新观察、旧版本更新和地图真实业务持久化仍须在原许可/版本证据齐备后按来源补准入，不承诺目前能直接启用。

## 跨来源核验与桌面差异补齐

复用原名称标准化、相似度算法、RelationshipService、ReviewItem/ReviewAction、幂等、If-Match、独立证据与撤销机制。新增的评估仅读取**当前国家、字段显示和关联用途均允许**的投影，不能先匹配被限制的名称或ODbL标签再把结果当作HTTP统计。

- 同名只返回 `pending_review`，不创建关系；允许使用的登记编号冲突返回 `conflict`。同址不自动合并，法人/地点/工厂/客户状态分开。
- 已存关系检查原 RelationshipPermission 和双方 source_versions；失效保留 recorded_status，当前显示 requires_recheck。来源整体撤权时，仅返回通用需重核，不泄露地点ID/字段，不改写旧审计。
- 建议和已存关系保留 synthetic/混合来源标识；fixture或混合输入不能被报告为真实交叉核验。具备许可的关系确认/撤销正向证据本轮来自隔离测试样本，不是这32条历史真实地图记录的成功匹配。
- 新加坡真实界面明确显示“尚未确认关联”；没有伪造第二来源或强制合并。

| 用户入口 | 本轮差异检查及结果 |
|---|---|
| 来源管理 | 原 live/Mock 页保留；新增“真实多来源准备”Tab，受当前员工国家范围限制。显示技术适配、准入原因、字段限制及最小批准提案；真实采集按钮禁用 |
| 线索列表/详情 | 复用已有provider/国家/行业/复核筛选、表格/Drawer、来源字段、批次和质量入口；真实ACRA字段与阻断字段准确。未获准地图字段不补Mock |
| 去重记录 | 新增“多来源交叉核验”和许可地点详情链接；现有关联申请、确认/拒绝/暂缓/撤销入口保留，缺既有许可引用或独立证据仍被后端拒绝 |
| Worker/预算 | 复用既有计划、运行、原回执、零请求账本和批次链接；未增加可绕过审批的执行按钮 |
| 地点/地图 | 复用当前国家地点查询、坐标校验和列表；无实际SG地图准入时显示空或受限，不启用未经批准的外部底图 |
| Mock/未接线 | 原模板演示仍明确Mock；Google内容采集、真实SG第二来源、E-teams正式推送、Sales和生产授权继续关闭，未接线能力不以Toast冒充成功 |

新增公开API仅两个固定只读操作：`GET /v1/experience/retained-sources?country_code=SG`（tasks_read/国家范围）和 `GET /v1/experience/cross-source/{id}`（read/候选国家/来源许可）。Rust仅新增对应两个封闭枚举；没有HTTP URL、Shell、任意路径、凭据或角色参数。193个旧操作的OpenAPI结构均未改变，DTO内部扩展不暴露未经许可的原始地图内容。

## Windows 与针对性验证

工作区：`3078ca80-8476-4c1c-b822-41707f007c39`。只新建这一个验收工作区，原因是保留D8数据/凭据/原回执完整；全部准备和审批服务复用D8，未新建配置系统或数据库权威。

开发 EXE：`desktop/artifacts/windows/verdantrock-desktop-d9.exe`，SHA256：`9df55462147e4493f13f9cd646e44b28fb58f41c336c8c543b064b4ddc3e06f5`。

| 检查 | 本轮证据与结果 |
|---|---|
| 原生桌面统一主流程 | `desktop/evidence/d9/e2e.json` completed=true；真实EXE/WebView2→Rust→localhost API→Worker，无请求Mock。11项具体check通过，pageErrors=[] |
| 实际提交 | 初始候选/观察/Company为0；现2候选、2来源观察、1事务回执、2批次链接，Company=0、CRM/研发为空、Sales pending。审计为原M1运行/回执/复核项；本轮没有新增人工复核决定（acra_actions=0） |
| 重启 | EXE/API/Worker实际重启，原执行 `7463553f-1953-5698-ab32-247eac74c15e` 回执完全一致，候选详情与批次重新读取成功 |
| 地图/关联 | 原生准备页显示未准入；关联页无伪造建议，真实采集按钮禁用；US国家403、非法UUID/额外URL参数原生拒绝；真实ACRA转CRM被Sales门禁拒绝 |
| 代码回归 | `tests-final.txt` 20项通过；随后 `cross-final.txt` 5项受影响关系测试通过，含新增撤权反例。两批有4项重叠，共21个不同用例；不能相加宣称25项 |
| 测试范围 | D9真实历史DTO、字段/来源/预算/合成门禁、许可优先匹配、国家与登记冲突、确认/幂等/撤销/版本/撤权；以及受影响D8真实Worker与D7两来源测试存储协议回归。确认正向使用明确隔离fixture，不算真实多源确认 |
| 构建 | `build-final.txt` TypeScript、Vite及Rust debug --no-bundle通过；原有>500k chunk警告保留，不扩大架构重构 |
| 数据保护 | `integrity.json`：正式三库、全部27,043个既有隔离数据库（含D8）、18个旧EXE、原模板74文件和26截图哈希不变；D9目标库integrity/FK通过，provider_usage=0；所属进程已停止 |
| 覆盖门禁 | `coverage-render.txt` / `coverage-check.txt`：先Render、再不带参数检查，生成矩阵无漂移；通过只代表映射/变化审查完整，不代表全部业务已完成 |

首次原生脚本停留在新增准备Tab而找不到原审批按钮，保留失败attempt/截图。脚本明确切回“真实来源管理”，从原申请继续，不重发已有写入。独立审查的汇总状态、合成标识及撤权状态问题均有失败反例再修复；本地读取前增加大小上限与链接检查。没有覆盖旧失败或历史通过证据。

本轮未重跑全部D1–D8、22页面/无关CRM研发、完整视觉截图或HMR测试。Workbuddy导航/22路由静态一致性沿用覆盖门禁；不能据此宣称本轮全部页面原生重测。无macOS、安装器、签名、SSO、自动更新或部署。

## 最小真实采集批准提案（尚未执行）

按当前**代码与本地证据**排序，不是实时服务可用性承诺：

1. **ACRA SG**：C数据集primary23951，官方当前代码的metadata/Filtered Download路线；最多6请求、2MiB响应、20行、费用上限0。仅原许可允许的company_name及内部受控来源身份/版本证据；版本、用途、保留规则须负责人明确批准。
2. **OSM SG**：负责人选定一个小bbox，现配置Overpass端点 `https://maps.mail.ru/osm/tools/overpass/api/interpreter`，最多1请求、2MiB、20条、费用0。该端点是当前配置服务，不宣称OSM基金会官方托管或现时可用；也可批准有明确版本/hash的官方区域离线包。仅独立ODbL保存提案，当前没有可向通用HTTP开放的字段。
3. **Overture SG**：官方桶 `https://overturemaps-us-west-2.s3.amazonaws.com/` 中精确release/asset/bbox/hash的受控区域样本，最多1次获批请求、2MiB、20行、费用0；有可靠区域定位和逐字段许可才执行。不得改为全球下载或用旧MY容器字段伪装新SG样本。可先提供来源字段绑定完备的合法离线包。
4. **Google Places SG**：`https://places.googleapis.com/v1/places:searchText`；一查询、一页、最多20ID、1请求、1MiB、retries=0；`places.id,nextPageToken`，费用上限0，只准Place ID保存。需单独核实项目/额度/当前条款和实际计费；代码旧估算不是免费授权。如预算0无法满足则保持关闭，不自动改为付费或请求Pro/联系人字段。

所有方案均需独立批准明确的国家/地区bbox、版本或资产、查询、用途、允许字段、保留规则、费用/请求/字节上限、隔离执行环境及有效窗口（建议一次运行、最长1小时）。缺批准/许可、端点/版本/跳转变化、超限、未知提交、无合法字段或代表样本完成即停止。`approval-proposal.json`及界面均can_execute=false，不含运行令牌。

## 剩余阻碍、功能覆盖与下一步

唯一台账仍是 `docs/d6/issues.json`，保留全部历史及D8分范围证据，追加D9记录。需要如实区分：

- **已实测业务闭环**：历史真实ACRA的隔离候选处理、查询/来源审计/重启；并非新观察。
- **已实测技术适配**：5条真实Overture、27条真实OSM DTO、原版本/证据/限制表达；没有宣称已获商业使用或当前Worker业务准入。
- **隔离fixture验证**：跨来源建议、冲突保留、独立证据确认、幂等/撤销及失效恢复；真实SG来源不能据此算作匹配。
- **未接线/阻断**：真实地图Worker业务提交需要可核验的原始字段与有效授权；SG第二来源样本、正式关联准入/地图底图、Google计费/内容权利等仍未完成。

更新 `features.json` 中现有 SOURCE-DIAGNOSTICS、LEAD-RELATION-READ、RELATION-*、WORKER-RETAINED-INGRESS及来源条目，不因适配代码存在就提升真实采集或生产状态。派生完整矩阵由工具重新生成，未手改。当前无需100%覆盖来制造第二来源成功。

下一阶段最小路线：优先批准一份来源字段绑定完备的SG代表样本（ACRA新观察或有明确逐字段用途的OSM/Overture包）；确认权利后才补对应真实地图Worker准入与目标事务，继而用独立证据完成一个真实关联。不要继续围绕这5条过时MY容器记录重复定位实验。

运行：项目根目录 `./desktop/scripts/launch-d9.ps1 -Role admin`，在工作区管理器选择上述D9工作区；身份过期使用管理器取得合法新fixture会话。`-Dev -WorkspaceId 3078ca80-8476-4c1c-b822-41707f007c39`沿用现有Vite/Tauri流程，本轮实测为独立EXE，不扩大HMR证据。

阶段结束后停止，等待负责人审阅，不自动开展真实联网或下一阶段。
