"""Fixed-Wheel inventory/SBOM; unknown native provenance is explicitly BLOCKED."""
from pathlib import Path
import base64,csv,hashlib,importlib.metadata as md,json,re,sys,uuid,zipfile
import pefile
import jsonschema
from referencing import Registry,Resource

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r2'
TMP=ROOT/'.pytest-tmp/oss-01-2-r2'
SITE=TMP/'env-fixed/Lib/site-packages'
sys.path.append(str(ROOT/'.pytest-tmp/oss-01-2-r1/scanner-env/Lib/site-packages'))
from license_expression import get_spdx_licensing

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,obj):
    p=OUT/name
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def pe(path):
    obj=pefile.PE(str(path),fast_load=True)
    obj.parse_data_directories(directories=[1,2,6,13])
    imports=[e.dll.decode('ascii') for e in getattr(obj,'DIRECTORY_ENTRY_IMPORT',[])]
    delayed=[e.dll.decode('ascii') for e in getattr(obj,'DIRECTORY_ENTRY_DELAY_IMPORT',[])]
    version={}
    for group in getattr(obj,'FileInfo',[]):
        for info in group:
            for table in getattr(info,'StringTable',[]):
                for k,v in table.entries.items():version[k.decode('utf-8','replace')]=v.decode('utf-8','replace')
    result={'imports':imports,'delay_imports':delayed,'machine':hex(obj.FILE_HEADER.Machine),'timestamp_untrusted':obj.FILE_HEADER.TimeDateStamp,'version_resource_unverified':version}
    obj.close();return result

