//! Windows-local Owner control. No Renderer supplied credentials, proof or route.
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use crate::bridge::{fault, Fault, Bridge, identifier};
use sha2::{Digest,Sha256};
use std::path::{Path,PathBuf};
use std::io::Write;
use base64::Engine;

#[derive(Debug, Deserialize, Serialize, Clone, Copy, PartialEq)]
#[serde(rename_all="snake_case")]
pub enum Action { Enroll, Reauth, ActivatePolicy, Migrate, SourceReview, Seal, ExecuteSeal, WorkerExecution, ExecuteWorker, Revoke,
 StandingSubmit, StandingApprove, StandingActivate, StandingPause, StandingResume, StandingRevoke, StandingRenew }
#[derive(Debug, Deserialize)]
#[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
pub enum OwnerRequest { Status{}, Materials{}, Receipt{operation_id:String},
 StandingCatalog{after_id:Option<String>}, StandingHistory{id:String,before_revision:Option<String>},
 Apply{action:Action,operation_id:String,payload:serde_json::Map<String,Value>} }

fn hmac(key:&[u8],body:&[u8])->String {
 let mut normalized=[0u8;64];if key.len()>64{normalized[..32].copy_from_slice(&Sha256::digest(key));}else{normalized[..key.len()].copy_from_slice(key);}
 let mut inner=Sha256::new();inner.update(normalized.map(|b|b^0x36));inner.update(body);
 let mut outer=Sha256::new();outer.update(normalized.map(|b|b^0x5c));outer.update(inner.finalize());format!("{:x}",outer.finalize())
}
fn wipe(bytes:&mut[u8]){for byte in bytes{unsafe{std::ptr::write_volatile(byte,0);}}std::sync::atomic::compiler_fence(std::sync::atomic::Ordering::SeqCst);}
fn validate(request:&OwnerRequest)->Result<(),Fault>{
 match request {OwnerRequest::Receipt{operation_id}=>{identifier(operation_id)?;},OwnerRequest::Apply{operation_id,payload,..}=>{
 identifier(operation_id)?;if serde_json::to_vec(payload).map_err(|_|fault("invalid_owner_payload",422))?.len()>32768{return Err(fault("request_too_large",422));}
 for name in ["windows","proof","credential_verified","sid_sha256","native_exe_sha256","actor","role","token","bearer","session_claim","challenge_id","nonce"]{if payload.contains_key(name){return Err(fault("invalid_owner_payload",422));}}
 },_=>{}}Ok(())
}
fn strip_secrets(value:&mut Value){match value{Value::Object(m)=>{for key in ["session_claim","token","bearer","key_hex","protected_key"]{m.remove(key);}for v in m.values_mut(){strip_secrets(v);}},Value::Array(items)=>for v in items{strip_secrets(v);},_=>{}}}
fn valid_session(claim:&Value,sid:&str,now:i64)->Result<(),Fault>{
 if claim["sid_sha256"]!=sid||claim["employee_id"].as_str().is_none_or(str::is_empty)||claim["operation_id"].as_str().is_none_or(|id|identifier(id).is_err()){return Err(fault("owner_session_invalid",401));}
 let expires=claim["expires_at"].as_str().and_then(|s|chrono::DateTime::parse_from_rfc3339(s).ok()).ok_or_else(||fault("owner_session_invalid",401))?;
 if expires.timestamp()<=now{return Err(fault("owner_session_expired",401));}Ok(())
}
fn hex_key(text:&str)->Result<Vec<u8>,Fault>{if text.len()!=64||!text.bytes().all(|c|c.is_ascii_hexdigit()&&!c.is_ascii_uppercase()){return Err(fault("owner_host_invalid",503));}(0..64).step_by(2).map(|n|u8::from_str_radix(&text[n..n+2],16).map_err(|_|fault("owner_host_invalid",503))).collect()}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HostEnvelope{version:u32,protected_key:String}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Host{version:u32,key_hex:String,workspace_path:String,sid_sha256:String,native_exe_sha256:String}
pub(crate) fn workspace()->Result<PathBuf,Fault>{
 let p=PathBuf::from(std::env::var("VERDANTROCK_D13_CONFIG").map_err(|_|fault("owner_host_unavailable",503))?).canonicalize().map_err(|_|fault("owner_host_unavailable",503))?;
 let parent=p.parent().ok_or_else(||fault("owner_host_unavailable",503))?;
 if p.file_name().and_then(|s|s.to_str())!=Some("desktop-connection.json")||!parent.file_name().and_then(|s|s.to_str()).unwrap_or("").starts_with("d1_3_")||parent.parent().and_then(|s|s.file_name()).and_then(|s|s.to_str())!=Some("test_tmp"){return Err(fault("owner_host_unavailable",503));}Ok(parent.to_owned())
}
fn bounded_read(path:&Path)->Result<Vec<u8>,Fault>{let bytes=std::fs::read(path).map_err(|_|fault("owner_host_unavailable",503))?;if bytes.len()>65536{return Err(fault("owner_host_invalid",503));}Ok(bytes)}
fn host_at(root:&Path)->Result<Host,Fault>{
 let envelope:HostEnvelope=serde_json::from_slice(&bounded_read(&root.join("owner-host.json"))?).map_err(|_|fault("owner_host_invalid",503))?;
 if envelope.version!=1{return Err(fault("owner_host_invalid",503));}
 let mut encrypted=base64::engine::general_purpose::STANDARD.decode(envelope.protected_key).map_err(|_|fault("owner_host_invalid",503))?;
 let mut clear=windows::protect(&mut encrypted,b"VerdantRock.OwnerHost.v1",false)?;
 let parsed=serde_json::from_slice::<Host>(&clear);wipe(&mut clear);let host=parsed.map_err(|_|fault("owner_host_invalid",503))?;
 let exe=std::env::current_exe().map_err(|_|fault("owner_host_binding_mismatch",503))?;
 let digest=format!("{:x}",Sha256::digest(std::fs::read(exe).map_err(|_|fault("owner_host_binding_mismatch",503))?));
 let expected=PathBuf::from(&host.workspace_path).canonicalize().map_err(|_|fault("owner_host_binding_mismatch",503))?;
 if host.version!=1||expected!=root||host.sid_sha256!=windows::current_sid()?||host.native_exe_sha256!=digest{return Err(fault("owner_host_binding_mismatch",503));}hex_key(&host.key_hex)?;Ok(host)
}
fn session_token(claim:&Value,host:&Host)->Result<String,Fault>{
 valid_session(claim,&host.sid_sha256,chrono::Utc::now().timestamp())?;
 Ok(hmac(&hex_key(&host.key_hex)?,format!("owner-session\n{}|{}|{}",claim["operation_id"].as_str().unwrap(),host.sid_sha256,claim["expires_at"].as_str().unwrap()).as_bytes()))
}
fn load_token(root:&Path,host:&Host)->Result<String,Fault>{
 let mut bytes=bounded_read(&root.join("owner-session.dpapi")).map_err(|_|fault("owner_session_required",401))?;
 let mut clear=windows::protect(&mut bytes,b"VerdantRock.OwnerSession.v1",false)?;
 let claim=serde_json::from_slice::<Value>(&clear);wipe(&mut clear);session_token(&claim.map_err(|_|fault("owner_session_invalid",401))?,host)
}
/// Existing API paths must not regain a fixture token after Owner enrollment or expiry.
pub(crate) fn preferred_bearer()->Result<Option<String>,Fault>{
 let root=match workspace(){Ok(v)=>v,Err(_)=>return Ok(None)};
 if !root.join("owner-session.dpapi").exists()&&!root.join("owner-bound").exists(){return Ok(None);}
 Ok(Some(load_token(&root,&host_at(&root)?)?))
}
fn save_claim(value:&mut Value,root:&Path,host:&Host)->Result<(),Fault>{
 if let Some(claim)=value["data"].get("session_claim"){
  session_token(claim,host)?;let mut clear=serde_json::to_vec(claim).map_err(|_|fault("owner_session_invalid",502))?;
  let protected=windows::protect(&mut clear,b"VerdantRock.OwnerSession.v1",true);wipe(&mut clear);
  let tmp=root.join("owner-session.pending");std::fs::write(&tmp,protected?).map_err(|_|fault("owner_session_store_failed",503))?;
  std::fs::rename(tmp,root.join("owner-session.dpapi")).map_err(|_|fault("owner_session_store_failed",503))?;
 }strip_secrets(value);Ok(())
}
fn not_dispatched(error:Fault)->Fault{Fault{status:error.status,code:"owner_not_dispatched".into(),request_id:error.request_id,fields:vec![error.code]}}

