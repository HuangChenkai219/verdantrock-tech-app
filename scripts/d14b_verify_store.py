"""Read-only D1.4-B persistence and protected-file evidence, never a product API."""
import argparse,csv,hashlib,io,json,sqlite3
from pathlib import Path
from d1_3_desktop import ROOT,check_directory,formal_hashes

def verify(directory):
    directory=check_directory(directory)
    evidence=ROOT/'desktop/evidence/d1_4b'
    native=json.loads((evidence/'e2e.json').read_text(encoding='utf-8'))
    delivery=json.loads((evidence/'e2e-delivery.json').read_text(encoding='utf-8'))
    assert native['completed'] and delivery['completed']
    before=json.loads((evidence/'resume-before.json').read_text(encoding='utf-8'))
    assert formal_hashes()==before['formal']
    assert not [name+suffix for name in before['formal'] for suffix in ('-wal','-journal') if (ROOT/'data'/(name+suffix)).exists()]
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    template=json.loads((ROOT/'desktop/evidence/source-integrity.json').read_text(encoding='utf-8'))
    template_root=Path(template['source'])
    assert all(digest(template_root/rel)==sha for rel,sha in template['files'].items())
    assert all(digest(ROOT/'data/diagnostics/workbuddy_template_audit/screenshots'/rel)==sha for rel,sha in template['screenshots'].items())
    def connect(name):
        con=sqlite3.connect((directory/name).as_uri()+'?mode=ro',uri=True);con.row_factory=sqlite3.Row;con.execute('pragma query_only=on')
        assert con.execute('pragma integrity_check').fetchone()[0]=='ok';assert not con.execute('pragma foreign_key_check').fetchall();return con
    with connect('leads.sqlite3') as leads:
        candidates=leads.execute('select id,sales_approval,industry_confirmation,production_confirmation,factory_confirmation from acra_candidates').fetchall()
        assert len(candidates)==7 and all(r['sales_approval']=='pending' for r in candidates)
        assert all(r['industry_confirmation']==r['production_confirmation']==r['factory_confirmation']=='unknown' for r in candidates)
        decisions=leads.execute('select id,action,actor,reason,reverses_id from acra_actions').fetchall()
        own=[r for r in decisions if r['actor']==native['checks']['review_export']['owner']]
        assert len(own)==4 and sum(r['action']=='undo' for r in own)==2
        ids={r['id'] for r in own};assert all(r['reverses_id'] in ids for r in own if r['action']=='undo')
    with connect('management.sqlite3') as management:
        jobs=[json.loads(r['value']) for r in management.execute("select value from objects where kind='export'")]
        assert any(r['status']=='failed' and r.get('error_code')=='sales_not_eligible' for r in jobs)
        assert all(r['request']['query']['provider']=='sg_acra' for r in jobs)
        commands=management.execute('select actor,operation_id from commands').fetchall();assert len(commands)==len({tuple(r) for r in commands})
        audit=[dict(r) for r in management.execute("select actor,action,result,detail from audit where action like 'export%'")]
        assert any(r['action']=='export_requested' and r['result']=='forbidden' for r in audit)
        assert any(r['action']=='export_download' and r['result']=='success' for r in audit)
    with connect('worker.sqlite3') as worker:
        pass
    saved=Path(native['save_path']);content=saved.read_bytes();assert digest(saved)==native['checks']['review_export']['sha256']
    rows=list(csv.DictReader(io.StringIO(content.decode('utf-8-sig'))));assert len(rows)==7
    assert set(rows[0])=={'candidate_id','company_name','country_code','review_status','production_confirmation','sales_approval','source_provider','source_version','source_url','source_license','attribution'}
    assert {row['candidate_id'] for row in rows}=={r['id'] for r in candidates}
    artifact=ROOT/'desktop/artifacts/windows/verdantrock-desktop-d14b.exe';assert digest(artifact)==native['exeSha256']
    config=json.loads((directory/'dev-sessions.json').read_text(encoding='utf-8'))
    binary=artifact.read_bytes();assert not any(token.encode() in binary for token in config['tokens'].values())
    receipt=json.loads((directory/'supervisor-receipt.json').read_text(encoding='utf-8'))
    assert receipt['owned_children_stopped'] and receipt['formal_databases_unchanged'] and receipt['external_http_requests']==0
    return dict(formal_databases_unchanged=True,formal_sidecars=[],template_files_unchanged=len(template['files']),screenshots_unchanged=len(template['screenshots']),
        sqlite_integrity='ok',foreign_key_errors=0,candidates=7,sales_unchanged=True,review_actions=len(own),undo_links_valid=True,
        export_jobs=len(jobs),export_audit_records=len(audit),unique_commands=len(commands),csv_records=len(rows),csv_fields=list(rows[0]),csv_sha256=digest(saved),
        exe_sha256=digest(artifact),tokens_absent_from_exe=True,external_provider_requests=0,owned_children_stopped=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--directory',type=Path,required=True)
    print(json.dumps(verify(parser.parse_args().directory),ensure_ascii=False,indent=2))
