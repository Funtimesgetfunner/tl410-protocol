//! Confirm Y: param0=1 axis=0x01 ±300 off corner; also try param0=0.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{STEP_AXIS_Y, STEP_PARAM0_Y, XOR_KEY_DEFAULT};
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
    let mut p = sess.read_position().expect("pos");
    println!("start x={:.3} y={:.3}", p.x as f64 / 1000.0, p.y as f64 / 1000.0);

    // Ensure off corner on X
    if p.x < 50_000 {
        let _ = sess.step_x_um(80_000 - p.x);
        std::thread::sleep(Duration::from_millis(1200));
        p = sess.read_position().expect("pos");
        println!("park x={:.3} y={:.3}", p.x as f64 / 1000.0, p.y as f64 / 1000.0);
    }

    let axis = STEP_AXIS_Y.expect("Y axis");
    for param0 in [STEP_PARAM0_Y, 0u8] {
        for step in [300i64, -300] {
            let p0 = sess.read_position().expect("pos");
            match sess.axis_step_ex(param0, axis, step) {
                Ok(()) => {}
                Err(e) => {
                    println!("param0={param0} step={step}: {e}");
                    continue;
                }
            }
            std::thread::sleep(Duration::from_millis(500));
            let p1 = sess.read_position().expect("pos");
            println!(
                "param0={param0} step={step}: Δx={} Δy={}",
                p1.x - p0.x,
                p1.y - p0.y
            );
            if (p1.y - p0.y).abs() >= 80 {
                let _ = sess.axis_step_ex(param0, axis, -(p1.y - p0.y));
                std::thread::sleep(Duration::from_millis(500));
            }
        }
    }

    // Session helper
    let p0 = sess.read_position().expect("pos");
    sess.step_y_um(300).expect("step_y");
    std::thread::sleep(Duration::from_millis(500));
    let p1 = sess.read_position().expect("pos");
    println!("step_y_um(+300): Δy={}", p1.y - p0.y);
    sess.step_y_um(-(p1.y - p0.y)).ok();
    let end = sess.read_position().unwrap_or(p1);
    sess.disconnect().ok();
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    println!("RESULT Y_AXIS=0x{axis:02X} PARAM0={STEP_PARAM0_Y}");
}
