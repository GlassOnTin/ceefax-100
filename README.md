# Ceefax 100

World System Teletext Level 1 viewer and VBIT2 `.tti` broadcast carousel, dedicated to 1980 Intel 8080/85 CRT character-display experiments.

Live site: <https://glassontin.github.io/ceefax-100/>

## Layout

- `pages/` holds 91 VBIT2 7-bit ASCII `.tti` files (`138` subpage frames) across magazines `100` to `888`: `P100` 6-subpage rotating headline index, `P101` to `P119` BBC UK, World, and Politics stories, `P150` boxed in-vision newsflash, `P154` Sci-Tech, `P160` UK regional news, `P190` Almanac ("On This Day"), `P198` Engineering receiver test, `P199` 3-subpage A-Z directory, `P200` to `P220` Finance, London markets, and Sterling exchange rates, `P300` to `P370` Sport, Football, live scores, league tables, Saturday pools, Cricket, Formula 1, and Rugby Union, `P400` to `P440` Day/Night UK weather map, 5-day outlook, Met Office Shipping Forecast, travel, and UK airport flights, `P500` to `P570` Arts, Backchat letters, Film, Games, Top 40, Ceefax music reel, playable Brainbox Fastext quiz (`P540` to `P545`), conceal/reveal jokes (`P546`), 12-sign Horoscopes (`P550`), Lottery (`P555`), recipes (`P558`), 4-subpage sixel Art Gallery (`P560`), Chess (`P568`), and Newsround (`P570`), `P600` to `P695` BBC1/BBC2/ITV1/C4/C5 TV, Radio, Read Hear, Horse Racing, and BBC Info, `P700` to `P701` BBC Micro Telesoftware, and `P888` 8080/85 tribute and bus monitor.
- `wasm-core/` is the Rust/WebAssembly decoder and compositor (`ceefax-wasm-core`). It parses `.tti` and live WebSocket packets, runs both the Mullard SAA5050 Level 1 state machine and ETS 300 706 Level 2.5 (`Packet X/26` G2/diacritics, `Packet X/28` 32-colour 12-bit RGB CLUT, full-screen/row colour, Hamming `8/4` and `24/18` FEC), compiles browser JSON payloads into `.tti`, and executes a 33-byte Intel 8085A ROM at `0100H` that copies each `24x40` (`960-byte`, `03C0H`) page frame from `4000H` into video RAM at `8000H`.
- `web/` is the Vite + TypeScript 4:3 CRT viewer using the CC0 Bedstead font, a `CH1` to `CH5` multi-channel tuner (`CH1` local WASM carousel plus live `zxnet` / `nms-ceefax` / `teefax` / local `:8765` WebSocket VBI streams), a `LVL 1` / `LVL 2.5` hardware mode switch, an in-vision BBC1 Test Card and Studio Clock (`MIX` / `P150`), an infrared remote, startup CORS live sync (BBC UK News RSS, Open-Meteo, ESPN Scores, ECB FX), and optional Chrome `LanguageModel` (Gemini Nano) local sub-editing.
- `generator/` refreshes `pages/` every 15 minutes on GitHub Actions from BBC News and Sport RSS, Wikimedia On This Day, ESPN UK scoreboards and standings, Frankfurter FX, TVMaze UK TV schedules, and Open-Meteo UK city data, and includes `ws_relay.py` for streaming `pages/` over the `zxnet` WebSocket VBI protocol.

## VBIT2 Hardware Setup

`pages/` uses standard 7-bit VBIT2 directives (`PS,8000` transmit bit and 6-field `FL` packets), so a Raspberry Pi running [VBIT2](https://github.com/peterkvt80/vbit2) can broadcast the directory over composite video without conversion:

```bash
git clone https://github.com/GlassOnTin/ceefax-100.git ~/ceefax-100
vbit2 --dir ~/ceefax-100/pages
```

Run `git -C ~/ceefax-100 pull --ff-only` on a timer to pick up the 15-minute carousel commits; VBIT2 reloads changed `.tti` files every 5 seconds.

To stream `pages/` over a live WebSocket VBI relay (compatible with `CH5` in the web viewer and `teletext-viewer` clients):

```bash
python3 -m generator.ws_relay --host 127.0.0.1 --port 8765 --pages-dir pages
```

## Local Build and Tests

```bash
python3 -m pytest generator/tests/test_tti_builder.py -v

cd wasm-core && cargo test
cargo build --target wasm32-unknown-unknown --release
wasm-bindgen --target web --out-dir ../web/src/wasm-pkg \
  target/wasm32-unknown-unknown/release/ceefax_wasm_core.wasm

cd ../web && npm install && npm test && npm run build
```
