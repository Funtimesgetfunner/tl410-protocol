//! Live D5 (cmd 9) Y-only ±300 µm smoke + cmd 0x2B axis candidates.
//! Tube OFF. Never D2/0x2B axis 0x03. Restore X with axis 0x02 if needed.
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{
    Cmd9D5, PositionUm, STEP_AXIS_X, XOR_KEY_DEFAULT,
};
use std::io::{Read, Write};
use std::time::{Duration, Instant};

const STEP: i64 = 300;
const HIT_UM: i64 = 80;
const RUNAWAY_UM: i64 = 2_000;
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

fn sleep_ms(ms: u64) {
    std::thread::sleep(Duration::from_millis(ms));
}

fn restore_x<T: TopWisdomTransport>(sess: &mut Session<T>, target: i64, now: &mut PositionUm) {
    let dx = target - now.x;
    if dx.abs() < HIT_UM {
        return;
    }
    let step = dx.clamp(-20_000, 20_000);
    println!("  undo X via D2 0x02 {step} µm");
    if let Err(e) = sess.axis_step(STEP_AXIS_X, step) {
        println!("  undo X err {e}");
        return;
    }
    sleep_ms(500);
    if let Ok(p) = sess.read_position() {
        *now = p;
    }
}

/// Capture-shaped D5 that holds current XY (used as halt/undo for abs hypotheses).
fn d5_hold(x: i64, y: i64) -> Cmd9D5 {
    Cmd9D5 {
        mode: 0,
        fields: [0, x as i32, 0, y as i32, 200_000],
        speeds: SPEEDS,
    }
}

struct Trial {
    name: &'static str,
    msg: Cmd9D5,
    /// If this trial is an absolute-style command, undo by holding `origin`.
    abs_undo: bool,
}

