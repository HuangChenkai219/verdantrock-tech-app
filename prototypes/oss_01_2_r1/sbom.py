"""Enrich pip-audit CycloneDX with installed closure, licenses and PE artifacts.

Unknown statically embedded versions remain unknown, never a clean-security claim.
"""
import base64,csv,hashlib,importlib.metadata as metadata,json,struct,sys
from pathlib import Path
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r1'
SITE=ROOT/'.pytest-tmp/oss-01-2-r1/maintenance-env/Lib/site-packages'

def pe_imports(path):
    data=path.read_bytes()
    if data[:2]!=b'MZ':return []
    pe=struct.unpack_from('<I',data,0x3c)[0];count=struct.unpack_from('<H',data,pe+6)[0];optional_size=struct.unpack_from('<H',data,pe+20)[0];optional=pe+24
    magic=struct.unpack_from('<H',data,optional)[0];directories=optional+(112 if magic==0x20b else 96)
    rva=struct.unpack_from('<I',data,directories+8)[0];sections=[]
    for i in range(count):
        off=optional+optional_size+i*40
        virtual_size,virtual_address,raw_size,pointer=struct.unpack_from('<IIII',data,off+8);sections.append((virtual_address,max(virtual_size,raw_size),pointer))
    def locate(value):
        for start,length,pointer in sections:
            if start<=value<start+length:return pointer+value-start
        raise ValueError('PE_RVA')
    if not rva:return []
    off=locate(rva);result=[]
    while any(data[off:off+20]):
        name=struct.unpack_from('<I',data,off+12)[0];offset=locate(name);end=data.index(b'\0',offset)
        result.append(data[offset:end].decode('ascii'));off+=20
    return result

