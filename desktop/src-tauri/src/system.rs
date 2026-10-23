//! Closed current-user management commands. Renderer input never chooses an actor or URL.
use crate::bridge::{fault, identifier, Bridge, Fault};
use serde::Deserialize;
use serde_json::{json, Map, Value};

#[derive(Debug, Deserialize)]
#[serde(tag = "operation", rename_all = "snake_case", deny_unknown_fields)]
pub enum SystemRequest {
    Profile {},
    Employees { offset: Option<u32> },
    Notifications { offset: Option<u32> },
    Audit { offset: Option<u32> },
    Receipt { operation_id: String },
    UpdateProfile { operation_id: String, expected_revision: String, body: Map<String, Value> },
    NotificationRead { id: String, operation_id: String, expected_revision: String, body: Map<String, Value> },
    Logout { operation_id: String, expected_revision: String, body: Map<String, Value> },
    RevokeSessions { operation_id: String, expected_revision: String, body: Map<String, Value> },
}

type Delivery = Option<(String, String, Value)>;
fn revision(value: &str) -> Result<(), Fault> {
    if !value.is_empty() && value.len() <= 19 && value.bytes().all(|b| b.is_ascii_digit())
        && (value == "0" || !value.starts_with('0')) { Ok(()) }
    else { Err(fault("invalid_revision", 422)) }
}
fn profile(body: &Map<String, Value>) -> Result<(), Fault> {
    if body.keys().any(|key| !matches!(key.as_str(), "display_name" | "locale" | "theme" | "timezone")) {
        return Err(fault("invalid_profile", 422));
    }
    let name = body.get("display_name").and_then(Value::as_str).unwrap_or("");
    if name.trim().is_empty() || name.chars().count() > 100 || name.chars().any(char::is_control) {
        return Err(fault("invalid_profile", 422));
    }
    if body.get("locale").is_some_and(|v| !matches!(v.as_str(), Some("zh-CN" | "en" | "ms")))
        || body.get("theme").is_some_and(|v| !matches!(v.as_str(), Some("system" | "light" | "dark"))) {
        return Err(fault("invalid_profile", 422));
    }
    if let Some(zone) = body.get("timezone") {
        let zone = zone.as_str().ok_or_else(|| fault("invalid_profile", 422))?;
        if zone.is_empty() || zone.len() > 80 || !zone.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'/' | b'_' | b'-' | b'+')) {
            return Err(fault("invalid_profile", 422));
        }
    }
    Ok(())
}
pub(crate) fn route(request: &SystemRequest) -> Result<(String, Vec<(String, String)>, Delivery), Fault> {
    let mut query = vec![];
    let mut delivery = None;
    let path = match request {
        SystemRequest::Profile {} => "/v1/me".into(),
        SystemRequest::Receipt { operation_id } => format!("/v1/me/operations/{}", identifier(operation_id)?),
        SystemRequest::Employees { offset } | SystemRequest::Notifications { offset } | SystemRequest::Audit { offset } => {
            let offset = offset.unwrap_or(0);
            if offset > 10000 { return Err(fault("invalid_offset", 422)); }
            query.extend([("offset".into(), offset.to_string()), ("limit".into(), "100".into())]);
            match request { SystemRequest::Employees { .. } => "/v1/employees", SystemRequest::Notifications { .. } => "/v1/notifications", _ => "/v1/audit" }.into()
        }
        SystemRequest::UpdateProfile { operation_id, expected_revision, body }
        | SystemRequest::NotificationRead { operation_id, expected_revision, body, .. }
        | SystemRequest::Logout { operation_id, expected_revision, body }
        | SystemRequest::RevokeSessions { operation_id, expected_revision, body } => {
            identifier(operation_id)?;
            revision(expected_revision)?;
            if serde_json::to_vec(body).map_err(|_| fault("invalid_input", 422))?.len() > 16384 { return Err(fault("request_too_large", 422)); }
            let path = match request {
                SystemRequest::UpdateProfile { .. } => { profile(body)?; "/v1/me/profile".into() }
                SystemRequest::NotificationRead { id, .. } => format!("/v1/notifications/{}/read", identifier(id)?),
                SystemRequest::Logout { .. } => "/v1/auth/logout".into(),
                _ => "/v1/me/sessions/revoke".into(),
            };
            if !matches!(request, SystemRequest::UpdateProfile { .. }) && !body.is_empty() { return Err(fault("invalid_input", 422)); }
            delivery = Some((operation_id.clone(), expected_revision.clone(), json!(body)));
            path
        }
    };
    Ok((path, query, delivery))
}

#[tauri::command]
pub async fn api_system(request: SystemRequest, state: tauri::State<'_, Bridge>) -> Result<Value, Fault> {
    let (path, query, delivery) = route(&request)?;
    if let Some((key, _, _)) = &delivery { state.reserve_system(key)?; }
    state.isolated_health().await?;
    state.send(&path, &query, true, delivery).await
}

#[cfg(test)]
mod tests {
    use super::*;
    const ID: &str = "12345678-1234-4234-8234-123456789abc";
    #[test]
    fn closed_management_inputs_reject_privilege_and_url_fields() {
        for input in [json!({"operation":"fetch","url":"http://evil"}), json!({"operation":"profile","role":"admin"}), json!({"operation":"employees","method":"POST"}), json!({"operation":"logout","url":"http://evil"})] {
            assert!(serde_json::from_value::<SystemRequest>(input).is_err());
        }
        for body in [json!({"display_name":"A","role":"admin"}), json!({"display_name":"A","countries":["SG"]}), json!({"display_name":"A","employee_id":ID}), json!({"display_name":"A","theme":"evil"}), json!({"display_name":"A","timezone":null})] {
            let input = json!({"operation":"update_profile","operation_id":ID,"expected_revision":"0","body":body});
            assert!(route(&serde_json::from_value(input).unwrap()).is_err());
        }
    }
    #[test]
    fn management_routes_validate_decimal_revisions_and_empty_mutations() {
        let input = json!({"operation":"update_profile","operation_id":ID,"expected_revision":"0","body":{"display_name":"A","locale":"en","theme":"dark","timezone":"Asia/Singapore"}});
        assert_eq!(route(&serde_json::from_value(input.clone()).unwrap()).unwrap().0, "/v1/me/profile");
        for invalid in [ID.to_owned(), "a".repeat(64), "../me".into(), "".into(), "00".into(), "01".into(), "-1".into(), "1".repeat(20), "1.0".into()] {
            let mut value = input.clone(); value["expected_revision"] = json!(invalid);
            assert!(route(&serde_json::from_value(value).unwrap()).is_err());
        }
        for valid in ["0", "1", "100", "9999999999999999999"] { assert!(revision(valid).is_ok()); }
        let input = json!({"operation":"notification_read","id":"../profile","operation_id":ID,"expected_revision":"1","body":{}});
        assert!(route(&serde_json::from_value(input).unwrap()).is_err());
        let input = json!({"operation":"logout","operation_id":ID,"expected_revision":"1","body":{"role":"admin"}});
        assert!(route(&serde_json::from_value(input).unwrap()).is_err());
    }
}
