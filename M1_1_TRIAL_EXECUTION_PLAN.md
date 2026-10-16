# M1.1｜新加坡一次性地图试点执行准备

日期：2026-10-15。状态：**离线准备完成，来源准入/真实执行未通过；等待审批。**

## 1. 固定业务范围

```text
Country: SG
Region: sg_west_tile8
WGS84 bbox [west, south, east, north]:
[103.72613079999996, 1.3299808999999998, 103.84691169999996, 1.40041635]
Selectors: (man_made=works AND product=concrete) OR industrial=concrete_plant
Object types: node / way / relation
Endpoint: https://maps.mail.ru/osm/tools/overpass/api/interpreter
```

仍选原端点只表示范围未改变，**不是已确认服务可用或允许使用**。不改为旧osm_tags.yaml中的七类查询，不隐式加入零售、承包商、其他国家或来源。

父区域 `5fc98424-0388-5a16-bba1-2b5dc04e5fb5`，缓存文件 `data/geography/5fc98424-0388-5a16-bba1-2b5dc04e5fb5_6fb7167628e77df8.json`，SHA256 `6fb7167628e77df86aebbc75ec7f93199e85e452f35ac2f9a71d1bec7aa69be3`。规划复用Router/catalog/load_boundary/build_tiles检查，不联网补边界。矩形可能包含非目标地域；实际执行须再按已核实行政多边形过滤，way/relation center不当作精确厂界。

## 2. 拟授权资源边界

| 项目 | 硬边界 |
|---|---:|
| HTTP尝试 | 1，失败也消耗；重定向不跟随 |
| 接收数据 | 1MiB（1,048,576字节）；达到边界/超限按资源异常停，不按完整响应处理 |
| 处理要素 | 100；返回更多时partial，不继续取数 |
| 翻页/重试/自动切源 | 0 / 0 / 0 |
| 查询/客户端超时 | 拟≤25秒 / 30秒；另核实整体接收时间界限，不能把read timeout称为总墙钟时限 |
| 频率/并发 | 最短间隔至少既有5秒，单任务顺序执行 |
| 估算费用 | US$0；未知运营政策不因免费而放行 |
| ACRA、Google、商业API | 各0次；仅复用七条本地登记候选 |

本轮没有网络额度预留；当前只读OSM日调用0、当月费用0，未来执行前仍须重新查询。旧provider默认8MiB/日5请求不等于本试点批准上限，未来必须取更严格限制。服务端maxsize是内存限制，不是客户端1MiB接收承诺。

## 3. 已交付的可执行准备与明确缺口

入口：`scripts/m1_1_trial.py`，内部调用 `lead_collection/trial_preparation.py`。

| 阶段 | 当前真实行为 |
|---|---|
| Preflight | 只读三库版本/完整性、七候选、SG地图样本、Router缓存边界及使用量、环境禁网标志；不授权/联网 |
| Prepare | 独占新建 `data/diagnostics/m1_1/prepared.json`；独立proposal_id、确定性草案Scope Hash、受保护文件指纹；不覆盖、不签发实际authorization/execution ID |
| Execute | 硬阻断，退出码2，actual_requests=0；不是可通过布尔开关解锁的网络命令 |
| Verify | 只读核对草案内容、当前配置/历史/三库指纹；无真实执行时不伪造回执 |

草案Scope Hash覆盖固定bbox、两标签、端点、资源、M1父计划和投影待核实状态；不是未来下载的执行Scope Hash。没有假造来源版本，`source_version=null`。最终输出方案变化须重新计划，不能拿本草案授权执行不同协议。

复用而未改动：OSMAdapter/Transport/UsageLedger、OnlinePolicy、M1 Router/LeadCollectionService、ReviewItem/ReviewAction、ODbLStore与原字段权利门禁。当前没有实例化写库的Transport/ODbLStore，没有迁移、建立新预算数据库或复制授权权威。

**尚未装配真实执行器。** 原因是来源及服务端投影未准入。离线验收器只能验证假定的最小响应结构，不能先接收任意字段再宣布合规。不要将四阶段命令存在写成真实采集能力已经获准。

## 4. 下一次真实执行的准入顺序

