//! WebAssembly entry points (`wasm-bindgen`) for the Ceefax Level 1 / Level 2.5,
//! live WebSocket VBI stream slicer, and Intel 8085A compositor engine.

pub mod cpu_8085;
pub mod level1_decoder;
pub mod level25;
pub mod t42_hamming;
pub mod tti_generator;
pub mod tti_parser;

use cpu_8085::{Cpu8085, FRAME_BYTES};
use level1_decoder::{decode_page_grid, pack_screen_bytes};
use level25::Level25State;
use t42_hamming::{decode_raw_enhancement_packet, hamming_8_4_decode};
use tti_parser::{parse_tti, TtiDocument, TtiSubpage, COLS, ROWS};
use wasm_bindgen::prelude::*;

#[wasm_bindgen]
pub struct CeefaxEngine {
    current_doc: Option<TtiDocument>,
    cpu: Cpu8085,
    bus_mode_enabled: bool,
    /// `1` = strict 1980 Mullard SAA5050 Level 1; `2` = ETS 300 706 Level 2.5 Hi-Text.
    render_level: u8,
    last_l25: Level25State,
    /// Magazine-wide fallback presentation state from `Packet M/29/0` (`0..=7`).
    mag_x29: [Option<(u8, [u32; 13])>; 8],
}

impl Default for CeefaxEngine {
    fn default() -> Self {
        Self::new()
    }
}

#[wasm_bindgen]
impl CeefaxEngine {
    #[wasm_bindgen(constructor)]
    pub fn new() -> Self {
        Self {
            current_doc: None,
            cpu: Cpu8085::new(),
            bus_mode_enabled: true,
            render_level: 2, // Level 2.5 enabled by default; toggleable to pure Level 1 on bezel!
            last_l25: Level25State::default(),
            mag_x29: [None; 8],
        }
    }

    #[wasm_bindgen(js_name = setRenderLevel)]
    pub fn set_render_level(&mut self, level: u8) {
        self.render_level = if level <= 1 { 1 } else { 2 };
    }

    #[wasm_bindgen(js_name = getRenderLevel)]
    pub fn get_render_level(&self) -> u8 {
        self.render_level
    }

    /// Load a `.tti` file into the engine and return JSON metadata.
    #[wasm_bindgen(js_name = loadTti)]
    pub fn load_tti(&mut self, tti_content: &str) -> Result<String, JsValue> {
        let doc = parse_tti(tti_content).map_err(|e| JsValue::from_str(&e))?;
        let summary = serde_json::json!({
            "pageNumber": format!("{:03X}", doc.page_number),
            "description": doc.description,
            "subpageCount": doc.subpages.len(),
            "cycleSeconds": doc.subpages.first().map(|s| s.cycle_seconds).unwrap_or(18),
            "pageStatus": doc.subpages.first().map(|s| s.page_status).unwrap_or(0x8000),
            "hasLevel25": doc.subpages.iter().any(|s| !s.x28_packets.is_empty() || !s.x26_triplets.is_empty()),
            "fastext": doc.subpages.first().map(|s| {
                s.fastext.iter().map(|v| format!("{v:03X}")).collect::<Vec<_>>()
            }).unwrap_or_default(),
        });
        self.current_doc = Some(doc);
        if self.bus_mode_enabled {
            self.stage_subpage_on_8085(0);
        }
        Ok(summary.to_string())
    }

    /// Initialise an empty live-streamed WebSocket page buffer (`zxnet` / `nms-ceefax` / `vbit2`).
    #[wasm_bindgen(js_name = wsBeginPage)]
    pub fn ws_begin_page(&mut self, page_hex: u16, page_status: u16, erase: bool) {
        let keep_rows = if !erase {
            self.current_doc
                .as_ref()
                .and_then(|d| d.subpages.first())
                .map(|s| s.rows.clone())
        } else {
            None
        };

        let mut sub = TtiSubpage::default();
        sub.page_status = page_status | 0x8000;
        if let Some(prev) = keep_rows {
            sub.rows = prev;
        }
        self.current_doc = Some(TtiDocument {
            page_number: page_hex,
            description: "Live WebSocket VBI Stream".to_string(),
            subpages: vec![sub],
        });
    }

