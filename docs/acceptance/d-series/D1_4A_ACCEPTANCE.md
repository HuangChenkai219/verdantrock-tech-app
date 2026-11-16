# D1.4-A 人工复核验收报告

日期：2026-10-18。结论：**Windows Tauri隔离人工复核业务闭环通过本轮技术验收**。仅允许开发副本写入；不开放正式生产写入、不启用真实来源、不进入D1.4-B。

交付：`artifacts/windows/verdantrock-desktop-d14a.exe`，14,992,896 bytes，SHA-256 `e6e04faa54768c6015f0eeac4d58193a8a7c22320b1513c11afc0efde2a2d7aa`。与两组最终原生验收EXE哈希一致，见 [delivery.json](../../../desktop/evidence/d1_4a/delivery.json)。未签名开发EXE；无安装器/macOS/签名/更新/正式发行声明，Release继续Deferred / Pending Owner Approval。

## 实际验收

主证据：[原生端到端JSON](../../../desktop/evidence/d1_4a/e2e.json)、[运行日志](../../../desktop/evidence/d1_4a/e2e-run.log)、[原生错误界面JSON](../../../desktop/evidence/d1_4a/e2e-errors.json)、[错误界面运行日志](../../../desktop/evidence/d1_4a/e2e-errors.log)。均运行真实Windows EXE/WebView2、原生IPC与实际localhost Python API，不以Mock或编译代替。

| 验收项 | 实际结果 |
|---|---|
| 候选与证据 | 读取7条既有ACRA历史候选副本；来源许可、署名、blocked_fields保留；来源验证Tab实查 |
| 有权限人工复核 | researcher/SG开发身份通过表单确认industry；独立证据网址、权利依据与理由进入原业务服务；操作者由后台身份确定 |
| 真实持久化 | 原生重新查询industry=confirmed；测试进程只读SQLite核对ACRAAction与ReviewAction日志，非前端自改状态 |
| 撤销与审计 | 表单撤销最近行业确认，industry恢复unknown；新undo动作引用原确认action_id，actor/UTC时间/理由/证据及撤销引用可读；审计行详情Modal实查完整内容 |
| 刷新 | 成功及明确拒绝后刷新列表、详情、能力/版本与审计；列表仍staged时保留后端原状态，不把维度确认冒充客户资格 |
| 重复提交 | 同一原生操作键再次调用要求查询，不再次POST；公开后端同键同参数replayed=true且审计不增加，同键异参数409；与旧版本的新键也409 |
| 401/403 | 缺失身份401；readonly写入403，界面无可执行动作并显示服务端阻断；没有前端升权 |
| 409/422界面 | 在真实表单触发过期版本409/revision_conflict及独立证据条件422/independent_evidence_required；显示真实错误/request_id，无成功提示，无额外持久化 |
| 超时 | 本地传输夹具在原业务服务已提交后延迟响应5秒；宿主3秒超时，前端GET查询持久化回执确认结果，实际POST仅1次 |
| 页面中断 | 提交后重载WebView；持久化pending恢复，用户只查询提交结果；成功找到同操作键回执，没有重发POST |
| 服务断连 | 停止所属API/Worker，原生返回api_disconnected，界面清除真实行且不补Mock |
| 请求面 | 原生拒绝sales、actor、任意URL/method等额外字段；API包装层仅允许隔离登记复核POST，不放开导出/计划/调度 |
| D1.3回归 | 原有线索/详情/证据/建议/地点/复核/关系及Worker计划/运行/日志/预算读取实调；预算研究角色403继续有效 |
| 全部页面 | 最终EXE遍历五主导航/22路由，main可见且pageErrors为空；未删客户/研发等页面 |

主验收副本持久化4个独立动作及4条唯一操作回执：确认、撤销、响应超时样本、页面中断样本。其后错误界面验收追加1个明确标注的“第二复核者版本冲突”defer夹具，两个被拒绝UI请求本身不追加动作；不能将这些隔离演练视为正式人工结论。确认测试使用 `.invalid` 合成独立证据网址，没有访问该网站；仅验证规则与技术闭环，不证明真实生产/工厂。

