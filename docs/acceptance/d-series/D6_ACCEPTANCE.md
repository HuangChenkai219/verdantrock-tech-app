# D6 统一实施与 Windows 隔离验收

日期：2026-10-21。结论：**有限通过 / PARTIAL_ISOLATED_TECHNICAL_ACCEPTANCE**。本轮已经实际开发和运行，未将历史问题全部关闭，也未形成真实联网、完整多源线索入库或生产就绪结论。阶段到此停止，不自动开始下一阶段。

## 已实现及实测范围

| 范围 | 实际交付与验证 | 边界 |
|---|---|---|
| 配置到 Worker | 同一 M3.1 保存引用及 revision 编译；多语言、排除词、行业/来源优先级、父级/bbox、依赖及内容 hash；OSM、Overture 分别在真实桌面完成申请→独立人员批准→发布校验→批准→发布暂停计划→交接→手动触发→Worker完成→界面读取结果 | 精确固定离线适配器；`synthetic=true, ingested=false`；没有真实来源授权或线索入库成功 |
| 旧规划 | 比较实际 legacy 依赖和当前引用；旧 global 配置写入/执行 CLI 安全拒绝，保留只读目录/dry-run | 比较不等于语义迁移；旧 area 不自动等于 tile；geo-load/boundary-fetch 未迁移成安全公开契约 |
| Provider | Typed Query/Record/Batch；SG ACRA/OSM/Overture、MY OSM 固定离线样本；版本、hash、空间/关键词过滤、同址不同企业、重复源ID和预算失败分支 | 新样本明确合成，不构成 SG 真实双来源或全国家覆盖 |
| Overture locator | 可信宿主 bytes-only、固定官方资产策略、小 Parquet 的 digest/字节/版本/行组及逐条 bbox 验证；没有 Renderer 任意路径/URL、全球下载或远程 filesystem | STAC 不是逐文件空间索引；真实资产和SG来源仍待准入 |
| 质量档案 | 现有来源页面新增真实只读样本范围、方法、版本、许可、完整性、历史成本与 unknown 口径 | 本地非代表性样本；官方余额、总体覆盖、增量、可靠性、真实时效保持未知；ODbL受限内容不用于HTTP统计 |
| DI-054 字段复核 | 复用 EvidenceManager 的读取、提议、接纳、拒绝、撤销、所属地点选择、历史和回执；聚合 If-Match、幂等、RBAC/国家/来源权利及原子审计 | 仅新隔离工作区显式开写；不新建状态机/权限库，不提高企业、工厂或Sales资格 |
| 字段原生闭环 | 合成已许可企业的 email：提议→拒绝→撤销→接纳→撤销；另测提交后超时→查询原回执→重复键拒绝→旧版本409→撤销恢复 | 最终7条字段审计，email恢复为空；地址正向、跨地点/撤权等为后端针对性证据，不能称所有字段原生全测 |
| 地点与地图 | 显式 `country_code`、国家RBAC；SG许可点/MY空结果/US拒绝；bbox在HTTP许可投影之后过滤；SVG坐标、来源署名、点选与有限坐标校验 | 无外部底图；未知地址类型/精度不推断工厂；大样本分页未取齐原生证据 |
| DI-017 进程状态 | 独立于运行级心跳，验证固定隔离root、supervisor与两个child、PID/创建时间/命令/祖先及心跳；2秒更新心跳 | `business_health=not_assessed`、`provider_health=not_checked`；不把API在线当Worker业务健康 |
| 原有业务 | 查询原7条ACRA、Review导出完成、历史候选添加客户被真实Sales/使用权门禁拒绝；22条实际路由基础检查 | 不将合成样本自动变CRM；未重测全部CRM/研发业务，不以页面smoke代替完整业务验收 |
| E-teams | 真实只读固定映射预览，独立admin/sales边界与源CRM准入重核；返回blocked、无payload、无发送/请求保存/操作回执 | 原项目没有可复用的正式投递实现；真实连接、目标schema、用途许可、发送幂等及失败回执仍未完成 |

