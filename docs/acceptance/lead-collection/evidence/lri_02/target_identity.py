"""Compare stored original bindings; no database activation or path mutation."""
from collections import defaultdict
from pathlib import Path
import json
from audit import ROOT, OUT, dump

if __name__=='__main__':
    rows=json.loads((OUT/'database-audit.json').read_text('utf-8'))['databases']
    prefix='data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/'
    groups=defaultdict(list);selected=[]
    for row in rows:
        meta=row['bindings'].get('worker_meta',{});path=row['absolute_path']
        if meta:groups[meta.get('authority_id')].append(dict(path=row['path'],authority_path=meta.get('authority_path'),path_matches=meta.get('authority_path')==path))
        if row['path'].startswith(prefix) and Path(row['path']).name in {'leads.sqlite3','management.sqlite3','worker.sqlite3'}:
            matches=not meta or meta.get('authority_path')==path
            matches=matches and all(x['bound_path']==path for x in row['bindings'].get('management_version',[]))
            selected.append(dict(path=row['path'],hash=row['sha256_before'],binding_matches=matches,hard_links=row['hard_links'],ingress_initialized='business_ingress_meta' in row['bindings']))
    result=dict(selected_bundle=selected,selected_binding_check='PASS' if len(selected)==3 and all(r['binding_matches'] and r['hard_links']==1 for r in selected) else 'BLOCKED',
        duplicate_authority_ids=[dict(authority_id=k,locations=v) for k,v in groups.items() if len(v)>1],
        limits='Stored-path/identity comparison only. Historical migration copies retain original authority_path and do not match their copied location. No Store activation or path repair; matching original paths do not confer Owner/production authority.')
    dump('target-identity-review.json',result)
    print(json.dumps(dict(selected_binding_check=result['selected_binding_check'],selected_databases=len(selected),duplicate_authority_groups=len(result['duplicate_authority_ids']))))
