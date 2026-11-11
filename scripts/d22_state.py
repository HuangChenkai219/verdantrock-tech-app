"""Read-only D22 evidence; no identity claims or business actions."""
from pathlib import Path
import hashlib,json,sqlite3,sys,urllib.request
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from d22_windows import WORKSPACE,EXE,WORKSPACE_ID
from d22_environment import code_sha,POLICY
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.management.owner_runtime import load_host_binding,sign_control


def main():
    with sqlite3.connect((WORKSPACE/'management.sqlite3').as_uri()+'?mode=ro',uri=True) as con:
        counts=dict(con.execute('SELECT kind,count(*) FROM objects GROUP BY kind').fetchall())
        row=con.execute("SELECT revision,value FROM objects WHERE id=?",('7a19d2d5-013a-4d61-9885-bc42ddd7bda4',)).fetchone()
        value=json.loads(row[1]);p=value['payload']
        receipt=dict(pending_id='7a19d2d5-013a-4d61-9885-bc42ddd7bda4',revision=str(row[0]),
            classification=p['metadata']['classification'],synthetic=p['synthetic'],bytes=p['bytes'],file_sha256=p['file_sha256'],
            projection_sha256=p['projection_sha256'],pending_sha256=value['sha256'],integrity_valid=fingerprint(p)==value['sha256'],
            statistics=p['statistics'],source_version=p['source_version'],retention_until=p['retention_until'])
    with sqlite3.connect((WORKSPACE/'leads.sqlite3').as_uri()+'?mode=ro',uri=True) as con:
        candidates=con.execute('SELECT count(*) FROM acra_candidates').fetchone()[0]
        ingress=bool(con.execute("SELECT 1 FROM sqlite_master WHERE name='business_ingress_meta'").fetchone())
    config=json.loads((WORKSPACE/'desktop-connection.json').read_text('utf-8'))
    body=b'{"operation":"status"}';binding=load_host_binding(WORKSPACE)
    request=urllib.request.Request('http://127.0.0.1:'+str(config['port'])+'/v1/owner/control',data=body,
        headers={'Content-Type':'application/json','X-Owner-Host-Signature':sign_control(binding,body)},method='POST')
    # Fixed signed read-only operation; no challenge, credential proof or action.
    with urllib.request.urlopen(request,timeout=10) as response:api=json.load(response)['data']
    current=code_sha()
    result=dict(workspace_id=WORKSPACE_ID,workspace_path=str(WORKSPACE),executable=str(EXE),
        executable_sha256=hashlib.sha256(EXE.read_bytes()).hexdigest(),code_sha256=current,
        policy_document_sha256=hashlib.sha256(POLICY.read_bytes()).hexdigest(),api_status=api,
        runtime_code_current=api['policy_document']['code_sha256']==current,receipt=receipt,
        owner_enrolled=counts.get('owner_identity',0)>0,policy_activated=counts.get('owner_policy',0)>0,
        decisions=counts.get('owner_decision',0),migrated_subjects=counts.get('owner_csv_subject',0),
        actual_seals=counts.get('acra_observation_seal',0),target_candidates=candidates,target_ingress_initialized=ingress,
        worker_business_commits=0 if not ingress else None,external_requests=0,native_interaction_verified=False,
        native_interaction_blocker='computer_use_app_approval_timed_out',production_authorized=False)
    out=ROOT/'desktop/evidence/d22/actual-state.json';out.write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps({k:result[k] for k in ('runtime_code_current','owner_enrolled','policy_activated','decisions','actual_seals','target_candidates')},ensure_ascii=False))


if __name__=='__main__':main()
