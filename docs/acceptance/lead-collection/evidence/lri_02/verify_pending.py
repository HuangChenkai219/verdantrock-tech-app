"""Validate existing CSV projection values through pure existing validators only."""
import json, sqlite3
from datetime import datetime, timezone
from audit import ROOT, dump, sha
from verdantrock_leads.lead_collection.acra_csv import _pending_records, validate_registered_asset, processing_sha
from verdantrock_leads.lead_collection.contracts import fingerprint

if __name__=='__main__':
    path=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1/management.sqlite3'
    before=sha(path)
    con=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
    con.execute('PRAGMA query_only=ON')
    row=con.execute("SELECT id,revision,value FROM objects WHERE kind='acra_csv_pending' AND id=?",('7a19d2d5-013a-4d61-9885-bc42ddd7bda4',)).fetchone();con.close()
    value=json.loads(row[2]);payload=value['payload']
    checks=dict(original_payload_sha256=value['sha256']==fingerprint(payload),original_projection_sha256=payload['projection_sha256']==fingerprint(payload['rows']))
    try:
        validate_registered_asset(payload)
        records,grant,config=_pending_records(payload,ROOT/'config')
        checks.update(registered_metadata_matches=True,current_parser_and_rights=True,records=len(records)==3)
        limitation=None
    except (ValueError,RuntimeError) as exc:
        records=[];checks.update(current_parser_and_rights=False);limitation=type(exc).__name__+':'+str(exc)
    after=sha(path)
    if before!=after:raise RuntimeError('Original Management DB changed')
    result=dict(status='PASS' if all(checks.values()) else 'BLOCKED',checks=checks,pending_id=row[0],pending_revision=row[1],
        database=str(path),database_sha256_before=before,database_sha256_after=after,file_sha256=payload['file_sha256'],projection_sha256=payload['projection_sha256'],
        current_processing_sha256=processing_sha(),retention_until=payload['retention_until'],record_count=len(records),source_classification='USER_PROVIDED_REAL',
        source_metadata=payload['metadata'],authorization='BLOCKED: no real Owner identity/policy/decision',raw_complete_csv='UNKNOWN: not located in audited workspace paths',
        actual_requests=0,usage='N/A',production_authorized=False,limitation=limitation,
        proof_limit='Checks integrity, current parser and configured rights consistency; not new source authenticity, legal-currentness, human approval or production admission. No Store, receipt, seal or Worker mutation.')
    dump('csv-pending-verification.json',result)
    print(json.dumps(dict(status=result['status'],checks=checks,record_count=len(records),retention_until=payload['retention_until'],limitation=limitation)),flush=True)
