//! Try cmd6 (D3) as absolute XY — move Y +1 mm then restore. Tube OFF.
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
        .with_timeouts(Duration::from_millis(50), Duration::from_millis(1500));
    sess.connect().expect("connect");
    let p0 = sess.read_position().expect("pos");
    println!(
        "start x={:.3} y={:.3} (panel Y was ~171)",
        p0.x as f64 / 1000.0,
        p0.y as f64 / 1000.0
    );

    let target_y = p0.y + 1000;
    println!("cmd6 absolute → x={} y={} (+1 mm Y) …", p0.x, target_y);
    match sess.cmd6_xy(p0.x, target_y) {
        Ok(rx) => println!("  rx {} {:?}", rx.len(), rx),
        Err(e) => println!("  err {e}"),
    }
    std::thread::sleep(Duration::from_millis(800));
    let p1 = sess.read_position().unwrap_or(p0);
    println!(
        "  after Δx={} Δy={} → x={:.3} y={:.3}",
        p1.x - p0.x,
        p1.y - p0.y,
        p1.x as f64 / 1000.0,
        p1.y as f64 / 1000.0
    );

    if (p1.y - p0.y).abs() >= 200 {
        println!("RESULT cmd6 moves Y (absolute XY)");
        println!("restore cmd6 → y={} …", p0.y);
        let _ = sess.cmd6_xy(p0.x, p0.y);
        std::thread::sleep(Duration::from_millis(800));
        let p2 = sess.read_position().unwrap_or(p1);
        println!(
            "  restored x={:.3} y={:.3}",
            p2.x as f64 / 1000.0,
            p2.y as f64 / 1000.0
        );
    } else {
        println!("RESULT cmd6 did not move Y");
    }
    let _ = sess.disconnect();
}
