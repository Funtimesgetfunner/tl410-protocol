//! Park off origin using D2 Y (param0=1, axis=0x01) then restore X via 0x02. Tube OFF.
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
        "park start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );

    if start.y.abs() < 500 {
        println!("D2 Y param0=1 axis=0x01 +2000 µm");
        match sess.step_y_um(2000) {
            Ok(()) => {}
            Err(e) => println!("  Y err {e}"),
        }
        std::thread::sleep(Duration::from_millis(600));
    }

    let mut pos = sess.read_position().unwrap_or(start);
    println!(
        "  after Y x={:.3} y={:.3}",
        pos.x as f64 / 1000.0,
        pos.y as f64 / 1000.0
    );

    let target_x: i64 = 209_438;
    let mut n = 0;
    while (target_x - pos.x).abs() > 400 && n < 20 {
        let d = (target_x - pos.x).clamp(-15_000, 15_000);
        println!("D2 0x02 X {d}");
        if let Err(e) = sess.axis_step(STEP_AXIS_X, d) {
            println!("  err {e}");
            break;
        }
        std::thread::sleep(Duration::from_millis(500));
        pos = sess.read_position().unwrap_or(pos);
        println!(
            "  now x={:.3} y={:.3}",
            pos.x as f64 / 1000.0,
            pos.y as f64 / 1000.0
        );
        n += 1;
    }

    let end = sess.read_position().unwrap_or(pos);
    let _ = sess.disconnect();
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
}
