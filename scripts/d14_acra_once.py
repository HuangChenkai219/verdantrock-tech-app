"""Default is read-only status. Execution requires separately installed approvals."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from verdantrock_leads.lead_collection.acra_capture_host import execute,status,child

if __name__=='__main__':
    if sys.argv[1:]==['--child']:child(sys.stdin.read(129).strip())
    elif sys.argv[1:]==['--execute']:print(json.dumps(execute()))
    elif not sys.argv[1:] or sys.argv[1:]==['--status']:print(json.dumps(status()))
    else:raise SystemExit('fixed_operation_only')
