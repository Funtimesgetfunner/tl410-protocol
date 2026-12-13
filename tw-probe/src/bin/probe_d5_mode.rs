//! D5 mode-byte sweep for Y. field0=abs candidate. Tube OFF. Auto-undo X via D2.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{Cmd9D5, XOR_KEY_DEFAULT};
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
    let step: i32 = 300;
    let speeds = [2000, 3000, 2000, 3000];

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
        "probe_d5_mode start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );

    // Prove field0 = abs X under mode 0.
    {
        let p0 = sess.read_position().expect("pos");
        let target = p0.x as i32 + step;
        let _ = sess.cmd9_d5(&Cmd9D5 {
            mode: 0,
            fields: [target, 0, 0, 0, 0],
            speeds,
        });
        std::thread::sleep(Duration::from_millis(700));
        let p1 = sess.read_position().unwrap_or(p0);
        println!(
            "mode0 field0=X+300: target={target} Δx={} Δy={}",
            p1.x - p0.x,
            p1.y - p0.y
        );
        if (p1.x - p0.x).abs() >= 80 {
            let _ = sess.step_x_um(-(p1.x - p0.x));
            std::thread::sleep(Duration::from_millis(450));
        }
    }

    let mut hits = Vec::new();
    // mode sweep: field0 = Y+300 (hope mode selects axis)
    for mode in 0u8..=0x20 {
        let p0 = sess.read_position().expect("pos");
        let target = p0.y as i32 + step;
        let _ = sess.cmd9_d5(&Cmd9D5 {
            mode,
            fields: [target, 0, 0, 0, 0],
            speeds,
        });
        std::thread::sleep(Duration::from_millis(550));
        let p1 = sess.read_position().unwrap_or(p0);
        let dx = p1.x - p0.x;
        let dy = p1.y - p0.y;
        if dy.abs() >= 80 || dx.abs() >= 80 {
            println!("mode=0x{mode:02X} field0=Y+300: Δx={dx} Δy={dy}");
        }
        if dy.abs() >= 80 {
            hits.push(format!("mode=0x{mode:02X} Δy={dy}"));
            // undo Y by field0 abs back if same mode works
            let _ = sess.cmd9_d5(&Cmd9D5 {
                mode,
                fields: [p0.y as i32, 0, 0, 0, 0],
                speeds,
            });
            std::thread::sleep(Duration::from_millis(550));
        }
        if dx.abs() >= 80 {
            let _ = sess.step_x_um(-dx);
            std::thread::sleep(Duration::from_millis(400));
        }
    }

    // Also: mode sweep with field1=Y+300 field0=hold X
    for mode in [0u8, 1, 2, 3, 4, 8, 0x10, 0x11, 0x12] {
        let p0 = sess.read_position().expect("pos");
        let _ = sess.cmd9_d5(&Cmd9D5 {
            mode,
            fields: [p0.x as i32, p0.y as i32 + step, 0, 0, 0],
            speeds,
        });
        std::thread::sleep(Duration::from_millis(550));
        let p1 = sess.read_position().unwrap_or(p0);
        let dx = p1.x - p0.x;
        let dy = p1.y - p0.y;
        if dy.abs() >= 80 || (dx.abs() >= 80 && mode != 0) {
            println!("mode=0x{mode:02X} f0=X f1=Y+300: Δx={dx} Δy={dy}");
        }
        if dy.abs() >= 80 {
            hits.push(format!("mode=0x{mode:02X} f1 Δy={dy}"));
        }
        if dx.abs() >= 80 {
            let _ = sess.step_x_um(-dx);
            std::thread::sleep(Duration::from_millis(400));
        }
    }

    let end = sess.read_position().unwrap_or(start);
    sess.disconnect().ok();
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    if hits.is_empty() {
        println!("RESULT Y_MODE=UNKNOWN");
        std::process::exit(4);
    }
    println!("RESULT Y_HITS={}", hits.join(" | "));
}
