"""Produce audit-only documents from reviewed local evidence; no runtime services."""
from pathlib import Path
import ast,csv,io,json,os
from datetime import datetime,timezone
from audit import ROOT,OUT,TASK,dump,sha

REPORT=ROOT/'docs/acceptance/lead-collection'/f'{TASK}_ACCEPTANCE_REPORT.md'
PLAN=REPORT.with_name(f'{TASK}_IMPLEMENTATION_ROADMAP.md')
refs={}
def ref(key,path,symbol=None,note=''):
 p=ROOT/path
 if not p.is_file():raise FileNotFoundError(path)
 text=p.read_text('utf-8-sig');line=1;end=len(text.splitlines())
 if symbol and p.suffix=='.py':
  nodes=[n for n in ast.walk(ast.parse(text)) if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==symbol]
  if not nodes:raise ValueError((key,symbol))
  line=nodes[0].lineno;end=nodes[0].end_lineno
 elif symbol:
  found=[i+1 for i,s in enumerate(text.splitlines()) if symbol in s]
  if not found:raise ValueError((key,symbol))
  line=found[0];end=line
 refs[key]=dict(path=path,symbol=symbol,line=line,end=end,sha256=sha(p),proves=note)
def link(path,label=None,base=REPORT.parent):
 return f'[{label or Path(path).name}]({Path(os.path.relpath(ROOT/path,base)).as_posix()})'
def cite(*keys):return '；'.join(link(refs[k]['path'],f"{k} · {refs[k]['symbol'] or '文件'}:{refs[k]['line']}") for k in keys)
def csvout(name,rows):
 keys=list(dict.fromkeys(k for r in rows for k in r));s=io.StringIO(newline='');w=csv.DictWriter(s,keys);w.writeheader()
 for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in r.items()})
 (OUT/name).write_text(s.getvalue(),encoding='utf-8-sig')
def addrefs():
 entries=[
 ('providers','src/verdantrock_leads/providers.py','OvertureAdapter','STAC/版本与 S3 Arrow 扫描；不是当前生产授权'),
 ('adapt','src/verdantrock_leads/providers.py','adapt_overture','Places 字段到 PlaceRecord'),
 ('legacy-overture','src/verdantrock_leads/multi_source/overture.py','OvertureSource','旧多来源 Overture 提取与逻辑计量'),
 ('legacy-osm','src/verdantrock_leads/multi_source/osm.py','OSMSource','Overpass 与本地模式入口'),
 ('google','src/verdantrock_leads/multi_source/google_places.py','GooglePlaces','Text Search/Details、字段掩码与分页'),
 ('legacy-service','src/verdantrock_leads/multi_source/service.py','search_source','旧来源执行及来源特定持久化'),
 ('legacy-cli','src/verdantrock_leads/multi_source/cli.py',None,'enable-once 来源 CLI，不能据此授予现代治理权限'),
 ('legacy-usage','src/verdantrock_leads/multi_source/usage.py','_require_legacy_writer','同库治理 trigger 阻止旧 Usage 写入'),
 ('scheduler-old','src/verdantrock_leads/search_planning/executor.py',None,'规划执行与旧 search_source 交接'),
 ('router','src/verdantrock_leads/lead_collection/router.py',None,'路由能力/现存记录投影与新执行阻断'),
 ('locator','src/verdantrock_leads/multi_source/overture_controlled/local_locator.py','select_local_records','有界本地文件、Schema/区域校验'),
 ('parquet','src/verdantrock_leads/multi_source/overture_controlled/parquet.py','batches','范围读取与解码限制'),
 ('catalog','src/verdantrock_leads/b2b_sources/catalog.py','Supplier','研究候选，禁止直接 enabled'),
 ('filtered','src/verdantrock_leads/b2b_sources/acra/filtered_transport.py','FilteredDownloadClient','真实有界 Filtered Download 协议实现'),
 ('filtered-offline','src/verdantrock_leads/b2b_sources/acra/filtered_download.py',None,'离线适配模型不是唯一真实传输实现'),
 ('batch','src/verdantrock_leads/b2b_sources/acra/batch_executor.py','execute_batch','acra_tasks calls/jobs 与业务库分库交接'),
 ('acra-stage','src/verdantrock_leads/b2b_sources/acra/service.py','stage','UEN 候选与观察暂存，不能直接当已核实客户'),
 ('acra-receive','src/verdantrock_leads/lead_collection/acra_reception.py','CapturePolicy','Filtered 六回执接收协议'),
 ('datastore','src/verdantrock_leads/lead_collection/acra_datastore.py',None,'独立 Datastore 接收/验证协议'),
 ('csv','src/verdantrock_leads/lead_collection/acra_csv.py',None,'人工文件接收与处理指纹'),
 ('owner-csv','src/verdantrock_leads/lead_collection/owner_csv.py','OwnerCsvReception','Single Owner 批准、版本与当前权限'),
 ('owner-business','src/verdantrock_leads/management/owner_business.py','recover','原操作只读恢复查询，不隐式重发'),
 ('publication','src/verdantrock_leads/management/publication.py',None,'固定 Operation/计划 Key 发布及部分进度'),
 ('worker-gate','src/verdantrock_leads/worker/service.py','_provider_gate','真实可接受的注册器类型白名单'),
 ('runtime','src/verdantrock_leads/worker/runtime.py','Worker','领取、租约、执行与终态'),
 ('fence','src/verdantrock_leads/worker/execution_fence.py','ExecutionFence','当前只接受 FixtureRoute/SyntheticTransport；UNKNOWN 锁'),
 ('usage','src/verdantrock_leads/worker/usage_governance.py',None,'现代 provider_usage 及未决预算状态'),
 ('accounting','src/verdantrock_leads/worker/provider_accounting.py','RequestAuthority','Original Worker usage authority with ACRA call mirrors'),
 ('acra-provider','src/verdantrock_leads/worker/acra_provider.py','AcraProvider','ACRA protocol integration accepts OfflineAcraTransport only'),
 ('queue','src/verdantrock_leads/worker/queue_guard.py',None,'旧 Worker 数据库队列写入围栏'),
 ('received-provider','src/verdantrock_leads/worker/received_acra_provider.py',None,'已接收 ACRA 包 → 原 Worker → commit_batch'),
 ('owner-provider','src/verdantrock_leads/worker/owner_csv_provider.py',None,'Single Owner CSV 原 Worker 接线'),
 ('retained-provider','src/verdantrock_leads/worker/retained_provider.py',None,'既有历史真实记录重放；非新采集'),
 ('osm-provider','src/verdantrock_leads/worker/osm_package_provider.py',None,'许可 OSM 包 Worker 路径，非自动在线 Overpass'),
 ('compiled-provider','src/verdantrock_leads/worker/compiled_provider.py',None,'离线编译 fixture 与测试入库'),
 ('commit','src/verdantrock_leads/worker/batch_commit.py','commit_batch','原 intent → 目标本地事务 → 完成检查点'),
 ('recover','src/verdantrock_leads/worker/batch_commit.py','recover_committed_batch','只核对原 receipt/租约/权利并补全，不再次 persist'),
 ('business','src/verdantrock_leads/lead_collection/business_ingress.py','BusinessIngress','ACRA 限定、空隔离库初始化及原子 receipt'),
 ('osm-ingress','src/verdantrock_leads/lead_collection/osm_ingress.py','OsmIngress','独立 ODbL 业务库存储及 receipt'),
 ('osm-pbf','src/verdantrock_leads/lead_collection/osm_pbf.py',None,'BBBike 有界包、许可/哈希/文件核验'),
 ('relations','src/verdantrock_leads/lead_collection/relationships.py',None,'注册主体/地点独立证据及人工关联'),
 ('read','src/verdantrock_leads/lead_collection/service.py','LeadCollectionService','来源投影、查询、受控写入与导出'),
 ('bridges','src/verdantrock_leads/lead_collection/bridges.py',None,'Registry/Map 许可投影和 ODbL 分离'),
 ('overture-read','src/verdantrock_leads/lead_collection/overture_bridge.py','OvertureMapBridge','已有 Overture 地点权限投影'),
 ('models','src/verdantrock_leads/models.py',None,'实际主体、地点、来源与复核表'),
 ('api','src/verdantrock_leads/api/app.py','create_app','生产默认锁定；development 注入服务；RBAC 路由'),
 ('source-api','src/verdantrock_leads/api/source_routes.py','install','source-runs/usage 显式国家及权限'),
 ('csv-api','src/verdantrock_leads/api/acra_csv_routes.py','install','CSV 接收页面的后端受控契约'),
 ('collection-api','src/verdantrock_leads/api/collection_control_routes.py','install','自动/手动任务及控制回执'),
 ('desktop-db','desktop/src/api/ConnectedDatabasePage.tsx','operation:"leads"','实际列表、详情、证据/关联读取'),
 ('desktop-page','desktop/src/pages/leads/DatabasePage.tsx','export { default }','真实渲染入口重导出；同文件 Demo 不能当真实入口'),
 ('desktop-source','desktop/src/api/SourceWorkspace.tsx','export','来源配置草稿/运行/账本/地点，联网测试禁用'),
 ('desktop-control','desktop/src/api/CollectionControlPanel.tsx','export','每日自动、原运行控制与未知数量显示'),
 ('desktop-csv','desktop/src/api/AcraCsvPanel.tsx','export','人工 CSV/Owner 流程界面'),
 ('bridge-client','desktop/src/api/client.ts','export const api','固定 Tauri command 传输与 DTO 检查'),
 ('rust','desktop/src-tauri/src/main.rs',None,'固定原生桥，禁止任意HTTP/Shell'),
 ('dev','scripts/d24_environment.py','services','已补齐的 synthetic 原 Worker 宿主，不能说仍未接 fixture'),
 ('enrich','src/verdantrock_leads/enrichment/service.py','EnrichmentService','独立官网证据/许可/身份核对'),
 ('geo','src/verdantrock_leads/geo.py',None,'geoBoundaries 行政区辅助源'),
 ('d14','docs/acceptance/d-series/D14_ACCEPTANCE.md',None,'HTTP200 records7，但 schema stopped；不是一直409'),
 ('d10','docs/acceptance/d-series/D10_REAL_TRIAL_RESULT.md',None,'单次超时，是否交接未知，授权已消耗'),
 ('d17','docs/acceptance/d-series/D17_ACCEPTANCE.md',None,'新审批边界，不能复用旧GET'),
 ('d22','docs/acceptance/d-series/D22_ACCEPTANCE.md',None,'Single Owner 实现与真实治理未验收边界'),
 ('task3','docs/acceptance/lead-collection/TASK3_ACCEPTANCE_REPORT.md',None,'历史 MY Overture/OSM 成功与早期500/504'),
 ('task32','docs/acceptance/lead-collection/TASK3_2_ACCEPTANCE_REPORT.md',None,'Google 初次400与后续20个ID成功分开记录'),
 ('task51','docs/acceptance/lead-collection/TASK5_1_ACCEPTANCE_REPORT.md',None,'SG OSM HTTP504，服务端根因未知'),
 ('task524','docs/acceptance/lead-collection/TASK5_2_4_ACCEPTANCE_REPORT.md',None,'真实 Filtered Download 六次HTTP、6行、2暂存'),
 ('prototype','docs/acceptance/oss/OSS-01.2-R3-04-02_ACCEPTANCE_REPORT.md',None,'32个原型检查；无生产替换及明显性能净收益'),
 ('r2','docs/acceptance/oss/OSS-01.2-R2_SECURITY_SUPPLY_CHAIN_REPORT.md',None,'历史生产23与候选26安全/闭包边界'),
 ]
 for row in entries:ref(*row)