    /// Ingest a 40-byte teletext row (`0..=29`) from a live WebSocket stream!
    /// Automatically decodes Hamming 8/4 (`X/27/0` Fastext) and Hamming 24/18 (`X/26`, `X/28`, `X/29`).
    #[wasm_bindgen(js_name = wsIngestPacket)]
    pub fn ws_ingest_packet(&mut self, magazine: u8, packet_number: usize, raw_bytes: &[u8]) {
        if raw_bytes.len() < COLS {
            return;
        }
        let mut arr = [0u8; COLS];
        arr.copy_from_slice(&raw_bytes[..COLS]);

        if packet_number == 29 {
            if let Some((dc, triplets)) = decode_raw_enhancement_packet(&arr) {
                if dc == 0 || dc == 4 {
                    self.mag_x29[(magazine & 0x07) as usize] = Some((dc, triplets));
                }
            }
            return;
        }

        let Some(doc) = &mut self.current_doc else {
            return;
        };
        let Some(sub) = doc.subpages.first_mut() else {
            return;
        };

        if packet_number < ROWS {
            for col in 0..COLS {
                sub.rows[packet_number][col] = arr[col] & 0x7F;
            }
            if self.bus_mode_enabled && packet_number == 24 {
                let mut flat = [0x20u8; FRAME_BYTES];
                for r in 1..ROWS {
                    let start = (r - 1) * COLS;
                    flat[start..start + COLS].copy_from_slice(&sub.rows[r]);
                }
                self.cpu.stage_frame(&flat);
            }
        } else if packet_number == 26 {
            if let Some((_dc, triplets)) = decode_raw_enhancement_packet(&arr) {
                sub.x26_triplets.extend_from_slice(&triplets);
            }
        } else if packet_number == 27 {
            if let Some(0) = hamming_8_4_decode(arr[0]) {
                let mag_norm = if (magazine & 0x07) == 0 { 8u16 } else { (magazine & 0x07) as u16 };
                for i in 0..6 {
                    let base = 1 + i * 6;
                    let u = hamming_8_4_decode(arr[base]).unwrap_or(0xF) as u16;
                    let t = hamming_8_4_decode(arr[base + 1]).unwrap_or(0xF) as u16;
                    let s2 = hamming_8_4_decode(arr[base + 3]).unwrap_or(0) as u16;
                    let s4 = hamming_8_4_decode(arr[base + 5]).unwrap_or(0) as u16;
                    let m_rel = ((s2 >> 3) & 1) | (((s4 >> 2) & 3) << 1);
                    let mut link_mag = (mag_norm & 0x07) ^ m_rel;
                    if link_mag == 0 {
                        link_mag = 8;
                    }
                    sub.fastext[i] = (link_mag << 8) | (t << 4) | u;
                }
            }
        } else if packet_number == 28 {
            if let Some((dc, triplets)) = decode_raw_enhancement_packet(&arr) {
                sub.x28_packets.push((dc, triplets));
            }
        }
    }

    #[wasm_bindgen(js_name = setBusMode)]
    pub fn set_bus_mode(&mut self, enabled: bool) {
        self.bus_mode_enabled = enabled;
    }

    #[wasm_bindgen(js_name = stageSubpageOn8085)]
    pub fn stage_subpage_on_8085(&mut self, subpage_index: usize) {
        let Some(doc) = &self.current_doc else {
            return;
        };
        let idx = subpage_index.min(doc.subpages.len().saturating_sub(1));
        let sub = &doc.subpages[idx];
        let mut flat = [0x20u8; FRAME_BYTES];
        for r in 1..ROWS {
            let start = (r - 1) * COLS;
            flat[start..start + COLS].copy_from_slice(&sub.rows[r]);
        }
        self.cpu.stage_frame(&flat);
    }

    #[wasm_bindgen(js_name = step8085)]
    pub fn step_8085(&mut self, max_instructions: usize) -> Result<bool, JsValue> {
        self.cpu
            .step_batch(max_instructions)
            .map_err(|e| JsValue::from_str(&e))
    }

