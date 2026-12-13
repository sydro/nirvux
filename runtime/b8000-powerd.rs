// SPDX-License-Identifier: GPL-3.0-only
//! Watch the MT6320 power key and toggle the Phosh display on release.

use std::env;
use std::ffi::{c_int, c_ulong};
use std::fs::{self, OpenOptions};
use std::io::{self, Read, Write};
use std::os::fd::AsRawFd;
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::thread;
use std::time::{Duration, Instant};

const O_NONBLOCK: i32 = 0x800;
const EVENT_LEN: usize = 16; // Linux input_event on armv7
const EV_KEY: u16 = 1;
const EV_REL: u16 = 2;
const EV_ABS: u16 = 3;
const KEY_POWER: u16 = 116;
const EVIOCGRAB: c_ulong = 0x4004_4590;

unsafe extern "C" {
    fn ioctl(fd: c_int, request: c_ulong, ...) -> c_int;
}

fn input_path() -> io::Result<PathBuf> {
    let devices = fs::read_to_string("/proc/bus/input/devices")?;
    for device in devices.split("\n\n") {
        if !device.contains("Name=\"mtk-pmic-keys\"") {
            continue;
        }
        for token in device.split_whitespace() {
            let token = token.strip_prefix("Handlers=").unwrap_or(token);
            if token.starts_with("event") && token[5..].bytes().all(|b| b.is_ascii_digit()) {
                return Ok(PathBuf::from(format!("/dev/input/{token}")));
            }
        }
    }
    Err(io::Error::new(
        io::ErrorKind::NotFound,
        "mtk-pmic-keys input device not found",
    ))
}

fn record(message: &str) {
    println!("{message}");
    let _ = io::stdout().flush();
}

fn setting(key: &str) -> Option<String> {
    let bus = fs::read_to_string("/run/b8000-session-bus").ok()?;
    let output = Command::new("/usr/bin/gsettings")
        .args(["get", "org.gnome.settings-daemon.plugins.power", key])
        .env("HOME", "/var/lib/b8000-phosh")
        .env("XDG_CONFIG_HOME", "/var/lib/b8000-phosh/.config")
        .env("DBUS_SESSION_BUS_ADDRESS", bus.trim())
        .output()
        .ok()?;
    output.status.success().then(|| {
        String::from_utf8_lossy(&output.stdout)
            .trim()
            .trim_matches('\'')
            .to_string()
    })
}

fn session_inhibited(flag: u32) -> Option<bool> {
    let bus = fs::read_to_string("/run/b8000-session-bus").ok()?;
    let output = Command::new("/usr/bin/gdbus")
        .args([
            "call",
            "--session",
            "--dest",
            "org.gnome.SessionManager",
            "--object-path",
            "/org/gnome/SessionManager",
            "--method",
            "org.gnome.SessionManager.IsInhibited",
            &flag.to_string(),
        ])
        .env("DBUS_SESSION_BUS_ADDRESS", bus.trim())
        .output()
        .ok()?;
    output.status.success().then(|| {
        String::from_utf8_lossy(&output.stdout).trim() == "(true,)"
    })
}

fn may_auto_suspend() -> bool {
    // GNOME apps use flag 4 for suspend and flag 8 for idle; a video player
    // may use either. A failed query must not interrupt an active app.
    session_inhibited(4) == Some(false) && session_inhibited(8) == Some(false)
}

fn suspend_timeout() -> Option<Duration> {
    let status = fs::read_to_string("/sys/class/power_supply/battery/status").ok()?;
    let suffix = if matches!(status.trim(), "Charging" | "Full") {
        "ac"
    } else {
        "battery"
    };
    let mode = setting(&format!("sleep-inactive-{suffix}-type"))?;
    if mode != "suspend" {
        return None;
    }
    let seconds = setting(&format!("sleep-inactive-{suffix}-timeout"))?
        .parse::<u64>()
        .ok()?;
    (seconds > 0).then(|| Duration::from_secs(seconds))
}

