/**
 * Complete directory of upstream data feeds, relays, AI processors,
 * curated/synthetic pages, external WebSocket streams, and technical credits
 * presented by Ceefax 100.
 */

export type SourceCategoryKind = "live" | "ai" | "editorial" | "credits";

export interface SourceLink {
  label: string;
  url: string;
}

export interface SourceEntry {
  name: string;
  badge: string;
  pageRange: string;
  quickJumpPages: string[];
  summary: string;
  links: SourceLink[];
}

export interface SourceGroup {
  id: string;
  title: string;
  kind: SourceCategoryKind;
  subtitle: string;
  entries: SourceEntry[];
}

export const SOURCE_GROUPS: readonly SourceGroup[] = [
  {
    id: "live-feeds",
    title: "Live Broadcast & Public Data Feeds",
    kind: "live",
    subtitle:
      "Refreshed automatically by scheduled GitHub Actions runs, and synced directly in the browser on startup where CORS permits.",
    entries: [
      {
        name: "BBC News, Regional, Politics, Tech, Business, Sport & Arts RSS",
        badge: "LIVE RSS",
        pageRange: "P100-P119, P141-P160, P201-P203, P300-P310, P340-P370, P500-P526",
        quickJumpPages: ["101", "115", "141", "201", "302", "501"],
        summary:
          "Headlines, standfirsts, and story links come from 17 official BBC RSS feeds (UK, Top, World, Politics, Tech, Science, Business, Scotland, Wales, N. Ireland, England, Football, Sport, Cricket, F1, Rugby Union, Entertainment). GitHub Actions also extracts BBC article body blocks for lead/depth stories; offline slots fall back to static wire templates.",
        links: [
          { label: "BBC News RSS Guide", url: "https://www.bbc.co.uk/news/10628494" },
          { label: "UK News Feed", url: "https://feeds.bbci.co.uk/news/uk/rss.xml" },
          { label: "Football Feed", url: "https://feeds.bbci.co.uk/sport/football/rss.xml" },
        ],
      },
      {
        name: "ESPN UK & European Football Scoreboards and Tables",
        badge: "LIVE API",
        pageRange: "P316, P324 (plus illustrative pools selection on P339)",
        quickJumpPages: ["316", "324", "339"],
        summary:
          "Live scores, scorers, kick-offs, and standings across the Premier League, Champions League, FA Cup, Carabao Cup, EFL Championship, League One, and Scottish Premiership are polled in scheduled runs and directly in the browser for P316. P339 Saturday Pools uses finished P316 matches (or sample fixtures if fewer than 6 have finished) strictly as an illustrative coupon check.",
        links: [
          { label: "ESPN UK Football", url: "https://www.espn.co.uk/football/" },
          {
            label: "PL Scoreboard API",
            url: "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard",
          },
          {
            label: "PL Standings API",
            url: "https://site.api.espn.com/apis/v2/sports/soccer/eng.1/standings",
          },
        ],
      },
      {
        name: "Open-Meteo UK Weather, Alpine Snow, Resorts & Marine Sea Areas",
        badge: "LIVE API",
        pageRange: "P401-P404, P420 (plus weather-derived airport status on P440)",
        quickJumpPages: ["401", "403", "404", "420", "440"],
        summary:
          "Current temperatures, WMO conditions, and 5-day city outlooks (P401-P403), European ski/holiday resorts (P420), and coastal Shipping Forecast wind/wave/visibility readings (P404) come from Open-Meteo. P401 also refreshes directly in the browser. P440 airport status flags (e.g. fog, de-icing, gusts, on time) are derived locally from city weather rather than live ATC flight feeds.",
        links: [
          { label: "Open-Meteo Forecast", url: "https://open-meteo.com/" },
          { label: "Open-Meteo Marine", url: "https://open-meteo.com/en/docs/marine-weather-api" },
        ],
      },
      {
        name: "UK Environment Agency Flood Monitoring & Travel Bulletin",
        badge: "LIVE API + EDITORIAL",
        pageRange: "P430",
        quickJumpPages: ["430"],
        summary:
          "Live England flood warning and alert counts (rows 17-18) come from the Environment Agency Flood Monitoring API during scheduled builds. The railway, trunk-road, and ferry notices above them are seasonal editorial advisories.",
        links: [
          {
            label: "EA Flood Monitoring Docs",
            url: "https://environment.data.gov.uk/flood-monitoring/doc/reference",
          },
          {
            label: "Active Floods Endpoint",
            url: "https://environment.data.gov.uk/flood-monitoring/id/floods",
          },
        ],
      },
      {
        name: "Frankfurter European Central Bank Sterling FX Rates",
        badge: "LIVE API",
        pageRange: "P220",
        quickJumpPages: ["220"],
        summary:
          "Daily ECB reference exchange rates against GBP (USD, EUR, JPY, CHF, AUD, CAD, SEK, NOK, NZD, PLN) updated during scheduled runs and directly in the browser on load.",
        links: [{ label: "Frankfurter FX API", url: "https://frankfurter.dev/" }],
      },
      {
        name: "Apple Music / iTunes UK Top Singles & Albums",
        badge: "LIVE RSS",
        pageRange: "P528",
        quickJumpPages: ["528"],
        summary:
          "UK most-played singles and albums fetched from Apple Marketing Tools RSS (with iTunes GB RSS fallback) during scheduled builds, or a static seasonal chart when offline.",
        links: [
          { label: "Apple Marketing Tools", url: "https://rss.applemarketingtools.com/" },
          {
            label: "iTunes GB Top Songs JSON",
            url: "https://itunes.apple.com/gb/rss/topsongs/limit=12/json",
          },
        ],
      },
      {
        name: "TVMaze UK Television Schedule",
        badge: "LIVE API",
        pageRange: "P600-P606",
        quickJumpPages: ["600", "601", "605", "606"],
        summary:
          "BBC One, BBC Two, ITV1, Channel 4, Channel 5, and Now/Next picks are populated from TVMaze's GB schedule during scheduled builds, filling daytime gaps with baseline UK schedules if sparse.",
        links: [
          { label: "TVMaze API", url: "https://www.tvmaze.com/api" },
          { label: "GB Schedule Endpoint", url: "https://api.tvmaze.com/schedule?country=GB" },
        ],
      },
      {
        name: "Wikimedia On This Day Almanac",
        badge: "LIVE API",
        pageRange: "P190",
        quickJumpPages: ["190"],
        summary:
          "Historical milestones for the current UTC calendar date fetched from Wikimedia's English On This Day feed (with a built-in UK broadcast-history fallback when offline).",
        links: [
          {
            label: "Wikimedia Feed API",
            url: "https://api.wikimedia.org/wiki/Feed_API/Reference/On_this_day",
          },
        ],
      },
    ],
  },
  {
    id: "ai-and-relays",
    title: "AI Sub-Editing & Browser CORS Relays",
    kind: "ai",
    subtitle:
      "How teletext column-fit condensation and live browser refreshes operate without shipping private API keys to visitors.",
    entries: [
      {
        name: "xAI Grok Structured JSON Sub-Editor (Scheduled Actions)",
        badge: "SERVER AI",
        pageRange: "P104-P109, P550",
        quickJumpPages: ["104", "550"],
        summary:
          "GitHub Actions calls xAI Grok (or Google Gemini if configured) with strict JSON schemas to condense scraped BBC lead stories into 38-column Ceefax copy (P104-P109) and compose the daily 12-sign Stargazer horoscopes (P550). No API key is exposed in the frontend.",
        links: [{ label: "xAI API Docs", url: "https://docs.x.ai/" }],
      },
      {
        name: "Chrome Built-in AI (On-Device LanguageModel / Gemini Nano)",
        badge: "LOCAL AI",
        pageRange: "P109, P550 (on demand)",
        quickJumpPages: ["109", "550"],
        summary:
          "On Chrome desktops where window.LanguageModel is available, opening the LIVE FEED drawer lets you regenerate P550 horoscopes or sub-edit custom copy onto P109 locally inside your browser before compiling to .tti in WebAssembly.",
        links: [
          {
            label: "Chrome Prompt API Docs",
            url: "https://developer.chrome.com/docs/ai/built-in-apis",
          },
        ],
      },
      {
        name: "Live Wire Public Browser Relays (rss2json, r.jina.ai, AllOrigins)",
        badge: "BROWSER PROXY",
        pageRange: "P100-P119, P150, P300-P310, P500-P503 (browser load)",
        quickJumpPages: ["100", "101", "300", "500"],
        summary:
          "Because feeds.bbci.co.uk and www.bbc.co.uk do not send browser CORS headers, browser Live Wire fetches RSS via rss2json (falling back to public proxies) and full article text via r.jina.ai or AllOrigins (10 min / 6 hr browser cache). You can disable article relays in LIVE FEED or override with ?relay=https://your-relay/?url=.",
        links: [
          { label: "rss2json", url: "https://rss2json.com/" },
          { label: "Jina Reader", url: "https://r.jina.ai/" },
          { label: "AllOrigins", url: "https://allorigins.win/" },
        ],
      },
    ],
  },
  {
    id: "curated-editorial",
    title: "Curated, Deterministic & Tribute Content",
    kind: "editorial",
    subtitle:
      "Pages generated locally from curated reference fixtures, deterministic seeds, or original writing rather than live external data.",
    entries: [
      {
        name: "Static Market Benchmarks, National Radio & Racing Cards",
        badge: "EDITORIAL DEMO",
        pageRange: "P205, P640, P660",
        quickJumpPages: ["205", "640", "660"],
        summary:
          "P205 (FTSE 100/250, gilts, gold, crude, copper), P640 (BBC Radio 2/3/4/5 Live programme highlights), and P660 (illustrative Cheltenham National Hunt cards & results) are curated static reference screens, not live market, schedule, or Tote feeds.",
        links: [
          {
            label: "heritage.py source",
            url: "https://github.com/GlassOnTin/ceefax-100/blob/main/generator/feeds/heritage.py",
          },
        ],
      },
      {
        name: "Deterministic Weekly National Lottery Check",
        badge: "SEEDED DEMO",
        pageRange: "P555",
        quickJumpPages: ["555"],
        summary:
          "P555 computes six numbers plus a concealed Bonus Ball deterministically from a SHA-256 hash of the current ISO year-week so the REVEAL check works offline; these are illustrative numbers, not an official National Lottery feed.",
        links: [
          {
            label: "listings.py source",
            url: "https://github.com/GlassOnTin/ceefax-100/blob/main/generator/feeds/listings.py",
          },
        ],
      },
      {
        name: "In-House Features, Fun Palace, Art, Chess, Telesoftware & 8085 Tribute",
        badge: "ORIGINAL COPY",
        pageRange:
          "P198, P199, P506, P527, P535, P540-P546, P551, P558-P568, P570, P650, P695, P700-P701, P888",
        quickJumpPages: ["506", "540", "546", "560", "568", "695", "701", "888"],
        summary:
          "Original pages authored in this repository: Backchat mail (506), game reviews (527), Test Card music notes (535), Brainbox quiz (540-545), jokes (546), zodiac guide (551), recipe (558), gardening (559), 2x3 sixel gallery & flipbook (560-561), Mate-in-2 chess (568), Newsround-style youth briefs (570), Read Hear (650), original 6502 BBC BASIC II Telesoftware (700-701), and the 1980 Intel 8080/85 dedication (888).",
        links: [
          {
            label: "features.py source",
            url: "https://github.com/GlassOnTin/ceefax-100/blob/main/generator/feeds/features.py",
          },
        ],
      },
      {
        name: "ITV ORACLE, Teletext Ltd & Channel 4 4-Tel Tribute Pages",
        badge: "ORIGINAL TRIBUTE",
        pageRange: "P571-P590",
        quickJumpPages: ["571", "572", "586", "587", "588", "589", "590"],
        summary:
          "Original colour-button daily quiz (572-585, inspired by Bamboozle!), Pixel Press (586, after Digitiser), Sound Check (587, after Planet Sound), teletext history (588), Mega-Zine letters (589), and Park Avenue soap (590). All questions, copy, and mosaic art are our own.",
        links: [
          {
            label: "other_channels.py source",
            url: "https://github.com/GlassOnTin/ceefax-100/blob/main/generator/feeds/other_channels.py",
          },
          { label: "The Teletext Museum (mb21)", url: "https://teletext.mb21.co.uk/" },
        ],
      },
    ],
  },
  {
    id: "channels-and-credits",
    title: "External Channels, Font & Technical Attribution",
    kind: "credits",
    subtitle:
      "Third-party WebSocket teletext relays selectable on CH2-CH4 plus open-source standards and hardware geometry credits.",
    entries: [
      {
        name: "Live WebSocket Teletext Relays (CH2 NMS Ceefax, CH3 Teefax, CH4 Chunkytext)",
        badge: "EXTERNAL WS",
        pageRange: "Bezel tuner CH2-CH4 (plus CH5 local :8765)",
        quickJumpPages: [],
        summary:
          "Switching the channel selector to CH2, CH3, or CH4 opens a live WebSocket stream directly from community teletext broadcasters using their external content rather than Ceefax 100's /pages carousel.",
        links: [
          { label: "NMS Ceefax", url: "https://nmsceefax.co.uk/" },
          { label: "Teefax", url: "http://teefax.co.uk/" },
          { label: "Chunkytext", url: "https://www.chunkytext.co.uk/" },
        ],
      },
      {
        name: "Bedstead SAA5050 Font, P401 Weather Map Geometry, VBIT2 & ETSI Spec",
        badge: "OPEN LICENCE",
        pageRange: "All pages (P401 coastline MIT; viewer AGPL-3.0)",
        quickJumpPages: ["401", "888"],
        summary:
          "Rendered with Bedstead v3.261 by Ben Harris (CC0 1.0 Public Domain, Mullard SAA5050 shapes). The P401 11-region UK separated-mosaic coastline is adapted from peterkvt80/makenews weathermap.php by Peter Kwan (2016) and Nathan J. Dane (2018) under the MIT License. Pages conform to VBIT2 / ETSI ETS 300 706; project code is licensed under AGPL-3.0-only.",
        links: [
          { label: "Bedstead Font (CC0)", url: "https://bjh21.me.uk/bedstead/" },
          {
            label: "makenews weathermap.php (MIT)",
            url: "https://github.com/peterkvt80/makenews/blob/master/weathermap.php",
          },
          { label: "peterkvt80/vbit2", url: "https://github.com/peterkvt80/vbit2" },
          {
            label: "ETSI ETS 300 706 PDF",
            url: "https://www.etsi.org/deliver/etsi_i_ets/300700_300799/300706/01_60/ets_300706e01p.pdf",
          },
        ],
      },
    ],
  },
];
