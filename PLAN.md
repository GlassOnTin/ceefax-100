# Ceefax 8085 / Ceefax 100 — Specification & Implementation Plan

To solve "keeping it live" on static GitHub Pages while honouring 1980 Intel 8080/85 work, the architecture pairs three complementary pieces:

- **Rust-to-WebAssembly (WASM) Core**: Runs live in Chrome (and all modern browsers) to decode `.tti` packets, run the Level 1 teletext attribute state machine, tick the broadcast clock, drive CRT rendering/audio, and — optionally — route page frames through a miniature emulated 8085 CPU compiled to WASM.
- **GitHub Actions Broadcast Pipeline**: Runs on a schedule using `gemini-3.5-flash-lite` (fast, low-cost, with Google Search grounding and structured outputs) to regenerate authentic `.tti` pages for news, football scores/pools, weather, and horoscopes. Because it commits plain `.tti` files to `/pages`, a future Raspberry Pi VBIT2 unit can clone the exact same repo.
- **Chrome Built-in AI Live Layer (Progressive Enhancement)**: On supported Chrome desktops (`LanguageModel` Prompt API backed by on-device Gemini Nano over HTTPS/localhost), visitors can trigger zero-server, zero-API-key client-side refreshes — fetching live CORS-friendly feeds (such as Open-Meteo or RSS proxies) and using Chrome's local model plus the WASM `.tti` builder to re-compose fresh Ceefax pages on the spot. Unsupported browsers silently use the latest GitHub Actions `.tti` carousel.

## 1. System Architecture & Data Flow

| Layer | Technology | Responsibility |
|---|---|---|
| Shared Broadcast Format | Standard `.tti` teletext files (`/pages/P100.tti`–`P888.tti`) | Single source of truth for both the GitHub Pages web viewer and future VBIT2 CRT hardware. |
| Scheduled Sub-Editor | GitHub Actions + Python 3 + Gemini API (`gemini-3.5-flash-lite`) | Fetches BBC/UK news, football scores/pools, UK weather, and writes horoscopes into strict 38-col `.tti` pages every 15–30 min. |
| WASM Engine (`/wasm-core`) | Rust + `wasm-pack` / `wasm-bindgen` | Parses `.tti`, validates/generates 40×24 byte grids, simulates carousel hunt timing, and hosts an optional 8085 virtual compositor. |
| Browser Live Refresh | Chrome `LanguageModel` API (`responseConstraint` JSON Schema) | Optional in-browser live regeneration of horoscopes, weather bulletins, or custom pages using on-device Gemini Nano, piped directly into the WASM `.tti` compiler. |
| CRT Viewer & Audio (`/web`) | TypeScript, HTML5 Canvas/WebGL, Bedstead (CC0 SAA5050 font), Web Audio API | Renders 40×24 grid with authentic spacing control codes, CRT scanline/bloom toggle, clickable TV remote + keyboard input, and retro synth background loop. |

## 2. Target Repository Layout

Scaffold the repository with this exact structure so GitHub Pages serves `/docs` (or Actions artifact) and VBIT2 can ingest `/pages` cleanly:

