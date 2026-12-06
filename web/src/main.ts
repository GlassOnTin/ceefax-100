/**
 * BBC Ceefax 100 — Main Frontend Entry.
 *
 * Connects the Rust/WebAssembly teletext + Intel 8085A engine (`CeefaxEngine`)
 * to the 4:3 CRT SAA5050 canvas, remote control handset, Web Audio synth, and
 * progressive-enhancement live refresh / Chrome Built-in AI sub-editor.
 */

import initWasm, {
  CeefaxEngine,
  compileLiveHoroscopesTti,
  compileLiveNewsTti,
  compileLiveWeatherTti,
} from "./wasm-pkg/ceefax_wasm_core.js";
import { AudioSynth } from "./audioSynth";
import { CarouselController } from "./carousel";
import {
  composeLocalAiHoroscopesJson,
  composeLocalAiNewsJson,
  detectChromeLocalAi,
  fetchLiveUkWeatherJson,
} from "./chromeLiveAi";
import { CrtRenderer } from "./crtRenderer";
import { bindRemoteControls, RemoteAction } from "./remoteControl";

interface LoadedPageMeta {
  pageNumber: string;
  description: string;
  subpageCount: number;
  cycleSeconds: number;
  fastext: string[];
}

interface CpuTelemetry {
  pc: number;
  sp: number;
  a: number;
  f: number;
  bc: number;
  de: number;
  hl: number;
  im: number;
  halted: boolean;
  t_states: number;
  ale_pulses: number;
  frames_transferred: number;
}

function el<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (!node) {
    throw new Error(`Missing DOM element #${id}`);
  }
  return node as T;
}

