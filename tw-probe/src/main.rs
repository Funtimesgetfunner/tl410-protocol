//! Live smoke: connect → version → position → axes → disconnect. No motion.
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
    let port_name = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "COM3".to_string());
    println!("tw-probe opening {port_name} @ 19200");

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
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(800));

    match sess.connect() {
        Ok(info) => {
            println!("OK connect");
            println!("  version: {:?}", info.version_fields);
            println!("  param 0x26={}  0x36={}", info.param_0x26, info.param_0x36);
        }
        Err(e) => {
            eprintln!("CONNECT_FAIL: {e}");
            std::process::exit(2);
        }
    }

    match sess.read_position() {
        Ok(p) => {
            let (x, y) = p.to_mm();
            println!("OK position  x={x:.3} mm  y={y:.3} mm");
        }
        Err(e) => eprintln!("POSITION_FAIL: {e}"),
    }

    match sess.poll_axes() {
        Ok(a) => {
            println!(
                "OK axes  X={:.3} Y={:.3} C={:.3} D={:.3} E={:.3}",
                a.a as f64 / 1000.0,
                a.b as f64 / 1000.0,
                a.c as f64 / 1000.0,
                a.d as f64 / 1000.0,
                a.e as f64 / 1000.0
            );
        }
        Err(e) => eprintln!("AXES_FAIL: {e}"),
    }

    if let Err(e) = sess.jog_relative_um(1000, 0) {
        println!("OK jog blocked: {e}");
    }

    match sess.disconnect() {
        Ok(()) => println!("OK disconnect"),
        Err(e) => eprintln!("DISCONNECT_FAIL: {e}"),
    }
}
