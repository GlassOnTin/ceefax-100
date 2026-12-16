/**
 * BBC Ceefax 100 — Main Frontend Entry.
 *
 * Connects the Rust/WebAssembly Level 1 + Level 2.5 + Intel 8085A engine
 * (`CeefaxEngine`) to:
 * - 4:3 CRT SAA5050 / Hi-Text 32-colour CLUT canvas + BBC1 In-Vision Studio Clock (`MIX`)
 * - Multi-channel tuner (`CH1` local WASM carousel + `CH2..CH5` live WebSocket VBI streams)
 * - Live Wire: the news magazine rebuilt in the browser from the BBC's current RSS feeds
 * - Automatic browser CORS live sync (Open-Meteo Weather, ESPN Scores, ECB FX)
 * - Optional Chrome Built-in AI (`LanguageModel` / Gemini Nano) on-device sub-editor
 */

import initWasm, {
  CeefaxEngine,
  compileLiveFxTti,
  compileLiveHoroscopesTti,
  compileLiveNewsTti,
  compileLiveScoresTti,
  compileLiveWeatherTti,
  patchTtiRows,
} from "./wasm-pkg/ceefax_wasm_core.js";
import { AudioSynth } from "./audioSynth";
import { CarouselController, parsePageFromHash, parseSubpageFromHash } from "./carousel";
import { extractTelesoftwarePayload } from "./telesoftware";
import {
  composeLocalAiHoroscopesJson,
  composeLocalAiNewsJson,
  detectChromeLocalAi,
  fetchLiveEspnScoresJson,
  fetchLiveGbpFxJson,
  fetchLiveUkWeatherJson,
} from "./chromeLiveAi";
import { customRelay, flattenPatches, runLiveWire, type LiveWireReport } from "./liveWire";
import { CrtRenderer, PaletteState } from "./crtRenderer";
import { bindRemoteControls, RemoteAction } from "./remoteControl";
import { bindSourcesDialog } from "./sourcesModal";
import { TV_CHANNELS, WebSocketTeletextTuner } from "./wsStreamClient";

interface LoadedPageMeta {
  pageNumber: string;
  description: string;
  subpageCount: number;
  cycleSeconds: number;
  pageStatus: number;
  hasLevel25: boolean;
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

  const ledPower = el<HTMLSpanElement>("led-power");
  const ledMix = el<HTMLSpanElement>("led-mix");
  const ledHold = el<HTMLSpanElement>("led-hold");
  const ledReveal = el<HTMLSpanElement>("led-reveal");
  const led8085 = el<HTMLSpanElement>("led-8085");

  const selChannel = el<HTMLSelectElement>("sel-channel");
  const btnLevelMode = el<HTMLButtonElement>("btn-level-mode");
  const btnMix = el<HTMLButtonElement>("btn-mix");
  const btnFlash150 = el<HTMLButtonElement>("btn-flash150");
  const btnHold = el<HTMLButtonElement>("btn-hold");
  const btnReveal = el<HTMLButtonElement>("btn-reveal");
  const btnMusic = el<HTMLButtonElement>("btn-music");
  const btnSfx = el<HTMLButtonElement>("btn-sfx");
  const btnCrtFx = el<HTMLButtonElement>("btn-crt-fx");
  const btn8085Drawer = el<HTMLButtonElement>("btn-8085-drawer");
  const btnLiveDrawer = el<HTMLButtonElement>("btn-live-drawer");
  const btnOpenSources = el<HTMLButtonElement>("btn-open-sources");
  const btnCloseSources = el<HTMLButtonElement>("btn-close-sources");
  const sourcesDialog = el<HTMLDialogElement>("sources-dialog");
  const sourcesDialogBody = el<HTMLDivElement>("sources-dialog-body");

  const drawer8085 = el<HTMLElement>("drawer-8085");
  const drawerLive = el<HTMLElement>("drawer-live");
  const chkBusEnable = el<HTMLInputElement>("chk-bus-enable");
  const btnReplay8085 = el<HTMLButtonElement>("btn-replay-8085");

