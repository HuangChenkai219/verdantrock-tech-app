"""DOC-ARCHIVE-01 documentation-only inventory/copy/verification, no DB access."""
from pathlib import Path
import csv
import json
import os
import re
import subprocess
from archive import sha256, document_kind, extract_status, category_for, relocate_links, undo_link_patches, safe_copy, link_spans, resolve_link

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/acceptance/platform/evidence/doc_archive_01'
OWN_PREFIX=('tools/doc_archive/','tests/test_doc_archive.py','docs/acceptance/platform/')

def dump(name,obj):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def load(name):
    return json.loads((OUT/name).read_text(encoding='utf-8'))

def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,
        env=dict(os.environ,GIT_OPTIONAL_LOCKS='0')).decode('utf-8').strip()

def owned():
    tracked=set(git('ls-files','-z').split('\0'))-{''}
    other=set(git('ls-files','--others','--exclude-standard','-z').split('\0'))-{''}
    return tracked,other

def state():
    tracked,other=owned()
    return {'branch':git('branch','--show-current'),'head':git('rev-parse','HEAD'),
            'status':git('status','--short'),'staged':git('diff','--cached','--name-status'),
            'unstaged':git('diff','--name-status'),'untracked_files':sorted(other),
            'index_sha256':sha256((ROOT/'.git/index').read_bytes())}

def baseline():
    if (OUT/'baseline.json').exists():
        raise FileExistsError('Baseline already exists; never overwrite')
    tracked,other=owned()
    files={p:sha256((ROOT/p).read_bytes()) for p in sorted(tracked|other)
           if not p.startswith(OWN_PREFIX) and (ROOT/p).is_file()}
    old=json.loads((ROOT/'docs/oss/evidence/oss_01_2_r1/baseline.json').read_text(encoding='utf-8-sig'))
    groups={}
    for group,items in old['protected_groups'].items():
        groups[group]={p:{'historical_sha256':h,'before_sha256':sha256(Path(p).read_bytes()) if Path(p).is_file() else None} for p,h in items.items()}
    dump('baseline.json',{'git':state(),'files':files,'protected_groups':groups,
         'historical_manifest':'docs/oss/evidence/oss_01_2_r1/baseline.json',
         'note':'Captured before archival writes; initial red/green utility tests already recorded separately.'})

def task_ids(path,text):
    name=Path(path).stem
    if name=='D1_1_D1_2_ACCEPTANCE_REPORT':return ['D1.1','D1.2']
    if path.endswith('D26_BASELINE_AUDIT.md'):return ['D26.1']
    if '/d23/' in path:return ['D23']
    if name.startswith('D') and re.match(r'D\d',name):
        task=re.split(r'_(?:ACCEPTANCE|FINAL|IMPLEMENTATION|TEST|SECURITY|EVIDENCE|DATA|LEDGER|BUDGET|EXECUTION|LEGACY|SOURCE|UNIFIED|CROSS|FAILURE|MIGRATION|ROLLBACK|COMPATIBILITY|INTEGRITY|PREIMPLEMENTATION|CATALOG|FIX|AUTHORIZATION|RISK|CARRYOVER|REVIEW)',name)[0]
        if '_' in task:task=task.replace('_','.')
        task=re.sub(r'(D1\.4)([ABC])',r'\1-\2',task)
        if '_FIX_' in name:task+='-Fix'
        return [task]
    m=re.match(r'(OSS-[\d.]+(?:-R\d+)?)_',name)
    if m:return [m.group(1)]
    m=re.match(r'(TASK[\d_]+|M[\d_]+(?:LITE)?)_',name)
    if m:return [m.group(1).replace('_','.').replace('M4.LITE','M4-Lite')]
    special={'ACCEPTANCE_REPORT':'TASK1','M4_LITE_ACCEPTANCE_REPORT':'M4-Lite',
             'ACRA_CSV_ACCEPTANCE':'未编号（ACRA-CSV）','WINDOWS_DEVELOPMENT_ACCEPTANCE':'未编号（Windows开发环境）',
             'ARCHITECTURE_ACCEPTANCE_REPORT':'未编号（架构批准）','AUDIT_REPORT':'未编号（功能覆盖审计）'}
    return [special.get(name,'未编号（'+name+'）')]

