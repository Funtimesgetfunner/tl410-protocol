//! Laser-off opcode smoke — unknown / remaining OnlineOperate cmds.
//!
//! **Hard no fire:** no Start/cut with power, no Pulse, no Range Laser On,
//! no non-zero `c0`/PWM. Tube assumed OFF (no chiller).
//!
//! Skipped always: `机器原点` `0x2B` / D2 channel `0x03`; **`E1 01`** (wedges COM).
//!
//! Usage: smoke_opcodes.exe [COM3]
//! Env: SKIP_JOB=1 SKIP_CMD7=1 SKIP_E1=1 SKIP_D171=1 SKIP_XOR_AA=1 SKIP_SPR=1
//!
//! Host: msi COM3 @ 19200. Logs TX/RX, MPos Δ, CE. LCD is IRL (host cannot paint it).

use kizamubeam_core::topwisdom_body::build_centred_job_out;
use kizamubeam_core::topwisdom_session::{Session, TopWisdomTransport};
use kizamubeam_core::topwisdom_wire::{
    encode_cmd7_xy, encode_cmd9_d5_rel_xy, encode_d1_00, encode_d1_71_74, encode_d4_read,
    encode_e1_00, encode_e1_03, encode_e1_04_d1_00, encode_e1_08_ce, encode_e1_09,
    encode_e1_0f, encode_job_pause, encode_job_resume, encode_job_stop, encode_read_position,
    encode_soft_reset, encode_status_ce, xor_frame, PositionUm, AXIS_ID_A, AXIS_ID_B, AXIS_ID_C,
    AXIS_ID_D, AXIS_ID_E, XOR_KEY_ALT, XOR_KEY_DEFAULT,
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

fn env_skip(name: &str) -> bool {
    matches!(
        std::env::var(name).as_deref(),
        Ok("1") | Ok("true") | Ok("TRUE") | Ok("yes")
    )
}

fn hx(b: &[u8]) -> String {
    b.iter()
        .map(|x| format!("{x:02x}"))
        .collect::<Vec<_>>()
        .join(" ")
}

fn mm(p: &PositionUm) -> (f64, f64) {
    (p.x as f64 / 1000.0, p.y as f64 / 1000.0)
}

fn read_pos(sess: &mut Session<SerialIo>, label: &str) -> Option<PositionUm> {
    for attempt in 1..=5 {
        std::thread::sleep(Duration::from_millis(70 * attempt as u64));
        match sess.read_position_retries(3) {
            Ok(p) => return Some(p),
            Err(e) => eprintln!("  pos retry {attempt}/5 ({label}): {e}"),
        }
    }
    None
}

fn ce_note(sess: &mut Session<SerialIo>) -> String {
    match sess.read_status_ce() {
        Ok((aux, val)) => format!("CE aux=0x{aux:02x} val={val}"),
        Err(e) => format!("CE err={e}"),
    }
}

fn log_row(
    name: &str,
    logical: &[u8],
    key: u8,
    rx: &[u8],
    before: Option<&PositionUm>,
    after: Option<&PositionUm>,
    extra: &str,
) {
    let (dx, dy) = match (before, after) {
        (Some(a), Some(b)) => (b.x - a.x, b.y - a.y),
        _ => (0, 0),
    };
    let (x, y) = after.map(mm).unwrap_or((f64::NAN, f64::NAN));
    println!(
        "ROW {name} logical=[{}] xor_tx=[{}] rx_n={} rx=[{}] dx_um={dx} dy_um={dy} mpos={x:.3},{y:.3} {extra}",
        hx(logical),
        hx(&xor_frame(logical, key)),
        rx.len(),
        hx(&rx.iter().copied().take(48).collect::<Vec<_>>()),
    );
}

fn main() {
    let port_name = std::env::args().nth(1).unwrap_or_else(|| "COM3".into());
    println!("=== smoke_opcodes port={port_name} key=0x{XOR_KEY_DEFAULT:02X} ===");
    println!("ASSUME: tube OFF / no chiller; AutoLaser closed; gantry clear");
    println!("SKIP: Start/cut power, Pulse, Range Laser On, D2 0x03, 0x2B 机器原点");
    println!(
        "UNTESTED-ASSUMED-OK: powered Start, Pulse, Range Laser On=Yes, non-zero c0/PWM DSP cut"
    );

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
        .with_timeouts(Duration::from_millis(40), Duration::from_millis(1100));

    let info = match sess.connect() {
        Ok(i) => i,
        Err(e) => {
            eprintln!("FAIL connect: {e}");
            std::process::exit(2);
        }
    };
    println!(
        "OK connect bed≈{:.0}×{:.0} mm ver={}",
        info.param_0x26 as f64 / 1000.0,
        info.param_0x36 as f64 / 1000.0,
        info.version_fields.join(" ")
    );

    let Some(mut p0) = read_pos(&mut sess, "start") else {
        eprintln!("FAIL initial position");
        std::process::exit(3);
    };
    println!(
        "pos start X={:.3} Y={:.3}  {}",
        mm(&p0).0,
        mm(&p0).1,
        ce_note(&mut sess)
    );

    if p0.x.abs() < 20_000 && p0.y.abs() < 20_000 {
        println!("park +30 mm X (off corner)");
        let _ = sess.step_x_um(30_000);
        if let Some(p) = read_pos(&mut sess, "park") {
            p0 = p;
        }
    }

    // --- CE idle sample ---
    println!("--- CE status (idle) ---");
    let before = read_pos(&mut sess, "pre-ce");
    match sess.read_status_ce() {
        Ok((aux, val)) => {
            let rx_note = format!("aux=0x{aux:02x} val={val}");
            let after = read_pos(&mut sess, "post-ce");
            log_row(
                "CE",
                &encode_status_ce(),
                XOR_KEY_DEFAULT,
                &[],
                before.as_ref(),
                after.as_ref(),
                &rx_note,
            );
            println!("  LCD: host cannot refresh panel; note IRL if Idle changes");
        }
        Err(e) => println!("FAIL CE: {e}"),
    }

    // --- D4 reads (no writes) ---
    println!("--- D4 00 reads (names from Axis poll / connect; others unlabeled) ---");
    let d4_ids: &[(u16, &str)] = &[
        (0x26, "connect/bed-X-µm?"),
        (0x36, "connect/bed-Y-µm?"),
        (AXIS_ID_A, "poll A / X"),
        (AXIS_ID_B, "poll B / Y"),
        (AXIS_ID_C, "poll C"),
        (AXIS_ID_D, "poll D / 50mm const?"),
        (AXIS_ID_E, "poll E"),
        (0x222, "cmd3 first"),
        (0x232, "cmd3 second"),
        (0x2FF, "version id (string, not 35-bit)"),
    ];
    for &(id, name) in d4_ids {
        let before = read_pos(&mut sess, "pre-d4");
        match sess.d4_read(id) {
            Ok((rid, val)) => {
                let after = read_pos(&mut sess, "post-d4");
                log_row(
                    &format!("D4_00_0x{id:03X}"),
                    &encode_d4_read(id),
                    XOR_KEY_DEFAULT,
                    &[],
                    before.as_ref(),
                    after.as_ref(),
                    &format!("reply_id=0x{rid:X} val={val} ({name})"),
                );
            }
            Err(e) => println!("  D4 0x{id:X} {name}: {e}"),
        }
        std::thread::sleep(Duration::from_millis(80));
    }

    // --- D1 71–74 ---
    if env_skip("SKIP_D171") {
        println!("SKIP D1 71-74");
    } else {
        println!("--- D1 71–74 (cmds 0x2E–0x31; not 原点) ---");
        for sub in [0x71u8, 0x72, 0x73, 0x74] {
            let logical = encode_d1_71_74(sub);
            let before = read_pos(&mut sess, "pre-d171");
            let rx = sess.exchange_logical(&logical, 0).unwrap_or_default();
            sess.drain_rx();
            std::thread::sleep(Duration::from_millis(250));
            let after = read_pos(&mut sess, "post-d171");
            log_row(
                &format!("D1_{sub:02X}"),
                &logical,
                XOR_KEY_DEFAULT,
                &rx,
                before.as_ref(),
                after.as_ref(),
                &ce_note(&mut sess),
            );
        }
    }

    // --- E1 subtypes (arg 0; E1 08 bounded RX) ---
    if env_skip("SKIP_E1") {
        println!("SKIP E1");
    } else {
        println!("--- E1 subtypes (laser-off queries; arg=0) ---");
        let e1s: Vec<(&str, Vec<u8>)> = vec![
            ("E1_00", encode_e1_00(0).to_vec()),
            // E1 01 banned: live COM3 2026-12-13 wedged D1 12 (0-byte) then writes; do not TX.
            ("E1_03", encode_e1_03(0).to_vec()),
            ("E1_08_CE", encode_e1_08_ce().to_vec()),
            ("E1_09", encode_e1_09().to_vec()),
            ("E1_0F", encode_e1_0f(0).to_vec()),
            ("D1_00_cmd10", encode_d1_00().to_vec()),
        ];
        for (name, logical) in e1s {
            let before = read_pos(&mut sess, "pre-e1");
            let rx = sess.exchange_logical(&logical, 0).unwrap_or_default();
            sess.drain_rx();
            let after = read_pos(&mut sess, "post-e1");
            log_row(
                name,
                &logical,
                XOR_KEY_DEFAULT,
                &rx,
                before.as_ref(),
                after.as_ref(),
                &ce_note(&mut sess),
            );
            std::thread::sleep(Duration::from_millis(120));
        }
    }

    // --- Cmd 7 tiny: abs vs rel (X-only 0x82 +1000 twice) ---
    if env_skip("SKIP_CMD7") {
        println!("SKIP cmd7");
    } else {
        println!("--- cmd7 0x82/+1000 twice (rel if both move); 0x83 Y-only ±1 ---");
        let start = read_pos(&mut sess, "cmd7-start").unwrap_or(p0);
        for i in 1..=2 {
            let logical = encode_cmd7_xy(1000, 0);
            let before = read_pos(&mut sess, "pre-82");
            let rx = sess.cmd7_xy(1000, 0).unwrap_or_default();
            std::thread::sleep(Duration::from_millis(400));
            let after = read_pos(&mut sess, "post-82");
            log_row(
                &format!("cmd7_0x82_n{i}"),
                &logical,
                XOR_KEY_DEFAULT,
                &rx,
                before.as_ref(),
                after.as_ref(),
                "X-only +1000 raw",
            );
        }
        if let Some(now) = read_pos(&mut sess, "cmd7-mid") {
            let back = start.x - now.x;
            if back != 0 {
                let _ = sess.step_x_um(back);
                let _ = read_pos(&mut sess, "cmd7-undo-x");
            }
        }
        for &dy in &[-1i32, 1] {
            let logical = encode_cmd7_xy(0, dy);
            let before = read_pos(&mut sess, "pre-83");
            let rx = sess.cmd7_xy(0, dy).unwrap_or_default();
            std::thread::sleep(Duration::from_millis(350));
            let after = read_pos(&mut sess, "post-83");
            log_row(
                &format!("cmd7_0x83_dy{dy}"),
                &logical,
                XOR_KEY_DEFAULT,
                &rx,
                before.as_ref(),
                after.as_ref(),
                "Y-only raw",
            );
        }
    }

    // --- D5 field meaning: small rel XY speeds=0 ---
    println!("--- D5 rel XY speeds=0 field1=ΔX field3=ΔY (+300 µm then undo) ---");
    {
        let before = read_pos(&mut sess, "pre-d5");
        let rx = sess.d5_rel_xy_um(300, 0).unwrap_or_default();
        std::thread::sleep(Duration::from_millis(400));
        let after = read_pos(&mut sess, "post-d5-x");
        log_row(
            "D5_rel_dx300",
            &encode_cmd9_d5_rel_xy(300, 0),
            XOR_KEY_DEFAULT,
            &rx,
            before.as_ref(),
            after.as_ref(),
            "field1=+300",
        );
        if let (Some(a), Some(b)) = (before.as_ref(), after.as_ref()) {
            let _ = sess.d5_rel_xy_um(a.x - b.x, 0);
        }
        let before = read_pos(&mut sess, "pre-d5y");
        let rx = sess.d5_rel_xy_um(0, 300).unwrap_or_default();
        std::thread::sleep(Duration::from_millis(400));
        let after = read_pos(&mut sess, "post-d5-y");
        log_row(
            "D5_rel_dy300",
            &encode_cmd9_d5_rel_xy(0, 300),
            XOR_KEY_DEFAULT,
            &rx,
            before.as_ref(),
            after.as_ref(),
            "field3=+300",
        );
        if let (Some(a), Some(b)) = (before.as_ref(), after.as_ref()) {
            let _ = sess.d5_rel_xy_um(0, a.y - b.y);
        }
    }

    // --- XOR 0x63 vs 0xAA ---
    if env_skip("SKIP_XOR_AA") {
        println!("SKIP XOR AA");
    } else {
        println!("--- XOR live 0x63 vs 0xAA (D1 12 only; restore 0x63) ---");
        sess.set_xor_key(XOR_KEY_ALT);
        let rx = sess
            .exchange_logical(&encode_read_position(), 12)
            .unwrap_or_default();
        log_row(
            "XOR_AA_D1_12",
            &encode_read_position(),
            XOR_KEY_ALT,
            &rx,
            None,
            None,
            "expect fail/garbage vs 0x63",
        );
        sess.set_xor_key(XOR_KEY_DEFAULT);
        match sess.read_position_retries(4) {
            Ok(p) => println!(
                "  restored XOR 0x63 D1 12 OK X={:.3} Y={:.3}",
                mm(&p).0,
                mm(&p).1
            ),
            Err(e) => println!("  FAIL restore 0x63 position: {e}"),
        }
    }

    // --- $X / 0x4D 复位 TX (alarm-clear still IRL) ---
    println!("--- 0x4D/D6 soft reset TX (alarm-clear needs panel alarm IRL) ---");
    {
        let before = read_pos(&mut sess, "pre-4d");
        let ce_b = ce_note(&mut sess);
        match sess.soft_reset() {
            Ok(()) => {
                std::thread::sleep(Duration::from_millis(400));
                let after = read_pos(&mut sess, "post-4d");
                log_row(
                    "D6_soft_reset",
                    &encode_soft_reset(),
                    XOR_KEY_DEFAULT,
                    &[],
                    before.as_ref(),
                    after.as_ref(),
                    &format!("before {ce_b} after {}", ce_note(&mut sess)),
                );
            }
            Err(e) => println!("FAIL soft_reset: {e}"),
        }
    }

    // --- SPR during laser-off motion (0x2C abs, not a cut) ---
    if env_skip("SKIP_SPR") {
        println!("SKIP SPR-during-move");
    } else {
        println!("--- D1 01/02/03 during laser-off 0x2C abs move ---");
        let origin = read_pos(&mut sess, "spr-origin").unwrap_or(p0);
        let target_x = origin.x + 15_000;
        let target_y = origin.y;
        println!(
            "  0x2C abs → X={:.3} (from {:.3})",
            target_x as f64 / 1000.0,
            origin.x as f64 / 1000.0
        );
        match sess.cmd_0x2c(0, 40, true, target_x, target_y) {
            Ok(rx) => println!("  0x2C TX rx {} {}", rx.len(), hx(&rx)),
            Err(e) => println!("  FAIL 0x2C: {e}"),
        }
        std::thread::sleep(Duration::from_millis(80));
        let p_move = read_pos(&mut sess, "spr-moving");
        match sess.job_pause() {
            Ok(()) => println!("  pause D1 02 sent"),
            Err(e) => println!("  FAIL pause: {e}"),
        }
        let post_pause = read_pos(&mut sess, "post-pause");
        log_row(
            "D1_02_pause_mid_2c",
            &encode_job_pause(),
            XOR_KEY_DEFAULT,
            &[],
            p_move.as_ref(),
            post_pause.as_ref(),
            &ce_note(&mut sess),
        );
        let a = read_pos(&mut sess, "pause-a");
        std::thread::sleep(Duration::from_millis(400));
        let b = read_pos(&mut sess, "pause-b");
        if let (Some(ref pa), Some(ref pb)) = (a.as_ref(), b.as_ref()) {
            println!(
                "  pause-hold Δ {} µm over 400ms (0 ≈ DSP paused)",
                (pb.x - pa.x).abs() + (pb.y - pa.y).abs()
            );
        }
        match sess.job_resume() {
            Ok(()) => println!("  resume D1 03 sent"),
            Err(e) => println!("  FAIL resume: {e}"),
        }
        let post_resume = read_pos(&mut sess, "post-resume");
        log_row(
            "D1_03_resume",
            &encode_job_resume(),
            XOR_KEY_DEFAULT,
            &[],
            b.as_ref(),
            post_resume.as_ref(),
            &ce_note(&mut sess),
        );
        std::thread::sleep(Duration::from_millis(200));
        let pre_stop = read_pos(&mut sess, "pre-stop-row");
        match sess.job_stop() {
            Ok(()) => println!("  stop D1 01 sent"),
            Err(e) => println!("  FAIL stop: {e}"),
        }
        std::thread::sleep(Duration::from_millis(300));
        let post_stop = read_pos(&mut sess, "post-stop");
        log_row(
            "D1_01_stop_mid",
            &encode_job_stop(),
            XOR_KEY_DEFAULT,
            &[],
            pre_stop.as_ref(),
            post_stop.as_ref(),
            &ce_note(&mut sess),
        );
        if let Some(now) = read_pos(&mut sess, "spr-restore") {
            let _ = sess.cmd_0x2c(0, 80, true, origin.x, origin.y);
            std::thread::sleep(Duration::from_millis(800));
            let _ = sess.job_stop();
            let _ = now;
        }
    }

    // --- S=0 .out + Start-tail (no tube) ---
    if env_skip("SKIP_JOB") {
        println!("SKIP job start-tail");
    } else {
        println!("--- S=0 SMOKE.out + E1 04 D1 00 (no cut power) ---");
        match build_centred_job_out("SMOKEOP", 10.0, 10.0) {
            Ok(out) => {
                println!("  .out {} bytes (sanitized c0=0)", out.len());
                let before = read_pos(&mut sess, "pre-job");
                match sess.send_out_file_ex(&out, true, None) {
                    Ok(()) => println!("  TX .out + start tail"),
                    Err(e) => println!("  FAIL job: {e}"),
                }
                let post_job = read_pos(&mut sess, "post-job-immed");
                log_row(
                    "E1_04_D1_00_after_out",
                    &encode_e1_04_d1_00(),
                    XOR_KEY_DEFAULT,
                    &[],
                    before.as_ref(),
                    post_job.as_ref(),
                    "start-tail; watch MPos 2s",
                );
                let p1 = read_pos(&mut sess, "job-t0");
                std::thread::sleep(Duration::from_millis(800));
                let p2 = read_pos(&mut sess, "job-t800");
                std::thread::sleep(Duration::from_millis(800));
                let p3 = read_pos(&mut sess, "job-t1600");
                if let (Some(a), Some(c)) = (p1.as_ref(), p3.as_ref()) {
                    println!(
                        "  DSP motion over ~1.6s dx={} dy={} um (any Δ = tail ran geometry)",
                        c.x - a.x,
                        c.y - a.y
                    );
                }
                let _ = p2;
                let _ = sess.job_stop();
                println!("  LCD: check file SMOKEOP listed? (IRL)");
            }
            Err(e) => println!("FAIL build .out: {e}"),
        }
    }

    let end = read_pos(&mut sess, "end").unwrap_or(p0);
    let _ = sess.disconnect();
    println!(
        "=== DONE end X={:.3} Y={:.3}  (LCD changes are IRL-only) ===",
        mm(&end).0,
        mm(&end).1
    );
}