API 增加10个固定操作：字段读取/回执/提议/决定/撤销、保存配置编译、编译运行结果、质量档案、E-teams只读预览、所属进程状态。见 [当前OpenAPI](../../api/lead-http.v1.d6.openapi.json)。没有通用HTTP/Shell/文件系统授权；新增能力复用 `api_control` 的闭合枚举。生产模式和旧工作区不会因本轮装配默认开放字段写入。

## 实际证据与验证

- [原生统一结果](../../../desktop/evidence/d6/e2e.json)：15个具体检查、22条不同的真实路由、0个未捕获页面异常；同目录 screenshots 保存实际 EXE WebView2 截图。
- [D6统一针对性测试](../../../desktop/evidence/d6/backend-tests.txt)：78 passed。随后输入错误422/国家冲突409/许可403区分的 [字段定向补验](../../../desktop/evidence/d6/field-tests-final.txt)：27 passed；[进程恢复补验](../../../desktop/evidence/d6/runtime-recovery-tests.txt)：31 passed。后两组与前组有重叠，不累加为独立总数。
- [前端传输/回执测试](../../../desktop/evidence/d6/frontend-tests.txt)：32 passed；[Rust最终检查](../../../desktop/evidence/d6/rust-tests-final.txt)：31 passed。保留最初失败日志：地图country旧反例已按新显式国家契约修正，未放宽注入拒绝。
- [最终构建](../../../desktop/evidence/d6/build-r2.txt)：TypeScript/Vite/Tauri debug、no-bundle成功；>500kB chunk与增量缓存硬链接失败后复制仍有提示，未降低阈值或制作安装器。
- [契约比较](../../../desktop/evidence/d6/contract-diff.json)：对D3的179操作逐operation比较，178相同，原地图GET增加显式国家/bbox。D4/D5的3个既有操作另行保留。全components指纹变化来自PlanBody读投影、可选ACRA selection和新增DTO；直接提交compiled任务仍拒绝，必须走发布权威。
- 覆盖目录和门禁结果以 [check-result.json](../../coverage/check-result.json) 为准；矩阵从唯一 `features.json` 生成。静态门禁不表示全部业务完成或获得生产权限。

本次集中验收包含中断恢复和修复后的续测，所有失败 attempt JSON/截图保留，没有覆盖或删除。最初 EXE SHA 为 `b1e9bb8ac618032d2dda134d2f5a9d4e2488ba4ba1bdfe3bf2cd1dadff9bbbc1`；修复字段成功后重挂载重复刷新后的最终 r2 SHA 为 `8bc16a4bf711a4e6299e92acf31cb4895d64bbf3c8cf911ed080960d84ab4eb3`。未受影响的早期连接/地图/编译/审批证据沿 `continued_from` 链复用；r2补验字段流程、结果界面及页面检查。已成功写入不因测试脚本重启而重放，只查询已有ID/状态或原key回执。

额外修复了进程祖先检查追溯到已退出上层启动器的竞态：在已经验证PID与创建时间的所属supervisor处停止，不继续检查无关祖先。针对PID复用、错误命令/目录/run和断链仍拒绝，未跳过所有权验证。过期fixture会话通过新challenge/login取得，没有延长或复用旧凭据。

## 安全与数据完整性

[完整性结果](../../../desktop/evidence/d6/integrity.json) 对照不可覆盖的 [before.json](../../../desktop/evidence/d6/before.json)：

- 正式三库SHA-256不变；27,015个既有隔离数据库逐文件hash不变；13份历史EXE不变。
- 原Workbuddy 74文件与26张基准截图不变。本轮保持五主导航、22页面及原组件；此前获批的左下角系统设置保留。没有重新做全26状态像素审计。
- 正式库及新隔离库 integrity/foreign-key 检查通过；7条原候选逐行不变。原 `acra_calls=10`、`acra_runs=6`、`provider_runs=18`、`provider_usage=24` 内容逐行不变，没有本轮新增真实采集账本。
- 本轮所有业务写入只在新工作区 `912b02a6-cfc1-4a35-98ae-19d01b54b4ca` 和临时测试库；既有客户/研发资料由旧库hash保护。新CRM/研发对象仍为空。
- 两条compiled Worker完成记录的真实请求数为0；宿主原有离线网络拒绝器继续生效；所属进程已停止。此结论针对本任务进程/账本，不是整台电脑抓包。
- 没有修改生产身份、历史授权/判断/销售资格，没有发真实Provider/收费请求，没有签发生产许可、推送、部署或正式打包。

