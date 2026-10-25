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

/// Only these formats can cross the native material file boundary.
pub(crate) fn document_extension(name:&str)->Result<String,Fault>{
    if name.is_empty()||name.chars().count()>300||name.chars().any(|c|c.is_control()||matches!(c,'/'|'\\'|':'|'"'|'<'|'>'|'|'|'?'|'*'))||name.ends_with(['.',' ']) {return Err(fault("file_name_invalid",422));}
    let ext=std::path::Path::new(name).extension().and_then(|v|v.to_str()).unwrap_or("").to_ascii_lowercase();
    if !matches!(ext.as_str(),"pdf"|"docx"|"xlsx"|"png"|"jpg"|"jpeg"){return Err(fault("file_type_not_allowed",422));} Ok(ext)
}

/// Validate every component; reject UNC, device namespaces, ADS and DOS devices.
pub(crate) fn safe_local_path(path:&std::path::Path)->Result<(),Fault>{
    #[cfg(windows)] {
        use std::path::{Component,Prefix};
        if !path.is_absolute()||!matches!(path.components().next(),Some(Component::Prefix(p)) if matches!(p.kind(),Prefix::Disk(_))){return Err(fault("file_path_invalid",422));}
    }
    #[cfg(not(windows))] if !path.is_absolute(){return Err(fault("file_path_invalid",422));}
    for component in path.components().skip(1){
        let value=component.as_os_str().to_string_lossy();
        if value==".."||value.ends_with(['.',' '])||value.chars().any(|c|c.is_control()||matches!(c,':'|'"'|'<'|'>'|'|'|'?'|'*')){return Err(fault("file_path_invalid",422));}
        let stem=value.split('.').next().unwrap_or("").to_ascii_uppercase();
        if matches!(stem.as_str(),"CON"|"PRN"|"AUX"|"NUL"|"CLOCK$")||((stem.starts_with("COM")||stem.starts_with("LPT"))&&matches!(stem.get(3..),Some("1"|"2"|"3"|"4"|"5"|"6"|"7"|"8"|"9"|"¹"|"²"|"³"))){return Err(fault("file_path_invalid",422));}
    }Ok(())
}

/// Hold parent directories without delete sharing until the operation completes.
/// This prevents a checked parent being replaced by a junction during the write.
pub(crate) fn pin_parents(path:&std::path::Path)->Result<Vec<std::fs::File>,Fault>{
    safe_local_path(path)?;let mut handles=vec![];
    let mut parents:Vec<_>=path.ancestors().skip(1).collect();parents.reverse();
    for parent in parents{
        let metadata=std::fs::symlink_metadata(parent).map_err(|_|fault("file_parent_invalid",422))?;
        if !metadata.is_dir()||metadata.file_type().is_symlink(){return Err(fault("file_parent_invalid",422));}
        #[cfg(windows)] {
            use std::os::windows::{fs::{MetadataExt,OpenOptionsExt},io::AsRawHandle};
            use windows_sys::Win32::Storage::FileSystem::*;
            if metadata.file_attributes()&FILE_ATTRIBUTE_REPARSE_POINT!=0{return Err(fault("file_parent_invalid",422));}
            let handle=std::fs::OpenOptions::new().access_mode(FILE_READ_ATTRIBUTES).share_mode(FILE_SHARE_READ).custom_flags(FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT).open(parent).map_err(|_|fault("file_parent_invalid",422))?;
            let mut info:BY_HANDLE_FILE_INFORMATION=unsafe{std::mem::zeroed()};
            if unsafe{GetFileInformationByHandle(handle.as_raw_handle() as _,&mut info)}==0||info.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT!=0{return Err(fault("file_parent_invalid",422));}
            handles.push(handle);
        }
    }Ok(handles)
}

