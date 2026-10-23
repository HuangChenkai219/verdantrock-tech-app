//! Closed material operations; paths, selected names and binary bytes stay native.
use serde::{Deserialize,Serialize};
use serde_json::{json,Map,Value};
use sha2::{Digest,Sha256};
use base64::{Engine,engine::general_purpose::STANDARD};
use crate::bridge::{Bridge,Fault,fault,identifier};

#[derive(Debug,Deserialize,Serialize,Clone,Copy,PartialEq,Eq)]
#[serde(rename_all="snake_case")]
pub enum Kind {Product,Project,Template,Formula,Trial,Folder,Plan,Result,File}
impl Kind {fn plural(self)-> &'static str {match self {Self::Product=>"products",Self::Project=>"projects",Self::Template=>"templates",Self::Formula=>"formulas",Self::Trial=>"trials",Self::Folder=>"folders",Self::Plan=>"plans",Self::Result=>"results",Self::File=>"files"}}}
#[derive(Debug,Deserialize)]
#[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
pub enum MaterialRequest {
 Schema{},Employees{},Stats{},
 List{kind:Kind,product_id:Option<String>,project_id:Option<String>,text:Option<String>,offset:Option<u32>},
 Detail{kind:Kind,id:String},History{kind:Kind,id:String,offset:Option<u32>},
 Create{kind:Kind,operation_id:String,body:Map<String,Value>},
 Update{kind:Kind,id:String,expected_revision:String,operation_id:String,body:Map<String,Value>},
 Upload{operation_id:String,body:Map<String,Value>},
 UploadVersion{id:String,expected_revision:String,operation_id:String,body:Map<String,Value>},
 SaveFile{id:String,revision:String,operation_id:String},PreviewFile{id:String,revision:String},
 Receipt{operation_id:String},SaveStatus{operation_id:String},
}
type Delivery=Option<(String,String,Value)>;
fn bounded(body:&Map<String,Value>)->Result<(),Fault>{if serde_json::to_vec(body).map_err(|_|fault("invalid_input",422))?.len()>65536{Err(fault("request_too_large",422))}else{Ok(())}}
fn metadata(body:&Map<String,Value>,upload:bool)->Result<(),Fault>{
 bounded(body)?;
 if body.keys().any(|k|!matches!(k.as_str(),"product_id"|"project_id"|"folder_id"|"trial_id"|"result_id"|"classification"|"description")&&!(k=="name"&&!upload)){return Err(fault("invalid_file_metadata",422));}
 for key in ["product_id","project_id","folder_id","trial_id","result_id"]{if let Some(value)=body.get(key){if !value.is_null(){identifier(value.as_str().unwrap_or(""))?;}}}
 if let Some(value)=body.get("name"){crate::exports::document_extension(value.as_str().unwrap_or(""))?;}
 Ok(())
}
fn page(query:&mut Vec<(String,String)>,offset:Option<u32>)->Result<(),Fault>{let offset=offset.unwrap_or(0);if offset>10000{return Err(fault("invalid_offset",422));}query.extend([("offset".into(),offset.to_string()),("limit".into(),"100".into())]);Ok(())}
pub(crate) fn route(r:&MaterialRequest)->Result<(String,Vec<(String,String)>,Delivery),Fault>{
 let mut query=vec![];let mut delivery=None;
 let path=match r {
  MaterialRequest::Schema{}=>"/v1/material/schema".into(),MaterialRequest::Employees{}=>"/v1/material/employees".into(),MaterialRequest::Stats{}=>"/v1/material/stats".into(),
  MaterialRequest::List{kind,product_id,project_id,text,offset}=>{page(&mut query,*offset)?;for (key,id) in [("product_id",product_id),("project_id",project_id)]{if let Some(id)=id{query.push((key.into(),identifier(id)?.into()));}}if let Some(text)=text{if text.chars().count()>200{return Err(fault("invalid_text",422));}query.push(("text".into(),text.clone()));}format!("/v1/material/{}",kind.plural())},
  MaterialRequest::Detail{kind,id}=>format!("/v1/material/{}/{}",kind.plural(),identifier(id)?),
  MaterialRequest::History{kind,id,offset}=>{page(&mut query,*offset)?;format!("/v1/material/{}/{}/history",kind.plural(),identifier(id)?)},
  MaterialRequest::Receipt{operation_id}=>format!("/v1/material/operations/{}",identifier(operation_id)?),
  MaterialRequest::Create{kind,operation_id,body}=>{if *kind==Kind::File{return Err(fault("native_upload_required",422));}identifier(operation_id)?;bounded(body)?;delivery=Some((operation_id.clone(),String::new(),json!(body)));format!("/v1/material/{}",kind.plural())},
  MaterialRequest::Update{kind,id,expected_revision,operation_id,body}=>{identifier(id)?;identifier(expected_revision)?;identifier(operation_id)?;bounded(body)?;if *kind==Kind::File{metadata(body,false)?;}delivery=Some((operation_id.clone(),expected_revision.clone(),json!(body)));format!("/v1/material/{}/{id}",kind.plural())},
  _=>return Err(fault("invalid_operation",422)),
 };Ok((path,query,delivery))
}
fn envelope(data:Value)->Value{json!({"api_version":"lead-http.v1","request_id":"native_material_receipt","data":data})}
fn local_status(state:&Bridge,key:&str,value:Value)->Result<(),Fault>{state.saves.lock().map_err(|_|fault("save_status_unavailable",503))?.insert(format!("material:{key}"),value);Ok(())}
fn owner(window:&tauri::WebviewWindow)->Result<usize,Fault>{
 #[cfg(windows)] {Ok(window.hwnd().map_err(|_|fault("file_dialog_failed",503))?.0 as usize)}
 #[cfg(not(windows))] {let _=window;Ok(0)}
}
// History entries are server-owned complete object snapshots. Scan bounded pages
// so saving an older version never silently substitutes the current bytes/name.
async fn version_metadata(state:&Bridge,id:&str,revision:&str)->Result<Value,Fault>{
 let current=state.send(&format!("/v1/material/files/{id}"),&[],true,None).await?;
 if current["data"]["revision"]==revision{return Ok(current["data"].clone());}
 let mut offset=0;
 loop {
  let history=state.send(&format!("/v1/material/files/{id}/history"),&[("offset".into(),offset.to_string()),("limit".into(),"100".into())],true,None).await?;
  let items=history["data"]["items"].as_array().ok_or_else(||fault("invalid_api_response",502))?;
  for item in items {let snapshot=item.get("snapshot").unwrap_or(item);if snapshot["revision"]==revision&&snapshot["id"]==id{return Ok(snapshot.clone());}}
  match history["data"]["next_offset"].as_u64(){Some(next) if next>offset&&next<=10000=>offset=next,_=>break}
 }Err(fault("file_version_not_found",404))
}
fn checked_file(record:&Value,id:&str,revision:&str,bytes:&[u8],sha:&str,mime:&str)->Result<String,Fault>{
 let value=&record["value"];let name=value["name"].as_str().ok_or_else(||fault("invalid_file_metadata",502))?;let ext=crate::exports::document_extension(name)?;
 let expected=match ext.as_str(){"pdf"=>"application/pdf","docx"=>"application/vnd.openxmlformats-officedocument.wordprocessingml.document","xlsx"=>"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","png"=>"image/png",_=>"image/jpeg"};
 if record["id"]!=id||record["revision"]!=revision||value["sha256"]!=sha||value["size"].as_u64()!=Some(bytes.len() as u64)||mime!=expected{return Err(fault("invalid_material_content",502));}Ok(name.into())
}
async fn upload(state:&Bridge,window:&tauri::WebviewWindow,key:String,id:Option<String>,revision:String,body:Map<String,Value>)->Result<Value,Fault>{
 identifier(&key)?;if let Some(id)=&id{identifier(id)?;identifier(&revision)?;}metadata(&body,true)?;state.ensure_material_write()?;state.reserve_material(&key)?;state.isolated_health().await?;
 let owner=owner(window)?;local_status(state,&key,json!({"state":"unknown","operation_id":key,"phase":"selecting"}))?;
 let selected=tauri::async_runtime::spawn_blocking(move||crate::exports::choose_document(owner)).await.map_err(|_|fault("file_dialog_failed",503))??;
 let Some(path)=selected else{let value=json!({"state":"cancelled","operation_id":key});local_status(state,&key,value.clone())?;return Ok(envelope(value));};
 let (name,bytes)=tauri::async_runtime::spawn_blocking(move||crate::exports::read_selected(&path)).await.map_err(|_|fault("file_read_failed",503))??;
 state.ensure_material_write()?;let mut body=body;body.insert("name".into(),json!(name));body.insert("size".into(),json!(bytes.len()));body.insert("sha256".into(),json!(format!("{:x}",Sha256::digest(&bytes))));body.insert("content_base64".into(),json!(STANDARD.encode(bytes)));
 local_status(state,&key,json!({"state":"unknown","operation_id":key,"phase":"dispatching"}))?;
 let path=if let Some(id)=id{format!("/v1/material/files/{id}/versions")}else{"/v1/material/files".into()};
 let response=state.send(&path,&[],true,Some((key.clone(),revision,json!(body)))).await;
 if response.is_ok(){local_status(state,&key,json!({"state":"completed","operation_id":key}))?;}response
}
#[tauri::command]
pub async fn api_material(request:MaterialRequest,window:tauri::WebviewWindow,state:tauri::State<'_,Bridge>)->Result<Value,Fault>{
 match request {
  MaterialRequest::SaveStatus{operation_id}=>{identifier(&operation_id)?;let value=state.saves.lock().map_err(|_|fault("save_status_unavailable",503))?.get(&format!("material:{operation_id}")).cloned().unwrap_or(json!({"state":"not_found","operation_id":operation_id}));Ok(envelope(value))},
  MaterialRequest::Upload{operation_id,body}=>upload(&state,&window,operation_id,None,String::new(),body).await,
  MaterialRequest::UploadVersion{id,expected_revision,operation_id,body}=>upload(&state,&window,operation_id,Some(id),expected_revision,body).await,
  MaterialRequest::PreviewFile{id,revision}=>{
   identifier(&id)?;identifier(&revision)?;state.isolated_health().await?;let record=version_metadata(&state,&id,&revision).await?;
   let value=&record["value"];let name=value["name"].as_str().ok_or_else(||fault("invalid_file_metadata",502))?;let ext=crate::exports::document_extension(name)?;
   let sha=value["sha256"].as_str().ok_or_else(||fault("invalid_file_metadata",502))?;let size=value["size"].as_u64().ok_or_else(||fault("invalid_file_metadata",502))?;
   let mut result=json!({"file_name":name,"sha256":sha,"bytes":size,"preview_state":"metadata_only","mime_type":value["media_type"]});
   if matches!(ext.as_str(),"png"|"jpg"|"jpeg")&&size<=1024*1024 {
    let key=uuid::Uuid::new_v4().to_string();let (bytes,digest,mime)=state.download_material(&id,&revision,&key).await?;checked_file(&record,&id,&revision,&bytes,&digest,&mime)?;
    result["preview_state"]=json!("image");result["mime_type"]=json!(mime);result["data_url"]=json!(format!("data:{mime};base64,{}",STANDARD.encode(bytes)));
   }Ok(envelope(result))
  },
  MaterialRequest::SaveFile{id,revision,operation_id}=>{
   identifier(&id)?;identifier(&revision)?;identifier(&operation_id)?;state.ensure_material_write()?;state.reserve_material(&operation_id)?;state.isolated_health().await?;
   local_status(&state,&operation_id,json!({"state":"unknown","operation_id":operation_id,"phase":"preparing"}))?;
   let result=async {
    let record=version_metadata(&state,&id,&revision).await?;let name=record["value"]["name"].as_str().ok_or_else(||fault("invalid_file_metadata",502))?.to_owned();crate::exports::document_extension(&name)?;
    let owner=owner(&window)?;let selected=tauri::async_runtime::spawn_blocking(move||crate::exports::choose_document_save(&name,owner)).await.map_err(|_|fault("file_dialog_failed",503))??;
    let Some(path)=selected else{return Ok(json!({"state":"cancelled","operation_id":operation_id,"id":id,"revision":revision}));};
    state.ensure_material_write()?;let (bytes,sha,mime)=state.download_material(&id,&revision,&operation_id).await?;checked_file(&record,&id,&revision,&bytes,&sha,&mime)?;
    let size=bytes.len();let file_name=path.file_name().unwrap_or_default().to_string_lossy().into_owned();let expected=sha.clone();
    local_status(&state,&operation_id,json!({"state":"unknown","operation_id":operation_id,"phase":"writing","file_name":file_name}))?;
    tauri::async_runtime::spawn_blocking(move||crate::exports::write_new(&path,&bytes,&expected)).await.map_err(|_|fault("save_write_failed",503))??;
    Ok::<Value,Fault>(json!({"state":"saved","operation_id":operation_id,"id":id,"revision":revision,"file_name":file_name,"sha256":sha,"bytes":size}))
   }.await;
   match result {Ok(value)=>{local_status(&state,&operation_id,value.clone())?;Ok(envelope(value))},Err(error)=>{local_status(&state,&operation_id,json!({"state":"unknown","operation_id":operation_id,"error_code":error.code}))?;Err(error)}}
  },
  other=>{let (path,q,delivery)=route(&other)?;if let Some((key,_,_))=&delivery{state.ensure_material_write()?;state.reserve_material(key)?;}state.isolated_health().await?;state.send(&path,&q,true,delivery).await}
 }
}
#[cfg(test)]mod tests {
 use super::*;const ID:&str="00000000-0000-4000-8000-000000000001";
 #[test]fn material_requests_are_closed(){for input in [json!({"operation":"fetch","url":"http://evil"}),json!({"operation":"list","kind":"../files"}),json!({"operation":"upload","operation_id":ID,"body":{},"path":"C:/x.pdf"}),json!({"operation":"preview_file","id":ID,"revision":ID,"url":"http://evil"})]{assert!(serde_json::from_value::<MaterialRequest>(input).is_err());}}
 #[test]fn renderer_cannot_upload_bytes_name_or_paths(){for key in ["name","path","content_base64","size","sha256","url","role"]{let mut body=Map::new();body.insert(key.into(),json!("forged"));assert!(metadata(&body,true).is_err());}}
 #[test]fn fixed_routes_validate_ids_revisions_and_bounds(){assert!(route(&MaterialRequest::Detail{kind:Kind::File,id:"../secret".into()}).is_err());assert!(route(&MaterialRequest::Update{kind:Kind::Product,id:ID.into(),expected_revision:"0".into(),operation_id:ID.into(),body:Map::new()}).is_err());assert!(route(&MaterialRequest::Create{kind:Kind::File,operation_id:ID.into(),body:Map::new()}).is_err());let (path,_,_)=route(&MaterialRequest::Detail{kind:Kind::Formula,id:ID.into()}).unwrap();assert_eq!(path,format!("/v1/material/formulas/{ID}"));let mut body=Map::new();body.insert("description".into(),json!("x".repeat(65537)));assert!(bounded(&body).is_err());}
 #[test]fn downloads_bind_metadata_to_content_and_type(){let bytes=b"png";let sha=format!("{:x}",Sha256::digest(bytes));let record=json!({"id":ID,"revision":ID,"value":{"name":"evidence.png","sha256":sha,"size":3}});assert!(checked_file(&record,ID,ID,bytes,&sha,"image/png").is_ok());assert!(checked_file(&record,ID,ID,bytes,&sha,"text/html").is_err());assert!(checked_file(&record,ID,ID,b"different",&sha,"image/png").is_err());}
}
