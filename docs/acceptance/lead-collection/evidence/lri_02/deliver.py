"""LRI-02 documentary preparation only. Does not install or activate authorization."""
import ast, csv, io, json, os, sys, xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from audit import ROOT, OUT, SHARED, dump, sha, state, protection

DOC=ROOT/'docs/acceptance/lead-collection'
OWNER_ROOT='data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1'
DAILY_ROOT='data/test_tmp/d1_3_66709c82-9db4-4896-903c-546aa261a430'
D8_ROOT='data/test_tmp/d1_3_250104c4-0684-42fd-ba03-5afe774e5b4a'
DATASET='d_c0650f23e94c42e7a20921f4c5b75c24'

def load(p):return json.loads(Path(p).read_text('utf-8-sig'))
def csv_write(name,rows):
    stream=io.StringIO(newline='');w=csv.DictWriter(stream,fieldnames=list(rows[0]));w.writeheader()
    for row in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})
    (DOC/name).write_text(stream.getvalue(),encoding='utf-8-sig')

def tests():
    cases=[]
    for name in ['authorization-tests-02.xml','historical-authority-01.xml']:
        for node in ET.parse(OUT/name).getroot().iter('testcase'):
            cases.append(dict(id=node.get('classname','')+'::'+node.get('name',''),status='FAIL' if node.find('failure') is not None or node.find('error') is not None else 'NOT RUN' if node.find('skipped') is not None else 'PASS',evidence=name,
                input_classification='RETAINED_REAL (temporary-target offline replay)' if 'test_d8_retained' in node.get('classname','') else 'FIXTURE / SYNTHETIC'))
    if len({r['id'] for r in cases})!=len(cases):raise ValueError('Repeated final test ID')
    result=dict(unique_count=len(cases),counts=dict(Counter(r['status'] for r in cases)),cases=cases,
        classification='29 FIXTURE / SYNTHETIC and 2 RETAINED_REAL offline-replay tests; only temporary SQLite writes. Test names containing real_owner refer to synthetic host fixtures, never the real human.',
        historical_results_recounted=False,first_attempts='first-attempts.json',coverage_tests_counted_separately=True)
    dump('test-results.json',result);return result

def evidence():
    files=['AGENTS.md','docs/acceptance/README.md','docs/development/WINDOWS_DEVELOPMENT_POLICY.md','docs/coverage/SYNC_PROCESS.md',
        'docs/acceptance/lead-collection/LEAD-REAL-INGRESS-AUDIT-01_ACCEPTANCE_REPORT.md','docs/acceptance/lead-collection/LEAD-REAL-INGRESS-AUDIT-01_IMPLEMENTATION_ROADMAP.md',
        'docs/acceptance/lead-collection/LRI-01_ACCEPTANCE_REPORT.md','docs/acceptance/oss/OSS_OPEN_SOURCE_REUSE_POLICY.md','docs/d6/issues.json',
        'config/acra.yaml','config/acra_batch.yaml','config/windows_dev.json','scripts/d22_windows.py','scripts/d22_owner_host.py','scripts/d22_environment.py','scripts/d1_3_desktop.py','scripts/d4_workspaces.py',
        'desktop/scripts/d22-launch-from-explorer.cmd','desktop/src/api/OwnerGovernancePanel.tsx','desktop/src/api/ConnectedDatabasePage.tsx',
        'desktop/evidence/d14_trial/result.json','desktop/evidence/d14_trial/host-status.json','desktop/evidence/d20/runtime-and-dedup.json','desktop/evidence/d8/e2e.json','data/diagnostics/task5_2_4_slot4_result.json',
        'docs/acceptance/lead-collection/evidence/lri_01/delivery-manifest.json','docs/acceptance/lead-collection/evidence/lri_01/source-change-register.json']
    files += ['src/verdantrock_leads/'+x for x in ['management/owner_runtime.py','management/owner_business.py','management/single_owner.py','management/publication.py','management/service.py','management/standing.py','management/standing_contracts.py',
        'lead_collection/acra_reception.py','lead_collection/acra_csv.py','lead_collection/acra_datastore_schema.py','lead_collection/owner_csv.py','lead_collection/business_ingress.py','lead_collection/retained_acra.py',
        'worker/store.py','worker/service.py','worker/runtime.py','worker/owner_csv_provider.py','worker/received_acra_provider.py','worker/provider_accounting.py','worker/usage_governance.py','worker/execution_fence.py',
        'b2b_sources/acra/filtered_transport.py','b2b_sources/acra/batch_executor.py','b2b_sources/acra/service.py']]
    rows=[]
    for rel in files:
        path=ROOT/rel;row=dict(path=rel,exists=path.is_file(),sha256=sha(path) if path.is_file() else None)
        if path.is_file() and path.suffix=='.py':
            tree=ast.parse(path.read_text('utf-8-sig'))
            row['definitions']=[dict(name=n.name,line=n.lineno) for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))]
        rows.append(row)
    dump('code-and-history-index.json',rows)
    b=load(OUT/'baseline.json');lri=load(ROOT/'docs/acceptance/lead-collection/evidence/lri_01/source-change-register.json')
    dump('lri01-inheritance.json',dict(source_files=len(lri),unchanged=all(sha(ROOT/r['path'])==r['after'] for r in lri),
        report_sha256=sha(ROOT/'docs/acceptance/lead-collection/LRI-01_ACCEPTANCE_REPORT.md'),no_historical_acceptance_rewrite=True))
    before=ROOT/'docs/coverage/features.json'
    if sha(before)!=b['files']['docs/coverage/features.json']:raise ValueError('Feature source changed before freeze')
    if not (OUT/'business-features-before.json').exists():dump('business-features-before.json',load(before)['features'])

