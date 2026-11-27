# GLOBAL-LEADS-ACCELERATION-07｜开发 Owner 权威收口与 D22 退役

2026-11-24（北京时间）。**专项结论 CONDITIONAL。** 当前代码入口将 D22 作为 `LEGACY_RETIRED / READ_ONLY_ARCHIVE`，DEV_LOCAL 仍为唯一开发 Owner 权威。D22 旧启动器和管理器状态已实测，回归只在隔离环境运行。未重启实际 DEV_LOCAL 桌面或 Worker，未对 Windows ACL 施加只读策略，未运行历史 EXE。正式生产部署仍待未来批准。[机器核验](evidence/global_leads_acceleration_07/verification.json) · [GLOBAL-06 历史结论](GLOBAL-LEADS-ACCELERATION-06_ACCEPTANCE_REPORT.md)

## 当前身份和执行权威

只读核验 DEV_LOCAL 仅有一条有效 Owner，当前 Windows 用户与原身份绑定匹配，沿用 `31d5cc98-770e-4e9d-ae15-114c393627d8`，原会话仍有效。复开和无需重新登记由原 Bootstrap 的临时库回归验证。没有重新登记、转移 Token、读取 DPAPI 或改动身份文件。实际 DEV_LOCAL GUI 重开 **NOT RUN**，以免碰触现存队列。

D22 与 DEV_LOCAL 的 Management bound_path、Worker authority_path 及 authority ID 各自独立。D22 留存 14 条 Run，其中 9 完成、4 取消、1 阻塞，0 Usage，3 条历史 Challenge，2 个 Pending。没有发现 D22 队列中、执行中或等待不确定结果对账的 Run，现场也未发现可归属 D22 的活动进程。本轮没有停止进程。DEV_LOCAL 的排队（2）、待对账（1）、账本已预留（1）均按原状态保留。未将旧阻塞状态改为完成。

## 实施与验收范围

- [归档身份](../../../src/verdantrock_leads/legacy_archive.py)固定原工作区 UUID、规范目录和 Worker authority ID。数据库门禁与原 Management/Worker 自身路径绑定并用，拒绝通过原数据库文件别名或绑定同一个已退役的 Worker authority 启动。未使用工作区 JSON、用户参数或前端开关作为信任依据。
- [旧启动器](../../../scripts/d22_windows.py)退出并提示 DEV_LOCAL。[工作区管理器](../../../scripts/d4_workspaces.py)在写操作日记前拒绝启动，内部 supervisor 和 child 同样拒绝。[桌面运行入口](../../../scripts/d1_3_desktop.py)在 API、Worker 或 supervisor 装配前拒绝。管理器仍可显示历史摘要及读历史回执，已有运行的安全停止流程保留。
- [OwnerRuntime](../../../src/verdantrock_leads/management/owner_runtime.py)、[Owner 装配](../../../scripts/d22_environment.py)、[Host 准备](../../../scripts/d22_owner_host.py)、[旧重绑](../../../scripts/d22_fix_rebind.py)拒绝在 D22 启用宿主或执行 Owner 操作。旧签名、Challenge 和会话无法进入该运行路径。[Management](../../../src/verdantrock_leads/management/service.py)及[Worker Store](../../../src/verdantrock_leads/worker/store.py)禁止装配归档库，现有 Worker 错误契约登记拒绝原因。开发 Owner、真实来源权利和预算审批继续独立。GLOBAL-06 的跨工作区签发设计终止，保留历史报告原文。
- DEV_LOCAL 保留原启动器、桌面包、Worker、UsageLedger、租约、心跳、fencing、检查点、暂停/停止/恢复和回执链。没有替换 Worker 或改变预算及 UNKNOWN 规则。实际历史进程、备份源码或其他平台文件访问仍取决于原系统边界，应用门禁不能替代文件 ACL。

## 测试、保护和后续边界

覆盖 O01–O03、O06 的现场只读核验和 O04–O05 的隔离 Bootstrap 回归。D01–D07 由启动、Owner 和数据库装配门禁覆盖，D08 由原库指纹证明。W01–W04 为 DEV_LOCAL 模拟任务、既有 Worker 与回执回归，W05–W06 为归档启动及 Store 拒绝，W07–W08 由离线拦截与保护核验提供证据。首次红测记录旧启动及日志缺口。[首次失败](evidence/global_leads_acceleration_07/red.xml) · [Owner 与退役](evidence/global_leads_acceleration_07/owner.xml) · [主回归](evidence/global_leads_acceleration_07/regression.xml)

正式库、D22 与 DEV_LOCAL 受核验数据库及授权材料只读，前后摘要、Git 状态和具体测试计数见机器记录。原始 ACRA CSV 本轮未打开或使用，未重签来源授权、延长保留期限、封存、执行 Worker 或入库。原期限为 2026-11-25 12:04:38.076735（北京时间），期限仍按原记录生效。真实外部 HTTP 及真实 Worker 执行均为 0。未提交或推送 Git。
