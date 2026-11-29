use std::io::Cursor;
use std::time::Duration;

use base64::Engine;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::Manager;

// Learn more about Tauri commands at https://tauri.app/develop/calling-rust/
#[tauri::command]
fn greet(name: &str) -> String {
    format!("Hello, {}! You've been greeted from Rust!", name)
}

/// 抓取桌宠所在显示器的画面，返回 PNG data URL。
/// 抓图前先把透明窗口藏起来，避免桌宠 / 浮窗被截进题目图片里。
#[tauri::command]
async fn capture_screen(window: tauri::WebviewWindow) -> Result<String, String> {
    let monitor = window
        .current_monitor()
        .map_err(|error| error.to_string())?;
    let monitor_name = monitor.as_ref().and_then(|item| item.name().cloned());
    let monitor_position = monitor.as_ref().map(|item| *item.position());

    let _ = window.hide();
    let captured = tauri::async_runtime::spawn_blocking(move || {
        // 等窗口真正从合成器上消失，再抓屏
        std::thread::sleep(Duration::from_millis(180));
        let target = pick_monitor(monitor_name.as_deref(), monitor_position)?;
        let image = target
            .capture_image()
            .map_err(|error| format!("截屏失败：{error}"))?;

        let mut buffer = Vec::new();
        image::DynamicImage::ImageRgba8(image)
            .write_to(&mut Cursor::new(&mut buffer), image::ImageFormat::Png)
            .map_err(|error| format!("截图编码失败：{error}"))?;

        Ok::<Vec<u8>, String>(buffer)
    })
    .await
    .map_err(|error| error.to_string())?;

    // 无论成功与否都要把窗口放回来，否则用户会以为桌宠消失了
    let _ = window.show();
    let _ = window.set_focus();
    // 截图框选层需要立即接收鼠标，避免窗口隐藏期间定时器被节流导致点不动
    let _ = window.set_ignore_cursor_events(false);

    let png = captured?;
    Ok(format!(
        "data:image/png;base64,{}",
        base64::engine::general_purpose::STANDARD.encode(png)
    ))
}

/// 优先用显示器名称匹配，其次按左上角坐标，最后退回主显示器。
fn pick_monitor(
    name: Option<&str>,
    position: Option<tauri::PhysicalPosition<i32>>,
) -> Result<xcap::Monitor, String> {
    let monitors = xcap::Monitor::all().map_err(|error| format!("找不到显示器：{error}"))?;

    if let Some(name) = name {
        if let Some(found) = monitors
            .iter()
            .find(|item| item.name().map(|value| value == name).unwrap_or(false))
        {
            return Ok(found.clone());
        }
    }

    if let Some(position) = position {
        if let Some(found) = monitors.iter().find(|item| {
            item.x().ok() == Some(position.x) && item.y().ok() == Some(position.y)
        }) {
            return Ok(found.clone());
        }
    }

    monitors
        .iter()
        .find(|item| item.is_primary().unwrap_or(false))
        .cloned()
        .or_else(|| monitors.into_iter().next())
        .ok_or_else(|| "没有找到可以截图的显示器".to_string())
}

/// 图标栏（系统托盘）：显示桌宠 / 退出。
fn setup_tray(app: &tauri::App) -> tauri::Result<()> {
    let show = MenuItem::with_id(app, "show", "显示桌宠", true, None::<&str>)?;
    let quit = MenuItem::with_id(app, "quit", "退出", true, None::<&str>)?;
    let menu = Menu::with_items(app, &[&show, &quit])?;

    let mut builder = TrayIconBuilder::new()
        .tooltip("错题喵")
        .menu(&menu)
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| match event.id.as_ref() {
            "show" => {
                if let Some(window) = app.get_webview_window("main") {
                    let _ = window.show();
                    let _ = window.set_focus();
                }
            }
            "quit" => app.exit(0),
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                let app = tray.app_handle();
                if let Some(window) = app.get_webview_window("main") {
                    let _ = window.show();
                    let _ = window.set_focus();
                }
            }
        });

    if let Some(icon) = app.default_window_icon() {
        builder = builder.icon(icon.clone());
    }

    builder.build(app)?;
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .on_window_event(|window, event| {
            // Alt+F4 / Cmd+W 只把桌宠收回图标栏，真正退出走托盘菜单
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
            }
        })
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

            setup_tray(app)?;
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![greet, capture_screen])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
