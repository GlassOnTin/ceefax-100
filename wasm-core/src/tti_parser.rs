//! VBIT2 `.tti` parser implementing `TTXLine` 7-bit escape decoding and carousel subpages.

use crate::t42_hamming::decode_vbit2_triplet_row;

pub const COLS: usize = 40;
pub const ROWS: usize = 25;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TtiSubpage {
    pub subcode: String,
    pub page_status: u16,
    pub cycle_seconds: u8,
    pub cycle_timed: bool,
    pub region: u8,
    pub fastext: [u16; 6],
    /// 25 rows x 40 bytes (7-bit teletext codes 0x00..=0x7F).
    pub rows: Vec<[u8; COLS]>,
    /// Optional Level 2.5 `OL,26` enhancement triplets (in sequential DC order).
    pub x26_triplets: Vec<u32>,
    /// Optional Level 2.5 `OL,28` `(dc, [u32; 13])` packets (`dc = 0` or `4`).
    pub x28_packets: Vec<(u8, [u32; 13])>,
}

impl Default for TtiSubpage {
    fn default() -> Self {
        Self {
            subcode: "0000".to_string(),
            page_status: 0x8000,
            cycle_seconds: 18,
            cycle_timed: true,
            region: 0,
            fastext: [0x100, 0x302, 0x401, 0x550, 0x8FF, 0x100],
            rows: vec![[0x20; COLS]; ROWS],
            x26_triplets: Vec::new(),
            x28_packets: Vec::new(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TtiDocument {
    pub page_number: u16,
    pub description: String,
    pub subpages: Vec<TtiSubpage>,
}

/// Decode a `.tti` `OL,<row>,<payload>` string into 40 7-bit teletext bytes.
/// Matches VBIT2 `TTXLine::TTXLine(std::string const&)` semantics.
pub fn decode_ol_payload(payload: &str) -> Result<[u8; COLS], String> {
    let bytes = payload.as_bytes();
    let mut row = [0x20u8; COLS];
    let mut i = 0usize;
    let mut col = 0usize;

    while i < bytes.len() && col < COLS {
        let b = bytes[i];
        if b == 0x1B {
            if i + 1 >= bytes.len() {
                return Err("Dangling ESC (0x1B) at end of OL payload".to_string());
            }
            let nxt = bytes[i + 1];
            if !(0x40..=0x5F).contains(&nxt) {
                return Err(format!(
                    "Invalid ESC follower 0x{nxt:02X} at byte {}",
                    i + 1
                ));
            }
            row[col] = nxt & 0x3F;
            col += 1;
            i += 2;
        } else if b < 0x20 {
            break;
        } else if b > 0x7F {
            return Err(format!("Non-7-bit byte 0x{b:02X} in OL payload"));
        } else {
            row[col] = b & 0x7F;
            col += 1;
            i += 1;
        }
    }

    // Ensure no extra trailing teletext cells beyond column 39 (ignore CR/LF)
    if i < bytes.len() && bytes[i] >= 0x20 {
        return Err(format!(
            "OL payload exceeds {COLS} decoded columns (trailing byte at offset {i})"
        ));
    }

    Ok(row)
}

/// Encode 40 7-bit teletext bytes into a VBIT2 `.tti` `OL` payload string.
pub fn encode_ol_payload(row: &[u8; COLS]) -> String {
    let mut out = String::with_capacity(COLS + 8);
    for &b in row {
        let c = b & 0x7F;
        if c < 0x20 {
            out.push('\x1b');
            out.push((c + 0x40) as char);
        } else {
            out.push(c as char);
        }
    }
    out
}

pub fn parse_tti(content: &str) -> Result<TtiDocument, String> {
    let mut description = String::new();
    let mut page_number: Option<u16> = None;
    let mut subpages: Vec<TtiSubpage> = Vec::new();

    let mut default_ct: u8 = 18;
    let mut default_timed = true;
    let mut default_ps: u16 = 0x8000;
    let mut default_re: u8 = 0;

    for (line_idx, raw_line) in content.lines().enumerate() {
        let line = raw_line.trim_end_matches('\r');
        if line.is_empty() {
            continue;
        }
        let Some((cmd, rest)) = line.split_once(',') else {
            return Err(format!("Line {}: missing comma in directive {line:?}", line_idx + 1));
        };

        match cmd {
            "DE" => description = rest.to_string(),
            "DS" | "SP" | "MS" | "RD" | "PF" => {}
            "CT" => {
                let mut parts = rest.split(',');
                let secs_str = parts.next().unwrap_or("18");
                let mode_str = parts.next().unwrap_or("T");
                let secs = secs_str
                    .parse::<u16>()
                    .map_err(|_| format!("Line {}: invalid CT seconds {secs_str:?}", line_idx + 1))?
                    .clamp(1, 255) as u8;
                let timed = mode_str.starts_with('T');
                default_ct = secs;
                default_timed = timed;
                if let Some(sub) = subpages.last_mut() {
                    sub.cycle_seconds = secs;
                    sub.cycle_timed = timed;
                }
            }
            "PN" => {
                if rest.len() < 3 {
                    return Err(format!("Line {}: invalid PN {rest:?}", line_idx + 1));
                }
                let p_hex = &rest[..3];
                let p_num = u16::from_str_radix(p_hex, 16)
                    .map_err(|_| format!("Line {}: invalid hex page in PN {rest:?}", line_idx + 1))?;
                if page_number.is_none() {
                    page_number = Some(p_num);
                }
                let mut sub = TtiSubpage::default();
                sub.cycle_seconds = default_ct;
                sub.cycle_timed = default_timed;
                sub.page_status = default_ps;
                sub.region = default_re;
                subpages.push(sub);
            }
            "SC" => {
                let Some(sub) = subpages.last_mut() else {
                    return Err(format!("Line {}: SC before PN", line_idx + 1));
                };
                sub.subcode = format!("{:0>4}", rest.trim().to_uppercase());
            }
            "PS" => {
                let ps = u16::from_str_radix(rest.trim(), 16)
                    .map_err(|_| format!("Line {}: invalid PS hex {rest:?}", line_idx + 1))?;
                default_ps = ps;
                if let Some(sub) = subpages.last_mut() {
                    sub.page_status = ps;
                }
            }
            "RE" => {
                let re = u8::from_str_radix(rest.trim(), 16)
                    .map_err(|_| format!("Line {}: invalid RE hex {rest:?}", line_idx + 1))?;
                default_re = re;
                if let Some(sub) = subpages.last_mut() {
                    sub.region = re;
                }
            }
            "OL" => {
                let Some(sub) = subpages.last_mut() else {
                    return Err(format!("Line {}: OL before PN", line_idx + 1));
                };
                let Some((row_str, payload)) = rest.split_once(',') else {
                    return Err(format!("Line {}: malformed OL {line:?}", line_idx + 1));
                };
                let row_num = row_str
                    .parse::<usize>()
                    .map_err(|_| format!("Line {}: invalid OL row {row_str:?}", line_idx + 1))?;
                if row_num < ROWS {
                    sub.rows[row_num] = decode_ol_payload(payload)
                        .map_err(|e| format!("Line {} (OL,{row_num}): {e}", line_idx + 1))?;
                } else if row_num == 26 {
                    let raw40 = decode_ol_payload(payload)
                        .map_err(|e| format!("Line {} (OL,26): {e}", line_idx + 1))?;
                    let (_dc, triplets) = decode_vbit2_triplet_row(&raw40);
                    sub.x26_triplets.extend_from_slice(&triplets);
                } else if row_num == 28 {
                    let raw40 = decode_ol_payload(payload)
                        .map_err(|e| format!("Line {} (OL,28): {e}", line_idx + 1))?;
                    let (dc, triplets) = decode_vbit2_triplet_row(&raw40);
                    sub.x28_packets.push((dc, triplets));
                }
            }
            "FL" => {
                let Some(sub) = subpages.last_mut() else {
                    return Err(format!("Line {}: FL before PN", line_idx + 1));
                };
                let parts: Vec<&str> = rest.split(',').collect();
                if parts.len() != 6 {
                    return Err(format!(
                        "Line {}: FL requires 6 hex page links, got {}",
                        line_idx + 1,
                        parts.len()
                    ));
                }
                for (i, p) in parts.iter().enumerate() {
                    sub.fastext[i] = u16::from_str_radix(p.trim(), 16).map_err(|_| {
                        format!("Line {}: invalid Fastext hex {p:?}", line_idx + 1)
                    })?;
                }
            }
            other => {
                return Err(format!("Line {}: unsupported directive {other:?}", line_idx + 1));
            }
        }
    }

    let Some(pn) = page_number else {
        return Err("TTI file contains no PN directive".to_string());
    };
    if subpages.is_empty() {
        return Err("TTI file contains no subpages".to_string());
    }

    Ok(TtiDocument {
        page_number: pn,
        description,
        subpages,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn decodes_vbit2_escapes_and_pads_to_40() {
        let payload = "\x1bCNEWS\x1bG101";
        let row = decode_ol_payload(payload).unwrap();
        assert_eq!(row[0], 0x03); // Alpha Yellow
        assert_eq!(&row[1..5], b"NEWS");
        assert_eq!(row[5], 0x07); // Alpha White
        assert_eq!(&row[6..9], b"101");
        assert_eq!(row[9], 0x20);
        assert_eq!(row[39], 0x20);
    }

    #[test]
    fn rejects_over_40_columns() {
        let over = format!("\x1bC{}", "A".repeat(40));
        assert!(decode_ol_payload(&over).is_err());
    }
}
