"""Continue only the previously bounded frontier; retain first-pass evidence."""
from audit_native import ROOT,OUT,SYSTEM,PYTHON,SITE,parse,apisets,load
from pathlib import Path
from collections import deque,Counter
import json

def main():
    old=load(OUT/'recursive-dependency-graph.json');roots=set(old['roots'])
    nodes={n['id']:n for n in old['physical_nodes']};edges=old['edges'];pending=deque();frontier=[]
    mapping,schema=apisets();api=load(OUT/'apiset-resolution.json')['used_contracts']
    byname={Path(p).name.lower():Path(p) for p in roots}
    def category(p):
        if str(p.resolve()) in roots:return 'A_WHEEL_INTERNAL'
        if p.name.lower().startswith(('vcruntime','msvcp','ucrtbase','concrt','msvcr')):return 'E_MSVC_UCRT_RUNTIME'
        if p.is_relative_to(PYTHON.resolve()):return 'D_PYTHON_RUNTIME'
        if p.is_relative_to(SYSTEM.resolve()):return 'C_WINDOWS_SYSTEM'
        return 'H_UNKNOWN'
    for n in nodes.values():
        n['category']=category(Path(n['id']));n['in_target_wheel']=n['id'] in roots
    def candidates(name):
        if name.lower() in byname:return [byname[name.lower()]]
        return list({str(p.resolve()):p.resolve() for b in [PYTHON,PYTHON/'DLLs',SYSTEM] if (p:=b/name).is_file()}.values())
    def add(p,depth):
        key=str(p.resolve())
        if key in nodes:return
        if len(nodes)>=320:frontier.append({'path':key,'depth':depth,'reason':'320 physical-node continuation bound'});return
        info,ex,_=parse(p);nodes[key]={'id':key,'depth':depth,'category':category(p),'metadata':info,'via':'continued first-pass import frontier',
          'in_target_wheel':key in roots,'confidence':'STRONG_INFERENCE','resolution_scope':'static file candidate only; no loading'}
        pending.append((key,ex))
    for f in old['unresolved_frontier']:
        if f.get('reason')=='180 physical-node safety bound':add(Path(f['path']),f['depth'])
        else:frontier.append(f)
    while pending:
        key,exports=pending.popleft();n=nodes[key]
        if n['depth']>=12:frontier.append({'path':key,'reason':'12 physical import-depth bound'});continue
        deps=[(x['name'],k) for k in ['imports','delay_imports'] for x in n['metadata'][k]]
        deps.extend((x['forwarder'].split('.')[0]+'.dll','export_forwarder') for x in exports if x['forwarder'])
        for name,kind in sorted(set(deps)):
            low=name.lower();hosts=mapping.get(low)
            if low.startswith(('api-ms-win-','ext-ms-win-')):
                api[low]={'name':low,'hosts':hosts,'status':'PASS' if hosts else 'UNKNOWN','confidence':'CONFIRMED' if hosts else 'UNKNOWN',
                  'scope':'exact current host schema match only; alias/version hashing/loader fallback not emulated'}
                edges.append({'from':key,'import':name,'kind':kind,'to':'apiset:'+low,'category':'C_WINDOWS_API_SET','confidence':'CONFIRMED' if hosts else 'UNKNOWN'})
                if not hosts:frontier.append({'from':key,'import':name,'reason':'API-set exact contract not resolved; no loader emulation'})
                for h in sorted({x['host'] for x in hosts or [] if x['host']}):
                    found=candidates(h);edges.append({'from':'apiset:'+low,'import':h,'kind':'schema_possible_host','targets':[str(p) for p in found],
                      'alias_context':hosts,'confidence':'STRONG_INFERENCE' if found else 'UNKNOWN'})
                    for p in found:add(p,n['depth']+1)
            else:
                found=candidates(name);edges.append({'from':key,'import':name,'kind':kind,'targets':[str(p) for p in found],
                   'resolution':'MULTIPLE_CANDIDATES' if len(found)>1 else 'CANDIDATE_FOUND' if found else 'UNRESOLVED','confidence':'STRONG_INFERENCE' if len(found)==1 else 'UNKNOWN'})
                if not found:frontier.append({'from':key,'import':name,'reason':'not in bounded Wheel/Python/System32 candidate paths'})
                for p in found:add(p,n['depth']+1)
    unique=lambda rows:list({json.dumps(x,sort_keys=True):x for x in rows}.values())
    edges=unique(edges);frontier=unique(frontier)
    # Normal/conditional roles are properties, not conflicting ownership: two MSVC DLLs are inside Wheel.
    reclassified=[{'path':k,'first_category':n['category'],'final_category':nodes[k]['category']} for k,n in {x['id']:x for x in old['physical_nodes']}.items() if n['category']!=nodes[k]['category']]
    direct=set()
    for key in roots:
        for k in ['imports','delay_imports']:direct.update(x['name'].lower() for x in nodes[key]['metadata'][k])
    result={**old,'physical_nodes':list(nodes.values()),'edges':edges,'unresolved_frontier':frontier,
      'bounds':{'max_physical_nodes':320,'max_physical_depth':12},'continued_from':'recursive-dependency-graph.json',
      'first_pass_nodes_not_reparsed':len(old['physical_nodes']),'classification_correction':reclassified,
      'category_B_indirect_wheel_edges':[x for x in edges if x['from'] in roots and any(t in roots for t in x.get('targets',[]))],
      'scope_note':'A/B are internal edge roles; C/D/E are environment roles; E may also describe two Wheel-bundled DLLs. No F external vendor file observed in resolved paths, not proof none can load.'}
    d=OUT/'continued';d.mkdir(exist_ok=False)
    for name,obj in [('recursive-dependency-graph.json',result),('apiset-resolution.json',{'schema':schema,'used_contracts':api}),
                     ('summary.json',{'roots':len(roots),'physical_nodes':len(nodes),'new_nodes_parsed':len(nodes)-len(old['physical_nodes']),
                      'node_categories':dict(Counter(n['category'] for n in nodes.values())),'edges':len(edges),'used_apisets':len(api),
                      'unresolved_api_contracts':sum(x['hosts'] is None for x in api.values()),'unresolved_frontier':len(frontier),
                      'direct_import_names_from_target34':len(direct),'classification_corrections':reclassified,'complete_closure':'BLOCKED'})]:
        (d/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(load(d/'summary.json'),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
