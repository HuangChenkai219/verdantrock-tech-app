# D16 专用投影封存契约

复用D15原申请，禁止真实GET/批准登记/正式写入。保留全部dirty成果。

1. 真实入口只能读取固定D15捕获宿主，不接受URL、路径、上传正文或调用方real标志；synthetic入口显式测试命名且固定synthetic存储。先写拒绝/成功测试。
2. 双摘要、请求/意图/结果/批准完整性和当前权利组成不可变review subject。原捕获时间只证明历史合法捕获；新的零请求、零费用one_time业务审批在当前窗口批准该subject，不修改旧窗口。
3. 复用现有AuthorizationRequest + 双人审批 + 员工UUID/RBAC。license_reference绑定subject SHA，source_version绑定wire观察；必须由当前有效SG admin复核并检查If-Match审批revision。seal不授予Worker/CRM/Sales权限。
4. 同一管理事务内重新校验审批/权利、插入原acra_observation_seal、审计、command回执。原Key查询恢复，按捕获意图自然键防重复。AcraReception仅为新protocol分支校验新授权；旧capture_authority不改。
5. synthetic定向验证Worker/BusinessIngress/已有查询API、拒绝、撤权、未知、回滚及回执。无新原生/真实数据声明。
6. 固定预检只读验证D15申请/URL/捕获代码SHA及业务代码清单；不安装批准、不联网。更新已有features/issues并生成矩阵/门禁，一份统一报告。

验收重点：审批创建/复核晚于捕获且只授予当前处理；拒绝过期/自批/身份漂移/源hash漂移/数据扩权；不将wire与projection互换；保留D14消耗记录及所有历史证据。
