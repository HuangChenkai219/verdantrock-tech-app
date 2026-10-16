"""Generate requested reports from actual read-only evidence and official catalog."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from verdantrock_leads.b2b_sources.catalog import load_catalog,score


def table(headers,rows):
    def cell(v):return str(v).replace('|','/').replace('\n',' ')
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+
        ['| '+' | '.join(cell(v) for v in row)+' |' for row in rows])+'\n'


def reports(evidence,tests):
    r=json.loads(Path(evidence).read_text(encoding='utf-8'));c=load_catalog('config');q=r['quality'];f=q['formal_companies'];osm=q['osm']
    root=ET.parse(tests).getroot();suites=[root] if root.tag=='testsuite' else list(root.iter('testsuite'))
    counts={k:sum(int(s.attrib.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
    if counts['failures'] or counts['errors'] or counts['skipped']:raise ValueError('Acceptance requires passing suite with native tests, no skips')
    b=r['synthetic_pbf_probe'];metrics=b['resources'];failure=r['historical_sg_failure'];scope=failure['geographic_scope']
    comparison='''# Task 5.1 数据供应商比较报告

核查日期：2026-10-12。仅查阅官方产品、API 和条款页面；没有开通试用、创建供应商账户、查询企业 API 或购买服务。表中的许可结论仅对应列明产品/目的，不能互换产品合同。所有新来源目前 disabled；任何许可未知、合同待确认或用途被禁止均不能进入正式企业库。

## 选型评分

权重：行业 30%、企业身份/资料 20%、商用与 CRM 权限 20%、目标国家 15%、API 10%、成本 5%。每项 0–5，由官方能力描述和项目需求作人工选型判断；不是实测覆盖率或准确率。unknown 不计作零分：显示已知证据下限及把未知项设为满分的理论上限，不能按区间上限排名。已知权限存在适用边界时同样须字段审核。公开营销材料只支持功能宣称，不支持许可。

'''
    comparison+=table(['来源','选型分区间','未知项','证据权重','可立即接入'],[
        [p.name,f"{score(p,c.weights)['lower_bound']}–{score(p,c.weights)['upper_bound']}",', '.join(score(p,c.weights)['unknown_criteria']) or '无（仍有字段/接入审查）',
         f"{score(p,c.weights)['evidence_weight_percent']}%",'否'] for p in c.providers])
    comparison+='''
## 最多三个后续调查对象（项目判断）

1. **ACRA / data.gov.sg**：先验证新加坡法人身份、UEN、SSIC、登记地址。低成本且许可边界较清晰；不能补足联系方式或证明登记地址是工厂。仅使用开放许可覆盖的非个人字段并署名。建议新授权后 1 次、≤20 条的有界身份试点。[企业集](https://data.gov.sg/collections/2/view)、[开放许可](https://data.gov.sg/open-data-licence)、[API](https://guide.data.gov.sg/developer-guide/dataset-apis/search-and-filter-within-dataset)。
2. **Kompass 合同数据产品**：调查制造商/产品分类及公司业务联系方式、MY/SG 样本；先取得 API、B2B、内部 CRM、CSV、终止后保留的书面授权。不得用网页机器人替代订阅数据授权。[产品](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/easybusiness/)、[CRM/API](https://www.solutions.kompass.com/our-products-services/sales-marketing-solutions/crms-apps/)、[条款](https://us.kompass.com/l/terms-of-use)。
3. **Malaysia CIDB IBS / Orange e-Book**：官方预制构件制造商与经销商分类较贴近业务；先询问获许可的小型结构化资料及当前认证状态。公开可浏览不等于批量复用或长期 CRM 权利，当前不采集目录企业/联系方式。[IBS](https://www.cidb.gov.my/eng/ibs/)、[Orange e-Book](https://smart.cidb.gov.my/en-GB/orange-e-book)。

## 关键许可核查

- **OpenCorporates**：自助商业 API 是有期限的内部许可；`restricted_for_marketing` 为 true 的记录不得营销。免费网页个人用途/符合条件的开放 API 不能直接替代专有商业 CRM 授权。公开 Essentials £225/月、500 次/月、200 次/日；MY/SG 数据和终止后保存权仍需确认。合同的 Confidential Information 删除条款不能泛化为全部 API 字段删除规则。[许可](https://opencorporates.com/legal/licence/)、[2026-09-09 自助条款](https://opencorporates.com/legal-information/self-service-api-terms-of-service/)、[价格](https://opencorporates.com/pricing/)。
- **Foursquare 普通 API**：PAYG 条款 §2.5.4 明确禁止利用 Places Data 联系企业作为潜在客户，本项目目的不适合。企业数据合同是另一产品，EULA §4.2 要求订阅明确授权 lead generation；必须重新核实新 API/交付方式所适用合同，不能沿用开放数据产品或旧 API 权利。[PAYG](https://foursquare.com/legal/terms/apilicenseagreement/)、[企业 EULA](https://foursquare.com/legal/terms/eula/)、[当前 API](https://docs.foursquare.com/fsq-developers-places/reference/place-search)。
- **Kompass**：当前条款列有 prospecting、CRM 和合约导出服务，但权限仍随方案、地区、用户、额度变化；批量导出 enriched mobile phones 有限制。订阅账户个人资料保留 6 个月不能解释为客户导出数据的 CRM 保留权。[条款](https://us.kompass.com/l/terms-of-use)。
- **D&B**：Hoovers、Direct+、Hoovers Everywhere 不能混为一种许可。核查到的 Everywhere 条款规定终止时销毁复制/提取信息；不能把该条款直接套用到其他合同，也不能假定其他合同无限保留。[Essentials 产品](https://www.dnb.com/content/dnb-marketing-website/language-masters/en_gb/home/products/hoovers-essentials.html)、[Everywhere 条款](https://hoovers-everywhere.dnb.com/Terms.html)。
- **英国 Companies House**：官方基础月度数据和 API 存在，覆盖英国；本轮未完整核实具体 dataset 的复用许可，保守标 unknown，不因政府公开网站而授予字段保存权。当前 MY/SG 试点不选它。[数据产品](https://www.gov.uk/guidance/companies-house-data-products)、[API](https://developer.company-information.service.gov.uk/)、[限流](https://developer.company-information.service.gov.uk/developer-guidelines/)。
- **工业园官网反例**：JTC 网站条款允许个人非商业下载，商业复用/信息检索存储须事先书面同意；本轮未将其作为开放企业目录接入。[JTC 条款](https://www.jtc.gov.sg/terms-of-use)。

## 统一评估表（逐产品）

每项 unknown 都保留待商务/技术确认状态。以下完整字段与 `config/b2b_providers.yaml` 一致，供后续采购审核使用。

'''
    fields=[('官方站点','website'),('官方 API 文档','api_docs'),('国家','countries'),('企业数据类型','data_types'),
        ('制造商','manufacturers'),('工厂/设施','facilities'),('混凝土/建材筛选','industry_filter'),('官网','websites'),
        ('公开业务电话','public_business_phone'),('通用邮箱','generic_business_email'),('批量查询','bulk_query'),
        ('商业内部使用','commercial_internal'),('B2B 开发','b2b_prospecting'),('长期 CRM','crm_storage'),('CSV','csv_export'),
        ('保留/删除','retention'),('收费/公开价格','pricing'),('试用','trial'),('更新','freshness'),('当前许可状态','license_status')]
    for p in c.providers:
        comparison+=f'### {p.name}\n\n'
        comparison+=table(['核查项','结果'],[[label,getattr(p,key) or 'unknown / 未核实公开规范'] for label,key in fields])
        comparison+='\n待确认：'+'；'.join(p.questions)+'。\n\n'
        comparison+='官方依据：'+', '.join(f'[资料 {i+1}]({url})' for i,url in enumerate(p.evidence_urls))+'。\n\n'
        comparison+=table(['评分项','0–5','判断依据'],[[k,v.value if v.value is not None else 'unknown',v.rationale+(f' [依据]({v.evidence_url})' if v.evidence_url else '')] for k,v in p.scores.items()])+'\n'
    comparison+='''## 后续实施关口

首先获得用途、字段、国家、实体粒度、期限、署名、CSV、衍生证据与到期删除约定，再审查凭据和预算并提出单独的小试计划。地图发现、法人核实、公司公开角色联系方式、长期 CRM 权利分别验证。供应商提供 named-person 邮箱或手机不代表本项目可以导入；优先公司总机及公司拥有的通用业务邮箱。官网补充沿用任务 4 的站点授权、身份审核、逐字段证据；不默认公开网站可无限采集。没有完整标签不评估全区域召回率。
'''
    quality='''# Task 5.1 真实库存数据质量报告

仅统计现有许可允许处理的数据，没有新增企业 API 请求或真实 PBF 导入。来源粒度分别保留，不能把 5 + 27 + 38 相加作为客户数。数据缺失表示未观察；不同验证维度保持独立。

'''
    quality+=table(['指标','正式 Overture 企业候选','独立 OSM 要素','Google 标识'],[
        ['保留记录',f['entity_candidates'],osm['element_candidates'],q['google']['place_ids_retained']],
        ['法人独立核实','未验证','未验证（元素不是法人）','不评估'],
        ['已批准生产/工厂证据',f['production_evidence_approved'],f"未验证；通用工业设施标签 {osm['facility_tag_signals']}、product 信号 {osm['production_product_tag_signals']}",'不评估'],
        ['机器目标行业候选','5条保留候选；不是已确认客户',osm['target_industry_candidates'],'不评估'],
        ['机器目标行业且有生产产品标签','无已批准独立生产证据',osm['target_production_tag_signals'],'不评估'],
        ['观察到官网',f['contact_fields_observed']['website'],osm['contact_fields_observed']['website'],'受限字段未保存/不评估'],
        ['观察到电话',f['contact_fields_observed']['phone'],osm['contact_fields_observed']['phone'],'不评估'],
        ['观察到邮箱',f['contact_fields_observed']['email'],osm['contact_fields_observed']['email'],'不评估'],
        ['行业人工确认',f['industry_human_confirmed'],osm['industry_review'].get('confirmed',0),'不评估'],
        ['存在人工确认',f['existence_human_confirmed'],osm['existence_review'].get('confirmed',0),'不评估'],
        ['联系方式人工确认',f['contacts_human_confirmed'],'未验证','不评估'],
        ['采购需求确认',f['purchase_need_human_confirmed'],'未验证','不评估'],
        ['正式销售导出条件',f['sales_export_eligible'],0,'不允许由受限内容建立 CRM']])
    quality+=f'''
## 解释及证据边界

- 正式复核队列仍为 **39 条 open**；5 条企业均未人工核实。任务 4 联系方式补充导出条件另行计算，也是 **{f['enrichment_export_eligible']} 家**，没有批准的独立工厂证据。
- 33 条字段证据仍为 source_observed（未人工批准）：名称 5、国家 5、region 10、city 10、地址 1、电话 1、网站 1。证据条数不是企业数，重复观察也不是新增客户。
- 5 个企业来源的许可状态均通过既有 Overture 许可检查；27 个 OSM 元素均为 ODbL-1.0。许可通过不等于信息真实或许可适用于任意分发；继续保留来源、署名及独立 ODbL 隔离。
- OSM 工业设施标签 {osm['facility_tag_signals']} 条；{osm['production_product_tag_signals']} 条同时有 product 标签，其中现有机器行业匹配为 matched/review 的目标候选 {osm['target_industry_candidates']} 条、同时有产品生产标签 {osm['target_production_tag_signals']} 条。通用工业产品标签不能全部算成混凝土目标客户；社区信号不能证明当前生产、产能、法人或采购需求。27 条 industry/existence review 都为 unknown。
- 既有 OSM/Overture 合法即时比较：明确名称+域名疑似重叠 {q['suspected_duplicates']['possible_overlap']}，仅名称疑似对 {q['suspected_duplicates']['ambiguous_name_pairs']}，自动合并 0。缺失域名和名称会漏掉真实关联；零匹配不是零重复的证明。
- Google 仅统计38个 Place ID；不读取或保存受限企业内容，不生成其衍生行业标签或客户名录，不做企业级交叉来源比较。
- 新加坡失败分块的企业数量为 **未验证 / NULL**。历史程序的 returned_candidates=0 是解析计数；data_available=false、HTTP504，不能解释为当地没有企业。
- 新商业来源未接入，真实企业/电话/邮箱获取数量为 **未验证**。没有可靠人工标准答案，Precision、Recall 与全区域覆盖质量均不计算。

## 本轮真实业务增量

企业、OSM 要素、Google ID、复核事项增量均为 0；行业和联系人结果未改变。仅完善离线能力和评估工具，不能声称发现能力或客户质量已在真实业务数据上提升。

## 可复现

```powershell
.\\.venv\\Scripts\\python.exe -m verdantrock_leads.cli sources quality-report
```

机器报告：`data/diagnostics/task5_1_delivery_quality.json`。完整快照证据：`{evidence}`。SQLAlchemy/SQLite 使用 mode=ro，未导出受限内容；正式数据库文件哈希和所有历史行哈希均保持一致。
'''
    acceptance=f'''# Task 5.1 验收报告

日期：2026-10-12。本阶段代码、官方来源调研和离线验收完成；**没有进行新的真实企业查询、Overpass 复测、付费 API 或大文件下载**。新加坡采集恢复、真实地区 PBF 和商业供应商效果尚未联网验收；等待下一步指定来源及新的明确授权。

## 1. 审计结果

| 来源/模块 | 现有能力和限制 |
| --- | --- |
| Overture | 官方版本化 Places v2、分块/行政边界、taxonomy/basic_category、主体/地点/来源分离；保留既有许可检查与去重。历史 Task2 四块完成：132,210 次记录读取、95,224 次边界内读取、6 次候选观察；次数含跨块/历史重复，不代表唯一企业；正式主体5条。 |
| OSM 在线 | 标签 YAML → Overpass nwr 查询 → out meta center；node坐标、way/relation bbox center，不把地图要素直接视作法人。生产标签匹配及数据存入独立 ODbL 库；公开 Overpass 可受服务负载/限制影响。 |
| Google | 新旧38个 Place ID与所有授权标记保留；内容隔离和受限持久化阻断不变。未调用 Google、未改变 US$1 预算。 |
| Planner | 历史单次执行原子 claim 保留；failed/stopped不会改作完成。恢复建议为新UUID的未授权计划；未重用旧 ID。 |
| 企业补充/审核 | 字段证据和企业/设施/独立核实维度保持；本轮没有批准客户或联系方式。商业信封只是未来桥接接口，尚不写任务4证据表。 |

### 新加坡 HTTP 504

任务 `{failure['task_id']}`，UTC {failure['started_at']} 至 {failure['ended_at']}；一次请求约1.675秒，`api_http_504`，status=stopped，data_available=false，无重试。原地理分块 tile_index={scope['tile_index']} / grid_size={scope['grid_size']}，bbox={scope['bbox']}，行政边界 `{scope['boundary_id']}` / `{scope['boundary_license']}`，max_records100，max_pages1，OSM标签查询不是 Google 文本检索。

原端点 `https://maps.mail.ru/osm/tools/overpass/api/interpreter` 保持。QL timeout≤25秒、服务端 maxsize16MiB，客户端 timeout30秒/成功响应8MiB/重试0/每任务1次/每日5次/最短间隔5秒。504只确认网关超时类别；缺少上游日志和服务端诊断，**根因 unknown**，没有据此认定固定故障服务器、DNS失败或当地零企业。该分块未完成，未签发第二次请求。

## 2. 已实现

- **Local OSM Extract**：可选 pyosmium/osmium + psutil；PBF头、SHA256、ODbL声明、署名、版本/下载日期、国家声明预检；原生进程解析节点、道路及可组装 multipolygon/boundary area，保持 node/way/relation ID、几何类型与对象版本。行政多边形与 bbox 相交筛选；代表点来自有效在范围内几何。
- 32MiB文件、100k primitive、30秒、采样RSS256MiB、结果内容8MiB、候选数量限制。资源截止或未解析关系不能声称全部覆盖；RSS是采样，非OS硬隔离保证。pyosmium面积组装可能双遍，primitive计数不含原生关系预扫描。[官方几何文档](https://docs.osmcode.org/pyosmium/latest/user_manual/03-Working-with-Geometries/)。
- 本地入库在修改前 SQLite 备份；重复来源ID幂等。旧、同或未知版本保留现有内容；高版本追加扁平观察历史和此前分类证据、更新当前评价。人工复核列保留。显式 `osm-local` 和兼容 Provider `mode=local` 都使用受保护保存，兼容CLI本地模式只读缓存边界。
- 在线故障分类覆盖429/500/502/503/504、typed DNS/超时/连接/中断；不记录任意错误消息。重试由Limits控制，每次重新预留配额、有界退避，支持数字及HTTP-date Retry-After，超过等待上限停止。429不重试、不自动切端点。新增端点配置全部pending，没有因配置列表自动得到使用权限。[OSM端点/服务政策](https://wiki.openstreetmap.org/wiki/Overpass_API)。
- `recovery`保留父任务、故障时间、类别和未完成范围，生成新UUID的awaiting_new_authorization / awaiting_local_manifest建议；不是可直接复用旧executor签名的执行任务。
- 商业 **EnterpriseDTO** 区分法人/分支/设施/地点；注册编号、所属集团、规模、主营行业和联系资料是可选字段。每字段源URL、原始字段、观察/更新日期、证据类别和许可粒度保留；四种人工确认不互相替代。
- **RightsGrant** 精确按供应商/产品/数据集/国家/身份/字段、用途/期限/保留/CSV权限检查；unknown、拒绝、到期、marketing restriction阻断。电话/邮箱须公开业务联系人证据。无真实商业客户端、无正式数据库写入器；示例明确synthetic，正式入口拒绝。
- 供应商档案/评分、数据源健康/模式/文件预检/能力/权限/预算/离线计划/质量CLI。凭据仅检查环境变量存在，不打印值、长度、片段或指纹；没有读取/显示现有 Google 密钥。

## 3. 实际执行与资源

| 项目 | 结果 |
| --- | --- |
| 新真实 Google/OSM/Overture/商业 API 请求 | 0 / 0 / 0 / 0 |
| 真实 PBF 下载/导入 | 0；工作区没有适合的真实本地文件 |
| 官方网页调研/依赖安装 | 已执行；这不是企业API验收。Windows venv安装 osmium4.3.1、psutil7.2.2；可选依赖避免影响其他来源 |
| 合成PBF原生解析 | {metrics['file_bytes']} bytes，{metrics['primitive_elements_scanned']} primitive，{metrics['derived_areas_seen']} derived area，{b['returned']} 个样本候选；node/way/relation三种标识，1个范围外、1个未组装关系 |
| 合成解析耗时/RSS | {metrics['duration_seconds']}秒 / {metrics['peak_rss_bytes']/1024/1024:.2f}MiB采样峰值；正式记录写入0 |
| 新请求费用 | US$0；历史账本保守预留US$0.128、上限US$1、账本剩余US$0.872不变，不等同Google账单 |

上述3个合成候选仅验证解析技术，不列入真实质量报告。测试中的重复导入/新旧版本更新均使用独立测试库。没有下载全球数据，也没有执行新加坡历史任务。

### 大文件计划（未执行）

[Geofabrik MY/SG/Brunei官方文件](https://download.geofabrik.de/asia/malaysia-singapore-brunei.html)本次页面显示约240MB（约251,874,432 bytes，快照时间2026-10-11T20:21:06Z），超出32MiB护栏。建议预留至少2GiB磁盘给原始文件、临时裁剪、索引、备份；这是规划估算，不是实测资源需求。完整区域文件本轮解析能力不予开放：先另行授权下载、确认磁盘/内存，然后有界生成关系成员完整的小提取或另行测试更大资源策略。当前不得把30秒/256MiB小文件测试推广为整地区吞吐保证。公共Geofabrik PBF可能去掉用户/changeset等贡献者信息；缺失保留空值。[下载说明](https://download.geofabrik.de/)。

## 4. 自动化测试

最终命令：

```powershell
.\\.venv\\Scripts\\python.exe -m pytest -q --basetemp=data/test_tmp/task5_1_delivery --junitxml=data/diagnostics/task5_1_delivery_tests.xml
```

**{counts['tests']} passed，0 failed，0 errors，0 skipped**；原有223项保留，新增加{counts['tests']-223}项。测试为离线故障/合成PBF/临时数据库测试，未替代真实供应商或地区验收。

记录：新模块先运行RED（不存在/错误行为），修复后GREEN。期间定位并修复CLI边界字段source_id/boundary_id错误；最终审查的旧PBF降级、HTTP-date退避、本地兼容入口联网边界三个Important均补回归验证，另补安全本地错误码。覆盖资源截止/国家/哈希/许可/几何、幂等/版本证据、源隔离/正式合成阻断、模型/字段许可/身份复核、费用/缺密钥、历史标记/只读CLI。实际环境Windows Python3.14.5；没有宣称macOS或所有Python版本均已实测。环境现有venv有Python路径提示，命令均成功退出；新环境可按操作文档安装。

测试机器证据 `{tests}`；原生合成解析和完整只读证据 `{evidence}`。

## 5. 历史完整性及迁移

两库SQLite integrity_check=ok、foreign_key_check=0；正式revision0006、OSMrevisionosm0001不变。**本轮不需要新schema迁移**：复用JSON provenance与独立OSM表，版本历史采用扁平JSON观察。已备份两库；全部表历史行哈希、数据库文件SHA256、任务1–5历史JSON标记、Google限制和完整调用/claim快照都严格一致。5公司、27OSM、38GoogleIDs、39open复核及33字段证据均未变化；没有实际商业数据入库。

备份：

'''
    acceptance+='\n'.join(f'- `{x}`' for x in r['backed_up_databases'])+'\n'
    acceptance+='''
## 6. 文件和接口交付

| 路径 | 本轮内容 |
| --- | --- |
| src/verdantrock_leads/multi_source/osm_local.py | 原生本地worker、manifest/资源/预检、行政几何、备份和幂等导入 |
| multi_source/reliability.py | typed故障、端点/退避模型、未授权恢复建议 |
| multi_source/offline_cli.py | 新离线来源命令与只读预览 |
| multi_source/http.py / osm.py / service.py / types.py / cli.py | 兼容模式、安全诊断、HTTP-date等待、正式合成阻断、资源统计、缓存边界 |
| multi_source/odbl_store.py | 本地对象版本保护、旧观察/分类证据保留；在线原save默认兼容 |
| b2b_sources/models.py / adapter.py / catalog.py / quality.py | 企业DTO、字段许可、离线例子、预算/凭据、选型与真实只读质量 |
| config/b2b_providers.yaml / source_reliability.yaml | 8产品完整评价、评分证据；pending端点和退避配置 |
| pyproject.toml | 可选osm-local依赖 |
| tests/test_task5_1_*.py | 新测试，不删改原223项 |
| scripts/task5_1_catalog.py / task5_1_acceptance.py / task5_1_reports.py | 重现调研配置、只读核验/合成解析、报告生成（无供应商HTTP） |
| docs/plans/task5_1-provider-reliability.md / docs/TASK5_1_OPERATIONS.md / README.md | 计划/验证记录、PowerShell与权限/资源操作说明 |
| TASK5_1_PROVIDER_COMPARISON.md / TASK5_1_DATA_QUALITY_REPORT.md / 本报告 | 最终三份交付 |

Git中任务3–5此前已存在的修改未回退、未覆盖；没有commit、push、购买服务或正式发布。

## 7. 复跑与后续

最简单离线检查：

```powershell
.\\.venv\\Scripts\\python.exe -m verdantrock_leads.cli sources quality-report
.\\.venv\\Scripts\\python.exe -m verdantrock_leads.cli sources vendors
```

完整安装、健康、权限、费用、文件预检、本地Dry Run和恢复命令见 `docs/TASK5_1_OPERATIONS.md`。供应商逐项权限/价格/证据及最多三个调查对象见 `TASK5_1_PROVIDER_COMPARISON.md`；真实企业/联系/许可/复核/重复质量见 `TASK5_1_DATA_QUALITY_REPORT.md`。

建议下一阶段首先选ACRA身份小试，或取得Kompass/CIDB明确用途许可的小样本；先匹配法人ID/集团/设施并人工确认主营生产业务，再补充公司官网、总机、通用邮箱的独立证据。许可通过和有效客户确认必须分别完成。仍未解决：真实PBF覆盖/大区域资源、未组装非面积关系、供应商MY/SG覆盖和联系人真实性、合同终止保留权、零已确认客户。不得因此编造提高的召回率或有效客户数。

本阶段停止；不启动额外查询、全球扫描、调度、UI、云端或泛微同步。
'''
    return {'TASK5_1_PROVIDER_COMPARISON.md':comparison,'TASK5_1_DATA_QUALITY_REPORT.md':quality,'TASK5_1_ACCEPTANCE_REPORT.md':acceptance}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--evidence',required=True);p.add_argument('--tests',required=True);args=p.parse_args()
    for name,content in reports(args.evidence,args.tests).items():Path(name).write_text(content,encoding='utf-8')
    print('Wrote three Task5.1 reports from verified evidence')
