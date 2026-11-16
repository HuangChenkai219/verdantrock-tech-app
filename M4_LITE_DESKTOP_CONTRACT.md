# M4-Lite｜桌面接入最小契约

日期：2026-10-17。保留 `lead-collection.v1`、`lead-worker.v1`、`lead-http.v1`。当前运行 OpenAPI 为 **68 路径 / 77 操作**；机器 Schema：[M3.3](docs/api/lead-http.v1.m3_3.openapi.json)，当前接口源码为准。历史 M3 的 27/29 数量保留为当时事实。

## 接口可用性

| 用途 | 实际接口/契约 | 当前条件 |
|---|---|---|
| 启动、连接、版本 | GET /v1/health、/openapi.json、/v1/session | localhost 实际调用；核对三契约、mode、real_network_enabled；health 不是 Worker 心跳 |
| 线索列表/详情 | GET /v1/leads、/{id}；country_code/region/industry/provider=sg_acra/review_status/text、limit/offset、sort_by=id/company_name | 既有真实7候选的隔离副本实际查询；不是 CRM 客户或所有 Provider 混合名录 |
| 证据/复核 | /leads/{id}/evidence、/reviews、/reviews/registrations/{id}/history、POST /reviews/registrations/{id} | 来源证据可读；复核修改仅隔离样本验收；需 RBAC、Idempotency-Key、If-Match |
| 关系 | /leads/{id}/suggestions、/relationships、/{id}/history、POST /reviews/relationships/{id} | Mock 建议/确认/暂缓/否决/撤销通过；真实 SG 关系 unknown；无关联创建的公共 HTTP 端点，不伪称全量关系 CRUD |
| 地图 | /map/places?provider=osm或overture、/leads/{id}/places | 国家来自服务器身份范围，**不传 country_code**；禁止未知参数；geometry 可 null；SG 返回0并不等于全国无设施 |
| 计划与执行 | /worker/plans、/{id}、/enable、/pause、/trigger；/worker/runs/{id}、/cancel、/resume | 现有隔离计划可用；手动触发202仅排队，不能等价 completed；真实采集禁用 |
| 历史/预算/日志 | /worker/history、/budget、/logs、/authorizations/{id} | budget 管理员；非管理员读日志须 execution_id；不公开 claim/lease/fencing/账本事务 |
| 配置/发布/审批 | /configuration-schema、/configurations、/batch、/{id}/history、/activation、/publications、/authorization-requests | 管理服务装配的隔离联调已通过；saved≠effective≠联网授权；不是只开一个裸 API 就自动拥有管理能力 |
| 员工/设置 | /employees、/roles、/me、/me/profile、/me/sessions/revoke、/notifications、/audit | 管理隔离环境可用；正式企业微信真实接入暂停；无部门 CRUD，不虚构此接口 |
| 导出 | POST /exports、GET /exports/{id}、/{id}/download | 管理环境 Mock Review HTTP 流程已运行；归属、期限、字段许可和 Sales 门禁；不允许前端自行导出隐藏字段 |
| 尚未开发 | CRM商机/跟进、研发项目/试验/文件服务、完整工作台统计、部门管理、系统托盘/更新/文件对话框、WS/SSE | 不得将模板按钮或接口设计当实现；按 D1 矩阵展示延期 |
| 必须继续关闭 | 正式 SSO、真实 Worker Standing Authorization/调度、未知来源/地图内容 | 无客户端配置/角色能越过服务端门禁 |

## 数据与变更约束

Envelope：`{api_version,data,request_id}`；错误：`{api_version,error:{code,fields},request_id}`。分页 items/limit/offset/total/next_offset/partial；total=null 为未知，不能当0或估算完整覆盖。字段仅用 allowed_fields 和 permitted destination，blocked_fields 不补值。法人、候选、地点、关系、计划、执行和授权分别使用稳定 ID。

修改用唯一 Idempotency-Key，重传同一业务操作保持同 key 和正文；If-Match 使用服务端修订/ETag。409 重新读取并提示冲突；超时/断连结果未知，先查询状态或人工对账，不换 key 盲发。401 清隔离会话，403 显示权限不足，503 production_identity_unconfigured 表示正式入口锁定。生产访问不能退回开发身份。

## 生命周期和桌面边界

- 公司控制的唯一权威后台和独立 Worker 是逻辑架构；部署地点仍 Undecided。桌面关闭不停止公司共享 Worker，不复制预算库作为另一执行权威。
- 开发模式可由**仅有本次所有权**的本机 supervisor 启动隔离 API/Worker，记录 PID/启动标识/端口；不杀未知 PID、不运行客户端提供的命令。API 和 Worker 分开探测，退出时停止本地拥有的进程，优雅停止后仍有租约/检查点恢复。
- 已有 CLI：`.venv\Scripts\python.exe -m verdantrock_leads.api serve --settings <isolated settings> --identities <isolated identities>`；Worker 使用 `python -m verdantrock_leads.worker --database <isolated worker> serve`。参数只来自受信宿主配置；不把正式库路径交给演示初始化器。
- `scripts/m3_prepare_local.py` 可创建 data/test_tmp 下新的隔离副本，不覆盖既有目录或初始化正式管理库。管理业务完整装配复用 M3.2/M3.3 local trial，不另建员工/预算系统。
- 连接丢失时有界重连只读 health/GET；任务恢复调用公开 resume，needs_reconciliation 不自动重发。无公开“启动/关闭服务器”接口，也没有 WS/SSE；轮询生命周期不依赖桌面持续开机。
- 原 API 无 wildcard CORS。D1 在 Tauri 原生受限 HTTP 桥与精确 Origin 之间验证，不能为方便关闭认证/来源检查。客户端不持有 Provider Secret，不读写共享 SQLite，不导入 Python ORM。
- 下载使用受控结果 ID 和宿主文件选择器，严格目录授权；不接受任意服务器路径、不把 Cookie/Bearer 持久化到模板 localStorage、不嵌入静态测试密钥。

## 视觉基准和扩展

正式 UI 来源：[Workbuddy 审计](docs/acceptance/platform/desktop/WORKBUDDY_ARCHITECTURE_AUDIT.md)。复用所有入口/布局/样式；最小 ViewModel 映射 API，不把模板 Mock 字段或权限当后端能力。CRM/研发独立模块消费稳定公开应用接口，不依赖 lead_collection 内部表；重大数据权属/授权模型变更另立 ADR。
