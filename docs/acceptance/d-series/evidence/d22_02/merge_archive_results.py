"""Retain TAR link limitations when merging separately proven gzip/nested checks."""
import json
from audit import OUT,dump
primary=json.loads((OUT/'archive-search-02.json').read_text('utf-8'))
supplement=json.loads((OUT/'archive-supplement.json').read_text('utf-8'))
single={r['path']:r for r in supplement['records'] if 'path' in r and r['status']=='CHECKED_SINGLE_COMPRESSED_STREAM'}
nested={(r['container'],r['member']):r for r in supplement['records'] if 'container' in r and r['status']=='CHECKED'}
for archive in primary['archives']:
    archive['original_status']=archive['status']
    extra=single.get(archive['path'])
    # A gzip payload can itself be TAR; preserve the original member-level TAR audit.
    if extra and archive.get('reader')!='Python standard-library tarfile':
        archive['supplement']=extra;archive['status']='CHECKED_SINGLE_COMPRESSED_STREAM';archive['limitations']=[]
    else:
        archive['limitations']=[r for r in archive.get('limitations',[]) if (archive['path'],r.get('member')) not in nested]
        if archive['status']=='CHECKED_WITH_LIMITATIONS' and not archive['limitations']:archive['status']='CHECKED'
result=dict(archives=primary['archives'],matches=primary['matches']+supplement['matches'],primary='archive-search-02.json',supplement='archive-supplement.json',
    candidate_members_primary_count=len(primary['candidate_members']),nested_candidate_count=len(supplement['nested_pe_candidates']),
    status_counts={s:sum(r['status']==s for r in primary['archives']) for s in sorted({r['status'] for r in primary['archives']})},
    prior_presentation='archive-effective-results.json is interim; this independently merged record preserves original TAR link restrictions',
    no_candidate_extraction_or_execution=True)
dump('archive-effective-results-03.json',result)
print(json.dumps(result['status_counts']))
