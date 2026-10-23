//! Fixed typed-configuration transport. Business validation stays in M3.1.
use serde::{Deserialize,Serialize};
use serde_json::Value;
use crate::bridge::{Bridge,Fault,fault,identifier};
#[derive(Debug,Deserialize,Serialize)]
#[serde(rename_all="snake_case")]
pub enum Kind {Country,Region,Industry,Keyword,SearchRule,Provider,ExecutionPolicy}
#[derive(Debug,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct Body {kind:Kind,value:serde_json::Map<String,Value>}
#[derive(Debug,Deserialize)]
#[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
pub enum ConfigRequest {
 Schema{},List{kind:Kind,offset:Option<u32>},Detail{id:String},History{id:String,offset:Option<u32>},Activation{id:String},Receipt{operation_id:String},
 Create{operation_id:String,body:Body},Update{operation_id:String,id:String,expected_revision:String,body:Body},Batch{operation_id:String,items:Vec<Body>},
}
type Delivery=Option<(String,String,Value)>;
pub(crate) fn route(r:&ConfigRequest)->Result<(String,Vec<(String,String)>,Delivery),Fault>{
 let mut query=vec![];let mut write=None;
 let path=match r {
  ConfigRequest::Schema{}=>"/v1/configuration-schema".into(),
  ConfigRequest::List{kind,offset}=>{if offset.unwrap_or(0)>10000{return Err(fault("invalid_offset",422));}query.extend([("kind".into(),serde_json::to_value(kind).unwrap().as_str().unwrap().into()),("limit".into(),"100".into()),("offset".into(),offset.unwrap_or(0).to_string())]);"/v1/configurations".into()},
  ConfigRequest::Detail{id}=>format!("/v1/configurations/{}",identifier(id)?),
  ConfigRequest::History{id,offset}=>{if offset.unwrap_or(0)>10000{return Err(fault("invalid_offset",422));}query.extend([("limit".into(),"100".into()),("offset".into(),offset.unwrap_or(0).to_string())]);format!("/v1/configurations/{}/history",identifier(id)?)},
  ConfigRequest::Activation{id}=>format!("/v1/configurations/{}/activation",identifier(id)?),
  ConfigRequest::Receipt{operation_id}=>format!("/v1/configurations/operations/{}",identifier(operation_id)?),
  ConfigRequest::Create{operation_id,body}=>{identifier(operation_id)?;write=Some((operation_id.clone(),String::new(),serde_json::to_value(body).unwrap()));"/v1/configurations".into()},
  ConfigRequest::Update{operation_id,id,expected_revision,body}=>{
   identifier(operation_id)?;identifier(id)?;
   if expected_revision.parse::<u64>().map(|n|n.to_string()!=*expected_revision).unwrap_or(true){return Err(fault("invalid_revision",422));}
   write=Some((operation_id.clone(),expected_revision.clone(),serde_json::to_value(body).unwrap()));format!("/v1/configurations/{id}")
  },
  ConfigRequest::Batch{operation_id,items}=>{identifier(operation_id)?;if items.is_empty()||items.len()>20{return Err(fault("invalid_input",422));}write=Some((operation_id.clone(),String::new(),serde_json::json!({"items":items})));"/v1/configurations/batch".into()},
 };
 if write.as_ref().is_some_and(|(_,_,v)|v.to_string().len()>65536){return Err(fault("request_too_large",422));}
 Ok((path,query,write))
}
#[tauri::command]
pub async fn api_config(request:ConfigRequest,state:tauri::State<'_,Bridge>)->Result<Value,Fault>{
 let (path,query,write)=route(&request)?;
 if let Some((key,_,_))=&write{state.reserve_config(key)?;}
 state.isolated_health().await?;
 state.send(&path,&query,true,write).await
}