// Fixed-workspace, value-free diagnostics for native authentication failures.
// The operation UUID correlates with the server challenge without retaining its nonce,
// Windows account, SID, credential material, host key, or business payload.
fn auth_diagnostic(root:&Path,operation_id:&str,stage:&str,outcome:&str,code:&str)->Result<(),Fault>{
 identifier(operation_id)?;
 let path=root.join("owner-auth-diagnostics.jsonl");
 if let Ok(metadata)=std::fs::symlink_metadata(&path){
  if metadata.file_type().is_symlink()||!metadata.is_file()||metadata.len()>1_048_576{return Err(fault("owner_diagnostics_unavailable",503));}
 }
 let entry=json!({"at":chrono::Utc::now().to_rfc3339(),"operation_id":operation_id,
  "stage":stage,"outcome":outcome,"code":code});
 let mut stream=std::fs::OpenOptions::new().append(true).create(true).open(path).map_err(|_|fault("owner_diagnostics_unavailable",503))?;
 serde_json::to_writer(&mut stream,&entry).map_err(|_|fault("owner_diagnostics_unavailable",503))?;
 stream.write_all(b"\n").and_then(|_|stream.sync_data()).map_err(|_|fault("owner_diagnostics_unavailable",503))?;
 Ok(())
}
fn auth_failure(error:&Fault)->String{
 let mut parts=vec![error.code.clone()];
 for field in &error.fields{
  if matches!(field.as_str(),"credential_prompt"|"credential_unpack"|"windows_logon")
   || field.len()==14&&field.starts_with("win32_")&&field[6..].bytes().all(|c|c.is_ascii_hexdigit()){
   parts.push(field.clone());
  }
 }
 parts.join("|")
}

