//! Restore X if needed, probe Y via cmd7 0x83 and remaining D2 candidates. Tube OFF.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{
    decode_cmd7_xy, encode_cmd7_xy, XOR_KEY_DEFAULT, STEP_AXIS_X,
};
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

fn sleep_ms(ms: u64) {
    std::thread::sleep(Duration::from_millis(ms));
}

fn main() {
    let port_name = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "COM3".to_string());
    let target_x: i64 = std::env::args()
        .nth(2)
        .and_then(|s| s.parse().ok())
        .unwrap_or(209_442);

    println!("motion_batch on {port_name}; target_x={target_x} µm; tube OFF");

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
        .with_timeouts(Duration::from_millis(50), Duration::from_millis(1200));

    sess.connect().unwrap_or_else(|e| {
        eprintln!("CONNECT_FAIL: {e}");
        std::process::exit(2);
    });

    let mut pos = sess.read_position().unwrap_or_else(|e| {
        eprintln!("POS_FAIL: {e}");
        std::process::exit(3);
    });
    println!(
        "start x={:.3} y={:.3}",
        pos.x as f64 / 1000.0,
        pos.y as f64 / 1000.0
    );

    // Restore X toward previous workspace position in ≤20 mm chunks via D2 axis X.
    let mut guard = 0;
    while (target_x - pos.x).abs() > 200 && guard < 30 {
        let mut delta = target_x - pos.x;
        if delta > 20_000 {
            delta = 20_000;
        }
        if delta < -20_000 {
            delta = -20_000;
        }
        println!("restore X step {delta} µm …");
        if let Err(e) = sess.axis_step(STEP_AXIS_X, delta) {
            println!("  restore err: {e}");
            break;
        }
        sleep_ms(600);
        pos = sess.read_position().unwrap_or(pos);
        println!(
            "  now x={:.3} y={:.3}",
            pos.x as f64 / 1000.0,
            pos.y as f64 / 1000.0
        );
        guard += 1;
    }

    // Probe Y with cmd7 Y-only (0x83), ±500 raw units — live scale unknown; tiny.
    let mut found_cmd7_y = false;
    for &dy in &[-500i32, 500, -1, 1] {
        let p0 = sess.read_position().unwrap_or(pos);
        let frame = encode_cmd7_xy(0, dy);
        println!(
            "cmd7 Y-only dy={dy} logical={} decoded={:?}",
            frame
                .iter()
                .map(|b| format!("{b:02x}"))
                .collect::<Vec<_>>()
                .join(" "),
            decode_cmd7_xy(&frame)
        );
        match sess.cmd7_xy(0, dy) {
            Ok(rx) => println!("  rx {} bytes {}", rx.len(), hex::encode_upper(&rx)),
            Err(e) => println!("  err {e}"),
        }
        sleep_ms(500);
        let p1 = sess.read_position().unwrap_or(p0);
        let dx = p1.x - p0.x;
        let dyy = p1.y - p0.y;
        println!(
            "  Δx={dx} Δy={dyy} → x={:.3} y={:.3}",
            p1.x as f64 / 1000.0,
            p1.y as f64 / 1000.0
        );
        pos = p1;
        if dyy.abs() >= 50 {
            println!("RESULT Y_VIA_CMD7 dy_cmd={dy} measured_dy={dyy}");
            found_cmd7_y = true;
            let _ = sess.cmd7_xy(0, -dy);
            sleep_ms(500);
            break;
        }
        if dx.abs() >= 50 {
            // undo unexpected X
            let _ = sess.cmd7_xy(-dx as i32, 0);
            sleep_ms(500);
        }
    }
    let _ = found_cmd7_y;

    // D2 candidates that did not move before — try +500 (avoid 0x03 absolute suspicion).
    let y_before = sess.read_position().map(|p| p.y).unwrap_or(pos.y);
    for &axis in &[0x08u8, 0x09, 0x0A, 0x10, 0x12, 0x20, 0x22, 0x23] {
        let p0 = sess.read_position().unwrap_or(pos);
        println!("D2 try axis=0x{axis:02X} +500µm …");
        match sess.axis_step(axis, 500) {
            Ok(()) => {
                sleep_ms(500);
                let p1 = sess.read_position().unwrap_or(p0);
                let dx = p1.x - p0.x;
                let dy = p1.y - p0.y;
                println!("  Δx={dx} Δy={dy}");
                if dy.abs() >= 100 && dx.abs() < 100 {
                    println!("RESULT Y_AXIS=0x{axis:02X}");
                    let _ = sess.axis_step(axis, -500);
                    sleep_ms(500);
                    let _ = sess.disconnect();
                    std::process::exit(0);
                }
                if dx.abs() >= 100 || dy.abs() >= 100 {
                    // undo
                    let _ = sess.axis_step(axis, -500);
                    sleep_ms(500);
                }
            }
            Err(e) => println!("  err {e}"),
        }
    }

    pos = sess.read_position().unwrap_or(pos);
    println!(
        "end x={:.3} y={:.3} (y_before_d2={})",
        pos.x as f64 / 1000.0,
        pos.y as f64 / 1000.0,
        y_before
    );
    let _ = sess.disconnect();
    println!("RESULT Y_AXIS=UNKNOWN");
    std::process::exit(4);
}

// minimal hex without extra dep
mod hex {
    pub fn encode_upper(data: &[u8]) -> String {
        data.iter().map(|b| format!("{b:02X}")).collect::<Vec<_>>().join(" ")
    }
}
