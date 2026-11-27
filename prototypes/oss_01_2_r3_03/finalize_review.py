"""Versioned review amendments. First findings and failures remain untouched."""
from pathlib import Path
from collections import Counter
import hashlib,json,re
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_03'
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(name,obj):
    p=OUT/name
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
    matrix=load(OUT/'license-risk-matrix.json');assets=load(OUT/'third-party-asset-inventory.json')['assets'];by_path={a['path']:a for a in assets}
    decisions=load(OUT/'asset-license-decisions.json');amendments=[]
    chosen={'pyfiglet/fonts/smscript.flf','pyfiglet/fonts/smshadow.flf','pyfiglet/fonts/smslant.flf'}
    for row in matrix['rows']:
        if row['id'].removeprefix('asset:') not in chosen:continue
        path=row['id'].removeprefix('asset:');a=by_path[path];t=' '.join(' '.join(a['comment_header']).split())
        assert 'Redistribution and use in source and binary forms' in t and all(x in t for x in ['1. Redistributions of source code','2. Redistributions in binary form','3. Neither the name'])
        amendments.append({'path':path,'sha256':a['sha256'],'first_status':row['risk_status'],'final_status':'CONDITIONAL',
           'license':'BSD-3-Clause','reason':'Full header after initial modify-only paragraph contains all three BSD clauses/disclaimer. First grant-pattern pass was conservative/incomplete, not a contrary grant.'})
        row.update(license='BSD-3-Clause',risk_status='CONDITIONAL',obligations=load(OUT/'license-obligations.json')['profiles']['BSD-3-Clause'],
                   decision_reason=amendments[-1]['reason'],licence_grant_confidence='CONFIRMED',remediation_recommendation='retain full BSD copyright/conditions/disclaimer and non-endorsement notices in source and binary materials')
    for a in decisions['decisions']:
        if a['path'] in chosen:a.update(license='BSD-3-Clause',status='CONDITIONAL',obligation_profile='BSD-3-Clause',reason='Complete embedded BSD3 grant reviewed; earlier modify-only clause is not the entire header.')
    # Enrich every remaining candidate with its exact default-version licence lookup; actual dependency remains unknown.
    queries=[];successful=[]
    for p in sorted((OUT/'candidates').glob('*.json')):
        d=load(p);r=d['result'];c=r.get('structuredContent',{}).get('content');target=None
        if c:
            try:json.loads(c)
            except json.JSONDecodeError:
                target=p.with_suffix('.license.txt');target.write_text(c,encoding='utf-8');successful.append(d['candidate'])
        queries.append({'candidate':d['candidate'],'candidate_version':d['version'],'official_url':d['url'],
             'response':'LICENSE_TEXT' if target else 'CONNECTOR_ERROR_OR_NON_LICENSE_METADATA','http_status':None,
             'response_evidence':p.relative_to(ROOT).as_posix(),'response_sha256':sha(p),
             'license_evidence':target.relative_to(ROOT).as_posix() if target else None,'license_sha256':sha(target) if target else None,
             'access_date':'2026-11-17','actual_dependency_confirmed':False})
        for row in matrix['rows']:
            if row['id']=='static-candidate:'+d['candidate']:
                row['candidate_official_source']=d['url'];row['candidate_license_query']=queries[-1]
                if target:
                    row['candidate_license_text_found']=True;row['candidate_license']='UNKNOWN (complete source-version text acquired; per-subtree scope not all inferred)'
                    row['candidate_version_license_evidence']=target.relative_to(ROOT).as_posix()
                    row['evidence'].append({'path':target.relative_to(ROOT).as_posix(),'sha256':sha(target),'scope':'source-default version only, not actual binary'})
    # Explicitly preserve actual-version and SPDX unknowns rather than copying a candidate licence.
    assert len([x for x in matrix['rows'] if x['id'].startswith('static-candidate:')])==47
    assert all(x['version']=='UNKNOWN' and x['license']=='UNKNOWN' and not x['actual_dependency_confirmed'] for x in matrix['rows'] if x['id'].startswith('static-candidate:'))
    matrix['status_counts']=dict(Counter(x['risk_status'] for x in matrix['rows']));matrix['version']=2;matrix['supersedes_projection_only']='license-risk-matrix.json; original retained'
    summary=load(OUT/'findings-summary.json');summary.update(asset_risk_counts=dict(Counter(x['status'] for x in decisions['decisions'])),matrix_status_counts=matrix['status_counts'],
        first_pass_review_amendments=amendments,candidate_lookup_total=47,candidate_version_licence_texts=11+len(successful),
        missing_candidate_texts=[x['candidate'] for x in queries if not x['license_evidence']],
        all_actual_static_licenses_still_unknown=True,commercial_distribution='BLOCKED')
    write('manual-review-amendments.json',{'amendments':amendments,'no_new_PASS_promotions':True})
    write('candidate-source-lookups.json',{'lookups':queries,'all47_processed':'11 priority source versions in original register plus36 new bounded lookups','actual_binary_versions':'UNKNOWN'})
    write('license-risk-matrix-final.json',matrix);write('asset-license-decisions-final.json',decisions);write('findings-summary-final.json',summary)
    source=load(OUT/'source-verification.json');source['additional_candidate_queries']=queries;source['reference_note']='Latest SPDX definition was used only to verify fixed WTFPL version2; source version defaults and root notices never promoted to effective binary grants.'
    write('source-verification-final.json',source)
    write('artifact-relationships.json',{'raw_asset_inventory':'third-party-asset-inventory.json','final_per_asset_rights':'asset-license-decisions-final.json',
      'first_risk_projection':'license-risk-matrix.json','final_risk_projection':'license-risk-matrix-final.json','first_summary':'findings-summary.json','final_summary':'findings-summary-final.json',
      'amendment_evidence':'manual-review-amendments.json','historical_files_and_first_failures_retained':True,
      'note':'Multiple JSON evidence revisions are deliberate traceability, not duplicate Markdown reports or a new compliance state database.'})
    print(json.dumps(summary,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
