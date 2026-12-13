//! Confirm D5 field3 = Y (abs vs rel) after probe_d5 HIT. Tube OFF. Then park off origin.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{Cmd9D5, PositionUm, STEP_AXIS_X, XOR_KEY_DEFAULT};
use std::io::{Read, Write};
use std::time::{Duration, Instant};

const SPEEDS: [i32; 4] = [2000, 3000, 2000, 3000];
const PARK_X: i64 = 209_438;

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

fn sleep_ms(ms: u64) {
    std::thread::sleep(Duration::from_millis(ms));
}

fn d5(x: i64, f3: i32) -> Cmd9D5 {
    Cmd9D5 {
        mode: 0,
        fields: [0, x as i32, 0, f3, 200_000],
        speeds: SPEEDS,
    }
}

fn send_d5<T: TopWisdomTransport>(
    sess: &mut Session<T>,
    label: &str,
    x: i64,
    f3: i32,
) -> PositionUm {
    let p0 = sess.read_position().expect("pos");
    println!("D5 {label} f3={f3} hold_x={}", p0.x);
    match sess.cmd9_d5(&d5(x, f3)) {
        Ok(rx) => println!("  rx {}", rx.len()),
        Err(e) => println!("  err {e}"),
    }
    sleep_ms(500);
    let p1 = sess.read_position().unwrap_or(p0);
    println!(
        "  Δx={} Δy={} → x={:.3} y={:.3}",
        p1.x - p0.x,
        p1.y - p0.y,
        p1.x as f64 / 1000.0,
        p1.y as f64 / 1000.0
    );
    p1
}

fn restore_x<T: TopWisdomTransport>(sess: &mut Session<T>, target: i64) -> PositionUm {
    let mut pos = sess.read_position().expect("pos");
    let mut n = 0;
    while (target - pos.x).abs() > 400 && n < 20 {
        let d = (target - pos.x).clamp(-15_000, 15_000);
        println!("D2 0x02 restore X {d} µm");
        if let Err(e) = sess.axis_step(STEP_AXIS_X, d) {
            println!("  err {e}");
            break;
        }
        sleep_ms(500);
        pos = sess.read_position().unwrap_or(pos);
        println!("  now x={:.3} y={:.3}", pos.x as f64 / 1000.0, pos.y as f64 / 1000.0);
        n += 1;
    }
    pos
}

fn main() {
    let port = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    println!("probe_d5_confirm on {port}");

    let mut port = serialport::new(&port, 19200)
        .timeout(Duration::from_millis(20))
        .open()
        .unwrap_or_else(|e| {
            eprintln!("OPEN_FAIL: {e}");
            std::process::exit(1);
        });
    let _ = port.write_data_terminal_ready(true);
    let _ = port.write_request_to_send(true);

    let mut sess = Session::new(SerialIo { port })
        .with_xor_key(XOR_KEY_DEFAULT)
        .with_timeouts(Duration::from_millis(50), Duration::from_millis(900));
    sess.connect().expect("connect");
    let start = sess.read_position().expect("pos");
    println!(
        "start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );

    // Step A: field3=2000. From ~0 mm this is +2 mm whether abs or rel.
    let a = send_d5(&mut sess, "A f3=2000", start.x, 2000);

    // Step B: field3=300. Abs → ~0.300 mm; rel → A.y+300.
    let b = send_d5(&mut sess, "B f3=300", a.x, 300);
    let kind = if (b.y - 300).abs() < 80 && (b.y - a.y).abs() > 200 {
        "ABS"
    } else if (b.y - (a.y + 300)).abs() < 80 {
        "REL"
    } else if (b.y - a.y).abs() < 80 {
        "NO_MOVE"
    } else {
        "OTHER"
    };
    println!("INTERPRET field3={kind} (A.y={} B.y={})", a.y, b.y);

    // Park Y ~2 mm off the bumper via the confirmed encoding.
    let park_y: i32 = 2000;
    let after_y = match kind {
        "ABS" => send_d5(&mut sess, "park Y abs 2000", b.x, park_y),
        "REL" => {
            let delta = park_y as i64 - b.y;
            send_d5(&mut sess, "park Y rel", b.x, delta as i32)
        }
        _ => {
            // try both a modest +2000 and hope
            send_d5(&mut sess, "park try f3=2000", b.x, park_y)
        }
    };

    // Compact 0x2B: a few axes != 0x02/0x03, +300 µm, undo.
    println!("--- cmd 0x2B compact ---");
    let mut hit_2b: Option<u8> = None;
    for axis in [0x01u8, 0x04, 0x05, 0x12, 0x22, 0x31] {
        let p0 = sess.read_position().unwrap_or(after_y);
        match sess.cmd_0x2b(0, 100, 0x00, axis, 300) {
            Ok(_) => {}
            Err(e) => {
                println!("0x2B axis=0x{axis:02X} err {e}");
                continue;
            }
        }
        sleep_ms(400);
        let p1 = sess.read_position().unwrap_or(p0);
        let dx = p1.x - p0.x;
        let dy = p1.y - p0.y;
        println!("0x2B axis=0x{axis:02X} Δx={dx} Δy={dy}");
        if dy.abs() >= 80 && dx.abs() < 80 {
            println!("HIT Y via 0x2B axis=0x{axis:02X}");
            hit_2b = Some(axis);
            let _ = sess.cmd_0x2b(0, 100, 0x00, axis, -300);
            sleep_ms(400);
            break;
        }
        if dx.abs() >= 80 {
            let _ = sess.axis_step(STEP_AXIS_X, -dx);
            sleep_ms(400);
        }
        if dy.abs() >= 80 {
            let _ = sess.cmd_0x2b(0, 100, 0x00, axis, -300);
            sleep_ms(400);
        }
    }

    let pos = restore_x(&mut sess, PARK_X);
    let end = sess.read_position().unwrap_or(pos);
    let _ = sess.disconnect();
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    println!(
        "RESULT field3={kind} 0x2b={}",
        hit_2b
            .map(|a| format!("0x{a:02X}"))
            .unwrap_or_else(|| "none".into())
    );
}
