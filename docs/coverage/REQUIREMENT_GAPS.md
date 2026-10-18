# 前后端均未完成的已知需求

从唯一功能目录生成；局部实现不等于完成。建议交互位置沿用现有组件，不在本轮补做功能。

| ID / 功能 | 已有 / 缺少 | 入口或建议交互 | 优先级 / 任务 |
| --- | --- | --- | --- |
| MAP-DISPLAY 真实底图及地图服务 | 无底图供应商接线/实测许可闭环；Search不等于Display；外链必须用户主动且许可允许 | /leads/database 现有位置Tab；客户位置Tab | P2 / 地图独立联调 |
| REVIEW-SALES 销售资格独立审批 | 历史候选不自动升级销售；登记review不能替代Sales资格及使用权；无桌面正式销售准入流程 | /leads/database 现有批量确认禁用；销售资格未接入 | P0 / 销售准入独立任务 |
| WORKER-HEALTH 全局Worker进程存活监控 | 只有运行级heartbeat，不等于全局Worker进程健康；公开API缺口 | /leads/tasks 建议状态区展示进程级健康 | P2 / 调度受控联调 |
| CONFIG-DELETE 删除配置 | M3配置API没有DELETE；CLI旧catalog/rules删除不可当M3发布配置删除 | /leads/config 已有删除确认Modal | P2 / 配置联调最小契约评审 |
| IDENTITY-WECOM 正式企业微信SSO | M3协议和安全边界已有，正式凭证/组织/回调/Windows业务登录未验收；本轮不接入 | 全局登录 现有登录页未来受控入口 | P0 / 正式SSO独立批准 |
| IDENTITY-PASSWORD 模板密码、双重验证与邀请邮件 | 模板交互与外部SSO方案冲突；自建密码/任意密码放行不得转为正式认证；邮件/MFA未开发 | /settings/account；登录 已有密码表单/邀请按钮，仅演示 | P0 / 重复或不采用；SSO阶段评审 |
| IDENTITY-DEPARTMENTS 部门组织与部门数据分配 | 角色/国家范围不是部门CRUD与部门权限全流程 | /settings/account 建议组织设置表单 | P3 / 组织管理后续评审 |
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
| DATA-RETENTION 统一保留期、删除与跨库数据生命周期 | 现有保护/来源保留政策不是统一员工数据删除业务API；架构演进项，未批准执行生产删除 | 无完整页面 建议管理员数据管理Drawer | P3 / 数据治理后续评审 |
| RELEASE 正式安装、签名、自动更新与macOS实机 | Deferred / Pending Owner Approval；当前只Windows本地开发；macOS未经实测 | 现有22页保持 无需新增业务按钮 | P3 / Release（Deferred / Pending Owner Approval） |
| MASTER-ENTITY 法人/集团/分支/多工厂与可撤销主数据合并 | 登记/地点、UEN和关系服务已有；完整集团/法人/工厂主数据体系、共址不同公司/多工厂治理未完成，不把旧Company视为已解析主档。 | /leads/database；/customers/database 建议现有详情Drawer显示实体类型和来源关系 | P3 / 主数据治理独立模块 |
| SOURCE-COMMERCIAL 获合同授权的真实商业名录客户端 | 供应商目录、DTO、RightsGrant与offline示例已有；没有已授权商业客户端；购买API不等于长期存储/联系人/CRM使用许可。 | /leads/sources 建议供应商Drawer → 合同用途与能力 | P3 / 商业来源单独准入 |
| SOURCE-CN 中国地图与登记来源能力核实 | 高德/百度等仍是未来研究与合同准入，不属于已接通适配器；不得自动启用或产生费用。 | /leads/sources 未来复用来源卡与准入Drawer | P3 / 中国来源独立批准 |
| MARKET-ANALYSIS 市场分析/营销业务模块 | 架构预留不是已批准详细需求或已开发服务；不以线索Mock统计冒充市场模块。 | 无现有独立页面 需要独立业务目标后复用导航/组件 | P3 / 独立需求定义与批准 |
| WORKFLOW 公司审核步骤库与业务工作流 | 仅架构演进要求；无真实业务流程服务/UI，不允许任意用户脚本或自动开发邮件。 | 无现有独立页面 未来独立模块，沿用Table/Drawer和Worker接口 | P3 / 独立需求定义与批准 |
| DATA-EVOLUTION 共享存储演进、最小缓存与跨模块数据接口 | PostgreSQL迁移/独立模块接口与事件演进尚未实施；并非当前Windows开发前置；物理部署仍Undecided，不授权迁移或部署。 | 系统设置未来维护入口 架构能力无需为每个内部函数加按钮 | P3 / 架构演进按需独立批准 |
| EXPORT-CLEANUP 孤立临时导出文件受限清理 | 现有导出会删除正常临时文件；Windows崩溃遗留文件没有后台清扫机制，不能通过清理授权/账本替代。 | 无员工业务页面 受控管理员维护/开发运维，无通用文件权限 | P2 / 开发运维加固；正式发行前评估 |
