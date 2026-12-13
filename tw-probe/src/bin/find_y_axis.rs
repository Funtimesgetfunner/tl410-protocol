//! RE probe: tiny D2 steps to discover Y axis byte. Tube must stay off.
//! Restores each candidate move when position changes.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{encode_axis_step, XOR_KEY_DEFAULT};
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
    let port_name = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "COM3".to_string());
    // −500 µm: small, matches vendor negative-step style from X capture
    let step_um: i64 = std::env::args()
        .nth(2)
        .and_then(|s| s.parse().ok())
        .unwrap_or(-500);

    println!("find_y_axis on {port_name}; step={step_um} µm; tube must be OFF");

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
        .with_timeouts(Duration::from_millis(50), Duration::from_millis(1000));

    let info = sess.connect().unwrap_or_else(|e| {
        eprintln!("CONNECT_FAIL: {e}");
        std::process::exit(2);
    });
    println!("connected {:?}", info.version_fields);

    let before = sess.read_position().unwrap_or_else(|e| {
        eprintln!("POS_FAIL: {e}");
        std::process::exit(3);
    });
    println!(
        "start x={:.3} y={:.3}",
        before.x as f64 / 1000.0,
        before.y as f64 / 1000.0
    );

    // 0x02 is known X; try likely neighbors for Y.
    let candidates: &[u8] = &[0x01, 0x03, 0x04, 0x05, 0x00, 0x06, 0x07];
    let mut found_y: Option<u8> = None;

    for &axis in candidates {
        let p0 = sess.read_position().unwrap_or(before);
        println!("try axis=0x{axis:02X} …");
        if let Err(e) = sess.axis_step(axis, step_um) {
            println!("  step err: {e}");
            continue;
        }
        std::thread::sleep(Duration::from_millis(400));
        let p1 = match sess.read_position() {
            Ok(p) => p,
            Err(e) => {
                println!("  pos err: {e}");
                continue;
            }
        };
        let dx = p1.x - p0.x;
        let dy = p1.y - p0.y;
        println!("  Δx={dx} µm  Δy={dy} µm");

        if dy.abs() >= 100 && dx.abs() < 100 {
            println!("  >>> Y axis byte = 0x{axis:02X}");
            found_y = Some(axis);
            // restore
            let _ = sess.axis_step(axis, -step_um);
            std::thread::sleep(Duration::from_millis(400));
            break;
        }
        if dx.abs() >= 100 {
            println!("  (moved X — unexpected for this axis id)");
            let _ = sess.axis_step(axis, -step_um);
            std::thread::sleep(Duration::from_millis(400));
        }
    }

    // Confirm X still 0x02 with a tiny nudge + restore
    println!("confirm X=0x02 …");
    let px0 = sess.read_position().ok();
    if sess.axis_step(0x02, step_um).is_ok() {
        std::thread::sleep(Duration::from_millis(400));
        if let (Some(a), Ok(b)) = (px0, sess.read_position()) {
            println!("  X confirm Δx={} Δy={}", b.x - a.x, b.y - a.y);
        }
        let _ = sess.axis_step(0x02, -step_um);
        std::thread::sleep(Duration::from_millis(400));
    }

    let end = sess.read_position().ok();
    if let Some(p) = end {
        println!(
            "end x={:.3} y={:.3} (start was {:.3},{:.3})",
            p.x as f64 / 1000.0,
            p.y as f64 / 1000.0,
            before.x as f64 / 1000.0,
            before.y as f64 / 1000.0
        );
    }

    let _ = sess.disconnect();
    match found_y {
        Some(y) => {
            println!("RESULT Y_AXIS=0x{y:02X}");
            // remind encode shape
            let _ = encode_axis_step(0, y, step_um);
            std::process::exit(0);
        }
        None => {
            println!("RESULT Y_AXIS=UNKNOWN");
            std::process::exit(4);
        }
    }
}
