"""Independent saved-evidence assertions, not functional/exploit tests."""
from pathlib import Path
import hashlib,json,struct

ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02'
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))

def main():
    records=[]
    def check(key,description,value):records.append({'id':key,'description':description,'status':'PASS' if value else 'FAIL'})
    m=load(OUT/'pe-membership.json');a=load(OUT/'environment-pe-attribution.json');meta=load(OUT/'pe-metadata.json')
    check('N02-C01','68 historical files attributed separately; only34 members belong to target Wheel',
          m['historical_count']==68 and m['confirmed_installed_target_pe']==34 and m['target_pe_members']==34
          and not m['historical_mismatches'] and not m['unaccounted_target_members'] and a['direct_members']==63 and a['generated_entries']==5)
    fields={'file','name','sha256','bytes','pe_type','machine','architecture','version_resource','linker_version','imports','delay_imports','exports_count','pdb_codeview'}
    check('N02-C02','All68 metadata entries include explicit nullable version data and x64 identity',len(meta)==68 and all(fields<=x.keys() and x['architecture']=='x64' for x in meta))
    rea=load(OUT/'rea-arrow-resources.json')['structuredContent']['normalized_result']
    arrow=next(x for x in meta if x['name']=='arrow.dll')
    check('N02-C03','Independent REA and pefile observations identify same Arrow DLL bytes',rea['artifact']['sha256']==arrow['sha256'] and rea['artifact']['bytes']==arrow['bytes'] and rea['machine']==int(arrow['machine'],16))
    graph=load(OUT/'continued/recursive-dependency-graph.json');nodes={n['id']:n for n in graph['physical_nodes']};roots=set(graph['roots'])
    check('N02-C04','All34 Wheel roots retained and bundled MSVC correctly attributed',len(roots)==34 and roots<=nodes.keys()
          and all(nodes[x]['category']=='A_WHEEL_INTERNAL' for x in roots)
          and len(load(OUT/'classification-review.json')['corrections'])==2)
    deps=load(OUT/'native-dependencies.json')
    check('N02-C05','All45 direct import names have users, categories and honest resolution status',deps['direct_names']==45
          and all(x['users'] and x['categories'] and x['status'] in {'CONDITIONAL','BLOCKED'} for x in deps['dependencies']))
    static=load(OUT/'static-components.json')
    check('N02-C06','47 source defaults do not become actual static binary versions',static['source_default_count']==47
          and all(x['actual_version'] is None and x['confidence']=='UNKNOWN' for x in static['components'][:47]))
    hints=[x for x in load(OUT/'binary-component-fingerprints.json') if 'text' in x]
    checks=[]
    for x in hints:
        raw=Path(x['file']).read_bytes();encoded=x['text'].encode('ascii')
        checks.append(hashlib.sha256(raw).hexdigest()==x['sha256'] and raw[x['file_offset']:x['file_offset']+len(encoded)]==encoded)
    check('N02-C07','Two version hints reproducible at recorded offsets, remain strong inference',len(hints)==2 and all(checks)
          and all(x['confidence']=='STRONG_INFERENCE' for x in hints))
    api=load(OUT/'continued/apiset-resolution.json')
    check('N02-C08','API-set host file hash verified; unsupported exact contracts remain unknown',hashlib.sha256(Path(api['schema']['path']).read_bytes()).hexdigest()==api['schema']['sha256']
          and any(x['confidence']=='UNKNOWN' for x in api['used_contracts'].values())
          and graph['unresolved_frontier'] and len(nodes)==320)
    cv=load(OUT/'cve-applicability.json');byid={x['cve']:x for x in cv['targeted_cves']}
    check('N02-C09','CVE outcomes preserve platform exclusion and unresolved effective-version conditions',len(byid)==4
          and byid['CVE-2026-31789']['status']=='NOT AFFECTED' and byid['CVE-2026-111497']['status']=='CONDITIONAL'
          and byid['CVE-2026-95691']['status']=='UNKNOWN' and all(x['runtime_exploit_test']=='NOT RUN' for x in byid.values()))
    kev=load(OUT/'public/cisa-kev.body');ids={x['cveID'] for x in kev['vulnerabilities']}
    check('N02-C10','KEV membership taken from actual snapshot, not inferred from severity',all(x['cisa_kev']['present']==(x['cve'] in ids) for x in byid.values()))
    runtime=load(OUT/'runtime-compatibility-risk.json')
    check('N02-C11','Runtime ambiguity and older candidates are not hidden by past success',runtime['actual_loaded_choice'].startswith('UNKNOWN')
          and runtime['python_directory_vcruntime_versions']==['14.42.34438.0'] and runtime['system32_vcruntime_versions']==['14.44.35211.0'])
    bom=ROOT/'docs/acceptance/oss/OSS-01.2-R2_SBOM.cdx.json';base=load(OUT/'baseline.json')
    check('N02-C12','Historical650-component SBOM not overwritten',len(load(bom)['components'])==650
          and hashlib.sha256(bom.read_bytes()).hexdigest()==base['files'][bom.relative_to(ROOT).as_posix()])
    summary={'task':'OSS-01.2-R3-02','kind':'12 saved-evidence consistency assertions, not feature or exploit tests',
             'unique_ids':len(records),'pass':sum(x['status']=='PASS' for x in records),'fail':sum(x['status']=='FAIL' for x in records),'records':records}
    p=OUT/'validation-first.json'
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(summary,ensure_ascii=False))
    raise SystemExit(bool(summary['fail']))

if __name__=='__main__':main()
