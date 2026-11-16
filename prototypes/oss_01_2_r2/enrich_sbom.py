"""Append non-code asset identities to R2 SBOM; retain the first validated draft."""
from pathlib import Path
import json,sys
import jsonschema
from referencing import Registry,Resource
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'docs/oss/evidence/oss_01_2_r2'

def main():
    target=ROOT/'docs/acceptance/oss/OSS-01.2-R2_SBOM.cdx.json'
    bom=json.loads(target.read_text(encoding='utf-8'));assert bom['version']==1
    assets=json.loads((OUT/'noncode-assets.json').read_text(encoding='utf-8'))
    for asset in assets:
        ref='asset:'+asset['owner']+'/'+asset['path']
        bom['components'].append({'type':'file','bom-ref':ref,'name':asset['path'],
          'hashes':[{'alg':'SHA-256','content':asset['sha256']}],
          'properties':[{'name':'asset:license','value':asset['license_coverage']},{'name':'asset:owner','value':asset['owner']}]})
        dep=next(d for d in bom['dependencies'] if d['ref'].startswith('pkg:pypi/'+asset['owner']+'@'))
        dep['dependsOn'].append(ref)
    bom['version']=2
    bom['metadata']['properties'].append({'name':'provenance:source-commit','value':'Wheel cpp_build_info git_id differs from final annotated release tag commit; official comparison query404. Origin hash matches official PyPI, but exact source-build binding remains BLOCKED; no maliciousness inferred.'})
    schemas={}
    for name in ['bom-current.schema.json','spdx-current.schema.json','jsf-current.schema.json']:
        data=json.loads((OUT/name).read_text(encoding='utf-8'));schemas[data['$id']]=Resource.from_contents(data)
    registry=Registry().with_resources(schemas.items())
    schema=json.loads((OUT/'bom-current.schema.json').read_text(encoding='utf-8'))
    errors=[str(e) for e in jsonschema.Draft7Validator(schema,registry=registry,format_checker=jsonschema.FormatChecker()).iter_errors(bom)]
    assert not errors,errors
    refs={c['bom-ref'] for c in bom['components']}|{bom['metadata']['component']['bom-ref']}
    assert len(refs)==len(bom['components'])+1
    assert all(d['ref'] in refs and set(d['dependsOn'])<=refs for d in bom['dependencies'])
    sys.path.append(str(ROOT/'.pytest-tmp/oss-01-2-r1/scanner-env/Lib/site-packages'))
    from cyclonedx.model.bom import Bom
    model=Bom.from_json(bom);assert model is not None and model.validate()
    target.write_text(json.dumps(bom,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    result={'status':'PASS','version':2,'schema_errors':errors,'model_validation':True,'references_valid':True,'components':len(bom['components']),'native_files':68,'noncode_assets':len(assets),'complete_native_supply_chain':'BLOCKED','first_draft_preserved':'sbom-draft.cdx.json'}
    p=OUT/'sbom-final-validation.json';assert not p.exists();p.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