  const aiBadge = el<HTMLSpanElement>("ai-availability-badge");
  const liveStatus = el<HTMLSpanElement>("live-status-msg");
  const btnRefreshWeather = el<HTMLButtonElement>("btn-refresh-weather");
  const chkLiveWireRelays = el<HTMLInputElement>("chk-livewire-relays");
  const liveNewsMsg = el<HTMLSpanElement>("live-news-msg");
  const btnRegenHoroscopes = el<HTMLButtonElement>("btn-regen-horoscopes");
  const liveComposeBox = el<HTMLDivElement>("live-compose-box");
  const inputCustomHeadline = el<HTMLInputElement>("input-custom-headline");
  const btnComposeP109 = el<HTMLButtonElement>("btn-compose-p109");
  const contextBar = el<HTMLElement>("context-bar");

  const renderer = new CrtRenderer(canvas);
  const carousel = new CarouselController();
  const audio = new AudioSynth();

  await Promise.all([renderer.loadBedsteadFont(), initWasm()]);
  const engine = new CeefaxEngine();
  await carousel.loadInitialCarousel("./pages");

  let activeChannelIdx = 0; // 0 = CH1 CEEFAX 100 (local WASM)
  let wsDigitBuffer = "";
  let slowBusReplay = false;
  let mixMode = false;
  let currentBoxedMode = false;
  let tvPoweredOn = true;
  let staticUntilMs = performance.now() + 180;
  let powerOffAtMs = 0;
  let channelOsdText: string | null = "CH1 CEEFAX 100";
  let channelOsdUntilMs = performance.now() + 2200;

  const wsTuner = new WebSocketTeletextTuner(
    engine,
    (msg) => {
      liveStatus.textContent = msg;
    },
    (lockedHex, boxed) => {
      currentBoxedMode = boxed;
      remoteLcd.textContent = `WS P${lockedHex}`;
      window.history.replaceState(null, "", `#page=${lockedHex}`);
      updateStatusIndicators();
    },
  );

  const hashPage = parsePageFromHash(window.location.hash);
  const hashSubpage = parseSubpageFromHash(window.location.hash);
  const initialPage = hashPage && carousel.hasPage(hashPage) ? hashPage : "100";

  const ZODIAC_LABELS = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"] as const;

