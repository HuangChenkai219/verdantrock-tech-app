//! Closed export operations. Renderer never receives bytes or supplies a save path.
use serde::{Deserialize,Serialize};
use serde_json::{Value,json};
use std::{path::PathBuf,io::{Read,Write,Seek,SeekFrom}};
use sha2::{Digest,Sha256};
use crate::bridge::{Bridge,Fault,fault,identifier,ReadRequest};

#[derive(Debug,Deserialize,Serialize)]
#[serde(rename_all="snake_case")]
pub enum Mode {Review,Sales}
#[derive(Debug,Deserialize,Serialize)]
pub enum Provider {#[serde(rename="sg_acra")] Acra}
#[derive(Debug,Deserialize,Serialize)]
#[serde(deny_unknown_fields)]
pub struct Query {country_code:String,provider:Provider,region:Option<String>,review_status:Option<String>,text:Option<String>,limit:u32}
#[derive(Debug,Deserialize)]
#[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
pub enum ExportRequest {
    Create{operation_id:String,mode:Mode,query:Query,expires_in_seconds:u32},
    Save{operation_id:String,export_id:String},
    Status{operation_id:String},
}
fn payload(query:&Query,mode:&Mode,expires:u32)->Result<Value,Fault>{
    if query.country_code.len()!=2||!query.country_code.bytes().all(|c|c.is_ascii_uppercase())||query.limit==0||query.limit>100||!(60..=3600).contains(&expires)
        ||query.region.as_ref().is_some_and(|v|v.chars().count()>200)||query.text.as_ref().is_some_and(|v|v.chars().count()>200)||query.review_status.as_ref().is_some_and(|v|v.chars().count()>40){return Err(fault("invalid_input",422));}
    Ok(json!({"mode":mode,"query":query,"expires_in_seconds":expires}))
}

#[cfg(windows)]
fn choose_path(id:&str,owner:usize)->Result<Option<PathBuf>,Fault>{
    use std::os::windows::ffi::OsStringExt;
    use windows_sys::Win32::UI::Controls::Dialogs::*;
    let mut name=vec![0u16;32768];let initial:Vec<u16>=format!("lead-export-{id}.csv").encode_utf16().collect();name[..initial.len()].copy_from_slice(&initial);
    let filter:Vec<u16>="CSV (*.csv)\0*.csv\0\0".encode_utf16().collect();let ext:Vec<u16>="csv\0".encode_utf16().collect();
    let title:Vec<u16>="保存合规导出 · 仅新建CSV，不覆盖已有文件\0".encode_utf16().collect();
    unsafe {
        let mut dialog:OPENFILENAMEW=std::mem::zeroed();dialog.lStructSize=std::mem::size_of::<OPENFILENAMEW>() as u32;
        dialog.hwndOwner=owner as _;dialog.lpstrFile=name.as_mut_ptr();dialog.nMaxFile=name.len() as u32;dialog.lpstrFilter=filter.as_ptr();dialog.lpstrDefExt=ext.as_ptr();dialog.lpstrTitle=title.as_ptr();
        dialog.Flags=OFN_EXPLORER|OFN_PATHMUSTEXIST|OFN_NOCHANGEDIR|OFN_NODEREFERENCELINKS;
        if GetSaveFileNameW(&mut dialog)==0{return if CommDlgExtendedError()==0{Ok(None)}else{Err(fault("save_dialog_failed",503))};}
    }
    let end=name.iter().position(|v|*v==0).ok_or_else(||fault("save_path_invalid",422))?;
    let path=PathBuf::from(std::ffi::OsString::from_wide(&name[..end]));
    let safe_prefix=matches!(path.components().next(),Some(std::path::Component::Prefix(p)) if matches!(p.kind(),std::path::Prefix::Disk(_)));
    if !safe_prefix||path.extension().and_then(|s|s.to_str()).is_none_or(|s|!s.eq_ignore_ascii_case("csv"))
        ||path.components().skip(1).any(|p|p.as_os_str().to_string_lossy().contains(':')){return Err(fault("save_path_invalid",422));}
    Ok(Some(path))
}
#[cfg(not(windows))]
fn choose_path(_id:&str,_owner:usize)->Result<Option<PathBuf>,Fault>{Err(fault("platform_save_unverified",503))}

fn write_new(path:&std::path::Path,bytes:&[u8],sha:&str)->Result<(),Fault>{
    let mut file=std::fs::OpenOptions::new().read(true).write(true).create_new(true).open(path)
        .map_err(|e|fault(if e.kind()==std::io::ErrorKind::AlreadyExists{"save_file_exists"}else{"save_write_failed"},if e.kind()==std::io::ErrorKind::AlreadyExists{409}else{503}))?;
    let verified=(||->std::io::Result<bool>{file.write_all(bytes)?;file.sync_all()?;file.seek(SeekFrom::Start(0))?;let mut read=vec![];file.take(524289).read_to_end(&mut read)?;Ok(read.len()==bytes.len()&&format!("{:x}",Sha256::digest(&read))==sha)})();
    if !matches!(verified,Ok(true)){return Err(fault("save_verification_failed",503));}Ok(())
}

#[tauri::command]
pub async fn api_export(request:ExportRequest,window:tauri::WebviewWindow,state:tauri::State<'_,Bridge>)->Result<Value,Fault>{
    let data=match request {
        ExportRequest::Create{operation_id,mode,query,expires_in_seconds}=>{
            identifier(&operation_id)?;let body=payload(&query,&mode,expires_in_seconds)?;state.reserve_export(&operation_id)?;state.isolated_health().await?;
            return state.send("/v1/exports",&[],true,Some((operation_id,String::new(),body))).await;
        },
        ExportRequest::Status{operation_id}=>{
            identifier(&operation_id)?;
            state.saves.lock().map_err(|_|fault("save_status_unavailable",503))?.get(&operation_id).cloned().unwrap_or(json!({"state":"not_found","operation_id":operation_id}))
        },
        ExportRequest::Save{operation_id,export_id}=>{
            identifier(&operation_id)?;identifier(&export_id)?;state.reserve_export(&operation_id)?;
            let job=state.read(ReadRequest::ExportDetail{id:export_id.clone()}).await?;
            if job["data"]["value"]["status"]!="completed"{return Err(fault("export_not_ready",409));}
            #[cfg(windows)] let owner=window.hwnd().map_err(|_|fault("save_dialog_failed",503))?.0 as usize;
            #[cfg(not(windows))] let owner={let _=window;0usize};
            let id=export_id.clone();let selected=tauri::async_runtime::spawn_blocking(move||choose_path(&id,owner)).await.map_err(|_|fault("save_dialog_failed",503))??;
            let result=if let Some(path)=selected{
                // Rights are rechecked AFTER the user selects a location. No file is
                // created until the complete bounded response and digest are verified.
                let (bytes,sha)=state.download_csv(&export_id,&operation_id).await?;
                if job["data"]["value"]["sha256"].as_str()!=Some(sha.as_str()){return Err(fault("export_changed",409));}
                let count=bytes.len();let file_name=path.file_name().unwrap_or_default().to_string_lossy().into_owned();let expected=sha.clone();
                tauri::async_runtime::spawn_blocking(move||write_new(&path,&bytes,&expected)).await.map_err(|_|fault("save_write_failed",503))??;
                json!({"state":"saved","operation_id":operation_id,"export_id":export_id,"sha256":sha,"bytes":count,"file_name":file_name})
            }else{json!({"state":"cancelled","operation_id":operation_id,"export_id":export_id})};
            state.saves.lock().map_err(|_|fault("save_status_unavailable",503))?.insert(operation_id,result.clone());result
        },
    };
    Ok(json!({"api_version":"lead-http.v1","request_id":"native_local_receipt","data":data}))
}

#[cfg(test)] mod tests {
    use super::*;
    #[test] fn renderer_cannot_supply_paths_bytes_urls_roles_or_arbitrary_providers(){
        for input in [json!({"operation":"save","operation_id":"x","export_id":"y","path":"C:/secret.csv"}),json!({"operation":"fetch","url":"http://evil"}),json!({"operation":"save","operation_id":"x","export_id":"y","bytes":[1,2]})]{assert!(serde_json::from_value::<ExportRequest>(input).is_err());}
        let bad=json!({"operation":"create","operation_id":"x","mode":"review","query":{"country_code":"SG","provider":"evil","limit":100},"expires_in_seconds":900});assert!(serde_json::from_value::<ExportRequest>(bad).is_err());
    }
    #[test] fn save_creates_new_file_verifies_bytes_and_never_overwrites(){
        let path=std::env::temp_dir().join(format!("d14b-test-{}-{}.csv",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));let bytes=b"\xef\xbb\xbfa,b\r\n1,2\r\n";let sha=format!("{:x}",Sha256::digest(bytes));
        write_new(&path,bytes,&sha).unwrap();assert_eq!(std::fs::read(&path).unwrap(),bytes);assert_eq!(write_new(&path,b"other",&sha).unwrap_err().code,"save_file_exists");std::fs::remove_file(path).unwrap();
    }
}
