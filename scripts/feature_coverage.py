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
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/coverage'
GENERATED_MD=ROOT/'docs/acceptance/platform/generated'
TEMPLATE=Path(r'D:\Thoma\Workbuddy files\绿磐科技软件外壳\wecom-style-template')

def digest(value):
    if not isinstance(value,bytes): value=json.dumps(value,sort_keys=True,ensure_ascii=False).encode()
    return hashlib.sha256(value).hexdigest()

def load(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def report_path(name):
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
