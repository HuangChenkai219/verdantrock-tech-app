# D13 统一实施与 Windows 验收

日期：2026-10-23。结论：**本机技术准备有限通过；真实新来源闭环未通过，停在独立外部执行审批边界。** 不是生产就绪或新增来源许可。

## 直接结果

| 验收事项 | 当前结果 |
|---|---|
| Datastore 当前官方协议 | 已只读核查：GET query、d_ resource_id、fields/filters；不是六步下载协议 |
| 真实 Datastore HTTP 响应 | **尚未取得；未执行请求**。真实字段兼容性、23951/Local Company过滤效果待获准响应 |
| 新真实 ACRA 获取/有效/重复/提交/待复核数 | 均未验证，不能把未执行写成0行成功；请求尝试为0 |
| Datastore 专用封存及原 Worker | 已实现并以1条显式测试观察通过原审批、事务、查询和重启回读；不伪造六份下载回执 |
| 新真实 ACRA 业务候选入库 | 未完成：缺独立执行批准、真实响应和与该观察绑定的有效权利/独立处理批准 |
| BBBike SG 文件定位 | 目录显示 PBF约37 MB，超过32 MiB；精确大小/文件更新时间/哈希未知，未下载 |
| 新真实 SG OSM 地点 | 尚无合格文件，不声称解析或取得目标行业对象 |
| PBF 文件到原 ODbL 事务 | 新增文件证据投影，真实解析器测试覆盖node/way/relation；仅显式测试文件，非真实地点验收 |
| Windows 新真实来源读取 | 未验证；本轮原生证明的是测试存储1条及准确的待批/无文件状态 |

## 主要实现

- `lead_collection/acra_datastore.py` 固定C数据集单GET请求配置，最多10行/256 KiB/0 USD/无重试、重定向、分页或自动回退。独立单响应回执校验schema、hash、筛选和UEN唯一性。仅内部登记属性与获准company_name进入原seal；官方发布时间缺失保持null，以明确的响应观察摘要作为版本。
- 原 `AcraReception` 按protocol校验对应政策，复用管理员/SG、RightsGrant、独立批准、期限、幂等/audit、原ReceivedAcraProvider及BusinessIngress。旧OfflineAcraTransport限制不变；不新增公开上传、任意URL、路径或网络执行入口。
- `osm_pbf.py` 复用现有32MiB/时间/RSS/几何/扫描上限解析器与可信SG边界，选中结果最多20条，投影最多1MiB；不完整结果拒绝。保留文件hash、来源声明、对象ID/version/timestamp及坐标性质，裁剪个人/联系方式；不存在伪造的Overpass wire哈希。
- 原 `OsmPackage` 接受独立PBF证据格式，仍受原policy、发布、Worker、ODbL事务和权限投影约束。修复同一OSM对象在新PBF观察中因文件hash变化被误判内容冲突；真实标签变化且对象版本不变仍拒绝。文件摘要只证明完整性，来源真实性仍需可信宿主审阅；Renderer不能自行提交文件/标志绕过。
- 现有来源页面显示单GET审批准备、实际封存/Worker回执、BBBike无文件/无hash和禁用执行状态。D10已消耗超时授权及旧证据保持不变。没有重做22页面或无关CRM/研发回归。

## 实际验证和证据

`desktop/evidence/d13/targeted-tests2.txt`：29项受影响Provider/Worker/权限/API测试通过（最终复核前）。`review-fixes-tests.txt`：最终复核修复后34项Datastore/PBF/旧OSM定向测试通过。另以 `readiness-tests.txt` 验证当前准备卡与接收状态API统一使用单GET配置，不残留六GET主线路线。RED失败记录保留，不以编译代替业务证据。初次后台测试被中断，不能记通过。

`build.txt`：TypeScript/Vite/Tauri debug no-bundle构建完成；保留现有chunk尺寸及增量cache硬链接降级警告。没有安装器/签名/部署/macOS。

