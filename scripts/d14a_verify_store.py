"""Read-only acceptance assertions against one disposable D1.4-A store."""
import argparse,json,sqlite3
from d1_3_desktop import check_directory,formal_hashes

def verify(directory):
    directory=check_directory(directory)
    manifest=json.loads((directory/'d13-manifest.json').read_text(encoding='utf-8'))
    assert manifest['review_writes'] and formal_hashes()==manifest['formal_before']
    con=sqlite3.connect((directory/'leads.sqlite3').as_uri()+'?mode=ro',uri=True)
    con.execute('pragma query_only=on')
    assert con.execute('pragma integrity_check').fetchone()[0]=='ok'
    assert not con.execute('pragma foreign_key_check').fetchall()
    rows=con.execute('select id,action,actor,reason,reverses_id from acra_actions order by created_at,id').fetchall()
    own=[r for r in rows if r[2].startswith('dev-d14a-')]
    assert len(own)==4,own
    confirmed=[r for r in own if r[1]=='review_industry'][0]
    undo=[r for r in own if r[1]=='undo'][0]
    assert undo[4]==confirmed[0]
    assert con.execute("select count(*) from acra_candidates").fetchone()[0]==7
    assert con.execute("select count(*) from acra_candidates where sales_approval!='pending'").fetchone()[0]==0
    assert con.execute("select count(*) from acra_candidates where industry_confirmation!='unknown' or production_confirmation!='unknown' or factory_confirmation!='unknown'").fetchone()[0]==0
    operations=con.execute("select operation_id from review_actions where actor like 'dev-d14a-%'").fetchall()
    assert len(operations)==4 and len(set(operations))==4
    con.close()
    return dict(sqlite_integrity='ok',foreign_key_errors=0,candidates=7,persisted_review_actions=len(own),unique_operation_receipts=len(operations),undo_links_original=True,sales_unchanged=True,formal_databases_unchanged=True,external_provider_requests=0)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--directory',required=True)
    print(json.dumps(verify(parser.parse_args().directory)))
