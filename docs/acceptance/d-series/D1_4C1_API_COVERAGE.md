# D1.4-C1 接线及未接线清单

2026-10-18。权威为当前M3.1 Typed Configuration源码、schema及公开API；本轮不另建业务规则或配置存储。

| 功能ID | 真实页面入口 | 覆盖 |
|---|---|---|
| CONFIG-COUNTRY | 国家配置Table/新增/编辑Modal | code/name/enabled；后台UUID，稳定自然键不能PUT改名 |
| CONFIG-REGION | 地区配置及父地区选择 | 同国真实草稿层级、稳定key、level、parent_id、可选bbox；切国清空旧引用 |
| CONFIG-INDUSTRY | 新增行业优先级页签 | key/name/priority 1–3/enabled |
| CONFIG-KEYWORD | 关键词配置Modal | 国家、行业、language、多行terms/exclusions，含en/zh-CN实测 |
| CONFIG-SEARCH_RULE | 搜索规则Modal | 国家、地区、行业、明确Provider组合 |
| CONFIG-PROVIDER | 新增Provider配置页签 | 现有固定来源、国家、可选地区/行业、priority、purposes/enabled；不注册新Provider或URL |
| CONFIG-EXECUTION_POLICY | 原运行计划页签 | DailySchedule时区/时刻/起始日/间隔/错过策略/宽限，频率/请求/预算草稿；不是实际Worker计划 |
| CONFIG-BATCH | 工具栏批量新增 | 同类最多20项原子新建；批改和批量启停仍关闭 |
| CONFIG-REVISION | 行详情Drawer/版本审计/激活状态 | 当前值/版本、审计分页、实际未生效及阻碍；无历史值回滚 |
| CONFIG-RECEIPT（新增） | 待确认提示/查询配置操作结果 | 本人配置命令回执；超时/重载恢复，不重发 |
| CONFIG-DELETE | 原删除按钮 | 禁用，后端无DELETE API，不接旧CLI旁路 |

| API | 固定原生operation | 验证 |
|---|---|---|
| GET /v1/configuration-schema | schema | 七类真实schema，管理员403路径 |
| GET /v1/configurations | list | kind与有界offset/limit，真实行与未知总量 |
| GET /v1/configurations/{id} | detail | 编辑前读取、保存后重读和逐字段比对 |
| POST /v1/configurations | create | 201真实对象，服务器UUID、自然键唯一与幂等 |
| PUT /v1/configurations/{id} | update | If-Match/Idempotency-Key，409后主动重读 |
| POST /v1/configurations/batch | batch | 201、1–20项原子新增，单项回执兼容 |
| GET /v1/configurations/{id}/history | history | 真实配置审计；当前为revision元信息，不保证含每版完整值 |
| GET /v1/configurations/{id}/activation | activation | 读取saved_revision/effective/快照及阻碍，不执行发布 |
| GET /v1/configurations/operations/{operation_id}（新增只读） | receipt | admin且本人key，拒绝非配置结果，查无结果继续锁定 |

当前总公开操作84项；这里只声明上述配置接线及相邻回归，不以API数量代表全功能完成。CONFIG-RECEIPT新增只读接口已独立复审，复用commands，没有新写模型。

入口只在 `/leads/config`；其他来源/设置页仍按矩阵保留未接线。旧DemoConfigPage不渲染且标legacy，不将其Toast、本地state或CFG序号当真实业务。新增控件沿用原组件/CSS；动态schema表单的静态控件定义不等于每种运行组合都已测试。

角色/字段/国家/版本/唯一键和发布门槛由后端判断。前端schema表单和输入适配不构成第二套权限或状态机。所有生产授权保持not_authorized/blocked。详见 [原生验收](D1_4C1_ACCEPTANCE.md)、[功能矩阵](../platform/generated/FEATURE_MATRIX.md)。
