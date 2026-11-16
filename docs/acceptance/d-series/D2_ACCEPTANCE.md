# D2 客户管理｜统一实施与隔离验收报告

日期：2026-10-19。结论：**客户主档、联系人、跟进、商机、真实统计及导出生成已完成 Windows 隔离业务闭环；本阶段为部分通过，不能将双向关联正向原生验收或本机文件保存标记为全部通过。** 这两项缺口分别受来源准入和原生文件核对证据限制，见 [重要遗留问题](D2_OPEN_ISSUES.md)。未自动进入下一阶段。

## 架构与数据边界

审阅 Architecture Baseline v1.0、Accepted ADR-0001至0006、D1.5验收/遗留及唯一功能目录后，在原模块化后台新增独立 `src/verdantrock_crm`。它拥有Typed DTO、版本化初始迁移 `crm0001`、Repository/事务、业务服务和自身审计/回执，不导入M1 ORM或直接访问线索表。共享身份和来源许可通过注入的员工目录、source projection接口调用，由既有API组合根装配；不新增微服务，不更改Accepted ADR。

CRM仅在开发启动器显式创建的新 `data/test_tmp/d1_3_UUID/crm.sqlite3` 中工作。路径边界、schema与bound_path、文件身份、硬链接/符号链接/junction均检查；正式三库不作为CRM存储。正式存储与部署仍待决。关闭采集业务时，CRM服务仍可处理独立手工客户；只有可选线索关联依赖来源接口。客户不是法人、工厂或Sales资格批准的替代模型。

现有management服务提供真实员工UUID和开发会话，模板演示进入不提供API身份。本阶段服务端CRM权限：admin可管理国家范围内记录并分配负责人；sales只操作本人客户及其子记录；readonly可按国家读取，禁止写入/下载；researcher无CRM业务权限。跟进/商机负责人保守地继承客户主档负责人，客户转移时同一事务更新子记录、活动关联、版本与审计；暂不开发跨负责人团队共享权限。

## 已接业务与功能覆盖

| 功能ID / 页面 | 真实实现与入口 | 未扩大范围 |
|---|---|---|
| CRM-CUSTOMER / 客户档案 | 服务端生成UUID；新增/编辑、名称搜索、国家/行业分类/状态/负责人服务端筛选、详情Drawer、联系人新增/修改/移除与服务端联系人ID、负责人分配 | 主档country不可随意跨国变更；可靠注册标识按国家、trim/casefold阻止重复；相同名称不会自动合并。批量导入/分配、主要联系人专门标记、独立产品需求登记和地图尚未接线 |
| CRM-FOLLOW / 跟进管理 | 追加式跟进内容、发生时间、计划时间、沟通方式、负责人、下一步计划/时间及状态，客户筛选、当前批次列表与时间线 | 修正/完成通过追加记录留痕，不覆盖旧记录；日历是本批时间线，不是完整预约系统；不推送企业微信 |
| CRM-OPPS / 商机管理 | 创建/编辑、关联客户、币种与Decimal金额、预计成交时间、负责人、阶段/成交/流失理由、看板/表格和历史 | 关闭状态由后台校验，终态不能直接改回；无有效关闭理由拒绝保存；金额为预计值，不算收入。报价、样品流程、附件未接线 |
| CRM-ANALYSIS / 客户总览与分析 | 按国家与实际可访问记录计算客户/跟进/商机数量、行业类别/负责人分布、商机阶段数量和分币种金额 | 不合计不同币种；无汇率换算或概率加权；没有时间趋势、收入、转化率等数据时明确未接线/未知，不使用Workbuddy示例数 |
| CRM-EXPORT / 三类业务导出 | 当前国家、类型、客户范围、行数与字节上限、来源字段许可服务端检查，UTF-8 BOM、CSV转义/公式防护、生成记录和历史；下载前重新检查当前权限/来源权及回执 | 原生保存复用既有用户主动选择路径、create_new与回读哈希；**本轮没有完成预定文件独立核对及取消保存的完整证据，不能宣称本机保存验收通过** |
| CRM-HISTORY / CRM-RECEIPT | 客户/商机/导出审计入口；actor/key绑定的真实操作回执；持久化后回读，Idempotency-Key、If-Match、同事务审计 | sessionStorage只保存待确认操作号与类型，不存业务载荷；身份变化清除预览并阻止旧身份自动查新会话回执；未知结果保持锁定，不盲目重发 |
| CRM-LEAD-LINK / 线索数据库与客户详情 | 列表/详情“添加为客户”、后台准入与重复预览、明确确认后建立新客户或关联既有客户；独立关联实体、一线索一活动客户、多来源可关联同客户；双向深链/状态/来源及历史、理由+版本控制解除 | 当前原生历史7候选不合格，显示真实阻断，无受限预填；没有新增客户或改变原线索。正向新建/关联/多线索/解除只取得后端隔离fixture证据，**真实合格来源样本的原生完整双向跳转链尚未通过** |