```text
ceefax-8085/
├── PLAN.md                         # This specification
├── .agents/
│   └── rules/
│       └── ceefax-rules.md         # Antigravity workspace guardrails
├── .github/
│   └── workflows/
│       ├── update-pages.yml        # Scheduled cron content generator
│       └── deploy-site.yml         # Builds Rust WASM + web app to GitHub Pages
├── templates/                      # Static mastheads & mosaic maps (.tti)
│   ├── P100_index.tti
│   ├── P302_football.tti
│   ├── P401_uk_weather_map.tti     # Cyan separated-mosaic UK outline
│   └── P888_tribute.tti            # Dedication to 1980 Intel 8080/85 experiments
├── pages/                          # Generated live .tti carousel (VBIT2-compatible)
│   ├── manifest.json               # Index of available pages, subpages, timestamps
│   └── P*.tti
├── generator/                      # Python broadcast generator
│   ├── requirements.txt
│   ├── tti_builder.py              # 40x24 encoder, escaping, spacing control codes
│   ├── sub_editor.py               # Gemini API client + Ceefax style prompts
│   ├── feeds/
│   │   ├── news.py                 # UK headlines (RSS + Gemini rewrite)
│   │   ├── football.py             # Scores, tables, Saturday Football Pools
│   │   ├── weather.py              # Open-Meteo UK cities -> P401 map slots
│   │   └── horoscopes.py           # Daily 12-sign subpage carousel
│   └── tests/
│       └── test_tti_builder.py     # Strict 40-char width & .tti syntax checks
├── wasm-core/                      # Rust -> WebAssembly teletext & 8085 core
│   ├── Cargo.toml
│   └── src/
│       ├── lib.rs                  # wasm-bindgen exports
│       ├── tti_parser.rs           # Parses OL, PN, SC, CT, FL lines
│       ├── level1_decoder.rs       # Spacing attributes, double-height, 2x3 mosaics
│       ├── tti_generator.rs        # Client-side .tti packager (for Chrome AI live mode)
│       └── cpu_8085.rs             # Optional lightweight 8085 runner for P888 & bus mode
└── web/                            # Frontend viewer (Vite + TypeScript)
    ├── index.html
    ├── public/fonts/bedstead.woff2 # CC0 SAA5050-based font
    └── src/
        ├── main.ts
        ├── crtRenderer.ts          # 40x24 canvas + optional WebGL scanlines/bloom
        ├── remoteControl.ts        # 0-9 keys, Fastext R/G/Y/B, Reveal, Hold, Subpages
        ├── carousel.ts             # Green page-hunt animation + 18s subpage cycle
        ├── chromeLiveAi.ts         # Feature-detected Chrome Prompt API live refresh
        └── audioSynth.ts           # Toggleable 1980s "Pages from Ceefax" / 8080 tone synth
```

## 3. Core Technical Rules & Constraints

These constraints should be mirrored into `.agents/rules/ceefax-rules.md` so Antigravity enforces them across every turn:

- **Strict Level 1 Teletext Grid**: Every display row is exactly 40 columns (`0`–`39`), rows `0`–`24` (Row `0` is the live header with rolling page counter and clock; Rows `1`–`23` are page body; Row `24` is the four-button Fastext bar).
- **Authentic Spacing Control Codes**: Control bytes (`0x00`–`0x1F` encoded in `.tti` as `ESC` + `0x40`..`0x5F`) MUST consume one character cell on screen as a space (or background colour). Never allow two text colours to touch without a control cell between them.
- **VBIT2 `.tti` Compliance**: Generated files must use standard directives (`DE`, `DS`, `SP`, `PN`, `SC`, `PS`, `CT`, `RE`, `OL`, `FL`) so VBIT2 can broadcast `/pages` directly with zero conversion.
- **Ceefax Editorial Voice**: Gemini prompts must enforce a 38-character maximum line wrap (leaving column `0`–`1` for colour codes), max 3 short paragraphs per news page, zero emojis, zero markdown, and dry BBC wire-service phrasing.
- **Safe Client-Side Live Mode**: Never embed a cloud Gemini API key in `/web`. Client-side AI generation runs strictly through Chrome's on-device `LanguageModel` API when `LanguageModel.availability()` permits it, using `responseConstraint` JSON Schema to guarantee column-safe structured fields before passing them to the Rust/WASM `tti_generator`.

### Magazine & Page Numbering Spec

| Page | Section | Subpages | Refresh Source |
|---|---|---|---|
| `100` | Main Index | 1 | Top headline + two-column directory + Fastext (`101`, `302`, `401`, `550`) |
| `101`–`110` | UK & World News | 1 each | BBC News RSS + Gemini sub-editor compression |
| `302` | Football Headlines | 2–3 | Sports feed / grounded Gemini summary |
| `316` | Live & Latest Scores | Auto-split | Fixed-column scores + cyan scorers underneath |
| `324` / `339` | League Tables & Pools | 2–4 | Premier League / EFL tables + Saturday Pools score-draw tracker |
| `401`–`402` | UK Weather Map & Text | 1–2 | Open-Meteo temperatures injected into fixed cyan mosaic map (`P401`) |
| `550` | Daily Horoscopes | 12 (Aries–Pisces) | Gemini daily run (plus optional live on-demand Chrome AI regenerate button) |
| `888` | 8080/85 Tribute & Live Bus | 2 | Personal tribute page + optional live register/memory view from the WASM 8085 core |

## 4. Phased Implementation Plan for Antigravity (`agy`)

Execute one phase at a time, running automated tests before advancing to the next phase.

