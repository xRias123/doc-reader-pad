#![cfg_attr(target_os = "windows", windows_subsystem = "windows")]

use std::env;
use std::net::TcpStream;
use std::path::PathBuf;
use std::process::Command;
use std::thread;
use std::time::Duration;

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

#[cfg(target_os = "windows")]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

fn find_script() -> Option<PathBuf> {
    if let Ok(exe) = env::current_exe() {
        if let Some(dir) = exe.parent() {
            let local = dir.join("scripts").join("doc_reader_pad.py");
            if local.is_file() {
                return Some(local);
            }
            if let Some(parent) = dir.parent() {
                let up = parent.join("scripts").join("doc_reader_pad.py");
                if up.is_file() {
                    return Some(up);
                }
            }
        }
    }
    if let Ok(home) = env::var("USERPROFILE").or_else(|_| env::var("HOME")) {
        let skill = PathBuf::from(home)
            .join(".gemini")
            .join("config")
            .join("skills")
            .join("doc-reader-pad")
            .join("scripts")
            .join("doc_reader_pad.py");
        if skill.is_file() {
            return Some(skill);
        }
    }
    None
}

fn open_browser(url: &str) {
    #[cfg(target_os = "windows")]
    {
        let _ = Command::new("cmd")
            .args(["/C", "start", "", url])
            .creation_flags(CREATE_NO_WINDOW)
            .spawn();
    }
    #[cfg(target_os = "macos")]
    {
        let _ = Command::new("open").arg(url).spawn();
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        let _ = Command::new("xdg-open").arg(url).spawn();
    }
}

fn main() {
    let url = "http://127.0.0.1:8766/";
    let file_arg = env::args().nth(1);

    // If server already running and no explicit file passed, just open browser
    if file_arg.is_none() && TcpStream::connect("127.0.0.1:8766").is_ok() {
        open_browser(url);
        return;
    }

    if let Some(script) = find_script() {
        let mut cmd = Command::new("python");
        cmd.arg(script).arg("--no-open").arg("--port").arg("8766");
        if let Some(f) = file_arg {
            cmd.arg(f);
        }
        #[cfg(target_os = "windows")]
        cmd.creation_flags(CREATE_NO_WINDOW);

        let _ = cmd.spawn();

        for _ in 0..30 {
            if TcpStream::connect("127.0.0.1:8766").is_ok() {
                break;
            }
            thread::sleep(Duration::from_millis(120));
        }
        open_browser(url);
    }
}
