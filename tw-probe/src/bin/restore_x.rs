//! Safe X restore using only D2 relative axis 0x02 (STEP_AXIS_X). Tube OFF.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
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

fn main() {
    let port = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    let target: i64 = std::env::args()
        .nth(2)
        .and_then(|s| s.parse().ok())
        .unwrap_or(209_438);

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

    let mut pos = sess.read_position().expect("pos");
    println!(
        "start x={:.3} y={:.3} → target_x={:.3}",
        pos.x as f64 / 1000.0,
        pos.y as f64 / 1000.0,
        target as f64 / 1000.0
    );

    let mut n = 0;
    while (target - pos.x).abs() > 200 && n < 40 {
        let mut d = target - pos.x;
        d = d.clamp(-20_000, 20_000);
        println!("rel X {d} µm via axis 0x02 …");
        sess.axis_step(STEP_AXIS_X, d).expect("step");
        std::thread::sleep(Duration::from_millis(600));
        pos = sess.read_position().expect("pos");
        println!("  now x={:.3} y={:.3}", pos.x as f64 / 1000.0, pos.y as f64 / 1000.0);
        n += 1;
    }
    println!("done x={:.3} y={:.3}", pos.x as f64 / 1000.0, pos.y as f64 / 1000.0);
    let _ = sess.disconnect();
}
