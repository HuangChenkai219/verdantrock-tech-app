"""Bounded static PE/Wheel audit using the existing pefile installation only.

No candidate module import, LoadLibrary, executable launch, database or installation.
System files are reached only through actual import/API-set edges, never a whole-disk scan.
"""
from pathlib import Path
from collections import Counter, deque
import base64, hashlib, json, os, re, struct, sys, zipfile
import pefile

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/oss/evidence/oss_01_2_r3/r3_02'
R2=ROOT/'docs/oss/evidence/oss_01_2_r2'
ENV=ROOT/'.pytest-tmp/oss-01-2-r2/env-fixed'
SITE=ENV/'Lib/site-packages'
WHEEL=ROOT/'.pytest-tmp/oss-01-2-r2/wheelhouse/pyarrow-26.0.1-cp314-cp314-win_amd64.whl'
SYSTEM=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'
PYTHON=Path(sys.base_prefix)
sha=lambda b:hashlib.sha256(b).hexdigest()
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))

def write(name,obj):
    p=OUT/name
    if p.exists():raise FileExistsError(p)
    p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def parse(path):
    raw=path.read_bytes();p=pefile.PE(data=raw,fast_load=True)
    p.parse_data_directories(directories=[0,1,2,6,10,13])
    strings={}
    for group in getattr(p,'FileInfo',[]):
        for info in group:
            for t in getattr(info,'StringTable',[]):
                for k,v in t.entries.items():strings[k.decode('utf-8','replace')]=v.decode('utf-8','replace')
    imports=[{'name':x.dll.decode('ascii','replace'),'symbol_count':len(x.imports),
              'symbols':[s.name.decode('ascii','replace') if s.name else '#'+str(s.ordinal) for s in x.imports]}
              for x in getattr(p,'DIRECTORY_ENTRY_IMPORT',[])]
    delay=[{'name':x.dll.decode('ascii','replace'),'symbol_count':len(x.imports),
            'symbols':[s.name.decode('ascii','replace') if s.name else '#'+str(s.ordinal) for s in x.imports]}
            for x in getattr(p,'DIRECTORY_ENTRY_DELAY_IMPORT',[])]
    exports=[{'name':x.name.decode('ascii','replace') if x.name else None,'ordinal':x.ordinal,
              'rva':x.address,'forwarder':x.forwarder.decode('ascii','replace') if x.forwarder else None}
             for x in getattr(getattr(p,'DIRECTORY_ENTRY_EXPORT',None),'symbols',[])]
    pdb=[]
    for d in getattr(p,'DIRECTORY_ENTRY_DEBUG',[]):
        if d.struct.Type==2:
            b=raw[d.struct.PointerToRawData:d.struct.PointerToRawData+d.struct.SizeOfData]
            if b.startswith(b'RSDS') and len(b)>=24:
                name=b[24:].split(b'\0')[0]
                pdb.append({'format':'RSDS','guid_raw':b[4:20].hex(),'age':struct.unpack_from('<I',b,20)[0],
                            'pdb_basename':name.decode('utf-8','replace').replace('\\','/').split('/')[-1],
                            'original_path_sha256':sha(name),'file_offset':d.struct.PointerToRawData})
    version={k:strings.get(k) for k in ['FileVersion','ProductVersion','OriginalFilename','CompanyName','ProductName']}
    fixed=[]
    for f in getattr(p,'VS_FIXEDFILEINFO',[]):
        fixed.append({'file_version':'.'.join(str(x) for x in [f.FileVersionMS>>16,f.FileVersionMS&65535,f.FileVersionLS>>16,f.FileVersionLS&65535]),
                      'product_version':'.'.join(str(x) for x in [f.ProductVersionMS>>16,f.ProductVersionMS&65535,f.ProductVersionLS>>16,f.ProductVersionLS&65535])})
    data={'file':str(path),'name':path.name,'sha256':sha(raw),'bytes':len(raw),'pe_type':'PE32+' if p.OPTIONAL_HEADER.Magic==0x20b else 'PE32',
          'machine':hex(p.FILE_HEADER.Machine),'architecture':'x64' if p.FILE_HEADER.Machine==0x8664 else 'OTHER',
          'version_resource':version,'all_version_strings':strings,'fixed_version_info':fixed,
          'version_evidence':'resource bytes only; not independent publisher/signature proof',
          'linker_version':f'{p.OPTIONAL_HEADER.MajorLinkerVersion}.{p.OPTIONAL_HEADER.MinorLinkerVersion}',
          'coff_timestamp_untrusted':p.FILE_HEADER.TimeDateStamp,'subsystem':p.OPTIONAL_HEADER.Subsystem,
          'dll_characteristics':hex(p.OPTIONAL_HEADER.DllCharacteristics),
          'security_directory_present':bool(p.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size),'authenticode_validation':'NOT RUN',
          'pdb_codeview':pdb,'sections':[{'name':s.Name.rstrip(b'\0').decode('ascii','replace'),'raw_offset':s.PointerToRawData,'raw_size':s.SizeOfRawData} for s in p.sections],
          'imports':imports,'delay_imports':delay,'exports_count':len(exports),'exports_sha256':sha(json.dumps(exports,sort_keys=True).encode()),
          'parser_warnings':p.get_warnings()}
    p.close();return data,exports,raw

