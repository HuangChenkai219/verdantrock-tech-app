# 后端已有而桌面缺少有效入口

从唯一功能目录生成；局部实现不等于完成。建议交互位置沿用现有组件，不在本轮补做功能。

| ID / 功能 | 已有 / 缺少 | 入口或建议交互 | 优先级 / 任务 |
| --- | --- | --- | --- |
| LEAD-PLACE-READ 关联地点数量读取（非地点详情） | 已接关联地点查询及计数；缺少地点字段、坐标精度、许可投影详情UI；无真实底图/SG真实地点成功业务证据。 | /leads/database 详情 → 地图位置 | P2 / D1.3维护 |
| LEAD-ADVANCED-FILTER 多条件与服务端排序 | 桌面只传国家SG、名称、offset；行业/provider/bbox/review_status及sort等后端允许项未完整暴露；不支持的总量仍unknown | /leads/database 现有类别/来源/复核/去重筛选（禁用）；后续按真实契约扩展 | P2 / D1.4-C建议 |
| LEAD-GLOBAL-REVIEWS 跨候选待复核汇总 | 桥已有reviews操作但当前页面未调用；不能以桥枚举视为有效入口 | /leads/database 建议审核筛选或工作台待办入口 | P2 / 后续线索业务子任务 |
| MAP-QUERY 独立地点查询与位置详情 | API有独立place能力，桥未暴露map/places，企业列表不能替代独立地点实体 | /leads/database 建议位置Tab增加受许可地点表 | P2 / 地图独立联调 |
| MAP-DISPLAY 真实底图及地图服务 | 无底图供应商接线/实测许可闭环；Search不等于Display；外链必须用户主动且许可允许 | /leads/database 现有位置Tab；客户位置Tab | P2 / 地图独立联调 |
| RELATION-DETAIL 关系详情与审计 | 现有Tabs仅关联摘要，关系历史/单体API未接 | /leads/database 建议去重记录 → 关系详情Drawer | P2 / 后续线索业务子任务 |
| RELATION-PROPOSE 提出有独立证据的企业地点关系 | 业务服务/CLI有propose，正式公开HTTP命令缺失；不得直接写库或以前端相似度建关系 | /leads/database 建议去重记录 → 提出关联Modal | P1 / D1.4-C最小API评审 |
| RELATION-REVIEW 关系确认、拒绝与撤销 | 公开API存在，Rust桥不提供关系写命令；A只接登记维度复核 | /leads/database 建议关系Drawer增加证据/理由与受控动作 | P1 / D1.4-C建议 |
| REVIEW-SALES 销售资格独立审批 | 历史候选不自动升级销售；登记review不能替代Sales资格及使用权；无桌面正式销售准入流程 | /leads/database 现有批量确认禁用；销售资格未接入 | P0 / 销售准入独立任务 |
| WORKER-CREATE 新建任务 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 任务页 → 新建采集任务Modal | P1 / D1.4-C建议 |
| WORKER-UPDATE 修改任务及时间设置 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 任务Drawer → 保存修改 | P1 / D1.4-C建议 |
| WORKER-ENABLE 启用计划 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 列表启用 / 批量启用 | P1 / D1.4-C建议 |
| WORKER-PAUSE 暂停计划 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 列表暂停 / 批量暂停 | P1 / D1.4-C建议 |
| WORKER-TRIGGER 手动触发已有计划 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 详情 → 立即运行 | P1 / D1.4-C建议 |
| WORKER-CANCEL 停止已有运行 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 建议运行详情增加停止确认Modal | P1 / D1.4-C建议 |
| WORKER-RESUME 安全恢复及人工对账 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 建议运行详情增加恢复/对账表单 | P1 / D1.4-C建议 |
| WORKER-AUTHORITY 执行授权安装、绑定、撤销及来源政策 | M2内部受控管理命令，公开HTTP仅查询；不得为内部reserve/lease各加按钮 | /leads/sources 建议来源Drawer → 有效授权/来源状态 | P0 / 配置与授权联调 |
| CONFIG-COUNTRY 国家 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-REGION 多层地区 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-INDUSTRY 行业优先级 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-KEYWORD 多语言关键词与排除词 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-SEARCH_RULE 组合搜索规则 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-PROVIDER Provider用途与优先级 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-EXECUTION_POLICY 时区调度、频率与预算策略 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-BATCH 配置批量创建 | 后端只允许契约内有界batch；UI批改不等于批量删除或任意更新 | /leads/config 现有批量编辑/新增交互 | P2 / 配置联调 |
| CONFIG-REVISION 版本历史与激活状态 | 模板没有完整版本及激活反馈，需区分draft/published/applied | /leads/config 建议编辑Drawer加历史/激活Tabs | P2 / 配置联调 |
| AUTH-REQUEST 创建及查看授权申请 | 服务端双人审批/幂等/Worker权威已实现；桌面没有有效入口；当前启动器management未配置 | /leads/config；/leads/sources 建议来源Drawer → 申请授权Modal | P2 / 授权发布独立联调 |
| AUTH-DECIDE 批准、拒绝、撤销与历史 | 服务端双人审批/幂等/Worker权威已实现；桌面没有有效入口；当前启动器management未配置 | /leads/config；/leads/sources 建议来源Drawer → 双人审批Tab | P0 / 授权发布独立联调 |
| AUTH-DRAFT 发布草稿、差异及历史 | 服务端双人审批/幂等/Worker权威已实现；桌面没有有效入口；当前启动器management未配置 | /leads/config；/leads/sources 建议配置Drawer → 发布Tabs | P2 / 授权发布独立联调 |
| AUTH-VALIDATE 发布前依赖/授权验证 | 服务端双人审批/幂等/Worker权威已实现；桌面没有有效入口；当前启动器management未配置 | /leads/config；/leads/sources 建议发布校验按钮 | P2 / 授权发布独立联调 |
| AUTH-DECISION 发布批准与拒绝 | 服务端双人审批/幂等/Worker权威已实现；桌面没有有效入口；当前启动器management未配置 | /leads/config；/leads/sources 建议审批Modal | P2 / 授权发布独立联调 |
| AUTH-PUBLISH 发布、对账和Worker交接 | 服务端双人审批/幂等/Worker权威已实现；桌面没有有效入口；当前启动器management未配置 | /leads/config；/leads/sources 建议发布/对账/交接按钮，分别显示回执 | P0 / 授权发布独立联调 |
| IDENTITY-PROFILE 个人资料读写 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 资料编辑 → 保存 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-EMPLOYEES 员工列表、创建、启停与角色国家范围 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 员工Table / 邀请Modal需改为正式外部身份绑定审批 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-SESSIONS 本人及员工会话撤销 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 设备退出/全部下线/退出登录 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-AUDIT 员工变更审计 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 建议员工Drawer → 历史 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-LOGIN 管理身份挑战与回调 | 后端适配器能力存在；当前无正式员工身份配置；任意密码不允许作为真实身份 | /settings/account 建议正式登录入口，保留Mock隔离演示 | P0 / 正式SSO独立批准 |
| IDENTITY-OIDC OIDC身份适配 | 隔离协议适配非正式已配置IdP；不得新建密码体系 | 全局登录 未开放的外部身份入口 | P0 / 正式SSO独立批准 |
| IDENTITY-WECOM 正式企业微信SSO | M3协议和安全边界已有，正式凭证/组织/回调/Windows业务登录未验收；本轮不接入 | 全局登录 现有登录页未来受控入口 | P0 / 正式SSO独立批准 |
| NOTIFY-INBOX 通知查询与已读 | 无真实收件箱入口；现有工作台动态为Mock | /workbench 建议工作台通知Drawer | P2 / 工作台模块 |
| AUDIT-GLOBAL 管理员统一审计查询 | 各域审计不等于统一审计已接入 | /settings/account 建议审计Drawer/Tab复用Table | P2 / 系统设置模块 |
| SOURCE-ACRA ACRA目录发现、metadata/schema诊断 | 来源卡未接实际诊断，不能点击就对外联网；当前无有效桌面业务接线。 | /leads/sources 配置/诊断Drawer | P2 / 采集/规划/补全后续独立子任务 |
| ACRA-FILTERED ACRA有界过滤下载与版本校验 | 独立授权、字段投影、大小上限及来源版本必须保留；当前无有效桌面业务接线。 | /leads/tasks 建议任务范围/下载安全预检 | P2 / 采集/规划/补全后续独立子任务 |
| ACRA-BATCH ACRA分批规划、执行与请求账本 | 批次执行不是任务创建即自动授权；当前无有效桌面业务接线。 | /leads/tasks 建议受控批次计划Drawer | P2 / 采集/规划/补全后续独立子任务 |
| ACRA-VERSION ACRA固定版本绑定与变更复核 | 版本绑定和执行前recheck没有有效桌面入口；当前无有效桌面业务接线。 | /leads/sources 建议来源版本Tab | P2 / 采集/规划/补全后续独立子任务 |
| ACRA-PROMOTE ACRA登记晋升、交接与历史复核 | 旧CLI复核/晋升不等于A登记维度API；不能自动改变历史资格；当前无有效桌面业务接线。 | /leads/database 建议真实准入详情；原有批量确认保持禁用 | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-OSM OSM在线搜索、端点与ODbL分库 | 联网必须独立授权，ODbL不可当全字段HTTP输出许可；当前无有效桌面业务接线。 | /leads/sources 现有来源卡/连接测试仅演示 | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-OSM-LOCAL 本地OSM抽取导入与备份 | 不开放任意文件路径；无公共业务导入API；当前无有效桌面业务接线。 | /leads/sources 建议受控离线导入Drawer | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-OVERTURE Overture文件适配与受控抽样 | SG真实样本及关联未验收，不能因适配器存在开放执行；当前无有效桌面业务接线。 | /leads/sources 建议来源准入/预检Tab | P2 / 采集/规划/补全后续独立子任务 |
| OVERTURE-ADMISSION Overture发行目录、STAC、metadata准入 | 离线/有限技术验证与正式执行授权分开；历史授权不可改；当前无有效桌面业务接线。 | /leads/sources 建议版本/技术准入Drawer | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-GOOGLE Google Places字段掩码、预算与外链 | 计费及展示权分开；凭证留服务端；本轮不验证联网；当前无有效桌面业务接线。 | /leads/sources 来源卡配置/允许字段/受控打开 | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-CATALOG 企业供应商能力、评分与连接预检 | catalog/fixture不代表真实供应商已接入；当前无有效桌面业务接线。 | /leads/sources 建议供应商能力/权利Drawer | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-COMPARE 多来源重叠率与质量对照 | OSM/Google对比需要独立比较许可；模板配额卡不是质量报告；当前无有效桌面业务接线。 | /leads/sources 建议质量Tab/报告入口 | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-RELIABILITY 端点故障诊断与恢复建议 | 建议切源不自动执行；不同来源与策略不可混用；当前无有效桌面业务接线。 | /leads/sources；/leads/logs 建议异常Drawer → 诊断原因 | P2 / 采集/规划/补全后续独立子任务 |
| SOURCE-USAGE Provider请求/费用账本及预算预览 | Worker预算只读已接，但legacy各来源UsageLedger未统一为桌面全局配额；当前无有效桌面业务接线。 | /leads/sources 建议配额/预算详情 | P2 / 采集/规划/补全后续独立子任务 |
| PLAN-CATALOG 国家/行政区/行业/关键词目录编辑 | 旧catalog编辑不等于M3配置发布；两套存储不可混淆；当前无有效桌面业务接线。 | /leads/config 配置Tabs/批量导入表单 | P2 / 采集/规划/补全后续独立子任务 |
| PLAN-GEOGRAPHY 行政区、边界下载与绑定 | 真实下载独立授权，无桌面通用文件操作；当前无有效桌面业务接线。 | /leads/config 建议地区详情 → 边界/导入预检 | P2 / 采集/规划/补全后续独立子任务 |
| PLAN-RULES 规则生成、复制、依赖、启停及删除 | 旧规则服务与M3 typed search_rule不是同一执行协议；当前无有效桌面业务接线。 | /leads/config 规则Table/编辑Modal | P2 / 采集/规划/补全后续独立子任务 |
| PLAN-EXECUTE 搜索任务规划、preview与历史依赖 | 预览不等于真实执行获准；当前任务向导为未渲染旧Demo；当前无有效桌面业务接线。 | /leads/tasks 建议向导预览与依赖Drawer | P2 / 采集/规划/补全后续独立子任务 |
| PLAN-STATS 区域统计与扫描覆盖 | 无完整统计HTTP入口；不能用当前页数量代总量；当前无有效桌面业务接线。 | /leads/overview 建议统计卡 → 有界统计详情 | P2 / 采集/规划/补全后续独立子任务 |
| SCAN-TILES 分块扫描、断点与覆盖率 | legacy扫描能力未接M3桌面命令；当前无有效桌面业务接线。 | /leads/tasks 建议扫描计划/覆盖Drawer | P2 / 采集/规划/补全后续独立子任务 |
| QUALITY-DEDUPE 名称/身份标准化及可追踪去重 | 后端流水线已用，UI无独立运维入口；内部函数无需按钮；模板Concrete名称筛选不可复用；当前无有效桌面业务接线。 | /leads/database 建议去重记录显示后端决定依据 | P2 / 采集/规划/补全后续独立子任务 |
| QUALITY-CLASSIFY 行业/角色规则分类、评分与样本评估 | 不在React复制业务规则；无公开评估API；当前无有效桌面业务接线。 | /leads/config；/leads/overview 建议规则详情与样本评估报告 | P2 / 采集/规划/补全后续独立子任务 |
| QUALITY-REPORT 来源质量报告、许可与可售字段检查 | 已有质量命令不等于架构ProviderQualityProfile所有维度已完成；当前无有效桌面业务接线。 | /leads/sources 建议质量档案Drawer | P2 / 采集/规划/补全后续独立子任务 |
| ENRICH-DISCOVER 候选官网发现、添加与身份验证 | 无公开M3补全写API/原生桥；不得前端直接探测网站；当前无有效桌面业务接线。 | /leads/database 建议证据Tab增加官网候选工作区 | P2 / 采集/规划/补全后续独立子任务 |
| ENRICH-PERMIT 网站访问许可与受控补全运行 | 受反SSRF/robots/许可/预算约束，当前不启动；当前无有效桌面业务接线。 | /leads/database 建议许可Drawer与独立运行确认 | P2 / 采集/规划/补全后续独立子任务 |
| ENRICH-EXTRACT 行业证据与联系方式提取 | 联系人许可独立，API空值不能用Mock填充；当前无有效桌面业务接线。 | /leads/database 详情联系人/证据Tab未来接线 | P2 / 采集/规划/补全后续独立子任务 |
| ENRICH-FIELD-REVIEW 字段证据提议、复核与撤销 | 不同于A登记维度复核；后端服务已有，HTTP/UI缺失；当前无有效桌面业务接线。 | /leads/database 建议字段证据审阅Modal | P2 / 采集/规划/补全后续独立子任务 |
| ENRICH-SALES-ROWS 独立销售可用字段投影与质量报告 | 不能因为官网/联系人存在自动通过Sales；需完整独立资格；当前无有效桌面业务接线。 | /leads/database 建议导出前资格说明 | P2 / 采集/规划/补全后续独立子任务 |
| LEGACY-REVIEW 旧线索复核CSV导入导出 | 不把旧apply_action/CSV导入当A公开API；无桌面直接导入权限；当前无有效桌面业务接线。 | /leads/database 受控迁移入口待评审 | P2 / 采集/规划/补全后续独立子任务 |
| DATA-BACKUP 隔离管理库初始化、备份与恢复演练 | 无任意数据库替换/通用文件路径UI；正式恢复未经批准禁止；当前无有效桌面业务接线。 | /settings/module/leads 建议管理员维护向导；开发CLI继续独立 | P2 / 采集/规划/补全后续独立子任务 |
| MAP-SAMPLE-IMPORT 有manifest与许可的地点样本导入 | 服务/CLI存在，公开HTTP未提供；不得把synthetic当真实SG样本；当前无有效桌面业务接线。 | /leads/sources 建议受控导入预检Modal | P2 / 采集/规划/补全后续独立子任务 |
| ROUTER-PLAN 国家地区用途路由与统一规划 | 按业务用途/版本/预算规划；不可把来源卡开关当许可；当前无有效桌面业务接线。 | /leads/tasks 建议任务向导 → 来源计划预览 | P2 / 采集/规划/补全后续独立子任务 |
| QUALITY-PROFILE 完整ProviderQualityProfile与多维优先级 | 来源评分/基础质量报告已有，架构要求的完整统一质量档案、数据新鲜度与所有多维路由未完成 | /leads/sources 建议现有来源Drawer增加质量与权利Tab | P2 / 来源质量模块 |
| LEGACY-COLLECT 原Python采集入口与标准化入库 | legacy collect支持本地流程，不等于当前M3 Worker来源执行已接；禁止自动运行真实来源 | /leads/tasks 建议统一受控Worker计划入口，不暴露任意CLI | P2 / 采集流程统一评审 |
| LEGACY-EXPORT 原Python结果查询和受许可CSV导出 | 旧results/export不是桌面管理导出闭环；不允许以旧CSV绕过Review/Sales新门禁 | /leads/database 合规导出入口统一交由M3，旧CLI仅运维参考 | P1 / D1.4-B兼容性评审 |
| LEGACY-LOGS 原Python任务运行诊断 | 当前桌面只读M2运行日志，未接旧TaskRun诊断；不能混成一条任务状态 | /leads/logs 建议区分legacy与M2运行记录 | P2 / 日志整合后续任务 |
| MASTER-ENTITY 法人/集团/分支/多工厂与可撤销主数据合并 | 登记/地点、UEN和关系服务已有；完整集团/法人/工厂主数据体系、共址不同公司/多工厂治理未完成，不把旧Company视为已解析主档。 | /leads/database；/customers/database 建议现有详情Drawer显示实体类型和来源关系 | P3 / 主数据治理独立模块 |
| SOURCE-COMMERCIAL 获合同授权的真实商业名录客户端 | 供应商目录、DTO、RightsGrant与offline示例已有；没有已授权商业客户端；购买API不等于长期存储/联系人/CRM使用许可。 | /leads/sources 建议供应商Drawer → 合同用途与能力 | P3 / 商业来源单独准入 |