def sources():
 implemented=[
 dict(id='overture',name='Overture Maps',countries=['MY','SG(受控/原型)'],fetch='真实 STAC/S3 代码；受控本地/Range 代码',history='RETAINED_REAL：MY 5主体/5来源/5地点；公开 division 非 Places',normalization='adapt_overture → PlaceRecord → Candidate；逐记录许可/版本',worker='离线 compiled fixture；通用真实网络没有被当前 ExecutionFence 接纳',ingress='旧路径已有5行；当前 BusinessIngress 不接真实 Overture；需受控地点写入权威',ui='OvertureMapBridge + map_places；受字段许可/同工作区约束',stop='当前合格 Places 资产、精确请求计量、真实 Worker 与目标绑定',refs=['providers','adapt','legacy-overture','locator','parquet','worker-gate','business','overture-read','task3','prototype']),
 dict(id='osm',name='OpenStreetMap（Overpass / PBF / BBBike）',countries=['MY','SG'],fetch='真实 Overpass POST；本地 OSM/PBF 接收/解析',history='RETAINED_REAL：MY 27要素；SG504，D10另一次超时结果未知',normalization='OSM type/id/version/坐标 → Candidate；要素≠公司',worker='OsmPackageRegistry 已接原 Worker；合格真实 SG 包尚缺',ingress='旧独立 ODbL 库27；OsmIngress 合成/隔离许可包事务已实现',ui='MapBridge/StoredPlaces + 国家及ODbL投影',stop='新授权的有界成功响应或合格PBF包，原Key账本和回执',refs=['legacy-osm','osm-pbf','osm-provider','osm-ingress','bridges','task3','task51','d10']),
 dict(id='google_places',name='Google Places API (New)',countries=['MY','候选SG/ID/VN/TH/CN'],fetch='Text Search POST + Details GET；Field Mask/分页/上限',history='RETAINED_REAL：Task3.2一次HTTP200/20个ID；历史库累计38个ID',normalization='Candidate 可短暂表达字段；本地仅持久化允许的Place ID',worker='未发现当前治理真实 Google transport/registry 完整接线',ingress='IDs-only；无已获证据的通用CRM内容入库权利',ui='来源诊断/历史账本；不能用38个ID冒充38家线索',stop='当前凭据/Billing/额度/条款/允许存储字段均需新验证',refs=['google','legacy-service','fence','source-api','task32']),
 dict(id='sg_acra',name='ACRA（Filtered / Datastore / 人工CSV / 既有重放）',countries=['SG'],fetch='Filtered真实链路；Datastore真实GET但严格Schema失败；CSV为人工提供',history='RETAINED_REAL：Filtered6行→2暂存；历史库7候选；D14 HTTP200/7未校验；USER_PROVIDED_REAL：D20 CSV',normalization='UEN/Local Company/活跃状态/SSIC精确规则/RightsGrant；不证明实际工厂',worker='Retained/Received/Csv/OwnerCsvRegistry 已有；实际批准的当前CSV闭环未完成',ingress='D8真实保留数据2候选、1目标receipt；isolated_business且production_authorized=false',ui='登记候选/证据/复核/CSV/Owner；D8有历史Windows回读',stop='当前Owner/来源权利/合格原始包与正式目标授权，不是再写一套CSV解析器',refs=['filtered','batch','acra-stage','datastore','csv','owner-csv','received-provider','owner-provider','business','read','desktop-csv','d14','task524']),
 ]
 catalog=[('amap','高德地图',['CN']),('baidu_maps','百度地图',['CN']),('cn_registry','中国企业登记候选',['CN']),('my_cidb','马来西亚 CIDB',['MY']),('id_ahu','印尼 AHU',['ID']),('vn_registry','越南企业登记',['VN']),('th_dbd','泰国 DBD',['TH']),('kompass','Kompass',['global']),('opencorporates','OpenCorporates',['global']),('foursquare','Foursquare API / Enterprise',['global']),('dnb','D&B',['global']),('uk_companies_house','Companies House',['GB'])]
 for identity,name,countries in catalog:
  implemented.append(dict(id=identity,name=name,countries=countries,fetch='仅研究目录/禁用候选；未发现该来源可执行 Provider',history='UNKNOWN：未找到本仓库可信真实成功批次',normalization='无该来源已验证字段映射',worker='无该来源运行适配器证据',ingress='无端到端入库证据',ui='可能有研究/草稿信息；不是可用开关或真实采集',stop='产品/条款/授权/凭据/API合同及最小Adapter尚缺',refs=['catalog','router']))
 for r in implemented:
  r.update(current_real_collection='NEEDS_AUTHORIZED_REAL_VALIDATION' if r['id'] in {'overture','osm','google_places','sg_acra'} else 'NOT_IMPLEMENTED_OR_DISABLED',continuous_real_closed_loop='NOT VERIFIED',evidence_links=[refs[k]['path'] for k in r['refs']])
 return implemented

