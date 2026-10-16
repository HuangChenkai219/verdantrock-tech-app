# M1.2｜OSM 来源准入评价

日期：2026-10-15。Architecture Baseline v1.0 与 ADR-0001–0006 保持 Accepted；本轮不变更架构、业务契约、来源配置或正式数据。

## 1. 唯一推荐：C

**C｜证据仍不足，先完成最小外部确认；M2/M3的来源无关代码可另行批准后推进。**

当前不能推荐A：缺当前运营政策证据及可核实的CSV服务端语义。也不推荐B：未证明OSM实例禁止本用途或技术上不可用，当前主要限制是执行环境禁网与证据不足，没有依据立刻实施另一个SG地图接入。

本轮结束OSM专项代码扩展，不新建M1业务层、不重写Provider/Transport、不继续堆叠通用验证模块。外部确认所需材料与一次性决策条件详见 [NEXT_ACTION](M1_2_NEXT_ACTION.md)。

## 2. 网络授权与实际执行

用户已批准以下5个精确URL，各最多1次GET、256KiB，总计最多5次/1,310,720字节，不重试、不跟随重定向、不访问其他链接或企业API。

当前本机进程环境明确为 `CODEX_SANDBOX_NETWORK_DISABLED=1`；复用 `network_environment.py` 的规则，结果是 **prohibited**。因此未发出HTTP、DNS或连通性探测，没有改变量、提权联网、换工具出口、关TLS或使用浏览器绕过限制。

| 已批准URL | 本轮尝试/接收 | 当前官方正文核查 |
|---|---:|---|
| https://www.openstreetmap.org/copyright | 0 / 0字节 | 未执行 |
| https://opendatacommons.org/licenses/odbl/1-0/ | 0 / 0字节 | 未执行 |
| https://osmfoundation.org/wiki/Licence/Attribution_Guidelines | 0 / 0字节 | 未执行 |
| https://wiki.openstreetmap.org/wiki/Overpass_API | 0 / 0字节 | 未执行 |
| https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL | 0 / 0字节 | 未执行 |

以上授权尚未消费，不能把它用于地图API、其他网页或未来试点；本轮没有签发实际执行授权、创建调用预留或触碰历史额度。环境阻断不同于服务商拒绝，也没有HTTP状态可报告。

## 3. 证据等级与逐项结论

等级：E1=可追溯的规范/许可正文；E2=运营方直接发布且适用端点明确的政策/确认；E3=社区维护的实例说明；E4=项目历史总结/源码备注。来源级别不替代时效、适用用途与条款内容核查。

本轮本地检索找到了历史报告及源码，但**未找到五个页面的正文快照或可核对的QL原文**。不把报告链接当作保存了页面内容。历史报告中对社区页面的转述在本轮仅按E4处理，不提升为当前E3/E2。

| 事项 | 状态 | 可靠证据及限制 |
|---|---|---|
| 当前执行环境联网 | blocked | 明确禁网环境变量；不是OSM来源本身blocked |
| 端点配置一致 | confirmed | providers.yaml / source_reliability.yaml均选 `https://maps.mail.ru/osm/tools/overpass/api/interpreter` |
| 历史VK Maps实例记载 | confirmed（历史项目事实） | `TASK3_LICENSE_REVIEW.md` 的OSM节（2026-10-09核查、10-10补充）曾引用社区实例列表及允许项目用途的说明；不是当前页面原文 |
| VK Maps目前仍列于社区Wiki | unknown | 本轮未取得当前页面，无运营状态推断 |
| 当前实例公开用途说明 | unknown | 历史转述不足以证明今日适用；即使取得Wiki新条目也只按E3 |
| 运营方正式政策是否存在 | unknown | 本地未找到；“未找到”不等于“不存在”或“禁止” |
| 公司内部具体用途准入 | conditional | 需要适用数据许可、当前运营说明与字段/去向审查；现有OnlinePolicy仍pending，不启用 |
| CSV列选择的实际服务端语义 | unknown | 本地没有QL正文/真实最小响应；已有JSON校验并不验证CSV渲染器 |
| 合成CSV字段能映射至原适配器 | confirmed（离线技术事实） | 两条合成node/way经标准库解析并调用adapt_osm通过；不是服务器证据 |
| SG区域及七候选经营关系 | unknown | 本地SG地图样本0、关系建议0；不凭登记名称/代码推定工厂 |

