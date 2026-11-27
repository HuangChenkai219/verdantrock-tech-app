"""Project static observations into component/CVE registers without target execution."""
from pathlib import Path
from collections import Counter
from html.parser import HTMLParser
import hashlib,json,re

ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02';PUB=OUT/'public'
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(name,obj):
    p=OUT/name
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
class Text(HTMLParser):
    def __init__(self):super().__init__();self.parts=[]
    def handle_data(self,data):self.parts.append(data)
def plain(raw):
    p=Text();p.feed(raw);return ' '.join(' '.join(p.parts).split())

def main():
    membership=load(OUT/'pe-membership.json');metadata=load(OUT/'pe-metadata.json');graph=load(OUT/'continued/recursive-dependency-graph.json')
    old=load(OUT/'recursive-dependency-graph.json');old_nodes={x['id']:x for x in old['physical_nodes']};roots=set(graph['roots'])
    corrections=[{'file':x['id'],'before':old_nodes[x['id']]['category'],'after':x['category'],
                  'reason':'Two mangled MSVC DLLs are verified pyarrow.libs Wheel members; ownership follows ZIP membership, with an additional E-runtime role.'}
                  for x in graph['physical_nodes'] if x['id'] in old_nodes and x['category']!=old_nodes[x['id']]['category']]
    write('classification-review.json',{'corrections':corrections,'note':'First/continued graph files retained. continued.summary classification_corrections was empty due shared dictionary mutation in the helper; this independent projection compares the saved original bytes.'})
    target=[x for x in metadata if x['target_wheel_member']];nodes={x['id']:x for x in graph['physical_nodes']}
    direct={}
    for x in target:
        for kind in ['imports','delay_imports']:
            for dep in x[kind]:direct.setdefault(dep['name'].lower(),{'name':dep['name'],'users':[]})['users'].append({'file':x['installed_relative_path'],'kind':kind})
    api=load(OUT/'continued/apiset-resolution.json')['used_contracts']
    for name,row in direct.items():
        matches=[e for e in graph['edges'] if e.get('import','').lower()==name and e['from'] in roots]
        targets=sorted({t for e in matches for t in e.get('targets',[])})
        row['candidates']=targets
        if name.startswith(('api-ms-win-','ext-ms-win-')):
            row.update(categories=['C_WINDOWS_API_SET'],confidence='CONFIRMED',status='CONDITIONAL',
                       contract_evidence=api.get(name),version=None,note='contract import confirmed; exact schema mapping/loader choice may remain unknown')
        else:
            categories=sorted({nodes[t]['category'] for t in targets if t in nodes})
            if any(t in roots for t in targets):
                categories.extend(['B_WHEEL_INTERNAL_INDIRECT'] if any(u['file'].lower().endswith('.dll') for u in row['users']) else [])
            row.update(categories=categories or ['H_UNKNOWN'],confidence='STRONG_INFERENCE' if len(targets)==1 else 'UNKNOWN',
                       status='CONDITIONAL' if targets else 'BLOCKED',version=None,
                       note='static candidate set only; no actual load selected')
            row['candidate_versions']=[{'file':t,'version_resource':nodes[t]['metadata']['version_resource']} for t in targets if t in nodes]
    write('native-dependencies.json',{'scope':'45 unique direct names from the 34 verified target PE files; indirect file edges in continued graph',
       'direct_names':len(direct),'dependencies':list(direct.values()),'categories':{
       'A':'Wheel internal direct file/edge','B':'Wheel internal indirect edge','C':'Windows system/API-set','D':'Python runtime',
       'E':'MSVC/UCRT including bundled runtime role','F':'external third-party dynamic runtime; none observed among resolved non-system paths, blind spots remain',
       'G':'static third-party candidates, separate register','H':'unknown/unresolved'}})
    fingerprints=load(OUT/'binary-component-fingerprints.json');versions=[x for x in fingerprints if 'text' in x]
    declared=load(ROOT/'docs/oss/evidence/oss_01_2_r2/source-declared-components.json')
    static=[]
    for x in declared:
        static.append({'component':x['name'],'declared_source_default':x['declared_version'],'actual_version':None,
          'actual_linkage':'UNKNOWN','category':'G_STATIC_CANDIDATE','confidence':'UNKNOWN','status':'BLOCKED',
          'evidence':'docs/oss/evidence/oss_01_2_r2/source-declared-components.json',
          'needed':'Exact Wheel build SBOM/linker map/vcpkg resolved package records; source default is not a binary version.'})
    repos={'OpenSSL':'https://github.com/openssl/openssl','libcurl':'https://github.com/curl/curl'}
    for v in versions:
        static.append({'component':v['component'],'actual_version':None,'candidate_version':v['text'],
          'actual_linkage':'STRONG_INFERENCE: embedded branding in an Arrow DLL, no matching separate import observed',
          'category':'G_STATIC_CANDIDATE','confidence':'STRONG_INFERENCE','status':'CONDITIONAL',
          'evidence':v,'official_repository':repos[v['component']],
          'needed':'Per-Wheel resolved build records to independently confirm effective version/features/backports.'})
    write('static-components.json',{'source_default_count':len(declared),'binary_version_hints':len(versions),'components':static,
          'limitations':'This is a candidate register, not a complete inventory of actual statically linked code. Potential duplicate identities remain traceable.'})
    components=[]
    for n in graph['physical_nodes']:
        m=n['metadata'];v=m['version_resource']
        if n['category'] in ['D_PYTHON_RUNTIME','E_MSVC_UCRT_RUNTIME'] or (n['id'] in roots and v['OriginalFilename']):
            components.append({'component':v['OriginalFilename'] or m['name'],'file':n['id'],'sha256':m['sha256'],
               'version':v['ProductVersion'] or v['FileVersion'],'company_declaration':v['CompanyName'],
               'in_target_wheel':n['id'] in roots,'category':n['category'],'additional_runtime_role':'E_MSVC_UCRT_RUNTIME',
               'version_confidence':'CONFIRMED resource contents','publisher_identity_confidence':'STRONG_INFERENCE; signature NOT RUN',
               'actual_loaded':'UNKNOWN','cve_coverage':'BLOCKED without product/servicing-to-CVE mapping'})
    components.extend({'component':v['component'],'file':v['file'],'version':None,'candidate_version':v['text'],
                       'version_confidence':'STRONG_INFERENCE','publisher_identity_confidence':'inherited Wheel source chain; not independent static build proof',
                       'in_target_wheel':True,'category':'G_STATIC_CANDIDATE'} for v in versions)
    write('component-versions-and-sources.json',{'components':components,
         'arrow_cpp_version':{'version':'26.0.1','evidence':'R2 fixed-runtime-build-info.json and R3-01 tag/build-chain; historical API evidence, not rerun'},
         'maintenance':{'openssl_3_6':{'status':'EOL','end_date':'2026-11-01','source':'public/openssl-roadmap.body',
                'scope':'applies if embedded 3.6.5 branding identifies the effective library; requires upstream follow-up'},
                'other_unidentified_static_components':'UNKNOWN'}})
    kev=load(PUB/'cisa-kev.body');kev_by_id={x['cveID']:x for x in kev['vulnerabilities']}
    write('cisa-kev-query-scope.json',{'catalogVersion':kev.get('catalogVersion'),'dateReleased':kev.get('dateReleased'),
          'count':len(kev_by_id),'body_sha256':sha(PUB/'cisa-kev.body'),'scope':'read-only current snapshot, membership only for recorded reviewed CVEs'})
    def nvd(cve):
        return load(PUB/('nvd-'+cve+'.body'))['vulnerabilities'][0]['cve']
    def metric(cve):
        d=nvd(cve);out=[]
        for group,rows in d.get('metrics',{}).items():
            for x in rows:
                if 'cvssData' in x:out.append({'group':group,'source':x.get('source'),'type':x.get('type'),**x['cvssData']})
        return out
    specs=[
      {'cve':'CVE-2026-111497','component':'Brotli','version':None,'version_confidence':'UNKNOWN','affected_range':'1.0.3 <= v < 1.0.10; 1.1.0 <= v < 1.1.1; 1.2.0 <= v < 1.2.1',
       'fixed_versions':['1.0.10','1.1.1','1.2.1'],'windows':'yes, upstream all-platforms decoder issue','abi':'x64 not excluded',
       'feature_condition':'parsing attacker-controlled Brotli streams with affected decoder','vulnerable_code_presence':'UNKNOWN exact linked version; Brotli token/build settings/history show candidate support',
       'description':'Malformed Brotli stream can corrupt decoder memory; official Arrow26.0.1 announcement says bundled Brotli was updated.',
       'status':'CONDITIONAL','reason':'Vendor distribution-level fix claim exists, but actual linked version/backport remains unconfirmed; do not infer AFFECTED or blanket PASS.',
       'vendor':'https://arrow.apache.org/blog/2026/11/03/26.0.1-release/'},
      {'cve':'CVE-2026-84782','component':'OpenSSL','version':None,'version_hint':'3.6.5','version_confidence':'STRONG_INFERENCE',
       'affected_range':'3.6.0 <= v < 3.6.5 (other vendor branches in saved advisory)','fixed_versions':['3.6.5'],
       'windows':'not excluded','abi':'not excluded','feature_condition':'DTLS retransmission state','vulnerable_code_presence':'UNKNOWN exact effective version and DTLS reachability',
       'description':'Incorrect DTLS retransmission offset can expose stale buffer bytes or crash.',
       'status':'CONDITIONAL','reason':'3.6.5 branding lies outside vendor affected interval if it reflects effective code; no independent build/code proof.',
       'vendor':'https://openssl-library.org/news/vulnerabilities-3.6/'},
      {'cve':'CVE-2026-31789','component':'OpenSSL','version':None,'version_hint':'3.6.5','version_confidence':'STRONG_INFERENCE',
       'affected_range':'3.6.0 <= v < 3.6.2; vendor trigger limited to 32-bit platforms','fixed_versions':['3.6.2'],
       'windows':'possible on 32-bit; selected target is x64','abi':'selected PE x64 is outside vendor 32-bit trigger',
       'feature_condition':'huge OCTET STRING hexadecimal conversion on 32-bit size arithmetic','vulnerable_code_presence':'not applicable to this target ABI trigger',
       'description':'Integer overflow while sizing a hexadecimal output buffer on 32-bit platforms.',
       'status':'NOT AFFECTED','reason':'All 34 selected target PE machine fields are x64. Limited to this vendor-documented platform condition, not all OpenSSL vulnerabilities.',
       'vendor':'https://openssl-library.org/news/vulnerabilities-3.6/'},
      {'cve':'CVE-2026-95691','component':'OpenSSL','version':None,'version_hint':'3.6.5','version_confidence':'STRONG_INFERENCE',
       'affected_range':'vendor lists 4.1.0..<4.1.1, 4.0.0..<4.0.4, 3.5.0..<3.5.10; unsupported3.6 applicability not established',
       'fixed_versions':['4.1.1','4.0.4','3.5.10'],'windows':'not excluded by described QUIC condition','abi':'not excluded',
       'feature_condition':'OpenSSL QUIC client retransmitted CRYPTO frame processing','vulnerable_code_presence':'UNKNOWN QUIC code/features/call reachability',
       'description':'Retransmitted QUIC frames may invalidate a retained packet pointer.',
       'status':'UNKNOWN','reason':'Do not transfer supported3.5 version ranges to EOL3.6, or claim unsupported3.6 safe because absent from advisory.',
       'vendor':'https://openssl-library.org/news/vulnerabilities/'}]
    for x in specs:
        x.update(cvss=metric(x['cve']),cisa_kev={'present':x['cve'] in kev_by_id,'record':kev_by_id.get(x['cve'])},
                 official_nvd='https://nvd.nist.gov/vuln/detail/'+x['cve'],evidence='public/nvd-'+x['cve']+'.body',
                 risk_conclusion=x['status'],runtime_exploit_test='NOT RUN')
    write('cve-applicability.json',{'task':'OSS-01.2-R3-02','targeted_cves':specs,'statuses':dict(Counter(x['status'] for x in specs)),
       'score_conflict_note':'CVE-2026-31789 includes NVD CVSS3.1 9.8 and CISA-ADP5.8; upstream severity Low/32-bit condition. Retain all, do not overwrite with one score.',
       'no_full_clearance':'Unknown static versions and unsupported runtime branches cannot be assigned zero vulnerabilities.'})
    # List every 3.6 vendor record plus newer records without guessing versions for the EOL branch.
    register=[]
    for file,level in [('openssl-36-security','h2'),('openssl-all-security','h3')]:
        raw=(PUB/(file+'.body')).read_text(encoding='utf-8')
        sections=list(re.finditer(r'<'+level+r' id="(CVE-[0-9-]+)"',raw))
        for i,m in enumerate(sections):
            t=plain(raw[m.start():sections[i+1].start() if i+1<len(sections) else len(raw)])
            if file.endswith('all-security') and 'Published at 10 November 2026' not in t:continue
            ranges=re.findall(r'from (\d+\.\d+\.\d+) before (\d+\.\d+\.\d+)',t)
            local=[a for a in ranges if a[0].startswith('3.6.')]
            register.append({'cve':m.group(1),'vendor_severity':(re.search(r'Severity (Low|Moderate|High|Critical)',t) or [None,None])[1],
               'all_vendor_ranges':ranges,'branch36_ranges':local,'version_hint':'3.6.5',
               'assessment':'CONDITIONAL' if local else 'UNKNOWN','reason':'range evidence saved; binary version/code identity not independently confirmed' if local else 'new advisory does not establish EOL3.6 applicability',
               'cisa_kev_present':m.group(1) in kev_by_id,'evidence':'public/'+file+'.body',
               'cvss':metric(m.group(1)) if (PUB/('nvd-'+m.group(1)+'.body')).exists() else None,
               'cvss_not_queried_reason':'targeted NVD scope, vendor severity retained; missing score is not zero'})
    write('openssl-advisory-register.json',{'count':len(register),'records':register,'scope':'all entries on 3.6 vendor page plus new 2026-11-10 entries; not global all-native CVE enumeration'})
    write('scan-scope.json',{'osv':{'request':'public/osv-native-version-hints.http.json','result':load(PUB/'osv-native-version-hints.body'),
       'interpretation':'No entries returned for two OSS-Fuzz version-hint queries; not proof names/versions cover CPE or full static code'},
       'curl':{'version_hint':'8.23.0','vendor_published_count':0,'evidence':'public/curl-823-security.body','status':'CONDITIONAL',
               'limitation':'as-of query only, assumes embedded branding is effective code; no global zero-vulnerability conclusion'},
       'microsoft_runtime_cve':'BLOCKED: file resource version does not map verified OS/KB/VS servicing product and loaded runtime context',
       'python_cve':'BLOCKED: Python3.14.5 identity recorded; runtime-wide CVE/product/code applicability not completed; no target runtime executed',
       'unknown_static_components':'BLOCKED; no versions fabricated or scanner zero substituted','R2_CVE_behavior_tests':'NOT RUN'})
    write('runtime-compatibility-risk.json',{'wheel_msvcp_version':'14.44.35229.0','wheel_compiler_R2':'MSVC19.44.35229.0',
       'python_directory_vcruntime_versions':['14.42.34438.0'],'system32_vcruntime_versions':['14.44.35211.0'],
       'actual_loaded_choice':'UNKNOWN; two candidates retained; no LoadLibrary',
       'vendor_rule':'Redistributable must be at least as recent as MSVC build tools used for application',
       'evidence':'public/msvc-redistributable.body','risk':'CONDITIONAL: observed runtime candidates precede build revision; isolated functional success is not universal supported runtime assurance',
       'action':'separate controlled target-runtime prerequisite review; no system/production installation in this task'})
    sbom=load(ROOT/'docs/acceptance/oss/OSS-01.2-R2_SBOM.cdx.json')
    refs={x['bom-ref'] for x in sbom['components']}|{sbom['metadata']['component']['bom-ref']}
    assert len(sbom['components'])==650 and all(d['ref'] in refs and set(d.get('dependsOn',[]))<=refs for d in sbom['dependencies'])
    write('findings-summary.json',{'historical_pe':68,'target_pe':len(target),'other_historical_pe':34,'direct_dependency_names':len(direct),
        'classification_corrected_files':len(corrections),'static_source_candidates':len(declared),'native_version_hints':len(versions),
        'runtime_component_rows':len(components),'targeted_cves':len(specs),'openssl_vendor_register':len(register),
        'sbom_inherited_components':650,'sbom_updated':False,'complete_native_closure':'BLOCKED',
        'new_security_risks':['OpenSSL3.6 EOL if version branding effective','mixed/older runtime candidates relative to MSVC build revision','Brotli KEV binary-level version unresolved']})
    print(json.dumps(load(OUT/'findings-summary.json'),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
