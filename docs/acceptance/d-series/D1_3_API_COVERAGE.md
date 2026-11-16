# D1.3 API接入与页面覆盖

接口权威：当前Python源码、三个v1契约。桥固定 `http://127.0.0.1:<operator-configured-port>`，只发GET，默认3秒总超时/1秒连接超时、512KiB响应上限、无代理/重定向。renderer只能提交固定操作与受检参数，不能传URL/method/header/token/文件路径。

| 页面/操作 | 实际GET接口 | 覆盖及边界 |
|---|---|---|
| 连接/身份 | /v1/health、/v1/session | 三契约、development和real_network_enabled=false前置检查；宿主内短时开发身份，非模板口令 |
| 线索数据库 | /v1/leads | ACRA/SG；企业名称服务器查询、12条服务器分页，total=null未知、不回退Mock |
| 基本资料 | /v1/leads/{id} | 按真实允许/阻断字段显示；空值—，阻断受限；不填演示联系人/地址/销售资格 |
| 来源验证 | /v1/leads/{id}/evidence | 来源版本、URL（不外开）、许可/署名、字段证据、blocked_fields |
| 地图位置 | /v1/leads/{id}/places | 只读关联地点计数/分页状态；底图仍未接入，缺坐标不补造 |
| 去重记录 | /v1/leads/{id}/suggestions、/v1/relationships | 只读后端建议及当前关系批次，明确分页/部分结果；不执行前端合并 |
| 审核记录 | /v1/reviews/registrations/{candidate_id}/history | 真实历史，分页标识；确认/撤销/修改按钮不开放 |
| 复核查询桥 | /v1/reviews | 原生接线并实调；未额外建设新复核工作区 |
| 采集任务 | /v1/worker/plans、/{id} | 实际隔离计划，启用/频率来自后端；创建/启停/立即运行保持未接入 |
| 运行日志/详情 | /v1/worker/history、/v1/worker/runs/{id} | 全状态原样保留；heartbeat/checkpoint/error_code/receipt可读；没有独立进程存活HTTP接口 |
| 执行事件 | /v1/worker/logs?execution_id=... | 具体执行事件，total未知、partial及next_after_id可见；无执行ID的researcher全局日志返回403 |
| 预算 | /v1/worker/budget | 默认researcher被403拒绝；独立开发admin配置可读，页面不提升权限 |

共16类固定只读操作。每个业务请求前核验健康/契约/隔离模式；拒绝或断线清空当前结果，不能用Mock覆盖。定时连接探测仅10秒有界轮询，业务数据用明确刷新按钮；抽屉可独立刷新详情和日志。

## 未接线/保留演示

- 工作台、采集总览、采集配置、数据源管理：仍Mock（包括统计4144、Google/Overture额度/连通状态），无真实采集或配置写入。
- 客户管理5页、材料研发6页、设置4页：原模板演示；本机外观偏好有效，不能当后台员工偏好或业务保存。
- 线索/任务/日志中的导出、复核写入、同步、创建/启停/恢复/重新运行：保留界面但禁用、注明未接入/只读。
- 地图底图、正式企业微信SSO、CRM/研发服务、Provider真实调度、安装器/签名/更新、macOS：不在本阶段完成声明内。

进入演示界面的昵称/口令不控制API权限；只读/采集/预算权限均由原M3服务判断。页面上的Mock标识按当前路由区分，已接入页面也明确显示隔离只读及未接入写操作。