def module_for(path,task):
    if task.startswith('OSS-'):return 'leads'
    if task.startswith('TASK') or task.startswith('M1') or 'ACRA_CSV' in path:return 'leads'
    if task.startswith('M4'):return 'platform' # multi-module desktop-shell readiness
    if task.startswith(('M2','M3')) or any(x in path for x in ('WINDOWS','ARCHITECTURE','coverage/AUDIT')):return 'platform'
    return 'platform'

def scan():
    tracked,other=owned();project=tracked|other
    inventory=[]
    # Full recursive Markdown inventory, without following symlinks/reparse points.
    for base,dirs,files in os.walk(ROOT,followlinks=False):
        dirs[:]=[d for d in dirs if d!='.git' and not (Path(base)/d).is_symlink() and not (Path(base)/d).is_junction()]
        for name in files:
            if not name.lower().endswith('.md'):continue
            p=Path(base)/name;rel=p.relative_to(ROOT).as_posix()
            row={'path':rel,'bytes':p.stat().st_size,'tracked':rel in tracked,'scope':'project' if rel in project else 'ignored_dependency_or_generated_copy'}
            if rel in project and not rel.startswith(OWN_PREFIX):
                raw=p.read_bytes();text=raw.decode('utf-8-sig');kind=document_kind(name,text)
                # Evidence snapshots are original evidence, never ordinary reports.
                if '/evidence/' in rel or '/vendor/' in rel or '/.pytest' in rel:kind='evidence_or_dependency'
                ids=task_ids(rel,text);module=module_for(rel,ids[0])
                row.update(sha256=sha256(raw),title=next((s for s in text.splitlines() if s.startswith('# ')),''),kind=kind,
                           task_ids=ids,module=module,category=category_for(ids[0],module),status=extract_status(text))
            inventory.append(row)
    dump('markdown-inventory.json',inventory)
    candidates=[]
    for row in inventory:
        if row.get('kind') not in {'acceptance','implementation','test','security','evidence_index','audit'}:continue
        p=row['path']
        # Only formal reports or task-linked companion reports; no generic notes/plans.
        if row['kind']!='acceptance' and not (p.startswith('docs/d26/') or p.startswith('docs/acceptance/OSS-') or '/d23/' in p):continue
        row=dict(row);row['destination']='docs/acceptance/'+row['category']+'/'+Path(p).name
        candidates.append(row)
    dump('candidate-review.json',candidates)
    print(json.dumps({'recursive_md':len(inventory),'project_md':sum(x['scope']=='project' for x in inventory),
          'candidates':len(candidates),'formal':sum(x['kind']=='acceptance' for x in candidates)},ensure_ascii=False))

def plan():
    rows=load('candidate-review.json');baseline_files=load('baseline.json')['files']
    manifests=['docs/oss/evidence/oss_01_2_r1/baseline.json','docs/oss/evidence/oss_01_2_r1/delivery-manifest.json']
    bindings={}
    for m in manifests:
        obj=json.loads((ROOT/m).read_text(encoding='utf-8-sig'))
        for path,value in obj.get('files',{}).items():
            h=value.get('sha256') if isinstance(value,dict) else value
            bindings.setdefault(path,[]).append({'manifest':m,'recorded_sha256':h})
    tracked,other=owned()
    texts={}
    suffixes={'.md','.json','.py','.ps1','.mjs','.cmd','.ts','.tsx','.rs','.toml','.yml','.yaml'}
    for p in sorted(tracked|other):
        if p.startswith(OWN_PREFIX) or Path(p).suffix.lower() not in suffixes:continue
        file=ROOT/p
        if file.stat().st_size>8_000_000:continue
        try:texts[p]=file.read_text(encoding='utf-8-sig').splitlines()
        except UnicodeError:continue
    seen={}
    for row in rows:
        source=row['path'];dest=row['destination'];name=Path(source).name
        if dest in seen and seen[dest]!=source:raise ValueError('Destination collision: '+dest)
        seen[dest]=source
        assert sha256((ROOT/source).read_bytes())==baseline_files[source],source
        refs=[]
        for p,lines in texts.items():
            if p==source:continue
            for n,line in enumerate(lines,1):
                if name in line:refs.append({'path':p,'line':n,'match':'basename; conservative reference risk'})
        row['references']=refs
        row['historical_bindings']=bindings.get(source,[])
        for binding in row['historical_bindings']:
            binding['matches']=binding['recorded_sha256']==row['sha256']
        row['mode']='PROTECTED_COPY' if row['historical_bindings'] or refs else 'MOVE'
    dump('archive-plan.json',rows)
    print('plan',len(rows),'copy',sum(r['mode']=='PROTECTED_COPY' for r in rows),'move',sum(r['mode']=='MOVE' for r in rows))

