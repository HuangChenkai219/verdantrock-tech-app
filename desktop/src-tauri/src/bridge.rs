use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{path::PathBuf, time::Duration, collections::HashSet, sync::Mutex};

#[derive(Debug, Serialize)]
pub struct Fault { pub status: u16, pub code: String, pub request_id: String, pub fields: Vec<String> }
pub(crate) fn fault(code:&str,status:u16)->Fault { Fault {status,code:code.into(),request_id:String::new(),fields:vec![]} }

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Connection { port:u16, token:String, expires_at:String, development_only:bool, #[serde(default)] review_writes:bool, #[serde(default)] export_writes:bool }
pub struct Bridge { connection:Result<Connection, String>, client:reqwest::Client, dispatched:Mutex<HashSet<String>>, pub(crate) saves:Mutex<std::collections::HashMap<String,Value>> }

fn reserve_delivery(dispatched:&Mutex<HashSet<String>>,key:&str)->Result<(),Fault>{
    let mut keys=dispatched.lock().map_err(|_|fault("review_delivery_unavailable",503))?;
    if keys.contains(key){return Err(fault("review_result_query_required",0));}
    if keys.len()>=1000{return Err(fault("review_delivery_limit",503));}
    keys.insert(key.to_owned());Ok(())
}

#[derive(Debug, Deserialize)]
#[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
pub enum ReadRequest {
    Health {}, Session {}, Leads {country_code:Option<String>,text:Option<String>,offset:Option<u32>},
    Lead{id:String}, Evidence{id:String}, Suggestions{id:String}, Places{id:String},
    RegistrationHistory{id:String}, ReviewCapabilities{id:String}, ReviewOperation{id:String,operation_id:String}, Reviews {}, Relationships {}, Plans {}, Plan{id:String},
    History {}, Run{id:String}, Logs{execution_id:Option<String>,after_id:Option<u64>}, Budget {},
    ExportCapabilities {}, Exports{offset:Option<u32>}, ExportHistory{offset:Option<u32>}, ExportDetail{id:String}, ExportAudit{id:String}, ExportOperation{operation_id:String},
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all="snake_case")]
pub enum ReviewAction { Confirm, Reject, Defer, Undo }
#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all="snake_case")]
pub enum ReviewDimension { Industry, Production, Factory }
#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all="snake_case")]
pub enum RightsStatus { Permitted, Unknown, Denied, ContractRequired }
#[derive(Debug, Deserialize)]
#[serde(tag="operation",rename_all="snake_case",deny_unknown_fields)]
pub enum WriteRequest { RegistrationReview { candidate_id:String, operation_id:String, expected_revision:String,
    action:ReviewAction, dimension:ReviewDimension, reason:String, evidence_url:Option<String>,
    rights_status:RightsStatus, rights_basis:String } }

fn write_payload(request:&WriteRequest)->Result<(String,String,String,Value),Fault> {
    let WriteRequest::RegistrationReview{candidate_id,operation_id,expected_revision,action,dimension,reason,evidence_url,rights_status,rights_basis}=request;
    identifier(candidate_id)?;identifier(operation_id)?;
    if expected_revision!="0" {identifier(expected_revision)?;}
    if reason.is_empty() || reason.chars().count()>1000 || rights_basis.chars().count()>500 || evidence_url.as_ref().is_some_and(|s|s.len()>2048) {return Err(fault("invalid_input",422));}
    Ok((format!("/v1/reviews/registrations/{candidate_id}"),operation_id.clone(),expected_revision.clone(),
        serde_json::json!({"action":action,"dimension":dimension,"reason":reason,"evidence_url":evidence_url,"rights_status":rights_status,"rights_basis":rights_basis})))
}

pub(crate) fn identifier(id:&str)->Result<&str,Fault> {
    if uuid::Uuid::parse_str(id).map(|v|v.to_string()==id).unwrap_or(false) { Ok(id) }
    else { Err(fault("invalid_identifier",422)) }
}

