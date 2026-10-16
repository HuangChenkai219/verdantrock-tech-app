# M1.1｜新加坡 OSM 来源准入核查

日期：2026-10-15。遵守 Architecture Baseline v1.0、ADR-0001–0006。**仅离线审计；没有访问下列链接、探测服务或调用企业 API。**

## 1. 准入结论

**当前不能进入正式有界采集。** 可运行离线 Preflight / Prepare / Verify；Execute 返回 `blocked_source_admission`，不会发出请求。M1 的业务契约保留，不因准入暂缓推翻。

尚缺：选定服务运营方当前政策、具体用途许可评审、可验证的服务端字段投影、新的实际执行授权和获准联网环境。本轮未签发授权、预留额度或启用 SG Provider。历史公开接口可用或开放数据许可存在，均不能替代这些检查。

## 2. 四份 M1 文档与实际实现审阅

已审阅 `M1_IMPLEMENTATION_REPORT.md`、`M1_CONTRACT_SPEC.md`、`M1_SG_SOURCE_TRIAL_PLAN.md`、`M1_ACCEPTANCE_REPORT.md`，并对照 OSMSource、Transport、UsageLedger、OnlinePolicy、Router 与应用服务。

| 项目 | 本地证据 | 当前判断 |
|---|---|---|
| 选定端点 | `config/providers.yaml` 与 `source_reliability.yaml` 均为 `https://maps.mail.ru/osm/tools/overpass/api/interpreter` | URL 配置一致；当前可用性 unknown |
| 运营服务准入 | legacy/private_coffee/overpass_de 均 `use_review: pending` | 未批准；不自动切端点 |
| 历史服务事实 | MY 曾采集；SG 历史请求504 | 不证明今日服务不可用、地区零要素或网关内部原因 |
| 数据许可记录 | OSM 独立 ODbL 库、ODbL-1.0、版权链接及署名存在 | 既有记录可追溯；本轮未核实最新政策/法律文本 |
| 新用途 | M1 关联需额外 RelationshipPermission 与独立证据 | 关系派生、统一 API、导出等用途不能一概默认允许 |
| 当前旧查询 | `overpass_query` 生成 `out meta center`，默认标签文件含7类 | 不能直接作为本试点请求 |
| 当前权限硬上限 | OSM 仅允许独立 `odbl` 去向；central/csv/log 禁止 | 保留，不以配置或试点授权放宽 |

上述是当前源码与本地历史证据的结论，不是最新官方服务政策确认。历史报告保留原始日期/状态，没有改写。

## 3. 接收最小化：已确认的问题

1. `out meta center` 请求贡献者元数据；现有适配器不保留 `user/uid`，**不代表服务器没有发送、客户端没有接收**。`changeset` 也非本次必要字段。
2. 旧输出接收任意 tags，适配器会提取电话、邮箱、网站、地址、description，并把全部 tags 放入 metadata。只在入库前删除不能证明接收最小化。
3. 即使改成 `out body center` 或 `out tags`，也不能仅凭这些名称认定具备标签白名单投影。完整 geometries/nodes/members 亦非本试点必要资料。
4. 旧 Transport 使用流式分块后检查长度，默认8MiB；不能把计划中的1MiB写成已经验证的严格线缆接收上限。后续真实入口需检查 Content-Length/分块/压缩后字节/达到边界的停止语义；不关闭TLS、不自动跟随重定向。

本轮未改旧协议。新增**离线接收格式验收上限**：只准 type/id、必要坐标或 center、对象版本/时间，以及 name/name:en、ref:uen 与三个选中行业标签。排除 operator、联系方式、地址、任意说明、贡献者和其他标签。它会检查整个已解码响应，包括第100条之后的尾部，再复用 `adapt_osm`；超过100只处理前100并标partial。

**这个校验器不是服务端投影实现，也不能阻止不必要字段先到达客户端。** 必须先用官方协议证明服务器能输出获准白名单，并经离线响应契约测试，再绑定真实执行。名称白名单也不能保证每个自由文本值均非个人资料；用途与个人数据风险仍需审查。未知情况下保持阻断，不默认接收全部字段再删除。

