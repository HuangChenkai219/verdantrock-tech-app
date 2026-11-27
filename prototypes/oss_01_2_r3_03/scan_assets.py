"""Per-file read-only font/licence evidence. Pattern hits are review leads, not grants."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,re,zipfile,io
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_03';R2=ROOT/'docs/oss/evidence/oss_01_2_r2'
SITE=ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed/Lib/site-packages'
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(name,obj):
    p=OUT/name
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
    baseline=load(OUT/'baseline.json');assets=baseline['assets'];tree=json.loads(load(OUT/'pyfiglet-tree-v104.json')['result']['structuredContent']['content'])
    blobs=defaultdict(list)
    for x in tree['tree']:
        if x['type']=='blob':blobs[x['sha']].append(x['path'])
    wheel=ROOT/'.pytest-tmp/oss-01-2-r2/wheelhouse/pyfiglet-1.0.4-py3-none-any.whl'
    rows=[];reviews=[]
    with zipfile.ZipFile(wheel) as z:
        for x in assets:
            raw=(SITE/x['path']).read_bytes();assert sha(raw)==x['sha256'] and z.read(x['path'])==raw
            blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest();matches=blobs.get(blob,[])
            font=raw;container=None
            if raw.startswith(b'PK'):
                with zipfile.ZipFile(io.BytesIO(raw)) as nested:
                    entries=[i for i in nested.infolist() if not i.is_dir()]
                    assert len(entries)==1 and entries[0].file_size<=8*1024*1024
                    font=nested.read(entries[0]);container={'type':'ZIP','member':entries[0].filename,'bytes':len(font),'sha256':sha(font),'scope':'memory-only analysis; original outer571 identity unchanged'}
            try:text=font.decode('utf-8');encoding='utf-8'
            except UnicodeDecodeError:text=font.decode('latin-1');encoding='latin-1'
            lines=text.splitlines();parts=lines[0].split();count=int(parts[5]);assert 0<=count<=500
            comments=lines[1:count+1];assert len(comments)==count
            terms=[]
            for i,line in enumerate(comments):
                if re.search(r'copyright|licen[cs]e|permission|commercial|public domain|reserved|restrict|redistribut|freeware|shareware|sell|sold|\b[AL]?GPL\b|author|http[s]?://',line,re.I):
                    terms.append({'line':i+2,'text':line,'context':comments[max(0,i-1):min(len(comments),i+3)]})
            header='\n'.join(comments);compact=' '.join(header.split())
            signals=[]
            patterns={'noncommercial_or_no_sale':r'non[- ]?commercial|not for commercial|personal use only|not (?:be )?sold|may not.*(?:sell|redistribut)|no commercial',
              'gpl_reference':r'GNU GENERAL PUBLIC LICENSE|GNU General Public License|\b[AL]?GPL\b',
              'public_domain_claim':r'public domain',
              'modify_only_grant':r'Permission is hereby given to modify this font',
              'broad_grant':r'permission.*(?:use|redistribut|distribut)|free.*(?:use|distribut)|unlimited permission|any purpose|without restriction',
              'copyright':r'copyright|\(c\)|©',
              'missing_author':r'author unknown|author\s*:\s*\?|author:\s*unknown'}
            for key,pattern in patterns.items():
                if re.search(pattern,compact,re.I):signals.append(key)
            row={**x,'original_file':str(SITE/x['path']),'package_version':'1.0.4','asset_category':'FIGlet font' if x['asset_type']=='.flf' else 'TOIlet font',
              'content_group':x['sha256'],'git_blob_sha1':blob,'official_tag':'v1.0.4','official_commit':tree['sha'],'official_exact_content_paths':matches,
              'source_distribution_class':sorted({p.split('/')[1] for p in matches if p.startswith('pyfiglet/fonts-')}),
              'source_url_candidates':['https://github.com/pwaller/pyfiglet/blob/'+tree['sha']+'/'+p for p in matches],
              'source_confidence':'CONFIRMED' if matches else 'UNKNOWN','nested_container':container,'file_encoding':encoding,'comment_line_count':count,
              'comment_header_sha256':sha(header.encode('utf-8')),'comment_header':comments,'license_relevant_lines':terms,'review_signals':signals,
              'package_license_evidence':'docs/oss/evidence/oss_01_2_r2/licenses/pyfiglet/pyfiglet-1.0.4.dist-info__licenses__LICENSE.txt',
              'license_scope_warning':'package MIT not automatically applicable to independently authored font; source inclusion not grant proof',
              'notice_file_in_package':False,'file_copyright_declaration_present':'copyright' in signals,'license_spdx':'UNKNOWN',
              'legal_rights_confidence':'UNKNOWN','status':'UNKNOWN'}
            rows.append(row)
            if signals:reviews.append({'path':x['path'],'source_distribution_class':row['source_distribution_class'],'signals':signals,'header':comments})
    assert len(rows)==571 and len({x['content_group'] for x in rows})==569
    write('third-party-asset-inventory.json',{'task':'OSS-01.2-R3-03','phase':'identity/header evidence; final rights decisions in license-risk-matrix.json',
          'asset_count':571,'content_groups':569,'assets':rows})
    write('asset-header-review.json',reviews)
    write('asset-scan-summary.json',{'assets':len(rows),'groups':len({x['content_group'] for x in rows}),
          'official_exact_match':sum(bool(x['official_exact_content_paths']) for x in rows),
          'source_classes':dict(Counter('|'.join(x['source_distribution_class']) or 'UNKNOWN' for x in rows)),
          'signals':dict(Counter(s for x in rows for s in x['review_signals'])),'no_deletion_or_reclassification_of_historical_owner':True})
    print(json.dumps(load(OUT/'asset-scan-summary.json'),ensure_ascii=False),flush=True)
if __name__=='__main__':main()
