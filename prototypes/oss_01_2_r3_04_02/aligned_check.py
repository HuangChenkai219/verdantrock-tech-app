"""One targeted check after review: make all supported limits explicit.

Does not rerun the earlier functional suite or claim B supports missing caps.
"""
import inspect
import json
from pathlib import Path
from integration import ROOT,OUT,EVENTS,SMALL,COLS,locator,table_b,table_c,digest
from verdantrock_leads.multi_source.overture_controlled.local_locator import select_local_records

bbox=(-180,-90,180,90)
budget=128*1024*1024
a=locator(SMALL,bbox=bbox)['records']
b=table_b(SMALL,bbox).select(COLS).to_pylist()
c=table_c(SMALL,bbox,COLS,batch_size=1,max_raw_records=1000,max_decoded_bytes=budget).to_pylist()
assert a==b==c and len(a)==512 and not EVENTS
original_defaults={k:str(v.default) for k,v in inspect.signature(select_local_records).parameters.items() if v.default is not inspect.Parameter.empty}
result=dict(id='INT-19',status='PASS',rows=512,digest=digest(a),original_production_defaults=original_defaults,
    parameters=dict(
      A=dict(bbox=bbox,columns=COLS,batch_size=1,max_output_records=1000,max_source_scanned=10000,
             max_bytes=2097152,max_decoded_bytes=budget,predecode_expansion_bound=True,atomic=True),
      B=dict(bbox=bbox,columns='ALL; comparison selects common columns after read',batch_size='upstream default',
             spatial_boundary='strict',max_records='UNSUPPORTED',max_decoded_bytes='UNSUPPORTED',atomic=False),
      C=dict(bbox=bbox,columns=COLS,batch_size=1,max_raw_records=1000,max_decoded_bytes=budget,
             spatial_boundary='inclusive',source_scan_cap='NOT EQUIVALENT',predecode_expansion_bound=False,atomic=False)),
    parity='Same nominal 512 selected values at aligned supported A/C call limits. Not a claim of equivalent admission, scan cap or error semantics.',
    note='128MiB is an explicit allowed test argument; original default4MiB and all production code/config remain unchanged. Earlier measured C runs used default1,000,000 rows and must not be relabelled as this aligned run.',
    guard_events=EVENTS)
p=OUT/'aligned-parameters-check.json'
assert not p.exists();p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(dict(id=result['id'],status=result['status'],rows=512,original_default_decode_bytes=original_defaults['max_decoded_bytes'])))
