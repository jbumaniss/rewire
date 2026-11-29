#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use rewire_core::profile::Settings;
use rewire_runtime::{session::{Session, Snapshot}, settings_io};
use serde::Serialize;
use std::path::PathBuf;
use std::sync::{Mutex, MutexGuard};
use tauri::{Manager, State};

struct Desktop {
    path: PathBuf,
    settings: Settings,
    session: Option<Session>,
}

impl Desktop {
    fn running(&self) -> bool {
        self.session.as_ref().is_some_and(|session| !session.is_finished())
    }
}

fn lock<'a>(state: &'a State<'_, Mutex<Desktop>>) -> Result<MutexGuard<'a, Desktop>, String> {
    state.lock().map_err(|_| "Desktop state is unavailable".into())
}

#[derive(Serialize)]
struct Status {
    running: bool,
    snapshot: Snapshot,
}

#[tauri::command]
fn get_settings(state: State<'_, Mutex<Desktop>>) -> Result<Settings, String> {
    Ok(lock(&state)?.settings.clone())
}

#[tauri::command]
fn save_settings(state: State<'_, Mutex<Desktop>>, settings: Settings) -> Result<(), String> {
    let mut desktop = lock(&state)?;
    if desktop.running() { return Err("Stop the mapper before changing profiles".into()); }
    settings_io::save(&desktop.path, &settings)?;
    desktop.settings = settings;
    Ok(())
}

#[tauri::command]
fn start_mapper(state: State<'_, Mutex<Desktop>>) -> Result<(), String> {
    let mut desktop = lock(&state)?;
    if desktop.running() { return Err("Mapper is already running".into()); }
    desktop.session = Some(Session::start(&desktop.settings)?);
    Ok(())
}

#[tauri::command]
fn stop_mapper(state: State<'_, Mutex<Desktop>>) -> Result<(), String> {
    if let Some(session) = &lock(&state)?.session { session.request_stop(); }
    Ok(())
}

#[tauri::command]
fn status(state: State<'_, Mutex<Desktop>>) -> Result<Status, String> {
    let desktop = lock(&state)?;
    Ok(Status {
        running: desktop.running(),
        snapshot: desktop.session.as_ref().map(Session::snapshot).unwrap_or_default(),
    })
}

fn main() {
    let app = tauri::Builder::default()
        .setup(|app| {
            let path = settings_io::default_path()?;
            let settings = settings_io::load(&path).map_err(std::io::Error::other)?;
            app.manage(Mutex::new(Desktop { path, settings, session: None }));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![get_settings, save_settings, start_mapper, stop_mapper, status])
        .build(tauri::generate_context!())
        .expect("Could not initialize Rewire desktop");
    app.run(|app, event| {
        if matches!(event, tauri::RunEvent::Exit) {
            let state = app.state::<Mutex<Desktop>>();
            let session = state.lock().unwrap_or_else(|e| e.into_inner()).session.take();
            // Stop outside the state lock so cleanup cannot block other commands.
            if let Some(mut session) = session { let _ = session.join(); }
        }
    });
}
