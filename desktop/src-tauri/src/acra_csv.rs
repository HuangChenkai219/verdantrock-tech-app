//! Only a user-selected CSV crosses this bridge; no Renderer paths or bytes.
use serde::{Deserialize,Serialize};
use serde_json::{Value,json};
use std::{io::{Read,Seek,SeekFrom},path::Path,collections::HashMap,sync::{Mutex,OnceLock,atomic::{AtomicBool,Ordering}}};
use sha2::{Sha256,Digest};
use crate::bridge::{Bridge,Fault,fault,identifier};
use std::{pin::Pin,task::{Context,Poll},future::Future};

type Source=(std::fs::File,Vec<std::fs::File>);
type Chunk=(Vec<u8>,Source);
// Uses the already bundled HTTP body contract, without fetching a new runtime
// or doing synchronous disk I/O on the UI/async request thread.
struct FileBody {source:Option<Source>,pending:Option<tauri::async_runtime::JoinHandle<std::io::Result<Chunk>>>}
impl http_body::Body for FileBody {
 type Data=bytes::Bytes;type Error=std::io::Error;
 fn poll_frame(self:Pin<&mut Self>,cx:&mut Context<'_>)->Poll<Option<Result<http_body::Frame<Self::Data>,Self::Error>>>{
  let this=self.get_mut();
  if this.pending.is_none(){let Some((mut file,parents))=this.source.take() else{return Poll::Ready(None)};
   this.pending=Some(tauri::async_runtime::spawn_blocking(move||{let mut data=vec![0u8;65536];let n=file.read(&mut data)?;data.truncate(n);Ok((data,(file,parents)))}));
  }
  let result=match Pin::new(this.pending.as_mut().unwrap()).poll(cx){Poll::Pending=>return Poll::Pending,Poll::Ready(v)=>v};
  this.pending=None;
  match result {Ok(Ok((data,source)))=>{if data.is_empty(){return Poll::Ready(None);}this.source=Some(source);Poll::Ready(Some(Ok(http_body::Frame::data(data.into()))))},Ok(Err(e))=>Poll::Ready(Some(Err(e))),Err(e)=>Poll::Ready(Some(Err(std::io::Error::other(e))))}
 }
}

pub(crate) const MAXIMUM:u64=128*1024*1024;
#[derive(Debug,Deserialize,Serialize,Clone,PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Metadata {dataset_id:String,source_url:String,downloaded_at:String,source_version:String,license_url:String,classification:Classification}
#[derive(Debug,Deserialize,Serialize,Clone,PartialEq)]
#[serde(rename_all="snake_case")]
pub enum Classification {SyntheticFixture,RealOfficialCsv}
#[derive(Debug,Deserialize)]
#[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
pub enum CsvRequest {Catalog{},Imports{},Detail{id:String},Receipt{operation_id:String},Select{metadata:Metadata},Confirm{selection_id:String,operation_id:String},Cancel{selection_id:String}}

pub(crate) fn checked_metadata(m:&Metadata)->Result<(),Fault>{
 if m.dataset_id!="d_c0650f23e94c42e7a20921f4c5b75c24"||m.source_url!="https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view"
  ||m.license_url!="https://data.gov.sg/open-data-licence"||m.source_version.is_empty()||m.source_version.len()>200||m.source_version.chars().any(char::is_control)
  ||chrono::DateTime::parse_from_rfc3339(&m.downloaded_at).is_err(){return Err(fault("invalid_csv_metadata",422));} Ok(())
}
pub(crate) fn selected_csv(path:&Path)->Result<(std::fs::File,Vec<std::fs::File>,u64,String),Fault>{
 if path.extension().and_then(|x|x.to_str()).is_none_or(|x|!x.eq_ignore_ascii_case("csv")){return Err(fault("file_type_not_allowed",422));}
 let parents=crate::exports::pin_parents(path)?;
 let mut options=std::fs::OpenOptions::new();options.read(true);
 #[cfg(windows)] {use std::os::windows::fs::OpenOptionsExt;use windows_sys::Win32::Storage::FileSystem::*;options.share_mode(FILE_SHARE_READ).custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);}
 let mut file=options.open(path).map_err(|_|fault("csv_read_failed",422))?;let meta=file.metadata().map_err(|_|fault("csv_read_failed",422))?;
 if !meta.is_file()||meta.len()==0||meta.len()>MAXIMUM{return Err(fault("file_size_invalid",422));}
 #[cfg(windows)] {use std::os::windows::fs::MetadataExt;use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;if meta.file_attributes()&FILE_ATTRIBUTE_REPARSE_POINT!=0{return Err(fault("file_path_invalid",422));}}
 let mut digest=Sha256::new();let mut count=0u64;let mut buffer=[0u8;65536];
 loop{let n=file.read(&mut buffer).map_err(|_|fault("csv_read_failed",422))?;if n==0{break;}count+=n as u64;if count>MAXIMUM{return Err(fault("file_size_invalid",422));}digest.update(&buffer[..n]);}
 if count!=meta.len(){return Err(fault("csv_file_changed",422));}file.seek(SeekFrom::Start(0)).map_err(|_|fault("csv_read_failed",422))?;
 Ok((file,parents,count,format!("{:x}",digest.finalize())))
}