pub fn endpoint(request:&ReadRequest)->Result<(String,Vec<(String,String)>),Fault> {
    let mut query=vec![];
    let path=match request {
        ReadRequest::Health{}=>"/v1/health".into(),ReadRequest::Session{}=>"/v1/session".into(),
        ReadRequest::Leads{country_code,text,offset}=>{
            let offset=offset.unwrap_or(0);if offset>10000 {return Err(fault("invalid_offset",422));}
            query.extend([("limit".into(),"12".into()),("offset".into(),offset.to_string()),("provider".into(),"sg_acra".into())]);
            if let Some(country)=country_code {if country.len()!=2 || !country.bytes().all(|c|c.is_ascii_uppercase()){return Err(fault("invalid_country",422));}query.push(("country_code".into(),country.clone()));}
            if let Some(text)=text {if text.chars().count()>200{return Err(fault("invalid_text",422));}query.push(("text".into(),text.clone()));}
            "/v1/leads".into()
        },
        ReadRequest::Lead{id}=>format!("/v1/leads/{}",identifier(id)?),
        ReadRequest::Evidence{id}=>format!("/v1/leads/{}/evidence",identifier(id)?),
        ReadRequest::Suggestions{id}=>format!("/v1/leads/{}/suggestions",identifier(id)?),
        ReadRequest::Places{id}=>format!("/v1/leads/{}/places",identifier(id)?),
        ReadRequest::RegistrationHistory{id}=>format!("/v1/reviews/registrations/{}/history",identifier(id)?),
        ReadRequest::ReviewCapabilities{id}=>format!("/v1/reviews/registrations/{}/capabilities",identifier(id)?),
        ReadRequest::ReviewOperation{id,operation_id}=>format!("/v1/reviews/registrations/{}/operations/{}",identifier(id)?,identifier(operation_id)?),
        ReadRequest::Reviews{}=>"/v1/reviews".into(),ReadRequest::Relationships{}=>"/v1/relationships".into(),
        ReadRequest::Plans{}=>"/v1/worker/plans".into(),ReadRequest::Plan{id}=>format!("/v1/worker/plans/{}",identifier(id)?),
        ReadRequest::History{}=>"/v1/worker/history".into(),ReadRequest::Run{id}=>format!("/v1/worker/runs/{}",identifier(id)?),
        ReadRequest::Logs{execution_id,after_id}=>{if let Some(id)=execution_id{query.push(("execution_id".into(),identifier(id)?.into()));}query.push(("after_id".into(),after_id.unwrap_or(0).to_string()));"/v1/worker/logs".into()},
        ReadRequest::Budget{}=>"/v1/worker/budget".into(),
        ReadRequest::ExportCapabilities{}=>"/v1/exports/capabilities".into(),
        ReadRequest::Exports{offset}|ReadRequest::ExportHistory{offset}=>{
            if offset.unwrap_or(0)>10000{return Err(fault("invalid_offset",422));}
            query.push(("offset".into(),offset.unwrap_or(0).to_string()));
            if matches!(request,ReadRequest::Exports{..}){"/v1/exports".into()}else{"/v1/exports/history".into()}
        },
        ReadRequest::ExportDetail{id}=>format!("/v1/exports/{}",identifier(id)?),
        ReadRequest::ExportAudit{id}=>format!("/v1/exports/{}/history",identifier(id)?),
        ReadRequest::ExportOperation{operation_id}=>format!("/v1/exports/operations/{}",identifier(operation_id)?),
    };
    if !matches!(request,ReadRequest::Leads{..}|ReadRequest::Health{}|ReadRequest::Session{}|ReadRequest::Lead{..}|ReadRequest::Evidence{..}|ReadRequest::Plan{..}|ReadRequest::Run{..}|ReadRequest::Budget{}|ReadRequest::Suggestions{..}|ReadRequest::ReviewCapabilities{..}|ReadRequest::ReviewOperation{..}|ReadRequest::ExportCapabilities{}|ReadRequest::ExportDetail{..}|ReadRequest::ExportOperation{..}) {query.push(("limit".into(),"100".into()));}
    Ok((path,query))
}

fn load_connection()->Result<Connection,String> {
    let path=PathBuf::from(std::env::var("VERDANTROCK_D13_CONFIG").map_err(|_|"connection_not_configured")?);
    let path=path.canonicalize().map_err(|_|"connection_config_unavailable")?;
    let parent=path.parent().ok_or("connection_config_invalid")?;
    if path.file_name().and_then(|v|v.to_str())!=Some("desktop-connection.json") || !parent.file_name().and_then(|v|v.to_str()).unwrap_or("").starts_with("d1_3_")
        || parent.parent().and_then(|p|p.file_name()).and_then(|v|v.to_str())!=Some("test_tmp") {return Err("isolated_config_required".into());}
    let bytes=std::fs::read(path).map_err(|_|"connection_config_unavailable")?;
    if bytes.len()>4096{return Err("connection_config_invalid".into());}
    let config:Connection=serde_json::from_slice(&bytes).map_err(|_|"connection_config_invalid")?;
    if !config.development_only || config.port<1024 || config.token.len()>256 || (!config.token.is_empty() && config.token.len()<32) {return Err("connection_config_invalid".into());}
    Ok(config)
}

