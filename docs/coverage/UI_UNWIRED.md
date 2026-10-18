# 已有 UI 但业务尚未接通

从唯一功能目录生成；局部实现不等于完成。建议交互位置沿用现有组件，不在本轮补做功能。

| ID / 功能 | 已有 / 缺少 | 入口或建议交互 | 优先级 / 任务 |
| --- | --- | --- | --- |
| LEAD-PLACE-READ 关联地点数量读取（非地点详情） | 已接关联地点查询及计数；缺少地点字段、坐标精度、许可投影详情UI；无真实底图/SG真实地点成功业务证据。 | /leads/database 详情 → 地图位置 | P2 / D1.3维护 |
| LEAD-ADVANCED-FILTER 多条件与服务端排序 | 桌面只传国家SG、名称、offset；行业/provider/bbox/review_status及sort等后端允许项未完整暴露；不支持的总量仍unknown | /leads/database 现有类别/来源/复核/去重筛选（禁用）；后续按真实契约扩展 | P2 / D1.4-C建议 |
| MAP-DISPLAY 真实底图及地图服务 | 无底图供应商接线/实测许可闭环；Search不等于Display；外链必须用户主动且许可允许 | /leads/database 现有位置Tab；客户位置Tab | P2 / 地图独立联调 |
| REVIEW-SALES 销售资格独立审批 | 历史候选不自动升级销售；登记review不能替代Sales资格及使用权；无桌面正式销售准入流程 | /leads/database 现有批量确认禁用；销售资格未接入 | P0 / 销售准入独立任务 |
| WORKER-CREATE 新建任务 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 任务页 → 新建采集任务Modal | P1 / D1.4-C建议 |
| WORKER-UPDATE 修改任务及时间设置 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 任务Drawer → 保存修改 | P1 / D1.4-C建议 |
| WORKER-ENABLE 启用计划 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 列表启用 / 批量启用 | P1 / D1.4-C建议 |
| WORKER-PAUSE 暂停计划 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 列表暂停 / 批量暂停 | P1 / D1.4-C建议 |
| WORKER-TRIGGER 手动触发已有计划 | M2/M3能力存在，当前桌面只读，无原生写桥；恢复必须遵守检查点/版本/预算与人工对账约束 | /leads/tasks 详情 → 立即运行 | P1 / D1.4-C建议 |
| WORKER-RUNTIME 独立Worker、调度tick、租约与请求核算 | 当前隔离启动器只管理自身开发进程；真实联网执行继续关闭；内部heartbeat/reserve/claim无需逐函数UI | 无直接业务按钮 独立受控进程/内部操作，不暴露任意执行 | P0 / 调度受控联调 |
| WORKER-HEALTH 全局Worker进程存活监控 | 只有运行级heartbeat，不等于全局Worker进程健康；公开API缺口 | /leads/tasks 建议状态区展示进程级健康 | P2 / 调度受控联调 |
| CONFIG-COUNTRY 国家 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-REGION 多层地区 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-INDUSTRY 行业优先级 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-KEYWORD 多语言关键词与排除词 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-SEARCH_RULE 组合搜索规则 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-PROVIDER Provider用途与优先级 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-EXECUTION_POLICY 时区调度、频率与预算策略 | 配置页为本地state/演示；后端记录不等于已发布或执行授权；当前启动器未配置management | /leads/config；/leads/sources；/settings/module/leads 复用配置Tabs/新增Modal；按typed schema映射稳定ID | P1 / 配置联调（D1.4-C建议） |
| CONFIG-BATCH 配置批量创建 | 后端只允许契约内有界batch；UI批改不等于批量删除或任意更新 | /leads/config 现有批量编辑/新增交互 | P2 / 配置联调 |
| CONFIG-DELETE 删除配置 | M3配置API没有DELETE；CLI旧catalog/rules删除不可当M3发布配置删除 | /leads/config 已有删除确认Modal | P2 / 配置联调最小契约评审 |
| IDENTITY-PROFILE 个人资料读写 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 资料编辑 → 保存 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-EMPLOYEES 员工列表、创建、启停与角色国家范围 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 员工Table / 邀请Modal需改为正式外部身份绑定审批 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-SESSIONS 本人及员工会话撤销 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 设备退出/全部下线/退出登录 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-AUDIT 员工变更审计 | 当前设置使用模板员工/会话；Mock登录仅演示，不是API身份；管理服务未由D1.3启动器配置 | /settings/account 建议员工Drawer → 历史 | P2 / 员工管理与正式身份独立任务 |
| IDENTITY-LOGIN 管理身份挑战与回调 | 后端适配器能力存在；当前无正式员工身份配置；任意密码不允许作为真实身份 | /settings/account 建议正式登录入口，保留Mock隔离演示 | P0 / 正式SSO独立批准 |
| IDENTITY-OIDC OIDC身份适配 | 隔离协议适配非正式已配置IdP；不得新建密码体系 | 全局登录 未开放的外部身份入口 | P0 / 正式SSO独立批准 |
| IDENTITY-WECOM 正式企业微信SSO | M3协议和安全边界已有，正式凭证/组织/回调/Windows业务登录未验收；本轮不接入 | 全局登录 现有登录页未来受控入口 | P0 / 正式SSO独立批准 |
| IDENTITY-PASSWORD 模板密码、双重验证与邀请邮件 | 模板交互与外部SSO方案冲突；自建密码/任意密码放行不得转为正式认证；邮件/MFA未开发 | /settings/account；登录 已有密码表单/邀请按钮，仅演示 | P0 / 重复或不采用；SSO阶段评审 |
| NOTIFY-PREFS 通知偏好、频率与推送渠道 | 通知记录API不支持完整偏好保存/邮件/企业微信推送；自动保存只是演示提示 | /settings/notifications 分类Switch/频率选择 | P3 / 通知模块 |
| HOME-SUMMARY 真实跨模块KPI、待办与动态 | 业务统计和聚合API缺失；现有常量/页面reload不代表实时业务 | /workbench；/leads/overview 指标卡、刷新、待办/动态跳转 | P3 / 工作台模块 |
| QUALITY-PROFILE 完整ProviderQualityProfile与多维优先级 | 来源评分/基础质量报告已有，架构要求的完整统一质量档案、数据新鲜度与所有多维路由未完成 | /leads/sources 建议现有来源Drawer增加质量与权利Tab | P2 / 来源质量模块 |
| CRM-CUSTOMER 客户主档新增、编辑、负责人及联系人 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /customers/database 客户Table/详情/新增Drawer/分配Modal | P3 / CRM独立模块 |
| CRM-FOLLOW 跟进新增、详情与附件 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /customers/follow 新增跟进Drawer/保存/附件 | P3 / CRM独立模块 |
| CRM-OPPS 商机新增、阶段推进、成交/失败原因 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /customers/opps 列表/看板/阶段确认Modal/新建Drawer | P3 / CRM独立模块 |
| CRM-ANALYSIS 客户统计、分布、时间范围分析 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /customers/overview；/customers/analysis 指标卡/日期与范围选择 | P3 / CRM独立模块 |
| CRM-EXPORT 客户导出与同步 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /customers/database 导出Modal/同步按钮 | P3 / CRM独立模块 |
| MATERIAL-PRODUCT 产品、项目、版本及阶段 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/products 产品工作区/Tabs/新建/编辑/阶段/暂停/评论 | P3 / 材料研发独立模块 |
| MATERIAL-EXPERIMENT 试验记录、模板、计算与判定 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/experiments 新建/编辑Drawer/公式计算/单位换算/判定 | P3 / 材料研发独立模块 |
| MATERIAL-EXPERIMENT-EXPORT 试验PDF与批量导出 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/experiments PDF/批量导出按钮 | P3 / 材料研发独立模块 |
| MATERIAL-FILES 文件上传、下载、预览与全文搜索 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/files 目录/列表/网格/预览/搜索/右键菜单 | P3 / 材料研发独立模块 |
| MATERIAL-FILE-MANAGE 文件版本、复制、移动、改名、删除与新目录 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/files 右键/版本Drawer/移动改名删除Modal | P3 / 材料研发独立模块 |
| MATERIAL-PLAN 研发计划、依赖、排期与提醒 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/plan 看板/甘特/日历/新建Drawer/拖动/保存 | P3 / 材料研发独立模块 |
| MATERIAL-RESULTS 研发成果、版本与审核回滚 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/results 成果详情/审核Modal/比较/回滚/导出 | P3 / 材料研发独立模块 |
| MATERIAL-SUMMARY 研发指标、项目进度与动态 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /material/overview Mock指标、项目卡/待办跳转 | P3 / 材料研发独立模块 |
| ETEAMS-SYNC E-teams泛微同步 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /leads/database；/customers/database 同步至E-teams/同步状态 | P3 / 系统设置/外部集成独立任务 |
| SETTINGS-GLOBAL 全局自动采集、全停/保护/同步策略 | 现有布局和本地交互保留，数据/写入为Mock；缺该领域真实业务服务与API，Toast经桌面demo-policy标明演示，不构成业务成功。 | /settings/module/leads 保存/自动采集开关/暂停全部Modal | P3 / 系统设置/外部集成独立任务 |
| SOURCE-COMMERCIAL 获合同授权的真实商业名录客户端 | 供应商目录、DTO、RightsGrant与offline示例已有；没有已授权商业客户端；购买API不等于长期存储/联系人/CRM使用许可。 | /leads/sources 建议供应商Drawer → 合同用途与能力 | P3 / 商业来源单独准入 |