`e2e.json`：真正Windows EXE/WebView2 → 固定Rust枚举 → 隔离API → 原独立审批/发布 → Worker零外部请求 → 原候选事务 → 列表/来源/详情 → EXE及owned API/Worker重启 → 原Key/回执读取。13个具体checks为true，无pageErrors。source明确 `datastore_search`、synthetic=true、business_ingested=false；CRM/Sales继续阻断，readonly403/额外URL枚举拒绝。首次沙箱内启动失败记录保留，之后在本机允许环境定向重试启动；没有重发任何真实来源请求。

测试工作区：`ef151835-3b43-4867-a554-b74925266a2d`。封存：`f3e1e67e-b603-4fbd-82dd-f69e5743cb54`。Worker执行：`c9fb4cbb-fd3c-5b4c-8228-f4273479bf20`。真实获取数未知；本条synthetic目标候选1、观察1、公司0，不能作为新ACRA业务样本。

原生完成后最终复核修复的是后端异常容器拒绝和PBF观察比较，未改变已验证的桌面交互。对应RED→GREEN定向验证，未重复原生全阶段。源码/权限版本变化后，如需新的执行必须重新走原审批门禁，不能重写旧批准hash；已提交的原回执仍可读。

`before.json`/`integrity.json`：核对正式三库、旧D10/D12隔离数据、历史不可覆盖证据、原模板74文件/26截图；本轮新增测试空间单独记录。唯一目录覆盖152项功能、1767个控件、197个API、602份源码、217份需求文档。生成与无参数漂移门禁结果见 `coverage-render.txt`/`coverage-check.txt`，17项覆盖机制测试通过；business_acceptance=false，自动门禁不代表真实来源或生产业务通过。

## 最小待批请求

只提交一个可独立批准的ACRA申请：`desktop/evidence/d13/request-proposal.json`。GET固定endpoint、C resource_id、primary23951 AND Local Company、6个必要字段、limit10/offset0；最多1次/256KiB、socket30秒/整体35秒、费用0。无凭据、重试、跳转、分页、备用端点或扩大条件。批准后新设一小时窗口，发送前耐久防重试意图，异常/超限/无记录即停止。**本报告及文档读取许可均不是执行批准。**

外部批准后仍需受控宿主按申请装配并核对一次发送的硬截止/请求账本及原始响应哈希；现有旧BoundedClient的socket超时不能独立证明35秒总体硬截止。本轮仅配置/接收桥，不把未装配的真实发送端宣称已经测试。合法真实响应取得后，先完成与观察版本/权利绑定的独立处理审批，再交原Worker；不自动开放生产或CRM。

BBBike仅提交资产需求 `bbbike-preparation.json`：原可信小bbox的PBF，≤32MiB；当前无分配URL/摘要/邮箱提交。选择邮箱及定制提交前需确认，取得实际资产描述后再独立批准有界下载。不能对当前37MB整城包沿用小文件预算。没有伪造URL或SHA。

## 未完成和状态边界

- 未解决父项仍保留：D11-FRESH-SOURCE-HANDOFF、D12-REAL-CAPTURE-COMPOSITION、D12-EXISTING-SOURCE-BINDING；新协议接收子能力不能关闭真实采集父项。
- 当前官方Filtered GET-body文档已核查，但其实际服务响应仍未验证；Datastore优先，不自动执行Filtered备用。
- 合格真实SG PBF尚缺；目标行业覆盖、实际对象数、真实ODbL提交及Windows地点回读未验证。
- 旧D8/D11单快照存储不会自动重绑/迁移；真实新观察优先单独新空的隔离业务工作区，不能把synthetic空间改成真实空间或重封历史7条冒充新采集。
- 未接线的真实执行按钮保持关闭；没有新增Mock成功、地图底图或新Sales/E-teams资格。

## Windows运行

本机开发EXE：`desktop/artifacts/windows/verdantrock-desktop-d13-sources.exe`，SHA256 `c25583ccfb0b8fe32c5668fb659f4670c2ff1838ba0170c607e1e7d7111e3f6e`。双击进入原开发工作区管理器，选择上述D13测试工作区；合法会话到期由原管理器重新登录，不延长旧凭证。支持原React/Vite开发启动流程，不是正式发行。

当前可授权工作完成后停止。建议下一步先审阅单GET申请；没有真正响应，不把本阶段有限技术通过升级为真实业务闭环通过。
