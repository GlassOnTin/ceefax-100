# Ceefax 100

World System Teletext Level 1 / Level 2.5 viewer and 91-page VBIT2 `.tti` broadcast carousel (`138` subpage frames across magazines `100` to `888`), dedicated to 1980 Intel 8080/85 CRT character-display experiments.

- Live CRT viewer: <https://glassontin.github.io/ceefax-100/>
- Live carousel manifest: <https://glassontin.github.io/ceefax-100/pages/manifest.json>
- Source repository: <https://github.com/GlassOnTin/ceefax-100>
- Specification and architecture notes: [PLAN.md](PLAN.md)
- Scheduled generator and Pages builds: <https://github.com/GlassOnTin/ceefax-100/actions>

## Direct Magazine & Feature Links

| Magazine | Pages | Direct Viewer Links |
|---|---|---|
| 100s News & Info | `100`-`199` | [Main Index 100](https://glassontin.github.io/ceefax-100/#page=100) · [Headlines 101](https://glassontin.github.io/ceefax-100/#page=101) · [World 115](https://glassontin.github.io/ceefax-100/#page=115) · [Politics 118](https://glassontin.github.io/ceefax-100/#page=118) · [Newsflash Box 150](https://glassontin.github.io/ceefax-100/#page=150) · [Sci-Tech 154](https://glassontin.github.io/ceefax-100/#page=154) · [UK Regions 160](https://glassontin.github.io/ceefax-100/#page=160) · [On This Day 190](https://glassontin.github.io/ceefax-100/#page=190) · [R&D Test 198](https://glassontin.github.io/ceefax-100/#page=198) · [A-Z Index 199](https://glassontin.github.io/ceefax-100/#page=199) |
| 200s Finance | `200`-`220` | [Finance Index 200](https://glassontin.github.io/ceefax-100/#page=200) · [Business 201](https://glassontin.github.io/ceefax-100/#page=201) · [Markets & Gold 205](https://glassontin.github.io/ceefax-100/#page=205) · [Sterling FX 220](https://glassontin.github.io/ceefax-100/#page=220) |
| 300s Sport | `300`-`370` | [Sport Index 300](https://glassontin.github.io/ceefax-100/#page=300) · [Football 302](https://glassontin.github.io/ceefax-100/#page=302) · [Live Scores 316](https://glassontin.github.io/ceefax-100/#page=316) · [Tables 324](https://glassontin.github.io/ceefax-100/#page=324) · [Pools 339](https://glassontin.github.io/ceefax-100/#page=339) · [Cricket 340](https://glassontin.github.io/ceefax-100/#page=340) · [Formula 1 360](https://glassontin.github.io/ceefax-100/#page=360) · [Rugby Union 370](https://glassontin.github.io/ceefax-100/#page=370) |
| 400s Weather & Travel | `400`-`440` | [Weather Index 400](https://glassontin.github.io/ceefax-100/#page=400) · [UK Map 401](https://glassontin.github.io/ceefax-100/#page=401) · [Regional Temps 402](https://glassontin.github.io/ceefax-100/#page=402) · [5-Day 403](https://glassontin.github.io/ceefax-100/#page=403) · [Shipping Forecast 404](https://glassontin.github.io/ceefax-100/#page=404) · [Travel 430](https://glassontin.github.io/ceefax-100/#page=430) · [Flights 440](https://glassontin.github.io/ceefax-100/#page=440) |
| 500s Arts & Fun Palace | `500`-`570` | [Arts & Ent 500](https://glassontin.github.io/ceefax-100/#page=500) · [Backchat Letters 506](https://glassontin.github.io/ceefax-100/#page=506) · [Films 526](https://glassontin.github.io/ceefax-100/#page=526) · [Games 527](https://glassontin.github.io/ceefax-100/#page=527) · [Top 40 528](https://glassontin.github.io/ceefax-100/#page=528) · [Ceefax Music 535](https://glassontin.github.io/ceefax-100/#page=535) · [Brainbox Quiz 540](https://glassontin.github.io/ceefax-100/#page=540) · [Jokes & Riddles 546](https://glassontin.github.io/ceefax-100/#page=546) · [Horoscopes 550](https://glassontin.github.io/ceefax-100/#page=550) · [Lottery 555](https://glassontin.github.io/ceefax-100/#page=555) · [Recipes 558](https://glassontin.github.io/ceefax-100/#page=558) · [Sixel Art Gallery 560](https://glassontin.github.io/ceefax-100/#page=560) · [Chess 568](https://glassontin.github.io/ceefax-100/#page=568) · [Newsround 570](https://glassontin.github.io/ceefax-100/#page=570) |
| 600s TV, Radio & Racing | `600`-`695` | [TV Guide 600](https://glassontin.github.io/ceefax-100/#page=600) · [BBC1 601](https://glassontin.github.io/ceefax-100/#page=601) · [BBC2 602](https://glassontin.github.io/ceefax-100/#page=602) · [ITV1 603](https://glassontin.github.io/ceefax-100/#page=603) · [CH4 604](https://glassontin.github.io/ceefax-100/#page=604) · [CH5 605](https://glassontin.github.io/ceefax-100/#page=605) · [Radio 640](https://glassontin.github.io/ceefax-100/#page=640) · [Read Hear 650](https://glassontin.github.io/ceefax-100/#page=650) · [Horse Racing 660](https://glassontin.github.io/ceefax-100/#page=660) · [BBC Info 695](https://glassontin.github.io/ceefax-100/#page=695) |
| 700s Telesoftware | `700`-`701` | [BBC Micro Telesoftware Index 700](https://glassontin.github.io/ceefax-100/#page=700) · [MODE 7 Program & Data Frame 701](https://glassontin.github.io/ceefax-100/#page=701) |
| 800s Subtitles & 8085 Lab | `888` | [1980 Intel 8080/85 Tribute & VRAM Bus Monitor 888](https://glassontin.github.io/ceefax-100/#page=888) |

## Repository Layout

- `pages/` holds 91 VBIT2 7-bit ASCII `.tti` files (`138` subpage frames) with zero dead directory or Fastext links across magazines `100` to `888`.
- `wasm-core/` is the Rust/WebAssembly decoder and compositor (`ceefax-wasm-core`). It parses `.tti` and live WebSocket packets, runs both the Mullard SAA5050 Level 1 state machine and ETS 300 706 Level 2.5 (`Packet X/26` G2/diacritics, `Packet X/28` 32-colour 12-bit RGB CLUT, full-screen/row colour, Hamming `8/4` and `24/18` FEC), compiles browser JSON payloads into `.tti`, and executes a 33-byte Intel 8085A ROM at `0100H` that copies each `24x40` (`960-byte`, `03C0H`) page frame from `4000H` into video RAM at `8000H`.
- `web/` is the Vite + TypeScript 4:3 CRT viewer using the CC0 Bedstead font, a `CH1` to `CH5` multi-channel tuner (`CH1` local WASM carousel plus live `zxnet` / `nms-ceefax` / `teefax` / `chunkytext` / local `:8765` WebSocket VBI streams), a `LVL 1` / `LVL 2.5` hardware mode switch, an in-vision BBC1 Test Card and Studio Clock (`MIX` / `P150`), an infrared remote, startup CORS live sync, and optional Chrome `LanguageModel` (Gemini Nano) local sub-editing.
- `generator/` refreshes `pages/` every 15 minutes on GitHub Actions from BBC News and Sport RSS, Wikimedia On This Day, ESPN UK scoreboards and standings, Frankfurter FX, TVMaze UK TV schedules, and Open-Meteo UK city data, and includes `ws_relay.py` for streaming `pages/` over the `zxnet` WebSocket VBI protocol.

## VBIT2 Hardware & WebSocket Relay

`pages/` uses standard 7-bit VBIT2 directives (`PS,8000` transmit bit and 6-field `FL` packets), so a Raspberry Pi running [VBIT2](https://github.com/peterkvt80/vbit2) can broadcast the directory over composite PAL video without conversion:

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

## Standards, Community Services & Data References

- Teletext specification: [ETSI ETS 300 706 Enhanced Teletext](https://www.etsi.org/deliver/etsi_i_ets/300700_300799/300706/01_60/ets_300706e01p.pdf)
- Hardware character generator reference: [Mullard SAA5050 Teletext ROM](https://bjh21.me.uk/bedstead/)
- Font: [Bedstead v3.261](https://bjh21.me.uk/bedstead/) by Ben Harris ([CC0 1.0 Public Domain](https://creativecommons.org/publicdomain/zero/1.0/))
- Raspberry Pi VBI inserter and tools: [peterkvt80/vbit2](https://github.com/peterkvt80/vbit2), [peterkvt80/vbit-iv](https://github.com/peterkvt80/vbit-iv), and [peterkvt80/makenews](https://github.com/peterkvt80/makenews)
- Live WebSocket teletext services (`CH2` to `CH4`): [NMS Ceefax](https://nmsceefax.co.uk/) ([nathanmediaservices/makenews](https://github.com/nathanmediaservices/makenews)), [Teefax](http://teefax.co.uk/), [Chunkytext](https://www.chunkytext.co.uk/), and Alistair Cree's [ali1234/teletext-viewer](https://github.com/ali1234/teletext-viewer)
- Historical archives: [The Teletext Museum (mb21)](https://teletext.mb21.co.uk/) and [BBC Ceefax](https://en.wikipedia.org/wiki/Ceefax)
- Live data feeds: [BBC News & Sport RSS](https://www.bbc.co.uk/news/10628494), [Open-Meteo](https://open-meteo.com/), [ESPN UK Football](https://www.espn.co.uk/football/), [Frankfurter ECB FX](https://frankfurter.dev/), [TVMaze API](https://www.tvmaze.com/api), and [Wikimedia On This Day API](https://api.wikimedia.org/wiki/Feed_API/Reference/On_this_day)

## Licence

Licensed under the [GNU Affero General Public License v3.0](https://www.gnu.org/licenses/agpl-3.0.html) (`AGPL-3.0-only`); see [LICENSE](LICENSE).

`web/public/fonts/bedstead.woff2` is [Bedstead](https://bjh21.me.uk/bedstead/) by Ben Harris, dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).

The 11-region `P401` UK separated-mosaic coastline and `HOLD_MOSAICS` boundary geometry in [weather.py](generator/feeds/weather.py) and [P401_uk_weather_map.tti](templates/P401_uk_weather_map.tti) is adapted from [`peterkvt80/makenews/weathermap.php`](https://github.com/peterkvt80/makenews/blob/master/weathermap.php) (Copyright 2016 Peter Kwan, 2018 Nathan J. Dane, [MIT License](https://github.com/peterkvt80/makenews/blob/master/LICENSE)).
