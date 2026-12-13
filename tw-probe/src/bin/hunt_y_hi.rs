//! D2 Y hunt axis 0x41..=0x7E (low range already empty). Skip 0x03. ±300 µm. Tube OFF.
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
    let step: i64 = 300;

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
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(700));
    sess.connect().expect("connect");
    let start = sess.read_position().expect("pos");
    println!(
        "hunt_y_hi start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );

    let mut found = None;
    'outer: for param0 in [0u8, 1u8] {
        for axis in 0x41u8..=0x7Eu8 {
            let p0 = match sess.read_position() {
                Ok(p) => p,
                Err(_) => continue,
            };
            match sess.axis_step_ex(param0, axis, step) {
                Ok(()) => {
                    std::thread::sleep(Duration::from_millis(400));
                    let p1 = sess.read_position().unwrap_or(p0);
                    let dx = p1.x - p0.x;
                    let dy = p1.y - p0.y;
                    if dy.abs() >= 80 && dx.abs() < 80 {
                        println!("HIT param0={param0} axis=0x{axis:02X} Δy={dy}");
                        found = Some((param0, axis));
                        let _ = sess.axis_step_ex(param0, axis, -dy);
                        break 'outer;
                    }
                    if dx.abs() >= 80 {
                        println!("X-move param0={param0} axis=0x{axis:02X} Δx={dx}");
                        let _ = sess.step_x_um(-dx);
                        std::thread::sleep(Duration::from_millis(350));
                    }
                }
                Err(_) => {}
            }
        }
    }

    let end = sess.read_position().unwrap_or(start);
    sess.disconnect().ok();
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    match found {
        Some((p, a)) => {
            println!("RESULT Y_AXIS=0x{a:02X} param0={p}");
        }
        None => {
            println!("RESULT Y_AXIS=UNKNOWN");
            std::process::exit(4);
        }
    }
}
