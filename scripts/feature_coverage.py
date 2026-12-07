"""Read-only feature inventory, reviewed mapping gate, deterministic report renderer.

Run from repository root. This never starts an API/Worker, opens SQLite, signs grants,
or updates the reviewed catalog. --render only writes derived audit documents.
"""
from __future__ import annotations
import argparse
import ast
import csv
import hashlib
import io
import json
import os
from collections import Counter
from datetime import date
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/coverage'
GENERATED_MD=ROOT/'docs/acceptance/platform/generated'
TEMPLATE=Path(r'D:\Thoma\Workbuddy files\绿磐科技软件外壳\wecom-style-template')

def digest(value):
    if not isinstance(value,bytes): value=json.dumps(value,sort_keys=True,ensure_ascii=False).encode()
    return hashlib.sha256(value).hexdigest()

def load(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def report_path(name):
    if name == 'FEATURE_REGISTER.md':
        return OUT/name
    return (GENERATED_MD if name.endswith('.md') else OUT)/name

def pointer(value,path):
    for key in path.strip('/').split('/'):
        value=value[int(key)] if isinstance(value,list) else value[key.replace('~1','/').replace('~0','~')]
    return value

def source_extras(root):
    """Include owned launch/test entry points as well as native policy surfaces."""
    extras=[*(root/'desktop/src-tauri/src').rglob('*.rs'),
            *(root/'desktop/src-tauri/capabilities').glob('*.json'),
            *(root/'desktop/src-tauri/permissions').rglob('*.toml'),
            root/'desktop/src-tauri/tauri.conf.json',root/'desktop/src-tauri/build.rs',
            *(root/'scripts').glob('*.py'),*(root/'scripts').glob('*.ps1'),
            *(root/'scripts').glob('*.mjs'),*(root/'scripts').glob('*.cmd'),
            *(root/'desktop/scripts').glob('*.py'),*(root/'desktop/scripts').glob('*.ps1'),
            *(root/'desktop/scripts').glob('*.mjs'),*(root/'desktop/scripts').glob('*.cmd'),
            *(root/'desktop/tests').glob('*.test.mjs'),
            *(root/'tests').glob('test_d*.py'),root/'tests/test_feature_coverage.py',root/'tests/test_m2_worker.py',
            *(root/'worker_migrations').rglob('*.py'),
            root/'pyproject.toml',root/'desktop/package.json',root/'desktop/package-lock.json',root/'desktop/src-tauri/Cargo.toml',root/'desktop/src-tauri/Cargo.lock']
    for directory in ('config','configs'):
        extras.extend(p for p in (root/directory).rglob('*') if p.is_file() and p.suffix in {'.yaml','.yml','.json','.toml'} and 'catalog_backups' not in p.parts)
    extras.extend(p for p in (root/'src/verdantrock_leads/lead_collection/offline_fixtures').glob('*')
        if p.is_file() and p.suffix in {'.json','.csv','.parquet'})
    return extras

def inventory(template=TEMPLATE):
    node=subprocess.run(['node',str(ROOT/'scripts/coverage_inventory.mjs'),str(template)],cwd=ROOT,check=True,capture_output=True,encoding='utf-8')
    ui=json.loads(node.stdout)
    sys.path.insert(0,str(ROOT/'src'))
    from verdantrock_leads.api.app import create_app
    # Default production-locked application factory only builds routes. No DB connection,
    # credentials, lifespan, HTTP request, development login or provider execution.
    schema=create_app().openapi()
    apis={}
    for path,methods in schema['paths'].items():
        for method,operation in methods.items():
            if method.lower() in {'get','post','put','delete','patch','options','head'}:
                apis[f'{method.upper()} {path}']=digest({'operation':operation,'schemas':schema.get('components',{}).get('schemas',{})})
    sources={}; symbols={}; cli=[]
    for file in sorted((ROOT/'src').rglob('*.py')):
        rel=file.relative_to(ROOT).as_posix();text=file.read_text(encoding='utf-8-sig');sources[rel]=digest(file.read_bytes())
        tree=ast.parse(text); symbols[rel]=[{'name':n.name,'line':n.lineno,'kind':type(n).__name__} for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and not n.name.startswith('_')]
        parents={child:parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
        for n in ast.walk(tree):
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='add_parser' and n.args:
                commands=[]
                if isinstance(n.args[0],ast.Constant):commands=[n.args[0].value]
                elif isinstance(n.args[0],ast.Name):
                    parent=parents.get(n)
                    while parent:
                        if isinstance(parent,ast.For):
                            targets=[parent.target.id] if isinstance(parent.target,ast.Name) else [t.id for t in parent.target.elts if isinstance(t,ast.Name)] if isinstance(parent.target,(ast.Tuple,ast.List)) else []
                            if n.args[0].id in targets:
                                try:
                                    values=ast.literal_eval(parent.iter)
                                    commands=[v if len(targets)==1 else v[targets.index(n.args[0].id)] for v in values]
                                except (ValueError,TypeError):pass
                                break
                        parent=parents.get(parent)
                for command in commands or ['<dynamic:'+ast.unparse(n.args[0])+'>']:
                    item={'file':rel,'line':n.lineno,'parser':ast.unparse(n.func.value),'command':command}
                    item['id']=f'{rel}:{n.lineno}:{command}';item['signature']=digest(item);cli.append(item)
    for scope,items in ui['sources'].items():
        for rel,sig in items.items():sources[f'{scope}/{rel}']=sig
    for scope,base in [('desktop',ROOT/'desktop'),('template',template)]:
        for file in (base/'src').rglob('*'):
            if file.is_file() and file.suffix not in {'.ts','.tsx'}:sources[f'{scope}/{file.relative_to(base).as_posix()}']=digest(file.read_bytes())
    # Rust bridge, capabilities, launcher, contract files and source adapters are
    # change surfaces too, even when no new route or JSX button was introduced.
    for file in source_extras(ROOT):
        if 'target' not in file.parts:sources[file.relative_to(ROOT).as_posix()]=digest(file.read_bytes())
    requirements={}
    docs=sorted(set([*ROOT.glob('*.md'),*(ROOT/'docs').rglob('*.md'),*(ROOT/'desktop').glob('*.md')]))
    for file in docs:
        rel=file.relative_to(ROOT).as_posix()
        if rel.startswith(('docs/coverage/','docs/acceptance/platform/generated/')) or rel=='AGENTS.md':continue
        requirements[rel]=digest(file.read_bytes())
    manifest=load(ROOT/'desktop/evidence/baseline/manifest.json')
    routes={};nav={}
    prefixes={'LeadsLayout.tsx':'/leads/','CustomersLayout.tsx':'/customers/','MaterialLayout.tsx':'/material/','SettingsLayout.tsx':'/settings/'}
    for scope in ('desktop','template'):
        nav[scope]=[];routes[scope]=[]
        for c in ui['controls']:
            if c['scope']!=scope or c['tag']!='menu-item' or 'path' not in c['attributes']:continue
            path=c['attributes']['path'].strip('"\'')
            if c['file']=='src/config/nav.ts':
                nav[scope].append(path)
                if path=='/workbench':routes[scope].append(path)
            elif Path(c['file']).name in prefixes:routes[scope].append(prefixes[Path(c['file']).name]+path)
        nav[scope]=sorted(set(nav[scope]));routes[scope]=sorted(set(routes[scope]))
    return {'controls':ui['controls'],'apis':apis,'sources':sources,'requirements':requirements,'symbols':symbols,'cli':cli,'routes':routes,'navigation':nav,'baseline_manifest':manifest}

REQUIRED={'id','module','name','description','requirements','backend','apis','backend_status','page','entry','ui_status','wiring','permission','production','e2e','evidence','issue','priority','task'}
STATES={
 'backend_status':{'implemented','partial','in_progress','missing','not_applicable'},
 'ui_status':{'wired','partial','mock','local_only','missing','blocked','legacy'},
 'wiring':{'wired','partial','not_wired','not_applicable','blocked'},
 'e2e':{'historical_native','partial_historical_native','local_only','backend_tests_only','not_verified'},
 'production':{'not_authorized','not_applicable','blocked'},
}

def validate(catalog,live,exists=None,read_json=None):
    exists=exists or (lambda p:(ROOT/p).is_file());read_json=read_json or (lambda p:load(ROOT/p))
    errors=[];features={f['id']:f for f in catalog['features']}
    if len(features)!=len(catalog['features']):errors.append('duplicate feature id')
    for f in catalog['features']:
        fid=f['id']
        if REQUIRED-set(f):errors.append(f'{fid}: missing columns {sorted(REQUIRED-set(f))}');continue
        for key,allowed in STATES.items():
            if f[key] not in allowed:errors.append(f'{fid}: invalid {key} {f[key]}')
        if f['production']=='authorized':errors.append(f'{fid}: production authorization cannot be inferred by this audit')
        if f['wiring']=='wired':
            if f['ui_status'] in {'mock','missing','legacy'}:errors.append(f'{fid}: mock/missing UI cannot be wired')
            if f['ui_status']!='wired' or f['backend_status'] not in {'implemented','partial'}:errors.append(f'{fid}: wired contradicts backend/UI implementation state')
            if not f['apis'] or not f['backend']:errors.append(f'{fid}: wired requires explicit API and server source')
        if f['e2e'] in {'historical_native','partial_historical_native'}:
            if f['ui_status'] not in {'wired','partial'} or f['wiring'] not in {'wired','partial'} or f['backend_status'] not in {'implemented','partial'}:errors.append(f'{fid}: native evidence contradicts mock/blocked/unwired state')
        if not f['requirements']:errors.append(f'{fid}: requirement trace required')
        for source in f['requirements']:
            if source.startswith('user:'):
                if source not in catalog.get('user_requirements',{}):errors.append(f'{fid}: unregistered user requirement {source}')
            elif source not in catalog['requirements'] or not exists(source):errors.append(f'{fid}: absent requirement source {source}')
        for path in f['backend']:
            if not exists(path):errors.append(f'{fid}: absent backend source {path}')
        for op in f['apis']:
            if op not in live['apis']:errors.append(f'{fid}: absent API {op}')
        if f['e2e'] in {'historical_native','partial_historical_native'} and not f['evidence']:errors.append(f'{fid}: native claim needs asserted evidence')
        for evidence in f['evidence']:
            try:
                if not exists(evidence['path']):raise ValueError('file missing')
                if 'pointer' in evidence and pointer(read_json(evidence['path']),evidence['pointer'])!=evidence['value']:raise ValueError('assertion differs')
                if f['e2e'] in {'historical_native','partial_historical_native'} and 'pointer' not in evidence:raise ValueError('native claim needs JSON assertion')
            except (KeyError,ValueError,TypeError,IndexError,OSError,json.JSONDecodeError) as e:errors.append(f'{fid}: invalid evidence {evidence}: {e}')
    if 'product_register' in catalog:
        errors.extend(validate_register(catalog))
    controls={c['id']:c['signature'] for c in live['controls']}
    surfaces=[('controls',controls),('apis',live['apis']),('sources',live['sources']),('requirements',live['requirements'])]
    if 'cli' in live:surfaces.append(('cli',{item['id']:item['signature'] for item in live['cli']}))
    for surface,actual in surfaces:
        expected=catalog[surface]
        for key in sorted(set(actual)|set(expected)):
            if key not in actual or key not in expected:errors.append(f'{surface}: unreviewed added/removed {key}');continue
            item=expected[key]
            if item['signature']!=actual[key]:errors.append(f'{surface}: changed, review required {key}')
            ids=[item['feature']] if surface=='controls' else item['features']
            if not ids or any(fid not in features for fid in ids):errors.append(f'{surface}: invalid feature reference {key}')
            if surface=='controls':
                if item['status'] not in {'wired','local_only','mock','blocked','legacy','template_reference','partial'}:errors.append(f'control: invalid status {key}')
                if item['status']=='wired' and features.get(item['feature'],{}).get('wiring')!='wired':errors.append(f'control: wired claim contradicts feature {key}')
    if 'routes' in live:
        extensions=catalog.get('approved_desktop_route_extensions',{})
        desktop=set(live['routes']['desktop']);template=set(live['routes']['template'])
        if (desktop != template | set(extensions) or template & set(extensions)
            or any(requirement not in catalog['requirements'] or not exists(requirement)
                   for requirement in extensions.values())):
            errors.append('routes: desktop/template parity changed; explicit approved baseline review required')
        if live['navigation']['desktop']!=live['navigation']['template']:errors.append('navigation: approved five main entries changed')
    return errors

def csv_cell(value):
    text='; '.join(map(str,value)) if isinstance(value,list) else str(value)
    return "'"+text if text.lstrip().startswith(('=','+','-','@')) else text

def csv_text(headers,rows):
    stream=io.StringIO(newline='');writer=csv.writer(stream);writer.writerow(headers)
    writer.writerows([[csv_cell(v) for v in row] for row in rows]);return '\ufeff'+stream.getvalue()

def table(headers,rows):
    clean=lambda v:str(v).replace('|','\\|').replace('\n','<br>')
    return '| '+' | '.join(headers)+' |\n| '+' | '.join(['---']*len(headers))+' |\n'+''.join('| '+' | '.join(clean(v) for v in row)+' |\n' for row in rows)

PRODUCT_GROUPS = {
    '工作台': ('工作台',),
    '全球线索采集': ('线索查询','人工复核','地图','数据源','采集规划','线索质量','信息补全',
                  '线索采集','采集任务','采集执行','真实来源接入','真实来源接收','真实来源获取','lead-collection'),
    '客户管理': ('客户管理',),
    '材料研发': ('材料研发',),
    '系统设置': ('配置管理','系统设置','通知审计'),
    '桌面客户端': ('本地外壳','隔离开发工作区'),
    '后端与公共基础能力': ('Worker','任务与审批','主数据','外部集成','后续模块'),
    '数据治理与系统安全': ('数据管理','身份与权限','合规导出','授权与发布','治理与权限','覆盖治理'),
}
PRODUCT_MODULES = {module:group for group, modules in PRODUCT_GROUPS.items() for module in modules}
PRODUCT_STATES = {
    'COMPLETED':'已完成','IMPLEMENTED':'已实现待验收','PARTIAL':'部分实现',
    'BLOCKED':'阻塞','PLANNED':'已规划未实现','UNKNOWN':'待核实',
}
ENABLEMENT = {'enabled':'当前启用','disabled':'当前停用','conditional':'依权限或条件启用','unknown':'UNKNOWN'}


def full_implementation(feature):
    backend, ui, wiring = (feature[key] for key in ('backend_status','ui_status','wiring'))
    return (backend == 'implemented' and wiring in {'wired','not_applicable'} or
            backend == 'not_applicable' and ui == 'local_only' and wiring == 'not_applicable')


def product_state(feature):
    meta = feature.get('product', {})
    if meta.get('blocker') or feature['wiring']=='blocked' or feature['ui_status']=='blocked':
        return 'BLOCKED'
    if meta.get('verification_gap'):
        return 'UNKNOWN'
    if meta.get('remaining_scope'):
        return 'PARTIAL'
    if full_implementation(feature):
        return 'COMPLETED' if meta.get('acceptance') else 'IMPLEMENTED'
    if (feature['backend_status'] in {'implemented','partial','in_progress'}
            or feature['ui_status'] in {'partial','wired','local_only'}):
        return 'PARTIAL'
    if feature['backend_status']=='missing' and feature['ui_status'] in {'missing','mock'}:
        return 'PLANNED'
    return 'UNKNOWN'


def validate_register(catalog):
    errors = []
    register = catalog['product_register']
    if not isinstance(register,dict) or register.get('schema_version')!=1:
        return ['product register: schema version 1 required']
    try:
        reviewed_on = date.fromisoformat(register['reviewed_on'])
    except (KeyError,TypeError,ValueError):
        return ['product register: invalid inventory review date']
    if 'singapore_acceptance_report' in register:
        report = register['singapore_acceptance_report']
        if (not isinstance(report,str) or not report.startswith('docs/acceptance/')
                or report not in catalog.get('requirements',{})):
            errors.append('product register: current Singapore report must be a mapped acceptance document')
    for feature in catalog['features']:
        fid = feature['id']
        if feature.get('module') not in PRODUCT_MODULES:
            errors.append(f'{fid}: product module has no primary group')
        meta = feature.get('product',{})
        allowed = {'updated','platforms','countries','enablement','deployment','blocker','verification_gap',
                   'acceptance','reference_reason','remaining_scope','dev_local','current_status'}
        if not isinstance(meta,dict) or set(meta)-allowed:
            errors.append(f'{fid}: unrecognized product metadata')
            continue
        enablement = meta.get('enablement','unknown')
        if not isinstance(enablement,str) or enablement not in ENABLEMENT:
            errors.append(f'{fid}: invalid product enablement')
        try:
            if date.fromisoformat(meta.get('updated',register['reviewed_on']))>reviewed_on:
                raise ValueError
        except (TypeError,ValueError):
            errors.append(f'{fid}: invalid product update date')
        for name in ('platforms','countries'):
            items=meta.get(name,[])
            if not isinstance(items,list) or any(not isinstance(item,str) or not item.strip() for item in items):
                errors.append(f'{fid}: invalid product {name}')
        if 'dev_local' in meta and (meta['dev_local'] not in ('normal','isolated','out_of_scope')
                                   or meta.get('reference_reason')):
            errors.append(f'{fid}: invalid Windows DEV_LOCAL applicability')
        for name in ('deployment','blocker','verification_gap','reference_reason','remaining_scope','current_status'):
            if name in meta and (not isinstance(meta[name],str) or not meta[name].strip()):
                errors.append(f'{fid}: product {name} requires a nonempty reason')
        if 'acceptance' in meta:
            acceptance=meta['acceptance']
            if (not isinstance(acceptance,dict) or set(acceptance)!={'scope','path','pointer','report'}
                    or any(not isinstance(value,str) or not value.strip() for value in acceptance.values())
                    or not acceptance['report'].startswith('docs/acceptance/')
                    or acceptance['report'] not in feature.get('requirements',())
                    or not any((e.get('path'),e.get('pointer'))==(acceptance['path'],acceptance['pointer'])
                               for e in feature.get('evidence',()))
                    or feature.get('e2e')!='historical_native'
                    or REQUIRED-set(feature) or product_state(feature)!='COMPLETED' or meta.get('reference_reason')):
                errors.append(f'{fid}: completed scope needs a matching native assertion and acceptance report')
    return errors


def register_link(path, label=None):
    relative = os.path.relpath(ROOT/path,OUT).replace('\\','/')
    return f'[{label or Path(path).name}](<{quote(relative, safe="/")}>)'


def render_register(catalog):
    features = catalog['features']
    included = [f for f in features if not f.get('product',{}).get('reference_reason')]
    states = {f['id']:product_state(f) for f in included}
    items = {group:[f for f in included if PRODUCT_MODULES[f['module']]==group] for group in PRODUCT_GROUPS}
    totals = Counter(states.values())
    completed = totals['COMPLETED']
    rate = f'{completed/len(included):.1%}' if included else '—'
    register = catalog['product_register']
    reviewed = register['reviewed_on']
    normal = [f for f in included if f.get('product',{}).get('dev_local')=='normal']
    normal_completed = sum(states[f['id']]=='COMPLETED' for f in normal)
    normal_rate = f'{normal_completed/len(normal):.1%}' if normal else '—'
    unreviewed = sum('dev_local' not in f.get('product',{}) for f in included)
    content = [f'# 绿磐科技软件功能总台账\n\n盘点日期 {reviewed}（北京时间）。由 [唯一登记源 features.json](features.json) 生成。\n\n',
        f'计划功能 **{len(included)} 项**，已完成 **{completed} 项**，待完成 **{len(included)-completed} 项**，整体完成率 **{rate}**。\n\n',
        '分母按现有稳定功能 ID 去重。一级、二级分类仅用于归组。归档参考项保留在文末并排除在分母外。'
        '完成率只计算在登记的适用场景内取得明确验收的功能。跨平台发行、真实来源范围和数据覆盖率分别记录。\n\n',
        f'Windows DEV_LOCAL 正常模式已核对适用范围 **{normal_completed}/{len(normal)} 项完成（{normal_rate}）**。'
        f'另有 {unreviewed} 项待逐项核定该模式的适用范围。隔离运行、生产及跨平台发行独立验收。'
        f'新加坡真实业务结项参见 {register_link(register.get("singapore_acceptance_report","docs/acceptance/oss/OSS-01.5.5-LIVE_ACCEPTANCE_REPORT.md"),"正式验收报告")}。\n\n',
        table(['状态','数量'],[[f'`{key}` {label}',totals[key]] for key,label in PRODUCT_STATES.items()]),
        '\n## 一级模块进度\n\n']
    progress = []
    for group, rows in items.items():
        counts = Counter(states[f['id']] for f in rows)
        completion = f'{counts["COMPLETED"]/len(rows):.1%}' if rows else '—'
        progress.append([group,len(rows),*(counts[key] for key in PRODUCT_STATES),completion])
    content.append(table(['模块','计划',*PRODUCT_STATES.values(),'完成率'],progress))
    content.append('\n## 已验收功能\n\n')
    approved = [f for f in included if states[f['id']]=='COMPLETED']
    content.append(table(['功能 ID','功能','验收范围','证据'],[
        [f'`{f["id"]}`',f['name'],f['product']['acceptance']['scope'],
         register_link(f['product']['acceptance']['report'],'验收报告')] for f in approved]))
    content.append('\n## 重大阻塞与下一阶段优先事项\n\n')
    urgent = sorted((f for f in included if states[f['id']]!='COMPLETED'
                     and (states[f['id']]=='BLOCKED' or f['priority'] in {'P0','P1'})),
                    key=lambda f:(f['priority'],f['id']))
    content.append(table(['功能 ID','状态','优先级','阻塞或下一步'],[
        [f'`{f["id"]}`',states[f['id']],f['priority'],
         f.get('product',{}).get('blocker') or f.get('product',{}).get('remaining_scope')
         or f['issue'] or '补齐该能力的适用场景及验收。'] for f in urgent]))
    content.append('\n## 全量功能明细\n\n')
    for group, rows in items.items():
        content.append(f'### {group}\n\n')
        for module in PRODUCT_GROUPS[group]:
            subgroup = [f for f in rows if f['module']==module]
            if not subgroup:
                continue
            content.append(f'#### {module}\n\n')
            summary, details = [], []
            for f in subgroup:
                m=f.get('product',{})
                acceptance=m.get('acceptance')
                scope = ' / '.join(('、'.join(m.get('platforms',[])) or 'UNKNOWN','、'.join(m.get('countries',[])) or 'UNKNOWN'))
                sources = [register_link(p) for p in f['backend']]
                reports = [p for p in f['requirements'] if p.startswith('docs/acceptance/') and 'ACCEPTANCE' in Path(p).name.upper()]
                report = acceptance['report'] if acceptance else reports[-1] if reports else None
                evidence = [register_link(report,'验收报告')] if report else []
                if f['evidence']:
                    evidence_path = acceptance['path'] if acceptance else f['evidence'][-1]['path']
                    evidence.append(register_link(evidence_path,'证据'))
                refs = '、'.join(sources + [f'`{api}`' for api in f['apis']]) or '—'
                identifier = f'`{f["id"]}`'
                summary.append([identifier,f['name'],states[f['id']],f['priority'],m.get('current_status','—'),
                    ' / '.join(f[k] for k in ('backend_status','ui_status','wiring')),
                    m.get('blocker') or m.get('verification_gap') or m.get('remaining_scope') or f['issue'] or '—'])
                details.append([identifier,f['description'],f['page'] or '—',scope,
                    f"{ENABLEMENT[m.get('enablement','unknown')]} / {m.get('deployment','UNKNOWN')}",
                    f['permission'],acceptance['scope'] if acceptance else f['e2e'],
                    refs,'、'.join(evidence) or '—',m.get('updated',f'{reviewed}（盘点）')])
            content.append(table(['功能 ID','功能','产品状态','优先级','最新核实','后端 / 界面 / API 接线','待办或限制'],summary))
            content.append('\n<details>\n<summary>查看范围、权限、源码及证据</summary>\n\n')
            content.append(table(['功能 ID','需求范围','页面','平台 / 国家','启用与部署',
                '权限','验收范围','源码与 API','验收依据','最近更新或盘点'],details))
            content.append('\n</details>\n\n')
    reference = [f for f in features if f.get('product',{}).get('reference_reason')]
    content.append('## 归档与参考功能 ID\n\n')
    content.append(table(['功能 ID','登记名称','排除依据'],[
        [f'`{f["id"]}`',f['name'],f['product']['reference_reason']] for f in reference]))
    return ''.join(content)


def render(catalog,live):
    features=catalog['features']; lookup={f['id']:f for f in features}
    operations={fid:list(f['apis']) for fid,f in lookup.items()}
    for command in live['cli']:
        for fid in catalog['cli'][command['id']]['features']:
            operations[fid].append(f"CLI {command['file']}:{command['line']} {command['parser']}.{command['command']}")
    fields=['id','module','name','description','requirements','backend','apis','backend_status','page','entry','ui_status','wiring','permission','production','e2e','evidence','issue','priority','task']
    headers=['功能 ID','模块','功能','说明','需求来源','Python 实现','API / Worker操作','后端状态','桌面页面','具体入口 / 建议位置','UI状态','接线状态','权限与许可','生产授权','端到端验证','证据','问题','优先级','归属任务']
    rows=[]
    for f in features:
        rows.append([json.dumps(f[k],ensure_ascii=False) if k=='evidence' else operations[f['id']] if k=='apis' else f[k] for k in fields])
    intro='# 全量业务功能覆盖矩阵\n\n生成自 `features.json`，不得直接编辑本文件。审计通过表示分类与变化检查完整，不表示所有功能已实现。\n\n状态分别记录；`historical_native` 为已保存的 Windows 隔离证据，具体阶段和本轮重测范围以功能行JSON及验收报告为准；`backend_tests_only` 不等于桌面接通；所有业务生产身份仍未开放。\n\n本表按业务能力分行，具体每一个源码控件（含动态菜单、表单、Modal/Drawer回调及未渲染旧代码）见 `CONTROL_MATRIX.csv`。动态集合按渲染定义登记，不能当作每个运行实例已实测。\n\n'
    outputs={'FEATURE_MATRIX.md':intro+table(headers,[[('; '.join(map(str,v)) if isinstance(v,list) else v) for v in row] for row in rows]),'FEATURE_MATRIX.csv':csv_text(headers,rows)}
    if 'product_register' in catalog:
        outputs['FEATURE_REGISTER.md']=render_register(catalog)
    controlrows=[]
    for c in live['controls']:
        binding=catalog['controls'][c['id']];f=lookup[binding['feature']]
        controlrows.append([c['id'],f['id'],f['module'],f['description'],f['requirements'],c['scope'],c['file'],c['line'],c['owner'],c['tag'],c['label'],json.dumps(c['handlers'],ensure_ascii=False),json.dumps(c['attributes'],ensure_ascii=False),binding['status'],binding.get('note',''),f['backend'],f['apis'],f['backend_status'],f['page'],f['wiring'],f['permission'],f['production'],f['e2e'],json.dumps(f['evidence'],ensure_ascii=False),f['issue'],f['priority'],f['task']])
    outputs['CONTROL_MATRIX.csv']=csv_text(['控件ID','功能ID','模块','功能说明','需求来源','作用域','文件','行','上下文','控件','标签/动态表达式','事件处理','属性/禁用','控件状态','分类依据','Python实现','API/操作','后端状态','页面','API接线','权限','生产授权','E2E','证据','问题','优先级','任务'],controlrows)
    categories={
      'BACKEND_UI_GAPS.md':('后端已有而桌面缺少有效入口',[f for f in features if f['backend_status'] in {'implemented','partial','in_progress'} and f['wiring'] in {'not_wired','blocked','partial'} and f['ui_status']!='local_only']),
      'UI_UNWIRED.md':('已有 UI 但业务尚未接通',[f for f in features if f['ui_status'] in {'mock','blocked','partial'} and f['wiring']!='wired']),
      'REQUIREMENT_GAPS.md':('前后端均未完成的已知需求',[f for f in features if f['backend_status'] in {'missing','partial'} and f['wiring']!='wired']),
    }
    for filename,(title,items) in categories.items():
        outputs[filename]=f'# {title}\n\n从唯一功能目录生成；局部实现不等于完成。建议交互位置沿用现有组件，不在本轮补做功能。\n\n'+table(['ID / 功能','已有 / 缺少','入口或建议交互','优先级 / 任务'],[[f['id']+' '+f['name'],f['issue'],f['page']+' '+f['entry'],f['priority']+' / '+f['task']] for f in items])
    outputs['PRIORITIES.md']='# 缺口优先级与任务归属\n\nP0：持续安全阻断，不自动开放。P1：已批准阶段的最小闭环与关键回归。P2：下一业务子任务。P3：独立后续模块。Release 均 Deferred / Pending Owner Approval。任务归属为建议，不构成启动或授权。\n\n'+table(['ID / 功能','优先级','建议任务','差距'],[[f['id']+' '+f['name'],f['priority'],f['task'],f['issue']] for f in sorted(features,key=lambda f:(f['priority'],f['id'])) if f['issue']])
    apirows=[[op,', '.join(catalog['apis'][op]['features'])] for op in live['apis']]
    outputs['API_MAP.md']='# 当前公开 API 到功能映射\n\n基于当前 create_app().openapi()，没有发送请求或启动服务。路由已注册不表示 D1.3 隔离启动器已配置对应服务；当前只读/草稿/完整隔离组合根不同，是否装配管理与发布服务以对应启动模式和原生验收为准。\n\n'+table(['操作','功能 ID'],apirows)
    outputs['CLI_MAP.md']='# Python CLI 定义到功能映射\n\n从AST提取常量和字面量循环，列出parser上下文与来源行；这是定义位置，不是可直接粘贴执行的完整命令，更不构成执行授权。动态无法解析的定义必须人工检查。内部lease/claim/reserve不强制按钮化。\n\n'+table(['源码与行','parser','命令定义','功能ID'],[[c['file']+':'+str(c['line']),c['parser'],c['command'],', '.join(catalog['cli'][c['id']]['features'])] for c in live['cli']])
    outputs['SOURCE_MAP.json']=json.dumps({'sources':catalog['sources'],'requirements':catalog['requirements'],'symbols':live['symbols'],'cli':live['cli']},ensure_ascii=False,indent=2)+'\n'
    outputs['REQUIREMENTS_INDEX.md']='# 需求与历史报告来源索引\n\n此索引证明文档纳入变化检查，不表示每段历史描述当前仍成立。核心需求按业务功能行人工核对，历史验收不转换为当前实测；草案/参考设计不等于已实现或新的执行授权。\n\n'+table(['项目文档','关联功能ID'],[[path,', '.join(item['features'])] for path,item in catalog['requirements'].items()])+'\n## 本对话明确要求\n\n'+table(['来源ID','要求摘要'],list(catalog.get('user_requirements',{}).items()))
    return outputs

def integrity():
    baseline=load(OUT/'protection-baseline.json');errors=[];counts={}
    for group in ('formal','business_sources'):
        for rel,expected in baseline[group].items():
            file=ROOT/('data/'+rel if group=='formal' else rel)
            if not file.is_file() or digest(file.read_bytes())!=expected:errors.append(f'{group} changed: {rel}')
        counts[group]=len(baseline[group])
    sidecars=[str(path.relative_to(ROOT)) for name in baseline['formal'] for suffix in ('-wal','-journal') if (path:=ROOT/'data'/(name+suffix)).exists()]
    if sidecars:errors.append('formal SQLite sidecars present; base-file hashes alone cannot establish logical integrity: '+', '.join(sidecars))
    original=load(ROOT/'desktop/evidence/source-integrity.json')
    for rel,expected in original['files'].items():
        file=TEMPLATE/rel
        if not file.is_file() or digest(file.read_bytes())!=expected:errors.append(f'template changed: {rel}')
    counts['template_files']=len(original['files'])
    for rel,expected in original['screenshots'].items():
        file=ROOT/'data/diagnostics/workbuddy_template_audit/screenshots'/rel
        if not file.is_file() or digest(file.read_bytes())!=expected:errors.append(f'baseline screenshot changed: {rel}')
    counts['baseline_screenshots']=len(original['screenshots'])
    return {'passed':not errors,'counts':counts,'formal_sidecars':sidecars,'errors':errors,'note':'Hash verification only; no database was opened.'}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--render',action='store_true');parser.add_argument('--inventory',action='store_true');parser.add_argument('--integrity',action='store_true');args=parser.parse_args()
    live=inventory()
    if args.inventory:
        (OUT/'inventory.json').write_text(json.dumps(live,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print('Inventory written; no catalog bindings or status were accepted.');return 0
    catalog=load(OUT/'features.json');errors=validate(catalog,live)
    if not errors:
        for name,content in render(catalog,live).items():
            file=report_path(name)
            if args.render:
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_text(content,encoding='utf-8',newline='')
            elif not file.is_file() or file.read_bytes()!=content.encode('utf-8'):errors.append(f'generated report stale: {name}')
    result={'bookkeeping_passed':not errors,'business_acceptance':False,'features':len(catalog['features']),'controls':len(live['controls']),'api_operations':len(live['apis']),'source_files':len(live['sources']),'requirement_documents':len(live['requirements']),'errors':errors}
    if args.integrity:
        result['integrity']=integrity()
        if not result['integrity']['passed']:result['bookkeeping_passed']=False
    if args.render:
        (OUT/'check-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (OUT/'inventory.json').write_text(json.dumps(live,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if result['bookkeeping_passed'] else 1

if __name__=='__main__':raise SystemExit(main())