五个客户页面均转为CRM API数据，保留原有导航、组件、CSS、卡片/Table/Drawer/Modal/Tabs/看板语言，没有引入新UI库。子菜单“演示数据”改为“隔离CRM”，其余未接线模块继续明确Mock或禁用，保留全部22页及原模板。原页面中若干演示控件不属于当前真实入口，矩阵分别登记历史模板与当前控件；不据路由数量宣称全部按钮有效。

## 双向关联的合规路径

新关联不是把M1记录改成客户。CRM只保存稳定线索ID、客户ID、当前active与历史审计，不修改原候选/复核/来源证据；解除只停用关联。客户人工维护字段不反向覆盖线索，线索更新也不自动覆盖客户主档。

既有服务新增只读 `LeadCollectionService.crm_projection`：在来源拥有者内复用当前RightsGrant目的/字段判断、ACRA行业/生产确认与独立Sales批准、Enrichment已有合法Sales字段投影；CRM导出另检查CSV使用权。只有当前许可字段可预填，原登记地址/联系方式/注册原始字段不能因关联自动导入。7候选当前未满足门禁，prefills为空；独立手动建档不自动复制这些字段。没有签发新来源许可或修改销售资格。

服务端预览把可靠标识候选与“仅名称相同”候选分开，员工明确确认才关联现有客户，不自动合并主体。可靠注册标识冲突在串行写事务中再次检查，即使已有客户对操作者不可见也只返回通用duplicate_customer，不泄露其资料。选择既有客户时，明确相冲突的可靠注册标识、或绕过已存在可靠匹配选择另一客户，均返回identity_conflict，不因勾选确认而放行。活动关联有独立lead_id唯一约束；并发、重复提交或审计失败不能造成部分创建。来源导入字段保留不可由客户端去掉的provenance/source_fields；后续读取、编辑、回执、导出/下载重新检查许可，权利失效或收窄时保持阻断。没有合格样本就不以fixture许可或名称相同替代实际准入。

## API、原生桥与验证

新增25项CRM公开操作，见 [离线OpenAPI快照](../../api/crm.v1.d2.openapi.json) 和生成的 [API_MAP](../platform/generated/API_MAP.md)：schema、员工目录；客户列表/创建/详情/编辑/历史；跟进列表/追加；商机列表/创建/详情/编辑/历史；统计；导出列表/创建/详情/历史/下载；本人操作回执；线索关联预览/创建/列表/解除。DTO拒绝额外actor/role/permission和客户端业务ID。所有写入先由既有会话认证，再由CRM服务执行RBAC/国家/负责人规则。

Rust增加且仅增加 `api_crm` 固定枚举能力；只有命名路由/方法、UUID/国家/排序和有界参数，没有通用HTTP、任意Shell或文件路径输入。写入需显式crm_writes开发配置，生产默认无服务。保存UI复用原受控系统对话框、只新建CSV与字节/哈希核对；文件字节不交给React，下载当前权利复验在路径选定之后。CSP未放宽。请求体64KiB、通用原生响应512KiB；CRM页面按384KiB实际消费条数续页，API JSON448KiB、CSV512KiB上限，超限不伪报completed。

