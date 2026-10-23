import test from 'node:test';
import assert from 'node:assert/strict';
import {changeCountry,regionOptions,defaultValue,prepareValue} from '../src/api/config-form.ts';
test('country switch removes stale region, parent and bbox without inventing a catalog',()=>{
 assert.deepEqual(changeCountry({country_code:'SG',parent_id:'parent',bbox:[1,2,3,4],region:'old',industry:'concrete'},'MY'),{country_code:'MY',parent_id:null,bbox:null,region:'',industry:'concrete'});
});
test('region options retain real IDs and labels from only the selected country',()=>{
 const regions=[{id:'p',value:{country_code:'SG',key:'west',name:'West',level:'state'}},{id:'c',value:{country_code:'SG',key:'city',name:'City',level:'city',parent_id:'p'}},{id:'m',value:{country_code:'MY',key:'other',name:'Other'}}];
 assert.deepEqual(regionOptions(regions,'SG').map(r=>[r.id,r.label]),[['p','West'],['c','West › City']]);
});
test('new defaults contain no record UUID or invented country/region directory',()=>{
 const value=defaultValue({properties:{country_code:{type:'string'},parent_id:{anyOf:[{type:'string'},{type:'null'}],default:null},enabled:{type:'boolean',default:true}}});
 assert.deepEqual(value,{country_code:'',parent_id:null,enabled:true});assert.equal('id' in value,false);
});
test('multiline editing preserves pending newlines until explicit submission',()=>{
 assert.deepEqual(prepareValue({terms:['ready mix','','预拌混凝土',''],exclusions:['contractor','']}),{terms:['ready mix','预拌混凝土'],exclusions:['contractor']});
});
