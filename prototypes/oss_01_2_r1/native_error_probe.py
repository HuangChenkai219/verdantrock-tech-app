"""R1-18: native DuckDB errors, bypassing Arrow metadata preflight only here."""
import hashlib,json
import duckdb
import validate as v
path=v.SCRATCH/'maintenance-final/corrupt.parquet'
assert path.is_file()
c=v.connection();errors=[]
try:
 healthy=c.execute('SELECT count(*) FROM read_parquet(?)',[str(v.SAMPLE)]).fetchone()[0]
 assert healthy==11553
 for label,query,file in [('corrupt','SELECT * FROM read_parquet(?)',path),
                          ('missing','SELECT "missing_required_field" FROM read_parquet(?)',v.SAMPLE)]:
  try:c.execute(query,[str(file)]).fetchall()
  except duckdb.Error as exc:errors.append({'case':label,'error_type':type(exc).__name__,'message':str(exc),'native_duckdb_error':True})
 assert len(errors)==2
finally:c.close()
result={'id':'R1-18','status':'PASS','healthy_control_rows':healthy,'native_errors':errors,
        'schema_preflight':'No pq.read_schema or wrapper ValueError used in these two error paths',
        'input_sha256':hashlib.sha256(v.SAMPLE.read_bytes()).hexdigest(),
        'network_measurement':{'python_denials_enforced':True,'native_or_whole_machine_capture':False}}
p=v.BASE/'native-error-probe.json'
if p.exists():raise RuntimeError('evidence_exists')
p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8');print(json.dumps(result,ensure_ascii=False))
