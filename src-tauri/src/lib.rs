use tauri::Manager;

// Learn more about Tauri commands at https://tauri.app/develop/calling-rust/
#[tauri::command]
fn greet(name: &str) -> String {
    format!("Hello, {}! You've been greeted from Rust!", name)
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .setup(|app| {
            // 透明窗口铺满当前显示器的工作区：桌宠和所有浮窗都能在屏幕内自由拖动，
            // 空白区域由前端通过 setIgnoreCursorEvents 做点击穿透。
            // 配置里先隐藏窗口，尺寸调整好再显示，避免启动时先闪一下小窗口。
            if let Some(window) = app.get_webview_window("main") {
                if let Ok(Some(monitor)) = window.current_monitor() {
                    let area = monitor.work_area();
                    let _ = window.set_position(area.position);
                    let _ = window.set_size(area.size);
                }
                let _ = window.show();
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![greet])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
