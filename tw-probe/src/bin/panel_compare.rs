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
                Err(e) if e.kind() == std::io::ErrorKind::TimedOut || e.kind() == std::io::ErrorKind::WouldBlock => {}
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
        .unwrap_or_else(|e| { eprintln!("{e}"); std::process::exit(1); });
    let _ = port.write_data_terminal_ready(true);
    let _ = port.write_request_to_send(true);
    let mut s = Session::new(SerialIo { port }).with_xor_key(XOR_KEY_DEFAULT)
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(900));
    s.connect().expect("c");
    let p = s.read_position().expect("p");
    let a = s.poll_axes().expect("a");
    println!("WIRE D1_12  x={:.3} y={:.3}", p.x as f64/1000.0, p.y as f64/1000.0);
    println!("WIRE poll   x={:.3} y={:.3}", a.a as f64/1000.0, a.b as f64/1000.0);
    // tiny X nudge then re-read
    let _ = s.step_x_um(500);
    std::thread::sleep(Duration::from_millis(600));
    let p2 = s.read_position().expect("p2");
    println!("after +0.5mm X wire x={:.3} y={:.3}", p2.x as f64/1000.0, p2.y as f64/1000.0);
    let _ = s.step_x_um(-500);
    std::thread::sleep(Duration::from_millis(600));
    let p3 = s.read_position().expect("p3");
    println!("restored wire x={:.3} y={:.3}", p3.x as f64/1000.0, p3.y as f64/1000.0);
    s.disconnect().ok();
}
