//! Client-side `.tti` compiler for Chrome Built-in AI (`LanguageModel`) and live feeds.
//!
//! Accepts structured JSON payloads constrained by JSON Schema in the browser and
//! packages them into strict 40-column VBIT2 `.tti` pages with zero server dependency.

use crate::tti_parser::{decode_ol_payload, encode_ol_payload, parse_tti, COLS};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct LiveNewsPayload {
    pub page_number: u16,
    pub category: String,
    pub headline: String,
    pub paragraphs: Vec<String>,
    #[serde(default)]
    pub fastext: Option<[u16; 4]>,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct LiveWeatherPayload {
    pub inverness: i16,
    #[serde(default)]
    pub aberdeen: Option<i16>,
    pub edinburgh: i16,
    pub belfast: i16,
    #[serde(default)]
    pub newcastle: Option<i16>,
    pub manchester: i16,
    #[serde(default)]
    pub stafford: Option<i16>,
    #[serde(default)]
    pub cambridge: Option<i16>,
    pub cardiff: i16,
    pub london: i16,
    #[serde(default)]
    pub exeter: Option<i16>,
    #[serde(default)]
    pub min_inverness: Option<i16>,
    #[serde(default)]
    pub min_aberdeen: Option<i16>,
    #[serde(default)]
    pub min_edinburgh: Option<i16>,
    #[serde(default)]
    pub min_belfast: Option<i16>,
    #[serde(default)]
    pub min_newcastle: Option<i16>,
    #[serde(default)]
    pub min_manchester: Option<i16>,
    #[serde(default)]
    pub min_stafford: Option<i16>,
    #[serde(default)]
    pub min_cambridge: Option<i16>,
    #[serde(default)]
    pub min_cardiff: Option<i16>,
    #[serde(default)]
    pub min_london: Option<i16>,
    #[serde(default)]
    pub min_exeter: Option<i16>,
    #[serde(default)]
    pub wind_kmh: Option<u16>,
    pub summary: String,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct LiveScoreItem {
    pub competition: String,
    pub home: String,
    pub away: String,
    pub score: String,
    pub status: String,
    pub scorers: String,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct LiveFxPayload {
    pub date: String,
    pub usd: f64,
    pub eur: f64,
    pub jpy: f64,
    pub chf: f64,
    pub aud: f64,
    pub cad: f64,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct HoroscopeSignEntry {
    pub sign: String,
    pub dates: String,
    pub prediction: String,
    pub lucky_page: u16,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct LiveHoroscopePayload {
    pub date_label: String,
    pub signs: Vec<HoroscopeSignEntry>,
}

fn sanitize_uk_ascii(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    for ch in input.chars() {
        match ch {
            '\u{00A3}' => out.push('#'), // £ -> 0x23 UK G0
            '\u{00BD}' => out.push('\\'),
            '\u{00BC}' => out.push('{'),
            '\u{00BE}' => out.push('}'),
            '\u{00F7}' => out.push('~'),
            '\u{2014}' | '\u{2013}' => out.push('-'),
            '\u{2018}' | '\u{2019}' => out.push('\''),
            '\u{201C}' | '\u{201D}' => out.push('"'),
            c if (' '..='~').contains(&c) => out.push(c),
            c if c.is_whitespace() => out.push(' '),
            _ => {} // Strip emojis / non-Teletext glyphs safely in live mode
        }
    }
    out
}

pub fn wrap_words_38(text: &str, max_width: usize) -> Vec<String> {
    let clean = sanitize_uk_ascii(text);
    let mut lines: Vec<String> = Vec::new();
    let mut current = String::new();

    for raw_word in clean.split_whitespace() {
        let mut word = raw_word;
        while word.len() > max_width {
            if !current.is_empty() {
                lines.push(std::mem::take(&mut current));
            }
            lines.push(word[..max_width].to_string());
            word = &word[max_width..];
        }
        if current.is_empty() {
            current.push_str(word);
        } else if current.len() + 1 + word.len() <= max_width {
            current.push(' ');
            current.push_str(word);
        } else {
            lines.push(std::mem::take(&mut current));
            current.push_str(word);
        }
    }
    if !current.is_empty() {
        lines.push(current);
    }
    lines
}

fn make_row_with_colour(colour_code: u8, text: &str) -> String {
    let mut row = [0x20u8; COLS];
    row[0] = colour_code & 0x1F;
    let clean = sanitize_uk_ascii(text);
    for (i, b) in clean.bytes().take(COLS - 1).enumerate() {
        row[1 + i] = b & 0x7F;
    }
    encode_ol_payload(&row)
}

fn make_banner_row(bg: u8, fg: u8, text: &str) -> String {
    let mut row = [0x20u8; COLS];
    row[0] = bg & 0x07;
    row[1] = 0x1D; // New Background
    row[2] = fg & 0x07;
    let clean = sanitize_uk_ascii(text);
    for (i, b) in clean.bytes().take(COLS - 3).enumerate() {
        row[3 + i] = b & 0x7F;
    }
    encode_ol_payload(&row)
}

fn make_fastext_row(r: &str, g: &str, y: &str, c: &str) -> String {
    let specs: [(u8, &str, usize); 4] = [(1, r, 8), (2, g, 9), (3, y, 9), (6, c, 10)];
    let mut row = [0x20u8; COLS];
    let mut pos = 0usize;
    for (code, label, width) in specs {
        row[pos] = code;
        pos += 1;
        let clean = sanitize_uk_ascii(label);
        for (i, b) in clean.bytes().take(width).enumerate() {
            row[pos + i] = b & 0x7F;
        }
        pos += width;
    }
    encode_ol_payload(&row)
}

/// Compile a `LiveNewsPayload` JSON string into a complete VBIT2 `.tti` news page.
pub fn generate_news_tti_from_json(json_str: &str) -> Result<String, String> {
    let payload: LiveNewsPayload =
        serde_json::from_str(json_str).map_err(|e| format!("Invalid news JSON: {e}"))?;
    let p_hex = format!("{:03X}", payload.page_number.clamp(0x100, 0x8FE));
    let ft = payload.fastext.unwrap_or([0x101, 0x302, 0x401, 0x100]);

    let mut lines: Vec<String> = vec![
        format!("DE,Live AI News - {}", sanitize_uk_ascii(&payload.category)),
        "DS,chrome-local-ai".to_string(),
        format!("SP,P{p_hex}.tti"),
        format!("PN,{p_hex}00"),
        "SC,0000".to_string(),
        "PS,8000".to_string(),
        "CT,18,T".to_string(),
        "RE,0".to_string(),
        format!("OL,0,  P{p_hex}  CEEFAX 1 {p_hex} Sun 06 Dec\x1bC16:05/42"),
        // BBC News 3-row masthead + category bar
        "OL,1,\x1bWj#3kj#3kj#3k\x1bT\x1b]\x1bS   |h4h4|,|h<<|h<$    ".to_string(),
        "OL,2,\x1bWj $kj $kj 'k\x1bT\x1b]\x1bS   \x7fj7k5\x7fp\x7fj55\x7fjw1    ".to_string(),
        "OL,3,\x1bW\"###\"###\"###\x1bT//////-.-.,,,-..,-,.//////".to_string(),
    ];

    // Double-height headline on Row 4 (max 38 uppercase chars; Row 5 left blank)
    let hl_lines = wrap_words_38(&payload.headline.to_uppercase(), 37);
    let lead_hl = hl_lines.first().cloned().unwrap_or_else(|| "LATEST BULLETIN".to_string());
    let mut r4 = [0x20u8; COLS];
    r4[0] = 0x03; // Yellow
    r4[1] = 0x0D; // Double Height
    for (i, b) in lead_hl.bytes().take(38).enumerate() {
        r4[2 + i] = b;
    }
    lines.push(format!("OL,4,{}", encode_ol_payload(&r4)));
    lines.push(format!("OL,5,{}", " ".repeat(COLS)));

    let mut cur_row = 7usize;
    for (p_idx, para) in payload.paragraphs.iter().take(3).enumerate() {
        let colour = if p_idx == 0 { 0x07 } else { 0x06 }; // White lead para, Cyan follow-ups
        for wrapped in wrap_words_38(para, 38) {
            if cur_row >= 22 {
                break;
            }
            lines.push(format!("OL,{cur_row},{}", make_row_with_colour(colour, &wrapped)));
            cur_row += 1;
        }
        if cur_row < 22 {
            lines.push(format!("OL,{cur_row},{}", " ".repeat(COLS)));
            cur_row += 1;
        }
    }

    lines.push(format!(
        "OL,22,{}",
        make_banner_row(4, 3, &format!("{}   ON-DEVICE GEMINI NANO", payload.category.to_uppercase()))
    ));
    lines.push(format!(
        "OL,23,{}",
        make_banner_row(4, 7, "CEEFAX LOCAL AI   ZERO CLOUD API KEY")
    ));
    lines.push(format!(
        "OL,24,{}",
        make_fastext_row("News", "Football", "Weather", "Main Index")
    ));
    lines.push(format!(
        "FL,{:03X},{:03X},{:03X},{:03X},8FF,100",
        ft[0], ft[1], ft[2], ft[3]
    ));

    let out = lines.join("\n") + "\n";
    parse_tti(&out)?;
    Ok(out)
}

/// Patch the 11 fixed UK regional temperature coordinates across Subpage 1 (Day)
/// and optional Subpage 2 (Night) on `P401.tti`, plus North Atlantic range/wind telemetry.
pub fn inject_weather_into_p401(template_tti: &str, json_str: &str) -> Result<String, String> {
    let w: LiveWeatherPayload =
        serde_json::from_str(json_str).map_err(|e| format!("Invalid weather JSON: {e}"))?;

    let ab = w.aberdeen.unwrap_or((w.inverness + w.edinburgh) / 2);
    let ne = w.newcastle.unwrap_or((w.edinburgh + w.manchester) / 2);
    let st = w.stafford.unwrap_or((w.manchester + w.cardiff) / 2);
    let ca = w.cambridge.unwrap_or((w.manchester + w.london) / 2);
    let ex = w.exeter.unwrap_or(w.cardiff);

    let day_slots: [(usize, usize, i16); 11] = [
        (3, 18, w.inverness),
        (6, 19, ab),
        (9, 20, w.edinburgh),
        (11, 11, w.belfast),
        (11, 21, ne),
        (14, 24, w.manchester),
        (16, 22, st),
        (17, 27, ca),
        (18, 21, w.cardiff),
        (20, 26, w.london),
        (21, 18, ex),
    ];
    let night_slots: [(usize, usize, i16); 11] = [
        (3, 18, w.min_inverness.unwrap_or(w.inverness - 3)),
        (6, 19, w.min_aberdeen.unwrap_or(ab - 3)),
        (9, 20, w.min_edinburgh.unwrap_or(w.edinburgh - 3)),
        (11, 11, w.min_belfast.unwrap_or(w.belfast - 2)),
        (11, 21, w.min_newcastle.unwrap_or(ne - 3)),
        (14, 24, w.min_manchester.unwrap_or(w.manchester - 3)),
        (16, 22, w.min_stafford.unwrap_or(st - 3)),
        (17, 27, w.min_cambridge.unwrap_or(ca - 3)),
        (18, 21, w.min_cardiff.unwrap_or(w.cardiff - 2)),
        (20, 26, w.min_london.unwrap_or(w.london - 3)),
        (21, 18, w.min_exeter.unwrap_or(ex - 2)),
    ];

    let day_lo = day_slots.iter().map(|s| s.2).min().unwrap_or(0).clamp(-9, 99);
    let day_hi = day_slots.iter().map(|s| s.2).max().unwrap_or(10).clamp(-9, 99);
    let night_lo = night_slots.iter().map(|s| s.2).min().unwrap_or(0).clamp(-9, 99);
    let night_hi = night_slots.iter().map(|s| s.2).max().unwrap_or(10).clamp(-9, 99);

    let mut subpage_counter = 0usize;
    let mut out_lines: Vec<String> = Vec::new();
    for raw_line in template_tti.lines() {
        let line = raw_line.trim_end_matches('\r');
        if line.starts_with("PN,") {
            subpage_counter += 1;
        }
        let is_night = subpage_counter >= 2;
        let active_slots = if is_night { &night_slots } else { &day_slots };

        if let Some(rest) = line.strip_prefix("OL,") {
            if let Some((row_str, payload)) = rest.split_once(',') {
                if let Ok(row_num) = row_str.parse::<usize>() {
                    if row_num == 1 && !is_night && !w.summary.trim().is_empty() {
                        let clean_sum = sanitize_uk_ascii(&w.summary);
                        let banner = if clean_sum.len() <= 37 {
                            clean_sum
                        } else {
                            clean_sum.chars().take(37).collect()
                        };
                        out_lines.push(format!("OL,1,{}", make_banner_row(4, 3, &banner)));
                        continue;
                    }
                    let matching: Vec<(usize, i16)> = active_slots
                        .iter()
                        .filter(|(r, _, _)| *r == row_num)
                        .map(|(_, c, t)| (*c, *t))
                        .collect();
                    if !matching.is_empty() || row_num == 3 || (row_num == 4 && w.wind_kmh.is_some()) {
                        let mut cells = decode_ol_payload(payload)?;
                        if row_num == 3 && cells[0] == 0x07 {
                            let (lo, hi) = if is_night {
                                (night_lo, night_hi)
                            } else {
                                (day_lo, day_hi)
                            };
                            let span = format!("{:<10}", format!("{lo}C TO {hi}C"));
                            for (i, b) in span.bytes().take(10).enumerate() {
                                cells[1 + i] = b;
                            }
                        }
                        if row_num == 4 && cells[0] == 0x06 {
                            if let Some(wk) = w.wind_kmh {
                                let w_str = format!("{:<10}", format!("WIND {}KMH", wk.min(199)));
                                for (i, b) in w_str.bytes().take(10).enumerate() {
                                    cells[1 + i] = b;
                                }
                            }
                        }
                        for (col, temp) in matching {
                            let clamped = temp.clamp(-9, 99);
                            let s = format!("{clamped:2}");
                            let sb = s.as_bytes();
                            cells[col] = sb[0];
                            cells[col + 1] = sb[1];
                        }
                        out_lines.push(format!("OL,{row_num},{}", encode_ol_payload(&cells)));
                        continue;
                    }
                }
            }
        }
        out_lines.push(line.to_string());
    }

    let rendered = out_lines.join("\n") + "\n";
    parse_tti(&rendered)?;
    Ok(rendered)
}

/// Compile live ESPN scoreboard matches JSON into `P316.tti` multi-subpage scoreboard.
pub fn generate_scores_tti_from_json(json_str: &str) -> Result<String, String> {
    let matches: Vec<LiveScoreItem> =
        serde_json::from_str(json_str).map_err(|e| format!("Invalid scores JSON: {e}"))?;
    if matches.is_empty() {
        return Err("Empty matches array".to_string());
    }

    let mut lines: Vec<String> = vec![
        "DE,Live Football Scoreboard".to_string(),
        "DS,browser-live".to_string(),
        "SP,P316.tti".to_string(),
    ];
    let divider = format!("\x1bR\x1bZ{}", ",".repeat(38));
    let chunks: Vec<&[LiveScoreItem]> = matches.chunks(5).take(3).collect();
    let total = chunks.len();

    for (idx, chunk) in chunks.iter().enumerate() {
        let sub_i = idx + 1;
        let ss = if total == 1 { 0 } else { sub_i };
        let sc = if total == 1 {
            "0000".to_string()
        } else {
            format!("000{sub_i}")
        };
        lines.push(format!("PN,316{ss:02}"));
        lines.push(format!("SC,{sc}"));
        lines.push("PS,8000".to_string());
        lines.push("CT,15,T".to_string());
        lines.push("RE,0".to_string());
        lines.push("OL,0,  P316  CEEFAX 1 316 Sun 06 Dec\x1bC16:05/42".to_string());
        lines.push("OL,1,\x1bWj#3kj#3kj#3k\x1bT\x1b]\x1bR h<h<|h<|(|$|l4|l4| |   ".to_string());
        lines.push("OL,2,\x1bWj $kj $kj 'k\x1bT\x1b]\x1bR j7ju\x7fju\x7f \x7f \x7f{4\x7fk5\x7f0\x7f0  ".to_string());
        lines.push("OL,3,\x1bW\"###\"###\"###\x1bT///-.-,,-,,/,/,,.,-.,.,.//".to_string());
        lines.push(format!(
            "OL,4,{}",
            make_row_with_colour(
                0x03,
                &format!("{:<32} {sub_i}/{total}", sanitize_uk_ascii(&chunk[0].competition))
            )
        ));
        lines.push(format!("OL,5,{divider}"));

        let mut r = 6usize;
        for m in *chunk {
            if r >= 21 {
                break;
            }
            let main_line = format!(
                "{:<14} {:^5} {:<13} {:>4}",
                sanitize_uk_ascii(&m.home).chars().take(14).collect::<String>(),
                sanitize_uk_ascii(&m.score).chars().take(5).collect::<String>(),
                sanitize_uk_ascii(&m.away).chars().take(13).collect::<String>(),
                sanitize_uk_ascii(&m.status).chars().take(4).collect::<String>(),
            );
            lines.push(format!("OL,{r},{}", make_row_with_colour(0x07, &main_line)));
            r += 1;
            if !m.scorers.trim().is_empty() && r < 21 {
                lines.push(format!("OL,{r},{}", make_row_with_colour(0x06, &m.scorers)));
                r += 1;
            }
            if r < 21 {
                lines.push(format!("OL,{r},{}", " ".repeat(COLS)));
                r += 1;
            }
        }
        lines.push(format!(
            "OL,22,{}",
            make_banner_row(4, 3, "LEAGUE TABLES 324   POOLS CHECK 339")
        ));
        lines.push(format!(
            "OL,23,{}",
            make_banner_row(4, 7, "LIVE SCOREBOARD   HEADLINES 302")
        ));
        lines.push(format!(
            "OL,24,{}",
            make_fastext_row("Football", "Tables", "Pools", "Main Index")
        ));
        lines.push("FL,302,324,339,100,8FF,100".to_string());
    }

    let rendered = lines.join("\n") + "\n";
    parse_tti(&rendered)?;
    Ok(rendered)
}

/// Compile live Frankfurter GBP exchange rates JSON into `P220.tti`.
pub fn generate_fx_tti_from_json(json_str: &str) -> Result<String, String> {
    let fx: LiveFxPayload =
        serde_json::from_str(json_str).map_err(|e| format!("Invalid FX JSON: {e}"))?;
    let divider = format!("\x1bV\x1bZ{}", ",".repeat(38));
    let pairs: [(&str, &str, String); 6] = [
        ("USD", "US Dollar     ", format!("{:9.4}", fx.usd)),
        ("EUR", "Euro          ", format!("{:9.4}", fx.eur)),
        ("JPY", "Japanese Yen  ", format!("{:9.2}", fx.jpy)),
        ("CHF", "Swiss Franc   ", format!("{:9.4}", fx.chf)),
        ("AUD", "Australian Dol", format!("{:9.4}", fx.aud)),
        ("CAD", "Canadian Dol  ", format!("{:9.4}", fx.cad)),
    ];

    let mut lines: Vec<String> = vec![
        "DE,Sterling Exchange Rates (Live)".to_string(),
        "DS,browser-live".to_string(),
        "SP,P220.tti".to_string(),
        "PN,22000".to_string(),
        "SC,0000".to_string(),
        "PS,8000".to_string(),
        "CT,18,T".to_string(),
        "RE,0".to_string(),
        "OL,0,  P220  CEEFAX 1 220 Sun 06 Dec\x1bC16:05/42".to_string(),
        "OL,1,\x1bWj#3kj#3kj#3k\x1bT\x1b]\x1bVh<$|0|h4|h<$|h4|h<$|h<$ ".to_string(),
        "OL,2,\x1bWj $kj $kj 'k\x1bT\x1b]\x1bVjw\x7f)\x7fj55\x7fjw1\x7fj55\x7fjw\x7fjw1 ".to_string(),
        "OL,3,\x1bW\"###\"###\"###\x1bT///-.,/,-.,-.,-.,-.,-.,///".to_string(),
        format!(
            "OL,4,{}",
            make_row_with_colour(0x03, &format!("STERLING EXCHANGE RATES ({})", sanitize_uk_ascii(&fx.date)))
        ),
        format!(
            "OL,5,{}",
            make_row_with_colour(0x06, "CURRENCY         CODE   PER #1 STERLING")
        ),
        format!("OL,6,{divider}"),
    ];
    for (idx, (code, name, val_s)) in pairs.iter().enumerate() {
        let c = if idx % 2 == 0 { 0x07 } else { 0x06 };
        lines.push(format!(
            "OL,{},{}",
            7 + idx * 2,
            make_row_with_colour(c, &format!("{name}   {code}        {val_s}"))
        ));
    }
    lines.push(format!("OL,19,{divider}"));
    lines.push(format!(
        "OL,20,{}",
        make_row_with_colour(0x03, "Live ECB mid-market reference rates.")
    ));
    lines.push(format!(
        "OL,22,{}",
        make_banner_row(4, 3, "FINANCE INDEX 200   TRAVEL 430")
    ));
    lines.push(format!(
        "OL,23,{}",
        make_banner_row(4, 7, "HEADLINES 101   MAIN INDEX 100")
    ));
    lines.push(format!(
        "OL,24,{}",
        make_fastext_row("Finance", "Biz News", "Travel", "Main Index")
    ));
    lines.push("FL,200,201,430,100,8FF,100".to_string());

    let rendered = lines.join("\n") + "\n";
    parse_tti(&rendered)?;
    Ok(rendered)
}

/// Compile a `LiveHoroscopePayload` JSON string into a multi-subpage `P550.tti` carousel.
pub fn generate_horoscopes_tti_from_json(json_str: &str) -> Result<String, String> {
    let payload: LiveHoroscopePayload =
        serde_json::from_str(json_str).map_err(|e| format!("Invalid horoscope JSON: {e}"))?;
    if payload.signs.is_empty() {
        return Err("Horoscope payload must include at least one sign".to_string());
    }

    let total = payload.signs.len().min(12);
    let mut lines: Vec<String> = vec![
        "DE,Daily Horoscopes Carousel".to_string(),
        "DS,inserter".to_string(),
        "SP,P550.tti".to_string(),
    ];

    let divider = format!("\x1bU\x1bZ{}", ",".repeat(38));

    for (idx, item) in payload.signs.iter().take(total).enumerate() {
        let sub_idx = idx + 1;
        let bcd_sc = if total == 1 {
            "0000".to_string()
        } else {
            format!("00{}{}", sub_idx / 10, sub_idx % 10)
        };
        let ss = if total == 1 { 0 } else { sub_idx };

        lines.push(format!("PN,550{ss:02}"));
        lines.push(format!("SC,{bcd_sc}"));
        lines.push("PS,8000".to_string());
        lines.push("CT,18,T".to_string());
        lines.push("RE,0".to_string());
        lines.push("OL,0,  P550  CEEFAX 1 550 Sun 06 Dec\x1bC16:05/42".to_string());
        lines.push(format!(
            "OL,1,{}",
            make_banner_row(5, 3, &format!("CEEFAX MYSTIC STAR   {}", payload.date_label))
        ));
        lines.push(format!("OL,2,{divider}"));

        // Sign header in Double-Height Yellow on Row 4 (Row 5 blank)
        let mut r4 = [0x20u8; COLS];
        r4[0] = 0x03; // Yellow
        r4[1] = 0x0D; // Double Height
        let title = format!(
            "{} ({})",
            sanitize_uk_ascii(&item.sign).to_uppercase(),
            sanitize_uk_ascii(&item.dates)
        );
        for (i, b) in title.bytes().take(38).enumerate() {
            r4[2 + i] = b;
        }
        lines.push(format!("OL,4,{}", encode_ol_payload(&r4)));
        lines.push(format!("OL,5,{}", " ".repeat(COLS)));
        lines.push(format!("OL,6,{divider}"));

        let mut cur_row = 8usize;
        for wline in wrap_words_38(&item.prediction, 38) {
            if cur_row >= 18 {
                break;
            }
            lines.push(format!("OL,{cur_row},{}", make_row_with_colour(0x07, &wline)));
            cur_row += 1;
        }

        lines.push(format!(
            "OL,19,{}",
            make_row_with_colour(
                0x06,
                &format!("Lucky Ceefax page today: {:03X}", item.lucky_page.clamp(0x100, 0x888))
            )
        ));
        lines.push(format!(
            "OL,21,{}",
            make_row_with_colour(0x03, &format!("Zodiac carousel {sub_idx}/{total}"))
        ));
        lines.push(format!(
            "OL,23,{}",
            make_banner_row(5, 7, "ENTERTAINMENT 500   DAILY STARS 550")
        ));
        lines.push(format!(
            "OL,24,{}",
            make_fastext_row("News", "Football", "Weather", "Main Index")
        ));
        lines.push("FL,101,302,401,100,8FF,100".to_string());
    }

    let out = lines.join("\n") + "\n";
    parse_tti(&out)?;
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn generates_valid_news_tti_from_json() {
        let json = r#"{
            "page_number": 257,
            "category": "UK News",
            "headline": "Rail upgrade budget reaches £4bn milestone",
            "paragraphs": [
                "Engineers completed overnight signalling tests across northern junctions ahead of winter timetable changes.",
                "Ministers said the £4bn programme remains within its revised schedule."
            ]
        }"#;
        let tti = generate_news_tti_from_json(json).unwrap();
        let doc = parse_tti(&tti).unwrap();
        assert_eq!(doc.page_number, 0x101);
        assert_eq!(doc.subpages.len(), 1);
    }
}