fn run(probe_seconds: Option<u64>) -> io::Result<()> {
    let path = input_path()?;
    let mut input = OpenOptions::new()
        .read(true)
        .custom_flags(O_NONBLOCK)
        .open(&path)?;
    // Keep Phosh and elogind from handling the same Power event a second time.
    if unsafe { ioctl(input.as_raw_fd(), EVIOCGRAB, 1 as c_int) } < 0 {
        return Err(io::Error::last_os_error());
    }
    let mut touch = OpenOptions::new()
        .read(true)
        .custom_flags(O_NONBLOCK)
        .open("/dev/input/event2")?;
    record(&format!("POWERD_READY input={}", path.display()));
    let deadline = probe_seconds.map(|seconds| Instant::now() + Duration::from_secs(seconds));
    let mut pressed = false;
    let mut ignore_until = Instant::now();
    let mut last_activity = Instant::now();
    let mut last_timer_check = Instant::now();
    let mut event = [0_u8; EVENT_LEN];

    // The GNOME power panel stores these settings, but this custom root
    // session has no elogind login session for gsd-power's idle action.
    // Read the same settings and count touch/key activity here instead.

    loop {
        if deadline.is_some_and(|end| Instant::now() >= end) {
            record("POWERD_PROBE_DONE");
            return Ok(());
        }
        if probe_seconds.is_none() {
            loop {
                match touch.read(&mut event) {
                    Ok(EVENT_LEN) => {
                        let kind = u16::from_le_bytes([event[8], event[9]]);
                        if matches!(kind, EV_KEY | EV_REL | EV_ABS) {
                            last_activity = Instant::now();
                        }
                    }
                    Err(error) if error.kind() == io::ErrorKind::WouldBlock => break,
                    Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
                    Ok(0) => break,
                    Ok(_) | Err(_) => break,
                }
            }
            if last_timer_check.elapsed() >= Duration::from_secs(5) {
                last_timer_check = Instant::now();
                if Path::new("/run/b8000-session-bus").exists() {
                    if let Some(timeout) = suspend_timeout() {
                        if last_activity.elapsed() >= timeout && may_auto_suspend() {
                            record("AUTO_SUSPEND_REQUESTED");
                            let status = Command::new("/usr/local/sbin/b8000-suspend").status()?;
                            record(&format!("AUTO_SUSPEND_EXIT status={status}"));
                            last_activity = Instant::now();
                            // The wake key may be queued while this process is blocked
                            // inside b8000-suspend. Do not treat it as a new blank.
                            pressed = false;
                            ignore_until = Instant::now() + Duration::from_secs(3);
                        }
                    }
                }
            }
        }
        match input.read(&mut event) {
            Ok(EVENT_LEN) => {
                let kind = u16::from_le_bytes([event[8], event[9]]);
                let code = u16::from_le_bytes([event[10], event[11]]);
                let value = i32::from_le_bytes([event[12], event[13], event[14], event[15]]);
                if kind != EV_KEY {
                    continue;
                }
                if probe_seconds.is_some() {
                    record(&format!("KEY_EVENT code={code} value={value}"));
                    continue;
                }
                if code != KEY_POWER || Instant::now() < ignore_until {
                    continue;
                }
                if value == 1 {
                    pressed = true;
                    last_activity = Instant::now();
                    record("POWER_PRESSED");
                } else if value == 0 && pressed {
                    pressed = false;
                    record("POWER_RELEASED display toggle requested");
                    let status = Command::new("/usr/local/sbin/b8000-display-control")
                        .arg("toggle")
                        .status()?;
                    record(&format!("DISPLAY_TOGGLE_EXIT status={status}"));
                    ignore_until = Instant::now() + Duration::from_secs(2);
                }
            }
            Ok(0) => return Err(io::Error::new(io::ErrorKind::UnexpectedEof, "input closed")),
            Ok(_) => {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "short input event",
                ));
            }
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                thread::sleep(Duration::from_millis(20));
            }
            Err(error) if error.kind() == io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(error),
        }
    }
}

fn main() -> io::Result<()> {
    let mut args = env::args().skip(1);
    match (args.next().as_deref(), args.next()) {
        (None, None) => run(None),
        (Some("--probe"), Some(seconds)) => {
            let seconds = seconds
                .parse::<u64>()
                .map_err(|error| io::Error::new(io::ErrorKind::InvalidInput, error))?;
            run(Some(seconds))
        }
        _ => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "usage: b8000-powerd [--probe SECONDS]",
        )),
    }
}