def main():
    closure=json.loads((OUT/'maintenance-resolution.json').read_text(encoding='utf8'))
    original=json.loads((OUT/'pip-audit-sbom-populated.json').read_text(encoding='utf8'))
    distributions={canonicalize_name(d.metadata['Name']):d for d in metadata.distributions(path=[str(SITE)])}
    assert set(distributions)==set(closure['packages'])
    licenses=[];binaries=[];components=[];dependencies=[];checks=[]
    overrides={'colorama':'BSD-3-Clause','duckdb':'MIT','pyfiglet':'MIT','tqdm':'MPL-2.0 AND MIT'}
    for name,item in sorted(closure['packages'].items()):
        d=distributions[name];assert d.version==item['version']
        expression=d.metadata.get('License-Expression') or overrides.get(name) or d.metadata.get('License')
        record_mismatch=[];record_checked=0;license_files=[];native=[]
        for f in d.files or []:
            path=Path(d.locate_file(f))
            if f.hash and f.hash.mode=='sha256':
                record_checked+=1
                if not path.is_file() or base64.urlsafe_b64encode(hashlib.sha256(path.read_bytes()).digest()).decode().rstrip('=')!=f.hash.value:record_mismatch.append(str(f))
            if any(s in str(f).lower() for s in ['license','notice','copying']) and path.is_file():
                target=OUT/'licenses'/name/str(f);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
                license_files.append({'path':target.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
            if path.suffix.lower() in {'.dll','.pyd'}:
                value={'owner':name,'path':str(f),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size,'imports':pe_imports(path),'version':'UNKNOWN unless established separately from runtime/vendor metadata'}
                binaries.append(value);native.append('file:'+name+'/'+str(f).replace('\\','/'))
                components.append({'type':'file','bom-ref':native[-1],'name':str(f),'hashes':[{'alg':'SHA-256','content':value['sha256']}],
                    'properties':[{'name':'native:pe-imports','value':','.join(value['imports'])},{'name':'security:coverage','value':'Native file identity/imports recorded; statically linked version closure is not established by Python OSV scan.'}]})
        assert not record_mismatch,(name,record_mismatch)
        reqs=[]
        for raw in d.requires or []:
            r=Requirement(raw)
            if r.marker and not r.marker.evaluate({'extra':''}):continue
            child=canonicalize_name(r.name);assert child in distributions and Version(distributions[child].version) in r.specifier
            reqs.append(child)
        ref='pkg:pypi/'+name+'@'+d.version
        components.append({'type':'library','bom-ref':ref,'name':name,'version':d.version,'purl':ref,
            'hashes':[{'alg':'SHA-256','content':item['wheel']['digests']['sha256']}],
            'licenses':[{'expression':expression}],'externalReferences':[{'type':'distribution','url':item['wheel']['url']}],
            'properties':[{'name':'runtime:python','value':'CPython 3.14.5 Windows AMD64'},{'name':'runtime:wheel','value':item['wheel']['filename']}]})
        dependencies.append({'ref':ref,'dependsOn':['pkg:pypi/'+n+'@'+distributions[n].version for n in reqs]+native})
        licenses.append({'name':name,'version':d.version,'spdx_expression':expression,'required_python_dependencies':reqs,'optional_dependencies_not_installed':[r for r in d.requires or [] if 'extra ==' in r],
            'files':license_files,'native_binaries':len(native),'record_hash_checked':record_checked,'record_mismatches':record_mismatch})
        checks.append({'name':name,'version':d.version,'wheel_sha256_matches_pypi':hashlib.sha256((ROOT/'.pytest-tmp/oss-01-2-r1/wheelhouse'/item['wheel']['filename']).read_bytes()).hexdigest()==item['wheel']['digests']['sha256'],'dependency_edges_valid':True})
    original.update(components=components,dependencies=dependencies)
    original['metadata']['component']={'type':'application','name':'OSS-01.2-R1 isolated validation closure','version':'R1-maintenance','bom-ref':'verdantrock:oss12r1'}
    original['metadata']['properties']=[{'name':'coverage:python-required-closure','value':'COMPLETE for installed base runtime, 10 pinned packages; extras not installed'},
        {'name':'coverage:native-static-closure','value':'INCOMPLETE: wheel native files and PE imports enumerated; static embedded versions and complete native vulnerability coverage remain BLOCKED'},
        {'name':'coverage:production-authorization','value':'NONE'}]
    dependencies.append({'ref':'verdantrock:oss12r1','dependsOn':['pkg:pypi/'+n+'@'+distributions[n].version for n in ['overturemaps','duckdb','pyarrow']]})
    # Runtime-confirmed GEOS version; its LGPL license is separate from Shapely BSD.
    components.append({'type':'library','bom-ref':'native:geos:3.14.1','name':'GEOS','version':'3.14.1','licenses':[{'expression':'LGPL-2.1-or-later'}],
        'properties':[{'name':'version:evidence','value':'R1-01 shapely.geos_version_string; LICENSE_GEOS packaged in Shapely wheel'}]})
    next(d for d in dependencies if d['ref'].startswith('pkg:pypi/shapely@'))['dependsOn'].append('native:geos:3.14.1')
    original['vulnerabilities']=[{'id':'CVE-2026-92287','source':{'name':'Apache Security Team','url':'https://security.apache.org/projects/arrow/CVE-2026-92287.cve.json'},
        'description':'PyArrow 8.0.0 through versions before 26.0.0: file-controlled KMS URL forwarding to configurable KmsClient. Apache CNA severity moderate; CVE CISA-ADP CVSSv3.1 8.1 HIGH. Current validation uses plaintext Parquet with no KMS/decryption client. This does not clear the component for broader production use.',
        'ratings':[{'source':{'name':'CISA-ADP CVE record','url':'https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/92xxx/CVE-2026-92287.json'},'score':8.1,'severity':'high','method':'CVSSv31','vector':'CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:U/C:H/I:H/A:N'}],
        'recommendation':'Before enabling encrypted Parquet/KMS or broader intake, separately review upgrade to 26.0.0 or explicit application-controlled KMS host validation. No production upgrade performed.',
        'affects':[{'ref':'pkg:pypi/pyarrow@23.0.1'}]}]
    dest=ROOT/'docs/acceptance/OSS-01.2-R1_SBOM.cdx.json';dest.write_text(json.dumps(original,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for filename,value in [('dependency-tree.json',closure),('license-register.json',licenses),('native-artifacts.json',binaries),('closure-checks.json',checks)]:
        (OUT/filename).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps({'sbom':str(dest),'python_components':len(distributions),'native_files':len(binaries),'required_closure_valid':all(x['wheel_sha256_matches_pypi'] for x in checks),'native_static_closure':'BLOCKED'},indent=2))

if __name__=='__main__':main()
