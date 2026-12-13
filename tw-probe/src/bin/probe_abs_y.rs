//! Test D2 axis 0x04 as absolute Y (0x03 looked like absolute X). Tube OFF.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::XOR_KEY_DEFAULT;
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

fn main() {
    let port = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    println!("probe_abs_y on {port}");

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
    sess.connect().unwrap_or_else(|e| {
        eprintln!("CONNECT_FAIL: {e}");
        std::process::exit(2);
    });

    let p0 = sess.read_position().unwrap_or_else(|e| {
        eprintln!("POS_FAIL: {e}");
        std::process::exit(3);
    });
    println!("start x={:.3} y={:.3}", p0.x as f64 / 1000.0, p0.y as f64 / 1000.0);

    // Absolute Y to y+500 µm via suspected axis 0x04
    let target = p0.y + 500;
    println!("D2 axis=0x04 absolute target y={target} µm …");
    match sess.axis_step(0x04, target) {
        Ok(()) => println!("  ack ok"),
        Err(e) => println!("  err {e}"),
    }
    std::thread::sleep(Duration::from_millis(700));
    let p1 = sess.read_position().unwrap_or(p0);
    println!(
        "  after Δx={} Δy={} → x={:.3} y={:.3}",
        p1.x - p0.x,
        p1.y - p0.y,
        p1.x as f64 / 1000.0,
        p1.y as f64 / 1000.0
    );

    if (p1.y - p0.y).abs() >= 100 {
        println!("RESULT ABS_Y_AXIS=0x04");
        println!("restore absolute y={} …", p0.y);
        let _ = sess.axis_step(0x04, p0.y);
        std::thread::sleep(Duration::from_millis(700));
    } else {
        // Also try axis 0x31 (Y param lo byte) as absolute
        println!("D2 axis=0x31 absolute y={} …", target);
        match sess.axis_step(0x31, target) {
            Ok(()) => {
                std::thread::sleep(Duration::from_millis(700));
                let p2 = sess.read_position().unwrap_or(p1);
                println!("  Δx={} Δy={}", p2.x - p1.x, p2.y - p1.y);
                if (p2.y - p1.y).abs() >= 100 {
                    println!("RESULT ABS_Y_AXIS=0x31");
                    let _ = sess.axis_step(0x31, p0.y);
                    std::thread::sleep(Duration::from_millis(700));
                }
            }
            Err(e) => println!("  err {e}"),
        }
        // Relative-style: axis 0x04 with small delta only (if absolute failed)
        println!("D2 axis=0x04 relative +500 …");
        let p3 = sess.read_position().unwrap_or(p1);
        match sess.axis_step(0x04, 500) {
            Ok(()) => {
                std::thread::sleep(Duration::from_millis(700));
                let p4 = sess.read_position().unwrap_or(p3);
                println!("  Δx={} Δy={}", p4.x - p3.x, p4.y - p3.y);
                if (p4.y - p3.y).abs() >= 100 {
                    println!("RESULT REL_Y_AXIS=0x04");
                    let _ = sess.axis_step(0x04, -500);
                } else if (p4.x - p3.x).abs() >= 100 {
                    let _ = sess.axis_step(0x04, -500);
                }
            }
            Err(e) => println!("  err {e}"),
        }
    }

    // Confirm 0x03 absolute X theory: absolute to current x+500
    let p = sess.read_position().unwrap_or(p0);
    let xt = p.x + 500;
    println!("confirm D2 axis=0x03 absolute x → {xt} …");
    match sess.axis_step(0x03, xt) {
        Ok(()) => {
            std::thread::sleep(Duration::from_millis(700));
            let q = sess.read_position().unwrap_or(p);
            println!("  Δx={} Δy={} (expect ~+500,0)", q.x - p.x, q.y - p.y);
            if (q.x - p.x).abs() >= 100 {
                println!("RESULT ABS_X_AXIS=0x03");
                let _ = sess.axis_step(0x03, p.x); // restore
                std::thread::sleep(Duration::from_millis(700));
            }
        }
        Err(e) => println!("  err {e}"),
    }

    let end = sess.read_position().unwrap_or(p0);
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    let _ = sess.disconnect();
}