impl Bridge {
    pub fn new()->Self {Self {connection:load_connection(),dispatched:Mutex::new(HashSet::new()),saves:Mutex::new(std::collections::HashMap::new()),client:reqwest::Client::builder().no_proxy()
        .retry(reqwest::retry::never())
        .redirect(reqwest::redirect::Policy::none()).connect_timeout(Duration::from_secs(1))
        .timeout(Duration::from_secs(3)).build().expect("local HTTP client")}}
    pub(crate) async fn send(&self,path:&str,query:&[(String,String)],authenticated:bool,write:Option<(String,String,Value)>)->Result<Value,Fault> {
        let config=self.connection.as_ref().map_err(|code|fault(code,503))?;
        let expires=chrono::DateTime::parse_from_rfc3339(&config.expires_at).map_err(|_|fault("connection_config_invalid",503))?;
        if expires<=chrono::Utc::now(){return Err(fault("development_session_expired",401));}
        let url=format!("http://127.0.0.1:{}{}",config.port,path);
        let mut request=if let Some((key,revision,body))=write {
            if path=="/v1/exports" {
                if !config.export_writes{return Err(fault("export_writes_disabled",403));}
                self.client.post(url).header("Idempotency-Key",key).json(&body)
            }else{
                if !config.review_writes{return Err(fault("review_writes_disabled",403));}
                self.client.post(url).header("Idempotency-Key",key).header("If-Match",format!("\"{revision}\"")).json(&body)
            }
        } else {self.client.get(url).query(query)};
        if authenticated && !config.token.is_empty(){request=request.bearer_auth(&config.token);}
        let mut response=request.send().await.map_err(|e|fault(if e.is_connect(){"api_disconnected"}else if e.is_timeout(){"api_timeout"}else{"api_disconnected"},0))?;
        let status=response.status().as_u16();
        let mut bytes=Vec::new();
        while let Some(chunk)=response.chunk().await.map_err(|e|fault(if e.is_timeout(){"api_timeout"}else{"api_disconnected"},0))? {
            if bytes.len()+chunk.len()>524288{return Err(fault("response_too_large",502));}bytes.extend_from_slice(&chunk);
        }
        let value:Value=serde_json::from_slice(&bytes).map_err(|_|fault("invalid_api_response",502))?;
        if value["api_version"]!="lead-http.v1"{return Err(fault("contract_mismatch",502));}
        if status!=200 && !(path=="/v1/exports" && status==202) {
            let code=value["error"]["code"].as_str().unwrap_or("api_error");
            let code=if code.len()<=80 && code.bytes().all(|c|c.is_ascii_lowercase()||c.is_ascii_digit()||c==b'_'){code}else{"api_error"};
            let request_id=value["request_id"].as_str().filter(|v|uuid::Uuid::parse_str(v).is_ok()).unwrap_or("");
            let fields=value["error"]["fields"].as_array().map(|items|items.iter().filter_map(|v|v.as_str())
                .filter(|v|v.len()<=100&&v.bytes().all(|c|c.is_ascii_lowercase()||c==b'_'||c==b'.')).take(10).map(String::from).collect()).unwrap_or_default();
            return Err(Fault{status,code:code.into(),request_id:request_id.into(),fields});
        }
        if value.get("data").is_none() || value["request_id"].as_str().is_none(){return Err(fault("invalid_api_response",502));}
        Ok(value)
    }
    pub async fn read(&self,request:ReadRequest)->Result<Value,Fault> {
        let (path,query)=endpoint(&request)?;
        let health=self.isolated_health().await?;
        if matches!(request,ReadRequest::Health{}){return Ok(health);}
        self.send(&path,&query,true,None).await
    }
    pub(crate) async fn isolated_health(&self)->Result<Value,Fault>{
        let health=self.send("/v1/health",&[],false,None).await?;
        let d=&health["data"];
        if d["lead_contract"]!="lead-collection.v1" || d["worker_contract"]!="lead-worker.v1" || d["api_version"]!="lead-http.v1" {return Err(fault("contract_mismatch",502));}
        if d["mode"]!="development" || d["real_network_enabled"]!=false {return Err(fault("isolation_required",503));}
        Ok(health)
    }
    pub async fn write(&self,request:WriteRequest)->Result<Value,Fault>{
        let (path,key,revision,body)=write_payload(&request)?;
        // Tauri may fall back from custom-protocol IPC to postMessage during reload.
        // Even that duplicate delivery must query a receipt instead of sending POST again.
        reserve_delivery(&self.dispatched,&key)?;
        self.isolated_health().await?;
        self.send(&path,&[],true,Some((key,revision,body))).await
    }
    pub(crate) fn reserve_export(&self,key:&str)->Result<(),Fault>{
        reserve_delivery(&self.dispatched,&format!("export:{key}")).map_err(|e|if e.code=="review_result_query_required"{fault("export_result_query_required",0)}else{e})
    }
    pub(crate) async fn download_csv(&self,id:&str,key:&str)->Result<(Vec<u8>,String),Fault>{
        use sha2::{Digest,Sha256};
        identifier(id)?;identifier(key)?;self.isolated_health().await?;
        let config=self.connection.as_ref().map_err(|code|fault(code,503))?;
        if !config.export_writes{return Err(fault("export_writes_disabled",403));}
        let mut response=self.client.get(format!("http://127.0.0.1:{}/v1/exports/{id}/download",config.port))
            .bearer_auth(&config.token).header("Idempotency-Key",key).send().await
            .map_err(|e|fault(if e.is_timeout(){"api_timeout"}else{"api_disconnected"},0))?;
        let status=response.status().as_u16();let headers=response.headers().clone();let mut bytes=vec![];
        while let Some(chunk)=response.chunk().await.map_err(|_|fault("api_timeout",0))?{
            if bytes.len()+chunk.len()>524288{return Err(fault("response_too_large",502));}bytes.extend_from_slice(&chunk);
        }
        if status!=200{
            let value:Value=serde_json::from_slice(&bytes).map_err(|_|fault("invalid_api_response",502))?;
            let code=value["error"]["code"].as_str().filter(|v|v.len()<=80&&v.bytes().all(|c|c.is_ascii_lowercase()||c.is_ascii_digit()||c==b'_')).unwrap_or("api_error");
            return Err(Fault{status,code:code.into(),request_id:value["request_id"].as_str().filter(|v|uuid::Uuid::parse_str(v).is_ok()).unwrap_or("").into(),fields:vec![]});
        }
        let sha=format!("{:x}",Sha256::digest(&bytes));
        if headers.get("x-export-id").and_then(|v|v.to_str().ok())!=Some(id)
            || headers.get("x-content-sha256").and_then(|v|v.to_str().ok())!=Some(sha.as_str())
            || !headers.get("content-type").and_then(|v|v.to_str().ok()).unwrap_or("").starts_with("text/csv")
            || !bytes.starts_with(&[0xef,0xbb,0xbf]) || std::str::from_utf8(&bytes).is_err(){return Err(fault("invalid_export_content",502));}
        Ok((bytes,sha))
    }
}

