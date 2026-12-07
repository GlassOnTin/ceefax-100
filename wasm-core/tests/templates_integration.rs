use ceefax_wasm_core::cpu_8085::{Cpu8085, FRAME_BYTES};
use ceefax_wasm_core::level1_decoder::{decode_page_grid, pack_screen_bytes, PACKED_FRAME_BYTES};
use ceefax_wasm_core::tti_generator::inject_weather_into_p401;
use ceefax_wasm_core::tti_parser::{parse_tti, COLS, ROWS};
use std::fs;
use std::path::PathBuf;

fn repo_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .unwrap()
        .to_path_buf()
}

#[test]
fn parses_and_routes_all_starter_templates_through_8085() {
    let templates = [
        ("P100_index.tti", 0x100u16),
        ("P302_football.tti", 0x302u16),
        ("P401_uk_weather_map.tti", 0x401u16),
        ("P888_tribute.tti", 0x888u16),
    ];

    let mut cpu = Cpu8085::new();
    for (fname, expected_page) in templates {
        let path = repo_root().join("templates").join(fname);
        let raw = fs::read_to_string(&path).expect("read template");
        let doc = parse_tti(&raw).expect("parse template");
        assert_eq!(doc.page_number, expected_page);

        for sub in &doc.subpages {
            let mut body_960 = [0x20u8; FRAME_BYTES];
            for r in 1..ROWS {
                let start = (r - 1) * COLS;
                body_960[start..start + COLS].copy_from_slice(&sub.rows[r]);
            }
            let vram = cpu.run_frame_transfer(&body_960).expect("8085 transfer");
            assert_eq!(&vram[..], &body_960[..]);

            let screen = decode_page_grid(&sub.rows, false);
            let packed = pack_screen_bytes(&screen);
            assert_eq!(packed.len(), PACKED_FRAME_BYTES);
        }
    }
}

#[test]
fn injects_live_weather_json_into_p401_template() {
    let path = repo_root().join("templates").join("P401_uk_weather_map.tti");
    let raw = fs::read_to_string(&path).unwrap();
    let json = r#"{
        "inverness": -2,
        "edinburgh": 3,
        "belfast": 7,
        "manchester": 9,
        "cardiff": 11,
        "london": 12,
        "summary": "Frosty start across Scotland; bright south."
    }"#;
    let updated = inject_weather_into_p401(&raw, json).unwrap();
    let doc = parse_tti(&updated).unwrap();
    assert_eq!(&doc.subpages[0].rows[3][18..20], b"-2");
    assert_eq!(&doc.subpages[0].rows[20][26..28], b"12");
}
