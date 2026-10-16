# M1.3｜实现报告

日期：2026-10-16。范围：已授权离线实现、既有真实资料只读审计及试点准备。未发起外部请求、未迁移/修改正式数据库、未启动调度。

## 已实现的业务接线

1. **Overture 地点兼容读取**：从既有 SourceRecord / Company / BusinessLocation 读取，输出独立稳定 `map_place` ID；不会把旧 Company 容器自动确认为法人，也不把注册地址认作工厂。
2. **字段用途投影**：复用 RightsGrant 与现有硬上限，绑定 release/国家/字段/期限。默认没有地图许可，返回不含内容的系统地点引用；缺许可、混合许可、来源歧义时不输出名称/坐标。未放宽 OSM/Google 策略。
3. **现有匹配及复核复用**：复用 ACRA 的保守名称相似度匹配，仅生成候选建议；既有关系日志支持 Overture 提议、确认、否决、暂缓、撤销、操作幂等及版本检查。确认仍要求匹配 UEN/地点的独立证据，不改变行业、生产、工厂或销售状态。
4. **有界离线样本入口**：`leads import-map-sample` 接受已另行合法取得的投影样本与声明清单，<=1 MiB、<=100 条、固定 SG 范围、精确点 bbox、地址国家 SG；拒绝电话/邮箱/网站等额外列。先验证整批，再在隔离库单事务中调用原 adapt_overture / persist。重导相同样本不更新旧版本/坐标，内容或版本变化停止等待复核。
5. **查询/导出/API**：原查询支持 Overture；Review CSV 只导出获准名称、来源及 synthetic 标志，不含联系方式/坐标，不批准 sales。M3 原 MapPlace 支持 `provider=overture`，投影合法名称、地址、坐标、分类、来源及字段证据，地址类型与精度未知时原样 unknown。
6. **最小读取配置**：OvertureAdapter 新增固定 `minimal_map` 九列投影，旧 `legacy` 默认行为不变；此为 Parquet 列裁剪，**不是已经验证的服务端最小化或硬传输预算**。
7. **只读审计入口**：`scripts/m1_3_audit.py` 输出当前真实资料、完整性、非执行提案及缺口，不含 Execute/授权签发功能。

## 修改文件

| 文件 | 作用 |
|---|---|
| `src/verdantrock_leads/lead_collection/overture_bridge.py` | 新增只读兼容层及地图用途补充门禁 |
| `src/verdantrock_leads/lead_collection/map_sample.py` | 新增有界离线文件验证，复用旧适配和持久化 |
| `lead_collection/service.py`、`contracts.py`、`relationships.py`、`cli.py`（同包） | 统一查询、字段证据、Provider 关系检查、原复核/导出/CLI 扩展 |
| `src/verdantrock_leads/providers.py`、`multi_source/overture.py`（同主包） | 可选固定九列投影，保留原默认 |
| `src/verdantrock_leads/api/app.py`、`api/contracts.py`（同主包） | 原地图/建议/详情接口兼容；许可只由后台配置注入 |
| `scripts/m1_3_audit.py` | 无联网的真实资料及执行条件审计 |
| `tests/test_m1_3_overture.py`、`test_m1_3_sample.py`、`test_m1_3_api.py`（同 tests 目录） | 隔离业务、许可、幂等和 API 回归 |
| `docs/api/lead-http.v1.m1_3.openapi.json` | 新增当前兼容快照；不覆盖原 M3/M2.1 快照 |
| `docs/plans/2026-10-16-m1-3-integration.md` | 有界实施计划 |

## 兼容保护

旧存储的 same_source 更新只刷新来源版本/元数据，不同步名称/地址/坐标。为避免将旧字段冒充最新证据，本兼容层对 Company.updated_at 晚于来源首次提取的旧式刷新关闭字段复用；不修改旧入库规则，不清理旧数据。多来源 Company 无法证明逐字段归属时同样关闭。

新离线入口保留样本 hash、声明资产 URL、授权引用、时间和 synthetic 标记。清单是**操作人声明**，不是独立官方真实性证明；需要与后续真实调用回执核对。它不能生成调用授权，也不能绕过正式库写入保护。

没有新增数据库结构、Provider 引擎、预算权威、真实授权或来源启用配置。`lead-collection.v1`、`lead-http.v1` 保持兼容；没有接线 M2 的新真实 Provider。

测试与验收结果见 `M1_3_ACCEPTANCE_REPORT.md`；当前真实数据结论见 `M1_3_INTEGRATION_REPORT.md`。