const REGISTERED_SHA:&str="f95687759df45b5fc1c1995953ba861294882f8f86d20852799c9f7de9afa547";
fn registered_metadata()->Metadata {Metadata{dataset_id:"d_c0650f23e94c42e7a20921f4c5b75c24".into(),source_url:"https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view".into(),downloaded_at:"2026-10-25T05:17:00Z".into(),source_version:"2026-10-14".into(),license_url:"https://data.gov.sg/open-data-licence".into(),classification:Classification::RealOfficialCsv}}
fn registered_match(metadata:&Metadata,size:u64,sha:&str)->Result<(),Fault>{if *metadata!=registered_metadata()||size!=45802100||sha!=REGISTERED_SHA{return Err(fault("csv_asset_unregistered",422));}Ok(())}
fn selection_authorized(expected:&str,current:&str,expires:i64,now:i64)->Result<(),Fault>{if now>=expires{return Err(fault("csv_selection_expired",422));}if expected!=current{return Err(fault("csv_identity_changed",403));}Ok(())}
struct Selection {source:Source,metadata:Metadata,size:u64,sha:String,identity:String,owner:String,expires:i64}
fn take_selection(store:&Mutex<HashMap<String,Selection>>,id:&str)->Result<Selection,Fault>{store.lock().map_err(|_|fault("csv_selection_invalid",503))?.remove(id).ok_or_else(||fault("csv_selection_invalid",422))}
static SELECTIONS:OnceLock<Mutex<HashMap<String,Selection>>>=OnceLock::new();
static PICKER_ACTIVE:AtomicBool=AtomicBool::new(false);
struct PickerGuard;
impl Drop for PickerGuard{fn drop(&mut self){PICKER_ACTIVE.store(false,Ordering::SeqCst);}}
fn selections()->&'static Mutex<HashMap<String,Selection>>{SELECTIONS.get_or_init(||{
 // One bounded janitor releases expired read-only handles even without another UI action.
 std::thread::spawn(||loop{std::thread::sleep(std::time::Duration::from_secs(15));if let Some(slots)=SELECTIONS.get(){if let Ok(mut slots)=slots.lock(){slots.retain(|_,v|v.expires>chrono::Utc::now().timestamp());}}});
 Mutex::new(HashMap::new())})}