| 验证 | 实际结果与证据 |
|---|---|
| Python针对性业务/API/原M3回归 | **57 passed**，含CRM35项、来源投影、原M3： [日志](../../../desktop/evidence/d2/backend-tests.log)。覆盖幂等、版本、国家/角色、可靠ID并发去重、字段权收窄、双向关联/解除、所有权转移、审计失败全事务回滚、CSV/分页字节边界。初次系统pytest临时根权限失败保留，改用工作区basetemp后通过 |
| 前端流程 | **48 passed**：[日志](../../../desktop/evidence/d2/frontend-tests.log)，其中CRM8项：未知结果原key查询、刷新恢复锁定、身份切换保护、错误回执不误报、存储失败禁写、本地保存未知不重新下载等。既有Review/Export/Config/Control测试保留 |
| Rust与构建 | **12 passed**：[日志](../../../desktop/evidence/d2/rust-tests-final.log)；最终Windows debug无bundle构建成功：[日志](../../../desktop/evidence/d2/windows-build-final.log)。575KiB前端chunk提示继续登记，不为消除提示改构建警告阈值 |
| 最终真实Windows原生主流程 | [e2e.json](../../../desktop/evidence/d2/e2e.json)：真实EXE→Rust→localhost API→隔离SQLite；手动客户/联系人→编辑回读→审计→重复注册标识拒绝→跟进→商机成交→统计→导出生成→提交后超时查询回执且只创建一次；国家403、readonly写403、缺失认证401；Review导出回归、22路由基础巡检，pageErrors=[] |
| 数据持久化独立核验 | [integrity.json](../../../desktop/evidence/d2/integrity.json)：2客户、1跟进、1商机、1导出，7项CRM审计及7份回执；活动线索关联0，符合当前7候选拒绝准入；存储的CSV哈希及公式防护独立匹配；5个隔离SQLite integrity/FK检查正常 |
| 正式数据及模板 | 正式三库哈希前后相同；历史7候选所有列、sales及原有历史记录不变；Workbuddy原74文件、26截图、9CSS指纹相同；未请求真实Provider；本次4个身份只在副本，无生产权限或新来源授权 |
| 原生保存未完成证据 | [预定文件核对失败](../../../desktop/evidence/d2/e2e-export-stage.json)、[后续保存核对记录](../../../desktop/evidence/d2/e2e-native-save-incomplete.json)及before-save-location/selector日志。最初返回后未找到预定目标文件，后续出现已有文件拒绝，自动化工具未稳定定位保存框；未覆盖已有文件，不将不完整结果写为成功。最终统一验收显式跳过该未获证据分支并保留缺口，`completed`只指报告所列主流程结束 |
| 覆盖持续同步 | `features.json`人工逐项映射后，由inventory/render生成矩阵；运行 `check-feature-coverage.ps1 -Render` 再无参数检查。结果见 [check-result.json](../../coverage/check-result.json)，通过仅表示覆盖目录与审查完整，不表示全功能或生产授权 |

截图为实际EXE WebView2的1440×900和1280×800状态，见 [screenshots](../../../desktop/evidence/d2/screenshots)。收尾对既有客户可靠标识矛盾增加拒绝分支，并对受影响后端重新回归；该分支的正向原生准入本来即未获证据，未重复未受影响的16项主流程。原生窗口工具曾捕获到非目标画面，未把该画面当CRM证据或据此输入。保留原失败及前一构建记录；最终验收使用新副本和最终EXE，没有盲重发未确认写入。页面巡检仅证明基础渲染和本轮关键交互，不替代全部历史按钮或26状态像素审计。

## 开发版本与停止状态

本机开发EXE：`desktop/artifacts/windows/verdantrock-desktop-d2.exe`。最终原生验收SHA256：`a6ff71b8253a1c7a9f33bcf1792d5a122ac24df4dfbd9749e4082214bf16aa31`。

```powershell
# 项目根目录：新建独立副本/API/离线Worker并启动CRM开发EXE
./desktop/scripts/launch-d13.ps1 -Crm -Role admin
```

`-Role sales`验证本人客户权限；`readonly`只读；默认researcher会被CRM真实拒绝。每次新副本CRM为空，不导入已有7候选，技术验收中的两个客户均为显式手工测试录入；绝非正式公司客户迁移。模板进入不替代员工身份。窗口关闭不停止共享后台；用启动器输出的精确StopDirectory只停本轮拥有的进程。React/Vite热更新、独立Python调试、debug EXE沿用既有开发流程；测试数据不嵌入EXE。

本次拥有的验收窗口/API/Worker已停止，未停止原有共享后台或其他D1.5窗口。未执行Git reset/clean/丢弃stash/历史改写，保留原C1/C2/C3/D1.5未提交成果，未自动commit/push。未实施正式SSO、材料研发、真实采集、生产部署、安装器、macOS、签名或自动更新。Release继续 **Deferred / Pending Owner Approval**。当前停止等待负责人审阅。
