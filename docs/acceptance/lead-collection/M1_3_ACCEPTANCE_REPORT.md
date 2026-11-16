# M1.3｜验收报告

日期：2026-10-16。

## 结论

**本轮已批准的离线集成工作完成；M1 的真实新加坡双来源业务验收尚未通过。** 推荐 Overture 作为下一次主要地图来源，状态 conditional。没有将 synthetic 示例或历史 MY 观测算作 SG 实采成功。

| 验收项 | 结果 |
|---|---|
| 统一服务接入 Overture 地点 | 已实现；复用原存储、适配及匹配 |
| 地点/法人隔离、稳定ID | 隔离测试通过；不自动确认生产或销售 |
| 可追溯关联建议、人工复核/撤销 | 已通过隔离业务与 HTTP 测试 |
| 字段许可、来源版本/歧义保护 | 缺失/过期/异版/混合许可拒绝；旧字段不假充新版本 |
| 合规 Review 输出与 sales 分离 | 隔离测试通过；synthetic 显式标识 |
| M3 MapPlace/地图API | 兼容；地址类型和坐标精度 unknown，Google/OSM 原限制保留 |
| 新加坡真实地图资料 | 0；未批准本轮外部请求 |
| 真实关联建议 / 独立证据关联 | 0 / 0；七条候选关联结论 unknown |
| 正式来源启用、授权、迁移 | 均未执行 |

## 实际测试

使用 `scripts/m3_offline_tests.py` 阻断外部 DNS/TCP 及 Provider HTTP，仅允许 Windows asyncio/TestClient 必需的回环套接字。API 测试使用获准的本机回环执行权限；没有删除网络限制或更换外网通道。

- 首批新增测试先在缺少实现时失败：11 failed，见 `data/diagnostics/m1_3_red.xml`。
- 最小实现与原 M1：43 passed，见 `m1_3_green.xml`。
- 新 API/关系及原 M3：36 passed，见 `m1_3_api.xml`。
- 后续样本/许可/原 Provider 定向验证：59 passed，见 `m1_3_ingress2.xml`。
- **冻结后的完整回归：685 passed，0 failures/errors/skips，410.31秒**，见 `data/diagnostics/m1_3_final_tests.xml`。保留原660项，新增25项。

上述各轮测试相互重叠，不累加为新的真实样本或独立测试数量。名称相似度、fixture许可和 example.invalid 独立证据只用于隔离测试。

## 数据与历史保护

只读基线 `data/diagnostics/m1_3_before.json`；结束核验 `data/diagnostics/m1_3_integrity.json`。**三份正式数据库 SHA256、表计数、迁移版本实际均与基线完全一致**，integrity_check=ok、foreign_key_check=0。版本保留 0007 / osm0001 / acra_batch0002。

499个受保护旧文件中，仅8个计划内源码文件发生变化；其他491个原文件哈希不变，无缺失文件、无意外变更。旧授权、调用、诊断JSON、历史TASK验收及架构文档均在保护集合内。当前OpenAPI与新增快照实际一致。

基线实际为：5条 Company、27条OSM、38个Google Place ID、7条ACRA候选、**46条复核事项**、33条字段证据。46是任务5.2.12新增4条后的当前数量，不沿用较早42的口径。21项既有核实计划、来源观察、人工动作、ACRA任务与旧授权/预算/claimed记录保留。

没有修改正式人工核实结论、增加销售资格或重置调用额度；没有数据库迁移、新授权或新来源配置启用。既有六项 ADR 未修改。

## 交付索引

1. `M1_3_IMPLEMENTATION_REPORT.md`：代码职责及兼容保护。
2. `M1_3_SOURCE_DECISION.md`：推荐来源、历史许可依据与未知项。
3. `M1_3_INTEGRATION_REPORT.md`：七条真实候选和隔离闭环口径。
4. `M1_3_LIVE_TRIAL_PLAN.md`：精确范围、拟议24次/32MiB包、传输门禁缺口及本机命令。
5. 本报告：验收与边界。

## M1 业务验收前剩余条件

在新授权及实际传输硬限额就绪后获取一组合法 SG 地点资料；核对当前release/资产与字段许可；对真实地图样本进行关联建议/本地幂等验证。若无可靠匹配，保留unknown；真实关系确认和正式库持久化继续需要单独明确授权。

本轮完成后停止，不执行下一阶段、全国采集、正式每日调度、桌面或云端开发。