def findings():
 rows=[]
 def add(i,severity,title,source,cause,old,evidence,root,impact,code,external,solution,accept,dep='',vendor='条件性'):
  rows.append(dict(id=f'LRI-F{i:02}',severity=severity,title=title,sources=source,countries='SG优先；按来源适用范围',historical_issue_ids=old,
   status='OPEN / 需后续授权实施或验证',functions=[dict(path=refs[k]['path'],symbol=refs[k]['symbol'],line=refs[k]['line']) for k in evidence],
   historical_record=old or '本轮跨链路审计观察，不变更唯一问题台账',evidence=evidence,root_cause_category=cause,root_cause=root,
   business_impact=impact,blocks_real_fetch=severity=='P0' and ('获取' in impact or '真实执行' in impact),blocks_formal_ingress=severity=='P0',
   blocks_automatic_collection=severity=='P0',needs_code=code,needs_external_authorization_or_credentials=external,needs_supplier=vendor,
   recommendation=solution,dependencies=dep,acceptance_criteria=accept,uncertainty='所有本次动态源健康/凭据/真实调用均未验证；不据此猜测具体外部故障',
   validation_required='NEEDS_AUTHORIZED_REAL_VALIDATION' if external else '离线定向开发与隔离测试先行；真实闭环另授权'))
 add(1,'P0','真实 Provider 尚未组成当前治理 Worker 的完整执行能力',['overture','osm','google_places','sg_acra'],'WORKER',['D6-PROVIDER-CONTRACT','D23-03'],['worker-gate','fence','dev','received-provider'],
 'ExecutionFence 精确限定 FixtureRoute/SyntheticTransport；其他注册器是受控文件/历史包，不是持续实时来源。D24已修好合成宿主，不能重新说fixture也没装配。','阻止获准后的持续真实执行；已有离线成功不弥补该缺口。',True,True,
 '在原 Worker/OwnerRuntime/UsageLedger 下按一个来源逐步组成真实执行能力；保持默认拒绝，禁止放宽类型检查作为“修复”。','同一批准scope、原Run/Operation/Usage，发送前预留、交接可证、UNKNOWN保留；目标receipt与UI均能追溯。','F05/F06及来源协议')
 add(2,'P0','旧来源执行与现代统一预算权威尚未取得完整接管证明',['overture','osm','google_places','sg_acra'],'BUDGET',['D6-PROVIDER-CONTRACT'],['legacy-cli','legacy-service','legacy-usage','scheduler-old','legacy-overture','usage','queue'],
 '旧CLI/planning调用search_source；原leads库历史provider_usage与治理worker库是不同物理账本。旧写入保护只检查同库usage_governed_insert。Overture计一次逻辑提取，不等于统计全部S3 GET。','阻止真实执行统一预算和安全接管；不是已证明当前API正在绕过权限，也不否定P0-07旧Worker修复。',True,False,
 '冻结未经治理旧实时写入口或使其仅委托原受控路由；明确历史账本只读兼容，不新建第二账本，不相加重计、不重置旧24条Usage。','逐入口证明未批准不能发送/写入，批准后统一provider_usage和Operation；底层每次请求与资源边界可核对；旧只读正常。')
 add(3,'P0','已有 BusinessIngress 不代表正式非空业务库已接管',['sg_acra','overture','osm'],'BUSINESS_INGRESS',['D6-MULTISOURCE-INGRESS','ACRA-CSV-REAL-ADMISSION'],['business','osm-ingress','commit','recover','models'],
 'ACRA received初始化要求空隔离库；receipt固定isolated_business/production_authorized=false。主库已有5主体7候选，不能直接套用空库初始化。真实Overture没有等价通用BusinessIngress路径。','阻止正式入库；已完成的D8真实隔离入库仍有效。',True,True,
 '先定义唯一目标路径/权威及隔离与正式标准；在副本设计原数据结构的最小增量绑定和来源特定写入，再单独审批正式启用。禁止删除历史数据满足空库条件。','保留旧ID/历史/预留，目标行和receipt原子提交；重启原Key恢复、无重复；正式授权和目标identity明确。','F01/F05/F06')
 add(4,'P0','历史数据与当前桌面工作区、目标路径未形成同一业务闭环',['all'],'STORAGE',[],['read','api','desktop-db','dev'],
 '当前DEV_LOCAL 667...与历史data及D8/D20为不同物理工作区；当前leads表为空。读取门禁按scope与字段许可投影，不能任意切到历史数据库。','阻止当前页面看到已获准正式入库的真实线索；不能据此认定历史记录丢失或列表API坏了。',True,True,
 '将获准的同一Worker、Management、Target及桌面连接绑定成一套可解释权威；保留日常DEV_LOCAL隔离，不直接改指针冒充正式接管。','从该桌面创建任务→原Run/targetreceipt→相同会话列表/详情/来源/重开读回；权限不足时正确隐藏。','F03/F05')
 add(5,'P0','真实 Owner 与执行/写入授权不能由 DEV_LOCAL 代替',['all'],'AUTHORIZATION',['ACRA-CSV-REAL-ADMISSION'],['owner-csv','owner-business','api','d22'],
 'Single Owner代码存在，历史真实登记/政策/封存未完成；本轮未读私密身份或启动宿主，当前有效性不能凭历史假定。','阻止真实执行和正式入库，是必要授权边界，不是应删除的代码缺陷。',False,True,
 '由唯一负责人本人通过原可信Windows宿主完成必要登记/当前政策及精确范围批准；审计不代签、不收PIN/密码、不增加第二管理员。','原身份验证、policy revision、批准subject/hash、有效时间及操作回执可复核；未批准默认拒绝。','一次集中明确范围批准；身份仍由本人操作',vendor='否')
 add(6,'P0','候选来源准入与当前数据权利未取得可执行证据',['all'],'DATA_RIGHTS',[],['catalog','router','business','bridges'],
 '23条候选enabled=false、runtime_enabled=false、请求/费用上限0。内部使用不自动授予外部网站数据许可、保留/导出权或当前版本权利。','阻止获准范围以外真实获取与正式入库；不把这23条改为“已启用”。',False,True,
 '按试点来源冻结产品/数据集/版本/字段/用途/国家/保留/署名/预算，复用原RightsGrant和Owner批准。未用来源继续关闭。','每个实际接收字段有当前权利投影；到期、撤销、字段不足时拒绝；未知不当作允许。','负责人选择试点来源及用途')
 add(7,'P0','ACRA Datastore 曾响应但严格协议未形成可接收包',['sg_acra'],'SCHEMA',['D13-DATASTORE-TRIAL','D14-REAL-RESPONSE-SCHEMA','D12-CURRENT-ACRA-PROTOCOL'],['d14','d17','datastore','acra-receive','filtered'],
 'D14已HTTP200/2527字节/records7，但response_schema_stopped，原文未保留；无法定位具体字段条件。Filtered Download曾成功是另一条协议，不能套六回执伪造Datastore证明。','阻止该Datastore批次获取后标准化及正式入库；不阻止另选合法人工CSV/Filtered试点。',True,True,
 '优先选择证据更成熟的CSV/Filtered；如继续Datastore，先限定原协议诊断字段，再取得新批准的单次响应与必要脱敏差异证据，不能凭猜测放宽schema。','实际字段/数据集/过滤/完整性/版本通过；失败保持原分类、未知候选数不补零；新请求独立批准。','F05/F06；NEEDS_AUTHORIZED_REAL_VALIDATION')
 add(8,'P0','真实用户 CSV 尚未完成当前 Single Owner→原Worker闭环',['sg_acra'],'AUTHORIZATION',['ACRA-CSV-REAL-ADMISSION'],['csv','owner-csv','owner-provider','owner-business','desktop-csv'],
 'D20收到45,802,100字节文件并接收3观察，不是本次联网。历史2个已见UEN+1未见不能直接当1个新客户；D22未真实封存/执行，当前目标库为空。','阻止该真实文件正式入库；CSV解析与原Worker适配代码已存在，不应重写。',False,True,
 '核验当前文件版本、用途/保留与处理hash，使用原Single Owner subject→seal→publication→Worker→targetreceipt；首次仅隔离业务闭环，正式另按F03。','Usage N/A且maximum_requests=0；同一Run/Operation/文件SHA、UEN和receipt，复核/重开可见；不制造6个HTTP回执。','F03/F05/F06')
 add(9,'P0','新加坡 OSM 缺少当前合格有界来源包',['osm'],'PROVIDER_INTEGRATION',['D10-SG-OSM-EXTERNAL','D10-REAL-ODBL-E2E','D10-ODBL-CLI','D13-BBBIKE-SG-ASSET'],['task51','d10','osm-pbf','osm-provider','osm-ingress'],
 'Task5.1 HTTP504；D10另一次35秒超时且是否到达未知，两者都无SG合格包。BBBike目录约37MB超过原32MiB cap，已有PBF解析器不代表资产合格。','阻止SG真实获取/真实ODbL正式闭环；MY27要素不代表SG成功。',False,True,
 '选明确授权的小区域PBF或新一次有界Overpass，保持许可/版本/hash/范围/大小；旧授权不可复用。超额方案先由负责人批准，不改cap掩盖。','合格SG包通过完整性/ODbL/current rights→原Worker→独立ODbL receipt→页面许可投影，重复0新增。','F01/F05/F06')
 add(10,'P0','Overture Places 实际资产接收和受控执行仍比Reader替换优先',['overture'],'PROVIDER_INTEGRATION',['D6-MULTISOURCE-INGRESS'],['providers','legacy-overture','locator','parquet','prototype'],
 '原nativeS3读取有真实历史，但当前受控区域资产与准确底层请求计量/Places Schema/目标路径没有完整真实闭环。R1/R2 division为行政区样本，不能证明Places。','阻止当前受控真实获取和自动正式入库；移植四函数不能解决资产/权利/治理。',True,True,
 '先固定release、Places文件/hash/schema/区域/许可/预算和原Worker交接；保留既有有界Reader。获得真实Places证据后才评估局部schema助手。','相同文件和过滤条件可追溯；区域无遗漏/误包含解释、原始行数和解码cap；原Run/receipt/Usage一致。','F01/F03/F06')
 add(11,'P0','Google 当前可用性和企业内容持久化不等于历史IDs成功',['google_places'],'DATA_RIGHTS',[],['google','legacy-service','task32','source-api'],
 '当前配置关闭；历史Text Search成功只证明当时20个ID。本轮不查看Key、不请求Billing；字段/费用估算为代码历史值。IDs-only是保存策略，不是丢字段bug。','阻止Google真实获取及企业内容正式入库；Google不是SG首闭环必选依赖。',False,True,
 '若确需Google，单独确认当前产品条款/账号/Billing/预算/field mask/保留与署名；只在许可范围执行一次新验证。不能用开源scraper绕过。','新批准请求与实际费用/Usage相连；ID与内容保存分别验收，未经许可内容不进CRM。','可选分支，不阻塞CSV试点')
 add(12,'P0','其他12来源族是研究/候选，不是已有全球运行能力',['amap','baidu_maps','cn_registry','my_cidb','id_ahu','vn_registry','th_dbd','kompass','opencorporates','foursquare','dnb','uk_companies_house'],'PROVIDER_INTEGRATION',[],['catalog','router'],
 '配置目录列出产品和可用性研究；未发现完整该来源Adapter、真实回执或Worker接线。14国配置不构成14国来源覆盖。','阻止这些来源真实获取和正式入库；不作为已实现4来源的统一故障。',True,True,
 '按国家需求只选一个具有明确权利和成本价值的产品，先协议契约、最小Adapter与映射，再接原Worker。无价值产品继续停用。','每个选中来源获得独立真实获取、字段/身份/许可、Worker和targetreceipt、UI回读；不能只验配置存在。','首个SG闭环稳定后；F05/F06')
 add(13,'P0','自动调度合成闭环不能证明每日真实净新增',['all'],'SCHEDULER',['D23-03'],['runtime','fence','desktop-control','collection-api','dev'],
 'D25/D26已具备原Run暂停继续停止/急停合成证据；当前daily有13run但不能作为真实来源净新增。缺少被许可来源的长期真实执行和业务结果口径。','阻止持续自动采集验收；不能再重做已通过Worker架构。',True,True,
 '来源闭环后仅补自动到期、手动派发、暂停/恢复/停止、急停及原Key对账的真实受控集成；新记录/重复/待复核/未知分别计数。','至少跨预定时隙与重启证据，零重复/超预算；UNKNOWN锁保留；每条净新增追溯targetreceipt和来源。','F01–F10适用项完成后')
 add(14,'P1','旧 ACRA batch 与新跨库恢复不能混认同一完成事实',['sg_acra'],'RECOVERY',[],['batch','commit','recover','publication','owner-business'],
 '旧acra_tasks jobs/calls与业务stage/终态是不同事务；新recover_committed_batch严格限定有本地目标receipt的路径。不能把旧job完成自动当新Worker/Usage结算。','影响失败后重复提交/重复计量判断；当前未运行重现或证明旧路径发生重复。',True,False,
 '接管选定旧入口时逐断点映射原job、Operation、Run与目标receipt；旧记录保持只读、UNKNOWN不退款；有完整receipt才补原检查点。','提交前/后崩溃、重复恢复、权限撤销/租约过期均保留原ID且不重发；保持Worker→Management→Target。')
 add(15,'P1','企业、注册主体、地点与工厂仍需独立证据关联',['all'],'IDENTITY_MATCHING',['D6-MULTISOURCE-INGRESS'],['models','relations','acra-stage','bridges'],
 'UEN、Place ID、OSM type/id、Overture id属于不同命名空间；名称/域名近似只能形成建议，现有关系复核有独立待核实状态。','影响真实线索质量和去重净新增，不允许地点数量冒充企业数。',False,False,
 '保留UEN精确身份，地点多址独立；建立证据充分才确认的运营/工厂关系。弱线索保持UNKNOWN，不重写已完成规则。','同名不同法人不误并、一法人多地点不丢失、关联撤销保留审计；客户准入独立验证。')
 add(16,'P1','ACRA SSIC命中不证明混凝土生产经营或有效客户',['sg_acra'],'NORMALIZATION',[],['acra-stage','task524','enrich'],
 '历史2候选存在description_conflict/description_missing；当前7 staged，未获得对应实际工厂/生产/销售证据。','影响准入及销售用途；自动提升会制造虚假“有效线索”。',False,False,
 '登记身份、行业相关、生产设施、销售资格分层；复用现有field evidence/人工复核，官网需独立许可。','SSIC只作为候选规则，证据来源/时间/字段许可可追溯；未知不提升。')
 add(17,'P1','真实结果的当前Windows展示/导出验收仍缺独立证据',['all'],'FRONTEND',[],['desktop-page','desktop-db','desktop-source','bridge-client','rust','api','read'],
 '真实渲染入口已有列表/详情/地点/来源/RBAC；D8历史Windows证明保留，当前真实新批次未执行。CLI受控CSV导出不等于所有来源桌面导出已验收。','影响负责人确认实际业务可用；静态路由/HTTP200不能代替原生回读。',False,True,
 '仅在获准同一目标入库后验证国家/地区/详情/采集时间/许可/复核/导出及重开；未接线动作保持未验证。','原生记录与原targetreceipt/Run一致；无Mock、跨国泄露或受限字段导出；不删除22页面。','F03/F04')
 add(18,'P2','读取端先投影再Python筛选，有规模上限',['all'],'INTERNAL_CODE',[],['read','bridges','overture-read'],
 'query先取得受许可views再筛选/分页，MapBridge读取READ_CAP+1并partial。不能把page limit当数据库级流式全量查询。','影响大规模读取效率/完整计数；现阶段不证明数据丢失。',True,False,
 '真实数据量增长后再对权限投影安全前提下的索引/SQL下推做有界基准；不为性能引入第二数据库。','受限字段无法通过计数/排序泄露，partial和total未知语义保留；同scope输出一致。')
 add(19,'P1','跨来源契约存在多代模型，生产字段映射尚未全覆盖',['all'],'NORMALIZATION',['D6-PROVIDER-CONTRACT'],['adapt','google','legacy-osm','acra-stage','received-provider','models'],
 'PlaceRecord/Candidate、ACRAEnterprise与ProviderBatch并存，各有许可及身份差异；不能只统一名称字段就宣称全来源契约完成。','影响字段版本/许可传递、真实来源交接与正式入库完整性。',True,False,
 '只给首批试点补显式边界映射，保留原来源ID/版本/权益/原始证据；所有来源状态逐行记录，避免全架构重构。','同一来源样本从输入到DTO到receipt到UI关键字段/精度/身份/许可一致；缺字段明确UNKNOWN。')
 add(20,'P3','Reader开源替换暂无已证明净维护收益',['overture'],'INTERNAL_CODE',[],['prototype','locator','parquet'],
 '32项为隔离原型历史结果；四函数56行移植伴随适配，strict/inclusive、NULL与解码界限不同，性能未显示优势、已退役生产行数0。','不阻塞真实闭环；强行替换反而增加语义风险。',False,False,
 '暂停以替换Reader为目标的生产接管；仅在明确GeoParquet输出/schema需求时复用小助手并登记固定Commit/版权。','净删除维护代码且同条件输出/资源/许可安全不退化，否则保留现有实现。')
 add(21,'P1','生产Arrow安全遗留不能用候选原型通过代替整改',['overture'],'INTERNAL_CODE',[],['r2','prototype'],
 '历史R2已记录23.0.1安全问题及26候选兼容/供应链边界；生产约束仍<24。本轮未联网更新漏洞扫描，不能宣称新零漏洞。','影响未来不可信真实Parquet处理准入，不是本轮修改依赖许可。',False,True,
 '单独批准最小生产依赖安全兼容任务；继承固定wheel/原型/内部使用策略，重点安全与实际native依赖，不恢复无关商业字体关键路径。','最新供应商证据、可信输入边界、精确依赖/兼容回归及回退通过；负责人批准后才改生产锁。','独立安全任务；不启动R3-04-03')
 add(22,'P2','历史外部失败根因仍不能补猜',['osm','sg_acra'],'UNKNOWN',['D11-PAST-TIMEOUT-ROOT-CAUSE','D14-REAL-RESPONSE-SCHEMA'],['d10','d14','task51'],
 'OSM504只有网关类别；D10超时没有远端完成证据；D14 strict schema没有脱敏字段差异，均不能确定更细原因。','影响诊断效率，不能靠无授权重试获得“修复”。',False,True,
 '新批准试验中保存有界安全阶段/错误分类/字段差异证据；旧失败原样保留，禁止重放旧授权。','只确认有证据的根因；请求未知时保留预算/并发锁和原Key，不填零、不自动换端点。')
 return rows

