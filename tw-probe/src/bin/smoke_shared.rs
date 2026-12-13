//! Live shared-button smoke (tube OFF): connect, jog, D1 stop/pause/resume,
//! optional 0x2C work-origin, dry Job (.out + Start tail, S=0 geometry).
//!
//! No powered Start/cut: shop machine has no chiller — fire/laser-on assumed OK,
//! untested. This binary only proves laser-off motion + S=0 transfer parity with KB.
//!
//! Usage: smoke_shared.exe COM3
//! Env: SKIP_0X2C=1 to skip work-origin; SKIP_JOB=1 to skip file transfer.

use kizamubeam_core::topwisdom::XOR_KEY;
use kizamubeam_core::topwisdom_body::build_centred_job_out;
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{
    encode_job_pause, encode_job_resume, encode_job_stop, xor_frame, XOR_KEY_DEFAULT,
};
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

fn env_skip(name: &str) -> bool {
    matches!(
        std::env::var(name).as_deref(),
        Ok("1") | Ok("true") | Ok("TRUE") | Ok("yes")
    )
}

fn mm(p: &kizamubeam_core::topwisdom_wire::PositionUm) -> (f64, f64) {
    (p.x as f64 / 1000.0, p.y as f64 / 1000.0)
}

fn read_pos(
    sess: &mut Session<SerialIo>,
    label: &str,
) -> Option<kizamubeam_core::topwisdom_wire::PositionUm> {
    for attempt in 1..=5 {
        std::thread::sleep(Duration::from_millis(80 * attempt as u64));
        match sess.read_position() {
            Ok(p) => return Some(p),
            Err(e) => eprintln!("  pos retry {attempt}/5 ({label}): {e}"),
        }
    }
    None
}

fn dry_out_s0() -> Result<Vec<u8>, String> {
    // Parity with KizamuBeam Start/Job (`topwisdom_machine::run_job` →
    // `build_centred_job_out_ex` / `build_centred_job_out`): same rectangle
    // scaffold reskin, extents-only geometry, zero power/feed. Filename stem
    // `SMOKE` matches the panel-proven dry job; size here is fixed 10×10 mm
    // (KB uses job bounds). Do not inject 0x80–0x83 path moves — Range proof
    // was extents-only.
    let bytes = build_centred_job_out("SMOKE", 10.0, 10.0)?;
    debug_assert_eq!(XOR_KEY, XOR_KEY_DEFAULT);
    Ok(bytes)
}

