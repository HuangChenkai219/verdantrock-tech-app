import test from 'node:test';
import assert from 'node:assert/strict';
import {captureView} from '../src/api/acra-capture-view.ts';

test('consumed schema failure never appears as waiting for first approval',()=>{
 const view=captureView({status:'response_schema_stopped',attempt_consumed:true,http_response_received:true,http_status:200,response_bytes:2527,returned_records:7,request_attempts:1,projection_saved:false,sealed_count:0,committed_count:0});
 assert.equal(view.consumed,true);assert.ok(view.authorization.includes('已消耗'));
 assert.ok(view.validation.includes('结构校验未通过'));assert.equal(view.records,'7');
 assert.ok(!view.authorization.includes('等待'));assert.equal(view.button,'本次授权已消耗 · 不可重试');
});

test('unknown host or result quantity is not presented as a successful zero',()=>{
 const view=captureView();assert.equal(view.records,'未知');assert.ok(view.authorization.includes('未知'));
 assert.ok(captureView({status:'wall_timeout_stopped',attempt_consumed:true,returned_records:null}).validation.includes('未取得'));
});