### Phase 1: Scaffold, Workspace Rules & Starter `.tti` Templates
- Initialize the directory structure, `.agents/rules/ceefax-rules.md`, and `generator/tti_builder.py`.
- Hand-craft valid starter `.tti` templates for `P100` (Index), `P302` (Football), `P401` (separated-mosaic UK weather map with 6 temperature slots), and `P888` (dad's 1980 8080/85 tribute).
- **Verification**: `pytest generator/tests/test_tti_builder.py` validates line lengths (40 chars max after decoding escapes), valid `.tti` headers, and Fastext `FL` links.

### Phase 2: Rust -> WebAssembly Core (`wasm-core`)
- Implement `tti_parser.rs` and `level1_decoder.rs` supporting alpha/mosaic colours, contiguous/separated 2×3 mosaics, double-height rows, flash, conceal/reveal, and hold-graphics.
- Implement `tti_generator.rs` so JSON payloads produced in the browser can be compiled straight into valid `.tti` text and rendered immediately.
- Add `cpu_8085.rs`: a clean, compact Intel 8085 subset emulator running a small assembled ROM routine that copies/formats a 960-byte frame buffer (used to drive Page 888 and an optional "8085 Hardware Monitor" drawer showing live `PC`, `A`, `HL` registers pulsing as pages load).
- Compile with `wasm-pack build --target web`.
- **Verification**: `cargo test` passes unit tests on `.tti` parsing, spacing-attribute rendering, double-height line skipping, and 8085 frame-copy execution.

### Phase 3: Authentic CRT Web Viewer (`/web`)
- Build a Vite + TypeScript frontend loading the WASM module and bundling the CC0 Bedstead font.
- Render the 40×24 grid onto an HTML5 Canvas with a crisp 4:3 television bezel option and toggleable CRT shader (subtle scanlines, slight phosphor bloom, gentle barrel curvature).
- Implement TV remote UX: 3-digit keyboard/on-screen number pad, green header page-hunt animation (~1.2 s rolling counter before lock), live ticking UK clock (`Sun 06 Dec 16:05/42`), automatic 18-second subpage cycling (`1/12`), `HOLD`, `REVEAL` (for quiz/pools spoilers), and coloured Fastext buttons (Red/Green/Yellow/Blue).
- Add an opt-in Web Audio API synthesizer generating muted 1980s "Pages from Ceefax" library-music chords or subtle 8080 square-wave audio cues.
- **Verification**: Run locally with `npm run dev`; verify via browser verification that navigating `100` -> `302` -> `401` -> `550` -> `888` works with keyboard and Fastext clicks without console errors.

### Phase 4: Live Content Engine (GitHub Actions + Chrome Built-in AI)
- **Serverless Scheduled Pipeline (`generator/`)**: Build Python modules for News (BBC RSS + `gemini-3.5-flash-lite` rewrite), Football & Pools (grounded Gemini query / open football JSON), UK Weather (Open-Meteo API mapped to `P401` coordinates), and Horoscopes (Gemini structured JSON output).
- **Workflow (`.github/workflows/update-pages.yml`)**: Run on a cron schedule (every 30 minutes, plus a manual `workflow_dispatch` trigger for Saturday matchdays) using repository secret `GEMINI_API_KEY`. Commit updated `/pages/*.tti` and `pages/manifest.json` cleanly.
- **Chrome Built-in AI Live Mode (`web/src/chromeLiveAi.ts`)**: Detect `'LanguageModel' in self` and check `LanguageModel.availability()`. When supported, expose a subtle `"LIVE LOCAL AI"` indicator on the bezel that lets the user click Refresh Live to pull fresh Open-Meteo weather or regenerate today's horoscopes / rewrite a pasted headline locally via Gemini Nano with a strict JSON Schema `responseConstraint`, compiled live by the WASM `tti_generator`. Show download progress cleanly if the browser is fetching the local model, and gracefully hide the toggle on unsupported browsers.
- **Verification**: Dry-run Python generator with a mock mode (`--dry-run`) and live API key; test Chrome live mode on `localhost` with fallback verified in a private/non-AI browser profile.

### Phase 5: GitHub Pages Deployment & VBIT2 Readiness
- Add `.github/workflows/deploy-site.yml` to compile Rust WASM, bundle `/web`, copy `/pages` into the published artifact, and deploy to GitHub Pages.
- Add a `README.md` documenting both the live web URL and the two-command VBIT2 service setup pointing at this repository's `/pages` folder.
- **Verification**: Clean CI build on push to `main`; live GitHub Pages site loads under HTTPS (enabling Chrome Built-in AI automatically) and fetches fresh `.tti` files.
