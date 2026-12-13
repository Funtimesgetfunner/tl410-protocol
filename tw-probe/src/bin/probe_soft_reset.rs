//! TX smoke: OnlineOperate 0x4D soft reset (D6+zeros). Tube OFF.
//! Does not claim alarm-clear — only that connect + soft_reset TX succeed.
//! Usage: probe_soft_reset.exe [COM3]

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
    println!("=== probe_soft_reset port={port_name} (tube OFF) ===");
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
    sess.connect().unwrap_or_else(|e| {
        eprintln!("FAIL connect: {e}");
        std::process::exit(1);
    });
    let before = sess.read_position_retries(3).ok();
    match sess.soft_reset() {
        Ok(()) => println!("OK soft_reset TX (0x4D/D6)"),
        Err(e) => {
            eprintln!("FAIL soft_reset: {e}");
            let _ = sess.disconnect();
            std::process::exit(1);
        }
    }
    std::thread::sleep(Duration::from_millis(400));
    let after = sess.read_position_retries(3).ok();
    if let (Some(a), Some(b)) = (before, after) {
        println!(
            "pos before {:.3},{:.3} → after {:.3},{:.3} mm",
            a.x as f64 / 1000.0,
            a.y as f64 / 1000.0,
            b.x as f64 / 1000.0,
            b.y as f64 / 1000.0
        );
    }
    let _ = sess.disconnect();
    println!("=== done PASS soft_reset TX ===");
}