  function triggerBlobDownload(filename: string, bytes: BlobPart, mime: string): void {
    const blob = new Blob([bytes], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function renderContextBar(pageCode: string): void {
    contextBar.replaceChildren();
    if (isWebSocketChannel()) {
      contextBar.hidden = true;
      return;
    }
    if (pageCode === "550" || pageCode === "551") {
      const lbl = document.createElement("span");
      lbl.className = "context-label";
      lbl.textContent = "SIGN JUMP (550):";
      contextBar.appendChild(lbl);
      const curSub = carousel.getSubpageIndex();
      ZODIAC_LABELS.forEach((name, idx) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "mini-btn" + (pageCode === "550" && curSub === idx ? " accent" : "");
        btn.textContent = `${idx + 1} ${name}`;
        btn.addEventListener("click", () => {
          audio.playBeep(1174.66, 0.03);
          if (carousel.getActivePage() !== "550") {
            carousel.jumpImmediate("550");
            mountPageIntoWasm("550");
          }
          carousel.setSubpageIndex(idx);
          engine.stageSubpageOn8085(idx);
          window.history.replaceState(null, "", `#page=550/${idx + 1}`);
          updateStatusIndicators();
          renderContextBar("550");
        });
        contextBar.appendChild(btn);
      });
      contextBar.hidden = false;
      return;
    }
    if (pageCode === "700" || pageCode === "701") {
      const p701 = carousel.getPageTti("701");
      const parsed = p701 ? extractTelesoftwarePayload(p701) : null;
      if (!parsed) {
        contextBar.hidden = true;
        return;
      }
      const lbl = document.createElement("span");
      lbl.className = "context-label";
      lbl.textContent = `TELESOFTWARE ${parsed.programName}:`;
      const badge = document.createElement("span");
      badge.className = "ai-badge";
      badge.textContent = `CRC=${parsed.computedCrc} ${parsed.crcValid ? "VERIFIED" : "MISMATCH"} · ${parsed.programBytes.length}B`;
      const btnBin = document.createElement("button");
      btnBin.type = "button";
      btnBin.className = "mini-btn accent";
      btnBin.textContent = `Save ${parsed.programName}.bbc (BBC BASIC II)`;
      btnBin.addEventListener("click", () => {
        audio.playBeep(1318.5, 0.04);
        const copy = new Uint8Array(parsed.programBytes.length);
        copy.set(parsed.programBytes);
        triggerBlobDownload(`${parsed.programName}.bbc`, copy.buffer, "application/octet-stream");
      });
      const btnBas = document.createElement("button");
      btnBas.type = "button";
      btnBas.className = "mini-btn";
      btnBas.textContent = `Save ${parsed.programName}.bas (ASCII)`;
      btnBas.addEventListener("click", () => {
        audio.playBeep(1174.66, 0.04);
        triggerBlobDownload(`${parsed.programName}.bas`, parsed.sourceListing, "text/plain;charset=ascii");
      });
      contextBar.append(lbl, badge, btnBin, btnBas);
      contextBar.hidden = false;
      return;
    }
    contextBar.hidden = true;
  }

  function isWebSocketChannel(): boolean {
    return TV_CHANNELS[activeChannelIdx]?.mode === "websocket";
  }

  function mountPageIntoWasm(pageCode: string): void {
    const tti = carousel.getPageTti(pageCode);
    if (!tti) {
      return;
    }
    const metaJson = engine.loadTti(tti);
    const meta = JSON.parse(metaJson) as LoadedPageMeta;
    carousel.setLoadedPageMeta(meta.subpageCount, meta.cycleSeconds);
    currentBoxedMode = (meta.pageStatus & 0x0030) !== 0;
    document.title = `BBC CEEFAX 1 — P${pageCode} ${meta.description}`;
    window.history.replaceState(null, "", `#page=${pageCode}`);
    updateStatusIndicators();
    renderContextBar(pageCode);
  }

  function switchChannel(newIdx: number): void {
    activeChannelIdx = Math.max(0, Math.min(TV_CHANNELS.length - 1, newIdx));
    selChannel.value = String(activeChannelIdx);
    const preset = TV_CHANNELS[activeChannelIdx];
    staticUntilMs = performance.now() + 260;
    channelOsdText = preset.name;
    channelOsdUntilMs = performance.now() + 2600;
    wsDigitBuffer = "";
    audio.playBeep(987.77, 0.04);

    if (preset.mode === "websocket") {
      wsTuner.connect(preset, carousel.getActivePage());
      remoteLcd.textContent = `WS P${wsTuner.getTargetPageHex()}`;
    } else {
      wsTuner.disconnect();
      mountPageIntoWasm(carousel.getActivePage());
    }
    renderContextBar(carousel.getActivePage());
    updateStatusIndicators();
  }

  function updateStatusIndicators(): void {
    const holdOn = isWebSocketChannel() ? wsTuner.hold : carousel.hold;
    ledPower.classList.toggle("active", tvPoweredOn);
    ledMix.classList.toggle("active", mixMode || currentBoxedMode);
    btnMix.classList.toggle("active", mixMode);
    ledHold.classList.toggle("active", holdOn);
    btnHold.classList.toggle("active", holdOn);
    ledReveal.classList.toggle("active", carousel.reveal);
    btnReveal.classList.toggle("active", carousel.reveal);

    if (!tvPoweredOn) {
      remoteLcd.textContent = "STANDBY";
      return;
    }
    if (isWebSocketChannel()) {
      remoteLcd.textContent = `${wsTuner.searching ? "HUNT" : "WS"} P${wsTuner.getTargetPageHex()}`;
      return;
    }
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

  if (initialPage !== "100") {
    carousel.startHunt(initialPage, 10);
  }
  mountPageIntoWasm(initialPage);
  if (hashSubpage !== null) {
    carousel.setSubpageIndex(hashSubpage);
    engine.stageSubpageOn8085(carousel.getSubpageIndex());
    updateStatusIndicators();
    renderContextBar(initialPage);
  }

  window.addEventListener("hashchange", () => {
    const target = parsePageFromHash(window.location.hash);
    const subIdx = parseSubpageFromHash(window.location.hash);
    if (!target) return;
    if (isWebSocketChannel()) {
      wsTuner.requestPage(target);
    } else if (target !== carousel.getActivePage() && carousel.hasPage(target)) {
      carousel.startHunt(target);
    } else if (subIdx !== null && target === carousel.getActivePage()) {
      carousel.setSubpageIndex(subIdx);
      engine.stageSubpageOn8085(carousel.getSubpageIndex());
      updateStatusIndicators();
      renderContextBar(target);
    }
  });

  function navigateToPage(targetHex: string): void {
    const clean = targetHex.toUpperCase();
    if (clean === "8FF" || clean === "000") return;
    if (isWebSocketChannel()) {
      audio.playBeep(1046.5, 0.04);
      wsTuner.requestPage(clean);
      updateStatusIndicators();
    } else if (carousel.hasPage(clean)) {
      audio.playBeep(1046.5, 0.04);
      carousel.startHunt(clean);
    } else {
      audio.playBeep(220, 0.08);
      liveStatus.textContent = `Page ${clean} not in CH1 carousel (${carousel.getPageCount()} pages; see 199 A-Z).`;
    }
  }

  function triggerFastext(slot: 0 | 1 | 2 | 3): void {
    if (!tvPoweredOn) return;
    const subIdx = isWebSocketChannel() ? 0 : carousel.getSubpageIndex();
    const links = JSON.parse(engine.getSubpageFastext(subIdx)) as string[];
    const target = (links[slot] || "").toUpperCase();
    if (target && target !== "8FF") {
      navigateToPage(target);
    } else {
      audio.playBeep(220, 0.08);
    }
  }

  function handleRemote(action: RemoteAction): void {
    if (action.type === "power") {
      tvPoweredOn = !tvPoweredOn;
      if (tvPoweredOn) {
        staticUntilMs = performance.now() + 260;
        audio.playBeep(1046.5, 0.04);
      } else {
        powerOffAtMs = performance.now();
        audio.playBeep(330, 0.06);
      }
      updateStatusIndicators();
      return;
    }

    if (!tvPoweredOn) {
      return;
    }

    switch (action.type) {
      case "digit": {
        if (isWebSocketChannel()) {
          if (wsDigitBuffer.length === 0 && (action.digit === "0" || action.digit === "9")) {
            audio.playBeep(220, 0.04);
            return;
          }
          wsDigitBuffer += action.digit;
          audio.playBeep(1174.66, 0.03);
          if (wsDigitBuffer.length === 3) {
            const target = wsDigitBuffer;
            wsDigitBuffer = "";
            wsTuner.requestPage(target);
            updateStatusIndicators();
          }
        } else {
          const res = carousel.pushDigit(action.digit);
          audio.playBeep(res.validStart ? 1174.66 : 220, 0.03);
          if (res.completedTarget) {
            remoteLcd.textContent = `HUNT P${res.completedTarget}`;
          }
        }
        break;
      }
      case "fastext":
        triggerFastext(action.slot);
        break;
      case "index":
        navigateToPage("100");
        break;
      case "tribute":
        navigateToPage("888");
        break;
      case "mix":
        mixMode = !mixMode;
        audio.playBeep(880, 0.035);
        updateStatusIndicators();
        break;
      case "hold":
        if (isWebSocketChannel()) {
          wsTuner.toggleHold();
        } else {
          carousel.toggleHold();
        }
        audio.playBeep(783.99, 0.04);
        updateStatusIndicators();
        break;
      case "reveal":
        carousel.toggleReveal();
        audio.playBeep(987.77, 0.04);
        updateStatusIndicators();
        break;
      case "page-next":
        if (isWebSocketChannel()) {
          const nextDec = Math.min(888, (parseInt(wsTuner.getTargetPageHex(), 10) || 100) + 1);
          wsTuner.requestPage(String(nextDec));
          updateStatusIndicators();
        } else {
          audio.playBeep(1046.5, 0.03);
          carousel.stepAdjacentPage(1);
        }
        break;
      case "page-prev":
        if (isWebSocketChannel()) {
          const prevDec = Math.max(100, (parseInt(wsTuner.getTargetPageHex(), 10) || 100) - 1);
          wsTuner.requestPage(String(prevDec));
          updateStatusIndicators();
        } else {
          audio.playBeep(932.33, 0.03);
          carousel.stepAdjacentPage(-1);
        }
        break;
      case "sub-next":
        if (!isWebSocketChannel() && carousel.stepSubpage(1)) {
          engine.stageSubpageOn8085(carousel.getSubpageIndex());
          audio.playBeep(1174.66, 0.03);
          updateStatusIndicators();
          if (carousel.getActivePage() === "550") renderContextBar("550");
        }
        break;
      case "sub-prev":
        if (!isWebSocketChannel() && carousel.stepSubpage(-1)) {
          engine.stageSubpageOn8085(carousel.getSubpageIndex());
          audio.playBeep(1046.5, 0.03);
          updateStatusIndicators();
          if (carousel.getActivePage() === "550") renderContextBar("550");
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

  selChannel.addEventListener("change", () => {
    switchChannel(parseInt(selChannel.value, 10) || 0);
  });

  btnLevelMode.addEventListener("click", () => {
    const nextLvl = engine.getRenderLevel() >= 2 ? 1 : 2;
    engine.setRenderLevel(nextLvl);
    btnLevelMode.textContent = nextLvl === 2 ? "LVL 2.5" : "LVL 1";
    btnLevelMode.classList.toggle("active", nextLvl === 2);
    audio.playBeep(nextLvl === 2 ? 1318.5 : 880, 0.035);
  });

  btnFlash150.addEventListener("click", () => {
    if (!tvPoweredOn) return;
    navigateToPage("150");
  });

  canvas.addEventListener("click", (ev) => {
    if (!tvPoweredOn) return;
    const hit = renderer.hitTest(ev.clientX, ev.clientY);
    if (!hit) return;
    if (hit.kind === "fastext") {
      triggerFastext(hit.index as 0 | 1 | 2 | 3);
    } else if (hit.kind === "page") {
      navigateToPage(hit.page);
    }
  });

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

  bindSourcesDialog({
    dialog: sourcesDialog,
    body: sourcesDialogBody,
    openButton: btnOpenSources,
    closeButton: btnCloseSources,
    onJumpToPage: (pageCode) => {
      if (!tvPoweredOn) {
        tvPoweredOn = true;
      }
      if (isWebSocketChannel()) {
        switchChannel(0);
      }
      if (pageCode === "695") {
        audio.playBeep(1174.66, 0.03);
        carousel.jumpImmediate("695");
        mountPageIntoWasm("695");
        carousel.setSubpageIndex(1);
        engine.stageSubpageOn8085(1);
        window.history.replaceState(null, "", "#page=695/2");
        updateStatusIndicators();
        renderContextBar("695");
        return;
      }
      navigateToPage(pageCode);
    },
  });

  chkBusEnable.addEventListener("change", () => {
    const on = chkBusEnable.checked;
    engine.setBusMode(on);
    led8085.classList.toggle("active", on);
    if (on && !isWebSocketChannel()) {
      engine.stageSubpageOn8085(carousel.getSubpageIndex());
    }
  });

  btnReplay8085.addEventListener("click", () => {
    if (isWebSocketChannel()) return;
    chkBusEnable.checked = true;
    engine.setBusMode(true);
    led8085.classList.add("active");
    engine.stageSubpageOn8085(carousel.getSubpageIndex());
    slowBusReplay = true;
    audio.playBeep(1318.5, 0.03);
  });

  // Live sync for the feeds a browser can read: the news magazine from the BBC's
  // RSS feeds, Open-Meteo weather, ESPN scores and ECB FX.
  async function autoSyncLiveCorsFeeds(): Promise<void> {
    const tasks: Array<Promise<void>> = [
      refreshLiveNews(),
      (async () => {
        const p401Tpl = carousel.getPageTti("401");
        if (!p401Tpl) return;
        const wJson = await fetchLiveUkWeatherJson();
        carousel.upsertPageTti("401", compileLiveWeatherTti(p401Tpl, wJson));
        if (!isWebSocketChannel() && carousel.getActivePage() === "401") {
          mountPageIntoWasm("401");
        }
      })(),
      (async () => {
        const scoresJson = await fetchLiveEspnScoresJson();
        if (!scoresJson) return;
        carousel.upsertPageTti("316", compileLiveScoresTti(scoresJson));
        if (!isWebSocketChannel() && carousel.getActivePage() === "316") {
          mountPageIntoWasm("316");
        }
      })(),
      (async () => {
        const fxJson = await fetchLiveGbpFxJson();
        if (!fxJson) return;
        carousel.upsertPageTti("220", compileLiveFxTti(fxJson));
        if (!isWebSocketChannel() && carousel.getActivePage() === "220") {
          mountPageIntoWasm("220");
        }
      })(),
    ];
    await Promise.allSettled(tasks);
  }

  const RELAY_SETTING = "ceefax.live-wire.relays";

  function relaysAllowed(): boolean {
    try {
      return window.localStorage.getItem(RELAY_SETTING) !== "0";
    } catch {
      return true;
    }
  }

  function describeLiveWire(report: LiveWireReport): string {
    if (!report.feedItems) {
      return "Live news: the BBC feed relay did not answer, so the broadcast pages stay.";
    }
    const parts = [
      `${report.feedItems} stories in the live feeds`,
      `${report.keptFromBroadcast} kept in full from the broadcast`,
      `${report.refetchedInFull} refetched in full`,
      `${report.refetchedAsSummary} printed from the RSS summary`,
      `${report.updatedPages.length} pages rebuilt`,
    ];
    let text = `Live news: ${parts.join(", ")}.`;
    if (report.errors.length) {
      text += ` ${report.errors.join("; ")}.`;
    }
    return text;
  }

  /** Rebuild the news magazine in the browser from the BBC's current RSS feeds. */
  async function refreshLiveNews(): Promise<void> {
    if (isWebSocketChannel()) return;
    liveNewsMsg.textContent = "Live news: reading the BBC feeds...";
    const ownRelay = customRelay(new URLSearchParams(window.location.search).get("relay") ?? "");
    const report = await runLiveWire(
      {
        getPage: (pageCode) => carousel.getPageTti(pageCode),
        putPage: (pageCode, tti) => {
          carousel.upsertPageTti(pageCode, tti);
          if (carousel.getActivePage() === pageCode) {
            mountPageIntoWasm(pageCode);
          }
        },
        patchRows: (tti, subpageIndex, patches) =>
          patchTtiRows(tti, subpageIndex, flattenPatches(patches)),
      },
      {
        allowRelays: chkLiveWireRelays.checked,
        includeSections: true,
        relays: ownRelay ? [ownRelay] : undefined,
      },
    );
    liveNewsMsg.textContent = describeLiveWire(report);
  }

  chkLiveWireRelays.checked = relaysAllowed();
  chkLiveWireRelays.addEventListener("change", () => {
    try {
      window.localStorage.setItem(RELAY_SETTING, chkLiveWireRelays.checked ? "1" : "0");
    } catch {
      // the choice still applies for this visit when storage is blocked
    }
  });

  window.setTimeout(() => {
    void autoSyncLiveCorsFeeds();
  }, 500);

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
      aiBadge.textContent = `${carousel.getPageCount()} pages + Live News/Weather/Scores/FX`;
    }
  })();

  btnRefreshWeather.addEventListener("click", async () => {
    btnRefreshWeather.disabled = true;
    liveStatus.textContent = "Syncing live news, UK Weather, Scores & FX...";
    try {
      await autoSyncLiveCorsFeeds();
      if (!isWebSocketChannel()) {
        carousel.startHunt("401", 260);
      }
      liveStatus.textContent = "Synced live P401 Weather, P316 Scores & P220 FX.";
      audio.playBeep(1567.98, 0.05);
    } catch (err) {
      liveStatus.textContent = `Refresh failed: ${(err as Error).message}`;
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
      carousel.upsertPageTti("550", compileLiveHoroscopesTti(json));
      if (!isWebSocketChannel()) {
        carousel.startHunt("550", 280);
      }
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
      carousel.upsertPageTti("109", compileLiveNewsTti(json));
      if (!isWebSocketChannel()) {
        carousel.startHunt("109", 280);
      }
      liveStatus.textContent = "Published custom story onto Page 109 locally.";
      audio.playBeep(1567.98, 0.05);
    } catch (err) {
      liveStatus.textContent = `Local AI error: ${(err as Error).message}`;
    } finally {
      btnComposeP109.disabled = false;
    }
  });

  let lastPaintMs = 0;
  function frameLoop(nowMs: number): void {
    requestAnimationFrame(frameLoop);
    if (nowMs - lastPaintMs < 33) {
      return;
    }
    lastPaintMs = nowMs;

    if (!tvPoweredOn) {
      const prog = Math.min(1, (nowMs - powerOffAtMs) / 260);
      renderer.render(new Uint8Array(25 * 40 * 8), {
        flashVisible: true,
        mixMode: false,
        boxedPageMode: false,
        powerState: "off",
        powerAnimProgress: prog,
      });
      return;
    }

    if (nowMs < staticUntilMs) {
      renderer.render(new Uint8Array(25 * 40 * 8), {
        flashVisible: true,
        mixMode: false,
        boxedPageMode: false,
        powerState: "static",
      });
      return;
    }

    const osd = nowMs < channelOsdUntilMs ? channelOsdText : null;

    if (isWebSocketChannel()) {
      const targetHex = wsTuner.getTargetPageHex();
      const left8 =
        wsDigitBuffer.length > 0
          ? `P${wsDigitBuffer.padEnd(3, "-")}   `
          : wsTuner.searching
            ? `P${targetHex}   `
            : wsTuner.hold
              ? "  HOLD  "
              : `  P${targetHex}  `;
      const huntingGreen = wsDigitBuffer.length > 0 || wsTuner.searching;

      const packed = engine.renderFrame(
        0,
        left8,
        wsTuner.getRollingPageLabel(),
        "          ",
        "        ",
        huntingGreen,
        carousel.reveal,
        true,
        true,
      );
      const pal = JSON.parse(engine.getPaletteState()) as PaletteState;
      renderer.render(packed, {
        flashVisible: (nowMs % 1000) < 750,
        mixMode,
        boxedPageMode: currentBoxedMode,
        powerState: "on",
        paletteState: pal,
        channelOsd: osd,
      });
      return;
    }

    const tick = carousel.tick(nowMs);
    if (tick.lockedPage) {
      mountPageIntoWasm(tick.lockedPage);
      audio.playBeep(1567.98, 0.035);
    } else if (tick.missingTarget) {
      audio.playBeep(220, 0.09);
      remoteLcd.textContent = `NO P${tick.missingTarget}`;
      liveStatus.textContent = `Page ${tick.missingTarget} not in broadcast (see P199 A-Z).`;
    } else if (tick.subpageAdvanced) {
      engine.stageSubpageOn8085(carousel.getSubpageIndex());
      updateStatusIndicators();
      if (carousel.getActivePage() === "550") {
        renderContextBar("550");
      }
    }

    if (slowBusReplay) {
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
      false,
    );
    const pal = JSON.parse(engine.getPaletteState()) as PaletteState;
    renderer.render(packed, {
      flashVisible: (nowMs % 1000) < 750,
      mixMode,
      boxedPageMode: currentBoxedMode,
      powerState: "on",
      paletteState: pal,
      channelOsd: osd,
    });
    update8085Readout();
  }

  requestAnimationFrame(frameLoop);
}

void bootstrap();
