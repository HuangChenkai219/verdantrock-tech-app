"""Build evidence projections from real runs and pinned source; no runtime tests."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_04_02'
def load(p):return json.loads((OUT/p).read_text('utf-8'))
def dump(p,obj):(OUT/p).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def functions(p):
    text=p.read_text('utf-8');lines=text.splitlines();result={}
    for node in ast.parse(text).body:
        if not isinstance(node,(ast.FunctionDef,ast.ClassDef)):continue
        start=min([node.lineno]+[x.lineno for x in node.decorator_list])
        segment='\n'.join(lines[start-1:node.end_lineno])+'\n'
        doc=ast.get_docstring(node)
        doclines=set()
        if doc and isinstance(node.body[0],ast.Expr):doclines=set(range(node.body[0].lineno,node.body[0].end_lineno+1))
        result[node.name]=dict(name=node.name,start_line=start,end_line=node.end_lineno,
            physical_lines=node.end_lineno-start+1,
            code_lines_excluding_blank_comment_docstring=sum(bool(lines[i-1].strip()) and not lines[i-1].lstrip().startswith('#') and i not in doclines for i in range(start,node.end_lineno+1)),
            text_segment_sha256=hashlib.sha256(segment.encode()).hexdigest())
    return result

def main():
    tree=load('upstream/tree.json')['response']['tree']
    sources=[]
    for name in ['overturemaps/core.py','overturemaps/writers.py','overturemaps/models.py','LICENSE','pyproject.toml']:
        p=HERE/'upstream'/('LICENSE.txt' if name=='LICENSE' else name)
        entry=next(x for x in tree if x['path']==name)
        sources.append(dict(upstream_path=name,local_path=p.relative_to(ROOT).as_posix(),sha256=sha(p),bytes=p.stat().st_size,
            git_blob_sha1=entry['sha'],url=f'https://github.com/OvertureMaps/overturemaps-py/blob/3e693010468962c7cac6246904117fd2b42f6a0e/{name}',
            purpose='Pinned reference; only selected function ASTs execute, no CLI/HTTP/module-level imports',
            full_copy_unmodified=True))
    core=functions(HERE/'upstream/overturemaps/core.py');writers=functions(HERE/'upstream/overturemaps/writers.py')
    models=functions(HERE/'upstream/overturemaps/models.py');ports=functions(HERE/'reused.py')
    bindings=[
       ('geoarrow_schema_adapter','overturemaps/core.py',core['geoarrow_schema_adapter'],'Preserve existing field metadata; require a named binary WKB field'),
       ('geoparquet_output_schema','overturemaps/writers.py',writers['get_writer'],'Only GeoParquet metadata branch; no format selector, CLI, GeoJSON, tqdm or orjson'),
       ('bbox_filter','overturemaps/core.py',core['_prepare_query'],'Only bbox expression structure; inclusive mode retains project semantics; validate finite ranges'),
       ('local_reader','overturemaps/core.py',core['_record_batch_reader_from_dataset'],'Explicit local Dataset, columns, batch/readahead, byte and raw-row limits; propagate errors rather than return None')]
    register=dict(schema_version='1.0',task='OSS-01.2-R3-04-02',repository='https://github.com/OvertureMaps/overturemaps-py',
      tag='v2.1.1',commit='3e693010468962c7cac6246904117fd2b42f6a0e',
      tag_evidence='upstream/tag.json',tree_evidence='upstream/tree.json',
      source_version_note='Tag source pyproject has 0.0.0 placeholder; frozen installed 2.1.1 core/models/writers are byte-identical to this commit. Do not infer version from placeholder.',
      license=dict(spdx='MIT',copyright='Copyright (c) 2024 Overture Maps',path=sources[3]['local_path'],sha256=sources[3]['sha256'],
        obligations='Retain applicable copyright and full licence with copies/substantial portions; record modifications. No rights to independent data/assets inferred.',
        scope='Only the actually copied source files, not pyfiglet fonts, data licences, or whole native dependencies'),
      sources=sources,ported_functions=[dict(local_function=name,local_file='prototypes/oss_01_2_r3_04_02/reused.py',local=ports[name],
        upstream_file=upstream,upstream_function=original,modification=note,modified_by='VerdantRock',modified_on='2026-11-17') for name,upstream,original,note in bindings],
      B_exact_functions=[dict(upstream_file='overturemaps/core.py',**core[name]) for name in [
        '_coerce_bbox','_prepare_query','_dataset_path','record_batch_reader','_record_batch_reader_from_dataset','geoarrow_schema_adapter']]+[
        dict(upstream_file='overturemaps/writers.py',**writers['get_writer']),dict(upstream_file='overturemaps/models.py',**models['BBox'])],
      B_loader_seams='Local dataset resolver and denied STAC/latest-release path only; function ASTs unchanged',
      new_dependencies=[],production_files_modified=[],fonts_or_cli_copied=False,
      lines_note='Upstream function ranges include docstrings and unselected branches. They are not all newly ported lines; no reuse-percent or proven deleted-line claim.')
    dump('source-reuse-register.json',register)
    units=load('runs/retest-03/unit-results.json')['cases'];cases=load('runs/retest-03/integration-results.json')['cases']
    compat=load('arrow23-compatibility.json')
    life=load('runs/retest-03/controlled-read-exit.json');run=load('runs/retest-03/run-summary.json')
    life_ok=next(x for x in run['records'] if x['label']=='controlled-exit')['exit_code']==73
    reopened=next(x for x in run['records'] if x['label']=='reopen-after-exit')
    life_ok=life_ok and reopened['status']=='PASS' and reopened['measurement']['rows']==11553
    unique=units+cases+[load('aligned-parameters-check.json')]+[dict(id='LIFE-01',status='PASS' if life_ok else 'FAIL',
          evidence='runs/retest-03/controlled-read-exit.json and run-summary.json',
          reason='Controlled read-only process exit 73, new process reopens same official sample, 11553 rows')]
    dump('test-summary.json',dict(task='OSS-01.2-R3-04-02',unique_ids=len(unique),
        counts={s:sum(x['status']==s for x in unique) for s in ['PASS','FAIL']},cases=unique,
        arrow23_same_UNIT_ids=dict(count=len(compat['cases']),all_pass=all(x['status']=='PASS' for x in compat['cases']),
                                 counts_as_additional_unique_tests=False),
        performance_repetitions_are_not_unique_tests=True,
        historical_R1_R2_tests_not_counted=True,
        full_production_provider_compatibility='NOT RUN; actual original source was exercised via explicit offline I/O seam',
        complete_Places_schema='NOT RUN; real public sample is administrative divisions',
        Windows_desktop_native_acceptance='NOT RUN; no UI or production integration changes'))
    resource=load('runs/resources-04/run-summary.json')
    dump('performance-resource-report.json',dict(task='OSS-01.2-R3-04-02',environment={k:resource[k] for k in [
        'platform','machine','logical_cpus','physical_memory_bytes','python_candidate','memory_cap_bytes','timeout_seconds']},
        valid_run='runs/resources-04/run-summary.json',measurements=resource['performance'],
        superseded_measurement=dict(run='runs/retest-03/run-summary.json',state='INVALID_MEASUREMENT for reported parent RSS only',
           reason='Windows venv launcher PID (~4.8MiB) was sampled, not the real Python reader; values are preserved, not accepted as worker memory.'),
        methodology='Fresh child per measurement; rotated engine order; 5 small runs / 3 stress runs; scan_seconds includes materialisation and digest, excludes Dataset construction. No forced OS cache flush.',
        reliable_memory='Actual reader GetProcessMemoryInfo PeakWorkingSet; includes imports/materialisation. Parent watches sum of own descendant RSS at 5ms; sampled watchdog, not a hard OS memory bound.',
        comparability='A Dataset / C same projection and requested batch/readahead. B fixed defaults/all columns; A-locator extra admission and pre-decode/atomic semantics. Do not infer replacement speedup from B.',
        conclusions='No measured speed advantage for C over A; official B has batching/projection differences. No broad benchmark or production memory-cap proof.'))
    dump('failure-and-retest-register.json',dict(task='OSS-01.2-R3-04-02',entries=[
      dict(stage='source acquisition',result='WRAPPER ERROR',evidence='Tool conversation and retained successful source captures',
        description='Five GitHub contents responses were already decoded source text, not raw API JSON/base64. Initial wrapper parsing failed; official raw file reads plus tree blob verification then succeeded. No unknown source copied.'),
      dict(stage='TDD red',result='EXPECTED COLLECTION FAILURE',evidence='tdd-red.log',description='Missing reused module before implementation; not twelve independently executed failures.'),
      dict(stage='first-01',result='FAIL',evidence='runs/first-01/',description='14/18 case labels passed, 4 failed during original dependency import; final platform metadata call also hit audit guard. First detailed errors were not durable due harness abort; full stdout/stderr and source snapshot retained, not reconstructed.'),
      dict(stage='diagnostic-02',result='FAIL',evidence='runs/diagnostic-02/',description='Same four cases reproduced with durable per-case records. SQLAlchemy platform.machine lazily queries local hostname; urllib3 attempts loopback IPv6 probe. Both blocked by guard; no external data request.'),
      dict(stage='retest-03',result='PASS functional',evidence='runs/retest-03/',description='Cache real local OS metadata before guard and suppress optional urllib3 IPv6 capability probe at import only. Keep all network/SQLite/write denials and all data assertions. 12 units +18 integration +controlled exit/reopen pass.'),
      dict(stage='resource-03',result='INVALID_MEASUREMENT',evidence='runs/retest-03/run-summary.json',description='Original parent RSS sampled Windows venv redirector. Old values not used as real reader memory.'),
      dict(stage='resources-04',result='PASS measurement',evidence='runs/resources-04/',description='Query actual reader OS PeakWorkingSet and monitor own process tree. 29 rotated performance runs pass without repeating unrelated functional suite.'),
      dict(stage='Arrow23 compatibility',result='PASS',evidence='arrow23-compatibility.json',description='Same twelve unit IDs in existing isolated 23.0.1 baseline; not production environment or extra unique tests.')]))
    dump('reuse-value-assessment.json',dict(task='OSS-01.2-R3-04-02',production_lines_removed=0,
        proven_removable_production_lines=0,source_functions_adapted=len(bindings),exact_B_units=8,
        copied_reference_bytes=sum(x['bytes'] for x in sources),
        adapted_module_physical_lines=len((HERE/'reused.py').read_text('utf-8').splitlines()),
        adapted_function_code_lines=sum(x['code_lines_excluding_blank_comment_docstring'] for x in ports.values()),
        functions=[
          dict(function='PyArrow Dataset scanning',decision='建议直接复用',scope='Already used by current implementation; keep official API, do not create a format decoder',status='PASS'),
          dict(function='Overture public Reader as replacement of current local admission',decision='建议保留原实现',scope='Strict bbox, full projection, no project caps and different NULL/atomic semantics; drop-in criterion not satisfied',status='FAIL for direct replacement'),
          dict(function='Adapted local_reader',decision='暂时不建议采用',scope='No measured speed advantage or proven maintenance decrease; post-decode budget is not original preflight protection',status='CONDITIONAL prototype only'),
          dict(function='GeoParquet output metadata branch',decision='建议复制后修改',scope='Useful only if an approved export/roundtrip requirement exists; stale extents/covering/CRS handling reusable, not current production code removal',status='CONDITIONAL'),
          dict(function='GeoArrow schema adapter',decision='建议复制后修改',scope='Preserve field metadata and validate WKB identity; only needed for an approved Arrow/GeoArrow interop use case',status='CONDITIONAL'),
          dict(function='Network STAC/HTTP retries and CLI/fonts',decision='暂时不建议采用',scope='Outside this task, unnecessary dependency/control plane; not executed or copied as a runnable module',status='NOT RUN')],
        must_retain=['VerifiedRegionalParquet admission and integrity','regional/byte/scan bounds','pre-decode expansion bound',
          'atomic locator error policy','RangeFile whitelist/rights/budget','adapt_overture identity/source/DTO mapping',
          'Worker, UsageLedger, Single Owner, UNKNOWN, BusinessIngress and execution fence'],
        next_phase='No wholesale Reader takeover justified. Only a narrowly approved schema/export helper merits further consideration if product need is confirmed; keep existing read path otherwise.'))
    dump('execution-ledger.json',dict(task='OSS-01.2-R3-04-02',completed_steps=[
        'Read active strategy/plans, actual production source and prior fixture/provenance evidence',
        'Freeze local baseline; official v2.1.1 tag/commit and file blob/SHA verification',
        'Red collection before implementation, then minimal licensed source adaptation and unit green',
        'A/B/C integration, guarded dependency seam diagnostics, independent retest',
        'Repeated resource measures, detection and correction of venv launcher RSS instrumentation',
        'Same new unit IDs on isolated Arrow23, production untouched'],
        rulings=[
          'No new dependency installation; use existing fixed isolated environments',
          'Do not change 2MiB/scan/decode admission to admit full real sample; use explicit common 512-row derived fixture and separately label API-primitive tests',
          'Exact source functions executed via AST allowlist; no network-bearing module top-level/CLI imports',
          'Internal use does not clear old licences/CVEs or authorise production takeover',
          'Legacy relocation verify known to write history is not rerun; protection uses read-only byte checker'],
        next_tasks_started=False,git_commit_or_push=False))
    print(json.dumps(dict(unique=len(unique),pass_count=sum(x['status']=='PASS' for x in unique),
        adapted_functions=len(bindings),adapted_code_lines=sum(x['code_lines_excluding_blank_comment_docstring'] for x in ports.values()))))
if __name__=='__main__':main()