#[tauri::command]
pub async fn api_read(request:ReadRequest,state:tauri::State<'_,Bridge>)->Result<Value,Fault>{state.read(request).await}
#[tauri::command]
pub async fn api_review(request:WriteRequest,state:tauri::State<'_,Bridge>)->Result<Value,Fault>{state.write(request).await}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    #[test] fn export_reads_use_closed_operations_not_a_url(){
        let request:ReadRequest=serde_json::from_value(json!({"operation":"export_capabilities"})).unwrap();
        assert_eq!(endpoint(&request).unwrap().0,"/v1/exports/capabilities");
        assert!(serde_json::from_value::<ReadRequest>(json!({"operation":"export_capabilities","url":"http://evil"})).is_err());
    }
    #[test] fn ipc_fallback_cannot_dispatch_the_same_write_twice(){
        let keys=Mutex::new(HashSet::new());assert!(reserve_delivery(&keys,"operation").is_ok());
        let error=reserve_delivery(&keys,"operation").unwrap_err();assert_eq!(error.code,"review_result_query_required");assert_eq!(error.status,0);
    }
    #[test] fn review_surface_excludes_sales_actor_headers_and_arbitrary_urls(){
        let base=json!({"operation":"registration_review","candidate_id":"a","operation_id":"b","expected_revision":"0","action":"defer","dimension":"industry","reason":"review","evidence_url":null,"rights_status":"unknown","rights_basis":""});
        for (key,value) in [("dimension",json!("sales")),("actor",json!("admin")),("url",json!("http://evil")),("method",json!("DELETE"))] {
            let mut input=base.clone();input[key]=value;assert!(serde_json::from_value::<WriteRequest>(input).is_err());
        }
        let value=serde_json::from_value::<WriteRequest>(base).unwrap();assert!(write_payload(&value).is_err());
    }
    #[test] fn renderer_cannot_supply_url_method_headers_or_write_operation(){
        for input in [json!({"operation":"fetch","url":"https://example.com"}),json!({"operation":"leads","url":"http://evil"}),json!({"operation":"session","token":"fake"}),json!({"operation":"plans","method":"POST"})]{assert!(serde_json::from_value::<ReadRequest>(input).is_err());}
    }
    #[test] fn rejects_identifier_traversal_and_large_pages(){
        assert!(endpoint(&ReadRequest::Lead{id:"../worker/budget".into()}).is_err());
        assert!(endpoint(&ReadRequest::Leads{country_code:None,text:None,offset:Some(10001)}).is_err());
    }
    #[test] fn builds_fixed_encoded_query_without_interpreting_user_text(){
        let (path,q)=endpoint(&ReadRequest::Leads{country_code:Some("SG".into()),text:Some("a&provider=evil".into()),offset:Some(12)}).unwrap();
        assert_eq!(path,"/v1/leads");assert!(q.contains(&("text".into(),"a&provider=evil".into())));assert!(q.contains(&("provider".into(),"sg_acra".into())));
    }
}