fn main() {
    let port = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    println!("probe_d5 on {port}; ±{STEP} µm Y; tube OFF; skip D2 0x03");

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
    sess.connect().unwrap_or_else(|e| {
        eprintln!("CONNECT_FAIL: {e}");
        std::process::exit(2);
    });

    let start = sess.read_position().unwrap_or_else(|e| {
        eprintln!("POS_FAIL: {e}");
        std::process::exit(3);
    });
    println!(
        "start x={:.3} y={:.3}",
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );

    let x0 = start.x;
    let y0 = start.y;
    let yp = (y0 + STEP) as i32;
    let ym = (y0 - STEP) as i32;
    let xi = x0 as i32;
    let yi = y0 as i32;

    // Hypotheses (Y-only ±300 µm). Never put 0 in a possible X field (field1 in the
    // capture layout) — that would slam X to origin if D5 is absolute.
    let trials: Vec<Trial> = vec![
        Trial {
            name: "abs_f3_y+ cur_x f4=200000 mode0",
            msg: Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, yp, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "abs_f3_y- cur_x f4=200000 mode0",
            msg: Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, ym, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "abs_f3_y+ cur_x f4=0 mode0",
            msg: Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, yp, 0],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "abs_f3_y+ cur_xy f4=200000 mode1",
            msg: Cmd9D5 {
                mode: 1,
                fields: [0, xi, 0, yp, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "abs_f3_y+ cur_xy f4=200000 mode2",
            msg: Cmd9D5 {
                mode: 2,
                fields: [0, xi, 0, yp, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "abs_f1_y+ others=0 (field1=Y?)",
            msg: Cmd9D5 {
                mode: 0,
                // field1 = current_y+300; keep field3 at current_y so a field3=Y
                // mapping does not jump. If field1 is X this moves X by ~Y-X;
                // runaway restore uses D2 0x02.
                fields: [0, yp, 0, yi, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "rel_f3=+300 keep_x",
            msg: Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, STEP as i32, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "rel_f3=-300 keep_x",
            msg: Cmd9D5 {
                mode: 0,
                fields: [0, xi, 0, -(STEP as i32), 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "rel_f1=+300 keep_y",
            msg: Cmd9D5 {
                mode: 0,
                fields: [0, STEP as i32, 0, yi, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
        Trial {
            name: "rel_f1=-300 keep_y",
            msg: Cmd9D5 {
                mode: 0,
                fields: [0, -(STEP as i32), 0, yi, 200_000],
                speeds: SPEEDS,
            },
            abs_undo: true,
        },
    ];

    let mut y_hit: Option<String> = None;
    let mut pos = start;

    for t in &trials {
        let p0 = match sess.read_position() {
            Ok(p) => p,
            Err(e) => {
                println!("SKIP {} pos-err {e}", t.name);
                continue;
            }
        };
        println!("D5 {} fields={:?} speeds={:?}", t.name, t.msg.fields, t.msg.speeds);
        match sess.cmd9_d5(&t.msg) {
            Ok(rx) => println!("  rx {} {}", rx.len(), hex_preview(&rx)),
            Err(e) => println!("  tx-err {e}"),
        }
        sleep_ms(450);
        let p1 = sess.read_position().unwrap_or(p0);
        let dx = p1.x - p0.x;
        let dy = p1.y - p0.y;
        println!(
            "  Δx={dx} Δy={dy} → x={:.3} y={:.3}",
            p1.x as f64 / 1000.0,
            p1.y as f64 / 1000.0
        );
        pos = p1;

        if dx.abs() >= RUNAWAY_UM || dy.abs() >= RUNAWAY_UM {
            println!("  RUNAWAY — halt D5 hold origin + restore X");
            let _ = sess.cmd9_d5(&d5_hold(x0, y0));
            sleep_ms(400);
            pos = sess.read_position().unwrap_or(pos);
            restore_x(&mut sess, x0, &mut pos);
            continue;
        }

        if dy.abs() >= HIT_UM && dx.abs() < HIT_UM {
            println!("  HIT Y via {}", t.name);
            y_hit = Some(t.name.to_string());
            if t.abs_undo {
                let _ = sess.cmd9_d5(&d5_hold(p0.x, p0.y));
            } else {
                let mut undo = t.msg;
                for f in undo.fields.iter_mut() {
                    *f = -*f;
                }
                let _ = sess.cmd9_d5(&undo);
            }
            sleep_ms(450);
            pos = sess.read_position().unwrap_or(pos);
            restore_x(&mut sess, p0.x, &mut pos);
            break;
        }

        if dx.abs() >= HIT_UM || dy.abs() >= HIT_UM {
            println!("  moved (not Y-only) — undo");
            let _ = sess.cmd9_d5(&d5_hold(p0.x, p0.y));
            sleep_ms(400);
            pos = sess.read_position().unwrap_or(pos);
            restore_x(&mut sess, p0.x, &mut pos);
        }
    }

    // Cmd 0x2B: trailing D2 axis candidates that are not 0x02/0x03.
    if y_hit.is_none() {
        println!("--- cmd 0x2B axis sweep (skip 0x02/0x03), delta=+{STEP} µm ---");
        let axes: [u8; 16] = [
            0x00, 0x01, 0x04, 0x05, 0x06, 0x08, 0x10, 0x12, 0x13, 0x20, 0x21, 0x22, 0x23, 0x30,
            0x31, 0x32,
        ];
        for &axis in &axes {
            if axis == 0x02 || axis == 0x03 {
                continue;
            }
            let p0 = match sess.read_position() {
                Ok(p) => p,
                Err(_) => continue,
            };
            print!("0x2B axis=0x{axis:02X} … ");
            match sess.cmd_0x2b(0, 100, 0x00, axis, STEP) {
                Ok(rx) => println!("rx {} {}", rx.len(), hex_preview(&rx)),
                Err(e) => {
                    println!("err {e}");
                    continue;
                }
            }
            sleep_ms(400);
            let p1 = sess.read_position().unwrap_or(p0);
            let dx = p1.x - p0.x;
            let dy = p1.y - p0.y;
            println!(
                "  Δx={dx} Δy={dy} → x={:.3} y={:.3}",
                p1.x as f64 / 1000.0,
                p1.y as f64 / 1000.0
            );
            pos = p1;
            if dy.abs() >= HIT_UM && dx.abs() < HIT_UM {
                println!("  HIT Y via cmd 0x2B axis=0x{axis:02X}");
                y_hit = Some(format!("cmd_0x2b axis=0x{axis:02X}"));
                let _ = sess.cmd_0x2b(0, 100, 0x00, axis, -STEP);
                sleep_ms(400);
                pos = sess.read_position().unwrap_or(pos);
                restore_x(&mut sess, p0.x, &mut pos);
                break;
            }
            if dx.abs() >= HIT_UM || dy.abs() >= HIT_UM {
                println!("  moved — undo");
                if dx.abs() >= HIT_UM {
                    restore_x(&mut sess, p0.x, &mut pos);
                }
                if dy.abs() >= HIT_UM {
                    let _ = sess.cmd_0x2b(0, 100, 0x00, axis, -STEP);
                    sleep_ms(400);
                    pos = sess.read_position().unwrap_or(pos);
                }
            }
        }
    }

    pos = sess.read_position().unwrap_or(pos);
    restore_x(&mut sess, x0, &mut pos);
    let end = sess.read_position().unwrap_or(pos);
    println!(
        "end x={:.3} y={:.3}  (start x={:.3} y={:.3})",
        end.x as f64 / 1000.0,
        end.y as f64 / 1000.0,
        start.x as f64 / 1000.0,
        start.y as f64 / 1000.0
    );
    let _ = sess.disconnect();

    match y_hit {
        Some(h) => {
            println!("RESULT Y_FOUND path={h}");
            std::process::exit(0);
        }
        None => {
            println!("RESULT Y_NOT_FOUND");
            std::process::exit(4);
        }
    }
}

fn hex_preview(b: &[u8]) -> String {
    b.iter()
        .take(16)
        .map(|x| format!("{x:02x}"))
        .collect::<Vec<_>>()
        .join(" ")
}
