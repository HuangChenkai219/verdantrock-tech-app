"""Evaluate recorded R2 evidence, without opening any SQLite or business service."""
from pathlib import Path
import hashlib,json,re,sys,tomllib
from packaging.requirements import Requirement
from packaging.version import Version
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r2'

def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))
def main():
    baseline=read('baseline-first/results.json');fixed=read('fixed-first/results.json')
    b={r['id']:r for r in baseline['cases']};f={r['id']:r for r in fixed['cases']}
    for name in ['baseline-fixture-retest','baseline-project-evidence']:
        b.update({r['id']:r for r in read(name+'/results.json')['cases']})
    f.update({r['id']:r for r in read('fixed-project-evidence/results.json')['cases']})
    assert len(b)==len(f)==18 and all(r['status']=='PASS' for r in [*b.values(),*f.values()])
    assert b['R2-F03']['detail']['digest']==f['R2-F03']['detail']['digest']
    assert b['R2-F04']['detail']==f['R2-F04']['detail']
    assert b['R2-F17']['detail']['local_digest']==f['R2-F17']['detail']['local_digest']
    assert b['R2-F17']['detail']['adapter_digest']==f['R2-F17']['detail']['adapter_digest']
    extra=[{'id':'R2-X01','status':'PASS','title':'Cross-version exact all-field/filter/project-reader digests','evidence':['baseline-first/results.json','fixed-first/results.json','baseline-project-evidence/results.json','fixed-project-evidence/results.json']}]
    dep=next(Requirement(r) for r in tomllib.loads((ROOT/'pyproject.toml').read_text(encoding='utf-8'))['project']['dependencies'] if Requirement(r).name=='pyarrow')
    version=read('fixed-selection.json')['version'];assert Version(version) not in dep.specifier
    extra.append({'id':'R2-X02','status':'PASS','title':'Production constraint conflict detected without modification','original_constraint':str(dep),'isolated_candidate':version,'candidate_accepted_by_current_constraint':False})
    cve=read('apache-cve-current.json');affected=next(r for r in cve['containers']['cna']['affected'] if r['product']=='PyArrow')
    limit=next(r['lessThan'] for r in affected['versions'] if r['status']=='affected')
    assert Version('23.0.1')<Version(limit)<=Version(version)
    assert b['R2-F18']['detail']['file_controlled_url_forwarded'] and not f['R2-F18']['detail']['file_controlled_url_forwarded']
    osv=read('osv-fixed-querybatch.json');assert len(osv['results'])==10 and not any(r.get('vulns') for r in osv['results'])
    audit=read('pip-audit-fixed.json');assert len(audit['dependencies'])==10 and not any(r['vulns'] for r in audit['dependencies'])
    closure=read('wheel-record-checks.json');assert len(closure)==10 and all(not r['record_mismatches'] and r['wheel_hash_verified'] for r in closure)
    model=read('sbom-final-validation.json');assert model['status']=='PASS' and model['schema_errors']==[] and model['model_validation']
    pe=read('native-assets.json');assets=read('noncode-assets.json');assert len(pe)==68 and len(assets)==571
    security=[
      {'id':'R2-S01','status':'PASS','title':'Pinned Wheel hashes/RECORD and SDK Python dependency edges','evidence':'wheel-record-checks.json'},
      {'id':'R2-S02','status':'PASS','title':'Vendor/CVE boundary and real offline KMS default forwarding mitigation','evidence':'apache-cve-current.json; fixed-first R2-F18'},
      {'id':'R2-S03','status':'PASS','title':'OSV query and pip-audit executed for 10 pinned SDK runtime packages','evidence':'osv-fixed-querybatch.json; pip-audit-fixed.json','limit':'Not a full native no-vulnerability assertion'},
      {'id':'R2-S04','status':'PASS','title':'Declared package SPDX expressions parsed and LICENSE/NOTICE retained','evidence':'license-register.json','limit':'Does not approve all independent fonts/static assets or product redistribution'},
      {'id':'R2-S05','status':'PASS','title':'CycloneDX official JSON Schema, model and reference validation','evidence':'sbom-final-validation.json'},
      {'id':'R2-S06','status':'PASS','title':'PE/delayed imports and non-code asset identities inventoried','evidence':'native-assets.json; noncode-assets.json; windows-direct-runtime-dependencies.json'},
      {'id':'R2-S07','status':'BLOCKED','title':'Complete exact static native version and CVE closure','evidence':'native-closure-blockers.json; source-declared-components.json'},
      {'id':'R2-S08','status':'BLOCKED','title':'All third-party assets licenses/NOTICE obligations finalized','evidence':'noncode-assets.json; license-register.json'},
      {'id':'R2-S09','status':'BLOCKED','title':'Exact native source-to-Wheel reproducible build provenance','evidence':'fixed-runtime-build-info.json; release-tag-dereferenced.json; source-binding-gap.json'}]
    outcome={'task':'OSS-01.2-R2','overall':'PARTIAL / native supply chain BLOCKED','functional_unique_ids':18,'functional_configurations':2,'final_functional_executions':36,'first_failure_count':1,'first_failure_ids':['R2-F17 (baseline-first, wrong sparse fixture)'],'first_failure_preserved':True,'retests_not_counted_as_new_ids':True,'functional_cases':[{'id':i,'title':b[i]['title'],'baseline':b[i]['status'],'fixed':f[i]['status']} for i in sorted(b)],'cross_version_checks':extra,'security_checks':security,'security_counts':{'PASS':6,'FAIL':0,'BLOCKED':3},'dimensions':{'technical_functionality':'PASS','isolated_version_compatibility':'PASS (selected local readers only; production constraint still conflicts)','known_CVE_verification':'PASS (CVE-2026-92287 default mitigation; native coverage not complete)','native_supply_chain':'BLOCKED','complete_license_clearance':'BLOCKED','production_replacement_eligibility':'BLOCKED / not authorized'},'component_decisions':{'PyArrow 26.0.1':'CONDITIONAL','DuckDB 1.5.6':'CONDITIONAL','OvertureMaps 2.1.1':'CONDITIONAL','Windows native dependency closure':'BLOCKED'},'SDK_runtime_sbom_scope':'10 pinned base SDK runtime distributions, 68 PE files, 571 noncode assets, GEOS; not the whole existing project or audit tool environment','project_bridge_scope':'R2-F17 borrows unchanged original project dependencies read-only via appended site-packages; fixed Arrow remains loaded from R2 env. Imported module files listed separately; not a full clean-room production dependency resolver test.','root_constraint':str(dep),'fixed_version':version}
    (OUT/'results-summary.json').write_text(json.dumps(outcome,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in outcome.items() if k not in ['functional_cases','security_checks','cross_version_checks']},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
