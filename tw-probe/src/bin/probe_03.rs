//! Map D2 axis 0x03 carefully. Tube OFF.
//! Theory checks: no-op at current X; +1 mm if absolute; restore.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_body::encode_5x7;
use kizamubeam_core::topwisdom_wire::{STEP_AXIS_X, XOR_KEY_DEFAULT};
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

fn rel_restore(sess: &mut Session<SerialIo>, target_x: i64) {
    let mut guard = 0;
    while guard < 50 {
        let p = match sess.read_position() {
            Ok(p) => p,
            Err(_) => return,
        };
        let mut d = target_x - p.x;
        if d.abs() <= 250 {
            println!(
                "restored via 0x02 → x={:.3}",
                p.x as f64 / 1000.0
            );
            return;
        }
        d = d.clamp(-15_000, 15_000);
        println!("  emergency rel X {d} …");
        let _ = sess.axis_step(STEP_AXIS_X, d);
        std::thread::sleep(Duration::from_millis(550));
        guard += 1;
    }
}

fn main() {
    let port = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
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
        .with_timeouts(Duration::from_millis(50), Duration::from_millis(1200));
    sess.connect().expect("connect");

    let p0 = sess.read_position().expect("pos");
    println!(
        "probe_03 start x={:.3} y={:.3}",
        p0.x as f64 / 1000.0,
        p0.y as f64 / 1000.0
    );
    println!(
        "  encode_5x7(x)={:02x?}",
        encode_5x7(p0.x)
    );

    // A: value = current X — if absolute, should be ~no move
    println!("A: D2 axis=0x03 value=current_x {} …", p0.x);
    match sess.axis_step(0x03, p0.x) {
        Ok(()) => println!("  ack"),
        Err(e) => println!("  err {e}"),
    }
    std::thread::sleep(Duration::from_millis(700));
    let p1 = sess.read_position().unwrap_or(p0);
    println!(
        "  Δx={} Δy={} → x={:.3}",
        p1.x - p0.x,
        p1.y - p0.y,
        p1.x as f64 / 1000.0
    );
    if (p1.x - p0.x).abs() > 5_000 {
        println!("ABORT: large move on identity — restoring with 0x02");
        rel_restore(&mut sess, p0.x);
        let _ = sess.disconnect();
        std::process::exit(2);
    }

    // B: value = current X + 1000 — if absolute, +1 mm
    let dest = p1.x + 1000;
    println!("B: D2 axis=0x03 value=x+1000 {} …", dest);
    match sess.axis_step(0x03, dest) {
        Ok(()) => println!("  ack"),
        Err(e) => println!("  err {e}"),
    }
    std::thread::sleep(Duration::from_millis(700));
    let p2 = sess.read_position().unwrap_or(p1);
    let dx = p2.x - p1.x;
    let dy = p2.y - p1.y;
    println!(
        "  Δx={} Δy={} → x={:.3}",
        dx,
        dy,
        p2.x as f64 / 1000.0
    );

    if dx.abs() > 5_000 {
        println!("ABORT: large move on +1mm attempt — restoring");
        rel_restore(&mut sess, p0.x);
        let _ = sess.disconnect();
        std::process::exit(3);
    }

    if (dx - 1000).abs() < 200 && dy.abs() < 100 {
        println!("RESULT 0x03 = ABSOLUTE X (µm)");
    } else if dx.abs() < 100 && dy.abs() < 100 {
        println!("RESULT 0x03 = no motion for these values (unknown)");
    } else {
        println!("RESULT 0x03 = other (Δx={dx} Δy={dy})");
    }

    // Restore to start with relative 0x02
    rel_restore(&mut sess, p0.x);
    let end = sess.read_position().unwrap_or(p0);
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    let _ = sess.disconnect();
}
