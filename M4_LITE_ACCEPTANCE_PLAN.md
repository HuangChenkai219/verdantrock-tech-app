# M4-Lite｜桌面外壳开发准入验收计划

日期：2026-10-17。依据：用户批准的 M4-Lite / M4-Production 拆分、Architecture Baseline v1.0、六项 Accepted ADR。架构、业务契约和历史批准范围不变。

## 1. 范围与判定

M4-Lite 证明既有 Python 服务足以支持**隔离桌面开发**；不签发生产访问、数据源、联网调度或部署许可。M4-Production 另验正式身份、部署、来源准入、真实调度、恢复运维和生产数据安全。

- `READY_FOR_DESKTOP_SHELL`：全部最低证据具备，未发现无法隔离的 P0；仍需用户批准 D1 实施。
- `BLOCKED_BY_P0`：真实数据改变、越权外网、未隔离的关键安全/一致性问题。禁止用删除测试或改历史数据放行。
- `DEFERRED_NON_GATING`：已登记并安全隔离的非阻断问题，可与 READY 同时存在。
- 证据缺失则 assessment_state=incomplete，不伪称 READY，也不把未知证据编造成 P0。
- P0 只有经验证安全隔离且功能关闭才不阻断其他模块；不降低其自身标准。

## 2. 本次最小验收

| 检查 | 实施方法 | 合格条件 |
|---|---|---|
| 本机合法资料 | 正式库只读复制→localhost M3→M1 查询/Review | ACRA 7 候选可查；字段权限不扩张；Sales 0；不新增企业 |
| 标准化与去重 | 原 engine、ACRA、M1 测试；重复导入使用临时库 | 身份、地点不混为法人；UEN 幂等；无虚假坐标 |
| 关联与复核 | 原 M1/M3 隔离样本建议、确认、否决/暂缓、撤销、审计 | 可靠证据门禁；修订和幂等；不声称 SG 真实关系通过 |
| 实际业务联调 | 重跑 m3_2_local_trial：API 子进程+Worker 子进程+Mock ACRA | 配置→审批→发布→固定快照→到期执行→查询→HTTP Review 导出 |
| 独立 Worker | m2_offline_demo 真实定时、杀进程、检查点恢复 | 读取旧 7 条；不重新采集；幂等、skip_unchanged、6 个唯一步骤 |
| 请求不确定性 | m2_1_offline_demo 在保留预留后终止进程 | needs_reconciliation；恢复外发尝试 0；无重复额度 |
| 权限与安全 | 选定核心回归及 localhost 正式模式 | 开发凭证不能进生产；401/403/503；预算/授权/RightsGrant 保留 |
| 桌面接口 | 当前 OpenAPI、M1/M2/M3 契约、启动/停止/重连清单 | 不读内部 SQL，不暴露来源密钥/租约；不依赖真实 SSO |
| 历史保护 | 执行前后文件 SHA256；三库 RO integrity/FK/计数 | 三库和旧授权/回执/企业/人工判断全部不变 |

## 3. 测试与环境

新增 `scripts/m4_lite_acceptance.py` 只做隔离验收，不增加采集引擎或授权权威；`tests/test_m4_lite_acceptance.py` 检查准入分类，先观察 6 个缺实现失败，再实现并通过。

所有业务修改落入 data/test_tmp；证据落入被 Git 忽略的 data/diagnostics。`scripts/m3_offline_tests.py` 阻断外部 DNS/socket/requests，仅许可回环。Windows 工具沙箱对回环有影响时，在经审批的本机执行通道运行相同禁外网脚本，不移除网络限制变量。

选定回归覆盖 engine、ACRA service、M1、Overture 本地桥、M2、M2.1、M3、管理、发布和身份生命周期。不是再做整个历史全量回归；本轮结果不能覆盖未运行用例。

## 4. 延期和下一阶段

见 [Deferred Issues Register](DEFERRED_ISSUES_REGISTER.md)。P1 单次排查以半工程日为原则上限；有限排查无可靠证据即登记、安全关闭，不追加无限调查。P2 随桌面开发处理。

桌面正式视觉基准为只读 Workbuddy 模板。D1 应复用其 React/TypeScript/CSS 和交互，阶段计划见 [D1](docs/desktop/D1_DELIVERY_PLAN.md)。本轮只验收和准备，不创建 Tauri 工程。