def apisets():
    path=SYSTEM/'apisetschema.dll';raw=path.read_bytes();p=pefile.PE(data=raw,fast_load=True)
    section=next(s for s in p.sections if s.Name.rstrip(b'\0')==b'.apiset');data=section.get_data();p.close()
    ver,size,flags,count,entryoff,hashoff,hashfactor=struct.unpack_from('<7I',data,0)
    if ver!=6 or size>len(data) or count>5000:raise ValueError('Unsupported/bad API-set schema')
    def text(off,n):
        if off+n>size or n%2:raise ValueError('API-set range')
        return data[off:off+n].decode('utf-16-le')
    result={}
    for i in range(count):
        f,no,nl,hl,vo,vc=struct.unpack_from('<6I',data,entryoff+i*24)
        values=[]
        for j in range(vc):
            vf,ao,al,ho,hlen=struct.unpack_from('<5I',data,vo+j*20)
            values.append({'alias':text(ao,al),'host':text(ho,hlen)})
        result[text(no,nl).lower()+'.dll']=values
    return result,{'path':str(path),'sha256':sha(raw),'bytes':len(raw),'schema_version':ver,'contracts_in_schema':len(result),
                   'method':'pure struct decoding of .apiset section; no Windows Loader call'}

def main():
    old=load(R2/'native-assets.json');members={};membership=[];metadata=[];exports={};fingerprints=[];hash_errors=[]
    selected=load(R2/'fixed-selection.json');assert WHEEL.name==selected['wheel']['filename'] and WHEEL.stat().st_size==selected['wheel']['size']
    with zipfile.ZipFile(WHEEL) as z:
        for i in z.infolist():
            if i.is_dir():continue
            if i.filename.lower().endswith(('.dll','.pyd','.exe')):
                b=z.read(i);members[i.filename]={'sha256':sha(b),'bytes':len(b),'mz':b.startswith(b'MZ')}
        for row in old:
            path=(SITE/row['path']).resolve();assert path.is_relative_to(ENV.resolve())
            info,exp,raw=parse(path);info['owner']=row['owner'];info['installed_relative_path']=row['path']
            historical=info['sha256']==row['sha256'] and info['bytes']==row['bytes']
            member=members.get(row['path']);belongs=bool(row['owner']=='pyarrow' and member and member['sha256']==info['sha256'] and member['bytes']==info['bytes'])
            if not historical:hash_errors.append(row['path'])
            membership.append({'owner':row['owner'],'path':row['path'],'sha256':info['sha256'],'bytes':info['bytes'],
                               'historical_match':historical,'target_wheel_member':belongs,
                               'origin':'TARGET_WHEEL' if belongs else 'OTHER_R2_PACKAGE_OR_GENERATED_SCRIPT',
                               'note':'Not included in target Wheel closure' if not belongs else 'ZIP member and installed file exact-byte match'})
            info['target_wheel_member']=belongs;metadata.append(info);exports[str(path)]=exp
            if belongs:
                patterns={
                  'OpenSSL':rb'OpenSSL [0-9]+\.[0-9]+\.[0-9]+[a-z]?(?: [0-9]{1,2} [A-Za-z]{3} [0-9]{4})?',
                  'gRPC':rb'grpc-c\+\+/[0-9]+\.[0-9]+\.[0-9]+',
                  'AWS SDK C++':rb'aws-sdk-cpp/[0-9]+\.[0-9]+\.[0-9]+',
                  'zlib':rb'zlib [0-9]+\.[0-9]+\.[0-9]+',
                  'Zstandard':rb'[Zz]std [v]?[0-9]+\.[0-9]+\.[0-9]+',
                  'libcurl':rb'libcurl/[0-9]+\.[0-9]+\.[0-9]+'
                }
                for component,pattern in patterns.items():
                    seen=set()
                    for hit in re.finditer(pattern,raw):
                        value=hit.group().decode('ascii','replace')
                        if value in seen:continue
                        seen.add(value);fingerprints.append({'file':str(path),'sha256':info['sha256'],'component':component,'text':value,
                            'file_offset':hit.start(),'confidence':'STRONG_INFERENCE','limitation':'version string is not signed build provenance; no complete static dependency proof'})
                for component,token in {'Brotli':b'BrotliDecoder','Zstandard':b'ZSTD_','zlib':b'zlib','LZ4':b'LZ4_','Snappy':b'snappy',
                         'bzip2':b'BZ2_','Protobuf':b'protobuf','gRPC':b'grpc','Abseil':b'absl','RE2':b're2',
                         'mimalloc':b'mimalloc','Apache Thrift':b'Thrift','OpenSSL':b'OpenSSL'}.items():
                    offsets=[];start=0
                    while len(offsets)<4:
                        pos=raw.find(token,start)
                        if pos<0:break
                        offsets.append(pos);start=pos+len(token)
                    if offsets:fingerprints.append({'file':str(path),'sha256':info['sha256'],'component':component,'token':token.decode(),
                         'sample_offsets':offsets,'confidence':'POSSIBLE','actual_version':None,
                         'limitation':'token may be documentation/error text; absence or presence alone does not prove linked code/version'})
    target=[m for m in metadata if m['target_wheel_member']]
    names={m['installed_relative_path'] for m in target};unaccounted=sorted(set(members)-names)
    write('pe-membership.json',{'historical_count':len(old),'owner_counts':dict(Counter(m['owner'] for m in membership)),
          'target_wheel':{'filename':WHEEL.name,'sha256_from_prior_verified_evidence':selected['wheel']['digests']['sha256'],'size':WHEEL.stat().st_size},
          'target_pe_members':len(members),'confirmed_installed_target_pe':len(target),'unaccounted_target_members':unaccounted,
          'duplicate_historical_paths':len(old)-len({m['owner']+':'+m['path'] for m in old}),'historical_mismatches':hash_errors,'files':membership})
    write('pe-metadata.json',metadata);write('pe-exports.json',exports);write('binary-component-fingerprints.json',fingerprints)
    if hash_errors or unaccounted:raise ValueError('File attribution/integrity mismatch; stop closure')
    contracts,api_meta=apisets();used_contracts={};nodes={};edges=[];frontier=[];queue=deque();processed=set();candidate_cache={}
    wheel_by_name={Path(m['file']).name.lower():Path(m['file']) for m in target}
    root_paths={str(Path(m['file']).resolve()) for m in target}
    def classify(path):
        name=path.name.lower()
        if path.is_relative_to((SITE/'pyarrow').resolve()):return 'A_WHEEL_INTERNAL'
        if name.startswith(('vcruntime','msvcp','ucrtbase','concrt','msvcr')):return 'E_MSVC_UCRT_RUNTIME'
        if path.is_relative_to(PYTHON.resolve()):return 'D_PYTHON_RUNTIME'
        if path.is_relative_to(SYSTEM.resolve()):return 'C_WINDOWS_SYSTEM'
        return 'H_UNKNOWN'
    def add(path,depth,via):
        key=str(path.resolve())
        if key not in nodes:
            if len(nodes)>=180:frontier.append({'path':key,'depth':depth,'reason':'180 physical-node safety bound'});return
            info,ex,_=parse(Path(key));exports.setdefault(key,ex)
            nodes[key]={'id':key,'depth':depth,'category':classify(Path(key)),'metadata':info,'via':via,
                        'confidence':'CONFIRMED' if key in root_paths else 'STRONG_INFERENCE',
                        'resolution_scope':'static possible file; actual loader context/signatures not validated'}
            queue.append(key)
    for m in target:add(Path(m['file']),0,'verified Wheel member')
    def resolve(name):
        low=name.lower()
        if low in candidate_cache:return candidate_cache[low]
        if low in wheel_by_name:candidates=[wheel_by_name[low]]
        else:candidates=[p for base in [PYTHON,PYTHON/'DLLs',SYSTEM] if (p:=base/name).is_file()]
        unique={str(p.resolve()):p.resolve() for p in candidates};candidate_cache[low]=list(unique.values());return candidate_cache[low]
    while queue:
        key=queue.popleft()
        if key in processed:continue
        processed.add(key);node=nodes[key]
        if node['depth']>=12:frontier.append({'path':key,'reason':'12 physical import-depth bound'});continue
        for kind in ['imports','delay_imports']:
            deps=[(d['name'],kind) for d in node['metadata'][kind]]
            if kind=='imports':
                deps.extend((f['forwarder'].split('.')[0]+'.dll','export_forwarder') for f in exports[key] if f['forwarder'])
            for name,edge_kind in sorted(set(deps)):
                low=name.lower();contract=contracts.get(low)
                if low.startswith(('api-ms-win-','ext-ms-win-')):
                    used_contracts[low]={'name':low,'hosts':contract,'status':'PASS' if contract else 'UNKNOWN',
                        'confidence':'CONFIRMED' if contract else 'UNKNOWN','scope':'current host schema, not guaranteed on other Windows releases'}
                    edges.append({'from':key,'import':name,'kind':edge_kind,'to':'apiset:'+low,'category':'C_WINDOWS_API_SET','confidence':'CONFIRMED' if contract else 'UNKNOWN'})
                    targets=sorted({x['host'] for x in contract or [] if x['host']})
                    if not targets:frontier.append({'from':key,'import':name,'reason':'API-set contract absent or no host'} )
                    for host in targets:
                        found=resolve(host)
                        edges.append({'from':'apiset:'+low,'import':host,'kind':'schema_possible_host','targets':[str(p) for p in found],
                                      'alias_context':contract,'confidence':'STRONG_INFERENCE' if found else 'UNKNOWN'})
                        for path in found:add(path,node['depth']+1,'API-set host')
                else:
                    found=resolve(name)
                    edge={'from':key,'import':name,'kind':edge_kind,'targets':[str(p) for p in found],
                          'resolution':'MULTIPLE_CANDIDATES' if len(found)>1 else 'CANDIDATE_FOUND' if found else 'UNRESOLVED',
                          'confidence':'STRONG_INFERENCE' if len(found)==1 else 'UNKNOWN'}
                    edges.append(edge)
                    if not found:frontier.append({'from':key,'import':name,'reason':'not in bounded Wheel/Python/System32 candidate paths'})
                    for path in found:add(path,node['depth']+1,edge_kind)
    write('apiset-resolution.json',{'schema':api_meta,'used_contracts':used_contracts})
    write('recursive-dependency-graph.json',{'roots':sorted(root_paths),'physical_nodes':list(nodes.values()),'edges':edges,'unresolved_frontier':frontier,
         'bounds':{'max_physical_nodes':180,'max_physical_depth':12},'static_edges_only':True,
         'limitations':['Does not emulate Windows search/SxS/package isolation, importer aliases, activation contexts or LoadLibrary.',
                       'Every ambiguous runtime candidate remains distinct; no path guessed as actual loaded library.',
                       'API-set mapping is the current host schema; not all supported Windows versions.',
                       'Export forwarders included; dynamic symbol/function-pointer/plugin loads may be invisible.',
                       'No binaries or candidate packages executed/imported. No static link completeness inferred.']})
    write('native-analysis-summary.json',{'tool':'pefile','version':pefile.__version__,'tool_file':pefile.__file__,
          'historical_pe':len(old),'target_pe':len(target),'other_historical_pe':len(old)-len(target),
          'target_metadata_version_resources':sum(bool(m['all_version_strings']) for m in target),'target_exports':sum(m['exports_count'] for m in target),
          'physical_recursive_nodes':len(nodes),'node_categories':dict(Counter(n['category'] for n in nodes.values())),
          'edges':len(edges),'used_apisets':len(used_contracts),'unresolved_frontier':len(frontier),
          'fingerprint_rows':len(fingerprints),'complete_native_closure':'BLOCKED','executed_candidate_pe':False})
    print(json.dumps(load(OUT/'native-analysis-summary.json'),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
