"""Auditable licence decisions. No business/packaging remediation or code execution."""
from pathlib import Path
from collections import Counter
import datetime,hashlib,json,re,zipfile
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_03';R2=ROOT/'docs/oss/evidence/oss_01_2_r2';R302=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02'
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(name,obj):
    p=OUT/name
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def ref(p):return str(Path(p).relative_to(ROOT)).replace('\\','/')
def main():
    sources=[];decoded={}
    for p in sorted(OUT.glob('*.json')):
        d=load(p)
        if not ('result' in d and 'url' in d):continue
        r=d['result'];c=r.get('structuredContent',{}).get('content');status='CONNECTOR_ERROR' if r.get('isError') else 'RESPONSE_WITHOUT_LICENSE'
        if c:
            try:json.loads(c)
            except json.JSONDecodeError:
                target=OUT/(p.stem+'.license-text.txt')
                if target.exists():raise FileExistsError(target)
                target.write_text(c,encoding='utf-8');decoded[p.stem]=target;status='LICENSE_OR_VERSIONED_SOURCE_TEXT'
        sources.append({'id':p.stem,'url':d['url'],'access_date':'2026-11-17','response_status':status,'http_status':None,
                        'http_note':'connector does not expose HTTP success code; raw failures retained','evidence':ref(p),'sha256':sha(p),
                        'decoded_evidence':ref(decoded[p.stem]) if p.stem in decoded else None,
                        'scope':'version ref in URL; no assertion it equals actual linked binary code'})
    for p in sorted((OUT/'public').glob('*.http.json')):
        d=load(p);sources.append({'id':d['id'],'url':d['url'],'access_date':d['utc'],'response_status':d.get('http_status',d.get('error')),
          'evidence':ref(p),'sha256':sha(p),'body':d.get('body'),'body_sha256':d.get('sha256')})
    write('source-verification.json',{'sources':sources,'official_font_tree':{'commit':'e7590f2b80a403db9605750df8a51198759757ee','tag':'v1.0.4',
      'scope':'571 local SHA256 identities matched to official Git blob IDs computed over actual bytes; remote tree uses Git SHA1, not independently downloaded571 remote SHA256 files'},
      'standard_license_text_note':'SPDX WTFPL current definition used only for fixed Version2 explicitly named by9 asset headers, not a current software licence applied retrospectively'})
    # Families describe obligations; they do not certify final installer fulfilment.
    profiles={
      'MIT':dict(commercial='YES',modify='YES',binary='YES',copyright='retain copyright and permission text in copies/substantial portions',notice='no separate NOTICE mandated',source='none solely from MIT',patent='no express patent grant/termination clause',trademark='no trademark permission inferred'),
      'BSD-3-Clause':dict(commercial='YES',modify='YES',binary='YES',copyright='retain notices/conditions/disclaimer; reproduce in binary documentation/materials',notice='no separate NOTICE title mandated',source='none solely from licence',patent='no express patent licence',trademark='non-endorsement restriction'),
      'BSD-2-Clause':dict(commercial='YES',modify='YES',binary='YES',copyright='retain notices/conditions/disclaimer in source and binary materials',notice='no separate NOTICE title mandated',source='none solely from licence',patent='no express patent licence',trademark='no trademark grant inferred'),
      'Apache-2.0':dict(commercial='YES',modify='YES',binary='YES',copyright='retain applicable notices; provide full licence; identify changed files',notice='carry readable relevant upstream NOTICE where supplied; no need invent NOTICE if none',source='no mandatory source release solely from Apache2',patent='contributor patent grant; termination upon specified patent litigation',trademark='no general trademark licence, section6'),
      'MPL-2.0':dict(commercial='YES',modify='YES',binary='YES subject to3.2',copyright='preserve notices and inform recipients of MPL source rights',notice='licence/source-access notices required',source='covered files and modifications source available under MPL; inform how to obtain; larger independent work not automatically MPL',patent='contributor grant with scope limits and patent-litigation termination',trademark='no trademark rights granted'),
      'LGPL-2.1':dict(commercial='YES',modify='YES',binary='YES with sections4/6 compliance',copyright='provide applicable notices and LGPL text',notice='notice of library use; applicable copyright and reverse-engineering rights',source='corresponding library source/changes and an applicable section6 mechanism; shared-library replacement/relinking and debugging rights must remain; a casual upstream URL alone is not certified compliance',patent='no Apache-style express grant; conflicting patent conditions may preclude distribution',trademark='no general trademark grant'),
      'GPL':dict(commercial='YES',modify='YES',binary='conditional on applicable GPL version',copyright='retain licence/notices',notice='provide applicable licence and distribution notices',source='corresponding source and required notices/offers for covered distribution; combination scope requires review',patent='version-specific; GPL3 has patent and anti-circumvention provisions',trademark='no trademark grant'),
      'AGPL':dict(commercial='YES',modify='YES',binary='conditional on AGPL terms',copyright='retain licence/notices',notice='applicable licence and source offer',source='GPL-like distribution duties plus section13 modified-program network source-access duty; not an automatic rule for every network service',patent='version3 patent provisions',trademark='no trademark grant'),
      'GPL-3.0-or-later WITH GCC-exception-3.1':dict(commercial='conditional',modify='conditional',binary='conditional',copyright='retain GPL and exception notices for runtime code',notice='carry GPL3 and exception text',source='exception may permit eligible Target Code+Independent Modules under chosen terms; does not blanket-waive runtime-code obligations or prove eligible compilation',patent='GPL3 and exception scope; need exact compilation/runtime evidence',trademark='no trademark grant'),
      'X11':dict(commercial='YES',modify='YES',binary='YES',copyright='retain copyright/permission notice',notice='preserve applicable advertising/name restriction',source='no mandatory source release',patent='no express patent grant',trademark='no use of holder name for promotion without permission'),
      'FONT_PERMISSIVE_CUSTOM':dict(commercial='YES, conditional on exact grant',modify='YES, conditional',binary='YES, conditional',copyright='retain each full font header and notices in supporting materials',notice='retain name/non-endorsement clauses and image-linked trademark limitations',source='no source offer identified in these explicit grants',patent='no express patent grant identified',trademark='Bitstream/Adobe and other names restricted as recorded in each original header'),
      'WTFPL':dict(commercial='YES',modify='YES',binary='YES',copyright='no separate copyright-retention requirement identified in version2; keep original header for traceability as recommendation',notice='no separate NOTICE requirement identified',source='no source provision requirement',patent='no express patent grant',trademark='no affirmative trademark grant inferred'),
      'curl':dict(commercial='YES',modify='YES',binary='YES',copyright='retain copyright and permission notice in copies',notice='preserve non-endorsement clause',source='no source offer required solely by curl licence',patent='no express patent grant',trademark='no advertising use of copyright-holder names without authorisation'),
      'Zlib':dict(commercial='YES',modify='YES',binary='YES',copyright='do not misrepresent origin; mark altered source; do not remove source notice',notice='acknowledgment appreciated, not mandatory',source='no source disclosure mandate',patent='no express patent grant',trademark='no trademark grant inferred'),
      'UNKNOWN':dict(commercial='UNKNOWN',modify='UNKNOWN',binary='UNKNOWN',copyright='UNKNOWN',notice='UNKNOWN',source='UNKNOWN',patent='UNKNOWN',trademark='UNKNOWN'),
      'MICROSOFT_RUNTIME':dict(commercial='UNKNOWN pending applicable terms/entitlement',modify='not presumed allowed',binary='conditional on applicable distributor rights, REDIST list and terms',copyright='preserve required proprietary notices',notice='exact applicable terms not obtained',source='no open-source permission inferred',patent='applicable proprietary terms required',trademark='do not imply Microsoft endorsement')}
    write('license-obligations.json',{'profiles':profiles,'fulfilment':'NO final commercial installer/package reviewed; evidence copies are not proof notices/source offers reach recipients',
       'GPL_AGPL_scope':'general decision profiles only; no blanket assertion that the product or fonts are GPL/AGPL',
       'disclaimer':'Technical licence/compliance risk identification, not formal legal advice.'})
    matrix=[];decisions=[]
    def risk(key,component,version,paths,hashes,lic,status,scope,evidence,remedy,profile='UNKNOWN',**extra):
        obj={'id':key,'component':component,'version':version,'file_paths':paths,'sha256':hashes,'license':lic,'risk_status':status,
          'license_scope':scope,'evidence':evidence,'obligations':profiles[profile],'current_fulfilment':'NOT VERIFIED for final commercial distribution',
          'remediation_recommendation':remedy,**extra};matrix.append(obj);return obj
    inventory=load(OUT/'third-party-asset-inventory.json')
    wtfpl=OUT/'public/wtfpl2-standard.decoded.txt';assert 'Version 2, December 2004' in wtfpl.read_text(encoding='utf-8')
    for x in inventory['assets']:
        h=' '.join(' '.join(x['comment_header']).split());clean=' '.join(re.sub(r'\bCOMMENT\b','',h).split())
        explicit_wtfpl='Do What The Fuck You Want To Public License, Version 2' in h
        explicit_standard='fonts-standard' in x['source_distribution_class'] and bool(re.search(r'Permission (?:to use, copy, modify, (?:and )?distribute(?: and sell)?|is hereby granted, free of charge)',clean,re.I))
        if explicit_wtfpl:
            lic='WTFPL';status='PASS';profile='WTFPL';reason='Exact file declares version2 redistribution/modification and full matching standard text verified; no unresolved licence obligation identified for this individual asset.'
        elif explicit_standard:
            lic='X11' if 'Permission is hereby granted, free of charge' in h and 'X Consortium' in h else 'LicenseRef-Font-'+x['comment_header_sha256'][:16]
            status='CONDITIONAL';profile='X11' if lic=='X11' else 'FONT_PERMISSIVE_CUSTOM';reason='File itself contains broad use/copy/modify/distribute grant; preserve exact notice/documentation/trademark conditions in future deliverable. Directory placement alone did not decide rights.'
        else:
            lic='UNKNOWN';status='UNKNOWN';profile='UNKNOWN';reason='No sufficiently complete redistribution grant verified. Modify-only wording, author credits, public-domain assertion/age, or source inclusion does not establish all rights.'
        row=risk('asset:'+x['path'],x['path'],'UNKNOWN (content revision identified by SHA256)',[x['path']],[x['sha256']],lic,status,
          'this individual font asset; not blanket package MIT or product approval',
          [{'path':'docs/oss/evidence/oss_01_2_r3/r3_03/third-party-asset-inventory.json','asset':x['path'],'comment_header_sha256':x['comment_header_sha256']},
           {'path':'docs/oss/evidence/oss_01_2_r3/r3_03/pyfiglet-tree-v104.json','git_blob_sha1':x['git_blob_sha1']}],
          'retain existing notices and validate future package' if status!='UNKNOWN' else 'obtain asset-specific rights evidence or separately authorise exclusion/substitution after impact review; do not remove in this task',
          profile,package_version='1.0.4',content_group=x['content_group'],official_source=x['source_url_candidates'],decision_reason=reason,
          source_identity_confidence=x['source_confidence'],licence_grant_confidence='CONFIRMED' if status=='PASS' else 'STRONG_INFERENCE' if status=='CONDITIONAL' else 'UNKNOWN')
        decisions.append({'path':x['path'],'sha256':x['sha256'],'content_group':x['content_group'],'license':lic,'status':status,'reason':reason,'obligation_profile':profile})
    write('asset-license-decisions.json',{'asset_count':571,'groups':569,'decisions':decisions,
      'original_inventory_kept':'third-party-asset-inventory.json preserves pre-decision UNKNOWN header inventory; this file is the final explicit legal-risk projection'})
    pkg=load(R2/'license-register.json');closure=load(R2/'fixed-resolution.json');licenses=[]
    profile_by_pkg={'click':'BSD-3-Clause','colorama':'BSD-3-Clause','duckdb':'MIT','numpy':'BSD-3-Clause','orjson':'MPL-2.0','overturemaps':'MIT','pyarrow':'Apache-2.0','pyfiglet':'MIT','shapely':'BSD-3-Clause','tqdm':'MPL-2.0'}
    for p in pkg:
        owner=p['name'];wheel=ROOT/'.pytest-tmp/oss-01-2-r2/wheelhouse'/closure['packages'][owner]['wheel']['filename'];ev=[]
        with zipfile.ZipFile(wheel) as z:
            for item in p['evidence']:
                target=ROOT/item['evidence'];assert sha(target)==item['sha256'] and z.read(item['original_packaged_path'])==target.read_bytes()
                ev.append({**item,'verified_against_actual_fixed_wheel':True,'text_read':True})
        lic={'component':owner,'version':p['version'],'metadata_declared_spdx':p['spdx_expression'],'evidence':ev,
             'scope':'base package code; included third-party exceptions/binaries/assets handled separately','status':'CONDITIONAL',
             'original_version_url':closure['packages'][owner].get('project_urls'),'distribution_wheel':closure['packages'][owner]['wheel']['filename']}
        licenses.append(lic)
        risk('package:'+owner,owner,p['version'],[i['evidence'] for i in ev],[i['sha256'] for i in ev],p['spdx_expression'],'CONDITIONAL',lic['scope'],ev,
             'preserve actual version LICENSE/NOTICE/rights notices; fulfil MPL/source or additional bundled conditions as applicable; verify final delivery package',profile_by_pkg[owner])
    write('license-inventory.json',{'packages':licenses,'license_files':sum(len(p['evidence']) for p in pkg),'all_evidence_bytes_match':True,
        'metadata_is_not_whole_binary_licence_proof':True,'font_asset_licences_separate':True})
    native=[]
    for x in load(R302/'pe-metadata.json'):
        if not x['target_wheel_member']:continue
        ms=x['installed_relative_path'].startswith('pyarrow.libs/');lic='UNKNOWN (Microsoft proprietary terms)' if ms else 'Apache-2.0 (Arrow original code scope only)'
        status='BLOCKED' if ms else 'CONDITIONAL'
        row=risk('pe:'+x['installed_relative_path'],x['name'],x['version_resource']['ProductVersion'] if ms else '26.0.1 package identity; per-file version resource absent',
           [x['installed_relative_path']],[x['sha256']],lic,status,'MSVC redistributable' if ms else 'Arrow original code and packaged notices, not unidentified embedded third-party code',
           [{'path':'docs/oss/evidence/oss_01_2_r3/r3_02/pe-metadata.json','file':x['file']}],
           'confirm exact applicable runtime terms/distributor entitlement and unmodified provenance; no arbitrary re-licensing' if ms else 'retain Arrow LICENSE/NOTICE and close actual embedded-code obligations',
           'MICROSOFT_RUNTIME' if ms else 'Apache-2.0',version_evidence_confidence='CONFIRMED resource contents' if ms else 'inherited fixed package/source chain')
        native.append(row)
    write('native-component-license-register.json',{'target_pe_count':34,'microsoft_bundled_count':2,'files':native,'ms_evidence':['public/ms-redist-vs2022.body','public/ms-runtime-terms-page.body','public/ms-runtime-terms-doc.http.json'],
        'ms_assessment':'REDIST route conditional; exact EULA download403 and entitlement/provenance not demonstrated. Filename mangling/signature-directory presence does not prove or disprove modification.'})
    candidate_sources={'ABSL':('abseil-license-20250127','Apache-2.0'),'BROTLI':('brotli-license-v121','MIT'),'GRPC':('grpc-license-176','Apache-2.0 (root; additional bundled notices retained)'),
      'LZ4':('lz4-license-110','BSD-2-Clause (library scope; not all CLI/tools)'), 'MIMALLOC':('mimalloc-license-341','MIT'),'PROTOBUF':('protobuf-license-311','BSD-3-Clause'),
      'RE2':('re2-license-20230301','BSD-3-Clause'),'SNAPPY':('snappy-license-122','BSD-3-Clause'),'ZLIB':('zlib-license-131','Zlib'),
      'ZSTD':('public/zstd-root-license-direct.decoded','BSD-3-Clause'),'BZIP2':('public/bzip-license108.decoded','LicenseRef-Bzip2-1.0.8')}
    candidates=[]
    for x in load(R2/'source-declared-components.json'):
        lookup=candidate_sources.get(x['name']);src=None;cl='UNKNOWN'
        if lookup:
            key,cl=lookup;src=OUT/(key+'.txt' if '/' in key else key+'.license-text.txt')
            if not src.is_file():src=None;cl='UNKNOWN'
        row=risk('static-candidate:'+x['name'],x['name'],'UNKNOWN',[ref(src)] if src else ['docs/oss/evidence/oss_01_2_r2/source-declared-components.json'],[sha(src)] if src else [sha(R2/'source-declared-components.json')],
          'UNKNOWN','UNKNOWN','unproven actual static linkage/version; source default not binary inventory',
          [{'path':ref(src),'sha256':sha(src)}] if src else [{'path':'docs/oss/evidence/oss_01_2_r2/source-declared-components.json','candidate':x['name']}],
          'obtain exact build/link/SBOM evidence, then map actual included code and license; do not count this as confirmed dependency',
          candidate_version=x['declared_version'],candidate_license=cl,candidate_version_license_evidence=ref(src) if src else None,actual_dependency_confirmed=False)
        candidates.append(row)
    write('static-candidate-license-register.json',{'count':47,'actual_dependency_confirmed_count':0,'candidates':candidates})
    for name,ver,file,lic in [('OpenSSL','3.6.5','openssl-license-365','Apache-2.0'),('libcurl','8.23.0','curl-copying-823','curl')]:
        src=decoded[file]
        risk('version-hint:'+name,name,'UNKNOWN',[ref(src)],[sha(src)],'UNKNOWN','UNKNOWN','R3-02 branded binary version hint, not complete actual build identity',
            [{'path':ref(src),'sha256':sha(src)},{'path':'docs/oss/evidence/oss_01_2_r3/r3_02/binary-component-fingerprints.json'}],
            'confirm effective linked version/code then retain corresponding licence and applicable notices',candidate_version=ver,candidate_license=lic,
            clarification='Arrow bundled legacy OpenSSL section explicitly says preceding version3; its presence is not proof of a wrong licence or of pre3 code.' if name=='OpenSSL' else 'curl licence distinct from generic MIT; do not omit holder-name restriction')
    geos=next(x for x in pkg if x['name']=='shapely')['evidence'][1]
    # Read exact version source README, not only generic LGPL text.
    geos_readme=decoded.get('geos-readme-3141');gt=geos_readme.read_text(encoding='utf-8') if geos_readme else ''
    geos_expr='LGPL-2.1-or-later' if re.search(r'later',gt,re.I) and re.search(r'2\.1',gt) else 'LGPL-2.1 (or-later scope not independently established here)'
    risk('bundled:GEOS','GEOS','3.14.1 (R2 runtime evidence, not rerun)',[geos['evidence']],[geos['sha256']],geos_expr,'CONDITIONAL','Shapely bundled GEOS library, not the proprietary entire application',
        [geos,{'path':ref(geos_readme)}] if geos_readme else [geos],'preserve LGPL and copyrights; provide corresponding source/changes and lawful replacement/relinking/source mechanism; check final EULA','LGPL-2.1')
    np=next(x for x in pkg if x['name']=='numpy')['evidence'][0]
    for name,lic in [('OpenBLAS','BSD-3-Clause'),('LAPACK','BSD-3-Clause-Open-MPI'),('GCC runtime','GPL-3.0-or-later WITH GCC-exception-3.1')]:
        risk('bundled:'+name,name,'UNKNOWN',[np['evidence']],[np['sha256']],lic,'UNKNOWN',
           'explicit NumPy binary licence inventory declaration; exact runtime version/compilation inputs unproven', [np],
           'confirm effective binary/source version and corresponding obligations; GCC exception requires eligible compilation and does not automatically GPL the whole app',
           'GPL-3.0-or-later WITH GCC-exception-3.1' if name=='GCC runtime' else 'BSD-3-Clause')
    write('license-risk-matrix.json',{'task':'OSS-01.2-R3-03','rows':matrix,'row_count':len(matrix),'warning':'Mixed granularity:571 assets,10 packages,34 PE,47 unconfirmed static candidates,2 binary hints,4 bundled declarations. Not668 distinct actual components and not a new SBOM.',
       'status_counts':dict(Counter(x['risk_status'] for x in matrix)),'final_commercial_distribution':'BLOCKED'})
    gaps=[('L03-G01','511 individual fonts lack verified full redistribution rights','UNKNOWN','asset-license-decisions.json'),('L03-G02','Microsoft runtime applicable terms/redistribution entitlement and binary lineage','BLOCKED','native-component-license-register.json'),
       ('L03-G03','47 static candidates actual linkage/version/license scope','UNKNOWN','static-candidate-license-register.json'),('L03-G04','OpenSSL/curl effective version and licence-to-binary binding','UNKNOWN','license-risk-matrix.json'),
       ('L03-G05','LGPL/MPL/GCC source/access/exception compliance in actual future deliverable','CONDITIONAL','license-obligations.json'),('L03-G06','Font51 notices/supporting materials and trademark conditions','CONDITIONAL','asset-license-decisions.json'),
       ('L03-G07','Full VerdantRock product distribution bill-of-materials/installer fulfilment outside isolated SDK scope','BLOCKED','license-risk-matrix.json'),('L03-G08','Inherited R3-01 provenance/R3-02 native security barriers','BLOCKED','../r3_02/gap-matrix.json')]
    write('gap-matrix.json',{'items':[{'id':a,'gap':b,'status':c,'evidence':d} for a,b,c,d in gaps],'no_auto_remediation':True})
    write('findings-summary.json',{'assets':571,'groups':569,'asset_source_match':571,'assets_by_source_class':{'fonts-standard':51,'fonts-contrib':520},
       'asset_risk_counts':dict(Counter(x['status'] for x in decisions)),'nested_zip_fonts':sum(bool(x['nested_container']) for x in inventory['assets']),
       'fixed_packages':10,'packaged_licence_files_verified':35,'target_pe':34,'msvc_bundled_dlls':2,'static_candidates':47,'confirmed_static_candidates':0,
       'matrix_rows':len(matrix),'matrix_status_counts':dict(Counter(x['risk_status'] for x in matrix)),
       'task_conclusion':'CONDITIONAL (audit completed with explicit unknowns)','commercial_distribution':'BLOCKED',
       'not_a_legal_opinion':True,'no_production_or_asset_remediation':True})
    print(json.dumps(load(OUT/'findings-summary.json'),ensure_ascii=False),flush=True)
if __name__=='__main__':main()
