# 任务 3 来源许可与持久化检查

官方资料核查：2026-10-09；验收补充：2026-10-10。此文件记录程序执行策略，不替代适用于公司账户和合同的许可审查。

## Google Places API New

依据 [Places 政策](https://developers.google.com/maps/documentation/places/web-service/policies)，Place ID 可长期保存；其余内容不能默认永久存储。程序仅在 `provider_identifiers` 中保存来源 ID 与系统自己的时间，不关联企业表；响应 DTO 在内存中使用后释放，不写原始响应、企业 CSV、复核证据或日志。错误只输出固定代码；不输出请求头、API Key、响应正文及任意异常文本。

[通用条款](https://cloud.google.com/maps-platform/terms)还限制利用服务建设目录、从内容创建某些衍生数据及用 Places 坐标做点在多边形内判断。因此本阶段跳过 Google 行业评分、实体匹配和空间后过滤，行业候选与复核指标保留 `null`。不能因为改成临时处理或汇总统计就认为所有 CRM 用途已获授权。本项目的 Google 连接器用于受限接口验证；正式客户目录用途需先核实适用合同。若账单地址在 EEA，须适用相应 EEA 条款。

[服务专用条款](https://cloud.google.com/maps-platform/terms/maps-service-terms)允许在无 Google 地图的应用中使用 Places，但仍有署名和其他限制；其中经纬度缓存例外不代表可以永久保存全部地点资料。当前 CLI 仅显示调用统计及掩码，不展示地点详情；后续即时展示层需要 Google Maps 标志及响应中的第三方署名。`GooglePlaces.details()` 保留内存中的 `attributions`，不能直接将 DTO 导出。

[Text Search](https://developers.google.com/maps/documentation/places/web-service/text-search)每页最多 20，单查询最多 60 条；使用 `nextPageToken`，后续页保持查询参数不变。无下一页也不能证明现实企业全覆盖。`locationRestriction` 对类别查询使用矩形约束；`locationBias` 可返回范围外结果；`regionCode` 不构成国家过滤。程序不对 Google 坐标做行政区裁剪。

[Details](https://developers.google.com/maps/documentation/places/web-service/place-details)与 Search 掩码前缀不同。请求采用审核过的 `ids` / `discovery` / `contacts` 掩码，不允许通配符，也不生成 API 未提供的邮箱。

费用采用 [官方价格表](https://developers.google.com/maps/billing-and-pricing/pricing)的首个付费档快照（2026-10-09），不假定账户免费额度尚余：

| 请求 | ids | discovery | contacts |
|---|---:|---:|---:|
| Text Search，每次 USD | 0 | 0.032（Pro） | 0.035（Enterprise） |
| Details，每次 USD | 0 | 0.017（Pro） | 0.020（Enterprise） |

电话/网站会触发 Enterprise；显示名称会提高请求等级。程序对失败和重试也保守预留成本。此估计不是发票，其他程序使用相同账户的费用无法由本地账本控制；实际账单应在 Cloud Console 查看。

## OSM

依据 [OSM 版权及 ODbL 说明](https://www.openstreetmap.org/copyright)，保存来源要素、原始 tags、版本、更新时间、changeset、来源链接、许可及署名。数据使用独立 `data/osm_leads.sqlite3` 和 `migrations_osm/`；拒绝把含其他业务表的数据库用作 OSM 存储。对外使用、传播或分享该数据库及其衍生内容时，需要审查 ODbL 署名和相应分享义务。隔离存储不消除许可义务。

`man_made=works + product=concrete` 及 `industrial=concrete_plant` 来自 [实际标签文档](https://wiki.openstreetmap.org/wiki/Tag:product=concrete)；[product=*](https://wiki.openstreetmap.org/wiki/Key:product) 是开放词汇，不能声称每个产品值都是统一标准分类。建材供应商使用 [shop=building_materials](https://wiki.openstreetmap.org/wiki/Tag:shop=building_materials)。`man_made=works` / `industrial=factory` 单独只能证明一般工业地点线索，不证明混凝土业务。

公共端点政策依据 [Overpass 实例列表](https://wiki.openstreetmap.org/wiki/Overpass_API)：主公共服务建议商业应用使用自建或付费端点；本次先用允许各类项目的 Private.coffee，失败后使用同样公开允许项目使用的 VK Maps 端点。每天最多 5 次、每次最多 1 个请求，8 MB 响应上限、25 秒 Overpass 查询上限、30 秒 HTTP 超时，不并发扫描或全球查询。Private.coffee 出现 HTTP 500，备用端点也间歇返回 504；配额未因失败重置。

## Overture 与边界

继续保留 Task 1/2 的逐条 `sources[]` 和许可证。当前正式库 5 条来源许可均可识别，仍需要人工行业及存在双重确认才能销售导出。参见 [Overture 署名](https://docs.overturemaps.org/attribution/)、[Places 资料](https://docs.overturemaps.org/guides/places/)。geoBoundaries 使用 Task 2 保存的真实图层 `MYS-ADM1-15666254`，记录该图层实际返回的 ODbL，而不推定全部边界都为 CC BY。

## 字段策略

`provider_field_policies.yaml` 可收紧程序上限。Google 企业内容始终禁止进入正式库、CSV、日志；OSM 内容只能进入独立 ODbL 存储。当前全记录存储需要完整字段集合获准；若改为部分字段白名单，程序以 `field_storage_denied` 拒绝整条写入，以防原始证据中的被禁字段绕过限制。没有自动清理旧数据。未审查的新来源默认禁止永久写入，须提供并审核独立许可策略。