async fn owner_identity(state:&Bridge)->Result<(String,Value),Fault>{let session=state.send("/v1/session",&[],true,None).await?;let p=session["data"].clone();Ok((format!("{}:{}",state.csv_identity_fingerprint()?,p),p))}
async fn identity(state:&Bridge)->Result<(String,String),Fault>{
 state.ensure_csv_write()?;
 let(owner,p)=owner_identity(state).await?;
 let employee=p["employee_id"].as_str().filter(|v|!v.is_empty()).ok_or_else(||fault("csv_identity_changed",403))?;
 if p["role"]!="admin"||!p["countries"].as_array().is_some_and(|v|v.iter().any(|c|c=="SG")){return Err(fault("scope_forbidden",403));}
 let catalog=state.send("/v1/experience/acra-csv/catalog",&[],true,None).await?;let data=&catalog["data"];let asset=&data["registered_asset"];
 if data["reception"]["workspace_enabled"]!=true||data["reception"]["service_configured"]!=true{return Err(fault("csv_workspace_write_disabled",403));}
 if data["reception"]["session_allowed"]!=true{return Err(fault("scope_forbidden",403));}
 if data["can_receive_real"]!=true{return Err(fault("csv_source_rights_insufficient",403));}
 if asset["size"]!=45802100u64||asset["sha256"]!=REGISTERED_SHA{return Err(fault("csv_asset_unregistered",403));}
 let m:Metadata=serde_json::from_value(json!({"dataset_id":asset["dataset_id"],"source_url":asset["source_url"],"source_version":asset["source_version"],"downloaded_at":asset["downloaded_at"],"license_url":asset["license_url"],"classification":asset["classification"]})).map_err(|_|fault("csv_asset_unregistered",403))?;
 registered_match(&m,45802100,REGISTERED_SHA)?;
 Ok((format!("{}:{}",owner,data),employee.into()))
}
fn rehash(mut source:Source)->Result<(Source,u64,String),Fault>{let file=&mut source.0;file.seek(SeekFrom::Start(0)).map_err(|_|fault("csv_read_failed",422))?;let mut hash=Sha256::new();let mut count=0;let mut buf=[0u8;65536];loop{let n=file.read(&mut buf).map_err(|_|fault("csv_read_failed",422))?;if n==0{break;}count+=n as u64;if count>MAXIMUM{return Err(fault("csv_file_changed",422));}hash.update(&buf[..n]);}file.seek(SeekFrom::Start(0)).map_err(|_|fault("csv_read_failed",422))?;Ok((source,count,format!("{:x}",hash.finalize())))}
#[tauri::command]
pub async fn api_acra_csv(request:CsvRequest,window:tauri::WebviewWindow,state:tauri::State<'_,Bridge>)->Result<Value,Fault>{
 // IPC fallback can duplicate delivery. Reserve before the first await or token
 // consumption so a duplicate never returns a definitive pre-upload failure
 // while the original confirmation may still commit.
 if let CsvRequest::Confirm{selection_id,operation_id}=&request{
  identifier(selection_id)?;identifier(operation_id)?;
  if selection_id==operation_id||uuid::Uuid::parse_str(operation_id).map(|v|v.get_version_num()!=4).unwrap_or(true){return Err(fault("invalid_identifier",422));}
  state.reserve_control(&format!("csv:{operation_id}"))?;
 }
 if !matches!(&request,CsvRequest::Cancel{..}){state.isolated_health().await?;}
 match request {
  CsvRequest::Catalog{}=>state.send("/v1/experience/acra-csv/catalog",&[],true,None).await,
  CsvRequest::Imports{}=>state.send("/v1/experience/acra-csv/imports",&[],true,None).await,
  CsvRequest::Detail{id}=>state.send(&format!("/v1/experience/acra-csv/imports/{}",identifier(&id)?),&[],true,None).await,
  CsvRequest::Receipt{operation_id}=>state.send(&format!("/v1/experience/acra-csv/operations/{}",identifier(&operation_id)?),&[],true,None).await,
  CsvRequest::Cancel{selection_id}=>{identifier(&selection_id)?;let owner=format!("{}:",state.csv_identity_fingerprint()?);let mut slots=selections().lock().map_err(|_|fault("csv_selection_invalid",503))?;if let Some(v)=slots.get(&selection_id){if !v.owner.starts_with(&owner){return Err(fault("csv_identity_changed",403));}}slots.remove(&selection_id);Ok(json!({"api_version":"lead-http.v1","request_id":"native_csv_cancelled","data":{"state":"cancelled"}}))},
  CsvRequest::Select{metadata}=>{
   checked_metadata(&metadata)?;registered_match(&metadata,45802100,REGISTERED_SHA)?;
   let (binding,employee)=identity(&state).await?;let(selection_owner,_)=owner_identity(&state).await?;
   {let mut slots=selections().lock().map_err(|_|fault("csv_selection_invalid",503))?;slots.retain(|_,v|v.expires>chrono::Utc::now().timestamp()&&v.identity==binding);if slots.len()>=4{return Err(fault("csv_selection_limit",422));}}
   if PICKER_ACTIVE.compare_exchange(false,true,Ordering::SeqCst,Ordering::SeqCst).is_err(){return Err(fault("csv_selection_limit",422));}let _guard=PickerGuard;
   #[cfg(windows)] let owner=window.hwnd().map_err(|_|fault("file_dialog_failed",503))?.0 as usize;
   #[cfg(not(windows))] let owner={let _=window;0};
   let selected=tauri::async_runtime::spawn_blocking(move||crate::exports::choose_acra_csv(owner)).await.map_err(|_|fault("file_dialog_failed",503))??;
   let Some(path)=selected else{return Ok(json!({"api_version":"lead-http.v1","request_id":"native_csv_cancelled","data":{"state":"cancelled"}}));};
   let basename=path.file_name().and_then(|v|v.to_str()).filter(|v|v.len()<=255&&!v.chars().any(char::is_control)).ok_or_else(||fault("file_path_invalid",422))?.to_owned();
   let (file,parents,size,sha)=tauri::async_runtime::spawn_blocking(move||selected_csv(&path)).await.map_err(|_|fault("csv_read_failed",503))??;
   registered_match(&metadata,size,&sha)?;let(current,_)=identity(&state).await?;selection_authorized(&binding,&current,i64::MAX,chrono::Utc::now().timestamp())?;
   let selection_id=uuid::Uuid::new_v4().to_string();let expires=chrono::Utc::now()+chrono::Duration::minutes(10);
   let result=json!({"api_version":"lead-http.v1","request_id":"native_csv_selected","data":{"state":"selected","selection_id":selection_id,"basename":basename,"size":size,"sha256":sha,"metadata":metadata,"employee_id":employee,"expires_at":expires.to_rfc3339()}});
   selections().lock().map_err(|_|fault("csv_selection_invalid",503))?.insert(selection_id,Selection{source:(file,parents),metadata,size,sha,identity:binding,owner:selection_owner,expires:expires.timestamp()});Ok(result)
  },
  CsvRequest::Confirm{selection_id,operation_id}=>{
   identifier(&selection_id)?;identifier(&operation_id)?;if selection_id==operation_id||uuid::Uuid::parse_str(&operation_id).map(|v|v.get_version_num()!=4).unwrap_or(true){return Err(fault("invalid_identifier",422));}
   // Consume exactly once before any dispatch; failure cannot reopen or reselect.
   let selected=take_selection(selections(),&selection_id)?;
   let(current,_)=identity(&state).await?;selection_authorized(&selected.identity,&current,selected.expires,chrono::Utc::now().timestamp())?;
   let(source,size,sha)=tauri::async_runtime::spawn_blocking(move||rehash(selected.source)).await.map_err(|_|fault("csv_read_failed",503))??;
   if size!=selected.size||sha!=selected.sha{return Err(fault("csv_file_changed",422));}registered_match(&selected.metadata,size,&sha)?;
   // Recheck live authorization after streaming verification, immediately before POST.
   let(current,_)=identity(&state).await?;selection_authorized(&selected.identity,&current,selected.expires,chrono::Utc::now().timestamp())?;
   let body=FileBody{source:Some(source),pending:None};state.upload_acra_csv(&operation_id,&selected.metadata,size,&sha,reqwest::Body::wrap(body)).await
  }
 }
}

