# D13 实施计划

范围：当前官方文档及目录只读核验已获准；真实 API、PBF 下载、定制申请尚未批准。保留现有脏工作区，不提交或覆盖历史成果。

1. 固定 Datastore 单 GET 提案、严格响应封存适配；复用 D12 seal/Provider/Worker/BusinessIngress，不制造 Filtered Download 回执。
2. 为现有本地 PBF 解析结果增加独立文件证据投影，接入原 ODbL package/Worker，不虚构 Overpass wire。
3. 更新现有来源状态页面；针对响应、许可、回执、PBF 身份与失败路径测试；一次 Windows 受影响功能验收。
4. 更新唯一功能目录、原问题台账、派生矩阵及统一报告，停止在独立真实执行审批边界。

验收：离线适配与实际桌面状态可验证；真实新获取、业务提交和重启必须分别标记，未执行不宣称通过。

Ruling：继续使用用户指定且有未提交成果的工作区，不另建空 worktree；不自动 commit。Datastore 响应未提供数据集发布时间时，以响应摘要记录观察版本，发布时间未知，禁止伪造官方版本。

进度：Datastore专用接收/原Worker已实现；PBF文件证据/原ODbL已实现。一次原生阶段验收13个具体检查通过，仅1条synthetic测试候选；无真实新获取。最终只读独立复核1项Important（新PBF文件证据误触发同对象版本冲突）和1项Minor（异常result容器未走验证审计）均RED→GREEN修复，34项定向测试通过。当前准备卡旧六GET路线同步改为单GET权威提案；未开展新采集、部署或提交。
