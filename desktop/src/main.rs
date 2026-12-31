#![cfg_attr(target_os = "windows", windows_subsystem = "windows")]

use std::env;
use std::fs;
use std::net::{TcpListener, TcpStream};
use std::process::{Child, Command};
use std::thread;
use std::time::Duration;

use tao::dpi::LogicalSize;
use tao::event::{Event, WindowEvent};
use tao::event_loop::{ControlFlow, EventLoop};
use tao::window::WindowBuilder;
use wry::WebViewBuilder;

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

#[cfg(target_os = "windows")]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

const EMBEDDED_SERVER: &str = include_str!("../../scripts/doc_reader_pad.py");

fn pick_free_port() -> u16 {
    TcpListener::bind("127.0.0.1:0")
        .and_then(|l| l.local_addr())
        .map(|a| a.port())
        .unwrap_or(8766)
}

fn spawn_backend(port: u16, file_arg: Option<String>) -> Option<Child> {
    let runtime_dir = env::temp_dir().join("doc_reader_pad_runtime");
    let _ = fs::create_dir_all(&runtime_dir);
    let script_path = runtime_dir.join("doc_reader_pad.py");
    fs::write(&script_path, EMBEDDED_SERVER).ok()?;

    let mut cmd = Command::new("python");
    cmd.arg(&script_path)
        .arg("--no-open")
        .arg("--port")
        .arg(port.to_string());
    if let Some(f) = file_arg {
        cmd.arg(f);
    }
    #[cfg(target_os = "windows")]
    cmd.creation_flags(CREATE_NO_WINDOW);

    let child = cmd.spawn().ok()?;
    for _ in 0..40 {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            break;
        }
        thread::sleep(Duration::from_millis(100));
    }
    Some(child)
}

fn main() -> wry::Result<()> {
    let file_arg = env::args().nth(1);
    let port = pick_free_port();
    let mut backend = spawn_backend(port, file_arg);

    let event_loop = EventLoop::new();
    let window = WindowBuilder::new()
        .with_title("doc-reader-pad — Voice Reader & Scratchpad")
        .with_inner_size(LogicalSize::new(1180.0, 780.0))
        .with_min_inner_size(LogicalSize::new(680.0, 480.0))
        .build(&event_loop)
        .expect("Failed to create desktop window");

    let url = format!("http://127.0.0.1:{}/?desktop=1", port);
    let _webview = WebViewBuilder::new()
        .with_url(&url)
        .build(&window)?;

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Wait;
        if let Event::WindowEvent {
            event: WindowEvent::CloseRequested,
            ..
        } = event
        {
            if let Some(ref mut child) = backend {
                let _ = child.kill();
            }
            *control_flow = ControlFlow::Exit;
        }
    });
}