def apply():
    rows=load('archive-plan.json')
    mapping={str((ROOT/r['path']).resolve()):(ROOT/r['destination']).resolve() for r in rows}
    ledger=[]
    for row in rows:
        old,new=ROOT/row['path'],ROOT/row['destination'];raw=old.read_bytes()
        assert sha256(raw)==row['sha256'],f'Source drift: {old}'
        revised,patches=relocate_links(raw,old,new,ROOT,mapping) if old.suffix.lower()=='.md' else (raw,[])
        assert undo_link_patches(revised,patches)==raw
        safe_copy(revised,new)
        # Moves require an explicit separate reviewed action; never delete here.
        if row['mode']=='MOVE':raise ValueError('Review eligible move before execution: '+str(old))
        ledger.append(dict(row,archive_sha256=sha256(revised),archive_bytes=len(revised),link_patches=patches,
                           non_url_bytes_preserved=True,original_unchanged=old.read_bytes()==raw))
    dump('archive-ledger.json',ledger)
    columns=['task_ids','category','kind','status','path','destination','mode','bytes','archive_bytes','sha256','archive_sha256']
    with (OUT/'path-mapping.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader()
        for r in ledger:writer.writerow({k:json.dumps(r[k],ensure_ascii=False) if isinstance(r[k],list) else r[k] for k in columns})
    print('archived',len(ledger),'link patches',sum(len(r['link_patches']) for r in ledger))

def verify():
    before=load('baseline.json');tracked,other=owned()
    changed=[];missing=[]
    for p,h in before['files'].items():
        file=ROOT/p
        if not file.is_file():missing.append(p)
        elif sha256(file.read_bytes())!=h:changed.append(p)
    groups={}
    for name,items in before['protected_groups'].items():
        changes=[];drift=[]
        for p,h in items.items():
            actual=sha256(Path(p).read_bytes()) if Path(p).is_file() else None
            if actual!=h['before_sha256']:changes.append(p)
            if actual!=h['historical_sha256']:drift.append(p)
        groups[name]={'count':len(items),'changed_this_task':changes,'historical_drift':drift}
    ledger=load('archive-ledger.json')
    copies=[]
    for r in ledger:
        old,new=ROOT/r['path'],ROOT/r['destination']
        copies.append({'source':r['path'],'destination':r['destination'],
          'source_unchanged':sha256(old.read_bytes())==r['sha256'],
          'archive_matches':sha256(new.read_bytes())==r['archive_sha256'],
          'only_url_changes':undo_link_patches(new.read_bytes(),r['link_patches'])==old.read_bytes()})
    links=[]
    files={r['path'] for r in ledger}|{r['destination'] for r in ledger}|{'README.md','AGENTS.md','docs/acceptance/README.md','docs/acceptance/INDEX.md','docs/acceptance/platform/DOC-ARCHIVE-01_ACCEPTANCE_REPORT.md'}
    for rel in sorted(files):
        p=ROOT/rel
        if not p.exists():continue
        text=p.read_text(encoding='utf-8-sig')
        for start,end,url in link_spans(text):
            result=resolve_link(url,p,ROOT)
            if result is None:continue
            target,suffix=result
            if not target.exists():links.append({'source':rel,'line':text[:start].count('\n')+1,'url':url,'target':str(target),'kind':'missing_file'})
    dump('integrity.json',{'changed_existing':changed,'missing_existing':missing,'protected_groups':groups,'archive_checks':copies,
         'git_before':before['git'],'git_after':state(),'new_files':sorted((tracked|other)-set(before['files']))})
    dump('broken-links.json',links)
    print(json.dumps({'changed_existing':changed,'missing':missing,'protected':groups,'archive_failures':sum(not all(r[k] for k in ('source_unchanged','archive_matches','only_url_changes')) for r in copies),'broken_links':len(links)},ensure_ascii=False))

if __name__=='__main__':
    import sys
    {'baseline':baseline,'scan':scan,'plan':plan,'apply':apply,'verify':verify}[sys.argv[1]]()
