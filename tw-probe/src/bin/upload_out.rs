//! Upload an on-disk XOR `.out` to the DSP over serial (store only).
//!
//! **No Start-tail** (`post_drain_start = false`) — no `E1 04 D1 00`, no E1 00/01.
//! Tube off. Usage: `upload_out.exe COM3 path\to\file.out`

use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::XOR_KEY_DEFAULT;
use std::io::{Read, Write};
use std::path::PathBuf;
use std::sync::atomic::AtomicBool;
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
    let mut args = std::env::args().skip(1);
    let port_name = args.next().unwrap_or_else(|| "COM3".into());
    let path = PathBuf::from(args.next().unwrap_or_else(|| {
        eprintln!("usage: upload_out.exe COM3 path\\to\\file.out");
        std::process::exit(2);
    }));

    let bytes = std::fs::read(&path).unwrap_or_else(|e| {
        eprintln!("FAIL read {}: {e}", path.display());
        std::process::exit(1);
    });
    println!(
        "=== upload_out store-only port={port_name} file={} bytes={} ===",
        path.display(),
        bytes.len()
    );
    println!("ASSUME: tube OFF, KB/AutoLaser not holding COM, no Start / no E1");

    let mut port = serialport::new(&port_name, 19200)
        .timeout(Duration::from_millis(20))
        .open()
        .unwrap_or_else(|e| {
            eprintln!("FAIL open {port_name}: {e}");
            std::process::exit(1);
        });
    let _ = port.write_data_terminal_ready(true);
    let _ = port.write_request_to_send(true);

    let mut sess = Session::new(SerialIo { port })
        .with_xor_key(XOR_KEY_DEFAULT)
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(900));

    if let Err(e) = sess.connect() {
        eprintln!("FAIL connect: {e}");
        std::process::exit(1);
    }
    println!("connected");

    // Store only — never append Start-tail / E1.
    // Pass a cancel flag (never set) so TX uses SERIAL_CANCEL_CHUNK (0x100);
    // large SERIAL_RAW_CHUNK writes have failed on this FTDI with "whole buffer".
    let cancel = AtomicBool::new(false);
    if let Err(e) = sess.send_out_file_ex(&bytes, false, Some(&cancel)) {
        eprintln!("FAIL transfer: {e}");
        let _ = sess.disconnect();
        std::process::exit(1);
    }
    println!("transfer OK (no Start-tail, 256 B slices)");

    if let Err(e) = sess.disconnect() {
        eprintln!("WARN disconnect: {e}");
    } else {
        println!("disconnected — COM free");
    }
}