#[cfg(windows)]
fn choose_file(initial:&str,extension:&str,owner:usize,open:bool,filter:&str)->Result<Option<PathBuf>,Fault>{
    use std::os::windows::ffi::OsStringExt;
    use windows_sys::Win32::UI::Controls::Dialogs::*;
    let mut name=vec![0u16;32768];let initial:Vec<u16>=initial.encode_utf16().collect();
    if initial.len()>1000{return Err(fault("file_name_invalid",422));}name[..initial.len()].copy_from_slice(&initial);
    let filter:Vec<u16>=filter.encode_utf16().collect();let ext:Vec<u16>=format!("{extension}\0").encode_utf16().collect();
    let title:Vec<u16>=if open&&extension=="csv"{"选择官方ACRA CSV · 本地接收，不联网 · 最大128MiB\0"}else if open{"选择材料文件 · PDF / Office / 图片 · 最大5MiB\0"}else{"保存文件 · 仅新建，不覆盖已有文件\0"}.encode_utf16().collect();
    unsafe {
        let mut dialog:OPENFILENAMEW=std::mem::zeroed();dialog.lStructSize=std::mem::size_of::<OPENFILENAMEW>() as u32;
        dialog.hwndOwner=owner as _;dialog.lpstrFile=name.as_mut_ptr();dialog.nMaxFile=name.len() as u32;dialog.lpstrFilter=filter.as_ptr();dialog.lpstrDefExt=ext.as_ptr();dialog.lpstrTitle=title.as_ptr();
        dialog.Flags=OFN_EXPLORER|OFN_PATHMUSTEXIST|OFN_NOCHANGEDIR|OFN_NODEREFERENCELINKS|if open{OFN_FILEMUSTEXIST}else{0};
        let selected=if open{GetOpenFileNameW(&mut dialog)}else{GetSaveFileNameW(&mut dialog)};
        if selected==0{return if CommDlgExtendedError()==0{Ok(None)}else{Err(fault("file_dialog_failed",503))};}
    }
    let end=name.iter().position(|v|*v==0).ok_or_else(||fault("file_path_invalid",422))?;
    let path=PathBuf::from(std::ffi::OsString::from_wide(&name[..end]));safe_local_path(&path)?;
    if !open&&path.extension().and_then(|s|s.to_str()).is_none_or(|s|!s.eq_ignore_ascii_case(extension)){return Err(fault("file_type_not_allowed",422));}
    Ok(Some(path))
}
#[cfg(windows)]
pub(crate) fn choose_path(id:&str,owner:usize)->Result<Option<PathBuf>,Fault>{choose_file(&format!("lead-export-{id}.csv"),"csv",owner,false,"CSV (*.csv)\0*.csv\0\0")}
#[cfg(not(windows))]
pub(crate) fn choose_path(_id:&str,_owner:usize)->Result<Option<PathBuf>,Fault>{Err(fault("platform_save_unverified",503))}
#[cfg(windows)]
pub(crate) fn choose_document(owner:usize)->Result<Option<PathBuf>,Fault>{choose_file("","",owner,true,"材料文件 (*.pdf;*.docx;*.xlsx;*.png;*.jpg;*.jpeg)\0*.pdf;*.docx;*.xlsx;*.png;*.jpg;*.jpeg\0\0")}
#[cfg(not(windows))]
pub(crate) fn choose_document(_owner:usize)->Result<Option<PathBuf>,Fault>{Err(fault("platform_save_unverified",503))}
#[cfg(windows)]
pub(crate) fn choose_acra_csv(owner:usize)->Result<Option<PathBuf>,Fault>{choose_file("","csv",owner,true,"ACRA CSV (*.csv)\0*.csv\0\0")}
#[cfg(not(windows))]
pub(crate) fn choose_acra_csv(_owner:usize)->Result<Option<PathBuf>,Fault>{Err(fault("platform_import_unverified",503))}
#[cfg(windows)]
pub(crate) fn choose_document_save(name:&str,owner:usize)->Result<Option<PathBuf>,Fault>{let ext=document_extension(name)?;choose_file(name,&ext,owner,false,&format!("材料文件 (*.{ext})\0*.{ext}\0\0"))}
#[cfg(not(windows))]
pub(crate) fn choose_document_save(_name:&str,_owner:usize)->Result<Option<PathBuf>,Fault>{Err(fault("platform_save_unverified",503))}