1. 单独批准有限政策/协议文档核查，或提供可追溯当前快照；核查计划见来源报告。
2. 确认选定运营方允许具体公司用途；逐项确认接收/保留/展示/关联/导出权利。未知则停。
3. 根据官方协议确定服务端最小输出；验证对象ID/坐标、版本、选择器证据及白名单字段，拒绝个人联系人和贡献者。若无法实现，停OSM路线，不退化全标签接收。
4. 做必要的最小兼容装配与离线测试，包括严格字节/总时间/取消/重定向检查；继续复用原OSMAdapter与Transport，不重建引擎。
5. 提交最终请求正文/字段、Scope Hash、权限快照、资源及本机入口，取得**新的1次请求批准**。同时明确获准的来源样本工作库/账本写入位置；本次不授权真实库写入。
6. 从本机获准联网PowerShell运行；不清除禁网变量、改代理出口或关闭TLS。创建新的authorization_id、execution_id、request_id和独占claimed标记，不复用旧任务。
7. 在既有唯一持久化UsageLedger上先预留1次，复核日/月配额及源权限；不通过独立副本重复消费额度。字节/HTTP状态/安全错误/时间写统计，不写原始响应/地图内容日志。
8. 成功后在获准的隔离ODbL工作库校验与保留样本，调用M1只读关联建议；正式人工作业/关系持久化仍需独立批准。

中断或是否已发出无法确认时保留claimed/预留，不删除标记重试；Verify报告uncertain/failed，不擅自标0条成功。429/504/网络/格式/权限/超限均停；无备用请求、无续页。

## 5. 七条既有登记候选：独立核实清单

来源为本轮M1应用服务只读投影，未新下载；完整ID/证据通过现有query/evidence查看。登记资料只是登记证据。

| 企业 / UEN | 主 / 次SSIC | 本次需要的独立证据 |
|---|---|---|
| ALLIANCE CONCRETE SINGAPORE PTE. LTD. / 200516266D | 23951 / 41009 | 准确法人经营的具体地点、现行产品/工厂证据 |
| CONCRETE INDUSTRIES PTE. LTD. / 200821841W | 23951 / — | 同上；旧登记快照不能证明今日生产/地址 |
| CHINA YONGSHENG LIMITED / 197302032R | 23951 / 08101 | 法人、集团与具体工厂经营关系；不由集团名推断 |
| AUTO LEAN PTE. LTD. / 202214760W | 41001 / 23951 | 次行业登记与实际生产/承包角色区分 |
| CPP GLOBAL PRODUCTS PTE LTD / 199200388D | 23959 / 22215 | 实际产品及经营角色；产品关联不等于商品混凝土生产 |
| CEMAC TONG (PRIVATE) LIMITED / 196600224G | 23959 / 64202 | 控股/制造角色及当前经营地点，不能仅看名称或代码 |
| CEMENTONE (S) PTE LTD / 198803193W | 23959 / 41009 | 当前产品、制造或施工业务、具体经营地点 |

七条均Live Company/Local Company；行业、生产、工厂、存在、联系方式、采购需求均未独立确认，sales=pending。**当前区域内设施覆盖与七家候选在此经营均unknown**。当前建议0、持久化关系0，不虚构潜在匹配。

将来每个建议记录候选ID、地点ID/版本、匹配理由和证据引用。名称/距离/地址/域名及ref:uen仅辅助，不单独确认。独立证据必须绑定准确UEN和具体地点，并说明来源使用权、操作人/时间；否则暂缓或否决。关系确认不连带确认生产、设备、需求或销售。

## 6. 隔离业务流程验收与成功标准

既有M1隔离测试覆盖query → suggest → propose → confirm/reject/defer → undo → 重新读取审计 → 合规review导出/独立sales门禁。本轮重新执行这些测试，沿用测试夹具，不写真实人工作业或生成真实关系。

后续真实试点分三层：①获准接口返回合法最小数据；②合法地点样本与本地登记候选可复核、建议和证据处理正确；③有可靠独立证据的人工业务判断。第三层可能为0，不能因此扩区补样本；返回0或无可靠关联也需如实归档。一次单页两标签查询不证明新加坡行业完整覆盖。
