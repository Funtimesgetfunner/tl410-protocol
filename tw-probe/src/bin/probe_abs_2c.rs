//! Live probe: non-zero absolute OnlineOperate `0x2C` / `0x85` from current MPos.
//! Tube OFF. Small Δ from current (default +2 mm X, +2 mm Y), then restore.
//!
//! Usage: probe_abs_2c.exe [COM3] [dx_mm] [dy_mm]
//! Example: probe_abs_2c.exe COM3 2 2

use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{vendor_mm_to_um, XOR_KEY_DEFAULT};
use std::io::{Read, Write};
use std::time::{Duration, Instant};

struct SerialIo {
    port: Box<dyn serialport::SerialPort>,
}
impl TopWisdomTransport for SerialIo {
    fn write_all(&mut self, data: &[u8]) -> Result<(), String> {
        self.port.write_all(data).map_err(|e| e.to_string())?;
        self.port.flush().map_err(|e| e.to_string())
    }
    fn read_timeout(&mut self, buf: &mut [u8], timeout: Duration) -> Result<usize, String> {
        let deadline = Instant::now() + timeout;
        loop {
            match self.port.read(buf) {
                Ok(0) => {}
                Ok(n) => return Ok(n),
                Err(e) if e.kind() == std::io::ErrorKind::TimedOut => {}
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => {}
                Err(e) => return Err(e.to_string()),
            }
            if Instant::now() >= deadline {
                return Ok(0);
            }
            std::thread::sleep(Duration::from_millis(5));
        }
    }
}

fn mm(p: &kizamubeam_core::topwisdom_wire::PositionUm) -> (f64, f64) {
    (p.x as f64 / 1000.0, p.y as f64 / 1000.0)
}

fn read_pos(
    sess: &mut Session<SerialIo>,
    label: &str,
) -> Option<kizamubeam_core::topwisdom_wire::PositionUm> {
    for attempt in 1..=6 {
        std::thread::sleep(Duration::from_millis(100 * attempt as u64));
        match sess.read_position_retries(3) {
            Ok(p) => {
                let (x, y) = mm(&p);
                println!("  [{label}] X={x:.3} Y={y:.3} mm ({}, {} µm)", p.x, p.y);
                return Some(p);
            }
            Err(e) => eprintln!("  pos retry {attempt}/6 ({label}): {e}"),
        }
    }
    None
}

fn main() {
    let port_name = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    let dx_mm: f64 = std::env::args()
        .nth(2)
        .and_then(|s| s.parse().ok())
        .unwrap_or(2.0);
    let dy_mm: f64 = std::env::args()
        .nth(3)
        .and_then(|s| s.parse().ok())
        .unwrap_or(2.0);
    println!("=== probe_abs_2c port={port_name} dx={dx_mm} dy={dy_mm} mm ===");
    println!("ASSUME: tube OFF, AutoLaser closed, clear for small gantry move");

    let mut port = serialport::new(&port_name, 19200)
        .timeout(Duration::from_millis(20))
        .open()
        .unwrap_or_else(|e| {
            eprintln!("FAIL open: {e}");
            std::process::exit(1);
        });
    let _ = port.write_data_terminal_ready(true);
    let _ = port.write_request_to_send(true);

    let mut sess = Session::new(SerialIo { port })
        .with_xor_key(XOR_KEY_DEFAULT)
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(900));

    let info = sess.connect().unwrap_or_else(|e| {
        eprintln!("FAIL connect: {e}");
        std::process::exit(1);
    });
    println!(
        "OK connect bed≈{:.0}×{:.0} mm",
        info.param_0x26 as f64 / 1000.0,
        info.param_0x36 as f64 / 1000.0
    );

    let Some(p0) = read_pos(&mut sess, "before") else {
        eprintln!("FAIL no position before");
        let _ = sess.disconnect();
        std::process::exit(1);
    };
    let (x0, y0) = mm(&p0);
    let tx = x0 + dx_mm;
    let ty = y0 + dy_mm;
    let tx_um = vendor_mm_to_um(tx);
    let ty_um = vendor_mm_to_um(ty);
    println!("--- 0x2C/85 abs goto → X={tx:.3} Y={ty:.3} mm ({tx_um}, {ty_um} µm) ---");

    match sess.cmd_0x2c(0, 100, true, tx_um, ty_um) {
        Ok(rx) => println!("OK cmd_0x2c sent (rx {} bytes)", rx.len()),
        Err(e) => {
            eprintln!("FAIL cmd_0x2c: {e}");
            let _ = sess.disconnect();
            std::process::exit(1);
        }
    }
    std::thread::sleep(Duration::from_millis(600));
    let Some(p1) = read_pos(&mut sess, "after abs") else {
        eprintln!("FAIL no position after abs");
        let _ = sess.disconnect();
        std::process::exit(1);
    };
    let (x1, y1) = mm(&p1);
    let err_x = (x1 - tx).abs();
    let err_y = (y1 - ty).abs();
    let moved_x = (x1 - x0).abs();
    let moved_y = (y1 - y0).abs();
    let hit = err_x < 0.5 && err_y < 0.5 && (moved_x > 0.5 || moved_y > 0.5);
    println!(
        "RESULT abs: ΔX={:.3} ΔY={:.3} mm · err_to_target X={:.3} Y={:.3} → {}",
        x1 - x0,
        y1 - y0,
        err_x,
        err_y,
        if hit { "HIT" } else { "MISS" }
    );

    println!("--- restore 0x2C/85 → start X={x0:.3} Y={y0:.3} ---");
    match sess.cmd_0x2c(0, 100, true, p0.x, p0.y) {
        Ok(_) => {
            std::thread::sleep(Duration::from_millis(600));
            let _ = read_pos(&mut sess, "restored");
        }
        Err(e) => eprintln!("WARN restore failed: {e}"),
    }

    let _ = sess.disconnect();
    println!(
        "=== done {} ===",
        if hit {
            "PASS non-zero 0x2C abs"
        } else {
            "FAIL non-zero 0x2C abs"
        }
    );
    if !hit {
        std::process::exit(2);
    }
}
