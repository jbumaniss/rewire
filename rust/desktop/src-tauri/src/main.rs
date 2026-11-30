#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod runtime_control;

use rewire_core::aim::AimSettings;
use rewire_core::profile::Settings;
use rewire_runtime::session::Snapshot;
use runtime_control::RuntimeControl;
use std::sync::Mutex;
use rewire_runtime::settings_io;
use std::path::PathBuf;
use tauri::{Manager, State};

struct Desktop {
    path: PathBuf,
    runtime: Mutex<RuntimeControl>,
}

#[tauri::command]
fn get_settings(state: State<'_, Desktop>) -> Result<Settings, String> {
    settings_io::load(&state.path)
}

#[tauri::command]
fn save_settings(state: State<'_, Desktop>, settings: Settings) -> Result<(), String> {
    settings_io::save(&state.path, &settings)
}

#[tauri::command]
fn settings_path(state: State<'_, Desktop>) -> String {
    state.path.display().to_string()
}

#[tauri::command]
fn export_settings(state: State<'_, Desktop>, settings: Settings) -> Result<String, String> {
    settings_io::export(&state.path, &settings).map(|path| path.display().to_string())
}

#[tauri::command]
fn import_settings_json(json: String) -> Result<Settings, String> {
    settings_io::parse_import(&json)
}

#[tauri::command]
fn copy_profile(mut settings: Settings, blank: bool) -> Result<Settings, String> {
    settings.copy_active_profile(blank).map_err(str::to_owned)?;
    Ok(settings)
}

#[tauri::command]
fn remove_profile(mut settings: Settings) -> Result<Settings, String> {
    settings.remove_active_profile().map_err(str::to_owned)?;
    Ok(settings)
}

#[tauri::command]
fn runtime_status(state: State<'_, Desktop>) -> Snapshot {
    state.runtime.lock().unwrap_or_else(|e| e.into_inner()).snapshot()
}

#[tauri::command]
fn set_mapper_enabled(state: State<'_, Desktop>, enabled: bool) -> Result<(), String> {
    state.runtime.lock().unwrap_or_else(|e| e.into_inner()).set_enabled(enabled)
}

#[tauri::command]
fn set_mapper_aim(state: State<'_, Desktop>, aim: AimSettings) -> Result<(), String> {
    state.runtime.lock().unwrap_or_else(|e| e.into_inner()).set_aim(aim)
}

#[tauri::command]
fn connect_mapper(state: State<'_, Desktop>) -> Result<(), String> {
    state.runtime.lock().unwrap_or_else(|e| e.into_inner()).connect(false)
}

#[tauri::command]
fn stop_mapper(state: State<'_, Desktop>) -> Result<(), String> {
    state.runtime.lock().unwrap_or_else(|e| e.into_inner()).stop()
}

fn main() {
    // Unprivileged WebView; the separate native runtime owns input and output.
    tauri::Builder::default()
        .setup(|app| {
            let path = settings_io::default_path()?;
            settings_io::load(&path).map_err(std::io::Error::other)?;
            app.manage(Desktop { path, runtime: Mutex::new(RuntimeControl::default()) });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_settings, save_settings, settings_path, export_settings, import_settings_json, copy_profile, remove_profile, runtime_status, set_mapper_enabled, set_mapper_aim, connect_mapper, stop_mapper])
        .run(tauri::generate_context!())
        .expect("Could not initialize VGT desktop");
}