def roadmap():
 specs=[
 ('LRI-01',['A','E'],'真实执行边界与旧入口接管设计/修复',['LRI-F01','LRI-F02'],'当前CLI/Worker/fence和两代Usage证据','multi_source CLI/service、原ExecutionFence与Worker组合的最小必要范围；不另建账本/调度器','全部旧实时入口默认阻断或委托原权威；隔离逐发送/幂等/UNKNOWN测试，旧历史只读不受损',[]),
 ('LRI-02',['C'],'新加坡首批来源与唯一目标授权准备',['LRI-F03','LRI-F05','LRI-F06'],'负责人选择CSV/Filtered及目标范围；现有真实文件/权利','Owner可信宿主、当前政策/来源/国家/字段/时间/预算/目标配置，由本人完成身份','一套Single Owner批准证据；未批准默认拒绝；不假设第二管理员',[]),
 ('LRI-03',['B','D'],'ACRA合法数据包接收与统一身份映射',['LRI-F07','LRI-F08','LRI-F19'],'优先已有人工CSV或保留Filtered，当前版本/许可和处理hash','现有CsvReception/OwnerCsvReception/Filtered接收及映射；Datastore可选独立诊断','用户文件/历史/新请求分类；UEN/Local Company/SSIC/状态/字段/权利/完整性一致；零网络CSV Usage N/A',['LRI-02']),
 ('LRI-04',['E','F'],'原Worker至唯一业务目标接管',['LRI-F03','LRI-F04','LRI-F14'],'合格来源包、原批准、目标副本和历史数据清单','原BusinessIngress/Publication/Worker最小增量；正式非空库方案先副本验证','原Run/Operation/Usage连续；target行+receipt原子；原Key只补checkpoint；租约/撤销/并发/崩溃均安全；正式启用另批准',['LRI-01','LRI-02','LRI-03']),
 ('LRI-05',['J','K','G'],'真实ACRA原生回读与分层业务验收',['LRI-F15','LRI-F16','LRI-F17'],'同一批准工作区的目标receipt/候选及人工身份/行业证据','已接线页面/API必要小适配；不重设计界面/身份体系','Windows列表/详情/国家/地区/来源/复核/重开与DB一致；登记身份≠工厂≠销售；导出只含许可字段',['LRI-04']),
 ('LRI-06',['B','D','E','F'],'SG OSM合格包及独立ODbL闭环',['LRI-F09','LRI-F15'],'新批准小区域PBF或一次Overpass、ODbL/哈希/当前许可','原OSM/PBF/OsmPackageProvider/OsmIngress/MapBridge','真实包来源可证、要素非企业；原Run/隔离ODbLreceipt/原生回读；与ACRA独立复核关联，不并库抹许可',['LRI-01','LRI-02','LRI-05']),
 ('LRI-07',['B','D','E','F'],'SG Overture Places受控资产与入库',['LRI-F10','LRI-F19','LRI-F21'],'获准的真实Places文件/release/许可，生产安全前置通过','原locator/parquet/Provider及来源特定业务入口；非强行Reader替换','精确请求/扫描/解码cap；Places真实schema及同scope输出；来源版本/ID/receipt/页面可追溯；division结果不冒充',['LRI-01','LRI-02','LRI-05']),
 ('LRI-08',['H','K'],'真实日常自动采集与原Key恢复统一验收',['LRI-F13','LRI-F14','LRI-F17'],'至少一个来源真实端到端通过和当前常设授权','原scheduler/Worker计量与回执必要联调；不另造平台','跨实际时隙和重启；手动/自动同预算；原Run暂停继续停止、急停、UNKNOWN锁/不重发；真实净新增逐条对账',['LRI-05','LRI-06或LRI-07按实际纳入来源']),
 ('LRI-09',['C','B'],'可选Google或下一国家产品接入',['LRI-F11','LRI-F12'],'SG试点完成；明确产品条款/成本/可获取性','每次一个国家/一个产品，原Provider/DTO/Worker/来源特定存储','当前真实请求授权与费用、许可字段/ID-only策略分开验收；不以国家配置数量充通过',['LRI-08']),
 ]
 result=[]
 for tid,types,title,issues,inputs,scope,accept,deps in specs:
  result.append(dict(id=tid,types=types,title=title,findings=issues,inputs=inputs,outputs='代码/配置的精确差异（若需要）、隔离测试原始证据、同一权威回执、正式MD验收',allowed_scope=scope,
    forbidden='不得重置历史/UNKNOWN、创建第二写入权威/账本/Owner/调度器、扩大真实来源许可；所有真实请求/正式写入须负责人另行明确范围批准',
    acceptance=accept,dependencies=deps,status='PLANNED / 本轮不执行',decision_boundary='只有负责人下一任务指令后实施；本报告不授予网络、生产或依赖升级权限'))
 return result

