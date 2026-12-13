//! Systematic D2 Y hunt. Skip 0x02 (X rel) and 0x03 (unsafe). Tube OFF. ±300 µm.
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
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(900));
    sess.connect().expect("connect");
    let start = sess.read_position().expect("pos");
    println!(
        "hunt_y start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );

    // Likely IDs: neighbors of X=2, Y poll lo=0x31, bitmask 4, etc. Skip 2 and 3.
    let axes: Vec<u8> = (0u8..=0x40)
        .filter(|&a| a != 0x02 && a != 0x03)
        .collect();

    let mut found: Option<(u8, u8)> = None; // param0, axis
    'outer: for param0 in [0u8, 1u8] {
        for &axis in &axes {
            let p0 = match sess.read_position() {
                Ok(p) => p,
                Err(_) => continue,
            };
            match sess.axis_step_ex(param0, axis, step) {
                Ok(()) => {
                    std::thread::sleep(Duration::from_millis(450));
                    let p1 = sess.read_position().unwrap_or(p0);
                    let dx = p1.x - p0.x;
                    let dy = p1.y - p0.y;
                    if dy.abs() >= 80 && dx.abs() < 80 {
                        println!("HIT param0={param0} axis=0x{axis:02X} Δy={dy} Δx={dx}");
                        found = Some((param0, axis));
                        let _ = sess.axis_step_ex(param0, axis, -step);
                        std::thread::sleep(Duration::from_millis(450));
                        break 'outer;
                    }
                    if dx.abs() >= 80 || dy.abs() >= 80 {
                        println!(
                            "move param0={param0} axis=0x{axis:02X} Δx={dx} Δy={dy} (undo)"
                        );
                        let _ = sess.axis_step_ex(param0, axis, -step);
                        std::thread::sleep(Duration::from_millis(450));
                    }
                }
                Err(_) => {
                    // silent — most ids NACK
                }
            }
        }
    }

    let end = sess.read_position().unwrap_or(start);
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    let _ = sess.disconnect();
    match found {
        Some((p, a)) => {
            println!("RESULT Y_PARAM0={p} Y_AXIS=0x{a:02X}");
            std::process::exit(0);
        }
        None => {
            println!("RESULT Y_AXIS=UNKNOWN");
            std::process::exit(4);
        }
    }
}