未取得E2并不意味着所有公共实例都必须签商业合同才可用。若运营方有身份/端点清楚、明确允许本用途的公开政策，也可据此审查；**不能要求并不存在的合同，也不能把社区注释自动当运营方承诺**。

## 4. ODbL、内部使用、保存和展示

### 已有可核查的项目约束

`TASK3_LICENSE_REVIEW.md` 的OSM节记录ODbL-1.0、来源链接、署名、隔离存储及对外/衍生使用需审阅义务；`policy.py` 只允许OSM去向 `odbl`，不允许central/csv/log；M1对关系持久化另检查RelationshipPermission和独立证据。

这些实施约束为 **confirmed**。它们是项目当前保守上限，**不是对ODbL全文或全部合法用途的裁定**。没有把“独立库”解释成无限制商用CRM许可，也不把本任务排除电话/邮箱理解为ODbL一律禁止所有业务联系方式。

### 用途评价与待核查重点

| 用途 | 结论与应保留的控制 |
|---|---|
| 公司内部接收、保存 | conditional。需区分数据许可与公共实例服务政策；保留许可/署名/来源链接、对象版本及观察时间，限制到必要字段，未知权利不放行。当前规范正文未重核，不能作最终法律准入结论 |
| 内部匹配/关系建议 | conditional。仅保存必要对象引用、保留来源及独立关系证据；内部使用不自动等于向公众发布，也不因此自动豁免衍生数据库义务 |
| 同一公司员工内部展示 | conditional。计划保留“© OpenStreetMap contributors”及许可入口；实际署名位置/载体按官方指引审阅。不能把内部API一概判定为Publicly Use，也不能无条件判定不属于 |
| 对外地图、API、导出或数据库分享 | unknown，当前未准入。重点核查Publicly Use、Produced Work、Derivative Database、Collective Database、署名/许可告知及适用的共享/提供方式，不能先推定整个CRM必须公开，也不能假定无需任何义务 |
| 当前review/sales出口 | confirmed（程序边界）。OSM及其衍生关系不进CSV，ACRA review与sales分开；不批准客户资格 |

当前不能确认最新许可全文的具体条款适用。上述为基于历史项目依据的实施评审清单，不是已完成的当前法律审核；不引用未取得的条款原文/编号。

## 5. 最小输出评价

详见 [MINIMAL_OUTPUT_PROTOCOL](M1_2_MINIMAL_OUTPUT_PROTOCOL.md)。CSV显式列是本次唯一继续评价的技术候选；不同时开发CSV与JSON-convert两条新路线。

关键区别：**CSV列投影与输出详情级别是两件事。** 若规范证实CSV渲染器严格输出所选列，`out meta center` 可以只用于提供版本/时间/中心点，而未选择的user/uid/changeset不会因此出现在CSV中；不能只看 `meta` 字样就否定这种方案。反过来，当前尚未取得规范证据，也不能直接声称这一组合已安全成立。

服务端字段投影、特殊字段名称、表头、way/relation坐标、转义及结束标记均待确认。未把客户端接收后删除不必要字段当作最小化。没有因本轮CSV合成实验修改生产OSMSource或解锁M1.1 Execute。

## 6. 实际验证与数据保护

- 必要回归：`scripts/m1_offline_tests.py tests/test_m1_1_trial_preparation.py tests/test_m1_application.py -q --basetemp=data/test_tmp/m1_2_readiness --junitxml=data/diagnostics/m1_2_targeted_tests.xml`。
- **54 passed，0 failed/errors/skipped，35.46秒**；覆盖既有字段拒绝、资源/partial、独占草案、阻断执行、关系确认/撤销/导出。使用网络阻断入口及隔离库。
- 原586项是M1.1历史全量结果，本轮没有修改业务代码，没有重复运行整套586项；不将历史数量当本轮测试结果。
- 合成CSV桥接：2条node/way、带制表符/引号/换行的假定标准CSV转义、对象版本/时间保留、未生成联系方式。证据 `data/diagnostics/m1_2_protocol_experiment.json`，明确synthetic=true；不证明实际Overpass转义或服务端执行。
- 保护快照：`data/diagnostics/m1_2_before.json`；最终文件/三库完整性证据见 `m1_2_integrity.json`。旧M1.1草案、授权、调用和历史验收不覆盖。

本轮只有三份新报告及诊断/测试工件；不新增生产代码/配置/数据库架构/预算或授权系统。五页资料和真实企业API请求均0；七条ACRA人工状态不变，不新增生产或销售确认。
