# D6 连续实施计划

依据：负责人 2026-10-21 的 D6 完整需求；直接实现并修复，普通本地开发不再逐项请批。既有 ADR、M3/M3.1、审批、Worker 和来源权利是权威，不建立平行任务库。

1. **清查与保护**：读取历史验收/OPEN ISSUES、当前源码及 `features.json`；唯一问题台账为 `docs/d6/issues.json`。在 `desktop/evidence/d6/before.json` 固定正式库、所有既有隔离库、原模板、基准截图及历史开发 EXE。旧结果保留，不拿文件存在当业务完成。
2. **配置与执行统一**：`management/compilation.py`、`management/publication.py`、`api/planning_routes.py`，必要的 `worker/contracts.py`/runtime focused 扩展。Typed 配置引用及 revision 编译为来源独立查询；关键词/排除词、行业优先级、父子地区/bbox 真正参与离线过滤。原发布和授权继续控制 Worker；旧配置写 CLI 安全退出，有迁移比较证据。
3. **Provider 修复**：既有 ACRA/Overture/OSM/Google 适配器及 focused `lead_collection/provider_protocol.py`。解决本地可核验的 STAC/Parquet 区域定位、离线标准化、去重和失败语义；禁止真实采集及收费。保留来源独立 ID、版本、时间、权利、合成性质。外部才能证实的项目不宣称关闭。
4. **字段复核与质量**：`enrichment/review_api.py`、`api/field_routes.py` 复用 EvidenceManager，提供提议、接纳/拒绝、撤销、历史/回执。RBAC/国家/字段及独立企业许可、If-Match、幂等、事务审计及不确定投递保护必须具备；默认写入关闭，仅新 D6 隔离宿主显式打开。
5. **地图与业务补齐**：`api/app.py` 及封闭 Rust 桥，地图 API 以明确国家和服务端权限筛选；坐标校验和无底图 SVG 地点图复用当前 Drawer。继续完善真实分页、人工复核、独立 CRM 准入及导出；E-teams 无合法配置只做受控映射/回执，绝不投递。
6. **桌面接线**：沿用既有配置、来源、任务及线索页面，新增必要 Tabs/Drawer/表单；不重做视觉系统。各读写固定枚举，前端只适配 DTO/输入和传输状态。原左下角系统设置与统一外观入口保留。
7. **统一验收**：各组只运行相关失败/权限/并发/回执测试；最后构建独立 Windows 开发 EXE，在新隔离工作区一次集中验证编译→发布/授权→Worker→多来源结果→质量/复核→查询→导出/CRM 准入。原生证据与合成/真实联网边界分别记录。逐项更新唯一功能目录，再 Render 与无漂移门禁。提交统一报告、台账、Provider/Worker 状态与外部批准清单后停止。

关键反例：过期/跨国家身份；字段许可撤销；同名或同地址的不同法人；篡改配置 revision 和查询 hash；重复请求/提交后断连；无对应回执；预算耗尽；坐标 NaN/越界；数据库/文件路径或历史 EXE被覆盖。安全失败必须保持关闭，不能用 Mock 成功掩盖。
