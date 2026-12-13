//! Try D5 +Y encodings after field3=-300 HIT but +field3 no-move. Tube OFF.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{Cmd9D5, XOR_KEY_DEFAULT};
use std::io::{Read, Write};
use std::time::{Duration, Instant};

const SPEEDS: [i32; 4] = [2000, 3000, 2000, 3000];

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
        .with_timeouts(Duration::from_millis(50), Duration::from_millis(800));
    sess.connect().expect("connect");
    let start = sess.read_position().expect("pos");
    println!(
        "probe_d5_plus start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );
    let xi = start.x as i32;
    let yi = start.y as i32;

    let trials: [(&str, Cmd9D5); 10] = [
        (
            "mode0 f3=+5000 holdX",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, 5000, 200_000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode1 f3=+2000 holdX",
            Cmd9D5 {
                mode: 1,
                fields: [0, xi, 0, 2000, 200_000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode2 f3=+2000 holdX",
            Cmd9D5 {
                mode: 2,
                fields: [0, xi, 0, 2000, 200_000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode0 f2=+2000 holdX holdY",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 2000, yi, 200_000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode0 f0=0 f2=+2000 f3=0 holdX",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 2000, 0, 200_000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode0 f4=+2000 holdX holdY",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, yi, 2000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode0 f3=+2000 speeds=0",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, 2000, 200_000],
                speeds: [0, 0, 0, 0],
            },
        ),
        (
            "mode0 capture-shape f1=X f3=Y+2000 f4=200k",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, yi + 2000, 200_000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode0 f3=-200 (one more minus)",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, -200, 200_000],
                speeds: SPEEDS,
            },
        ),
        (
            "mode0 f3=+2000 f1=0 (no hold X — skip if risky)",
            Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, 2000, 200_000],
                speeds: [3000, 3000, 3000, 3000],
            },
        ),
    ];

    let mut hit = None;
    for (name, msg) in &trials {
        let p0 = match sess.read_position() {
            Ok(p) => p,
            Err(_) => continue,
        };
        println!("D5 {name} fields={:?}", msg.fields);
        let _ = sess.cmd9_d5(msg);
        std::thread::sleep(Duration::from_millis(450));
        let p1 = sess.read_position().unwrap_or(p0);
        let dx = p1.x - p0.x;
        let dy = p1.y - p0.y;
        println!(
            "  Δx={dx} Δy={dy} → x={:.3} y={:.3}",
            p1.x as f64 / 1000.0,
            p1.y as f64 / 1000.0
        );
        if dx.abs() >= 80 {
            let _ = sess.step_x_um(-dx);
            std::thread::sleep(Duration::from_millis(400));
        }
        if dy.abs() >= 80 {
            hit = Some((*name).to_string());
            println!("HIT {name}");
            break;
        }
    }

    let end = sess.read_position().unwrap_or(start);
    let _ = sess.disconnect();
    println!(
        "end x={:.3} y={:.3}",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0
    );
    match hit {
        Some(h) => println!("RESULT Y_PLUS={h}"),
        None => println!("RESULT Y_PLUS=none"),
    }
}
