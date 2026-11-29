#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use rewire_core::profile::Settings;
use rewire_runtime::settings_io;
use std::path::PathBuf;
use tauri::{Manager, State};

struct Desktop {
    path: PathBuf,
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
fn copy_profile(mut settings: Settings, blank: bool) -> Result<Settings, String> {
    settings.copy_active_profile(blank).map_err(str::to_owned)?;
    Ok(settings)
}

#[tauri::command]
fn remove_profile(mut settings: Settings) -> Result<Settings, String> {
    settings.remove_active_profile().map_err(str::to_owned)?;
    Ok(settings)
}

fn main() {
    // Deliberately unprivileged editor. No driver creation or hook capture
    // inside the WebView process. Headless sessions consume a saved snapshot.
    tauri::Builder::default()
        .setup(|app| {
            let path = settings_io::default_path()?;
            settings_io::load(&path).map_err(std::io::Error::other)?;
            app.manage(Desktop { path });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_settings, save_settings, copy_profile, remove_profile])
        .run(tauri::generate_context!())
        .expect("Could not initialize VGT profile editor");
}
