# M1.3｜新加坡地图来源决策

日期：2026-10-16。遵循 Architecture Baseline v1.0 / ADR-0001–0006。**本轮外部 HTTP 为 0；不把历史资料当作今日在线核实。**

## 决策

**推荐 Overture Places 作为新加坡下一次有界试点的主要地图来源，准入状态 conditional。** 不继续扩大 Overpass 专项研究，不同时实施另一条地图采集路线；Google 保持原有限制。推荐不等于已批准联网、已签发字段许可或已证明新加坡行业覆盖。

| 来源 | 本地可核实证据 | 直接阻碍 | 本轮结论 |
|---|---|---|---|
| Overture | 既有官方 Places v2 读取、标准化和幂等入库；5 条真实 MY 观测均保留 CDLA-Permissive-2.0 来源元数据；历史版本 2026-09-23.1 | SG 样本 0；当前 release/具体资产未核实；旧 Arrow 路径不能限制实际 HTTP 次数/传输总字节；尚无地图用途补充许可 | 主要候选，conditional |
| OSM | 27 条 MY 要素；ODbL 隔离存储；M1.1/M1.2 已有政策及最小输出审查 | SG 样本 0；选定实例当前运营方用途政策、实际最小输出仍 unknown | 暂缓；不推翻 OSM 数据本身的可用性 |
| Google | 已有接口验证及38个长期保留 Place ID | 当前项目许可门禁仅允许 ID/自身统计；不能把受限名称、坐标或衍生匹配建成长期客户目录 | 不用于本次长期关联闭环；不追加费用 |

## 许可与证据等级

- 依据既有 `TASK3_LICENSE_REVIEW.md`、`ACCEPTANCE_REPORT.md` 和正式 `source_records.source_metadata_json`，确认的是**历史项目事实和逐条许可标记**，不是对当前网站、所有 Overture 子来源或所有国家的无限授权。
- 官方参考入口：[Places](https://docs.overturemaps.org/guides/places/)、[署名](https://docs.overturemaps.org/attribution/)、[CDLA 2.0](https://cdla.dev/permissive-2-0/)。本轮没有打开这些页面；当前完整条款及适用资产须在后续批准范围内补证。
- 最小兼容层只接受所有 `sources[]` 都明确为 CDLA-Permissive-2.0、存在整条记录许可项的观测；混合 ODbL、缺失或不明许可均关闭该复用路径。不是宣称这些其他许可永久不可用，而是本阶段未实现它们的地图目的审查。
- `OvertureMapPermission` 复用 `RightsGrant`，精确绑定 Places release、国家、place 身份及字段，另外约束 API、地图展示、坐标和关联用途。没有安装正式许可对象；命令行参数/测试 fixture 不构成正式公司审批。
- CDLA-only 也不能绕过现有中央/CSV字段上限、期限、当前许可撤销或独立身份核实。Review 导出附来源与许可，销售导出另行阻断。

## 覆盖、坐标和展示

SG 覆盖、目标行业覆盖率、名称/地址完整度、新增价值及请求耗时均 **unknown**。不能拿 MY 的成功、全球地图宣传或测试数据替代 SG 实测。

使用原 `sg_west_tile8` 矩形；没有证据证明七条候选的工厂位于该范围。该区域来自缓存国界网格，不能命名为已核实的工业园/行政区。国界来源另保留原 ODbL 证据，不把它改写成 Places 的 CDLA 许可。

**Map Search Provider 是 Overture 数据读取；Map Display Provider 是未来地图底图/渲染服务。** 本轮不选择后者。API 的 `map_display=permitted` 仅代表经审查的地点字段展示用途，不批准底图服务、瓦片缓存、SDK、域名或商业服务条款。Google/OSM 禁止项没有被 Overture 分支放宽。

## 尚需闭合的关键条件

1. 新授权下确认当前官方 release、资产和许可；SG 行业覆盖只能届时实测。
2. 同一次试点的每个真实 HTTP 尝试与字节都经过既有唯一账本的有界传输包装；当前逻辑 extraction 记数不足以满足该条件。
3. 审批实际记录/版本的字段和关联/展示用途，在隔离目标中验证后再另批正式关系持久化。

不需要重新开发 ACRA、关系引擎或 MapPlace Schema；不需要等待其他国家接入。
