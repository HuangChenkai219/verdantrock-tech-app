# M1.2｜最小输出协议可行性评价

日期：2026-10-15。**CSV为待核实设计候选，不是已验证的Overpass请求，不可直接执行。** 本轮没有真实地图请求或生产协议改动。

## 1. 结论分层

| 层次 | 状态 |
|---|---|
| 既有默认JSON输出不满足本次接收最小化 | confirmed（源码事实）：out meta center / 任意tags |
| 明确投影的假定CSV能够交给原adapt_osm | confirmed（2条离线合成记录） |
| 选定实例的CSV列、元字段和中心坐标语义 | unknown，缺可核查官方正文 |
| 服务端只返回选定字段 | unknown，不能用客户端过滤或合成CSV作证明 |
| 当前进入正式采集 | blocked（准入/授权未过），不表示OSM协议已证明不可用 |

未安装Overpass解释器、调用在线查询编辑器或请求测试地点；普通Python测试不是QL语法解释器。

## 2. 固定范围与资源

SG / sg_west_tile8；WGS84 `[103.72613079999996, 1.3299808999999998, 103.84691169999996, 1.40041635]`。

选择器仅 `(man_made=works AND product=concrete)` OR `industrial=concrete_plant`，node/way/relation。原端点不变。未来仅1次HTTP、1MiB、最多100条业务适配，无重试、翻页、切源；本轮此请求未获批准。不能把计划中的上限写成旧Transport默认8MiB已经满足本要求。

## 3. 候选CSV列

下表是**请求设计目标**；`::...` 是待与官方QL核对的特殊字段候选，不是本轮确认的实际字段。合成实验使用假定 `@type/@id/...` 表头，不能将它冒充真实CSV表头。

| 候选字段 | 用途 | 待确认点 |
|---|---|---|
| ::type、::id | node/way/relation稳定来源身份 | type实际文本/数值编码、CSV列名 |
| ::lat、::lon | node坐标 / way、relation代表点 | center输出在CSV中的适用性；非节点不能冒充精确厂址 |
| ::version、::timestamp | 对象版本和编辑时间 | 是否支持、是否需meta输出、空值及时间格式 |
| name、name:en | 仅作为辅助匹配的地图名称 | 自由文本也可能含个人内容；列白名单不代表值级权利已通过 |
| man_made、product、industrial | 记录查询标签依据 | 精确值、空值，不推导登记SSIC/实际生产事实 |
| ref:uen | 登记身份提示 | 不假定一定存在，不凭此单独确认法人经营关系 |
| ::count（控制列） | 结束记录的选中要素数量 | count行结构/顺序/类型、计数是否能作为完成性证据 |

不选择user、uid、changeset、operator、phone、email、contact:*、地址、description或任意其他tag，不请求完整geometry/nodes/members。不是先下载它们再删除。

## 4. 非执行QL草案

以下只用于审核列清单与范围。**没有官方原文及本实例能力确认，禁止复制到真实Execute。** `::version/::timestamp`、`::count`及输出组合均尚未验证。

```overpass
[out:csv(::type,::id,::lat,::lon,::version,::timestamp,
         "name","name:en","man_made","product","industrial","ref:uen",::count;
         true;"\t")][timeout:25][maxsize:16777216];
(
  nwr["man_made"="works"]["product"="concrete"]
    (1.3299808999999998,103.72613079999996,1.40041635,103.84691169999996);
  nwr["industrial"="concrete_plant"]
    (1.3299808999999998,103.72613079999996,1.40041635,103.84691169999996);
);
out meta center;
out count;
```

`maxsize`是服务端查询内存，不是1MiB响应上限。客户端仍需流式硬界限。不能为符合100条而只截输出并称完整；业务处理超过100标partial，控制计数最多证明选中查询结果，不证明全部新加坡企业覆盖。

若CSV输出严格按列渲染，保留meta可能是取得对象版本/时间的必要手段，与在JSON中返回全部贡献者元数据不同。是否真正按此渲染要以规范与后续获准响应为准，不能由本草案推定。

## 5. 必须一次核对的协议问题

1. 精确的CSV字段选择、特殊字段和实际表头；不将CSV表头名称与QL特殊字段假定相同。
2. node与way/relation坐标的来源和精度；空中心点不能伪造。仍按缓存SG多边形做有界后筛，中心点不是厂界证明。
3. version/timestamp可用性；若缺失保持unknown，不能用版本0、抓取时间或合成时间填补。
4. TSV/CSV转义：分隔符、引号、换行与编码。**不能假定Overpass每个版本都遵循Python csv/RFC式转义**；不明确时不能用普通split或不受控容错解析避免失败。
5. CSV错误与完整性：HTTP200或只有表头不等于合法零结果。确认控制行/计数结束方式；缺少结束证据、超时或混入错误文本应标incomplete/unknown，不宣称0企业或全覆盖。
6. CSV没有JSON的osm3s全库时间戳时，不能为了调用M1.1 JSON校验器而编造一个。原适配器可保留对象version/timestamp；批次来源快照缺失应明确unknown，查询时间另存。不把逐对象版本称作整库一致版本。
7. 严格资源接收：Content-Length若提供则预检；分块/压缩后的实际读量、整体时限、取消、重定向及接收达到1MiB的停止行为需验证。旧Transport分块后检查不能证明网络层一字节也不超读。

上述问题都可放在一次协议审查与一次最小兼容修改中处理，**不分别建立新的授权平台或一连串通用模块**。若官方资料证明不支持必要能力，则停该设计，不自动改成全字段JSON。

## 6. 离线实验到底证明了什么

本轮仅在内存中构造2条合成CSV，按假定12列（不含count控制列）使用标准库csv读写，再映射为旧OSM原始结构并调用原 `adapt_osm`：

- node使用lat/lon；way使用center；原来源ID、版本、timestamp保留。
- 两种目标标签均得到既有 `concrete_manufacturer` 地图分类。
- 公司名称包含制表符/双引号/换行时，在**假定标准CSV转义**下可以往返。
- 未生成网站、电话、邮箱；没有建立法人、工厂、生产或销售确认。

结果 `data/diagnostics/m1_2_protocol_experiment.json` 明确synthetic=true，服务端QL/坐标/元字段/结束标记验证全部false。没有测试真实relation几何、空结果/错误CSV渲染或实例版本；不以两条合成样本声称这些已通过。

原M1.1响应白名单与M1业务流程54项针对性回归通过；这些是原JSON/业务路径的安全验证，**不是新的生产CSV解析器测试**。

## 7. 最小兼容实现边界

规范证据齐备后，预计仅需：给既有Transport增加受限文本响应解析选项（继续原UsageLedger/超时/错误/不重试机制），在OSMSource增加明确CSV最小输出profile，校验表头/结束记录后映射到原adapt_osm。原JSON默认行为及旧CLI保持兼容，生产执行前按实际改动做测试。

本轮没有实施此分支，因为否则会把未确认的协议假设固化进生产代码；也没有新建OSMSource、Transport、预算或授权引擎。CSV profile变化会需要新的执行Scope Hash，不能覆写M1.1旧草案或拿其hash当实际授权。

`lead-collection.v1`无需变更：对象ID、几何精度、unknown版本、关联建议/审核及独立销售门禁已有表达能力。若后续发现确实缺少字段，先做最小影响评估，不能用协议试验重设计M1。
