"""Read-only C1 persistence/protection proof. Never a business write interface."""
import argparse,hashlib,json,sqlite3
from pathlib import Path
from d1_3_desktop import ROOT,check_directory,formal_hashes

def verify(directory):
    directory=check_directory(directory);out=ROOT/'desktop/evidence/d1_4c1'
    load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    before=load(out/'before.json');native=load(out/'e2e.json');readback=load(out/'e2e-readback.json')
    creation=load(out/native['resumed_creation_evidence']) if native.get('resumed_creation_evidence') else native
    assert native['completed'] and readback['completed'] and not native['pageErrors'] and not readback['pageErrors']
    assert creation['checks']['empty_real_no_mock'] and creation['checks']['seven_kinds_native_created']
    artifact=ROOT/'desktop/artifacts/windows/verdantrock-desktop-d14c1.exe'
    assert digest(artifact)==native['exeSha256']==readback['exeSha256']==creation['exeSha256']
    assert formal_hashes()==before['formal']
    assert not [n+s for n in before['formal'] for s in ('-wal','-shm','-journal') if (ROOT/'data'/(n+s)).exists()]
    frozen=load(ROOT/'desktop/evidence/source-integrity.json');template=Path(frozen['source'])
    assert all(digest(template/rel)==sha for rel,sha in frozen['files'].items())
    for base in [ROOT/'data/diagnostics/workbuddy_template_audit/screenshots',ROOT/'desktop/evidence/baseline/screenshots']:
        assert all(digest(base/rel)==sha for rel,sha in frozen['screenshots'].items())
    css=[n for n in frozen['files'] if n.startswith('src/') and n.endswith('.css')]
    assert all(digest(ROOT/'desktop'/n)==frozen['files'][n] for n in css)
    def connect(name):
        c=sqlite3.connect((directory/name).as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row;c.execute('pragma query_only=on')
        assert c.execute('pragma integrity_check').fetchone()[0]=='ok';assert not c.execute('pragma foreign_key_check').fetchall();return c
    with connect('management.sqlite3') as con:
        rows={r['id']:dict(r) for r in con.execute("select * from objects where kind like 'configuration:%'")}
        assert len(rows)==18
        for kind,records in readback['records'].items():
            for record in records:
                persisted=rows[record['id']]
                assert persisted['kind']=='configuration:'+kind and str(persisted['revision'])==record['revision']
                assert json.loads(persisted['value'])==record['value'] and record['effective'] is False
        assert sum(len(r) for r in readback['records'].values())==len(rows)
        assert not con.execute("select 1 from objects where kind in ('publication','authorization_request')").fetchone()
        audits=[dict(r) for r in con.execute("select actor,action,result,detail from audit where action='configuration_write'")]
        assert any(r['result']=='revision_conflict' for r in audits) and any(r['result']=='duplicate_identity' for r in audits)
        admin=load(directory/'d14b-employees.json')['admin'];assert all(r['actor']==admin for r in audits)
        commands=con.execute('select actor,operation_id from commands').fetchall();assert len(commands)==len({tuple(r) for r in commands})
    with connect('leads.sqlite3') as con:
        candidates=con.execute('select sales_approval,industry_confirmation,production_confirmation,factory_confirmation from acra_candidates').fetchall()
        assert len(candidates)==7 and all(tuple(r)==('pending','unknown','unknown','unknown') for r in candidates)
    with connect('worker.sqlite3'):
        pass
    assert native['checks']['worker_plans_and_history_unchanged']
    assert all(v==403 for v in load(out/'phase-boundaries-final.json').values())
    tokens=load(directory/'dev-sessions.json')['tokens'].values();binary=artifact.read_bytes();assert not any(t.encode() in binary for t in tokens)
    receipt=load(directory/'supervisor-receipt.json');assert receipt['owned_children_stopped'] and receipt['formal_databases_unchanged'] and receipt['external_http_requests']==0
    return dict(formal_databases_unchanged=True,formal_sha256=before['formal'],template_files_unchanged=len(frozen['files']),screenshots_unchanged=len(frozen['screenshots']),
        original_css_unchanged=len(css),sqlite_integrity='ok',foreign_key_errors=0,persisted_configurations=len(rows),typed_kinds=len(readback['records']),
        ui_and_database_values_match=True,configuration_audit_records=len(audits),unique_commands=len(commands),publication_objects=0,authorization_requests=0,
        historical_candidates=7,sales_and_review_unchanged=True,worker_plans_and_history_unchanged=True,tokens_absent_from_exe=True,
        exe_sha256=digest(artifact),external_provider_requests=0,owned_children_stopped=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--directory',type=Path,required=True)
    print(json.dumps(verify(parser.parse_args().directory),ensure_ascii=False,indent=2))