#[tauri::command]
pub async fn api_owner(request:OwnerRequest,state:tauri::State<'_,Bridge>,window:tauri::Window)->Result<Value,Fault>{
 validate(&request)?;let root=workspace()?;let host=host_at(&root)?;let key=hex_key(&host.key_hex)?;
 state.isolated_health().await.map_err(not_dispatched)?;
 let token=load_token(&root,&host);let mut value=match request{
  OwnerRequest::Status{}=>state.owner_transport(json!({"operation":"status"}),&key,token.ok().as_deref(),false).await?,
  OwnerRequest::Materials{}=>state.owner_transport(json!({"operation":"materials"}),&key,token.ok().as_deref(),false).await?,
  OwnerRequest::StandingCatalog{after_id}=>{
   let mut body=json!({"operation":"standing_catalog"});
   if let Some(id)=after_id{body["after_id"]=json!(identifier(&id)?);}
   state.owner_transport(body,&key,Some(&token?),false).await?
  },
  OwnerRequest::StandingHistory{id,before_revision}=>{
   let body=json!({"operation":"standing_history","kind":"grant","id":identifier(&id)?,"before_revision":before_revision});
   state.owner_transport(body,&key,Some(&token?),false).await?
  },
  OwnerRequest::Receipt{operation_id}=>state.owner_transport(json!({"operation":"receipt","operation_id":operation_id}),&key,token.ok().as_deref(),false).await?,
  OwnerRequest::Apply{action,operation_id,payload}=>{
   #[cfg(windows)] let hwnd=window.hwnd().map_err(|_|fault("owner_window_unavailable",503))?.0 as isize;
   #[cfg(not(windows))] let hwnd={let _=window;0isize};
   let authentication=matches!(action,Action::Enroll|Action::Reauth);
   let bearer=if authentication{None}else{Some(token?)};
   let confirmation=format!("绿磐科技 — 本地 Windows Owner\n操作: {}\n操作 ID: {}\n材料（完整 JSON）:\n{}\n\n确认后将提交以上确切操作。取消不会提交。",serde_json::to_value(action).unwrap().as_str().unwrap(),operation_id,serde_json::to_string_pretty(&payload).unwrap());
   let sid=host.sid_sha256.clone();let diag_root=root.clone();let diag_id=operation_id.clone();
   if authentication{auth_diagnostic(&root,&operation_id,"native_begin","started","")?;}
   let native=tauri::async_runtime::spawn_blocking(move||{
    let confirmed=windows::confirm(&confirmation,hwnd);
    if authentication{auth_diagnostic(&diag_root,&diag_id,"physical_confirmation",if confirmed.is_ok(){"passed"}else{"rejected"},confirmed.as_ref().err().map_or("",|error|error.code.as_str()))?;}
    confirmed?;
    if authentication{
     let verified=windows::verify_credentials(&sid,hwnd);
     let diagnostic=verified.as_ref().err().map(auth_failure).unwrap_or_default();
     auth_diagnostic(&diag_root,&diag_id,"windows_identity",if verified.is_ok(){"passed"}else{"rejected"},&diagnostic)?;
     verified?;
    }
    Ok::<(),Fault>(())
   }).await.map_err(|_|fault("owner_verification_unavailable",503))?;
   if let Err(mut error)=native{error.request_id=operation_id.clone();return Err(error);}
   // Human confirmation and device verification can take time. Issue the short
   // one-use challenge only afterwards, so it covers transport rather than UI wait.
   let challenge=state.owner_transport(json!({"operation":"challenge","action":action,"operation_id":operation_id,"payload":payload}),&key,bearer.as_deref(),false).await.map_err(not_dispatched)?;
   let challenge_id=challenge["data"]["challenge_id"].as_str().filter(|s|identifier(s).is_ok()).ok_or_else(||fault("invalid_owner_challenge",502))?.to_owned();
   let nonce=challenge["data"]["nonce"].as_str().filter(|s|s.len()>=16&&s.len()<=256&&s.bytes().all(|c|c.is_ascii_graphic())).ok_or_else(||fault("invalid_owner_challenge",502))?.to_owned();
   if authentication{auth_diagnostic(&root,&operation_id,"challenge","issued","")?;}
   // Reserve only immediately before apply. Re-delivery can only query the same ID.
   state.reserve_owner(&operation_id)?;
   if authentication{std::fs::write(root.join("owner-bound"),b"owner-auth-dispatched.v1").map_err(|_|fault("owner_session_store_failed",503))?;}
   let response=state.owner_transport(json!({"operation":"apply","action":action,"operation_id":operation_id,"payload":payload,"challenge_id":challenge_id,"nonce":nonce,"proof":{"sid_sha256":host.sid_sha256,"native_exe_sha256":host.native_exe_sha256,"credential_verified":authentication}}),&key,bearer.as_deref(),true).await;
   if authentication{let _=auth_diagnostic(&root,&operation_id,"backend_apply",if response.is_ok(){"accepted"}else{"rejected_or_unknown"},response.as_ref().err().map_or("",|error|error.code.as_str()));}
   response?
  }
 };save_claim(&mut value,&root,&host).map_err(|_|fault("owner_result_unknown",0))?;Ok(value)
}