def main():
    closure=json.loads((OUT/'fixed-resolution.json').read_text(encoding='utf-8'))
    distributions={d.metadata['Name'].lower().replace('_','-'):d for d in md.distributions(path=[str(SITE)]) if d.metadata['Name'].lower()!='pip'}
    assert set(distributions)==set(closure['packages'])
    components=[];dependencies=[];licenses=[];assets=[];native=[];checks=[];unresolved=[]
    overrides={'colorama':'BSD-3-Clause','duckdb':'MIT','pyfiglet':'MIT','tqdm':'MPL-2.0 AND MIT'}
    licensing=get_spdx_licensing()
    for name,item in sorted(closure['packages'].items()):
        d=distributions[name];assert d.version==item['version']
        w=TMP/'wheelhouse'/item['wheel']['filename'];assert sha(w)==item['wheel']['digests']['sha256']
        expression=d.metadata.get('License-Expression') or overrides.get(name) or d.metadata.get('License')
        license_check=licensing.validate(expression,strict=True);assert not license_check.errors,(name,expression,license_check.errors)
        ref=f'pkg:pypi/{name}@{d.version}';owned=[];license_files=[];record_fail=[];record_count=0
        with zipfile.ZipFile(w) as z:
            packaged=z.namelist();sbom_assets=[p for p in packaged if re.search(r'sbom|cyclonedx|spdx',p,re.I)]
        for f in d.files or []:
            p=Path(d.locate_file(f));rel=str(f).replace('\\','/')
            if not p.is_file():continue
            if f.hash and f.hash.mode=='sha256':
                record_count+=1
                if base64.urlsafe_b64encode(hashlib.sha256(p.read_bytes()).digest()).decode().rstrip('=')!=f.hash.value:record_fail.append(rel)
            if re.search(r'license|notice|copying',rel,re.I):
                # License source assets are exact bytes, stored as .txt so not task MD.
                target=OUT/'licenses'/name/(rel.replace('/','__')+'.txt');target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(p.read_bytes())
                license_files.append({'original_packaged_path':rel,'evidence':target.relative_to(ROOT).as_posix(),'sha256':sha(p)})
            is_native=p.suffix.lower() in {'.dll','.pyd','.exe'} or p.read_bytes()[:2]==b'MZ'
            if is_native:
                nref='native-file:'+name+'/'+rel;owned.append(nref)
                value={'owner':name,'path':rel,'sha256':sha(p),'bytes':p.stat().st_size,'embedded_component_versions':'UNKNOWN unless runtime/vendor evidence separately establishes them',**pe(p)}
                native.append(value)
                components.append({'type':'file','bom-ref':nref,'name':rel,'hashes':[{'alg':'SHA-256','content':value['sha256']}],
                  'properties':[{'name':'pe:imports','value':json.dumps(value['imports'])},{'name':'pe:delay-imports','value':json.dumps(value['delay_imports'])},{'name':'provenance:static-dependencies','value':'BLOCKED: PE import enumeration cannot resolve all static versions or source provenance'}]})
            elif p.suffix.lower() in {'.flf','.tlf','.ttf','.otf','.woff','.woff2','.png','.jpg','.svg','.ico','.pem','.crt'}:
                record={'owner':name,'path':rel,'sha256':sha(p),'bytes':p.stat().st_size,'asset_type':p.suffix.lower(),'license_coverage':'BLOCKED: package-level license alone does not prove independent upstream asset grant'}
                if p.suffix.lower() in {'.flf','.tlf'}:
                    text=p.read_text(encoding='utf-8',errors='replace')
                    record['license_header_lines']=[s[:300] for s in text.splitlines()[:80] if re.search(r'license|copyright|permission|author|public domain',s,re.I)][:12]
                assets.append(record)
        assert not record_fail,(name,record_fail)
        required=[];optional=[]
        from packaging.requirements import Requirement
        for raw in d.requires or []:
            r=Requirement(raw)
            if r.marker and not r.marker.evaluate({'extra':''}):optional.append(raw);continue
            child=r.name.lower().replace('_','-');assert child in distributions and distributions[child].version in r.specifier
            required.append('pkg:pypi/'+child+'@'+distributions[child].version)
        components.append({'type':'library','bom-ref':ref,'name':name,'version':d.version,'purl':ref,'licenses':[{'expression':expression}],
          'hashes':[{'alg':'SHA-256','content':sha(w)}],'externalReferences':[{'type':'distribution','url':item['wheel']['url']}],
          'properties':[{'name':'provenance:wheel','value':w.name},{'name':'provenance:native-closure','value':'PARTIAL; see BLOCKED static/asset records'}]})
        dependencies.append({'ref':ref,'dependsOn':required+owned})
        licenses.append({'name':name,'version':d.version,'spdx_expression':expression,'spdx_parse_valid':True,'evidence':license_files,'optional_dependencies_not_installed':optional,'packaged_sbom_candidates':sbom_assets})
        checks.append({'name':name,'version':d.version,'wheel_hash_verified':True,'record_files_checked':record_count,'record_mismatches':record_fail,'python_edges_valid':True})
    # Runtime versions are stronger than strings or source defaults, but still not a complete build attestation.
    runtime=json.loads((OUT/'fixed-first/results.json').read_text(encoding='utf-8'))
    versions=runtime['cases'][0]['detail']['versions'];geos=versions['geos']
    components.append({'type':'library','bom-ref':'native:geos:'+geos,'name':'GEOS','version':geos,'licenses':[{'expression':'LGPL-2.1-or-later'}],
       'properties':[{'name':'version:evidence','value':'R2-F01 actual shapely.geos_version_string; license in Shapely Wheel'}]})
    next(d for d in dependencies if d['ref'].startswith('pkg:pypi/shapely@'))['dependsOn'].append('native:geos:'+geos)
    # Source-tag defaults are kept as declared evidence, never claimed to be all actually linked Wheel versions.
    text=(OUT/'thirdparty-versions-current.txt').read_text(encoding='utf-8')
    declared=[{'name':k,'declared_version':v,'source':'thirdparty-versions-current.txt','actual_wheel_link_version':'BLOCKED; source default is not binary attestation'} for k,v in re.findall(r'^ARROW_(\w+)_BUILD_VERSION=(.+)$',text,re.M)]
    unresolved=[{'scope':'PyArrow/DuckDB/NumPy/orjson embedded static code','reason':'No trustworthy per-Wheel build SBOM establishes complete linked transitive versions; source template includes external container image/build cache'},
       {'scope':'pyfiglet font assets','reason':'Per-font headers inventory retained; exact grants/provenance not established for every asset'},
       {'scope':'Windows Python/UCRT/MSVC/system API dependencies','reason':'Resolved direct OS file identities can be recorded, but entire signed OS servicing chain and transitive native closure not proven'},
       {'scope':'Native vulnerability coverage','reason':'Python OSV/pip-audit cannot scan unidentified static versions; unknown is not zero vulnerabilities'}]
    app='verdantrock:oss-01-2-r2:fixed';dependencies.append({'ref':app,'dependsOn':['pkg:pypi/'+n+'@'+distributions[n].version for n in ['pyarrow','duckdb','overturemaps']]})
    bom={'bomFormat':'CycloneDX','specVersion':'1.6','serialNumber':'urn:uuid:'+str(uuid.uuid4()),'version':1,
      'metadata':{'component':{'type':'application','bom-ref':app,'name':'OSS-01.2-R2 isolated fixed runtime','version':'R2'},
          'properties':[{'name':'coverage:python-required','value':'Complete pinned installed base closure; optional extras NOT RUN'},{'name':'coverage:native','value':'BLOCKED: file imports and declared source versions are not complete build provenance'},{'name':'production:authorization','value':'NONE'}]},
      'components':components,'dependencies':dependencies,
      'vulnerabilities':[{'id':'CVE-2026-92287','source':{'name':'Apache Arrow','url':'https://security.apache.org/projects/arrow/CVE-2026-92287.cve.json'},
       'analysis':{'state':'resolved','detail':'Selected PyArrow26.0.1 is beyond vendor fixed boundary26.0.0; R2-F18 verifies default read_kms_url=False. Opt-in still requires application host validation. This is not all-native CVE clearance.'},
       'affects':[{'ref':'pkg:pypi/pyarrow@'+distributions['pyarrow'].version,'versions':[{'version':distributions['pyarrow'].version,'status':'unaffected'}]}]}]}
    refs=[c['bom-ref'] for c in components]+[app];assert len(refs)==len(set(refs))
    assert all(d['ref'] in refs and set(d['dependsOn'])<=set(refs) for d in dependencies)
    schemas={}
    for filename in ['bom-current.schema.json','spdx-current.schema.json','jsf-current.schema.json']:
        j=json.loads((OUT/filename).read_text(encoding='utf-8'));schemas[j['$id']]=Resource.from_contents(j)
    registry=Registry().with_resources(schemas.items())
    schema=json.loads((OUT/'bom-current.schema.json').read_text(encoding='utf-8'))
    validator=jsonschema.Draft7Validator(schema,registry=registry,format_checker=jsonschema.FormatChecker())
    errors=[str(e) for e in validator.iter_errors(bom)]
    # Preserve a failing draft and error evidence if official Schema rejects it.
    write('sbom-schema-first.json',{'status':'FAIL' if errors else 'PASS','errors':errors,'validator':'jsonschema '+md.version('jsonschema'),'schema_sources':list(schemas),'references_valid':True,'component_count':len(components),'native_file_count':len(native)})
    write('sbom-draft.cdx.json',bom)
    if errors:raise ValueError('Official CycloneDX schema validation failed; preserve draft')
    target=ROOT/'docs/acceptance/oss/OSS-01.2-R2_SBOM.cdx.json';assert not target.exists();target.write_text(json.dumps(bom,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for name,value in [('native-assets.json',native),('noncode-assets.json',assets),('license-register.json',licenses),('wheel-record-checks.json',checks),('source-declared-components.json',declared),('native-closure-blockers.json',unresolved),('dependency-tree.json',closure)]:write(name,value)
    write('native-audit-tools.json',{'pefile':md.version('pefile'),'jsonschema':md.version('jsonschema'),'native_pe_parsing':'Imports, delayed imports, architecture and version resources; no claim of static-link completeness','node_dependencies':'NOT APPLICABLE','new_rust_dependencies':'NOT APPLICABLE; existing orjson binary includes Rust code with incomplete native provenance'})
    print(json.dumps({'python_packages':len(distributions),'native_files':len(native),'assets':len(assets),'declared_native_source_versions':len(declared),'sbom_components':len(components),'schema_errors':len(errors),'native_full_closure':'BLOCKED'},indent=2))

if __name__=='__main__':main()
