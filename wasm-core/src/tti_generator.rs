//! Client-side `.tti` compiler for Chrome Built-in AI (`LanguageModel`) and live feeds.
//!
//! Accepts structured JSON payloads constrained by JSON Schema in the browser and
//! packages them into strict 40-column VBIT2 `.tti` pages with zero server dependency.

use crate::tti_parser::{decode_ol_payload, encode_ol_payload, parse_tti, COLS, ROWS};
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

/// Last row a story page may print body copy on (rows 22-23 are footer banners).
const STORY_LAST_ROW: usize = 21;

/// Split copy into sentences at `.`, `!` or `?` followed by a space.
fn split_sentences(text: &str) -> Vec<&str> {
    let bytes = text.as_bytes();
    let mut out: Vec<&str> = Vec::new();
    let mut start = 0usize;
    for (i, &b) in bytes.iter().enumerate() {
        if matches!(b, b'.' | b'!' | b'?') && matches!(bytes.get(i + 1), None | Some(b' ')) {
            out.push(text[start..=i].trim());
            start = i + 1;
        }
    }
    if start < text.len() {
        out.push(text[start..].trim());
    }
    out.into_iter().filter(|s| !s.is_empty()).collect()
}

/// Wrap the leading whole sentences of `para` that fit in `rows_left` rows.
fn leading_sentences_lines(para: &str, rows_left: usize) -> Vec<String> {
    if rows_left == 0 {
        return Vec::new();
    }
    let clean = sanitize_uk_ascii(para);
    let mut fitted = String::new();
    for sentence in split_sentences(&clean) {
        let candidate = if fitted.is_empty() {
            sentence.to_string()
        } else {
            format!("{fitted} {sentence}")
        };
        if wrap_words_38(&candidate, COLS - 1).len() > rows_left {
            break;
        }
        fitted = candidate;
    }
    if fitted.is_empty() {
        Vec::new()
    } else {
        wrap_words_38(&fitted, COLS - 1)
    }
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

    // Single-height Yellow headline from Row 4 (39 columns, up to 3 rows), with
    // body copy on the next row: the same story layout as Python
    // `news.build_story_rows`. Double height is reserved for index pages.
    let mut cur_row = 4usize;
    for hl in wrap_words_38(&payload.headline.to_uppercase(), COLS - 1)
        .into_iter()
        .take(3)
    {
        lines.push(format!("OL,{cur_row},{}", make_row_with_colour(0x03, &hl)));
        cur_row += 1;
    }

    // Whole paragraphs in reading order down to Row 21: the lead paragraph is
    // White, the rest Cyan, one blank row between paragraphs. A paragraph that
    // will not fit whole is cut after its leading whole sentences.
    let mut colour = 0x07u8; // White
    let mut cut_tried = false;
    for para in &payload.paragraphs {
        let wrapped = wrap_words_38(para, COLS - 1);
        if wrapped.is_empty() {
            continue;
        }
        let gap = usize::from(colour != 0x07); // blank row after the lead paragraph
        if cur_row + gap + wrapped.len() > STORY_LAST_ROW + 1 {
            if !cut_tried {
                // The first paragraph that will not fit is cut after its leading
                // whole sentences, which ends the story in reading order.
                cut_tried = true;
                let tail = leading_sentences_lines(para, STORY_LAST_ROW + 1 - (cur_row + gap));
                if !tail.is_empty() {
                    if gap == 1 {
                        lines.push(format!("OL,{cur_row},{}", " ".repeat(COLS)));
                        cur_row += 1;
                    }
                    for line in tail {
                        lines.push(format!("OL,{cur_row},{}", make_row_with_colour(colour, &line)));
                        cur_row += 1;
                    }
                    break;
                }
            }
            // Not even its first sentence fits: a later, shorter paragraph may still
            // fit whole in the rows that remain.
            continue;
        }
        if gap == 1 {
            lines.push(format!("OL,{cur_row},{}", " ".repeat(COLS)));
            cur_row += 1;
        }
        for line in wrapped {
            lines.push(format!("OL,{cur_row},{}", make_row_with_colour(colour, &line)));
            cur_row += 1;
        }
        colour = 0x06; // Cyan for follow-up paragraphs
        if cur_row > STORY_LAST_ROW {
            break;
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

/// Replace whole display rows of one subpage in an existing `.tti` page.
///
/// `cells` is a flat list of 41-byte records: a row number (`0..=24`) followed
/// by exactly `COLS` cell bytes (`0x00..=0x7F`). Rows that are not listed stay
/// as they are; a listed row the page did not carry yet is inserted in row
/// order before the subpage's Fastext line. Masthead, footer, Fastext links and
/// Level 2.5 packets are untouched, so the live layer can rewrite only the part
/// of a broadcast page that carries live copy.
pub fn patch_tti_rows_text(tti: &str, subpage_index: usize, cells: &[u8]) -> Result<String, String> {
    const RECORD: usize = COLS + 1;
    if cells.len() % RECORD != 0 {
        return Err(format!(
            "Row patches must be {}-byte records (row + {COLS} cells), got {} bytes",
            RECORD,
            cells.len()
        ));
    }
    let mut patches: std::collections::BTreeMap<usize, [u8; COLS]> = std::collections::BTreeMap::new();
    for record in cells.chunks_exact(RECORD) {
        let row = record[0] as usize;
        if row >= ROWS {
            return Err(format!("Cannot patch row {row}: teletext rows run 0..={}", ROWS - 1));
        }
        let mut line = [0x20u8; COLS];
        line.copy_from_slice(&record[1..]);
        if let Some(col) = line.iter().position(|&b| b > 0x7F) {
            return Err(format!("Row {row} cell {col} is not a 7-bit teletext byte"));
        }
        patches.insert(row, line);
    }

    let mut out: Vec<String> = Vec::new();
    let mut subpage_seen = 0usize; // number of `PN` lines passed so far
    let mut pending: Vec<(usize, [u8; COLS])> = Vec::new();
    let mut target_found = false;
    for line in tti.lines() {
        if line.starts_with("PN,") {
            // Whatever is left over belongs to a subpage that has no FL line
            if subpage_seen == subpage_index + 1 {
                flush_row_patches(&mut out, &mut pending);
            }
            subpage_seen += 1;
            if subpage_seen == subpage_index + 1 {
                target_found = true;
                pending = patches.iter().map(|(&r, &l)| (r, l)).collect();
            }
        }
        if subpage_seen == subpage_index + 1 {
            if line.starts_with("OL,") {
                let mut parts = line.splitn(3, ',');
                let _ol = parts.next();
                let row_str = parts.next().unwrap_or("");
                if let Ok(row) = row_str.parse::<usize>() {
                    if let Some(cells_new) = patches.get(&row) {
                        out.push(format!("OL,{row},{}", encode_ol_payload(cells_new)));
                        pending.retain(|(r, _)| *r != row);
                        continue;
                    }
                }
            } else if line.starts_with("FL,") {
                flush_row_patches(&mut out, &mut pending);
            }
        }
        out.push(line.to_string());
    }
    if subpage_seen == subpage_index + 1 {
        flush_row_patches(&mut out, &mut pending);
    }
    if !target_found {
        return Err(format!(
            "Cannot patch subpage {subpage_index}: the page has {subpage_seen} subpages"
        ));
    }

    let rendered = out.join("\n") + "\n";
    parse_tti(&rendered)?;
    Ok(rendered)
}

fn flush_row_patches(out: &mut Vec<String>, pending: &mut Vec<(usize, [u8; COLS])>) {
    pending.sort_by_key(|(row, _)| *row);
    for (row, cells) in pending.drain(..) {
        out.push(format!("OL,{row},{}", encode_ol_payload(&cells)));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn patches_rows_of_one_subpage_and_keeps_the_rest() {
        let tti = generate_news_tti_from_json(
            &serde_json::json!({
                "page_number": 260,
                "category": "UK News",
                "headline": "Old headline",
                "paragraphs": ["Old copy."]
            })
            .to_string(),
        )
        .unwrap();
        let before = parse_tti(&tti).unwrap();
        assert_eq!(before.subpages[0].rows[5][1], b'O'); // "Old copy." lead on row 5

        // Blank rows 4..=21 except a one-row headline on row 4 and a lead on row 5
        let mut flat: Vec<u8> = Vec::new();
        for row in 4..=21usize {
            let mut cells = [0x20u8; COLS];
            if row == 4 {
                cells[0] = 0x03;
                for (i, b) in b"NEW HEADLINE".iter().enumerate() {
                    cells[1 + i] = *b;
                }
            }
            if row == 5 {
                cells[0] = 0x07;
                cells[1] = b'X';
            }
            flat.push(row as u8);
            flat.extend_from_slice(&cells);
        }
        let patched = patch_tti_rows_text(&tti, 0, &flat).unwrap();
        let after = parse_tti(&patched).unwrap();

        let text = |row: usize| -> String {
            after.subpages[0].rows[row]
                .iter()
                .map(|&b| if b >= 0x20 { b as char } else { ' ' })
                .collect::<String>()
                .trim()
                .to_string()
        };
        assert_eq!(text(4), "NEW HEADLINE");
        assert_eq!(text(5), "X");
        for row in 6..=21 {
            assert!(after.subpages[0].rows[row].iter().all(|&b| b == 0x20), "row {row}");
        }
        // Everything outside the patched rows is byte-identical
        for row in [0, 1, 2, 3, 22, 23, 24] {
            assert_eq!(before.subpages[0].rows[row], after.subpages[0].rows[row]);
        }
        assert_eq!(before.subpages[0].fastext, after.subpages[0].fastext);
    }

    #[test]
    fn rejects_malformed_row_patches() {
        let tti = generate_news_tti_from_json(
            &serde_json::json!({ "page_number": 260, "category": "UK News", "headline": "H", "paragraphs": ["P"] })
                .to_string(),
        )
        .unwrap();
        assert!(patch_tti_rows_text(&tti, 0, &[4, 0x07]).is_err()); // not whole 41-byte records
        let mut bad_row = vec![0u8; 41];
        bad_row[0] = 25;
        assert!(patch_tti_rows_text(&tti, 0, &bad_row).is_err()); // row 25 does not exist
        let mut high_bit = vec![0u8; 41];
        high_bit[0] = 7;
        high_bit[1] = 0xFF;
        assert!(patch_tti_rows_text(&tti, 0, &high_bit).is_err()); // not 7-bit
        assert!(patch_tti_rows_text(&tti, 3, &[0u8; 41]).is_err()); // no such subpage
        assert!(patch_tti_rows_text(&tti, 0, &[]).unwrap() == tti); // empty patch is a no-op
    }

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
        let rows = &doc.subpages[0].rows;
        let is_blank = |row: usize| rows[row].iter().all(|&b| b == 0x20);
        // Story layout: single-height Yellow headline wrapped over rows 4-5,
        // then the lead paragraph White, a blank row, the follow-up Cyan.
        assert_eq!(&rows[4][..5], &[0x03, b'R', b'A', b'I', b'L']);
        assert!(!rows[4].contains(&0x0D));
        assert_eq!(rows[5][0], 0x03);
        assert_eq!(rows[6][0], 0x07);
        let blank = (7..=21).find(|&r| is_blank(r)).expect("gap before follow-up");
        assert_eq!(rows[blank + 1][0], 0x06);
    }

    #[test]
    fn fills_story_rows_to_21_and_cuts_on_a_sentence() {
        let long_tail = (1..=12)
            .map(|n| format!("Sentence number {n} adds a few more words to the copy."))
            .collect::<Vec<_>>()
            .join(" ");
        let json = serde_json::json!({
            "page_number": 260,
            "category": "UK News",
            "headline": "Councils warn adding a BBC levy to council tax could see non-payment rise",
            "paragraphs": [
                "The opening paragraph holds two short sentences. Both are kept whole.",
                long_tail,
            ]
        });
        let doc = parse_tti(&generate_news_tti_from_json(&json.to_string()).unwrap()).unwrap();
        let rows = &doc.subpages[0].rows;

        let text = |row: usize| -> String {
            rows[row]
                .iter()
                .map(|&b| if b >= 0x20 { b as char } else { ' ' })
                .collect::<String>()
                .trim()
                .to_string()
        };
        // Headline wraps onto rows 4-5; body then runs to the bottom of the page.
        assert!(text(4).starts_with("COUNCILS WARN") && text(5).contains("NON-PAYMENT RISE"));
        for row in 6..=21 {
            // Only the single gap between the two paragraphs may be blank.
            assert!(
                !text(row).is_empty() || (row < 20 && text(row + 1).starts_with("Sentence number 1")),
                "story row {row} left blank"
            );
            assert!(!rows[row].contains(&0x0D));
        }
        assert_eq!(rows[22][0], 0x04); // footer banner still starts on row 22
        // The second paragraph did not fit whole, so its leading whole sentences
        // fill rows 20-21 and the page ends at a sentence boundary.
        assert!(text(21).ends_with('.'), "row 21 ends mid-sentence: {}", text(21));
        assert!(!text(21).contains("Sentence number 12"));
    }
}