#[cfg(test)]mod tests{
 use super::*;
 #[test]fn renderer_cannot_choose_a_path_url_body_or_role(){for operation in ["select","confirm","cancel"]{let base=match operation{"select"=>json!({"operation":operation,"metadata":registered_metadata()}),"confirm"=>json!({"operation":operation,"selection_id":"12345678-1234-4234-8234-123456789abc","operation_id":"12345678-1234-4234-8234-123456789abd"}),_=>json!({"operation":operation,"selection_id":"12345678-1234-4234-8234-123456789abc"})};assert!(serde_json::from_value::<CsvRequest>(base.clone()).is_ok());for key in ["path","url","bytes","content_base64","role","wire_sha256"]{let mut input=base.clone();input[key]=json!("forged");assert!(serde_json::from_value::<CsvRequest>(input).is_err());}}}
 #[test]fn no_network_or_seal_operation(){for operation in ["download","get","seal","worker_start","shell"]{assert!(serde_json::from_value::<CsvRequest>(json!({"operation":operation})).is_err());}}
 #[test]fn source_fields_are_fixed(){let mut v=json!({"dataset_id":"d_c0650f23e94c42e7a20921f4c5b75c24","source_url":"https://data.gov.sg/datasets/d_c0650f23e94c42e7a20921f4c5b75c24/view","downloaded_at":"2026-10-25T00:00:00Z","source_version":"fixture","license_url":"https://data.gov.sg/open-data-licence","classification":"synthetic_fixture"});assert!(checked_metadata(&serde_json::from_value(v.clone()).unwrap()).is_ok());v["source_url"]=json!("https://evil");assert!(checked_metadata(&serde_json::from_value(v).unwrap()).is_err());}
}