def origins():
 items=[
 ('EV01','overture','RETAINED_REAL','docs/acceptance/lead-collection/TASK3_ACCEPTANCE_REPORT.md','MY历史扫描和5条持久化；与当前主库相符','不证明当前SG Places授权/运行或全世界覆盖'),
 ('EV02','osm','RETAINED_REAL','docs/acceptance/lead-collection/TASK3_ACCEPTANCE_REPORT.md','MY 27要素；重复导入0新增','不证明27家公司、SG成功或当前端点健康'),
 ('EV03','google_places','RETAINED_REAL','data/diagnostics/task3_2_final_real_evidence.json','后续单次IDs-only真实成功；历史记录与38累计ID分开','不证明当前Key/Billing、Details实测、CRM内容许可'),
 ('EV04','sg_acra','RETAINED_REAL','data/diagnostics/task5_2_4_slot4_result.json','Filtered6行接收后2条活跃候选暂存','不证明持续采集、工厂/销售或正式Worker目标'),
 ('EV05','sg_acra','RETAINED_REAL','desktop/evidence/d14_trial/result.json','本次之外D14原请求HTTP200/7行/schema失败','不是7合格企业；失败原文不能还原；批准不可复用'),
 ('EV06','sg_acra','USER_PROVIDED_REAL','desktop/evidence/d20/runtime-and-dedup.json','人工真实CSV receipt f956...，3接受观察/2历史UEN+1未见','人工接收不等于系统实时API获取或已生产入库'),
 ('EV07','sg_acra','RETAINED_REAL','desktop/evidence/d8/e2e.json','既有真实记录经原Worker入隔离业务目标；Windows回读及复核历史证据','production_authorized=false/new_collection=false；不是新批次常设授权'),
 ('EV08','overture','PUBLIC_DATA_ASSET','docs/acceptance/oss/OSS-01.2-R3-04-02_ACCEPTANCE_REPORT.md','官方division样本11553行，R1/R2留存并复用','行政区不是企业Places；不是本轮实时获取'),
 ('EV09','fixture','FIXTURE / SYNTHETIC','docs/acceptance/d-series/D26.5.2_ACCEPTANCE_REPORT.md','合成同Run控制、急停/双来源隔离和持久性历史证据','不是两个真实外部Provider，非真实费用'),
 ('EV10','all','UNKNOWN','docs/d6/issues.json','未登记可信批次的其他研究来源保持未知','不能将配置目录或未知数量标为零命中/接入成功'),
 ]
 rows=[]
 for key,source,kind,path,proves,cannot in items:
  p=ROOT/path
  if not p.is_file():raise FileNotFoundError(path)
  rows.append(dict(id=key,source=source,classification=kind,path=path,sha256=sha(p),proves=proves,cannot_prove=cannot,queried_this_task='只读文件/摘要，无新外部获取'))
 return rows

