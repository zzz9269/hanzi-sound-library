// Audio: the device's own speech voices (Mandarin, Cantonese, Japanese, Korean,
// Vietnamese), mogher.com dictionary recordings (Teochew) and ithuan.tw's
// SuiSiann neural voice (Taiwanese Hokkien). No server and no API key needed:
// recordings play straight from their source URLs. Min phrases are played one
// syllable at a time in citation tone: neither source applies tone sandhi
// reliably, so the app never claims to.
const MOGHER = "https://www.mogher.com/sound/syllabes/";
const ITHUAN = "https://hapsing.ithuan.tw/bangtsam?taibun=";

const LANG_RE = {
  "zh-CN": /^(zh[-_](CN|Hans|SG)|cmn)/i,
  "zh-TW": /^zh[-_](TW|Hant)/i,
  "zh-HK": /^(zh[-_](HK|MO|yue)|yue)/i,
  "ja-JP": /^ja/i, "ko-KR": /^ko/i, "vi-VN": /^vi/i,
};

let voices = [];
function loadVoices() {
  try { voices = window.speechSynthesis ? speechSynthesis.getVoices() : []; } catch { voices = []; }
}
loadVoices();
if (window.speechSynthesis) speechSynthesis.addEventListener?.("voiceschanged", () => {
  loadVoices();
  document.dispatchEvent(new CustomEvent("voices-ready"));
});

function pickVoice(lang) {
  const re = LANG_RE[lang];
  if (!re) return null;
  const all = voices.filter((v) => re.test(v.lang));
  if (!all.length && lang === "zh-CN") return pickVoice("zh-TW");
  // prefer natural/neural/enhanced voices, then local ones
  const score = (v) => (/natural|neural|premium|enhanced|siri/i.test(v.name) ? 4 : 0)
    + (/google/i.test(v.name) ? 2 : 0) + (v.localService ? 1 : 0);
  return all.sort((a, b) => score(b) - score(a))[0] || null;
}

export function canSpeak(lang) {
  return !!window.speechSynthesis && !!pickVoice(lang);
}
export const voicesKnown = () => voices.length > 0;

let current = null;              // { stop(), btn }
function setBtn(btn, state) {
  if (!btn) return;
  btn.classList.toggle("busy", state === "busy");
  btn.classList.toggle("playing", state === "playing");
}
export function stop() {
  waiting = 0;
  if (current) { try { current.stop(); } catch { /* */ } setBtn(current.btn, ""); current = null; }
  try { window.speechSynthesis?.cancel(); } catch { /* */ }
}

// Bluetooth headphones, and many laptop speakers, switch off after a few quiet
// seconds and lose what is played while they wake: of 육백 only 백 was heard
// (2026-12-28). So a word that follows a pause waits while a breath of noise
// (-48 dB) wakes them. It stops as the word starts: a tone held between words
// to keep them awake was heard as static.
const WAKE_MS = 900, PAUSE_MS = 1500;
// Safari lets a sound start only within a second of the tap
const SAFARI = /^((?!chrome|android|crios|fxios).)*safari|iphone|ipad/i.test(globalThis.navigator?.userAgent || "");
let ctx = null, hiss = null, rest = 0, heard = -1e9;            // heard: when a word last ended
/** Wake the sound device if it may be asleep; how long until it can be heard. */
function wakeWait() {
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx || performance.now() - heard < PAUSE_MS) return 0;
  const ms = SAFARI ? 600 : WAKE_MS;
  try {
    if (!ctx) {
      ctx = new Ctx();
      const buf = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate), d = buf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
      const noise = ctx.createBufferSource();
      hiss = ctx.createGain(); hiss.gain.value = 0;
      noise.buffer = buf; noise.loop = true;
      noise.connect(hiss).connect(ctx.destination); noise.start();
    }
    ctx.resume().catch(() => {});
    const g = hiss.gain, t = ctx.currentTime, end = t + ms / 1000;
    g.cancelScheduledValues(t);
    g.setValueAtTime(0, t);
    g.linearRampToValueAtTime(0.004, t + 0.15);
    g.setValueAtTime(0.004, end);
    g.linearRampToValueAtTime(0, end + 0.15);
    clearTimeout(rest);
    rest = setTimeout(() => ctx.suspend().catch(() => {}), ms + 1000);        // nothing plays between words
  } catch { ctx = null; return 0; }
  return ms;
}
let waiting = 0;
/** Whether a word is about to start: a second tap then shouldn't call it off. */
export const waking = () => performance.now() < waiting;