#[cfg(test)]mod confirmation_tests{
 use super::*;
 #[test]fn old_receive_cannot_bypass_confirmation(){assert!(serde_json::from_value::<CsvRequest>(json!({"operation":"receive","operation_id":"12345678-1234-4234-8234-123456789abc","metadata":{}})).is_err());}
 #[test]fn only_exact_registered_real_asset_is_admissible(){let m=registered_metadata();assert!(registered_match(&m,45802100,REGISTERED_SHA).is_ok());assert!(registered_match(&m,1,REGISTERED_SHA).is_err());assert!(registered_match(&m,45802100,&"a".repeat(64)).is_err());let mut wrong=m.clone();wrong.classification=Classification::SyntheticFixture;assert!(registered_match(&wrong,45802100,REGISTERED_SHA).is_err());}
 #[test]fn selection_expiry_identity_and_exact_token_are_required(){assert!(selection_authorized("a","a",100,99).is_ok());assert!(selection_authorized("a","b",100,99).is_err());assert!(selection_authorized("a","a",100,100).is_err());}
}

#[cfg(test)]mod token_tests{
 use super::*;
 #[test]fn concurrent_confirmation_delivery_keeps_one_owner_and_query_only_duplicates(){
  let keys=std::sync::Arc::new(Mutex::new(std::collections::HashSet::new()));
  let barrier=std::sync::Arc::new(std::sync::Barrier::new(8));
  let threads:Vec<_>=(0..8).map(|_|{let keys=keys.clone();let barrier=barrier.clone();std::thread::spawn(move||{barrier.wait();crate::bridge::reserve_delivery(&keys,"control:csv:original-operation")})}).collect();
  let mut owners=0;for thread in threads{match thread.join().unwrap(){Ok(())=>owners+=1,Err(e)=>{assert_eq!(e.code,"review_result_query_required");assert_eq!(e.status,0);}}}assert_eq!(owners,1);
 }
 fn fixture()->Selection{Selection{source:(std::fs::File::open(concat!(env!("CARGO_MANIFEST_DIR"),"/Cargo.toml")).unwrap(),vec![]),metadata:Metadata{classification:Classification::SyntheticFixture,..registered_metadata()},size:1,sha:"synthetic_fixture_only".into(),identity:"fixture".into(),owner:"fixture".into(),expires:100}}
 #[test]fn exact_token_is_consumed_once_and_wrong_token_keeps_original(){let store=Mutex::new(HashMap::from([("original".into(),fixture())]));assert!(take_selection(&store,"wrong").is_err());assert_eq!(store.lock().unwrap().len(),1);let selected=take_selection(&store,"original").unwrap();assert!(registered_match(&selected.metadata,selected.size,&selected.sha).is_err());assert!(take_selection(&store,"original").is_err());assert!(store.lock().unwrap().is_empty());}
}