def generate():
 addrefs();ss=sources();ff=findings();rr=roadmap();ee=origins()
 dump('code-evidence-index.json',refs);dump('source-capability-matrix.json',ss);csvout('source-capability-matrix.csv',ss)
 dump('findings.json',dict(schema_version=1,scope='审计局部LRI-F编号；唯一历史问题仍为docs/d6/issues.json，本轮不修改其ID/状态',findings=ff));csvout('findings.csv',ff)
 dump('roadmap.json',rr);dump('real-data-evidence.json',ee)
 chains=[]
 for s in ss:
  chains.append(dict(source=s['id'],ui='SourceWorkspace/CollectionControlPanel/AcraCsvPanel（适用者）；研究目录不等于可执行配置',provider=s['fetch'],normalization=s['normalization'],identity='UEN/来源ID分命名空间；关系人工独立复核' if s['id'] in {'overture','osm','sg_acra','google_places'} else 'NOT IMPLEMENTED',worker=s['worker'],target=s['ingress'],readback=s['ui'],first_unproven_boundary=s['stop'],code_refs=s['refs']))
 dump('full-chain-matrix.json',chains);csvout('full-chain-matrix.csv',chains)
 discovery=json.loads((OUT/'source-discovery.json').read_text('utf-8'))
 countryrows=[]
 for country in discovery['configs']['global_catalog.yaml']['country_ids']:
  countryrows.append(dict(country=country,state='仅配置，不等于来源接入',priority=['SG','MY','ID','VN','TH','PH','CN','US'].index(country)+1 if country in ['SG','MY','ID','VN','TH','PH','CN','US'] else '以后按许可/需求',source_plan={'SG':'ACRA身份+OSM/Overture地点；Google可选','MY':'已有MY地图历史；CIDB仅研究','ID':'OSM/Google候选，AHU研究','VN':'OSM/Google候选，registry研究','TH':'OSM/Google候选，DBD研究','PH':'国家配置；无已实现菲律宾登记连接器证据','CN':'高德/百度/登记均禁用研究；Google不可用性不在本轮联网判断','US':'国家配置；没有实现统一美国登记连接器证据'}.get(country,'国家配置；仅按来源许可逐项评估，不推断官方登记API可用')))
 dump('country-matrix.json',countryrows)
 aux=[dict(id='bbbike',role='OSM PBF分发渠道，不另算独立企业Provider',refs=['osm-pbf']),dict(id='geoboundaries',role='行政边界辅助数据，不是企业线索',refs=['geo']),dict(id='website_enrichment',role='已有HTTPS/robots/身份/许可采集代码，Task4程序实际HTTP0；不是通用可抓取全球企业库',refs=['enrich'])]
 # Nominatim may occur only in historical/config geography evidence: it is not asserted as a live adapter.
 dump('auxiliary-sources.json',aux)
 counts={p:sum(f['severity']==p for f in ff) for p in ['P0','P1','P2','P3']}
 db=json.loads((OUT/'database-schema-audit.json').read_text('utf-8'));base=json.loads((OUT/'baseline.json').read_text('utf-8'))
 md=f'''# 全球线索采集模块真实来源接入与生产入库遗留问题总审计报告

- 任务：{TASK}；日期：2026-11-17；分类：lead-collection。
- 审计方式：本地静态源码、白名单配置、历史JSON/XML/报告与只读SQLite结构/聚合核对。没有实时API、网络探测、下载、服务启动或业务执行。
- 审计交付结论：**完成专项只读审计；真实来源持续自动采集及正式生产闭环仍为 BLOCKED / 未验收，不能宣布业务可用。** 本结论不改写任何历史验收状态。
- 本文与附件中的“已实现”表示源码能力，“历史实测”仅对应指定旧批次，“当前运行”须有当前宿主/授权/真实结果证据。本次未测当前凭据、Owner登记、端点健康和进程存活。

## 第一章：审计结论

### 1.1 用不同分母回答“有多少来源”

| 口径 | 本轮可证明数量 | 含义 |
| --- | ---: | --- |
| 已登记的配置出现项 | 36 | 3旧Provider、8供应商研究、23禁用候选、2路由项，包含重复来源与产品 |
| 归并的业务来源族 | 16 | ACRA多接收渠道、OSM Overpass/PBF、Foursquare两产品各归同一族；辅助边界/官网另列 |
| 有真实获取实现且存在历史真实成功数据的主来源族 | 4 | Overture、OSM、Google Places、ACRA；绝非4个当前生产可用来源 |
| 其余仅研究/禁用、未找到完整执行Adapter的来源族 | 12 | 见第三章逐项；配置不代替接口/授权/Worker |
| 当前取得“持续真实获取→原Worker→获准正式目标→Windows回读”证据的来源族 | **0个已验证** | 不表示永久不可实现，也不表示当前凭据一定无效；本次没有授权实时验证 |
| 当前国家目录 | 14 | SG/MY/ID/VN/TH/PH/CN/AU/AE/US/CA/DE/FR/IT，非14国业务覆盖 |
| 全球候选产品 | 23 | 全部disabled、runtime_enabled=false、请求/费用上限0，保持不变 |

发现范围为仓库当前受版本管理及既存本地资料。没有访问浏览器历史、外部账户或私人凭据；无法证明仓库以外曾试过的服务。别名及辅助源单列，避免用产品数冒充Provider数。

### 1.2 最大的三个技术缺口

1. **真实执行能力尚未接管原治理链。** 旧Provider会发真实请求，但当前ExecutionFence只接受合成传输；受控CSV/保留包适配器不能自动变成真实网络调度器。旧CLI/planning和现代Worker/账本之间仍需逐入口接管证明。{cite('worker-gate','fence','legacy-service','legacy-usage')}
2. **目标权威及正式入库边界未闭合。** BusinessIngress已有原子目标事务与receipt，但当前真实接收路径限定ACRA/隔离新空库，回执明确production_authorized=false。历史非空主库、隔离目标与日常桌面工作区不是同一目标。不得抹掉5主体/7候选满足空库条件。{cite('business','osm-ingress','read')}
3. **真实业务结果没有跨来源贯通到当前页面与日常自动采集。** 已有合成控制、历史真实重放、候选暂存不能代替当前批准批次的Run/Usage/receipt/页面一致性和跨时隙净新增证据。{cite('runtime','desktop-control','desktop-db')}

### 1.3 最大的三个外部条件

1. 唯一真实Owner本人身份/当前政策/精确来源及写入范围必须通过原可信宿主；历史未登记状态不由本轮替其激活。本轮未核验私密身份当前状态。
2. 当前产品、数据集版本、字段、用途、保留/导出/署名权利和合格数据包必须可核验。内部使用不取消来源服务条款；不能把候选目录当准入许可。
3. 当前API凭据、Billing/额度、外部服务健康与合格区域文件可得性缺少新实测。历史成功和失败均保留，统一标记 **NEEDS_AUTHORIZED_REAL_VALIDATION**，不得猜成Key失效、供应商故障或零企业。

### 1.4 目前数据实际在哪里

本次对23个现存数据库执行immutable只读元数据/计数/quick_check，未初始化Store、未运行迁移，所有库读取前后SHA相同。无非空WAL导致的过时视图；仍仅代表本次快照，不证明运行进程当前存活。详见 {link((OUT/'database-schema-audit.json').relative_to(ROOT).as_posix())}。

| 物理库/范围 | 当前可核验记录 | 不得扩大解释 |
| --- | --- | --- |
| data/leads.sqlite3，0007历史主库 | companies5、business_locations5、Overture source_records5；ACRA候选7/观察7，均staged；Place ID38；provider_runs18、旧Usage24、review_queue46 | 有历史物理落盘，不等于今天新的生产授权、公司身份已核实或现代Worker完整接管 |
| data/osm_leads.sqlite3，osm0001 | osm_records27、osm_assessments27 | 独立ODbL地图要素，不是27家企业 |
| data/acra_tasks.sqlite3，acra_batch0002 | calls23、jobs8、version_calls16、version_batches2等原任务/版本事实 | 不能与现代Usage简单相加，不能把jobs完成当新Worker目标receipt |
| 当前DEV_LOCAL 66709c82… | leads业务计数全0；Worker计划10、Run13（completed8、cancelled2、queued2、needs_reconciliation1），旧status reserved账本1条fixture | 不是当前无Worker实现；是合成环境，未决预留原样保留，不释放、不认作真实费用 |
| D8 250104c4…历史隔离目标 | ACRA候选2/观察2、目标receipt1/links2；synthetic=false、new_collection=false、production_authorized=false | 证明RETAINED_REAL经原Worker入隔离业务候选；不证明新抓取或生产接管 |
| D20/D22 d5cf0d0c… | leads当前0；历史接收真实CSV不等于已封存/Worker入库 | 不能把“收到真实文件”写成“已完成正式线索入库” |

## 第二章：实际架构与调用边界

```mermaid
flowchart TD
  UI[Windows React 页面] --> Bridge[固定 Tauri Rust 桥]
  Bridge --> API[FastAPI RBAC / 国家 / If-Match / Operation]
  API --> Mgmt[Management Owner决策 与 Publication固定Key]
  Mgmt --> W[原 Worker Store / Run / 租约 / 检查点]
  W --> F[原授权围栏与 provider_usage 唯一现代账本]
  F --> Syn[当前 SyntheticTransport]
  W --> Pack[已接收CSV / 保留数据 / 许可OSM包适配器]
  Pack --> AC[BusinessIngress ACRA隔离目标与本地receipt]
  Pack --> OD[OsmIngress 独立ODbL目标与本地receipt]
  AC --> Rec[原Key回执恢复和完成检查点]
  OD --> Rec
  AC --> Read[LeadCollectionService许可投影]
  OD --> Read
  Read --> API
  Legacy[旧CLI / planning] --> Net[Overture / Overpass / Google / ACRA真实协议]
  Net --> Old[旧主库 / ODbL / ACRA候选与旧调用账本]
  Old -.既有只读桥.-> Read
  Net -.尚需受控接管，不能旁路.-> W
```

前端真实渲染入口DatabasePage重导出ConnectedDatabasePage，不把同文件DemoDatabasePage当真实页面。客户端经固定Rust指令调用/v1/leads、/v1/leads/{{id}}、evidence、/v1/map/places及受控Worker/Owner接口；国家、字段权利投影在服务端执行。SourceWorkspace的连接测试明确禁用，配置草稿不是已授权启用。CLI已有受控导出函数，当前每来源桌面导出/真实采集原生操作仍须独立证据。{cite('desktop-page','desktop-db','desktop-source','bridge-client','rust','api','source-api','read')}

真实业务表包括companies、business_locations、source_records、acra_candidates/acra_observations、review_queue/review_actions、field_evidence/company_facts等，不存在本次凭概念新建的第二套enterprise表。身份/地点关系复核使用既有机制，不能将同名公司与地图工厂自动合并。Management与Worker/Target不是同一SQLite事务；目标行与本地receipt才在同一目标事务提交。完成回执恢复保持Worker→Management→Target锁顺序，只补原Run checkpoint，不再次target.persist，也不新建Usage。{cite('models','relations','commit','recover','publication')}

已有RequestAuthority在ACRA协议Worker路径先预留原Worker Usage，acra_tasks.calls只是镜像并需语义检查点后才解除external_pending；孤立预留不释放、不重试。AcraProvider已有协议执行与预算接线，但只接受OfflineAcraTransport。后续应复用该机制，不能重建账本，也不能把镜像calls算第二次消费。缺口是旧直接CLI/planning的接管及真实传输准入，而非完全没有统一计量。{cite('accounting','acra-provider')}

## 第三章：全球数据源总表

| 来源族 | 获取与历史事实 | Worker/正式目标现状 | 当前结论 |
| --- | --- | --- | --- |
'''
 for s in ss:md+=f"| {s['name']} | {s['fetch']}；{s['history']} | {s['worker']}；{s['ingress']} | {s['current_real_collection']} |\n"
 md+='''
来源登记的完整产品/别名/文件证据见能力矩阵JSON/CSV；12个候选的“未实现”是当前检索/调用链结论，不是外部服务不存在。高德/百度/商业目录代码许可与数据使用权分开；本轮未对外查新条款或使用商业API。

辅助源：BBBike是OSM文件交付渠道；geoBoundaries提供行政边界；当前未找到可核验的Nominatim企业Provider，不计为已实现；官网补充代码具备HTTPS/DNS/robots/权利/身份核对，但TASK4程序实际官网提取HTTP为0，不能宣称已有全球官网采集成功。辅助来源不扩大为新增企业Provider。

### 国家与来源优先级

| 国家 | 现有基础 / 下一步限制 |
| --- | --- |
'''
 for c in countryrows:md+=f"| {c['country']} | {c['source_plan']} |\n"
 md+=f'''
SG优先，先ACRA主体身份和原Worker目标/原生回读，再补OSM/Overture地点及独立证据关联。MY已有历史地图证据可随后接管；ID/VN/TH/PH/CN/US按许可、可获取性和维护成本推进，不以国家数为验收目标。Google只有在字段/保留/计费条件满足且确有净价值时接入。

## 第四章：每个实际来源的完整链路

### 4.1 ACRA：四条路径必须分开

**Filtered Download（真实历史成功）**：原授权与限额→metadata→initiate→poll→官方签发文件→九列CSV→Local Company/SSIC/活跃状态/UEN→ACRAService.stage→候选/观察/待人工复核。Task5.2.4六次HTTP/1066字节6行中4非活跃被排除、2暂存；后续批次累计到当前7候选。此路径不是“只有离线Adapter没有真实代码”；真实实现为filtered_transport.py与batch_executor.py。{cite('filtered','batch','task524','acra-stage')}

**Datastore（真实响应但Schema未过）**：D14单次GET→HTTP200/2527字节/7 records→response_schema_stopped→未保存合格投影/未封存/未Worker提交。早期409、D14成功HTTP与D17未再请求是不同阶段。原文未保留，无法定位strict schema具体失败条件；不能再写“从未取得Datastore真实响应”，也不能把7行补成7家有效企业。{cite('d14','d17','datastore')}

**人工CSV（USER_PROVIDED_REAL）**：D20 receipt 7a19d2d5-013a-4d61-9885-bc42ddd7bda4/revision0，文件45802100字节，SHA f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547，声明更新2026-10-14；3接受观察，2历史见过UEN+1未见。接收文件不证明当前官方API持续可用，也不证明CSV当前仍有合法保留/执行权。OwnerCsvReception→OwnerBusiness→Publication→OwnerCsvProvider→commit_batch→BusinessIngress的代码已存在，但当前真实批准/封存/执行/正式目标链尚未完整验收。CSV是本地零网络，maximum_requests=0，Usage=N/A，不得为其制造Usage或Filtered六HTTP回执。{cite('csv','owner-csv','owner-business','owner-provider','business')}

**历史重放（RETAINED_REAL）**：D8保留真实候选经原Worker→同一隔离Target原子候选/receipt→Windows列表/复核/重开，已存在真实非synthetic结果；但new_collection=false、production_authorized=false。这条已完成能力必须保留，不重复实现，也不能扩大为实时/生产通过。

Filtered接收的六回执、Datastore单响应、人工CSV接收/Single Owner协议各有不同证据要求，绝不能互造。原企业登记行业代码仅是候选依据，ACRA登记主体≠实际工厂或已授权销售客户。

### 4.2 OSM

```mermaid
flowchart LR
  A[新批准 Overpass 或合法PBF] --> B[完整性/范围/ODbL/版本/原始ID]
  B --> C[OSMSource或本地解析]
  C --> D[Candidate与质量评估]
  D --> E[许可包与OsmPackageRegistry 原Worker]
  E --> F[OsmIngress 独立ODbL事务和receipt]
  F --> G[MapBridge许可投影与Windows地点页]
  G --> H[与ACRA主体独立人工关联]
```

上图是目标链路；B之前SG合格当前包尚缺。MY历史27要素的旧直接落盘已存在。Task5/5.1 SG HTTP504确认的是网关超时类别，不证明端点内部根因；D10另一次超时是否交接未知且一次批准已消耗。不存在本轮“修好504”的证据。BBBike全SG文件大小超过原cap，不能自动提高cap或换端点。OSM node/way/relation、bbox中心/坐标代表点不是实际生产厂房证明。{cite('legacy-osm','osm-pbf','osm-ingress','task51','d10')}

### 4.3 Overture

旧路径：release/STAC→Arrow S3 Dataset→bbox/列投影→adapt_overture→分类/去重→旧主库5条主体/地点/来源→OvertureMapBridge。新受控路径已有区域资产/元数据/hash/Range/解码预算→本地筛选，但尚缺被批准的真实Places资产到原治理Worker与来源特定目标的完整闭环。多来源wrapper的一次arrow_extraction不是底层GET次数。{cite('providers','adapt','legacy-overture','locator','parquet','overture-read')}

R3-04-02固定OvertureMaps2.1.1 commit 3e693010468962c7cac6246904117fd2b42f6a0e；移植4函数约56行，32个唯一原型检查历史通过。可信公开division样本11553行不是企业Places；全文件超过原A的2MiB约束，公平比较使用派生512行；strict/inclusive、NULL及解码限制存在差异。原型实测未证明C优于A，已可退役生产LOC为0。因此目前不建议为替换Reader启动生产接管，资产/权利/真实Worker/Target比Reader重写优先。{cite('prototype')}

### 4.4 Google Places

配置/单次授权→Text Search New POST / Field Mask / paging→内存Candidate→只保存Place ID与统计→来源诊断/历史账本。Details GET有实现，不等于已有对应真实Details成功证据。Task3.1 HTTP400原因当时未知，Task3.2后续诊断与更新凭据复测成功为不同阶段；成功一次20ID不应与累计38ID混为同批。

当前配置关闭；本次不检查Key值、Billing或账户。现有政策明确IDs-only且禁止把Google内容直接写CRM，这是数据权利边界，不能作为解析bug去除。应取得当前条款/许可/字段保留与计费证据后再决定是否值得接入Worker。开源Google抓取器不能解决这类数据权利条件。{cite('google','legacy-service','task32')}

### 4.5 其他来源

其余12来源族均为“研究/禁用配置→（没有完整真实Adapter/字段合同证据）→（没有该来源Worker绑定）→（没有正式目标receipt）→目录/草稿”。每个来源独立列在full-chain-matrix，不把这类空链路表述为已经接通。Companies House在研究目录中，不能因为国家目录没GB就遗漏；PH/US在国家目录中，也不能反推已有当地企业注册接口。

## 第五章：遗留问题清单

本轮共登记{len(ff)}个审计观察：{counts}。**LRI-F是本轮观察键，不是第二套唯一问题台账**；历史ID/状态/89条记录原样保留。跨链路观察可关联同一历史问题，但不重复创建其历史ID。P0包含“来源选中时必须满足的外部准入条件”，并不全部属于代码缺陷；Google和未实施国家的P0不会自动成为ACRA离线试点的依赖。

| 编号 | 等级 / 根因类别 | 问题 / 业务影响 | 证据 |
| --- | --- | --- | --- |
'''
 for f in ff:md+=f"| {f['id']} | {f['severity']} / {f['root_cause_category']} | {f['title']}；{f['business_impact']} | {cite(*f['evidence'][:3])} |\n"
 md+=f'''
每项20余字段（当前状态、历史ID、国家、函数/行、证据、原因、3类阻断、代码/外部/供应商需求、解决方式、依赖、验收）见 {link((OUT/'findings.json').relative_to(ROOT).as_posix())} 与CSV。不是所有P0都应立刻改代码；安全拒绝是正确行为。未经批准不得移除Owner、空库、source rights、queue_guard或admission_guard来使测试通过。

## 第六章：根本原因与历史差异

过去难以稳定获得真实线索，不是一个Parquet解码器问题：**旧一次性真实试验、现代常设治理、隔离目标、日常桌面读库与业务身份准入分别成立，却尚未对同一当前来源/批准/Run/目标形成完整组合。** 外部响应可能失败，成功响应也可能Schema不合格；合格记录进入暂存也不自动满足企业/工厂/客户准入。

历史D6两项尚未解决；D10真实SG ODbL闭环仍缺合格来源包；D11消费授权显示已修好但旧超时根因仍未知；D13接收/PBF技术实现不代表外部资产已获；D14实际响应失败在Schema；D17只是新批准前准备；D19接收界面与D20人工文件不等于D22真实Owner执行；D23旧fixture装配问题已被D24/D25关闭，不能沿用其旧审计结论误报当前缺失。D26.5/D26.6的控制、旧Worker围栏和跨库恢复合成成果保留为既有能力，不再重造Worker。

本轮未发现可依据现有只读证据断言的“当前外部服务已经修好/凭据有效/某字段肯定错误”。D14失败原文不可恢复、D10远端交接不可证实，都保持UNKNOWN。当前文件计数不是授权有效性测试；当前库读取成功不是Windows原生验收。

## 第七章：开源复用建议

| 能力 / 当前位置 | 建议 | 新依赖/二进制及限制 | 对真实阻塞的作用 |
| --- | --- | --- | --- |
| PyArrow Dataset / providers、locator、parquet | 保留成熟解码、列投影、batch扫描；安全版本单独任务 | 已有二进制；生产23与候选26边界、<24约束不改；历史安全问题仍需处理 | 可减少通用读取重复，不能取得来源许可/生产授权 |
| OvertureMaps Reader/Writer四函数 | 仅小型GeoParquet schema/output助手条件复用；暂不替换Reader | 固定Commit/文件SHA/版权/许可证；纯函数不引入CLI/字体 | 已证明的净维护收益不足；不解决资产和Worker接管 |
| DuckDB | 复杂聚合/多文件离线分析有明确需求再原型 | 当前未纳入生产；新增原生二进制/许可/安全/Windows成本 | 不解决Owner、来源或目标receipt，不为本闭环新增 |
| OSM/PBF解析 | 复用已有Pyosmium/现有PBF适配，补合格包 | 已有原生处理、Windows兼容需保留既有证据；ODbL单独 | 主要缺口是合法有界SG包与真实闭环，不是重新造解析器 |
| Shapely地理计算 | 保留现有成熟组件和真实bbox/边界语义 | 已有GEOS原生；坐标/CRS/点与工厂概念不混 | 改善空间准确性，不能证明企业运营关系 |
| CSV/JSON | 保留标准库和既有有界解析/Schema | 无需pandas/dlt/新数据库；大文件/NULL/文本SSIC约束 | 首先用已完成解析打通批准与Worker，避免重复实现 |
| 名称/实体匹配 | 保留RapidFuzz为建议工具、UEN精确身份与人工复核 | Dedupe/Splink/OpenRefine未在本轮实测，不引入训练/服务依赖 | 字符串相似度不能取代法律主体与工厂关联 |
| 质量规则 | 复用既有验证/证据/unknown分层 | 未发现需要新质量平台的证据 | 优先补实际来源字段合同与真实结果核对 |

许可证按内部使用方式和实际来源登记；技术能力、软件许可证和数据服务条款分开。当前不把无关字体商业分发审计放在真实接入关键路径，也不宣布供应链未决项通过。Worker、UsageLedger、Single Owner、UNKNOWN、发送围栏、BusinessIngress、UEN及人工准入继续自主控制。

## 第八章：后续开发路线

完整中型任务定义、输入/输出、修改/禁止范围、依赖和验收在 {link(PLAN.relative_to(ROOT).as_posix())}；机器表在roadmap.json。本轮仅规划，未启动任何修复/来源接入/生产升级，也不启动R3-04-03。

```mermaid
flowchart TD
  T1[LRI-01 原权威接管旧入口] --> T4[LRI-04 原Worker与唯一目标]
  T2[LRI-02 Owner及来源目标范围] --> T3[LRI-03 合格ACRA包]
  T3 --> T4
  T2 --> T4
  T4 --> T5[LRI-05 Windows真实回读与准入]
  T5 --> T6[LRI-06 OSM ODbL闭环]
  T5 --> T7[LRI-07 Overture Places闭环]
  T5 --> T8[LRI-08 实际自动时隙与恢复]
  T6 --> T8
  T7 --> T8
  T8 --> T9[LRI-09 可选Google与下一国家]
```

LRI-08只依赖最终纳入自动计划的来源，不强制先接所有地图；CSV/历史包的零网络业务链可在真实网络路径尚未获准时先完成。生产Arrow安全整改为独立明确任务，不能在本审计或原型内偷偷升级。

## 第九章：最终真实业务验收标准

| 层次 | 必须具有的证据 | 不能代替它的证据 |
| --- | --- | --- |
| 真实获取 | 新且有效授权、原请求Key/额度/来源/版本/完整响应或合法人工包；来源性质明确 | 历史文件、HTTP200、合成Transport |
| 标准化 | 原始字段→DTO→许可/身份/版本/证据映射，异常/NULL/范围/CRS解释 | 行数相同或只解析名称 |
| 原Worker | 原Run/Operation，租约/权限/预算正确；零网络Usage N/A | 直接CLI导入、fixture运行成功 |
| 正式目标 | 唯一批准路径/写入权威，目标行+receipt原子，旧数据完整 | isolated_business/production_authorized=false |
| 恢复与计量 | 原Key幂等、崩溃/并发/撤销/租约；UNKNOWN保留原预算和锁 | 换任务重发、只看completed、把SETTLED业务状态当费用结算 |
| 原生读取 | 同一批准目标Windows列表/详情/国家/来源/复核/重开；许可导出 | 路由存在、Toast、旧D8截图或编译成功 |
| 持续自动 | 实际到期时隙、每日预算/急停、跨重启真实净新增逐条回执 | 打开开关、配置14国、累计fixture处理数 |
| 业务资格 | 主体/地点/工厂/行业/销售分别有合法证据和人工准入 | UEN存在、SSIC命中、地图同名/标签 |

每个试点用一张同批次证据表串联上述层次；缺层就明确部分通过/未验证。已通过的独立合成控制不重复计为新的真实通过。未取得合格响应，候选数量保持未知，不报告当地零企业。

## 第十章：需要负责人决定的事项

1. 是否批准下一中型任务，并选择SG首批采用当前可核验人工CSV/既有真实重放还是新Filtered请求。建议先零网络合法包闭环；历史授权不重用。
2. 指定唯一业务目标及本轮只验隔离业务还是申请后续正式接管；非空历史库不能清空或复制后更改authority_path冒充新权威。
3. 唯一Owner本人通过原可信Windows入口完成需要的当前身份/政策和范围批准。工程师不请求/读取密码、PIN或私人Token，不增加第二管理员。
4. 如需新真实请求，集中批准准确产品/端点/方法/国家/字段/条件/版本/时间/请求次数/字节/费用/重试/保存范围及失败停止规则。Google另需Billing和内容使用条件；不由本审计授权。

不需要负责人逐条批准普通只读排查；也不需要为未选中的12来源、字体商业分发或Reader替换重复审批。

## 第十一章：本轮执行、测试与保护

### 实际执行

检查实际src/config/tests/docs/migrations/worker_migrations/acra_batch_migrations/scripts/desktop；根目录multi_source、worker、b2b_sources不存在，相应实现位于src/verdantrock_leads。AST索引1997个符号/209个路由装饰器是定义统计，不是209个接口实测。阅读89问题历史/最新scoped状态、关键验收和JSON原始证据，未修改台账。

本轮新增只读辅助脚本/附件与两份MD；只更新现有catalog、INDEX及功能目录的文档关联/派生输出，**不提升任何业务feature状态或历史验收结论**。AGENTS与既有未提交成果均保护。没有新的业务能力，受影响的SOURCE-ACRA/ACRA-FILTERED/SOURCE-OSM/SOURCE-OVERTURE/SOURCE-GOOGLE/WORKER-RUNTIME/WORKER-BUDGET/WORKER-RETAINED-INGRESS等仅作为文档证据索引关联。

### 测试状态和证据范围

| 项目 | 本轮状态 | 证明边界 |
| --- | --- | --- |
| 23库immutable只读Schema/聚合/quick_check | PASS | 不表示正式写入或迁移验收 |
| 四来源及12候选逐链路静态审查 | PASS（审计覆盖） | 来源持续真实业务仍未通过 |
| P0证据/影响/建议/验收字段自检 | 见validation.json最终结果 | 不解决P0本身 |
| 文档归档/链接/目录覆盖及定向门禁 | 见validation.json/command-results.json实际结果 | 只表示文档及映射完整 |
| 当前真实API/凭据/Billing/数据下载/正式入库/Windows真实操作 | NOT RUN | 本轮明确禁止；需要NEEDS_AUTHORIZED_REAL_VALIDATION |
| 无关业务回归、构建、性能和真实来源重测 | NOT RUN | 未修改业务代码，不重复历史用例 |

历史Task3/5/D8/D26/OSS测试数字只作为既有证据，没有重复计入本轮新测试。静态源码审计不是行为PASS，P0仍按findings中现状等待实施。本轮没有业务失败复测；若文档检查首次失败则保留日志和独立复核，不覆盖历史失败。

定向目录验证实际运行19项，19 PASS、0 FAIL；这些是本轮新的文档/覆盖检查，不是19项真实来源业务验收。索引生成首次出现OSError 22（index-01.txt），原命令第二次成功（index-02.txt），未更改生成器、文件权限或业务代码，具体瞬时原因UNKNOWN，首次日志保留。外部请求与生产写入测试全部NOT RUN。

### Git与完整性

开始main / {base['git']['head']}；开始前8个tracked修改、834个untracked、暂存0。baseline.json在首个本轮helper后记录835个untracked，因此835不是全由本任务新增。冻结3874个既存非敏感文件摘要，保护499逻辑文件/39路径基线/31原数据库保护组/3历史迁移副本/68原PE/756生产Arrow文件/571字体；31是历史保护库集合，不等于31个生产库。本次23只读库另作SHA前后与最终核对。旧文档经已批准迁移的逻辑路径按原迁移证明核验，不重签基线。

不读取.env、desktop-connection/token、Owner SID/私密会话、DPAPI或凭据值。未运行抓取/业务API/Worker/Store初始化/迁移；无本轮网络采集与费用。准确最终Git计数、七个可变目录文件前后摘要、数据库与保护检查在final-integrity.json；新增与修改文件准确路径/SHA在delivery-manifest.json。若有漂移，先记录，不能以本文静态描述掩盖失败。

## 附件入口

'''
 attachments=[('source-capability-matrix.json','数据源能力矩阵'),('source-capability-matrix.csv','能力矩阵CSV'),('full-chain-matrix.json','逐来源完整链路与首个未证实断点'),('full-chain-matrix.csv','链路CSV'),('source-chain-graphs.json','16来源逐个六阶段有向链路图数据'),('config-family-map.json','36项配置到16来源族逐项映射'),('findings.json','完整遗留问题与解决/验收字段'),('findings.csv','问题CSV'),('code-evidence-index.json','实际文件/函数/行号/SHA索引'),('reading-record.json','阅读资料与4份历史XML边界'),('roadmap.json','后续中型任务依赖与边界'),('country-matrix.json','14国家范围与优先级'),('real-data-evidence.json','真实数据证据与不可证明范围'),('evidence-classification-definitions.json','真实/保留/人工/公开/合成/未知六类定义'),('auxiliary-sources.json','辅助来源与计数边界'),('historical-issue-snapshot.json','89条历史问题只读快照'),('database-schema-audit.json','23库结构与聚合只读核验'),('baseline.json','本轮独立基线'),('command-results.json','审计/检查执行记录'),('validation.json','交付自检'),('final-integrity.json','最终保护/Git/数据库核验'),('delivery-manifest.json','准确交付清单')]
 for name,label in attachments:md+=f"- {link((OUT/name).relative_to(ROOT).as_posix(),label)}\n"
 md+='''
最终结论：**审计资料可供负责人审阅；当前全球持续真实采集与正式生产入库不具备统一通过证据。应先完成SG单一来源的授权、原Worker、唯一目标和Windows真实回读，再接地图互补和自动时隙。** 本任务不启动修复、R3-04-03或真实采集。
'''
 REPORT.write_text(md,encoding='utf-8')
 plan=f'''# {TASK} 后续中型开发路线（规划，未执行）

依据 {link(REPORT.relative_to(ROOT).as_posix())} 和原唯一问题台账。本文件不授予网络、生产、身份或依赖升级权限。中型任务统一阶段验收，不逐命令审批；所有实际业务写入和来源请求必须有具体范围授权。

任务类型：A代码修复，B Provider接入，C外部授权/配置，D标准化，E Worker接入，F正式入库，G数据质量，H自动/恢复，I开源复用，J前端接入，K综合验收。I不是必选，未证明净收益不强制引入。

'''
 for r in rr:
  plan+=f"## {r['id']}：{r['title']}\n\n- 类型：{','.join(r['types'])}；依赖：{', '.join(r['dependencies']) or '无；可离线准备'}。\n- 输入：{r['inputs']}。\n- 输出：{r['outputs']}。\n- 修改范围：{r['allowed_scope']}。\n- 禁止：{r['forbidden']}。\n- 验收：{r['acceptance']}。\n- 问题关联：{', '.join(r['findings'])}。\n- 停止：范围/权利失效、数据漂移、UNKNOWN无证据、需要扩大安全契约时停止受影响写入，保留事实；不自动下一任务。\n\n"
 plan+='''## 统一停止与结果分类

PASS必须指明层次与证据；FAIL表示实际失败；BLOCKED表示关键条件不满足；UNKNOWN保留未知事实；NOT RUN表示未执行，均不能计入PASS。未解决P0不得宣布所选来源整体真实业务通过。CSV不需要虚构Usage；已交接请求UNKNOWN不释放预算与锁；恢复不得换Key或第二次target.persist。历史合法数据不得因回退删除。

每项任务完成生成docs/acceptance/lead-collection/<任务ID>_ACCEPTANCE_REPORT.md并登记原catalog/INDEX，原始证据独立目录；引用原ID、不重置issues.json。本轮所有任务均PLANNED，不启动任何一个。
'''
 PLAN.write_text(plan,encoding='utf-8')
 print(json.dumps(dict(report=str(REPORT),sources=len(ss),findings=counts,refs=len(refs),roadmap=len(rr)),ensure_ascii=False))

if __name__=='__main__':generate()
