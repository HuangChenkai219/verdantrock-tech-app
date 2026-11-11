"""Read only current D20 workspace; never issue Owner claims or decisions."""
from pathlib import Path
import sqlite3, json
ROOT=Path(__file__).resolve().parents[1]
WORKSPACE=ROOT/'data/test_tmp/d1_3_d5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1'
with sqlite3.connect((WORKSPACE/'management.sqlite3').as_uri()+'?mode=ro',uri=True) as con:
    rows=con.execute("SELECT id,kind,revision,value FROM objects WHERE kind LIKE 'configuration:%'").fetchall()
    print(json.dumps([dict(id=i,kind=k,revision=str(r),value=json.loads(v)) for i,k,r,v in rows],ensure_ascii=False))