async function bootstrap(): Promise<void> {
  const canvas = el<HTMLCanvasElement>("teletext-canvas");
  const crtGlass = el<HTMLDivElement>("crt-glass");
  const remoteLcd = el<HTMLDivElement>("remote-lcd");

  const ledHold = el<HTMLSpanElement>("led-hold");
  const ledReveal = el<HTMLSpanElement>("led-reveal");
  const led8085 = el<HTMLSpanElement>("led-8085");

  const btnHold = el<HTMLButtonElement>("btn-hold");
  const btnReveal = el<HTMLButtonElement>("btn-reveal");
  const btnMusic = el<HTMLButtonElement>("btn-music");
  const btnSfx = el<HTMLButtonElement>("btn-sfx");
  const btnCrtFx = el<HTMLButtonElement>("btn-crt-fx");
  const btn8085Drawer = el<HTMLButtonElement>("btn-8085-drawer");
  const btnLiveDrawer = el<HTMLButtonElement>("btn-live-drawer");

  const drawer8085 = el<HTMLElement>("drawer-8085");
  const drawerLive = el<HTMLElement>("drawer-live");
  const chkBusEnable = el<HTMLInputElement>("chk-bus-enable");
  const btnReplay8085 = el<HTMLButtonElement>("btn-replay-8085");

  const aiBadge = el<HTMLSpanElement>("ai-availability-badge");
  const liveStatus = el<HTMLSpanElement>("live-status-msg");
  const btnRefreshWeather = el<HTMLButtonElement>("btn-refresh-weather");
  const btnRegenHoroscopes = el<HTMLButtonElement>("btn-regen-horoscopes");
  const liveComposeBox = el<HTMLDivElement>("live-compose-box");
  const inputCustomHeadline = el<HTMLInputElement>("input-custom-headline");
  const btnComposeP109 = el<HTMLButtonElement>("btn-compose-p109");

  const renderer = new CrtRenderer(canvas);
  const carousel = new CarouselController();
  const audio = new AudioSynth();

  // Load Bedstead CC0 font, WASM binary, and VBIT2 /pages carousel in parallel
  await Promise.all([renderer.loadBedsteadFont(), initWasm()]);
  const engine = new CeefaxEngine();
  await carousel.loadInitialCarousel("./pages");

  // Support deep-linking via URL hash e.g. #302, #401, #888
  const hashPage = window.location.hash.replace("#", "").toUpperCase();
  const initialPage =
    /^[1-8][0-9]{2}$/.test(hashPage) && carousel.hasPage(hashPage) ? hashPage : "100";

  let slowBusReplay = false;

  function mountPageIntoWasm(pageCode: string): void {
    const tti = carousel.getPageTti(pageCode);
    if (!tti) {
      return;
    }
    const metaJson = engine.loadTti(tti);
    const meta = JSON.parse(metaJson) as LoadedPageMeta;
    carousel.setLoadedPageMeta(meta.subpageCount, meta.cycleSeconds);
    document.title = `BBC CEEFAX 1 — P${pageCode} ${meta.description}`;
    window.history.replaceState(null, "", `#${pageCode}`);
    updateStatusIndicators();
  }

  function updateStatusIndicators(): void {
    ledHold.classList.toggle("active", carousel.hold);
    btnHold.classList.toggle("active", carousel.hold);
    ledReveal.classList.toggle("active", carousel.reveal);
    btnReveal.classList.toggle("active", carousel.reveal);

    const p = carousel.getActivePage();
    const subIdx = carousel.getSubpageIndex() + 1;
    const subTot = carousel.getSubpageCount();
    remoteLcd.textContent = `P${p} · ${subIdx}/${subTot}`;
  }

  function update8085Readout(): void {
    if (drawer8085.hidden) {
      return;
    }
    const t = JSON.parse(engine.get8085Telemetry()) as CpuTelemetry;
    el("reg-pc").textContent = t.pc.toString(16).toUpperCase().padStart(4, "0");
    el("reg-sp").textContent = t.sp.toString(16).toUpperCase().padStart(4, "0");
    el("reg-a").textContent = t.a.toString(16).toUpperCase().padStart(2, "0");
    el("reg-psw").textContent = t.f.toString(16).toUpperCase().padStart(2, "0");
    el("reg-bc").textContent = t.bc.toString(16).toUpperCase().padStart(4, "0");
    el("reg-de").textContent = t.de.toString(16).toUpperCase().padStart(4, "0");
    el("reg-hl").textContent = t.hl.toString(16).toUpperCase().padStart(4, "0");
    el("reg-ale").textContent = t.ale_pulses.toLocaleString("en-GB");
    el("reg-tstates").textContent = t.t_states.toLocaleString("en-GB");
    el("reg-frames").textContent = String(t.frames_transferred);
  }

  // Initial page load
  if (initialPage !== "100") {
    carousel.startHunt(initialPage, 10);
  }
  mountPageIntoWasm(initialPage);

  function triggerFastext(slot: 0 | 1 | 2 | 3): void {
    const links = JSON.parse(
      engine.getSubpageFastext(carousel.getSubpageIndex()),
    ) as string[];
    const target = (links[slot] || "").toUpperCase();
    if (target && target !== "8FF" && carousel.hasPage(target)) {
      audio.playBeep(880 + slot * 110, 0.04);
      carousel.startHunt(target);
    } else {
      audio.playBeep(220, 0.08);
    }
  }

  function handleRemote(action: RemoteAction): void {
    switch (action.type) {
      case "digit": {
        const res = carousel.pushDigit(action.digit);
        audio.playBeep(res.validStart ? 1174.66 : 220, 0.03);
        if (res.completedTarget) {
          remoteLcd.textContent = `HUNT P${res.completedTarget}`;
        }
        break;
      }
      case "fastext":
        triggerFastext(action.slot);
        break;
      case "index":
        audio.playBeep(1046.5, 0.04);
        carousel.startHunt("100");
        break;
      case "tribute":
        audio.playBeep(1318.5, 0.04);
        carousel.startHunt("888");
        break;
      case "hold":
        carousel.toggleHold();
        audio.playBeep(783.99, 0.04);
        updateStatusIndicators();
        break;
      case "reveal":
        carousel.toggleReveal();
        audio.playBeep(987.77, 0.04);
        updateStatusIndicators();
        break;
      case "page-next":
        audio.playBeep(1046.5, 0.03);
        carousel.stepAdjacentPage(1);
        break;
      case "page-prev":
        audio.playBeep(932.33, 0.03);
        carousel.stepAdjacentPage(-1);
        break;
      case "sub-next":
        if (carousel.stepSubpage(1)) {
          engine.stageSubpageOn8085(carousel.getSubpageIndex());
          audio.playBeep(1174.66, 0.03);
          updateStatusIndicators();
        }
        break;
      case "sub-prev":
        if (carousel.stepSubpage(-1)) {
          engine.stageSubpageOn8085(carousel.getSubpageIndex());
          audio.playBeep(1046.5, 0.03);
          updateStatusIndicators();
        }
        break;
      case "music": {
        const on = audio.toggleMusic();
        btnMusic.textContent = on ? "MUSIC: ON" : "MUSIC: OFF";
        btnMusic.classList.toggle("active", on);
        break;
      }
      case "sfx": {
        const on = audio.toggleSfx();
        btnSfx.textContent = on ? "BEEPS: ON" : "BEEPS: OFF";
        btnSfx.classList.toggle("active", on);
        break;
      }
    }
  }

  bindRemoteControls(document, handleRemote);

  // Allow clicking Fastext labels or 3-digit page numbers directly on the CRT glass!
  canvas.addEventListener("click", (ev) => {
    const hit = renderer.hitTest(ev.clientX, ev.clientY);
    if (!hit) {
      return;
    }
    if (hit.kind === "fastext") {
      triggerFastext(hit.index as 0 | 1 | 2 | 3);
    } else if (hit.kind === "page") {
      if (carousel.hasPage(hit.page)) {
        audio.playBeep(1046.5, 0.04);
        carousel.startHunt(hit.page);
      } else {
        audio.playBeep(220, 0.08);
        liveStatus.textContent = `Page ${hit.page} is not in carousel (try 100-110, 302, 316, 324, 339, 401, 550, 888).`;
      }
    }
  });

  // Bezel toggles
  btnCrtFx.addEventListener("click", () => {
    const enabled = crtGlass.classList.toggle("crt-fx-on");
    btnCrtFx.classList.toggle("active", enabled);
  });

  btn8085Drawer.addEventListener("click", () => {
    drawer8085.hidden = !drawer8085.hidden;
    btn8085Drawer.classList.toggle("active", !drawer8085.hidden);
    update8085Readout();
  });

  btnLiveDrawer.addEventListener("click", () => {
    drawerLive.hidden = !drawerLive.hidden;
    btnLiveDrawer.classList.toggle("active", !drawerLive.hidden);
  });

  chkBusEnable.addEventListener("change", () => {
    const on = chkBusEnable.checked;
    engine.setBusMode(on);
    led8085.classList.toggle("active", on);
    if (on) {
      engine.stageSubpageOn8085(carousel.getSubpageIndex());
    }
  });

  btnReplay8085.addEventListener("click", () => {
    chkBusEnable.checked = true;
    engine.setBusMode(true);
    led8085.classList.add("active");
    engine.stageSubpageOn8085(carousel.getSubpageIndex());
    slowBusReplay = true;
    audio.playBeep(1318.5, 0.03);
  });

  // Progressive-enhancement Chrome Built-in AI & Live Open-Meteo setup
  void (async () => {
    const avail = await detectChromeLocalAi();
    if (avail === "available" || avail === "downloadable" || avail === "downloading") {
      btnLiveDrawer.textContent = "LIVE LOCAL AI";
      aiBadge.textContent =
        avail === "available"
          ? "Gemini Nano: Ready (On-Device)"
          : "Gemini Nano: Downloadable";
      btnRegenHoroscopes.hidden = false;
      liveComposeBox.hidden = false;
    } else {
      aiBadge.textContent = "Open-Meteo Live Ready (Chrome AI not enabled)";
    }
  })();

  btnRefreshWeather.addEventListener("click", async () => {
    const p401Tpl = carousel.getPageTti("401");
    if (!p401Tpl) {
      return;
    }
    btnRefreshWeather.disabled = true;
    liveStatus.textContent = "Fetching live UK temperatures from Open-Meteo...";
    try {
      const weatherJson = await fetchLiveUkWeatherJson();
      const updatedTti = compileLiveWeatherTti(p401Tpl, weatherJson);
      carousel.upsertPageTti("401", updatedTti);
      carousel.startHunt("401", 350);
      liveStatus.textContent = "Updated Page 401 live via Open-Meteo + WASM TTI compiler.";
      audio.playBeep(1567.98, 0.05);
    } catch (err) {
      liveStatus.textContent = `Weather refresh failed: ${(err as Error).message}`;
    } finally {
      btnRefreshWeather.disabled = false;
    }
  });

  btnRegenHoroscopes.addEventListener("click", async () => {
    btnRegenHoroscopes.disabled = true;
    liveStatus.textContent = "Running on-device Gemini Nano for 12 zodiac signs...";
    try {
      const json = await composeLocalAiHoroscopesJson((pct) => {
        liveStatus.textContent = `Downloading Gemini Nano model (${pct}%)...`;
      });
      const tti = compileLiveHoroscopesTti(json);
      carousel.upsertPageTti("550", tti);
      carousel.startHunt("550", 350);
      liveStatus.textContent = "Regenerated Page 550 (12 signs) on-device.";
      audio.playBeep(1567.98, 0.05);
    } catch (err) {
      liveStatus.textContent = `Local AI error: ${(err as Error).message}`;
    } finally {
      btnRegenHoroscopes.disabled = false;
    }
  });

  btnComposeP109.addEventListener("click", async () => {
    const note = inputCustomHeadline.value.trim();
    if (!note) {
      liveStatus.textContent = "Enter a headline or note first.";
      return;
    }
    btnComposeP109.disabled = true;
    liveStatus.textContent = "Sub-editing onto Page 109 via on-device Gemini Nano...";
    try {
      const json = await composeLocalAiNewsJson(note, 0x109, (pct) => {
        liveStatus.textContent = `Downloading Gemini Nano model (${pct}%)...`;
      });
      const tti = compileLiveNewsTti(json);
      carousel.upsertPageTti("109", tti);
      carousel.startHunt("109", 350);
      liveStatus.textContent = "Published custom story onto Page 109 locally.";
      audio.playBeep(1567.98, 0.05);
    } catch (err) {
      liveStatus.textContent = `Local AI error: ${(err as Error).message}`;
    } finally {
      btnComposeP109.disabled = false;
    }
  });

  // Main 30 Hz PAL Teletext VBI refresh loop
  let lastPaintMs = 0;
  function frameLoop(nowMs: number): void {
    requestAnimationFrame(frameLoop);
    if (nowMs - lastPaintMs < 33) {
      return;
    }
    lastPaintMs = nowMs;

    const tick = carousel.tick(nowMs);
    if (tick.lockedPage) {
      mountPageIntoWasm(tick.lockedPage);
      audio.playBeep(1567.98, 0.035);
    } else if (tick.missingTarget) {
      audio.playBeep(220, 0.09);
      remoteLcd.textContent = `NO P${tick.missingTarget}`;
      liveStatus.textContent = `Page ${tick.missingTarget} not in broadcast carousel.`;
    } else if (tick.subpageAdvanced) {
      engine.stageSubpageOn8085(carousel.getSubpageIndex());
      updateStatusIndicators();
    }

    if (slowBusReplay) {
      // 9 instructions per byte * ~48 bytes/frame = ~432 instructions/frame (~20 frames = 0.65s live scan-in!)
      const done = engine.step8085(432);
      if (done) {
        slowBusReplay = false;
      }
    }

    const packed = engine.renderFrame(
      carousel.getSubpageIndex(),
      tick.header.left8,
      tick.header.pageLabel3,
      tick.header.date10,
      tick.header.clock8,
      tick.header.huntingGreen,
      carousel.reveal,
      !slowBusReplay,
    );
    const flashVisible = (nowMs % 1000) < 750;
    renderer.render(packed, flashVisible);
    update8085Readout();
  }

  requestAnimationFrame(frameLoop);
}

void bootstrap();