## 4. 许可与去向评审清单

| 动作 | 现有约束与下一次需确认的内容 |
|---|---|
| 发起请求/接收 | 运营方服务政策与公司内部用途、输出最小化、识别性User-Agent、限额/等待规定 |
| 保存 | ODbL来源隔离、对象ID/版本/提取时间/来源URL、许可与署名；不得当无限制CRM授权 |
| 关联 | 名称/距离/同标签仅建议；ref:uen亦需核实。关系使用权与独立经营证据分别通过，不改变原主体 |
| 展示 | 保留“© OpenStreetMap contributors”、许可入口及必要来源提示；具体终端/桌面/API表现另审查 |
| review导出 | 当前只导出获准ACRA名称/系统状态；禁止OSM内容及衍生关系CSV |
| sales导出 | 继续独立销售准入与字段权利门禁；登记/地图命中不自动获得销售资格 |
| API/日志/缓存 | 不将OSM原始内容写普通日志、中央主档、任意API或缓存；M3须逐去向评审 |

ODbL衍生数据库、公开使用、署名/共享等具体义务应按实际组合与发布方式审阅；独立存储并不免除这些义务。本轮不作未经当前官方文本核实的最终法律结论。

## 5. 待单独批准的有限文档核查计划

拟先只读以下**5个具体页面，最多5次HTTP尝试**；每页接收上限256KiB、合计1.25MiB、不重试、不自动跟随重定向、不访问企业数据接口或地图页面、不下载附件。失败/截断/重定向即标未完成，另报所需范围；本轮全部未执行。

| 页面 | 用途 |
|---|---|
| [OSM Copyright](https://www.openstreetmap.org/copyright) | 当前许可入口、署名与第三方权利提示 |
| [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | 保存、组合、衍生/公开使用义务 |
| [OSMF Attribution Guidelines](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines) | 内部展示、未来地图/输出署名要求 |
| [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API) | 实例与运营政策入口，核查是否仍列出当前实例 |
| [Overpass QL](https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL) | 具名字段投影/CSV或convert输出的实际语义、中心点/版本兼容性 |

**选定实例运营方的正式条款URL目前 unknown。** 实例列表或历史“any project”备注不是运营方最新许可承诺。先从获准页面找到明确入口，提交其精确URL及追加有限访问计划，再申请批准；不猜URL、不把 `/api/interpreter` 作为条款探测入口。用户也可直接提供合法取得、日期与来源清晰的条款快照。

这5次仅是拟议文档研究预算，不是已批准请求，更不消费或扩充未来1次采集额度。即使文档阶段获批，也不代表地图采集获批。

## 6. 区域与七候选关联证据

保留 `sg_west_tile8` 及原bbox，来源是已校验缓存SG行政边界4×4分块第8块，不将其命名成已证实的裕廊工业区。旧2016行政快照不代表实时工厂边界。本地没有SG地图样本、设施地址或独立法人经营关系证据，故不能证实其工业设施密度，也不能保证覆盖七候选。

七候选：3条主23951、1条次23951、3条主23959；全部 Live Company / Local Company，生产、工厂和经营地点关系未独立确认，销售为pending。现有建议0、持久化关系0，见执行计划的逐项核实表。不能为增加匹配而变更区域或认定企业已经在该区经营。

## 7. Overture 后备评估

如运营方不允许用途、无法提供足够接收最小化或长期不可用，则停止OSM路线。下一步可**另行评估**同一bbox的Overture Places v2：复用现有Adapter、DuckDB区域投影和逐记录许可；先核实SG覆盖、当期版本/字段、工业类别及ODbL行政边界组合权利，再提交独立范围/资源/授权。

当前Overture仅有MY真实验收，SG能力、同区设施覆盖和许可组合仍unknown。本轮没有实现/启用备用、不发起STAC或下载请求，也不声称它覆盖更好。
