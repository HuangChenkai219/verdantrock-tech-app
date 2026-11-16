# D1.3 执行记录

规范：用户2026-10-18明确批准的D1.3任务、M4_LITE_DESKTOP_CONTRACT与现有三个v1契约。沿用D1.2工作区，不覆盖已有未提交后端成果，不提交/推送/部署。

1. 冻结正式三库/历史及Workbuddy指纹；新建data/test_tmp下独立环境。
2. Rust只读枚举桥：可信本机配置、宿主内短时身份、三契约和隔离模式检查、严格错误/超时；前端不获token/URL/SQL/Shell权限。
3. 原Table/Drawer/Tabs/CSS薄适配线索、证据、关系/复核、计划/执行/预算；无错误回退Mock。
4. 真正启动隔离API和独立Worker，只跑本地/合成任务；原生EXE端到端与拒绝验证。
5. 一次独立审查、修复重要发现、交付实施/验收和D1.4清单，止于D1.3。

裁定：进程由受控开发launcher/supervisor拥有，桌面只连接、不会关闭共享服务；renderer不能启动任意进程。Worker没有独立全局心跳HTTP接口，显示执行heartbeat/checkpoint，进程存活未知，不能以API健康冒充Worker健康。

裁定：默认开发researcher（SG）可读线索/任务，预算403是合法拒绝；另用独立开发admin配置验证预算，不在页面做角色提升。身份由后端校验；本机演示进入不是API认证。

已实现：Rust `api_read` 单命令，16类固定GET操作；无通用HTTP/Shell/fs能力。宿主从明确指定的隔离配置加载令牌并留在内存，默认3秒请求/1秒连接超时、512KiB响应上限、无代理/重定向；三契约/隔离模式前置核对。

已实现：类型化Client/DTO、字段许可与空值/未知总量投影；线索表/详情/证据/关系/复核历史接原公开API；计划/执行/日志/预算读原M2/M3状态。使用原Table、Drawer、Tabs、CSS和主题；客户/研发等19页保持Mock/未接线，当前路由有明确标识。业务写操作未开放。

已实现：独立launcher/supervisor，只管理当前新目录与自身Popen子进程。原M1/M2/M3源码没有本轮修改；只在隔离app外包GET-only中间件，非GET返回d13_read_only。正式SSO和所有真实Provider继续关闭。

验证：Node契约/字段/错误/分页/DTO测试10项通过；Rust闭合请求面/ID/查询测试3项通过。真实Python API已返回7条历史候选、3计划和3执行状态（completed、authorization_missing阻断、unsafe_resume待对账）。最终原生端到端结果以evidence/d1_3/e2e.json为准，不使用编译或旧报告替代。

审查修正：无Critical；两个Important已修正（详情/日志刷新、部分结果/游标提示）。补充同版本异常DTO拒绝与401统一清理。Windows连接失败与响应超时已按reqwest错误类型区分。没有放宽任何RBAC/来源/预算条件。

裁定：Worker样本在全新合成authority中通过原公开应用服务创建，含一次未发HTTP的合成预算预留，供needs_reconciliation展示；不能当真实采集或正式授权。关系/日志只读展示当前有界批次，明确后续页/partial；完整加载更多留待有界后续任务。

新鲜证据存evidence/d1_3（无令牌）；旧D1.2验收、截图和EXE保留。本次不提交、推送或进入D1.4。