## 唯一遗留台账及未完成项

[D6台账](../../d6/issues.json) 保留原问题各次登记、原因、代码位置、修复方案、关闭条件和证据；同编号不同子范围没有静默覆盖。65项归档：2项 `CLOSED_IMPLEMENTED`、4项 `CLOSED_REPLACED`、8项 `READY_PENDING_EXTERNAL_APPROVAL`、51项 `UNRESOLVED`。其中包含未纳入D6开发的CRM、研发、Release及聚合历史问题；不能把数量解释为本轮新增缺陷，也不能用子项修复关闭整个聚合问题。

重要未完成：

1. **完整多来源持久线索入库**：当前返回hash绑定固定样本的可重现标准化投影，`ingested=false`。中央入口仍拒绝synthetic导入，ODbL分区不能绕过；后续必须审查来源分区、幂等持久写回及Worker事务交接，不能把本轮投影叫成入库闭环。
2. 任意新地区执行、旧area/rule的完整等价迁移、官方地域导入、主线索表剩余Provider/bbox入口、批量任务/审核、全量分页、字段级发布diff、未知无回执后的人工终态仍未全部完成。
3. 官方额度/来源可靠性/全量覆盖、真实多国第二来源与真实SG关系缺实证；官网发现/许可申请/联网提取的完整桌面链仍未接齐。质量未知不能填零或制造结论。
4. 合格来源→CRM正向原生链、CRM专用CSV保存/取消、所有保存崩溃矩阵、完整HMR等历史证据继续保留未验证；本轮不借Review导出或研发文件证据关闭。
5. E-teams真实发送、地图底图、高德/中国登记适配与正式Sales准入未开放；正式SSO、安装器、macOS、签名、自动更新和部署继续 `Deferred / Pending Owner Approval`。

## 需要负责人另行明确批准的外部事项

本轮没有代为执行或申请以下授权：ACRA有界目录/版本/Datastore兼容性与实际Filtered Download；Overture具体release、官方资产定位/有界区域读取、下载字节及缓存/用途许可；OSM指定端点政策或离线数据包/更新与ODbL治理；Google产品/字段掩码/SKU/分页总请求及费用预算/存储限制；获许可底图、真实SG法人设施证据；高德及中国登记国家/产品/用途与费用；网站独立主体确认、访问/保存权；E-teams账号、schema及投递目的；生产Sales、身份、运行环境与常设授权。技术就绪范围仍须见逐项台账，不因列入此清单即宣称适配完整。

## Windows 开发版运行

仓库根目录：

```powershell
./desktop/scripts/launch-d6.ps1 -Role admin
```

在工作区管理器选择 **D6 offline integration · synthetic only**，启动原工作区即可保留本轮隔离资料。开发角色是可信宿主fixture选择，不是正式员工角色授予。关闭窗口不会擅自停止共享后台；本轮验收仅停止自身工作区进程。

Vite/Tauri开发入口仍可使用：

```powershell
./desktop/scripts/launch-d6.ps1 -Dev -Role admin -WorkspaceId 912b02a6-cfc1-4a35-98ae-19d01b54b4ca
```

此入口沿用既有流程，本轮没有另行宣布完整HMR原生验收通过。重建用 `./desktop/scripts/windows.ps1 build`；从Cargo输出复制为新的独立开发EXE，不覆盖历史验收EXE，不直接用可能有硬链接的Cargo EXE操作工作区。r2为本机开发版本，不是正式发行。