    #[wasm_bindgen(js_name = get8085Telemetry)]
    pub fn get_8085_telemetry(&self) -> String {
        serde_json::to_string(&self.cpu.telemetry()).unwrap_or_else(|_| "{}".to_string())
    }

    /// Return active 32-colour 12-bit RGB palette + overscan screen/row colours as JSON.
    #[wasm_bindgen(js_name = getPaletteState)]
    pub fn get_palette_state(&self) -> String {
        let hex_clut: Vec<String> = self
            .last_l25
            .clut
            .iter()
            .map(|&rgb12| {
                let r = ((rgb12 >> 8) & 0x0F) as u8;
                let g = ((rgb12 >> 4) & 0x0F) as u8;
                let b = (rgb12 & 0x0F) as u8;
                format!("#{:02x}{:02x}{:02x}", r * 17, g * 17, b * 17)
            })
            .collect();

        serde_json::json!({
            "clut": hex_clut,
            "screenColour": if self.render_level >= 2 { self.last_l25.screen_colour_active } else { 0 },
            "rowColours": if self.render_level >= 2 { self.last_l25.row_colours.to_vec() } else { vec![0u8; ROWS] },
        })
        .to_string()
    }

    #[wasm_bindgen(js_name = renderFrame)]
    pub fn render_frame(
        &mut self,
        subpage_index: usize,
        header_left_8: &str,
        page_label_3: &str,
        date_10: &str,
        clock_8: &str,
        hunting_green: bool,
        reveal: bool,
        auto_complete_8085: bool,
        preserve_ws_header: bool,
    ) -> Result<Vec<u8>, JsValue> {
        let Some(doc) = &self.current_doc else {
            return Err(JsValue::from_str("No TTI document loaded"));
        };
        let idx = subpage_index.min(doc.subpages.len().saturating_sub(1));
        let sub = &doc.subpages[idx];

        let mut rows = sub.rows.clone();

        if preserve_ws_header {
            // Keep cols 8..39 from live WebSocket header, only inject cols 0..7 page/hunt indicator!
            let mut r0 = rows[0];
            if hunting_green {
                r0[0] = 0x02;
                for (i, b) in header_left_8.bytes().take(7).enumerate() {
                    r0[1 + i] = b & 0x7F;
                }
            } else {
                for (i, b) in header_left_8.bytes().take(8).enumerate() {
                    r0[i] = b & 0x7F;
                }
            }
            rows[0] = r0;
        } else {
            let mut r0 = [0x20u8; COLS];
            if hunting_green {
                r0[0] = 0x02;
                for (i, b) in header_left_8.bytes().take(7).enumerate() {
                    r0[1 + i] = b & 0x7F;
                }
            } else {
                for (i, b) in header_left_8.bytes().take(8).enumerate() {
                    r0[i] = b & 0x7F;
                }
            }
            let mid = format!("CEEFAX 1 {:<3} {:<10}", page_label_3, date_10);
            for (i, b) in mid.bytes().take(23).enumerate() {
                r0[8 + i] = b & 0x7F;
            }
            r0[31] = 0x03;
            for (i, b) in clock_8.bytes().take(8).enumerate() {
                r0[32 + i] = b & 0x7F;
            }
            rows[0] = r0;
        }

        if self.bus_mode_enabled && !preserve_ws_header {
            if auto_complete_8085 && !self.cpu.halted {
                let _ = self.cpu.step_batch(20_000);
            }
            let vram = self.cpu.vram_snapshot();
            for r in 1..ROWS {
                let start = (r - 1) * COLS;
                rows[r].copy_from_slice(&vram[start..start + COLS]);
            }

            if doc.page_number == 0x888 && idx == 1 {
                let t = self.cpu.telemetry();
                let line7 = format!(
                    "PC:{:04X}  SP:{:04X}  A:{:02X}  PSW:{:02X}  IM:{:02X}",
                    t.pc, t.sp, t.a, t.f, t.im
                );
                let line8 = format!(
                    "BC:{:04X}  DE:{:04X}  HL:{:04X}  FRM:{:04}",
                    t.bc,
                    t.de,
                    t.hl,
                    t.frames_transferred % 10000
                );
                let mut r7 = [0x20u8; COLS];
                r7[0] = 0x02;
                for (i, b) in line7.bytes().take(39).enumerate() {
                    r7[1 + i] = b;
                }
                let mut r8 = [0x20u8; COLS];
                r8[0] = 0x02;
                for (i, b) in line8.bytes().take(39).enumerate() {
                    r8[1 + i] = b;
                }
                rows[7] = r7;
                rows[8] = r8;
            }
        }

        let mut decoded = decode_page_grid(&rows, reveal);

        // Apply Level 2.5 enhancements (`M/29`, `X/28`, `X/26`) when render_level >= 2!
        let mut l25 = Level25State::default();
        if self.render_level >= 2 {
            let mag_idx = ((doc.page_number >> 8) & 0x07) as usize;
            if let Some((dc29, tr29)) = self.mag_x29[mag_idx] {
                l25.apply_packet_28(dc29, &tr29);
            }
            for (dc, tr) in &sub.x28_packets {
                l25.apply_packet_28(*dc, tr);
            }
            if l25.have_x28_0 || !sub.x28_packets.is_empty() || !sub.x26_triplets.is_empty() {
                l25.apply_packet_26(&sub.x26_triplets, &rows, &mut decoded);
            }
        }
        self.last_l25 = l25;

        Ok(pack_screen_bytes(&decoded))
    }

