"""Fixed local SELECT only, Python 3.12 isolated cached DuckDB. No extensions."""
import json
import sys
import time
import duckdb
from readers import safe_path,validate_bbox,offline_guard,peak_memory,GUARD_EVENTS

def scan(request):
    path=safe_path(request['path']);w,s,e,n=validate_bbox(request['bbox'])
    columns=request.get('columns',['id','names','bbox'])
    allowed={'id','version','names','basic_category','taxonomy','confidence','websites','emails','phones','addresses','sources','bbox','operating_status'}
    if not columns or set(columns)-allowed:raise ValueError('column_scope')
    conn=duckdb.connect(':memory:',config={'threads':1,'memory_limit':request.get('memory_limit','64MB'),
        'autoload_known_extensions':False,'autoinstall_known_extensions':False,'max_temp_directory_size':'0B'})
    try:
        # These are initialization-only SETs; no scan occurs before the guard.
        directory=str(path.parent).replace("'","''").replace('\\','/')
        conn.execute(f"SET allowed_directories = ['{directory}']")
        conn.execute('SET enable_external_access = false')
        conn.execute('SET lock_configuration = true')
        limit=request.get('limit',1000)
        # One explicit file, ordered physical row number preserves reference LIMIT semantics.
        query=f"SELECT {','.join(chr(34)+c+chr(34) for c in columns)} FROM read_parquet(?, file_row_number=true) WHERE bbox.xmin<=? AND bbox.xmax>=? AND bbox.ymin<=? AND bbox.ymax>=? ORDER BY file_row_number LIMIT ?"
        cursor=conn.execute(query,[str(path),e,w,n,s,limit+1])
        rows=[dict(zip(columns,row)) for row in cursor.fetchall()]
        if len(rows)>limit:
            if request.get('truncate'):rows=rows[:limit]
            else:raise ValueError('record_limit')
        settings=dict(conn.execute("SELECT name,value FROM duckdb_settings() WHERE name IN ('threads','memory_limit','enable_external_access','autoload_known_extensions','autoinstall_known_extensions','max_temp_directory_size','lock_configuration')").fetchall())
        # Prove native external reads denied by configuration, without sending HTTP:
        external_blocked=False
        try:conn.execute("SELECT * FROM read_parquet('https://example.invalid/no.parquet')")
        except duckdb.Error as exc:
            if 'disabled' not in str(exc).lower() and 'permission' not in str(exc).lower():raise
            external_blocked=True
        assert external_blocked
        return rows,settings
    finally:conn.close()

if __name__=='__main__':
    request=json.loads(sys.argv[1]);offline_guard();start=time.perf_counter()
    try:
        rows,settings=scan(request)
        result={'rows':rows,'scan_seconds':time.perf_counter()-start,'settings':settings}
    except Exception as exc:
        result={'error':type(exc).__name__+':'+str(exc),'scan_seconds':time.perf_counter()-start}
    result.update(memory=peak_memory(),python=sys.version,duckdb=duckdb.__version__,guard_events=GUARD_EVENTS)
    print(json.dumps(result,ensure_ascii=False));sys.exit(1 if 'error' in result else 0)
