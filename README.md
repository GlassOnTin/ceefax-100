# Ceefax 100

World System Teletext Level 1 viewer and VBIT2 `.tti` broadcast carousel, dedicated to 1980 Intel 8080/85 CRT character-display experiments.

Live site: <https://glassontin.github.io/ceefax-100/>

## Layout

- `pages/` holds 62 VBIT2 7-bit ASCII `.tti` files (`P100` 6-subpage rotating headline index, `P101` to `P119` BBC UK, World, and Politics stories, `P150` boxed in-vision newsflash, `P154` Sci-Tech, `P160` UK regional news, `P199` A-Z directory, `P200` to `P220` Finance and Sterling exchange rates, `P300` to `P339` Sport, Football stories, live scores, full league tables, and Saturday pools, `P400` to `P430` Day/Night colour-grouped UK weather map, 5-day outlook, and travel, `P500` to `P555` Arts, Film, 12-sign Horoscopes, and Lottery, `P600` to `P640` BBC1/BBC2/ITV1/C4 TV and Radio listings, and `P888` 8080/85 tribute and bus monitor).
- `wasm-core/` is the Rust/WebAssembly decoder and compositor (`ceefax-wasm-core`). It parses `.tti` packets, runs the Mullard SAA5050 Level 1 spacing-attribute and double-height state machine, compiles browser JSON payloads into `.tti`, and executes a 33-byte Intel 8085A ROM at `0100H` that copies each `24x40` (`960-byte`, `03C0H`) page frame from `4000H` into video RAM at `8000H`.
- `web/` is the Vite + TypeScript 4:3 CRT viewer using the CC0 Bedstead font, an infrared remote (`0`-`9`, Red/Green/Yellow/Cyan Fastext, `HOLD`, `REVEAL`, subpage step), optional Web Audio chords, an 8085 register drawer, zero-key Open-Meteo weather refresh, and optional Chrome `LanguageModel` (Gemini Nano) local sub-editing.
- `generator/` refreshes `pages/` every 30 minutes on GitHub Actions from BBC News RSS, BBC Sport Football RSS, and Open-Meteo UK city data. When `GEMINI_API_KEY` is set in repository secrets, it uses `gemini-3.5-flash-lite` structured outputs; when unset, it uses deterministic 38-column wire compression.

## VBIT2 Hardware Setup

`pages/` uses standard 7-bit VBIT2 directives (`PS,8000` transmit bit and 6-field `FL` packets), so a Raspberry Pi running [VBIT2](https://github.com/peterkvt80/vbit2) can broadcast the directory over composite video without conversion:

```bash
git clone https://github.com/GlassOnTin/ceefax-100.git ~/ceefax-100
vbit2 --dir ~/ceefax-100/pages
```

Run `git -C ~/ceefax-100 pull --ff-only` on a timer to pick up the 30-minute carousel commits; VBIT2 reloads changed `.tti` files every 5 seconds.

## Local Build and Tests

```bash
python3 -m pytest generator/tests/test_tti_builder.py -v

cd wasm-core && cargo test
cargo build --target wasm32-unknown-unknown --release
wasm-bindgen --target web --out-dir ../web/src/wasm-pkg \
  target/wasm32-unknown-unknown/release/ceefax_wasm_core.wasm

cd ../web && npm install && npm test && npm run build
```