let utter = null;                // held so Chrome doesn't garbage-collect it mid-speech
export function speak(text, lang, { rate = 0.9, btn } = {}) {
  stop();
  const v = pickVoice(lang);
  if (!window.speechSynthesis || !v) return Promise.reject(new Error("no voice"));
  return new Promise((resolve, reject) => {
    const u = new SpeechSynthesisUtterance(text);
    utter = u;
    u.voice = v; u.lang = v.lang; u.rate = rate;
    // some voices are listed but never speak (an online voice while offline):
    // report that instead of leaving the button pulsing
    let started = false, guard = 0;
    const watch = () => setTimeout(() => {
      if (started || utter !== u) return;
      try { speechSynthesis.cancel(); } catch { /* */ }
      setBtn(btn, ""); if (current?.btn === btn) current = null; utter = null;
      reject(new Error("voice did not start"));
    }, 5000);
    u.onstart = () => { started = true; clearTimeout(guard); setBtn(btn, "playing"); };
    u.onend = u.onerror = () => { clearTimeout(guard); if (started) heard = performance.now(); setBtn(btn, ""); if (current?.btn === btn) current = null; if (utter === u) utter = null; resolve(); };
    current = { stop: () => { if (utter === u) utter = null; clearTimeout(guard); clearTimeout(start); speechSynthesis.cancel(); resolve(); }, btn };
    setBtn(btn, "busy");
    const wait = Math.max(80, wakeWait());
    waiting = performance.now() + wait;
    // Chrome can drop (or replay the previous) utterance queued in the same tick
    // as cancel(): give the engine a moment to clear before speaking.
    const start = setTimeout(() => {
      if (utter !== u) { resolve(); return; }
      guard = watch();
      speechSynthesis.resume();
      speechSynthesis.speak(u);
    }, wait);
  });
}

function loadAudio(url) {
  const a = new Audio();
  a.preload = "auto";
  a.src = url;
  return a;
}

// Drop a file without the browser re-requesting the page as audio (src = ""
// resolves to the page URL and fires a spurious error).
function unload(a) { a.pause(); a.removeAttribute("src"); a.load(); }

function playOne(a, btn, signal, timeout = 6000) {
  return new Promise((resolve, reject) => {
    // a missing file can hang instead of failing: give up if it never starts
    const timer = setTimeout(() => { unload(a); done(false); }, timeout);
    const done = (ok) => {
      clearTimeout(timer);
      a.onended = a.onerror = a.onplaying = null;
      ok ? resolve() : reject(new Error("audio failed"));
    };
    a.onended = () => done(true);
    a.onerror = () => done(false);
    a.onplaying = () => { clearTimeout(timer); setBtn(btn, "playing"); };
    signal.stop = () => { clearTimeout(timer); unload(a); resolve(); };
    if (a.error) { done(false); return; }
    a.play().catch(() => done(false));
  });
}

function pause(ms, signal) {
  return new Promise((resolve) => {
    const t = setTimeout(resolve, ms);
    signal.stop = () => { clearTimeout(t); resolve(); };
  });
}

/** Play URLs one after another: stitched Teochew recordings, or Min read
 *  syllable by syllable (`gap` ms of silence between them). The next
 *  `ahead` files load while the current one plays. Skips failures. */
export async function playUrls(urls, btn, { gap = 0, ahead = 2 } = {}) {
  stop();
  const signal = {};
  const me = { stop: () => { signal.cancelled = true; signal.stop?.(); }, btn };
  current = me;
  setBtn(btn, "busy");
  const loaded = [];
  const load = (i) => { if (i < urls.length && !loaded[i]) loaded[i] = loadAudio(urls[i]); };
  let played = 0;
  for (let j = 0; j <= ahead; j++) load(j);                    // while the device wakes
  const quiet = wakeWait();
  waiting = performance.now() + quiet;
  if (quiet) await pause(quiet, signal);
  for (let i = 0; i < urls.length; i++) {
    if (signal.cancelled) break;
    for (let j = i; j <= i + ahead; j++) load(j);
    try { await playOne(loaded[i], btn, signal); played++; heard = performance.now(); } catch { /* skip a missing syllable */ }
    loaded[i] = null;
    if (gap && i < urls.length - 1 && !signal.cancelled) await pause(gap, signal);
  }
  loaded.forEach((a) => { if (a) unload(a); });
  if (current === me) { setBtn(btn, ""); current = null; }
  if (!played && !signal.cancelled) throw new Error("no recording");
}

export const mogherUrl = (file) => MOGHER + encodeURI(file);
// End each syllable with 。: given a bare vowel ("i", "ì") the neural voice
// runs on, repeating it for seconds; as a sentence it says it once.
export const ithuanUrl = (tailo) => ITHUAN + encodeURIComponent(/[。.!?]$/.test(tailo) ? tailo : tailo + "。");

/** Resolve an export audio key ("m:file.mp3" | "h:tâi-lô") to a URL. */
export function keyUrl(key) {
  if (!key) return null;
  if (key.startsWith("m:")) return mogherUrl(key.slice(2));
  if (key.startsWith("h:")) return ithuanUrl(key.slice(2));
  // recordings hosted with the app (see web/audio/CREDITS.md)
  if (key.startsWith("c:")) return `audio/cmn/cmn-${key.slice(2)}.mp3`;
  if (key.startsWith("v:")) return `audio/vie/${encodeURIComponent(key.slice(2))}`;
  return null;
}