def prepare():
    test=tests();evidence()
    dbs=load(OUT/'database-audit.json')['databases'];pending=load(OUT/'csv-pending-verification.json');runtime=load(OUT/'runtime-snapshot.json')
    target_rows=[]
    for r in dbs:
        parent=Path(r['path']).parent.as_posix();bindings=r['bindings'];meta=bindings.get('worker_meta',{})
        ingress=bindings.get('business_ingress_meta',[{}])[0];management=bindings.get('management_version',[{}])[0]
        receipts=r.get('receipts',[])
        role='historical_backup_or_isolated_workspace'
        if r['path'].startswith('data/backups/'):role='historical_backup_do_not_activate'
        if parent=='data':role='protected_historical_original'
        if parent==DAILY_ROOT:role='current_DEV_LOCAL_synthetic_only'
        if parent==OWNER_ROOT:role='D22_original_owner_CSV_workspace_pending_human_authorization'
        if parent==D8_ROOT:role='D8_retained_real_isolated_history'
        known_real=r['path']=='data/leads.sqlite3' or any(x.get('synthetic') is False for x in receipts)
        if not any(r['counts'].get(k,0) for k in ['companies','acra_candidates','business_locations','source_records','osm_records']):real='NO_ROWS_IN_AUDITED_BUSINESS_TABLES (pending Management may still contain real projection)'
        else:real='YES_WITH_HISTORICAL_EVIDENCE' if known_real else 'UNKNOWN_OR_MIXED; counts alone do not establish real origin'
        target_rows.append(dict(path=r['absolute_path'],relative_path=r['path'],role=role,database_id=meta.get('authority_id') or ingress.get('snapshot_id') or 'UNKNOWN_NO_STORED_DATABASE_ID',
            authority_path=meta.get('authority_path','NOT_APPLICABLE_NON_WORKER'),management_bound_path=management.get('bound_path'),target_bound_path=ingress.get('bound_path'),
            counts=r['counts'],sha256=r['sha256_before'],schema=r['bindings'].get('alembic_version'),contains_real_data=real,
            production_authorized='false_in_existing_receipts' if receipts and all(x.get('production_authorized') is False for x in receipts) else 'UNKNOWN_NO_CURRENT_PRODUCTION_APPROVAL_EVIDENCE',
            worker_database=str((ROOT/parent/'worker.sqlite3').resolve()) if (ROOT/parent/'worker.sqlite3').is_file() else None,
            receipt_count=len(receipts),receipt_execution_ids=[x['execution_id'] for x in receipts],
            windows_read='current_DEV_LOCAL_configured; native_read_NOT_RUN' if parent==DAILY_ROOT else 'historical_D8_evidence_only; current_read_NOT_RUN' if parent==D8_ROOT else 'NOT_RUN',
            recommendation='SELECTED_A_preparation_only; not initialized or authorized for execution' if r['path']==OWNER_ROOT+'/leads.sqlite3' else 'PROPOSE_B_future_formal_candidate_requires_nonempty_takeover_design' if r['path']=='data/leads.sqlite3' else 'preserve; no target activation',
            quick_check=r.get('quick_check'),foreign_key_violations=r.get('foreign_key_violations')))
    csv_write('LRI-02_TARGET_DATABASE_MATRIX.csv',target_rows)
    sources=[dict(path='A_OWNER_CSV',classification='USER_PROVIDED_REAL',availability='BLOCKED for execution: retained projection parses; complete CSV/current human approval not confirmed',current_authorization='BLOCKED: no Owner identity/policy/source/seal/worker decision',
        integrity='PASS pending/projection SHA and declared file hash; full raw file rehash UNKNOWN',fields='six intake columns; company_name business fact; UEN identity/provenance; no address/person fields',
        maturity='OwnerCsvReception -> OwnerCsvProvider -> original Worker -> BusinessIngress implemented and synthetic-tested',integration_cost='LOWER: reuse exact pending in original D22 root; different file/version needs reviewed registration changes',
        real_execution_conditions='Human source declaration/current rights, source and isolated target selection, policy/decision, current retention and hashes, original Worker binding; maximum_requests=0; Usage=N/A',
        maintenance='Low for this fixed batch; arbitrary new CSV is not already supported',recommendation='SELECTED_PREPARATION_ONLY; retain original pending expiry '+pending['retention_until'],evidence='evidence/lri_02/csv-pending-verification.json'),
        dict(path='B_FILTERED_DOWNLOAD',classification='RETAINED_REAL historically; LIVE_REAL_FETCH NOT RUN',availability='BLOCKED: current network sender not admitted; old default client retired in LRI-01',current_authorization='BLOCKED: old one-shot IDs not reusable; no new network approval',
        integrity='Historical six rows/two staged and schema mapping exist; no current payload or freshness proof',fields='nine bounded corporate columns; current official schema NOT RUN',
        maturity='GET JSON initiate/poll/download protocol and accounting fixtures implemented; current real transport/target binding incomplete',integration_cost='HIGHER: exact network/Worker/Usage/receipt composition and current official terms required',
        real_execution_conditions='New exact source/version/GET endpoint/time/budget approval plus per-attempt original Usage; UNKNOWN keeps reservation; no retry with new Key',maintenance='External version, schema, URLs, terms, availability and costs require current evidence',
        recommendation='DEFER until zero-network path accepted; draft six-receipt request envelope is not a grant',evidence='../../../data/diagnostics/task5_2_4_slot4_result.json'),
        dict(path='C_DATASTORE',classification='RETAINED_REAL HTTP response; validated business records UNKNOWN',availability='BLOCKED: D14 HTTP200/7 returned records, schema stopped, projection not saved',current_authorization='BLOCKED: consumed one-shot; no current source/Worker approval',
        integrity='Known wire hash/2527 bytes; complete original body not available in reviewed capture path',fields='Parser requires success/result/resource_id/fields/records and six columns; actual incompatible fields UNKNOWN',
        maturity='Strict parser and safe failure exist; no demonstrated low-cost patch from original body',integration_cost='UNKNOWN until trustworthy retained raw body or separately authorized bounded validation exists',
        real_execution_conditions='NEEDS_AUTHORIZED_REAL_VALIDATION if new response required; do not infer seven qualified enterprises',maintenance='Schema/API contract uncertainty',recommendation='NOT_PRIMARY_PATH; no speculative parser relaxation',evidence='../../../desktop/evidence/d14_trial/result.json')]
    csv_write('LRI-02_SOURCE_SELECTION_MATRIX.csv',sources)
    scope=dict(version='lri02.authorization_preparation.v1',task='LRI-02',document_kind='DRAFT_NOT_A_GRANT',executable=False,status='BLOCKED',
        owner=dict(mode='Single Owner',identity_id=None,policy_id=None,current_identity_evidence='No owner_identity in inspected existing Management databases',manual_native_windows_verification_required=True),
        source_selected=dict(channel='existing_owner_CSV_pending_projection',pending_id=pending['pending_id'],projected_records=3,selection_evidence='evidence/lri_02/owner-selection.json'),
        target_selected=str((ROOT/OWNER_ROOT/'leads.sqlite3').resolve()),production_target_selected=None,selection_scope='PREPARATION_ONLY; no execution, seal, ingestion or production approval',approval_receipt=None,valid_from=None,valid_until=None,
        country='SG',provider='sg_acra',product='corporate_entities',dataset_id=DATASET,
        proposed_primary=dict(channel='existing_owner_CSV_pending_review',classification='USER_PROVIDED_REAL',pending_id=pending['pending_id'],pending_revision=pending['pending_revision'],
            original_file_sha256=pending['file_sha256'],projection_sha256=pending['projection_sha256'],current_processing_sha256=pending['current_processing_sha256'],
            source_version='2026-10-14',original_file_bytes=45802100,retention_until=pending['retention_until'],
            input_columns=['uen','entity_name','entity_type_description','entity_status_description','registration_incorporation_date','primary_ssic_code'],
            business_fact_fields=['company_name'],identity_and_provenance_fields=['uen','entity_type_description','entity_status_description','registration_incorporation_date','primary_ssic_code'],
            processing_purpose='registry_identity; internal lead analysis and human review only',worker_region='sg_west_tile8',
            geographical_limit='SG legal-entity registration; Worker region is an execution configuration, not evidence of factory/site location',
            eligibility=dict(entity_type='Local Company',primary_ssic='23951',status='Live Company/configured live statuses',personal_records=False,addresses=False),
            proposed_exports=['company_name'],export_authorized=False,sharing_authorized=False,sales_or_CRM_conversion_authorized=False,
            maximum_requests=0,maximum_daily_requests=0,maximum_cost_microusd=0,usage='N/A',maximum_selected_records=10,
            current_projected_records=pending['record_count'],validity_rule='Owner must set explicit current dates; end must not exceed original pending retention, active policy, source rights or decision expiry; no extension/reset by this document'),
        target_options=dict(A=dict(recommendation='isolation_validation_only',path=str((ROOT/OWNER_ROOT/'leads.sqlite3').resolve()),management=str((ROOT/OWNER_ROOT/'management.sqlite3').resolve()),worker=str((ROOT/OWNER_ROOT/'worker.sqlite3').resolve()),selected=True,initialized_by_this_task=False),
            B=dict(recommendation='future_formal_takeover_candidate_only',path=str((ROOT/'data/leads.sqlite3').resolve()),nonempty=True,selected=False,production_authorized=False,requires='Owner target decision, independent LRI-04 nonempty-authority design/isolated validation and separate formal-write approval; never clear or rewrite authority_path')),
        proposed_network_alternative=dict(selected=False,network_authorized=False,current_official_terms_verified=False,contract_basis='Existing AcraReception six-response contract, not a current provider guarantee',
            source='ACRA Filtered Download',dataset_id=DATASET,side='primary',ssic='23951',entity_type='Local Company',
            endpoint_sequence=['GET https://data.gov.sg/open-data-licence','GET https://api-production.data.gov.sg/v2/public/api/datasets/'+DATASET+'/metadata',
                'GET https://api-open.data.gov.sg/v1/public/api/datasets/'+DATASET+'/initiate-download (existing JSON body contract)',
                'GET https://api-open.data.gov.sg/v1/public/api/datasets/'+DATASET+'/poll-download (existing JSON body contract)',
                'GET metadata recheck','GET exact poll-issued allowlisted HTTPS file URL'],
            maximum_requests=6,maximum_polls=1,maximum_download_bytes=2097152,maximum_total_response_bytes=3145728,maximum_selected_records=10,
            maximum_real_fees_microusd=0,actual_current_unit_price='UNKNOWN; a draft zero-fee ceiling is not a pricing assertion',
            timeout_seconds=20,minimum_interval_seconds=12.1,maximum_duration_seconds=90,automatic_retry=False,redirect_following=False,
            missing_inputs=['Current official API/method/schema and terms verification','Exact source release','Human approval window and exact scope','Original Worker per-attempt transport admission','No fake or padded receipt to match six-step contract',
                'Legacy six-receipt capture_authority requires a distinct reviewer/approval owner. No admitted Single Owner network replacement exists; do not invent a second real administrator or bypass this contract']),
        failure_rules=['Default deny without current Owner/policy/source decision','Revoked, expired or changed scope/hash/rights/target/lease stops affected writes',
            'No receipt alone is not NOT_COMMITTED','UNKNOWN retains original Usage, reservation and concurrency lock; no refund/release/new Key resend',
            'Committed Target records remain; original receipt recovery only; no second target.persist','Historical one-shot approvals cannot become standing grants'],
        execution_authorization=False,production_authorized=False,follow_up_started=False)
    (DOC/'LRI-02_AUTHORIZATION_SCOPE.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    dump('owner-state.json',dict(identity='BLOCKED',owner_identity_count=sum(r.get('object_counts',{}).get('owner_identity',0) for r in dbs),
        policy_count=sum(r.get('object_counts',{}).get('owner_policy',0) for r in dbs),decision_count=sum(r.get('object_counts',{}).get('owner_decision',0) for r in dbs),
        native_trust='UNKNOWN: host file presence not decryption/SID/EXE proof',current_policy_document_sha256=sha(ROOT/'docs/d22/GOVERNANCE_POLICY.md'),
        data_scope='Inspected existing local databases only; no assumption about other machines or external identities',single_owner_contract='owner_identity/windows-owner-v1 unique natural key; second enrollment rejected in temporary synthetic test'))
    dump('gap-matrix.json',[
        dict(id='LRI-F05',status='BLOCKED',fact='No real Owner registration/current policy/decision in inspected Management DBs',action='Human trusted Windows identity and scope review; no credentials to Codex'),
        dict(id='LRI-F06',status='BLOCKED',fact='Existing three-row CSV selected for preparation only; no current signed source approval or verified current external rights',action='Review exact existing pending and original expiry; current external rights review; locate original CSV if needed'),
        dict(id='LRI-F03',status='BLOCKED',fact='Isolation A selected for preparation only; no sole formal target approved; original main remains nonempty',action='Retain selected original D22 target; LRI-04 design/approval before any execution; formal B is not selected'),
        dict(id='RUNTIME-OBSERVATION',status='BLOCKED',fact='OS TCP-table unavailable; no native process observed; no HTTP/UI query',action='Future human trusted launch verification; no fabricated running/connected state')])
    print(json.dumps(dict(prepared=True,unique_tests=test['unique_count'],target_database_rows=len(target_rows),source_rows=len(sources),status='BLOCKED')))

