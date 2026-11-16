# D13 来源及协议核验（2026-10-23）

负责人单独批准只读文档与目录 HTML。本轮没有 API 查询、PBF 下载或定制申请。下述文档证据不能代替真实数据响应。

## ACRA

[Datastore 官方协议](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)明确 GET `https://data.gov.sg/api/action/datastore_search`，query 参数包含 resource_id、limit、offset、fields、filters。resource_id 使用 `d_` 数据集 ID；filters 为字段到值的 JSON 对象。响应描述包含 success、result.resource_id/fields/records；total 可选。本轮固定 primary_ssic_code=23951 AND entity_type_description=Local Company，不请求分页、不重试、不自动尝试历史内部列 ID。

[ACRA C 页面](https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view)核实 C 数据集 ID 和 snake_case 列标识，页面显示 2026-10-14 更新。页面列名不证明 Datastore 服务器实际兼容，SSIC2025 语义及筛选必须用获准响应核实。C 仅覆盖名称 C 分片，不代表新加坡全量企业。

[Singapore Open Data Licence](https://data.gov.sg/open-data-licence)允许有条件复用并要求署名，排除个人数据及无权许可的第三方权利。此审查不自动修改既有 RightsGrant。仍仅投影 company_name，登记身份属性限定内部复核，无地址、联系人或销售资格。

[Filtered Download 文档](https://guide.data.gov.sg/developer-guide/dataset-apis/download-dataset)当前确实描述 GET+JSON body，initiate/poll 成功 201。与 Datastore 不是同一协议；只在另获批准且有失败证据时考虑备用路线。D11/D12 原提案、六回执与许可证据保留，不伪造或改写。

Datastore 无官方 release 时间字段时，`data_release_at=null`，观察版本为 `datastore-observation-sha256:<response hash>`。这不是官方版本日期。零行、字段变化、筛选失效、无有效候选均停止，不制造成功入库。一次 GET 申请见 `desktop/evidence/d13/request-proposal.json`，can_execute=false；批准后需新窗口、耐久防重试意图与原有独立业务审查。

## BBBike / OSM

[Singapore 目录](https://download.bbbike.org/osm/bbbike/Singapore/)当前列出 PBF 约37 MB（取整显示），超过32 MiB解析上限；未下载、未读取文件或校验和资源，因此精确字节数、该文件 Last-Modified、SHA256 均未知。父目录 Singapore 项时间为2026-10-18，**不能当作 PBF 文件更新时间**。

[定制提取页](https://extract.bbbike.org/)提供 bbox/格式/邮箱输入；[说明](https://extract.bbbike.org/extract.html)与目录说明提取服务，实际生成时间、对象覆盖与小范围大小仍未知。只准备原可信 SG bbox，不提交表单或邮箱，不猜生成 URL/摘要。资产需求见 `desktop/evidence/d13/bbbike-preparation.json`，需后续分别确认提取提交范围及实际文件下载边界。

[OSM 许可](https://www.openstreetmap.org/copyright)要求来源署名并遵循 ODbL。继续使用独立 ODbL 库及原许可投影；地点不是法人/工厂资质，不与 ACRA 自动合并，不授权 Sales/CRM。新 PBF 桥直接保留文件摘要、对象身份和版本；代表点明确标识为几何范围内点，不冒充 Overpass bbox 中心。

当前没有获准的真实 SG 小型 PBF。测试文件明确 synthetic，不构成第二来源真实获取。
