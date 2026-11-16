"""One additional native-memory gate check, not a benchmark repetition."""
import json
from pathlib import Path
import duckdb
import validate as v
c=duckdb.connect(':memory:',config={'threads':1,'memory_limit':'1KB','max_temp_directory_size':'0B','autoload_known_extensions':False,'autoinstall_known_extensions':False})
try:
 c.execute("SET allowed_directories=['"+str(v.SCRATCH).replace('\\','/')+"']")
 c.execute('SET enable_external_access=false');c.execute('SET enable_geoparquet_conversion=false');c.execute('SET lock_configuration=true')
 try:
  c.execute('SELECT id,country FROM read_parquet(?) ORDER BY id LIMIT 1000',[str(v.SAMPLE)]).fetchall()
  result={'id':'R1-17','status':'FAIL','error':'expected_memory_limit_rejection_not_observed'}
 except duckdb.OutOfMemoryException as exc:
  result={'id':'R1-17','status':'PASS','memory_limit':'1KB','disk_spill':'0B','actual_error':str(exc),'no_business_store':True}
finally:c.close()
p=v.BASE/'resource-probe.json'
if p.exists():raise RuntimeError('evidence_exists')
p.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8');print(json.dumps(result))
if result['status']!='PASS':raise SystemExit(1)