fn main() {
    let port_name = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    let skip_2c = env_skip("SKIP_0X2C");
    let skip_job = env_skip("SKIP_JOB");
    println!("=== smoke_shared port={port_name} skip_0x2c={skip_2c} skip_job={skip_job} ===");
    println!("ASSUME: tube OFF, AutoLaser closed, gantry clear of hard home corner");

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

    // --- Connect ---
    let info = match sess.connect() {
        Ok(i) => i,
        Err(e) => {
            eprintln!("FAIL connect: {e}");
            std::process::exit(2);
        }
    };
    let ver = info.version_fields.join(" ");
    println!(
        "OK connect bed≈{:.0}×{:.0} mm · {ver}",
        info.param_0x26 as f64 / 1000.0,
        info.param_0x36 as f64 / 1000.0
    );

    let Some(p0) = read_pos(&mut sess, "start") else {
        eprintln!("FAIL initial position");
        std::process::exit(3);
    };
    let (x0, y0) = mm(&p0);
    println!("pos start X={x0:.3} Y={y0:.3} mm");

    // Park off corner if needed (small, safe)
    if p0.x.abs() < 30_000 && p0.y.abs() < 30_000 {
        println!("note: near origin — jogging +50mm X before tests");
        if let Err(e) = sess.step_x_um(50_000) {
            eprintln!("WARN park X: {e}");
        }
        let _ = read_pos(&mut sess, "park");
    }

    // --- Jog X/Y ---
    if let Some(before) = read_pos(&mut sess, "pre-jog-x") {
        match sess.step_x_um(1000) {
            Ok(()) => {
                if let Some(after) = read_pos(&mut sess, "post-jog-x") {
                    println!(
                        "OK jog X+1mm dx={} um dy={} um",
                        after.x - before.x,
                        after.y - before.y
                    );
                    let undo = after.x - before.x;
                    if undo != 0 {
                        let _ = sess.step_x_um(-undo);
                        let _ = read_pos(&mut sess, "undo-x");
                    }
                } else {
                    println!("FAIL jog X: no position after step (step TX may still be OK)");
                }
            }
            Err(e) => println!("FAIL jog X: {e}"),
        }
    }
    if let Some(before) = read_pos(&mut sess, "pre-jog-y") {
        match sess.step_y_um(1000) {
            Ok(()) => {
                if let Some(after) = read_pos(&mut sess, "post-jog-y") {
                    println!(
                        "OK jog Y+1mm dx={} um dy={} um",
                        after.x - before.x,
                        after.y - before.y
                    );
                    let undo = after.y - before.y;
                    if undo != 0 {
                        let _ = sess.step_y_um(-undo);
                        let _ = read_pos(&mut sess, "undo-y");
                    }
                } else {
                    println!("FAIL jog Y: no position after step");
                }
            }
            Err(e) => println!("FAIL jog Y: {e}"),
        }
    }

    // --- Frame-like: relative square corners via D2 (laser-off path) ---
    println!("--- frame-like 20x20 mm square (D2, laser off) ---");
    let origin = read_pos(&mut sess, "frame-start").unwrap_or(p0);
    let hops = [(10_000i64, 0), (0, 10_000), (-10_000, 0), (0, -10_000)];
    let mut frame_ok = true;
    for (i, &(dx, dy)) in hops.iter().enumerate() {
        if let Err(e) = (|| -> Result<(), String> {
            if dx != 0 {
                sess.step_x_um(dx)?;
                std::thread::sleep(Duration::from_millis(450));
            }
            if dy != 0 {
                sess.step_y_um(dy)?;
                std::thread::sleep(Duration::from_millis(450));
            }
            Ok(())
        })() {
            println!("FAIL frame hop {i}: {e}");
            frame_ok = false;
            break;
        }
    }
    let after = read_pos(&mut sess, "frame-end").unwrap_or(origin);
    println!(
        "{} frame-like end dx={} dy={} um (from frame start)",
        if frame_ok { "OK" } else { "FAIL" },
        after.x - origin.x,
        after.y - origin.y
    );
    // Return near start of frame
    let _ = sess.step_x_um(origin.x - after.x);
    std::thread::sleep(Duration::from_millis(400));
    let mid = read_pos(&mut sess, "frame-ret-x").unwrap_or(after);
    let _ = sess.step_y_um(origin.y - mid.y);
    let _ = read_pos(&mut sess, "frame-ret-y");

    // --- Stop / Pause / Resume (D1 01/02/03) ---
    println!("--- stop/pause/resume wire ---");
    let hx = |b: &[u8]| {
        b.iter()
            .map(|x| format!("{x:02x}"))
            .collect::<Vec<_>>()
            .join("")
    };
    println!(
        "  expect logical stop={} pause={} resume={}",
        hx(&encode_job_stop()),
        hx(&encode_job_pause()),
        hx(&encode_job_resume())
    );
    println!(
        "  expect XOR TX stop={} pause={} resume={}",
        hx(&xor_frame(&encode_job_stop(), XOR_KEY_DEFAULT)),
        hx(&xor_frame(&encode_job_pause(), XOR_KEY_DEFAULT)),
        hx(&xor_frame(&encode_job_resume(), XOR_KEY_DEFAULT))
    );
    match sess.job_pause() {
        Ok(()) => println!("OK pause D1 02 sent"),
        Err(e) => println!("FAIL pause: {e}"),
    }
    std::thread::sleep(Duration::from_millis(200));
    match sess.job_resume() {
        Ok(()) => println!("OK resume D1 03 sent"),
        Err(e) => println!("FAIL resume: {e}"),
    }
    std::thread::sleep(Duration::from_millis(200));
    match sess.job_stop() {
        Ok(()) => println!("OK stop D1 01 sent"),
        Err(e) => println!("FAIL stop: {e}"),
    }
    if let Some(p_after_spr) = read_pos(&mut sess, "after-spr") {
        println!(
            "pos after S/P/R X={:.3} Y={:.3}",
            p_after_spr.x as f64 / 1000.0,
            p_after_spr.y as f64 / 1000.0
        );
    }

    // --- optional 0x2C work-origin (may move gantry toward 0,0) ---
    if skip_2c {
        println!("SKIP 0x2C (SKIP_0X2C=1)");
    } else {
        println!("--- 0x2C abs work-origin 85+(0,0) tube-off ---");
        let before = read_pos(&mut sess, "pre-2c").unwrap_or(p0);
        println!(
            "  before X={:.3} Y={:.3} — may travel toward work origin",
            before.x as f64 / 1000.0,
            before.y as f64 / 1000.0
        );
        match sess.cmd_0x2c(0, 100, true, 0, 0) {
            Ok(rx) => println!("OK 0x2C sent (rx {} bytes)", rx.len()),
            Err(e) => println!("FAIL 0x2C: {e}"),
        }
        std::thread::sleep(Duration::from_millis(2500));
        if let Some(after) = read_pos(&mut sess, "post-2c") {
            println!(
                "  after  X={:.3} Y={:.3} dx={} dy={} um",
                after.x as f64 / 1000.0,
                after.y as f64 / 1000.0,
                after.x - before.x,
                after.y - before.y
            );
        }
        let _ = sess.job_stop();
        std::thread::sleep(Duration::from_millis(300));
    }

    // --- Job transfer dry (S=0 geometry + Start tail) ---
    if skip_job {
        println!("SKIP job (SKIP_JOB=1)");
    } else {
        println!("--- job transfer dry (.out + E1 04 D1 00), no cut power ---");
        match dry_out_s0() {
            Ok(out) => {
                println!("  .out {} bytes (XOR container)", out.len());
                match sess.send_out_file_ex(&out, true, None) {
                    Ok(()) => println!("OK job send + Start tail"),
                    Err(e) => println!("FAIL job send: {e}"),
                }
                std::thread::sleep(Duration::from_millis(500));
                if let Some(p) = read_pos(&mut sess, "post-job") {
                    println!(
                        "  pos after job X={:.3} Y={:.3}",
                        p.x as f64 / 1000.0,
                        p.y as f64 / 1000.0
                    );
                }
                println!("  CHECK panel: new file / job listed? motion without laser?");
            }
            Err(e) => println!("FAIL build .out: {e}"),
        }
    }

    let end = read_pos(&mut sess, "end").unwrap_or(p0);
    sess.disconnect().ok();
    println!(
        "=== DONE end X={:.3} Y={:.3} ===",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
}
