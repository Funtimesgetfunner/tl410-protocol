//! Poll D1 12 position for a few seconds (tube-off observe / job watch).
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
    let port_name = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    let secs: u64 = std::env::args()
        .nth(2)
        .and_then(|s| s.parse().ok())
        .unwrap_or(20);
    let mut port = serialport::new(&port_name, 19200)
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
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(600));
    // Light connect: keepalive only may fail if panel owns link — try full connect.
    match sess.connect() {
        Ok(i) => println!(
            "connected {}",
            i.version_fields.first().cloned().unwrap_or_default()
        ),
        Err(e) => {
            eprintln!("connect: {e} — trying position anyway");
        }
    }
    let t0 = Instant::now();
    let mut last = None;
    while t0.elapsed() < Duration::from_secs(secs) {
        match sess.read_position() {
            Ok(p) => {
                let x = p.x as f64 / 1000.0;
                let y = p.y as f64 / 1000.0;
                let moved = last.map(|(lx, ly): (f64, f64)| {
                    ((x - lx).abs() > 0.05) || ((y - ly).abs() > 0.05)
                });
                println!(
                    "t={:.1}s X={x:.3} Y={y:.3}{}",
                    t0.elapsed().as_secs_f64(),
                    match moved {
                        Some(true) => " MOVING",
                        Some(false) => "",
                        None => " (first)",
                    }
                );
                last = Some((x, y));
            }
            Err(e) => println!("t={:.1}s ERR {e}", t0.elapsed().as_secs_f64()),
        }
        std::thread::sleep(Duration::from_millis(500));
    }
    let _ = sess.disconnect();
    println!("DONE watch");
}
