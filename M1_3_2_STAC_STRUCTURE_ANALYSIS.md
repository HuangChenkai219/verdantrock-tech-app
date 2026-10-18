# M1.3.2｜STAC 原始目录完整结构分析

日期：2026-10-17。只读 `stac.raw.json`（6529 bytes，SHA256 `5336b76af0b630f05c51c8c8bf3106a2466f7a5110df28081202c7c1775bd7f3`），未访问其中任何链接。

## 1. 根节点实际内容

JSON 根键：`type, id, stac_version, description, links, latest, registry, title, stac_extensions, vcs:type, vcs:branch, vcs:commit`。

- `type=Catalog`，`id=Overture Releases`，`title=Overture Releases`，`description=All Overture Releases`。
- `stac_version=1.1.0`，`latest=2026-09-23.1`，与父批次锁定release相同。
- 根节点**没有** `bbox / geometry / extent / assets / features`，也没有内嵌主题Catalog或Item。
- 三个 `child` 链接是发布版本入口，不是3个Parquet文件；root/self是同一个根URL的两种关系。

`links[].type` 是实际声明的 MIME 类型 `application/json`，不能由它单独确认尚未取得的目标JSON究竟是Catalog、Collection还是Item。所有链接均无显式 `id` 或 `description` 字段；title只在原文存在时记录。

## 2. 五个实际链接（保持原数组次序）

| JSONPath | rel | 完整href | type | title | 其他实际字段/含义 |
|---|---|---|---|---|---|
| `$.links[0]` | root | `https://stac.overturemaps.org/catalog.json` | application/json | Overture Releases | 指回整个目录树根；不是新的下一层 |
| `$.links[1]` | child | `https://stac.overturemaps.org/2026-08-19.0/catalog.json` | application/json | 2026-08-19.0 Overture Release | 较早版本入口；不属于本次锁定release，不建议访问 |
| `$.links[2]` | self | `https://stac.overturemaps.org/catalog.json` | application/json | 未提供 | 当前文档自身；不需再请求 |
| `$.links[3]` | child | `https://stac.overturemaps.org/2026-09-23.0/catalog.json` | application/json | 2026-09-23.0 Overture Release | 另一个版本入口；不能当作.1的同一资产版本 |
| `$.links[4]` | child | `https://stac.overturemaps.org/2026-09-23.1/catalog.json` | application/json | 2026-09-23.1 Overture Release | `latest=true`；唯一对应本次锁定版本的下一层候选 |

这次已能提出**有真实href依据的下一请求**，不再需要猜测路径。但尚未取得该child响应，不能声称它已含Places入口、文件bbox或可直接使用的Parquet资产。

## 3. 容易误读的 registry 与 vcs

`$.registry.path` 实际为 `s3://overturemaps-us-west-2/registry`，`$.registry.manifest` 有50项，每项为两个字符串：文件名与UUID样式值。首项文件名为 `part-00000-dac9b802-06ab-4b07-bde1-50c0e93de033-c000.zstd.parquet`。

本轮把这50个文件名与父批次已发现的16个Places精确对象文件名逐一比较，**精确交集0**。该manifest没有给每项bbox、geometry、空间参考、大小、ETag或与指定release下Places对象的映射。第二字符串的语义不能凭UUID形状推定为空间键；登记/实体ID索引也不自动等于空间索引。

不能拼接registry路径下载这些文件，不能把50个registry文件加入原16对象白名单，不能按part编号、排列或UUID大小确定SG位置。现有资料不证明registry绝无其他用途，只证明**本地这份manifest不足以建立本次空间证据链**。

`vcs:type=git / vcs:branch=main / vcs:commit=1ddc02f68050fbf53a296df84b3977a0f8f2db80`，另声明VCS扩展schema链接。它们是目录所声明的版本控制信息，不是Parquet校验和、ETag或地理覆盖证明。没有访问扩展schema、Git仓库或registry。

## 4. 证据等级与缺口

| 问题 | 已由真实本地原文确认 | 仍待确认 |
|---|---|---|
| 当前目录所称最新版本 | .1字符串和相应child/latest=true | 不能证明未来执行时仍最新；保持锁定规则 |
| 下一层资源 | 一个与锁定release完全匹配的真实href | 其响应结构及可否找到Places节点 |
| Places入口 | 本地旧Places指南和16对象目录属于该release | 根STAC自身没有Places入口或16文件映射；child可能有但未知 |
| 文件级空间范围 | 根目录没有提供 | 精确对象范围/行组空间摘要或可靠索引 |
| 对象身份 | 父批次保有16个精确URL/Size/ETag | 这些对象与SG bbox的绑定仍缺失 |
| 空间映射 | `asset_references=0 / not_established` | 不是“SG无企业”，也不是“官方永远无空间索引” |

需要的最小闭环为：可信版本目录/索引 → `2026-09-23.1 / places/place` → 原清单中精确URL与对象版本身份 → 同一对象的可验证空间范围 → 与批准bbox相交。即使相交，也仅说明候选，不保证存在目标工业企业。

批准bbox保持 `[103.72613079999996,1.3299808999999998,103.84691169999996,1.40041635]`。目前无法把它对应到任一具体资产，不提出单资产选择，不进入TechnicalAdmission。

## 5. 最小下一步

优先建议另行审批**1次**固定GET：`https://stac.overturemaps.org/2026-09-23.1/catalog.json`。这是原文真实链接，目标仅检查其内的Places资源和空间元数据；不跟随下一层、不取其他release、不访问Parquet。

单响应建议256KiB，整次同额，TLS、无重试/重定向，仍走原唯一UsageLedger并受共享UTC日24次约束。它不在已耗尽的三URL调查Scope内，不能复用本次授权。一次请求未必能完成定位；如果只给更多href，先记录准确证据，再按 [决策报告](M1_3_2_GEO_ASSET_LOCATION_DECISION.md) 的退出条件选择后续路线。