def reports():
    t=tests();dbs=load(OUT/'database-audit.json')['databases'];pending=load(OUT/'csv-pending-verification.json')
    intro=f'''# LRI-02：新加坡首批来源与唯一目标授权准备验收报告

- 日期：2026-11-18；分支 main；HEAD da99f8f4b417526aad25c5ca9f50497db986fe94。
- 本轮完成离线核查、隔离契约复测和授权准备文件；**总体 BLOCKED，不满足完整 PASS**：负责人已选择原3条CSV投影及D22同目录隔离目标作为准备范围，但真实 Owner 未登记，来源权利尚待本人复核，未形成当前可信批准回执。
- 这份文件及授权 JSON 是准备资料，不是来源许可、Worker 授权、正式目标接管或生产写入批准。

## 1. 范围与实际完成工作

依据原[总审计](LEAD-REAL-INGRESS-AUDIT-01_ACCEPTANCE_REPORT.md)、[路线](LEAD-REAL-INGRESS-AUDIT-01_IMPLEMENTATION_ROADMAP.md)、[LRI-01](LRI-01_ACCEPTANCE_REPORT.md)、AGENTS和原Windows政策。只读核查真实源码、配置、历史回执和数据库，未初始化原 Store、未启动桌面/API/Worker，未做外部查询或下载。

本轮新建准备文档和独立审计/测试脚本，只更新统一catalog/INDEX与覆盖文档登记及派生输出。生产代码、API、Schema、生产依赖、授权配置、历史报告与问题ID不改。保留本轮开始前56个tracked修改及1022个未跟踪文件，暂存为空；完整差异及最终状态见交付清单，不能把旧成果算成本轮新增。

## 2. 唯一 Owner 与可信宿主

对{len(dbs)}个现存候选/历史/工作区/保护副本数据库只读核查：相关Management中未发现owner_identity、owner_policy、owner_decision。D22有3条旧owner_challenge，不是身份登记或批准；历史D14的owner-approval文件也不是当前Single Owner政策。D22的owner-host.json存在，但本轮没有解密DPAPI、读取会话或获取SID凭证，不能将文件存在写成可信宿主已验证。

身份路径为Windows原生Owner面板 → 固定Rust桥 → 签名POST /v1/owner/control → OwnerRuntime。单一自然键windows-owner-v1及当前SID/EXE/政策绑定继续有效；新的合成测试确认第二次enroll不能创建第二个Owner。一个真实负责人自行完成身份及其业务决策，不设计第二管理员审批。

日常DEV_LOCAL仍指向66709c82工作区、端口57438，无Owner宿主；原D22指向d5cf0d0c工作区、端口41388，有宿主文件但未登记Owner。最后启动记录为2026-11-10，不能当作当前运行证据。当前快照未观察到verdantrock原生进程；TCP表查询受环境限制BLOCKED。未请求本机HTTP、未点击原生界面，当前UI实际回读为NOT RUN。详见[Owner准备报告](LRI-02_OWNER_AUTHORIZATION_REPORT.md)。

## 3. ACRA三条路径与推荐

| 路径 | 已核验事实 | 当前条件与建议 |
| --- | --- | --- |
| 人工CSV | 原pending 7a19d2d5…，声明文件45,802,100字节/SHA f9568775…；3条投影、唯一UEN、Local Company、23951、Live Company；原payload和投影摘要一致，当前原解析器/配置权利检查通过 | 保留期截至{pending['retention_until']}，未过期不等于已经获准执行；已知16个CSV候选没有完整原文件匹配。优先提议复核现有待审投影，是否要求重新定位原件由本人确认；不伪装新下载 |
| Filtered Download | 历史6行→2暂存；真实GET JSON initiate/poll/download代码、计量镜像及六回执准入结构存在 | 当前默认网络路径由LRI-01拒绝；当前端点/条款/凭据/Schema未联网确认，没有新授权。只形成6请求/1poll/2MiB文件的待审上限，不执行 |
| Datastore | D14 HTTP200、2527字节、7条返回记录，response_schema_stopped、projection_saved=false、有效企业数UNKNOWN | 未取得完整原响应可复核实际字段差异；当前严格解析器结构可定位，具体兼容修复UNKNOWN。不是本轮主路径，不报告7家合格企业 |

[来源对照矩阵](LRI-02_SOURCE_SELECTION_MATRIX.csv)分开可用性、授权、完整性、成熟度、成本和后续条件。当前官方法律/接口新鲜性为NOT RUN，本轮只继承2026-10-12等历史官方资料及配置URL，未将配置reviewed_at或expires_at=null当作今天外部许可已复审。

CSV明确maximum_requests=0、maximum_daily_requests=0、Usage=N/A，不人为生成网络Usage。原登记只接受固定f956…文件、2026-10-14版本；任意新CSV不是已获准输入，后续换文件须合法接收与受控登记。6列供筛选/身份/来源证据，业务fact只company_name；UEN是注册主体标识，不是工厂/销售证明。未知列47未提升为允许保存或导出字段。

## 4. 唯一目标识别与建议

| 目标 | 实际记录 | 当前判断 |
| --- | --- | --- |
| data/leads.sqlite3 | 5 companies、5 locations、5 source records，7 ACRA候选/观察；无business_ingress_meta | 历史真实主库，非空、受保护；仅作为未来正式接管候选B。不能清空，不能用原空库初始化直接接管，当前生产授权UNKNOWN/无证明 |
| D8 250104c4…/leads.sqlite3 | 2候选/2观察、1本地receipt/2links，真实保留数据 | 既有隔离业务历史；receipt production_authorized=false、new_collection=false；不重用旧批准或换authority_path |
| DEV_LOCAL 66709c82…/leads.sqlite3 | 业务0；原Worker13 Run、1 reserved fixture Usage | 日常合成开发，只读保留原预留；不是本次真实目标 |
| 原D22 d5cf0d0c…/leads.sqlite3 | 业务0，无ingress初始化；Management保留真实CSV pending；原Worker9计划/14 Run、Usage0 | **负责人已选择A作为后续零网络隔离准备范围**，与原OwnerCSV代码固定同目录一致；未批准执行或生产写入 |

[目标数据库矩阵](LRI-02_TARGET_DATABASE_MATRIX.csv)逐库登记绝对路径、已有ID/绑定、计数、SHA、receipt、Worker及Windows证据范围。非Worker库没有authority_path时如实记N/A，不拿文件哈希伪装数据库原生ID；副本中的旧路径原样保留，未激活任何副本。298库元数据检查不表示298个可选正式目标。

**本轮没有选定或接管唯一正式库。** 负责人在本轮聊天明确选择原3条人工CSV投影及D22同目录隔离目标，见[选择记录](evidence/lri_02/owner-selection.json)。JSON的source_selected和target_selected据此登记，但Owner/policy/approval及有效起止仍为空，production_target_selected为空、executable=false；聊天范围选择不替代可信Windows身份或签名业务授权。A只准备后续隔离验证；B保持未选定，须在后续独立审阅非空历史接管与正式写入批准。

## 5. 授权范围准备与执行拒绝

[授权范围JSON](LRI-02_AUTHORIZATION_SCOPE.json)覆盖Single Owner、SG/ACRA具体产品数据集、6个输入字段、company_name事实/导出建议、registry_identity用途、原保留期、原文件/投影/处理摘要、原Management/Worker/候选目标、零网络预算，以及网络备选的准确六步GET序列与限额。有效期必须由本人指定，并同时受原pending、来源权利、政策和决策最早到期日限制，不能重置旧保留期。

原OwnerBusiness将目标绑定在同一root/leads.sqlite3，Worker绑定authority_id/authority_path及scope hash；OwnerCsvProvider检查当前决策/政策/来源/配置和最终准入锁，撤销或漂移不能沿用旧批准。真实Standing管理仍是独立准入范围：现D26.2清单限定synthetic fixture，不能从JSON草案变成真实ACRA长期授权。

六回执网络接收的旧capture_authority仍要求reviewed_by与批准owner不同；本轮没有将这个旧双人规则伪装成Single Owner已支持，也不要求公司凭空增加管理员。当前版本化Single Owner适配明确是Owner CSV协议，不能直接套到Filtered网络回执。网络备选继续BLOCKED，未来如需采用必须单独证明受控单Owner接线或审阅精确契约差异，不能删除旧校验。原测试中的多actor只属于隔离旧协议回归，不是本人的操作流程要求。

UNKNOWN继续保留原Usage、预留和并发锁；未查到receipt不是确认未发送。已提交事实不得删除；原Key恢复不再次persist，不换Run或Operation重发。CSV本身没有网络Usage，不将N/A当作缺账。

## 6. 实际测试、首次失败与限制

本轮重新执行 **{t['unique_count']}项唯一隔离契约，{t['counts']}**：单Owner、未签名/未认证、SID/EXE证明、一次性挑战与过期、政策/决策撤销和修订、来源/国家/用途/字段/预算约束、原CSV Worker零请求、历史授权种类拒绝、目标事务回滚和保护。真实身份/真实许可/当前网络/正式入库和Windows点击NOT RUN。历史LRI-01的365项不重复计入本轮。

输入分类分别为29项FIXTURE / SYNTHETIC、2项RETAINED_REAL离线重放（D8测试读取原主库保留记录，写入独立临时目标）；没有LIVE_REAL_FETCH。对现有CSV投影的只读校验另属USER_PROVIDED_REAL，不冒充新获取或生产入库，也不额外计入31个pytest节点。

授权测试首轮在Windows受限回环处停滞，保留部分日志，无完整XML、不推断通过；同一断言在本机回环权限下复测，运行器继续拦截外部DNS/连接和Requests发送。OS TCP表观察首次RuntimeError记录为FAIL，后续只读观察仍BLOCKED，未改系统权限或用HTTP探测代替。原始[首次记录](evidence/lri_02/first-attempts.json)、[测试结果](evidence/lri_02/test-results.json)、[命令](evidence/lri_02/command-results.json)均保留。

文档登记辅助脚本首轮因多余右括号SyntaxError未执行写入，按systematic-debugging定位后仅修正该语法，register-02复测通过。该辅助失败不抹除，也不计入31个业务契约节点；生产代码未因此修改。

{len(dbs)}库使用mode=ro&immutable=1/query_only检查；全部无非空WAL，quick_check=ok、foreign_key_check无违反，读前后摘要一致。没有复制、迁移、初始化原库。临时fixture库和离线重放目标与正式库分离。保护499/39/31、历史副本及R/OSS/LRI交付按原基线和本轮4062文件基线核对，最终结果见final-integrity.json。

## 7. 验收标准逐项核对

| 标准 | 状态 | 依据 |
| --- | --- | --- |
| 唯一Owner契约与未授权默认拒绝 | PASS（隔离技术） | 本轮XML；不代表真实登记 |
| 当前真实Owner身份/政策/批准 | BLOCKED | 数据库没有当前真实记录，宿主可信性未人工验证 |
| 首批来源及合法范围已由本人明确 | PASS（准备范围选择）/BLOCKED（合法执行） | 已选原3条CSV投影与隔离目标；外部权利和可信签名尚未核验 |
| 国家/字段/用途/时间/预算范围准备 | PASS（草案完整）/BLOCKED（实际授权） | JSON明确提议与null待定字段，未启用 |
| 唯一目标 | PASS（隔离A准备范围）/BLOCKED（正式目标） | 负责人选择原D22隔离目标；没有正式库接管或写入批准 |
| Worker/账本/围栏与历史完整性 | 以final-integrity核验为准 | 不允许任何生产源码或数据库变化 |
| 报告/索引/链接/覆盖 | 以validation及原门禁日志为准 | 不提升业务feature状态 |

关联既有功能：SOURCE-ACRA、ACRA-FILTERED、SOURCE-ACRA-CSV、SOURCE-ACRA-RECEPTION、GOVERNANCE-SINGLE-OWNER、WORKER-RUNTIME、WORKER-AUTHORITY、WORKER-BUDGET、WORKER-RETAINED-INGRESS。文档登记不新增业务能力，不改历史问题ID、状态或验收。

## 8. 开源复用与后续边界

后续任务遵循现有[内部复用规范](../oss/OSS_OPEN_SOURCE_REUSE_POLICY.md)。技术堵塞先查成熟实现，优先现有Arrow、标准CSV/JSON、OSM/PBF、RapidFuzz与原Worker；采用前登记官方仓库、固定版本/Commit、原SHA、所复用函数、许可/版权/NOTICE、修改和维护成本、Windows/Python兼容与实际对照测试。内部使用不免除适用GPL/AGPL等义务，代码许可不替代数据使用权。本轮没有新增依赖或迁移Provider，也不让商业分发全量字体审计挡住有价值的内部代码复用。

LRI-03需本人确认来源/原件证明、有效权利和选择，合法包/当前pending身份映射及当前hash再验；LRI-04需同一Owner/源/原Worker与选择目标的准入，保留原ID并验证原receipt事务/恢复，正式非空目标另行批准；之后才是同目标Windows回读/复核和真实自动时隙。未授权部分不能靠开源Reader替换补齐。

## 9. 需负责人集中决定的事项

1. 来源/隔离目标准备范围已选择，不重复要求批准。仍需本人完成来源真实性和当前使用权复核；原完整CSV未定位，必要时找回45,802,100字节/SHA f956…原件。原保留期到期不自动续期。
2. 隔离A已选，正式B未选；若今后要求历史主库正式接管，再审阅非空库方案及写入范围。
3. 本人经原可信Windows入口完成身份和具体政策/范围决策，并指定有效时间、保存和导出范围；不提供密码/PIN/Token给Codex。
4. 只有放弃/补充零网络路径时，再审阅备选Filtered的准确请求/数据/许可/时间/费用范围。本任务不请求或默认获得该授权。

完整手动流程见Owner报告。**本轮到此停止，LRI-03未启动。**

## 附件

- [Owner身份与集中操作准备](LRI-02_OWNER_AUTHORIZATION_REPORT.md)
- [来源矩阵](LRI-02_SOURCE_SELECTION_MATRIX.csv) / [目标矩阵](LRI-02_TARGET_DATABASE_MATRIX.csv) / [范围草案](LRI-02_AUTHORIZATION_SCOPE.json)
- [数据库原始核查](evidence/lri_02/database-audit.json) / [当前CSV投影验证](evidence/lri_02/csv-pending-verification.json)
- [源码/历史证据位置及SHA](evidence/lri_02/code-and-history-index.json) / [未闭合项](evidence/lri_02/gap-matrix.json)
- [最终完整性与Git](evidence/lri_02/final-integrity.json) / [交付清单](evidence/lri_02/delivery-manifest.json) / [交付自检](evidence/lri_02/validation.json)
'''
    (DOC/'LRI-02_ACCEPTANCE_REPORT.md').write_text(intro,encoding='utf-8')
    owner='''# LRI-02：唯一 Owner 身份、授权和集中操作准备

本文只整理原有机制与本人后续流程，不是身份认证、授权批准或Worker业务操作回执。真实Owner状态BLOCKED；不设计第二名真实管理员。

## 实际核查结果

原Owner宿主工作区为`data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1`，management.sqlite3的bound_path和worker.sqlite3的authority_id/authority_path均保留。Owner身份、政策、决策记录为0，旧owner_challenge为3；owner-host.json存在，owner-bound及owner-session.dpapi不存在。未解密宿主或会话文件，也没有读取desktop-connection/token、系统密码、PIN或私人Token。这里只对本机已核查库作结论，不猜测仓库外身份。

DEV_LOCAL是另一个66709c82工作区（57438），并不装配Owner；D22配置41388。原生进程未观察到，TCP表读取BLOCKED；没有通过启动器、API或UI制造“当前在线”结果。原EXE文件存在且已登记SHA：当前debug为893de9c3…，D22历史artifact为5691f50c…；文件存在或版本名不能代替DPAPI/SID/EXE绑定证明，不能随意换用某个EXE。

实际入口：`desktop/scripts/d22-launch-from-explorer.cmd` → `scripts/d22_windows.py` → 原受控工作区和EXE；`scripts/d22_environment.py::compose_owner`仅在宿主装配后创建原OwnerRuntime。原`OwnerGovernancePanel`使用固定Rust签名桥和`POST /v1/owner/control`。原`load_host_binding`校验DPAPI当前Windows用户、工作区及SID；native证明和敏感操作由负责人本人Windows认证完成。

原OwnerRuntime只允许唯一`windows-owner-v1`，SID/EXE证明、HMAC原始body、单次90秒challenge、payload摘要、有效Owner会话和当前政策共同校验。会话1小时、敏感操作新鲜性5分钟；可在同一有效窗口集中处理，但每项原业务决定仍指向自己的对象/Operation，不能把一次身份认证当所有来源/目标永久批准。登记已存在时只能reauth，不再enroll第二Owner。

当前政策同时绑定`docs/d22/GOVERNANCE_POLICY.md`摘要及`d22_environment.code_sha()`源码摘要，政策修订、过期、撤销或当前employee变更会拒绝。`OwnerBusiness._subject`绑定原pending/file/projection/config/rights/processing SHA；`OwnerCsvReception._validate`再次查决策、政策、来源和保留期；最终Management准入锁串行化撤权与Target提交。真实常设授权不能由当前仅支持synthetic fixture的Standing界面声明或旧一次性文件自动获得。

## 给负责人一次集中审阅的材料

负责人已明确选择A作为准备范围：原D22保留的3条人工CSV投影→同目录隔离leads，见[原始选择](evidence/lri_02/owner-selection.json)。这不是Windows可信身份、来源权利审查或执行批准。详见[来源比较](LRI-02_SOURCE_SELECTION_MATRIX.csv)、[目标比较](LRI-02_TARGET_DATABASE_MATRIX.csv)和[范围草案](LRI-02_AUTHORIZATION_SCOPE.json)。B是未来非空历史主库接管候选，保持未选定。

来源pending为7a19d2d5-013a-4d61-9885-bc42ddd7bda4；原接收Operation d409faa9-0d23-46de-9312-e95e7b2e7446仅供查询原接收回执，不能拿来签发新执行。完整文件SHA f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547；原投影3条，保留至2026-11-25T04:04:38.076735+00:00。建议SG、ACRA C、23951、Local Company/Live、registry_identity、业务事实company_name及许可身份元数据、零HTTP/零网络Usage、独立人工复核；企业登记不证明工厂、销售资格或西区地理位置。

本人尚需复核原CSV真实性及当前许可依据，并明确是否需先找回原完整文件、保存期限、company_name导出范围和有效时间。来源/隔离目标不重复询问；范围JSON中其余null、false和BLOCKED字段不会由本任务补成批准。

## 后续本人操作顺序（本轮不执行）

1. 先确认已审阅源码、当前EXE、正常Windows完整性和原DPAPI宿主绑定可通过。通过普通Explorer可信入口启动；若RID不足、EXE/SID/绑定不符或健康未就绪，停止该流程并保留诊断，不重写owner-host、不运行fix_rebind、不新建身份或清空库。
2. 在原Owner管理页面由本人操作登记（不存在时）或续验（已存在时），密码/PIN只输入Windows原生凭据窗口。Codex不接触凭据，不代填proof，不取出DPAPI密钥。记录状态/公开回执而不保存Bearer或私密会话。
3. 本人阅读原治理政策并对当前政策摘要、代码摘要和明确期限作决定。授权国家仍仅SG；不要借activate_policy扩大外部来源或正式写入范围。
4. 在后续获得该中型任务授权后，按原对象先形成当前CSV subject，再由本人核对source_review、seal及执行的精确范围。身份认证窗口可复用，来源、封存和Worker决定仍是原有独立动作；不要求另一名管理员。
5. `execute_seal`会写原Management，`execute_worker`会初始化隔离Ingress、发布计划并排队，不能把它们当“只看状态”。它们不在本轮授权准备的已完成事项内；待LRI-03/LRI-04具体批准后再执行，正式库生产写入仍另行批准。
6. 查询沿用原Operation和原回执；遇UNKNOWN保留原Key、预留和锁，不重新点击创建替代任务。新来源、字段、用途、费用、目标或处理代码发生变化时重新审阅对应对象，历史一次性批准不变成长效许可。

## 后续技术任务必须继承的开源复用要求

遵循[现有OSS内部复用规范](../oss/OSS_OPEN_SOURCE_REUSE_POLICY.md)：先评估成熟解析器/下载器/字段映射/地理计算，优先现有Arrow、标准CSV/JSON、OSM/PBF、RapidFuzz和原Worker，不另造数据库、账本或调度器。实际采用时记录官方仓库、固定版本/Commit、原文件SHA、复用函数、许可/版权/NOTICE、修改范围、Windows/Python兼容、维护成本及实际对照测试。许可证条件与技术可行性分别判断，GPL/AGPL等按实际使用模式履约；内部使用不授权任何外部数据或跳过严重漏洞。未选择字体的商业分发审计不作为通用内部原型前置。

本轮没有引入依赖、修改Provider或启用任何来源。LRI-03开始前须审阅本次BLOCKED项；不自动开始。

原始依据：[Owner状态](evidence/lri_02/owner-state.json)、[工作区配置白名单](evidence/lri_02/workspace-audit.json)、[运行观察](evidence/lri_02/runtime-snapshot.json)、[源码和历史索引](evidence/lri_02/code-and-history-index.json)、[本轮测试](evidence/lri_02/test-results.json)。
'''
    (DOC/'LRI-02_OWNER_AUTHORIZATION_REPORT.md').write_text(owner,encoding='utf-8')
    print(json.dumps(dict(reports=2,status='BLOCKED',unique_tests=t['unique_count'])))

if __name__=='__main__':{'prepare':prepare,'reports':reports}[sys.argv[1]]()
