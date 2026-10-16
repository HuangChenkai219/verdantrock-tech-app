# M1.2｜下一动作：选择C，先取得最小外部确认包

日期：2026-10-15。**唯一推荐C。** 不在本轮启动真实OSM采集、Overture接入或M2/M3/D1。

## 1. 为什么选择C

当前Codex进程明确禁网，5个已获准文档GET均未执行。现有历史报告支持继续研究OSM，但不能证明当下运营政策或QL最小输出语义。尚无证据证明OSM路线不可行，因此不因本执行环境受限而直接转向B；也不把社区历史描述或本地合成CSV当A的准入依据。

本轮已经给出完整的问题清单、CSV候选、兼容验证和停止条件。**不建议再安排一轮纯离线OSM通用开发**；需要的是一份外部证据包，取得后集中做一次准入决定和必要兼容装配。

## 2. 最小外部确认动作（同一批完成）

在确实获准出站HTTPS的独立本机环境，由用户或获准执行端完成当前已批准的5页读取，并提供以下安全材料：

| 现有授权内页面 | 必须带回的证据 |
|---|---|
| [OSM Copyright](https://www.openstreetmap.org/copyright) | 许可与署名入口、实际URL、获取日期/HTTP状态/字节数 |
| [ODbL](https://opendatacommons.org/licenses/odbl/1-0/) | 内部/公开使用、派生数据库、Produced Work及告知/共享义务的相关正文 |
| [Attribution Guidelines](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines) | 内部工具、未来地图/输出的适用署名指引 |
| [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API) | VK Maps实例条目是否存在、端点、用途原文、更新时间/可用性声明、运营方政策入口（若有） |
| [Overpass QL](https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL) | CSV投影/特殊元字段/center/转义/count完整性相关正文 |

**不需要为这同一5页范围重复申请业务授权**，但执行环境本身必须允许联网。仍为每页1次、总5次、每页256KiB/合计1.25MiB；不重试或自动跟随重定向，不加载页面关联资源、点击额外链接或请求企业API。普通浏览器加载可能发出其他资源请求，不能把它算成严格的单次文档GET；应使用具备上述界限的直接GET方式或提供已经合法取得的快照。

响应为空、超限、重定向、网络/HTTP错误均原样记录安全统计并停止该页，不通过替换URL/搜索引擎缓存扩大范围。不要发送密钥、代理凭据、Cookie或任意企业资料；无需访问受限网络来验证这五页。

### 如果五页内没有运营方直接政策

首先记录“社区说明已取得、运营方政策仍未找到”，不能编造合同URL。若页面给出运营方政策链接，提交**该精确URL、一次GET、256KiB、0重试/0重定向**的追加计划，等待批准后访问；本轮不擅自扩展。

若没有明确链接，应由用户通过可核实的运营方渠道请求确认；不把Wiki编辑者当运营方，不猜联系邮箱。以下咨询可一次覆盖用途与协议，**本轮未发送**：

> We are preparing one internal company research query against the VK Maps Overpass instance at https://maps.mail.ru/osm/tools/overpass/api/interpreter. The scope is a fixed small Singapore rectangle, selecting concrete works and concrete plants only. The trial would make one POST attempt, with no retries or parallel queries, a 25-second query timeout, a 1 MiB client response limit and at most 100 processed objects. Is this internal business research use permitted under your current instance policy, and where is that policy published? We propose explicitly selected CSV columns for element type/ID, coordinates or centre, object version/timestamp, name and selected industrial tags; no contributor identities or contact fields. Please confirm the deployed CSV metadata/centre support, escaping rules and a reliable end-of-result count marker, or point us to the applicable documentation. OSM data would remain attributed and subject to ODbL; registry-to-place links would require separate review.

用户未批准发送前不得联系任何人。公开、适用且来源可验证的运营方政策可以支持准入，不机械要求单独商业合同；其证据等级与社区条目仍须分别记录。

## 3. 取得证据后的单次决策，不继续盲试

1. 许可/运营方用途适用，CSV字段/转义/完成性满足要求：集中完成原Transport/OSMSource的最小兼容分支与离线协议测试，提交最终请求/字段/新Scope Hash及一次真实试点授权方案。此时仍不能自动采集，因为当前任务不批准地图请求。
2. 正式证据证明用途不允许或无法安全最小化：停止OSM路线，提交同一SG bbox的Overture最小验证计划，复用既有Places v2/DuckDB/Provider和逐记录权利；不并行开发第二引擎、不声称SG覆盖已验证。
3. 仍无法取得关键资料：将OSM该试点保持unknown/pending并暂缓，归档缺证，不新增纯离线专项任务。将后续实施精力转向用户批准的来源无关MVP能力。

以上是C的退出标准与异常分支，不是同时推荐三条实施路线；本轮推荐的动作始终是取得同一份最小外部确认包。

## 4. 不改变的未来地图试点

- SG / sg_west_tile8，bbox `[103.72613079999996, 1.3299808999999998, 103.84691169999996, 1.40041635]`。
- `(man_made=works AND product=concrete)` OR `industrial=concrete_plant`，不扩大行业/国家。
- ≤1真实HTTP尝试、≤1MiB、≤100条业务处理，0重试/翻页/自动切源。
- 新独立授权/执行ID、既有唯一UsageLedger预留、调用审计及错误/partial记录；不消费旧额度。
- 七条现有ACRA候选只读；无登记重下载、无正式关系/人工判断写入。相似名称/邻近/相同标签/ref:uen都不能单独确认法人经营地点、生产或销售资格。

## 5. M2/M3可以先推进的工作及依赖

OSM单个试点尚未完成，**不是下列代码开发的绝对前置条件**。是否启动仍由用户另行批准，本轮不开始实施。

| 后续工作 | 可先进行 | 仍不能据此宣称通过 |
|---|---|---|
| M2持久化任务/Worker | 复用既有计划/回执/账本，开发检查点、心跳、幂等、取消/恢复及隔离执行测试 | 无人值守真实采集、正式Standing Authorization签发或调度启用 |
| M2常设授权 | 固定国家/行业/Provider/用途、频率/期限/预算模型及过期/超界停止测试；沿用唯一权威控制面 | 来源政策unknown时自动执行、绕过历史claimed或额度 |
| M3最小应用API | 包装lead-collection.v1现有查询/计划/证据/复核命令；员工认证、资源权限、幂等键和错误映射；使用测试库/获准ACRA投影 | 任意暴露OSM字段、关系、缓存或CSV；受限字段去向仍单独审阅 |
| M3契约和地图接口 | 保留来源、坐标精度、对象ID/版本/unknown和来源归属，定义权限受控的空结果/partial接口 | 真实SG设施覆盖、实体关联正确率、桌面地图署名验收 |

不修改 `lead-collection.v1`、不把CRM/R&D等未来模块绑定到采集ORM、不提前选物理服务器、客户端框架或数据库迁移时间。D1不在本轮启动。

## 6. 交付状态

来源评价、最小协议可行性及唯一下一动作已归档。没有新增生产代码、预算/授权系统或Provider配置，没有真实企业采集；当前不是Lead Collection MVP真实双来源验收通过。

本轮结束后停止；等待用户提供获准获取的外部证据包或安排后续开发顺序。