## 测试、构建与诊断

- Python：M1应用/M3 API及新增接口共 **55项通过**，见 [backend-tests.log](../../../desktop/evidence/d1_4a/backend-tests.log)。新增接口先行404失败记录保留在backend-red.log。
- Node：字段/错误/读接口、真实回执、投递状态、异操作回执拒绝、Drawer卸载重开、候选间回执隔离等 **17项通过**，见 [frontend-tests.log](../../../desktop/evidence/d1_4a/frontend-tests.log)。
- Rust：固定请求面、ID/参数及IPC重复分发保护 **5项通过**，见 [rust-tests.log](../../../desktop/evidence/d1_4a/rust-tests.log)。
- TypeScript/Vite与Windows `build --debug --no-bundle`通过，见 [windows-build.log](../../../desktop/evidence/d1_4a/windows-build.log)。保留>500kB chunk体积提示，没有为此改栈或进行无关升级。

没有重跑整个历史Python测试库，不将旧205/830等数量计入本轮。原生首次发现IPC回退重复分发的失败保留为e2e-initial-ipc-fallback.*，后来错误页面定位器问题保留为e2e-error-locator.*；最终结论只采用completed=true且哈希匹配的两组证据。

## 数据与安全完整性

[integrity.json](../../../desktop/evidence/d1_4a/integrity.json)核对：正式leads/osm_leads/acra_tasks三库前后SHA-256一致；Workbuddy原项目74文件和26张冻结截图不变；全部原CSS不变；288个既有源码/配置指纹无范围外修改。隔离SQLite integrity_check=ok、foreign_key_check为空，复制的历史ACRA runs/calls及Provider runs/usage原行均保留，7候选sales_approval保持原值。

原生权限仅allow-api-read和allow-api-review，无通用HTTP插件、Shell、文件权限或通配CORS，CSP不放宽。令牌仅宿主运行配置/内存，原生测试Web Storage无token/输入密码；dist与EXE扫描未含本轮开发令牌或数据库资源。关闭桌面不杀共享后台，启动/停止只管理所属环境。测试回执external_http_requests=0且离线守卫禁止外网；这是受控执行证据，不是网络抓包结论。

独立审查的两个Important均已修复并有回归测试；原生IPC回退问题另加宿主一次分发保护。未发现需降级绕过的P0，此结论不是全仓库安全认证。

## 接入范围与保留问题

已接：行业/生产/工厂维度的confirm/reject/defer入口、后端允许的最近动作undo、审计与完整详情、自动刷新、不确定结果查询；实际UI成功取证覆盖confirm/defer/undo，reject复用原服务，本轮未单独取得reject的UI成功案例。

仍Mock/未接：其他19页、销售准入、批量审核、关系写入、导出/同步、任务写入/调度、真实地图/Provider/SSO。任务/日志只读保留；未知总量/字段与权限拒绝如实显示。完整范围见 [API变化](D1_4A_API_COVERAGE.md)。

延期：历史仍有界批次；不确定操作若查询not_found继续锁定，人工对账流程待后续定义；只撤销最近符合后端条件的动作；宿主最多1000个写操作键，限制后拒绝，重启不能用来跳过pending对账。既有Router moderate、原模板UI瑕疵及Release项目仍登记。Windows 1440×900实际查看截图，不宣称逐像素匹配、全尺寸重验或macOS通过。

启动方式见 [README](../../../desktop/README.md)，后续仅提供 [下一阶段准备清单](D1_4B_READINESS.md)；没有自动执行下一阶段、远程推送、部署或正式发行。

交付启动器已另行实跑：新隔离环境返回7条候选及三类复核维度，可见Windows窗口标题为D1.4-A隔离人工复核版，见 [launcher.json](../../../desktop/evidence/d1_4a/launcher.json)。验收后已关闭该窗口并通过精确所属目录停止API/Worker；相关正常停止回执保存在证据目录。