    #[wasm_bindgen(js_name = getSubpageFastext)]
    pub fn get_subpage_fastext(&self, subpage_index: usize) -> String {
        let Some(doc) = &self.current_doc else {
            return "[]".to_string();
        };
        let idx = subpage_index.min(doc.subpages.len().saturating_sub(1));
        let links: Vec<String> = doc.subpages[idx].fastext[..4]
            .iter()
            .map(|v| format!("{v:03X}"))
            .collect();
        serde_json::to_string(&links).unwrap_or_else(|_| "[]".to_string())
    }
}

#[wasm_bindgen(js_name = compileLiveNewsTti)]
pub fn compile_live_news_tti(json_str: &str) -> Result<String, JsValue> {
    tti_generator::generate_news_tti_from_json(json_str).map_err(|e| JsValue::from_str(&e))
}

#[wasm_bindgen(js_name = compileLiveWeatherTti)]
pub fn compile_live_weather_tti(template_tti: &str, json_str: &str) -> Result<String, JsValue> {
    tti_generator::inject_weather_into_p401(template_tti, json_str)
        .map_err(|e| JsValue::from_str(&e))
}

#[wasm_bindgen(js_name = compileLiveHoroscopesTti)]
pub fn compile_live_horoscopes_tti(json_str: &str) -> Result<String, JsValue> {
    tti_generator::generate_horoscopes_tti_from_json(json_str).map_err(|e| JsValue::from_str(&e))
}

#[wasm_bindgen(js_name = compileLiveScoresTti)]
pub fn compile_live_scores_tti(json_str: &str) -> Result<String, JsValue> {
    tti_generator::generate_scores_tti_from_json(json_str).map_err(|e| JsValue::from_str(&e))
}

/// Replace whole display rows of one subpage of an existing `.tti` page.
/// `cells` is a flat `Uint8Array` of 41-byte records: row number then 40 cells.
#[wasm_bindgen(js_name = patchTtiRows)]
pub fn patch_tti_rows(tti: &str, subpage_index: u32, cells: &[u8]) -> Result<String, JsValue> {
    tti_generator::patch_tti_rows_text(tti, subpage_index as usize, cells)
        .map_err(|e| JsValue::from_str(&e))
}

#[wasm_bindgen(js_name = compileLiveFxTti)]
pub fn compile_live_fx_tti(json_str: &str) -> Result<String, JsValue> {
    tti_generator::generate_fx_tti_from_json(json_str).map_err(|e| JsValue::from_str(&e))
}
