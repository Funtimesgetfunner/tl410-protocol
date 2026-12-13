//! Refine D5: field1≈abs X (from probe_d5). Hunt which field is abs Y. Tube OFF.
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
        "probe_d5_y start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );

    // Confirm field1 = abs X: hold X, then X+300 via field1 only.
    {
        let p0 = sess.read_position().expect("pos");
        let msg = Cmd9D5 {
            mode: 0,
            fields: [0, p0.x as i32 + step, 0, 0, 0],
            speeds,
        };
        let _ = sess.cmd9_d5(&msg);
        std::thread::sleep(Duration::from_millis(700));
        let p1 = sess.read_position().unwrap_or(p0);
        println!(
            "confirm field1=absX: target={} Δx={} Δy={}",
            p0.x + step as i64,
            p1.x - p0.x,
            p1.y - p0.y
        );
        // restore X via D2
        if (p1.x - p0.x).abs() >= 80 {
            let _ = sess.step_x_um(-(p1.x - p0.x));
            std::thread::sleep(Duration::from_millis(450));
        }
    }

    // For each field index, set that field to abs Y+300, keep field1 = current X (hold X).
    let mut hits = Vec::new();
    for fi in 0..5usize {
        if fi == 1 {
            continue; // known X
        }
        let p0 = sess.read_position().expect("pos");
        let mut fields = [0i32; 5];
        fields[1] = p0.x as i32; // hold X at current
        fields[fi] = p0.y as i32 + step;
        let name = format!("holdX_field{fi}=Y+300");
        let _ = sess.cmd9_d5(&Cmd9D5 {
            mode: 0,
            fields,
            speeds,
        });
        std::thread::sleep(Duration::from_millis(700));
        let p1 = sess.read_position().unwrap_or(p0);
        let dx = p1.x - p0.x;
        let dy = p1.y - p0.y;
        println!("{name}: Δx={dx} Δy={dy}");
        if dy.abs() >= 80 {
            hits.push(format!("field{fi} Δy={dy}"));
            // try undo Y via same field absolute back
            let mut back = [0i32; 5];
            back[1] = p1.x as i32;
            back[fi] = p0.y as i32;
            let _ = sess.cmd9_d5(&Cmd9D5 {
                mode: 0,
                fields: back,
                speeds,
            });
            std::thread::sleep(Duration::from_millis(700));
        }
        if dx.abs() >= 80 {
            let _ = sess.step_x_um(-dx);
            std::thread::sleep(Duration::from_millis(450));
        }
    }

    // Also try field0 = abs Y with field1 = abs X (paired absolute).
    {
        let p0 = sess.read_position().expect("pos");
        let msg = Cmd9D5 {
            mode: 0,
            fields: [p0.y as i32 + step, p0.x as i32, 0, 0, 0],
            speeds,
        };
        let _ = sess.cmd9_d5(&msg);
        std::thread::sleep(Duration::from_millis(700));
        let p1 = sess.read_position().unwrap_or(p0);
        println!(
            "pair f0=Y+300 f1=X: Δx={} Δy={}",
            p1.x - p0.x,
            p1.y - p0.y
        );
        if (p1.y - p0.y).abs() >= 80 {
            hits.push(format!("pair_f0_Y Δy={}", p1.y - p0.y));
        }
        if (p1.x - p0.x).abs() >= 80 {
            let _ = sess.step_x_um(-(p1.x - p0.x));
        }
    }

    // Capture-shaped: f1=Xabs, f3=Yabs?, f4=200000
    {
        let p0 = sess.read_position().expect("pos");
        let msg = Cmd9D5 {
            mode: 0,
            fields: [0, p0.x as i32, 0, p0.y as i32 + step, 200_000],
            speeds,
        };
        let _ = sess.cmd9_d5(&msg);
        std::thread::sleep(Duration::from_millis(700));
        let p1 = sess.read_position().unwrap_or(p0);
        println!(
            "capture_shape f1=X f3=Y+300 f4=200k: Δx={} Δy={}",
            p1.x - p0.x,
            p1.y - p0.y
        );
        if (p1.y - p0.y).abs() >= 80 {
            hits.push(format!("capture_shape Δy={}", p1.y - p0.y));
        }
        if (p1.x - p0.x).abs() >= 80 {
            let _ = sess.step_x_um(-(p1.x - p0.x));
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
        println!("RESULT Y_FIELD=UNKNOWN (field1 confirmed abs X if Δx≈300 above)");
        std::process::exit(4);
    }
    println!("RESULT Y_HITS={}", hits.join(" | "));
}
