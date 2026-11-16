# D10 真实来源与最小批准申请

2026-10-23。状态 **READY_PENDING_EXTERNAL_APPROVAL**，本文件不签发许可或执行授权。

## 已有资料

历史 ACRA 7 条属于新加坡登记候选，既有许可仅覆盖 company_name；本轮桌面读回这 7 条，不能把它们当成新采集。D9 对正式库的审计证明 5 条 Overture 和 27 条 OSM 均为马来西亚资料。该审计作为历史证据保留，D10 前后哈希另行检查。没有发现可供本轮直接准入的新加坡地图包；没有下载新包。Overture 字段与版本绑定、来源准入仍受原问题台账约束。

## 端点与许可核对

本轮只访问公开政策文档，没有查询采集端点。OSM 编辑 API 不适合作为批量只读检索入口；Overpass 有独立运行政策。参考 [OSMF API policy](https://operations.osmfoundation.org/policies/api/)、[Overpass 项目说明](https://wiki.openstreetmap.org/wiki/Overpass_API) 和 [运行资源说明](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html)。公共实例可能拥塞或限流，政策不是可用性承诺，也不构成负责人本次执行批准。

OSM 数据采用 ODbL；展示需署名，分发改编数据库涉及相应许可义务，见 [OSM copyright](https://www.openstreetmap.org/copyright)。本实现坚持独立 ODbL 分区；许可证公开不等于员工身份、字段许可、关联许可、Sales 或生产用途已获批准。地图瓦片服务未接入。

## 请求申请（尚未批准）

- 来源：OSM，经 FOSSGIS 公共 Overpass；固定 `POST https://overpass-api.de/api/interpreter`，表单字段 `data`。没有备用端点、跳转或自动重试。
- 国家：SG。bbox 顺序 west,south,east,north 为 `[103.72613079999996,1.3299808999999998,103.75632602499996,1.3475897624999997]`。
- 边界：现有 geoBoundaries SGP ADM0 缓存版本 `SGP-ADM0-21272760@Dec 12, 2023`，SHA256 `6fb7167628e77df86aebbc75ec7f93199e85e452f35ac2f9a71d1bec7aa69be3`。从原 sg_west_tile8 细分并验证整个矩形在该多边形内；旧行政快照不证明当前工厂存在。
- 条件：混凝土/预制混凝土/水泥 works、concrete_plant、building_materials 地点标签。只是代表样本，未知全量，标签不能证明法人、工厂或销售资格。
- 精确 QL 及完整申请：[request-proposal.json](../../../../desktop/evidence/d10/request-proposal.json)。查询文本 SHA256：`c78a0e401a21b98bc4a852b075a47043760477c7105ab417645ed043110d5b0b`。
- 上限：1 次请求；响应不超过 1 MiB；最多 20 个对象；服务端 25 秒、总体 35 秒；费用 0 USD，不开通收费项目。响应超过限制、remark、超时、重定向、国家/版本/模式异常即停止，不扩大查询。空结果也是有效的试运行结果，不自动追采。
- 字段：对象 type/id/version/timestamp、节点坐标或 way/relation 的 bbox centre；白名单名称、operator、行业标签与地址。剔除 mapper uid/user、changeset、联系方式和其他标签。原始响应只在内存投影，保存其哈希，不保存无关原文。
- 用途：本轮专属 Windows 隔离工作区内部 ODbL 复核。拟保存投影包、来源版本、许可快照、审计与必要坐标，不超过 30 天且受实际 grant 有效期限制；期限检查会关闭使用，自动到期删除尚未实现，届时需受控处理，不能无限保留或直接删除用户文件。
- 不包含：Sales、CRM 导入、CSV 商业导出、自动关系确认、正式库写入或地图瓦片。关联计算还需独立 association 许可。
- 有效窗口：负责人明确批准后选定的一小时内执行一次；当前没有已安装的有效批准窗口。到时需复核端点政策和实际来源许可，绑定响应 SHA 后，经原有双人审批/配置发布/Worker门禁，不通过修改 synthetic 或 production 标记准入。

批准只能覆盖上述一次性动作。未批准时不请求；执行失败或空结果后也不自动换来源。后续可另行申请 ACRA 新观察或官方 Overture 区域样本，Google Places 费用来源继续独立待批。
