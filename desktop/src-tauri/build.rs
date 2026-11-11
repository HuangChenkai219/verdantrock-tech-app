fn main() {
    tauri_build::try_build(tauri_build::Attributes::new()
        .app_manifest(tauri_build::AppManifest::new().commands(&["api_read","api_review","api_export","api_config","api_control","api_crm","api_material","api_system","api_workspace","api_acra_csv","api_owner"])))
        .expect("Tauri manifest");
}
