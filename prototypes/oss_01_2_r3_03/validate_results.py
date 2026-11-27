"""Independent consistency and boundary checks; not legal certification or runtime tests."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_03';load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
def main():
    out=[]
    def check(i,description,value):out.append({'id':'L03-C%02d'%i,'description':description,'status':'PASS' if value else 'FAIL'})
    b=load(OUT/'baseline.json');inv=load(OUT/'third-party-asset-inventory.json')['assets'];matrix=load(OUT/'license-risk-matrix-final.json');dec=load(OUT/'asset-license-decisions-final.json')['decisions']
    site=ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed/Lib/site-packages';groups=defaultdict(list)
    for x in inv:groups[x['sha256']].append(x['path'])
    check(1,'All571 original paths/owners/hashes retained, including569 content groups',len(inv)==571 and dict(groups)==b['content_groups'] and all(hashlib.sha256((site/x['path']).read_bytes()).hexdigest()==x['sha256'] for x in inv))
    check(2,'All assets have same official tag Git-blob match without inferring all licences',all(x['official_commit']=='e7590f2b80a403db9605750df8a51198759757ee' and x['official_exact_content_paths'] for x in inv))
    check(3,'Final asset decisions total571 with9PASS/51CONDITIONAL/511UNKNOWN',Counter(x['status'] for x in dec)=={'PASS':9,'CONDITIONAL':51,'UNKNOWN':511} and len({x['path'] for x in dec})==571)
    check(4,'Nine asset passes require explicit WTFPLv2 file grant, not packageMIT',all('Do What The Fuck You Want To Public License, Version 2' in ' '.join(next(a for a in inv if a['path']==x['path'])['comment_header']) for x in dec if x['status']=='PASS'))
    check(5,'12 ZIP-wrapped TLF retained as original assets; inner data not counted as new assets',sum(bool(x['nested_container']) for x in inv)==12 and all(x['nested_container']['scope'].startswith('memory-only') for x in inv if x['nested_container']))
    native=load(OUT/'native-component-license-register.json')['files'];check(6,'34 target PE, two separately blocked MSVC records, no bundle-wide Apache inference',len(native)==34 and sum(x['risk_status']=='BLOCKED' for x in native)==2)
    candidates=[x for x in matrix['rows'] if x['id'].startswith('static-candidate:')];check(7,'All47 source defaults processed but zero actual dependencies promoted',len(candidates)==47 and all(x['version']=='UNKNOWN' and x['license']=='UNKNOWN' and x['actual_dependency_confirmed'] is False for x in candidates))
    li=load(OUT/'license-inventory.json');check(8,'35 exact packaged licence evidence hashes still valid',li['license_files']==35 and all(hashlib.sha256((ROOT/e['evidence']).read_bytes()).hexdigest()==e['sha256'] for x in li['packages'] for e in x['evidence']))
    check(9,'Every mixed-granularity risk row has unique identity and required obligation fields',len(matrix['rows'])==668 and len({x['id'] for x in matrix['rows']})==668 and all(all(k in x for k in ['component','version','file_paths','sha256','license','evidence','obligations','remediation_recommendation']) for x in matrix['rows']))
    profiles=load(OUT/'license-obligations.json')['profiles'];check(10,'MPL/LGPL/GCC exception and commercial permissions not equated with fulfilled source obligations',all(x in profiles for x in ['MPL-2.0','LGPL-2.1','GPL-3.0-or-later WITH GCC-exception-3.1']) and all(x['current_fulfilment'].startswith('NOT VERIFIED') for x in matrix['rows']))
    check(11,'First plaintext parser failure and first decisions retained with independent final review',load(OUT/'scan-assets-first-failure.json')['exit_code']==1 and len(load(OUT/'manual-review-amendments.json')['amendments'])==3 and (OUT/'license-risk-matrix.json').exists())
    bom=ROOT/'docs/acceptance/oss/OSS-01.2-R2_SBOM.cdx.json';check(12,'Original650-component SBOM byte-identical; final distribution remains blocked',len(load(bom)['components'])==650 and hashlib.sha256(bom.read_bytes()).hexdigest()==b['files'][bom.relative_to(ROOT).as_posix()] and matrix['final_commercial_distribution']=='BLOCKED')
    result={'task':'OSS-01.2-R3-03','kind':'saved-evidence boundary/consistency checks, not legal approval or runtime tests','unique_checks':12,'pass':sum(x['status']=='PASS' for x in out),'fail':sum(x['status']=='FAIL' for x in out),'checks':out}
    p=OUT/'validation-first.json'
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,ensure_ascii=False));raise SystemExit(bool(result['fail']))
if __name__=='__main__':main()