pub(crate) fn read_selected(path:&std::path::Path)->Result<(String,Vec<u8>),Fault>{
    let _parents=pin_parents(path)?;
    let name=path.file_name().and_then(|v|v.to_str()).ok_or_else(||fault("file_name_invalid",422))?.to_string();document_extension(&name)?;
    let mut options=std::fs::OpenOptions::new();options.read(true);
    #[cfg(windows)] {use std::os::windows::fs::OpenOptionsExt;use windows_sys::Win32::Storage::FileSystem::*;options.share_mode(FILE_SHARE_READ).custom_flags(FILE_FLAG_OPEN_REPARSE_POINT);}
    let mut file=options.open(path).map_err(|_|fault("file_read_failed",422))?;
    let metadata=file.metadata().map_err(|_|fault("file_read_failed",422))?;
    if !metadata.is_file()||metadata.len()==0||metadata.len()>5*1024*1024{return Err(fault("file_size_invalid",422));}
    #[cfg(windows)] {
        use std::os::windows::io::AsRawHandle;use windows_sys::Win32::Storage::FileSystem::*;
        let mut info:BY_HANDLE_FILE_INFORMATION=unsafe{std::mem::zeroed()};
        if unsafe{GetFileInformationByHandle(file.as_raw_handle() as _,&mut info)}==0||info.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT!=0||info.nNumberOfLinks!=1{return Err(fault("file_path_invalid",422));}
    }
    let mut bytes=vec![];Read::by_ref(&mut file).take(5*1024*1024+1).read_to_end(&mut bytes).map_err(|_|fault("file_read_failed",422))?;
    if bytes.len() as u64!=metadata.len(){return Err(fault("file_size_invalid",422));}Ok((name,bytes))
}

pub(crate) fn write_new(path:&std::path::Path,bytes:&[u8],sha:&str)->Result<(),Fault>{
    if bytes.len()>5*1024*1024{return Err(fault("file_size_invalid",422));}
    if sha.len()!=64||format!("{:x}",Sha256::digest(bytes))!=sha{return Err(fault("save_hash_mismatch",422));}
    let _parents=pin_parents(path)?;let mut options=std::fs::OpenOptions::new();options.read(true).write(true).create_new(true);
    #[cfg(windows)] {use std::os::windows::fs::OpenOptionsExt;use windows_sys::Win32::Storage::FileSystem::*;options.share_mode(0).custom_flags(FILE_FLAG_OPEN_REPARSE_POINT|FILE_FLAG_WRITE_THROUGH);}
    let mut file=options.open(path).map_err(|e|fault(if e.kind()==std::io::ErrorKind::AlreadyExists{"save_file_exists"}else{"save_write_failed"},if e.kind()==std::io::ErrorKind::AlreadyExists{409}else{503}))?;
    let verified=(||->std::io::Result<bool>{file.write_all(bytes)?;file.sync_all()?;file.seek(SeekFrom::Start(0))?;let mut read=vec![];file.take(bytes.len() as u64+1).read_to_end(&mut read)?;Ok(read.len()==bytes.len()&&format!("{:x}",Sha256::digest(&read))==sha)})();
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
        write_new(&path,bytes,&sha).unwrap();assert_eq!(std::fs::read(&path).unwrap(),bytes);assert_eq!(write_new(&path,bytes,&sha).unwrap_err().code,"save_file_exists");std::fs::remove_file(path).unwrap();
    }
    #[test] fn save_prechecks_hash_and_supports_material_size_without_truncation(){
        let path=std::env::temp_dir().join(format!("d3-size-{}-{}.png",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));let bytes=vec![42u8;5*1024*1024];let sha=format!("{:x}",Sha256::digest(&bytes));
        assert_eq!(write_new(&path,&bytes,&"0".repeat(64)).unwrap_err().code,"save_hash_mismatch");assert!(!path.exists());
        write_new(&path,&bytes,&sha).unwrap();assert_eq!(std::fs::metadata(&path).unwrap().len(),bytes.len() as u64);std::fs::remove_file(path).unwrap();
    }
    #[test] fn names_and_paths_reject_active_and_device_forms(){
        for name in ["a.html","a.svg","a.exe","a.pdf:secret","../a.pdf","a.pdf."]{assert!(document_extension(name).is_err());}
        #[cfg(windows)]for path in [r"\\server\share\a.pdf",r"\\?\C:\a.pdf",r"C:\a.pdf:secret",r"C:\NUL.pdf",r"C:\COM¹.pdf",r"C:\unsafe.\a.pdf"]{assert!(safe_local_path(std::path::Path::new(path)).is_err());}
    }
}