pub(crate) fn signature(key:&[u8],body:&[u8])->String{let mut signed=b"POST\n/v1/owner/control\n".to_vec();signed.extend_from_slice(body);hmac(key,&signed)}

#[cfg(windows)]
mod windows{
 use super::*;
 use windows_sys::Win32::{Foundation::{CloseHandle,GetLastError,LocalFree,HANDLE},Security::{GetTokenInformation,TokenUser,TOKEN_QUERY,TOKEN_USER,LogonUserW,LOGON32_LOGON_INTERACTIVE,LOGON32_PROVIDER_DEFAULT},Security::Authorization::ConvertSidToStringSidW,System::Threading::{GetCurrentProcess,OpenProcessToken},Security::Cryptography::{CryptProtectData,CryptUnprotectData,CRYPT_INTEGER_BLOB,CRYPTPROTECT_UI_FORBIDDEN},Security::Credentials::{CredUIPromptForWindowsCredentialsW,CredUnPackAuthenticationBufferW,CREDUI_INFOW,CREDUIWIN_GENERIC},System::Com::CoTaskMemFree,UI::WindowsAndMessaging::{MessageBoxW,MB_YESNO,MB_ICONWARNING,MB_DEFBUTTON2,IDYES}};
 fn wide(s:&str)->Vec<u16>{s.encode_utf16().chain(Some(0)).collect()}
 fn wipe_password(password:&mut[u16]){for unit in password{unsafe{std::ptr::write_volatile(unit,0);}}std::sync::atomic::compiler_fence(std::sync::atomic::Ordering::SeqCst);}
 unsafe fn sid_of(token:HANDLE)->Result<String,Fault>{
  let mut size=0;GetTokenInformation(token,TokenUser,std::ptr::null_mut(),0,&mut size);if size==0||size>65536{return Err(fault("owner_identity_unavailable",503));}
  let mut buffer=vec![0usize;(size as usize).div_ceil(std::mem::size_of::<usize>())];
  if GetTokenInformation(token,TokenUser,buffer.as_mut_ptr().cast(),size,&mut size)==0{return Err(fault("owner_identity_unavailable",503));}
  let mut text=std::ptr::null_mut();if ConvertSidToStringSidW((*(buffer.as_ptr() as *const TOKEN_USER)).User.Sid,&mut text)==0{return Err(fault("owner_identity_unavailable",503));}
  let mut len=0;while *text.add(len)!=0{len+=1;}let sid=String::from_utf16_lossy(std::slice::from_raw_parts(text,len));LocalFree(text.cast());Ok(format!("{:x}",Sha256::digest(sid.as_bytes())))
 }
 pub fn current_sid()->Result<String,Fault>{unsafe{let mut token=std::ptr::null_mut();if OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&mut token)==0{return Err(fault("owner_identity_unavailable",503));}let result=sid_of(token);CloseHandle(token);result}}
 pub fn protect(bytes:&mut[u8],entropy:&[u8],encrypt:bool)->Result<Vec<u8>,Fault>{unsafe{
  let input=CRYPT_INTEGER_BLOB{cbData:bytes.len() as u32,pbData:bytes.as_mut_ptr()};let ent=CRYPT_INTEGER_BLOB{cbData:entropy.len() as u32,pbData:entropy.as_ptr() as *mut u8};let mut output:CRYPT_INTEGER_BLOB=std::mem::zeroed();
  let success=if encrypt{CryptProtectData(&input,std::ptr::null(),&ent,std::ptr::null(),std::ptr::null(),CRYPTPROTECT_UI_FORBIDDEN,&mut output)}else{CryptUnprotectData(&input,std::ptr::null_mut(),&ent,std::ptr::null(),std::ptr::null(),CRYPTPROTECT_UI_FORBIDDEN,&mut output)};
  if success==0{return Err(fault("owner_protection_failed",503));}let result=std::slice::from_raw_parts(output.pbData,output.cbData as usize).to_vec();wipe(std::slice::from_raw_parts_mut(output.pbData,output.cbData as usize));LocalFree(output.pbData.cast());Ok(result)
 }}
 pub fn confirm(text:&str,hwnd:isize)->Result<(),Fault>{unsafe{if MessageBoxW(hwnd as *mut _,wide(text).as_ptr(),wide("Owner 操作确认").as_ptr(),MB_YESNO|MB_ICONWARNING|MB_DEFBUTTON2)!=IDYES{return Err(fault("owner_cancelled",409));}}Ok(())}
 pub fn prompt_result(result:u32)->Result<(),Fault>{
  if result==0{return Ok(());}
  if result==1223{return Err(fault("owner_cancelled",409));}
  let mut error=fault("owner_credential_prompt_failed",503);
  error.fields=vec!["credential_prompt".into(),format!("win32_{result:08x}")];Err(error)
 }
 fn stage_error(code:&str,status:u16,stage:&str,win32:u32)->Fault{
  let mut error=fault(code,status);error.fields=vec![stage.into(),format!("win32_{win32:08x}")];error
 }
 pub fn verify_credentials(expected_sid:&str,hwnd:isize)->Result<(),Fault>{
  if hwnd==0{return Err(fault("owner_window_unavailable",503));}
  if current_sid()?!=expected_sid{return Err(fault("owner_identity_mismatch",403));}
  unsafe{
   let title=wide("验证当前 Windows 用户");
   let message=wide("请输入当前 Windows 账户密码（不是 PIN）。密码只用于本机验证，不保存或发送到服务端。");
   let ui=CREDUI_INFOW{cbSize:std::mem::size_of::<CREDUI_INFOW>() as u32,hwndParent:hwnd as *mut _,pszMessageText:message.as_ptr(),pszCaptionText:title.as_ptr(),hbmBanner:std::ptr::null_mut()};
   let(mut package,mut size)=(0,0);let mut buffer=std::ptr::null_mut();
   // Parent the system credential window to the actual Tauri window. A NULL
   // parent previously left prompt failures indistinguishable from bad credentials.
   prompt_result(CredUIPromptForWindowsCredentialsW(&ui,0,&mut package,std::ptr::null(),0,&mut buffer,&mut size,std::ptr::null_mut(),CREDUIWIN_GENERIC))?;
   let(mut user,mut domain,mut password)=(vec![0u16;1024],vec![0u16;1024],vec![0u16;1024]);let(mut ul,mut dl,mut pl)=(1024,1024,1024);
   let unpacked=CredUnPackAuthenticationBufferW(0,buffer,size,user.as_mut_ptr(),&mut ul,domain.as_mut_ptr(),&mut dl,password.as_mut_ptr(),&mut pl);
   let unpack_error=if unpacked==0{GetLastError()}else{0};
   wipe(std::slice::from_raw_parts_mut(buffer as *mut u8,size as usize));CoTaskMemFree(buffer);
   if unpacked==0{wipe_password(&mut password);user.fill(0);domain.fill(0);return Err(stage_error("owner_credential_unpack_failed",503,"credential_unpack",unpack_error));}
   let mut token=std::ptr::null_mut();let verified=LogonUserW(user.as_ptr(),if domain[0]==0{std::ptr::null()}else{domain.as_ptr()},password.as_ptr(),LOGON32_LOGON_INTERACTIVE,LOGON32_PROVIDER_DEFAULT,&mut token);
   let logon_error=if verified==0{GetLastError()}else{0};
   wipe_password(&mut password);user.fill(0);domain.fill(0);
   if verified==0{return Err(stage_error(if logon_error==1326{"owner_windows_password_invalid"}else{"owner_credential_validation_failed"},401,"windows_logon",logon_error));}
   let actual=sid_of(token);CloseHandle(token);
   if actual?!=expected_sid{return Err(fault("owner_identity_mismatch",403));}
  }
  if current_sid()?!=expected_sid{return Err(fault("owner_identity_mismatch",403));}
  Ok(())
 }
}
#[cfg(not(windows))]
mod windows{use super::*;pub fn current_sid()->Result<String,Fault>{Err(fault("windows_required",503))}pub fn protect(_: &mut[u8],_:&[u8],_:bool)->Result<Vec<u8>,Fault>{Err(fault("windows_required",503))}pub fn confirm(_:&str,_:isize)->Result<(),Fault>{Err(fault("windows_required",503))}pub fn verify_credentials(_:&str,_:isize)->Result<(),Fault>{Err(fault("windows_required",503))}}

