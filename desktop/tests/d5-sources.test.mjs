import test from 'node:test';
import assert from 'node:assert/strict';
import {sourcePage,observed} from '../src/api/source-flow.ts';
test('source ledger rejects wrong scope, fabricated totals and active network responses',()=>{
 const good={items:[{provider:'osm',country_code:'SG'}],provider:'osm',country_code:'SG',limit:100,offset:0,total:null,next_offset:null,partial:true,real_network_enabled:false};
 assert.equal(sourcePage(good,'SG','osm'),good);
 for(const patch of [{country_code:'MY'},{provider:'google_places'},{total:0},{partial:false},{real_network_enabled:true},{items:[{provider:'osm',country_code:'MY'}]},{next_offset:'100'}])assert.throws(()=>sourcePage({...good,...patch},'SG','osm'));
});
test('missing source facts stay unknown and genuine zero stays zero',()=>{assert.equal(observed(null),'未知 / 未返回');assert.equal(observed(undefined),'未知 / 未返回');assert.equal(observed(0),'0');});
