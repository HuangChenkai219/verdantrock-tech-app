# D1.4-A 人工复核实施报告

日期：2026-10-18。基于已验收D1.3，范围仅为Windows隔离开发环境的登记候选人工复核闭环；正式发行仍 Deferred / Pending Owner Approval。本次不实施D1.4-B。

## 接线与最小接口扩展

核实M3已有 `POST /v1/reviews/registrations/{candidate_id}`，原生支持confirm/reject/defer/undo、RBAC、Idempotency-Key、If-Match、独立证据及审计。所有写入仍调用既有 `LeadCollectionService.review_registration` / `ACRAService`，没有另建状态机、身份或业务表。

经独立代码审查，增加两个只读公开接口：

- `GET /v1/reviews/registrations/{candidate_id}/capabilities`：从现有来源权利、latest action、撤销一致性及服务端RBAC投影当前版本、维度、动作和阻断原因。界面不自行计算角色权限。confirm仍需独立证据与使用权，返回动作不等于无条件准入。
- `GET /v1/reviews/registrations/{candidate_id}/operations/{operation_id}`：查询现有ReviewAction幂等日志。只允许当前有复核权限、同一国家范围、同一候选且属于本人操作；不执行或重发命令。not_found不是允许重试的证明。

POST回执兼容新增operation_id；历史日志不迁移、不重写，查询从已绑定日志补投影该键。actor继续由M3身份确定，不接受前端actor字段。OpenAPI新快照与API变化见 [覆盖清单](D1_4A_API_COVERAGE.md)。

## 桌面实现

原详情Drawer的“基本资料/审核记录”接入ReviewPanel，复用原Table、Modal、Tabs、表单CSS和主题，新增行业/生产/工厂状态展示、三类决定、受控撤销、完整审计行详情及自动刷新。销售维度未进入原生写命令，导出/同步/批量审核/调度仍关闭。

Rust仅新增 `api_review` 固定登记复核命令；ReadRequest增加两个固定GET操作。原生枚举不接受URL/method/headers/actor、sales或其他业务命令；固定localhost、无代理/重定向、禁HTTP自动重试、1秒连接/3秒请求超时、512KiB响应限制。能力列表仅allow-api-read与allow-api-review，CSP及文件/Shell边界不放宽。

写入必须由宿主隔离配置显式review_writes=true开启，默认D1.3保持只读；每次仍验证开发模式与三个v1契约。隔离API也仅放行指定登记复核POST及industry/production/factory，其他非GET拒绝。没有解锁正式认证或生产库。

ReviewFlow仅管理投递状态：提交前保存候选/版本/UUID操作键，不保存理由、证据内容、密码或token；每个服务端开发身份共享一个在途控制器，跨Tab/Drawer不重复提交，成功回执与终态反馈按候选隔离展示。持久化失败即禁用提交。只在收到匹配candidate_id、operation_id和动作版本的真实回执后显示成功。401/403/409/422等明确拒绝显示原code/request_id并重新读取；传输错误、超时或不可信响应保持pending，先查回执。重载后仍可查询，查询未找到则保持锁定。

原生实测发现Tauri custom-protocol IPC在页面重载时可能回退postMessage并再次调用宿主。除现有后端幂等外，新增宿主按操作键的一次投递集合，重复IPC仅返回review_result_query_required，不再次POST。最多1000个操作键/宿主进程，达到限制安全拒绝。重新打开应用也不得绕过保留的pending去盲目重试。

## 隔离运行与审查

复用 `scripts/d1_3_desktop.py` 与 `desktop/scripts/launch-d13.ps1`，仅显式 `--review-writes` / `-ReviewWrites` 创建新的可复核环境；开发身份按环境唯一，短时有效。API/fixture Worker独立运行，只管理所属进程；原生产三库只读backup，来源HTTP由离线守卫禁止。

独立审查未发现Critical，两个Important已修复并加回归：回执操作键匹配、关闭重开面板的在途状态同步。原生故障场景额外发现并修复IPC重复分发。既有其他未提交成果保留；未提交、推送、部署或创建正式安装包。

实际验证与限制见 [验收报告](D1_4A_ACCEPTANCE.md)，保留所有失败诊断及最终证据，不将先前失败覆盖成成功。当前只对本轮相关M1/M3、Node及Rust测试作通过声明，没有重跑全仓库历史Python测试。