#[cfg(test)]
mod tests {
 use super::*;
 #[test] fn d22_hmac_has_independent_rfc4231_vector(){assert_eq!(hmac(&[0x0b;20],b"Hi There"),"b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7");}
 #[test] fn d22_signature_binds_exact_endpoint_and_bytes(){assert_eq!(signature(&(0u8..32).collect::<Vec<_>>(),b"{\"operation\":\"status\"}"),"0c882581e676fa5bfafd52161206a4794a156cdafa8d36b7ffe2ded1472afef3");assert_ne!(signature(&[0;32],b"{}"),signature(&[0;32],b"{} "));}
 #[test] fn d22_ipc_rejects_routes_proof_and_unknown_actions(){
  for value in [json!({"operation":"challenge"}),json!({"operation":"status","token":"a"}),json!({"operation":"apply","action":"arbitrary","operation_id":"x","payload":{}})]{assert!(serde_json::from_value::<OwnerRequest>(value).is_err());}
  for (id,payload) in [("bad",json!({})),("12345678-1234-4234-8234-123456789abc",json!({"windows":{"credential_verified":true}})),("12345678-1234-4234-8234-123456789abc",json!({"actor":"fixture"}))]{let r=serde_json::from_value(json!({"operation":"apply","action":"enroll","operation_id":id,"payload":payload})).unwrap();assert!(validate(&r).is_err());}
 }
 #[test] fn d22_session_expiry_and_sid_are_enforced(){let c=json!({"operation_id":"12345678-1234-4234-8234-123456789abc","sid_sha256":"sid","expires_at":"2030-01-01T00:00:00Z","employee_id":"employee"});assert!(valid_session(&c,"sid",0).is_ok());assert!(valid_session(&c,"other",0).is_err());assert!(valid_session(&c,"sid",1893456000).is_err());}
 #[test] fn d22_renderer_never_receives_claims_or_bearers(){let mut v=json!({"data":{"session_claim":{"operation_id":"secret"},"nested":[{"token":"secret","ok":true}],"result":"applied"}});strip_secrets(&mut v);assert_eq!(v,json!({"data":{"nested":[{"ok":true}],"result":"applied"}}));}
 #[cfg(windows)]
 #[test] fn d22_windows_dpapi_roundtrip_rejects_other_entropy(){let mut clear=b"synthetic-secret-not-a-session".to_vec();let mut protected=windows::protect(&mut clear,b"VerdantRock.OwnerSession.v1",true).unwrap();assert_ne!(protected,clear);assert!(windows::protect(&mut protected,b"wrong-entropy",false).is_err());assert_eq!(windows::protect(&mut protected,b"VerdantRock.OwnerSession.v1",false).unwrap(),clear);let sid=windows::current_sid().unwrap();assert_eq!(sid.len(),64);assert!(sid.bytes().all(|c|c.is_ascii_hexdigit()));}
 #[cfg(windows)]
 #[test] fn d22_fix_credential_prompt_errors_are_precise(){
  assert!(windows::prompt_result(0).is_ok());
  assert_eq!(windows::prompt_result(1223).unwrap_err().code,"owner_cancelled");
  let invalid=windows::prompt_result(87).unwrap_err();
  assert_eq!(invalid.code,"owner_credential_prompt_failed");
  assert_eq!(invalid.fields,vec!["credential_prompt","win32_00000057"]);
 assert_eq!(auth_failure(&invalid),"owner_credential_prompt_failed|credential_prompt|win32_00000057");
 let mut redacted=invalid;
 redacted.fields.push("untrusted-account-or-secret".into());
 assert!(!auth_failure(&redacted).contains("untrusted"));
 }
}
