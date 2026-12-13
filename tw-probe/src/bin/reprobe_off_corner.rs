use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::XOR_KEY_DEFAULT;
use std::io::{Read, Write};
use std::time::{Duration, Instant};

struct SerialIo { port: Box<dyn serialport::SerialPort> }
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
            if Instant::now() >= deadline { return Ok(0); }
            std::thread::sleep(Duration::from_millis(5));
        }
    }
}

fn main() {
    let port = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    let mut port = serialport::new(&port, 19200).timeout(Duration::from_millis(20)).open()
        .unwrap_or_else(|e| { eprintln!("OPEN_FAIL: {e}"); std::process::exit(1); });
    let _ = port.write_data_terminal_ready(true);
    let _ = port.write_request_to_send(true);
    let mut sess = Session::new(SerialIo { port })
        .with_xor_key(XOR_KEY_DEFAULT)
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(900));
    sess.connect().expect("connect");
    let start = sess.read_position().expect("pos");
    println!("corner start x={:.3} y={:.3}", start.x as f64/1000.0, start.y as f64/1000.0);

    // Away from top-right home (wire ~0,0): try +X then -X in 20mm clamped chunks toward ~100mm.
    let target_x: i64 = 100_000;
    let mut cur = start.x;
    let mut guard = 0;
    while (cur - target_x).abs() > 500 && guard < 12 {
        let mut step = target_x - cur;
        if step > 20_000 { step = 20_000; }
        if step < -20_000 { step = -20_000; }
        match sess.step_x_um(step) {
            Ok(()) => {
                std::thread::sleep(Duration::from_millis(800));
                let p = sess.read_position().unwrap_or(start);
                println!("after X step {step}: x={:.3} y={:.3}", p.x as f64/1000.0, p.y as f64/1000.0);
                if (p.x - cur).abs() < 50 {
                    println!("X not moving with sign {}; trying opposite", step.signum());
                    let _ = sess.step_x_um(-step);
                    std::thread::sleep(Duration::from_millis(800));
                    let p2 = sess.read_position().unwrap_or(p);
                    println!("opp: x={:.3} y={:.3}", p2.x as f64/1000.0, p2.y as f64/1000.0);
                    cur = p2.x;
                    // flip target if we were pushing into limit
                    break;
                }
                cur = p.x;
            }
            Err(e) => { println!("step err {e}"); break; }
        }
        guard += 1;
    }

    let mid = sess.read_position().expect("pos");
    println!("mid x={:.3} y={:.3} — Y probe ±300 on candidates", mid.x as f64/1000.0, mid.y as f64/1000.0);

    // Focused Y candidates near X=2 and poll-id nibble, both signs, from mid-bed.
    let mut hits = Vec::new();
    for param0 in [0u8, 1u8] {
        for &axis in &[0x01u8, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x10, 0x11, 0x12, 0x13, 0x20, 0x21, 0x22, 0x23, 0x30, 0x31, 0x32, 0x33, 0x34] {
            for &step in &[300i64, -300i64] {
                let p0 = match sess.read_position() { Ok(p) => p, Err(_) => continue };
                if sess.axis_step_ex(param0, axis, step).is_err() { continue; }
                std::thread::sleep(Duration::from_millis(450));
                let p1 = sess.read_position().unwrap_or(p0);
                let dx = p1.x - p0.x;
                let dy = p1.y - p0.y;
                if dy.abs() >= 80 {
                    println!("HIT param0={param0} axis=0x{axis:02X} step={step} Δy={dy} Δx={dx}");
                    hits.push((param0, axis, step, dy));
                    let _ = sess.axis_step_ex(param0, axis, -dy);
                    std::thread::sleep(Duration::from_millis(450));
                } else if dx.abs() >= 80 {
                    println!("X param0={param0} axis=0x{axis:02X} step={step} Δx={dx}");
                    let _ = sess.step_x_um(-dx);
                    std::thread::sleep(Duration::from_millis(350));
                }
            }
        }
    }

    // D5 Y from mid: field sweeps both signs into bed
    let speeds = [2000, 3000, 2000, 3000];
    let p0 = sess.read_position().expect("pos");
    for (name, fields) in [
        ("d5_f0=y+5mm", [p0.y as i32 + 5000, p0.x as i32, 0, 0, 0]),
        ("d5_f0=y-5mm", [ (p0.y as i32 - 5000).max(0), p0.x as i32, 0, 0, 0]),
        ("d5_f1=y+5mm", [p0.x as i32, p0.y as i32 + 5000, 0, 0, 0]),
        ("d5_f3=y+5mm", [p0.x as i32, 1, 0, p0.y as i32 + 5000, 0]),
    ] {
        let p_before = sess.read_position().unwrap_or(p0);
        let _ = sess.cmd9_d5(&kizamubeam_core::topwisdom_wire::Cmd9D5 { mode: 0, fields, speeds });
        std::thread::sleep(Duration::from_millis(900));
        let p_after = sess.read_position().unwrap_or(p_before);
        let dx = p_after.x - p_before.x;
        let dy = p_after.y - p_before.y;
        println!("{name}: Δx={dx} Δy={dy}");
        if dy.abs() >= 80 { hits.push((0, 0xD5, 0, dy)); }
        if dx.abs() >= 80 { let _ = sess.step_x_um(-dx); std::thread::sleep(Duration::from_millis(500)); }
    }

    let end = sess.read_position().unwrap_or(mid);
    sess.disconnect().ok();
    println!("end x={:.3} y={:.3}", end.x as f64/1000.0, end.y as f64/1000.0);
    if hits.is_empty() {
        println!("RESULT Y=UNKNOWN (retried off-corner)");
        std::process::exit(4);
    }
    println!("RESULT Y_HITS={hits:?}");
}
