import * as D from "./data.js";
import * as A from "./audio.js";
import * as W from "./wikt.js";
import * as T from "./tree.js";
import * as C from "./compare.js";
import * as N from "./notation.js";
import * as X from "./dict.js";
import * as M from "./mixed.js";
import * as Tr from "./translate.js";
import * as TW from "./taigi.js";
import { jaCells, mayHaveNames, splitWords } from "./ja.js";
import { minEvidence, southernMinEvidence, oldHokkienSource, oldFuzhouSource } from "./refs.js";

// ---------------------------------------------------------------- helpers --
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const view = $("#view");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const enc = encodeURIComponent;
const ICON = {
  play: '<svg viewBox="0 0 24 24"><path d="M7 4.5v15l13-7.5z"/></svg>',
  chev: '<svg viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></svg>',
  star: '<svg viewBox="0 0 24 24"><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/></svg>',
  copy: '<svg viewBox="0 0 24 24"><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/></svg>',
  share: '<svg viewBox="0 0 24 24"><path d="M12 3v12M7 8l5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>',
  ext: '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>',
  book: '<svg viewBox="0 0 24 24"><path d="M4 5.5C6.5 4 9.5 4 12 5.5v14c-2.5-1.5-5.5-1.5-8 0z"/><path d="M20 5.5C17.5 4 14.5 4 12 5.5v14c2.5-1.5 5.5-1.5 8 0z"/></svg>',
};

let settings = Object.assign(
  { theme: "auto", ipa: true, en: true, hidden: [], readLang: "Mandarin", view: "list" },
  D.store.get("settings", {}));
function saveSettings() { D.store.set("settings", settings); applySettings(); }
function applySettings() {
  const root = document.documentElement;
  if (settings.theme === "auto") delete root.dataset.theme; else root.dataset.theme = settings.theme;
  try { localStorage.setItem("hz.theme", settings.theme); } catch { /* */ }
  document.body.classList.toggle("hide-ipa", !settings.ipa);
  document.body.classList.toggle("hide-en", !settings.en);
}

let toastTimer;
function toast(msg, ms = 2200) {
  const t = $("#toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), ms);
}
function hideToast() { clearTimeout(toastTimer); $("#toast")?.classList.remove("show"); }

/** Copy text; falls back to a hidden text box where the Clipboard API is blocked. */
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* fall back */ }
  const ta = document.createElement("textarea");
  ta.value = text; ta.setAttribute("readonly", ""); ta.style.cssText = "position:fixed;opacity:0;top:0;left:0";
  document.body.appendChild(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  document.body.removeChild(ta);
  return ok;
}

const kangxi = (n) => (n >= 1 && n <= 214 ? String.fromCodePoint(0x2f00 + n - 1) : "");
const COL = (id) => D.cols()[D.colIdx(id)];
const SG = "Hokkien (Singapore)";            // stored last, shown after Taiwanese Hokkien
const SINITIC = () => {
  const cs = D.cols().filter((c) => c.section === "sinitic" && c.id !== SG), sg = D.cols().find((c) => c.id === SG);
  if (sg) cs.splice(cs.findIndex((c) => c.id === "Hokkien") + 1, 0, sg);
  return cs;
};
// looked up first; the other dialects are behind a button (moreLangs)
const MAIN_LANGS = new Set(["Mandarin", "Cantonese", "Hokkien", SG, "Teochew"]);
const READ_LANGS = ["Mandarin", "Cantonese", "Hokkien", SG, "Teochew", "Hakka", "Wu",
  "Eastern Min (Fuzhou)", "Northern Min (Jian'ou)", "Hainanese (Haikou)", "Hui (Shexian)",
  "Gan", "Xiang", "Jin", "Korean (Hangul)", "Vietnamese", "Japanese On",
  "Middle Chinese (Baxter)", "Old Chinese (Zhengzhang)"];
const LANG_NAME = {
  "Korean (Hangul)": "Korean", "Japanese On": "Japanese",
  "Middle Chinese (Baxter)": "Middle Chinese", "Old Chinese (Zhengzhang)": "Old Chinese",
};
const langName = (id) => LANG_NAME[id] || COL(id)?.label || id;

// recent + saved
const recent = () => D.store.get("recent", []);
function pushRecent(ch) { D.store.set("recent", [ch, ...recent().filter((c) => c !== ch)].slice(0, 40)); }
const saved = () => D.store.get("saved", []);
function toggleSaved(ch) {
  const s = saved();
  const on = !s.includes(ch);
  D.store.set("saved", on ? [ch, ...s] : s.filter((c) => c !== ch));
  return on;
}

// ------------------------------------------------------------ play buttons --
const VOICE_NAME = { "zh-CN": "Mandarin", "zh-TW": "Mandarin", "zh-HK": "Cantonese",
  "ja-JP": "Japanese", "ko-KR": "Korean", "vi-VN": "Vietnamese" };
const noVoiceMsg = (lang) => `No ${VOICE_NAME[lang] || lang} voice on this device. Add one in your system's language or speech settings.`;
/** A device-voice button. Without a matching voice it stays clickable but
 *  greyed, and a tap explains why nothing plays. */
function ttsBtn(text, lang, { small = false, label = "Play" } = {}) {
  const ok = A.canSpeak(lang);
  return `<button class="play${small ? " small" : ""}${ok ? "" : " novoice"}" data-tts="${lang}" data-text="${esc(text)}"
    aria-label="${esc(label)}" ${ok ? "" : `aria-disabled="true" title="${esc(noVoiceMsg(lang))}"`}>${ICON.play}</button>`;
}
function urlBtn(urls, { small = false, label = "Play", gap = 0 } = {}) {
  const list = (Array.isArray(urls) ? urls : [urls]).filter(Boolean);
  if (!list.length) return "";
  return `<button class="play${small ? " small" : ""}" data-urls="${esc(JSON.stringify(list))}"${gap ? ` data-gap="${gap}"` : ""} aria-label="${esc(label)}" title="${esc(label)}">${ICON.play}</button>`;
}
function remoteHost(btn) {
  try {
    const u = new URL(JSON.parse(btn.dataset.urls || "[]")[0], location.href);
    return u.origin === location.origin ? "" : u.hostname.replace(/^(www|hapsing)\./, "");
  } catch { return ""; }
}

document.addEventListener("click", async (ev) => {
  const btn = ev.target.closest(".play");
  if (!btn || btn.disabled) return;
  ev.preventDefault(); ev.stopPropagation();
  if (btn.classList.contains("novoice")) {
    if (A.canSpeak(btn.dataset.tts)) { btn.classList.remove("novoice"); btn.removeAttribute("aria-disabled"); btn.removeAttribute("title"); }
    else { toast(noVoiceMsg(btn.dataset.tts), 4000); return; }
  }
  if (btn.classList.contains("busy") && A.waking()) return;     // it's coming
  if (btn.classList.contains("playing") || btn.classList.contains("busy")) { A.stop(); return; }
  // recordings fetched from another site (mogher.com, ithuan.tw) can be slow:
  // say whose server we're waiting on, so it doesn't look like the app froze
  const host = remoteHost(btn);
  const slow = host && setTimeout(() => {
    if (btn.classList.contains("busy")) toast(`Waiting for ${host}…`);
  }, 1500);
  try {
    if (btn.dataset.tts) await A.speak(btn.dataset.text, btn.dataset.tts, { btn, rate: +(btn.dataset.rate || 0.9) });
    else if (btn.dataset.urls) await A.playUrls(JSON.parse(btn.dataset.urls), btn, { gap: +(btn.dataset.gap || 0) });
  } catch {
    toast(btn.dataset.tts ? `Your device's ${VOICE_NAME[btn.dataset.tts] || ""} voice didn't start. Try again, or check your speech settings.`
      : host ? `${host} didn't send the recording. Try again in a moment.`
      : "No recording available for this reading");
  } finally {
    clearTimeout(slow);
  }
});
document.addEventListener("voices-ready", () => {
  $$("button.play.novoice[data-tts]").forEach((b) => {
    if (A.canSpeak(b.dataset.tts)) { b.classList.remove("novoice"); b.removeAttribute("aria-disabled"); b.removeAttribute("title"); }
  });
});

// -------------------------------------------------------------- readings ----
const STRATUM = {
  v: ["白", "Vernacular (白讀): the everyday spoken reading"],
  l: ["文", "Literary (文讀): the reading used in formal words and when reciting classical texts"],
};
// tone class (調類): the Middle Chinese tone a reading's tone comes from,
// split by the initial's voicing where the variety split it
const TONE_NAME = { 平: "level", 上: "rising", 去: "departing", 入: "entering (ends in a stop)" };
function toneTitle(c) {
  if (c === "輕聲") return "輕聲 neutral tone: unstressed, with no tone of its own";
  if (c === "中入") return "中入 middle entering tone (下陰入): entering tone, voiceless initial, long vowel";
  if (c === "長入") return "長入 long entering tone: an entering tone whose final stop was lost";
  const half = c[0] === "陰" ? ", voiceless initial (陰)" : c[0] === "陽" ? ", voiced initial (陽)" : "";
  const t = [...c].find((x) => TONE_NAME[x]);
  return `${c}: the ${TONE_NAME[t] || ""} tone class${half}. Named after the Middle Chinese ${t} tone; `
    + "this character's own Middle Chinese tone is on the Middle Chinese row";
}
const toneHTML = (r, mc = false) => r.c ? `<a class="tc" href="#/tones" title="${esc(mc
  ? `${r.c}: this reading had the ${TONE_NAME[r.c[0]]} tone in Middle Chinese, the source of every tone class above`
  : toneTitle(r.c))}">${esc(r.c)}</a>` : "";

// Singaporean Hokkien: how each reading is known
const SG_KIND = { g: ["general", "General Hokkien: not recorded for Singapore itself"],
  f: ["worked out", "Places differ on this one: the reading most likely in Singapore, worked out here"] };
function sgSource(rs) {
  const has = (f) => rs.some(f), out = [];
  if (has((r) => !r.s && !r.w)) out.push("No label: Wiktionary lists the reading for Singapore.");
  if (has((r) => r.w)) out.push("“in …”: Wiktionary (or, for a few, Wikipedia) records that word for Singapore, and this is how the character is read in it.");
  if (has((r) => r.s === "g")) out.push("<b>General</b>: the reading Hokkien has at large. Nothing records it for Singapore, but it probably holds there.");
  if (has((r) => r.s === "f")) out.push("<b>Worked out</b>: Hokkien places differ here, so this is the reading of the places that agree with Singapore most often.");
  if (has((r) => r.s)) out.push("Tested on characters whose Singapore readings are well recorded, by hiding those readings: about 9 in 10 first guesses were right.");
  return `<details class="note pm-why"><summary>Where this comes from</summary>${out.map((t) => `<p>${t}</p>`).join("")}</details>`;
}

function readingHTML(r, { audio = "", mc = false } = {}) {
  const k = STRATUM[r.k];
  if (r.s) r = { ...r, tag: SG_KIND[r.s][0], tip: SG_KIND[r.s][1] };
  else if (r.w) r = { ...r, tag: `in ${r.w}`, tip: `Recorded for Singapore in the word ${r.w}` };
  return `<span class="reading${r.m ? " ml" : ""}${r.s ? " unsure" : ""}"><span class="t">${esc(r.t)}</span>`
    + toneHTML(r, mc)
    + (k ? `<span class="badge-k ${r.k}" title="${esc(k[1])}">${k[0]}</span>` : "")
    + (r.q ? `<span class="badge-q" title="Unverified spelling: from a survey spreadsheet that writes one letter for two vowels">?</span>` : "")
    + (r.m ? `<span class="badge-ml" title="Machine-predicted: inferred by a model, not attested in a source">ML</span>` : "")
    + (r.e ? `<span class="e">${esc(r.e)}</span>` : "") + (r.tag ? `<span class="tag"${r.tip ? ` title="${esc(r.tip)}"` : ""}>${esc(r.tag)}</span>` : "") + (r.rom ? `<span class="rom">${esc(r.rom)}</span>` : "") + audio + `</span>`;
}

function rowAudio(col, e, r) {
  if (r?.a) return urlBtn(A.keyUrl(r.a), { small: true, label: `Play ${r.t}` });
  return "";
}

function rowHTML(col, e, extra = "") {
  const k = D.colIdx(col.id);
  const roms = e.v?.[k] || [];
  const ipas = e.i?.[k] || [];
  if (!roms.length && !ipas.length) return "";
  if (col.id === SG && !extra) extra = sgSource(roms);
  let main = roms.length ? roms : ipas;
  const perReading = roms.some((r) => r.a);
  const items = main.map((r) => readingHTML(r, { audio: perReading ? rowAudio(col, e, r) : "" })).join("");
  let rowPlay = "";
  // a recording per reading beats the device voice reading the character
  if (!perReading && col.audio?.startsWith("tts:")) rowPlay = ttsBtn(e.ch, col.audio.slice(4), { small: true, label: `Play ${col.label}` });
  const ipaLine = roms.length && ipas.length
    ? `<div class="ipa-line"><span class="lbl">IPA</span>${ipas.map((r) =>
        `<span>${esc(r.t)}${toneHTML(r)}${r.m ? '<span class="badge-ml">ML</span>' : ""}</span>`).join("")}</div>` : "";
  return `<div class="rd-row">
    <div class="rd-label"><b>${esc(col.label)}</b><span class="native">${esc(col.native || "")}</span><span class="scheme">${esc(col.scheme || "")}</span></div>
    <div class="rd-vals"><div class="readings">${items}${rowPlay}</div>${ipaLine}${extra}</div>
  </div>`;
}

function simpleRow(label, native, scheme, inner) {
  return `<div class="rd-row"><div class="rd-label"><b>${esc(label)}</b><span class="native">${esc(native || "")}</span><span class="scheme">${esc(scheme || "")}</span></div>
    <div class="rd-vals">${inner}</div></div>`;
}

// ------------------------------------------------- Japanese / Korean text --
// Romaji is computed from each kana chip, so the romanisation always matches
// the reading it sits under (and what the voice is given to say).
const { kanaRomaji, isKata } = N;      // kana → Hepburn, in notation.js

// Hangul syllable → Revised Romanization (single syllables, so no assimilation)
const RR_I = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"];
const RR_V = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu", "ui", "i"];
const RR_F = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t"];
const hangulParts = (syl) => {
  const c = syl.codePointAt(0) - 0xac00;
  return c >= 0 && c < 11172 && syl.length === 1 ? [Math.floor(c / 588), Math.floor((c % 588) / 28), c % 28] : null;
};
const hangulRR = (s) => [...s].map((ch) => { const p = hangulParts(ch); return p ? RR_I[p[0]] + RR_V[p[1]] + RR_F[p[2]] : ch; }).join("");
// 두음법칙: at the start of a word, ㄹ → ㅇ before i / y-vowels and ㄴ elsewhere;
// ㄴ → ㅇ before i / y-vowels (룡 → 용, 로 → 노, 녀 → 여)
const Y_VOWEL = new Set([2, 3, 6, 7, 12, 17, 20]);
function dueum(syl) {
  const p = hangulParts(syl);
  if (!p) return syl;
  let [i, v, f] = p;
  if (i === 5) i = Y_VOWEL.has(v) ? 11 : 2;
  else if (i === 2 && Y_VOWEL.has(v)) i = 11;
  else return syl;
  return String.fromCharCode(0xac00 + i * 588 + v * 28 + f);
}

// on'yomi strata: when (and from where) each was borrowed
const JA_TYPE = { goon: "呉音 go-on", "kan'on": "漢音 kan-on", "tōon": "唐音 tō-on",
  "kan'yōon": "慣用音 kan'yō-on", soon: "宋音 sō-on", on: "" };
function sinoRows(e) {
  const out = [];
  const g = (id) => e.v?.[D.colIdx(id)] || [];
  const ja = g("Japanese"), on = g("Japanese On"), kun = g("Japanese Kun");
  if (ja.length || on.length || kun.length) {
    const chip = (r) => {
      const kana = r.t.replace(/[.\-]/g, "");
      return readingHTML({ ...r, rom: kanaRomaji(r.t) }, { audio: ttsBtn(kana, "ja-JP", { small: true, label: `Play ${r.t}` }) });
    };
    const roRow = (rs) => `<div class="readings">${rs.map((r) => readingHTML(r)).join("")}</div>`;
    let onK = ja.filter((r) => isKata(r.t)), kunK = ja.filter((r) => !isKata(r.t));
    // Wiktionary's kanji categories say which on'yomi is go-on, kan-on…; a
    // reading only Unihan lists (末 ベキ, ミャク) goes behind a fold
    const jt = e.jt || {};
    let onRare = [], kunRare = [];
    if (jt.o) {
      const typ = (r) => jt.o[r.t.replace(/[.\-]/g, "")];
      const order = ["goon", "kan'on", "tōon", "kan'yōon", "soon", "on"];
      onRare = onK.filter((r) => !typ(r));
      // attested on'yomi the older data lacks (行 ヒン); not word-internal ッ forms
      const haveOn = new Set(onK.map((r) => r.t.replace(/[.\-]/g, "")));
      onK = [...onK, ...Object.keys(jt.o).filter((t) => !haveOn.has(t) && !t.endsWith("ッ")).map((t) => ({ t }))];
      // "goon,kan'on" → 呉音・漢音 go-on / kan-on
      const tagOf = (t) => {
        const ts = t.split(",").filter((x) => JA_TYPE[x]);
        return ts.length ? ts.map((x) => JA_TYPE[x].split(" ")[0]).join("・") + " " + ts.map((x) => JA_TYPE[x].split(" ")[1]).join(" / ") : "";
      };
      const rank = (r) => order.indexOf(typ(r).split(",")[0]);
      onK = onK.filter(typ).map((r) => ({ ...r, tag: tagOf(typ(r)) })).sort((a, b) => rank(a) - rank(b));
    }
    if (jt.k) {
      const have = new Set(kunK.map((r) => r.t.replace(/[.\-]/g, "")));
      const att = new Set(jt.k);
      kunRare = kunK.filter((r) => !att.has(r.t.replace(/[.\-]/g, "")));
      kunK = [...kunK.filter((r) => att.has(r.t.replace(/[.\-]/g, ""))),
              ...jt.k.filter((k) => !have.has(k)).map((t) => ({ t }))];
    }
    const rare = (rs) => rs.length ? `<details class="ja-rare"><summary>${rs.length} more listed only in Unihan</summary><div class="readings">${rs.map(chip).join("")}</div><div class="muted" style="font-size:12.5px">Wiktionary doesn't list ${rs.length > 1 ? "these" : "this"} for the character: often a rare, historical or name reading.</div></details>` : "";
    const onBody = onK.length || onRare.length ? `<div class="readings">${onK.map(chip).join("")}</div>${rare(onRare)}` : on.length ? roRow(on) : "";
    const kunBody = kunK.length || kunRare.length ? `<div class="readings">${kunK.map(chip).join("")}</div>${rare(kunRare)}` : kun.length ? roRow(kun) : "";
    const joyo = jt.j ? " · 常用 jōyō kanji" : jt.f ? ` · types as recorded for ${jt.f}, the form Japanese writes now` : "";
    if (onBody) out.push(simpleRow("Japanese on'yomi", "音読み", "Sino-Japanese · borrowed from Chinese" + joyo, onBody));
    if (kunBody) out.push(simpleRow("Japanese kun'yomi", "訓読み", "native Japanese word · not from Chinese", kunBody));
  }
  const ko = g("Korean (Hangul)");
  if (ko.length) {
    // a ㄹ/ㄴ reading whose 두음법칙 form is also listed is that same reading as it
    // sounds INSIDE a word (공룡 gongnyong): note it on the word-initial chip
    const texts = new Set(ko.map((r) => r.t));
    const inner = new Map();
    ko.forEach((r) => { const d = dueum(r.t); if (d !== r.t && texts.has(d)) inner.set(d, r.t); });
    const chips = ko.filter((r) => ![...inner.values()].includes(r.t)).map((r) => {
      return readingHTML({ ...r, rom: hangulRR(r.t) },
        { audio: ttsBtn(r.t, "ko-KR", { small: true, label: `Play ${r.t}` }) });
    }).join("");
    const note = inner.size ? `<div class="ipa-line" style="display:flex"><span>${[...inner].map(([d, w]) =>
      `<span class="han">${esc(w)}</span> (${esc(hangulRR(w))}) and <span class="han">${esc(d)}</span> are one reading: South Korean writes and says ${esc(d)} at the start of a word (두음법칙) and ${esc(w)} inside one.`).join(" ")}</span></div>` : "";
    out.push(simpleRow("Korean", "한국어", "Hangul · Revised Romanization", `<div class="readings">${chips}</div>${note}<div class="xnotes" data-lang="ko"></div>`));
  }
  const vi = g("Vietnamese");
  if (vi.length) {
    out.push(simpleRow("Vietnamese", "Tiếng Việt", "Hán-Việt", `<div class="readings">${vi.map((r) =>
      readingHTML(r, { audio: r.a ? urlBtn(A.keyUrl(r.a), { small: true, label: `Play ${r.t}` }) : ttsBtn(r.t, "vi-VN", { small: true, label: `Play ${r.t}` }) })).join("")}</div><div class="xnotes" data-lang="vi"></div>`));
  }
  for (const id of ["Okinawan", "Zhuang"]) {
    const c = COL(id);
    if (c && g(id).length) out.push(rowHTML(c, e));
  }
  return out.join("");
}

// A reconstruction chip: the form, its respelling (from notation.js, so it
// follows the system's own symbols) and any scholarly note under it.
function reconHTML(r, sys) {
  const { respell } = N.analyse(r.form, sys);
  return `<span class="reading recon${r.m ? " ml" : ""}"><span class="t">${esc(r.form)}</span>`
    + (r.m ? `<span class="badge-ml" title="Machine-predicted: inferred by a model, not attested in a source">ML</span>` : "")
    + (respell ? `<span class="e" title="Rough respelling for an English reader; open “What the symbols mean” for the real sounds">${esc(respell)}</span>` : "")
    + (r.notes?.length ? `<span class="recon-note" title="The reconstruction's own annotation">Note: ${r.notes.map(esc).join(" · ")}</span>` : "") + `</span>`;
}
// "What the symbols mean": one block per form, every symbol explained.
function symbolsFold(groups, extra = []) {
  const blocks = groups.flatMap(([sys, label, rs]) => rs.map((r) => {
    const { parts } = N.analyse(r.form, sys);
    if (!parts.length) return "";
    return `<div class="sym-block"><div class="sym-form">${label ? `<span class="pill">${esc(label)}</span>` : ""}<b>${esc(r.form)}</b></div>
      <div class="breakdown">${parts.map(([sym, t]) => `<div><b>${esc(sym)}</b>${esc(t)}</div>`).join("")}</div></div>`;
  })).filter(Boolean).concat(extra);
  return blocks.length ? `<details class="note sym"><summary>What the symbols mean</summary>${blocks.join("")}</details>` : "";
}

/** Baxter's ASCII spelling marks tone with a final letter: explain it. */
function baxterToneBlock(t) {
  const m = /^[a-z']+$/i.test(t) ? t.match(/([XH])$|([ptk])$/) : null;
  const [sym, txt] = !m && /^[a-z']+$/i.test(t) ? ["(no mark)", "no tone letter: the level tone (平聲), ¹ in the IPA"]
    : m?.[1] === "X" ? ["-X", "Baxter's letter for the rising tone (上聲), ² in the IPA. It isn't a sound: this tone grew out of an Old Chinese final glottal stop (*-ʔ)"]
    : m?.[1] === "H" ? ["-H", "Baxter's letter for the departing tone (去聲), ³ in the IPA. It isn't a sound: this tone grew out of an Old Chinese final *-s, which became -h"]
    : m?.[2] ? [`-${m[2]}`, "a final stop marks the entering tone (入聲), ⁴ in the IPA"] : [null];
  if (!sym) return "";
  return `<div class="sym-block"><div class="sym-form"><span class="pill">Baxter's spelling</span><b>${esc(t)}</b></div>
    <div class="breakdown"><div><b>${esc(sym)}</b>${esc(txt)}</div></div></div>`;
}

function histRows(e) {
  const out = [];
  const g = (id) => e.v?.[D.colIdx(id)] || [];
  const n = (id) => e.n?.[D.colIdx(id)] || [];
  const oc = g("Old Chinese"), ocz = g("Old Chinese (Zhengzhang)");
  if (oc.length || ocz.length) {
    const bs = N.mergeForms(oc), zz = N.mergeForms(ocz);
    const line = (lab, rs, sys) => rs.length ? `<div class="readings"><span class="pill">${lab}</span>${rs.map((r) => reconHTML(r, sys)).join("")}</div>` : "";
    out.push(simpleRow("Old Chinese", "上古漢語", "~1000 BCE · two rival reconstructions",
      line("Baxter–Sagart", bs, "bs") + line("Zhengzhang", zz, "zz")
      + symbolsFold([["bs", "Baxter–Sagart", bs], ["zz", "Zhengzhang", zz]])));
  }
  const why = n("Proto-Min")[0];
  const pm = why?.k === "part" ? why.p.map((t) => ({ t })) : g("Proto-Min");   // part: "*x-", "*-iaŋ"
  if (pm.length) {
    const ev = minEvidence(why);
    out.push(simpleRow("Proto-Min", "原始閩語", why?.k === "pub" ? "Norman's reconstruction" : why?.k === "part" ? "published in part, in Norman's system" : "worked out here in Norman's system",
      `<div class="readings">${N.mergeForms(pm).map((r) => reconHTML(r, "pm")).join("")}</div>`
      + (ev.line ? `<p class="pm-line">${ev.line}</p>` : "")
      + ev.html + symbolsFold([["pm", "", N.mergeForms(pm)]])));
  }
  const sm = g("Proto-Southern-Min"), smn = n("Proto-Southern-Min");
  if (sm.length) {
    const rs = sm.map((r) => ({ form: r.t })), ev = southernMinEvidence(smn[0], sm[0].t);
    out.push(simpleRow("Proto-Southern-Min", "原始閩南語", smn[0]?.k === "fit" ? "worked out here from Kwok's words" : "ancestor of Hokkien and Teochew · Kwok 2018",
      rs.map((r, i) => `<div class="readings">${reconHTML(r, "psm")}${smn[i]?.g ? `<span class="psm-g">“${esc(smn[i].g)}”${smn[i].q ? " · marked uncertain in the list" : ""}</span>` : ""}</div>`).join("")
      + (ev.line ? `<p class="pm-line">${ev.line}</p>` : "") + ev.html + symbolsFold([["psm", "", rs]])));
  }
  // old Min as written down at the time
  const oldMin = (id, pill = "") => {
    const rs = g(id), ns = n(id);
    return rs.length ? `<div class="readings">${pill ? `<span class="pill">${pill}</span>` : ""}${rs.map((r, i) => {
      const x = ns[i] || {}, k = STRATUM[r.k];
      const more = [x.w && `the word ${x.w}`, x.x && `in ${x.x}`, x.b && `filed under ${x.b.replace(" ", " + ")}`].filter(Boolean).join(" · ");
      return reconHTML({ form: r.t }, "omin") + (k ? `<span class="badge-k ${r.k}" title="${esc(k[1])}">${k[0]}</span>` : "") + (more ? `<span class="psm-g">${esc(more)}</span>` : "");
    }).join("")}</div>` : "";
  };
  const asForms = (id) => g(id).map((r) => ({ form: r.t }));
  if (g("Hokkien 1604").length || g("Hokkien 1837").length) {
    out.push(simpleRow("Early Hokkien", "早期閩南語", "recorded at the time",
      oldMin("Hokkien 1604", "Manila, early 1600s") + oldMin("Hokkien 1837", "Zhangpu, 1837") + oldHokkienSource()
      + symbolsFold([["omin", "Manila", asForms("Hokkien 1604")], ["omin", "Zhangpu", asForms("Hokkien 1837")]])));
  }
  if (g("Fuzhou 1600").length) {
    out.push(simpleRow("Early Fuzhou", "戚林八音", "rhyme dictionary, c. 1600",
      oldMin("Fuzhou 1600") + oldFuzhouSource() + symbolsFold([["omin", "", asForms("Fuzhou 1600")]])));
  }
  const mc = g("Middle Chinese"), mci = g("Middle Chinese (Baxter)");
  if (mc.length || mci.length) {
    out.push(simpleRow("Middle Chinese", "中古漢語", "~600 CE · Qieyun",
      `<div class="readings">${mc.map((r) => readingHTML(r, { mc: true })).join("")}</div>`
      + (mci.length ? `<div class="ipa-line" style="display:flex"><span class="lbl">IPA</span>${N.mergeForms(mci).map((r) => `<span>${esc(r.form)} <span style="color:var(--jade)">≈ ${esc(N.analyse(r.form, "mc").respell)}</span></span>`).join("")}</div>`
        + symbolsFold([["mc", "", N.mergeForms(mci)]], mc.map((r) => baxterToneBlock(r.t)).filter(Boolean)) : "")));
  }
  const pos = g("Middle Chinese (position)");
  if (pos.length) {
    const notes = n("Middle Chinese (position)");
    const body = notes.length ? notes.map((x) => `<details class="note"><summary><b class="han">${esc(x.code)}</b>${x.syl ? ` — sounded roughly like “${esc(x.syl)}”` : ""}</summary>
      <div class="breakdown">${x.parts.map(([gl, t]) => `<div><b>${esc(gl)}</b>${esc(t)}</div>`).join("")}</div></details>`).join("")
      : `<div class="readings">${pos.map((r) => `<span class="han">${esc(r.t)}</span>`).join(" · ")}</div>`;
    out.push(simpleRow("Rime position", "音韻地位", "tap to see what each part means", body));
  }
  const fq = g("Fanqie");
  if (fq.length) {
    const notes = n("Fanqie");
    const how = notes.map((x) => `<div class="note"><b class="han">${esc(x.u)}</b> gives the initial <code>${esc(x.i)}-</code> + <b class="han">${esc(x.l)}</b> gives the final <code>-${esc(x.f)}</code> and the ${esc(x.tone)} tone → <code>${esc(x.c)}</code>${x.ok ? ' <span class="ok">= its Middle Chinese ✓</span>' + (x.why ? ` <span class="off">(${esc(x.why)})</span>` : "") : x.t ? ` <span class="off">; its Middle Chinese is <code>${esc(x.t)}</code></span>` : ""}</div>`).join("");
    out.push(simpleRow("Fanqie", "反切", "how the Guangyun spells it",
      `<div class="readings">${fq.map((r) => `<span class="han" style="font-size:19px">${esc(r.t)}</span>`).join('<span class="muted">·</span>')}</div>${how}`));
  }
  const tang = g("Tang");
  if (tang.length) {
    // Unihan lists a reading both with and without Stimson's * (common in
    // Tang poetry): show it once, starred
    const rs = N.tangReadings(tang);
    const c = COL("Tang");
    out.push(simpleRow(c.label, c.native, "Stimson's spelling (1976)",
      `<div class="readings">${rs.map((r) => reconHTML(r, "tang")).join("")}</div>` + symbolsFold([["tang", "", rs]])));
  }
  return out.join("");
}

function localityHTML(e) {
  if (!e.l) return "";
  const cols = D.cols();
  const groups = {};
  for (const [k, rs] of Object.entries(e.l)) {
    const c = cols[k];
    (groups[c.branch] ||= []).push([c.label, rs]);
  }
  const names = Object.keys(groups).sort();
  const total = names.reduce((s, b) => s + groups[b].length, 0);
  const body = names.map((b) => `<div class="loc-branch">${esc(b)}</div><div class="loc-grid">${groups[b]
    .sort((x, y) => x[0].localeCompare(y[0]))
    .map(([place, rs]) => `<div class="loc"><b>${esc(place)}</b><span><span class="t">${rs.map((r) => esc(r.t)).join(" · ")}</span>${rs[0]?.e ? ` <span class="e">≈ ${esc(rs[0].e)}</span>` : ""}</span></div>`).join("")}</div>`).join("");
  return fold("loc", "地", "Local varieties", `${total} towns and cities, from dialect surveys`, body);
}

function fold(id, ico, title, sub, body = "") {
  return `<details class="fold card" data-fold="${id}"><summary><span class="ico">${ico}</span><span><span>${esc(title)}</span><br><span class="sub">${esc(sub)}</span></span><span class="chev">${ICON.chev}</span></summary><div class="fold-body">${body}</div></details>`;
}

/** The dialects past Teochew, closed until the button is pressed. `open` when
 *  none of the main ones has a reading, so the page isn't left empty. */
function moreLangs(names, body, open = false) {
  if (!names.length) return "";
  const n = `${names.length} more dialect${names.length > 1 ? "s" : ""}`;
  return `<details class="more-langs"${open ? " open" : ""}><summary><span class="btn"><span class="when-closed">Show ${n}</span><span class="when-open">Hide ${n}</span>${ICON.chev}</span><span class="names">${esc(names.join(", "))}</span></summary>${body}</details>`;
}

// ------------------------------------------------------------- char view ----
async function charView(ch) {
  document.title = `${ch} · 漢字音庫`;
  if (!D.isHan(ch)) {
    view.innerHTML = `<div class="empty"><span class="han">?</span>“${esc(ch)}” isn't a Chinese character. <a href="#/s/${enc(ch)}">Search for “${esc(ch)}” instead</a>.</div>`;
    return;
  }
  view.innerHTML = `<div class="hero fade-in"><div class="hero-glyph">${esc(ch)}</div><div class="hero-main"><div class="skeleton" style="height:26px;width:60%"></div><div class="skeleton" style="height:16px;width:85%;margin-top:12px"></div></div></div>`;
  const e = await D.entry(ch);
  if (!e || (!e.v && !e.i && !e.d)) {
    view.innerHTML = `<div class="empty"><span class="han">${esc(ch)}</span>No readings recorded for this character yet.<br><a class="btn" style="margin-top:14px" href="${W.pageUrl(ch)}" target="_blank" rel="noopener">${ICON.ext} Try Wiktionary</a></div>`;
    return;
  }
  pushRecent(ch);
  document.title = `${ch} · 漢字音庫`;
  const k = e.k || [];
  const shown = ["tree", "cmp"].includes(settings.view) ? settings.view : "list";
  const man = e.v?.[D.colIdx("Mandarin")] || [];
  const can = e.v?.[D.colIdx("Cantonese")] || [];
  const simp = D.toSimp(ch) !== ch ? D.toSimp(ch) : null;
  const isSaved = saved().includes(ch);
  const rank = k[2];
  const pills = [
    k[0] ? `<span class="pill">${k[0]} strokes</span>` : "",
    k[1] ? `<span class="pill">radical <span class="han">${kangxi(k[1])}</span> ${k[1]}</span>` : "",
    rank ? `<span class="pill ${rank <= 3500 ? "accent" : ""}">${rank <= 3500 ? "Common" : "Standard"} · #${rank}</span>` : "",
    `<span class="pill">U+${ch.codePointAt(0).toString(16).toUpperCase()}</span>`,
  ].join("");
  const hiddenIds = new Set(settings.hidden);
  const sin = SINITIC();
  const shownCols = sin.filter((c) => !hiddenIds.has(c.id) && rowHTML(c, e));
  const shownRows = shownCols.map((c) => rowHTML(c, e));
  const mainRows = shownRows.filter((_, i) => MAIN_LANGS.has(shownCols[i].id)), moreCols = shownCols.filter((c) => !MAIN_LANGS.has(c.id));
  const hiddenCols = sin.filter((c) => hiddenIds.has(c.id) && rowHTML(c, e));
  const hiddenRows = hiddenCols.map((c) => rowHTML(c, e));
  const sino = sinoRows(e), hist = histRows(e);
  const variant = formsNote(e, simp);

  view.innerHTML = `
  <article class="fade-in">
    <div class="hero">
      <h1 class="hero-glyph" lang="zh-Hant">${esc(ch)}</h1>
      <div class="hero-main">
        <div class="hero-readings">
          ${man.slice(0, 3).map((r) => `<span class="r">${esc(r.t)}</span>`).join("")}
          ${can.length ? `<span class="r" style="font-size:19px;color:var(--ink-2)">${esc(can.slice(0, 2).map((r) => r.t).join(" / "))}<small>Cantonese</small></span>` : ""}
        </div>
        ${e.d ? `<p class="hero-def">${esc(e.d)}</p>` : ""}
        <div class="hero-meta">${pills}</div>
      </div>
      ${variant}
      <div class="hero-actions">
        ${(man[0]?.a ? urlBtn(A.keyUrl(man[0].a), { label: `Play ${man[0].t}` }) : ttsBtn(ch, "zh-CN", { label: "Play Mandarin" })).replace('class="play"', 'class="play" style="width:38px;height:38px"')}
        <button class="btn ${isSaved ? "on" : ""}" id="save-btn">${ICON.star}<span>${isSaved ? "Saved" : "Save"}</span></button>
        <button class="btn" id="copy-btn">${ICON.copy}<span>Copy</span></button>
        ${navigator.share ? `<button class="btn" id="share-btn">${ICON.share}<span>Share</span></button>` : ""}
        <a class="btn" href="#/dict/${enc(ch)}"><span>Words with ${esc(ch)}</span></a>
        <a class="btn ghost" href="${W.pageUrl(ch)}" target="_blank" rel="noopener">${ICON.ext}<span>Wiktionary</span></a>
      </div>
    </div>

    <div class="view-toggle" role="group" aria-label="Layout">
      <div class="seg" id="view-toggle">${[["list", "Readings"], ["tree", "Family tree"], ["cmp", "Compare"]].map(([v, t]) =>
        `<button data-v="${v}" class="${shown === v ? "on" : ""}" aria-pressed="${shown === v}">${t}</button>`).join("")}</div>
    </div>

    <section class="section" id="rd-tree" ${shown === "tree" ? "" : "hidden"}>
      <div class="section-head"><h2>How the readings evolved</h2><span class="han">語音演變</span></div>
      <div class="card tree-card">${T.treeHTML(e, ch)}</div>
    </section>

    <section class="section" id="rd-cmp" ${shown === "cmp" ? "" : "hidden"}>
      <div class="section-head"><h2>Sound by sound</h2><span class="han">聲韻對照</span></div>
      <div class="card cmp-card" id="cmp-table"></div>
      <div id="cmp-recon"></div>
    </section>

    <div id="rd-list" ${shown === "list" ? "" : "hidden"}>
    ${shownRows.length ? `<section class="section"><div class="section-head"><h2>Spoken today</h2><span class="han">現代漢語方言</span><span class="spacer"></span><a class="muted tg-link" href="#/tones">陰平 … 陽入?</a><span class="muted" style="font-size:12.5px">${shownRows.length} varieties</span></div>
      <div class="card">${mainRows.length ? `<div class="rows two">${mainRows.join("")}</div>` : ""}${moreLangs(moreCols.map((c) => c.label), `<div class="rows two">${moreCols.map((c) => rowHTML(c, e)).join("")}</div>`, !mainRows.length)}</div>
      ${shownRows.some((r) => r.includes("ⁿ")) ? `<p class="muted nasal-note">ⁿ marks a nasal vowel: say it through your nose, with no n sound at the end. Some spellings write it as a final n: Teochew <i>ian</i>, Changsha <i>lonn</i>.</p>` : ""}
      ${hiddenRows.length ? `<details class="fold card" style="margin-top:10px"><summary><span>Hidden in Settings: ${esc(hiddenCols.map((c) => c.label).join(", "))} · <u>show</u></span><span class="chev">${ICON.chev}</span></summary><div class="fold-body rows two">${hiddenRows.join("")}</div></details>` : ""}
    </section>` : ""}

    ${sino ? `<section class="section"><div class="section-head"><h2>Across East Asia</h2><span class="han">漢字文化圈</span></div><div class="card rows two">${sino}</div></section>` : ""}

    ${hist ? `<section class="section"><div class="section-head"><h2>Through history</h2><span class="han">歷史音韻</span></div><div class="card rows">${hist}</div></section>` : ""}
    </div>

    <section class="section">
      ${localityHTML(e)}
      ${fold("glyph", "字", "Glyph origin", "How the character was formed · Wiktionary")}
      ${fold("ety", "源", "Etymology", "Where the word comes from · Wiktionary")}
      ${fold("sources", "據", "Sources", "Where every reading on this page comes from")}
    </section>
    ${footer()}
  </article>`;

  $("#save-btn").onclick = (ev) => {
    const on = toggleSaved(ch);
    ev.currentTarget.classList.toggle("on", on);
    ev.currentTarget.querySelector("span").textContent = on ? "Saved" : "Save";
    toast(on ? `Saved ${ch}` : `Removed ${ch}`);
  };
  $("#copy-btn").onclick = async () => {
    toast(await copyText(ch) ? `Copied ${ch}` : "This browser blocked copying. Select the character and copy it yourself.");
  };
  if ($("#share-btn")) $("#share-btn").onclick = () =>
    navigator.share({ title: `${ch} · 漢字音庫`, text: `${ch} ${man[0]?.t || ""} — ${e.d || ""}`, url: location.href }).catch(() => {});
  T.bindTree($("#rd-tree"), e);
  $$("#view-toggle button").forEach((b) => b.addEventListener("click", () => {
    settings.view = b.dataset.v; saveSettings();
    $$("#view-toggle button").forEach((x) => {
      const on = x === b;
      x.classList.toggle("on", on); x.setAttribute("aria-pressed", on);
    });
    for (const v of ["tree", "cmp", "list"]) $(`#rd-${v}`).hidden = v !== b.dataset.v;
    if (b.dataset.v === "cmp") reconstructions();
  }));
  // the tables load when Compare is first opened, on the Middle Chinese
  // reading that Mandarin's first reading goes back to
  async function reconstructions() {
    const table = $("#cmp-table"), box = $("#cmp-recon");
    if (!box || table.childElementCount) return;
    table.innerHTML = `<div class="loading"><span class="spinner"></span>Loading…</div>`;
    const corr = await D.corr();
    const draw = (at) => {
      table.innerHTML = C.compareHTML(e, ch, corr, at);
      table.querySelectorAll("[data-mc]").forEach((b) => b.addEventListener("click", () => draw(+b.dataset.mc)));
    };
    draw(C.firstSource(e, corr));
    const html = await C.reconHTML(e, ch).catch(() => "");
    if (html && box.isConnected && !box.childElementCount)
      box.innerHTML = `<div class="section-head" style="margin-top:22px"><h2>How scholars reconstruct it</h2><span class="han">中古擬音</span></div><div class="card cmp-card">${html}</div>`;
  }
  if (shown === "cmp") reconstructions();
  bindLazyFolds(ch);  charDictNotes(ch).catch(() => {});
}

function bindLazyFolds(ch) {
  const lazy = {
    glyph: async () => {
      const html = await W.glyphOrigin(ch);
      return html ? `<div class="wikt">${html}<div class="wikt-src">From English Wiktionary · CC BY-SA 4.0</div></div>`
        : `<div class="loading">Wiktionary has no glyph-origin notes for ${esc(ch)}.</div>`;
    },
    ety: async () => {
      const parts = await W.etymology(ch);
      let last = "";
      return parts.length
        ? `<div class="wikt">${parts.map((x) => {
            const head = x.lang !== last ? `<h3 class="ety-lang"><a href="${W.pageUrl(ch, x.lang)}" target="_blank" rel="noopener">${esc(x.lang)}</a></h3>` : "";
            last = x.lang;
            return head + (x.title ? `<h4>${esc(x.title)}</h4>` : "") + x.html;
          }).join("")}<div class="wikt-src">From English Wiktionary · CC BY-SA 4.0 · <a href="${W.pageUrl(ch)}" target="_blank" rel="noopener">open the full page</a></div></div>`
        : `<div class="loading">Wiktionary has no etymology notes for ${esc(ch)}.</div>`;
    },
    sources: async () => {
      const rows = await D.provenance(ch);
      if (!rows.length) return `<div class="loading">No source records.</div>`;
      const label = (id) => id.startsWith("dial:") ? id.slice(5).replace("-", " · ") : (COL(id)?.label && COL(id).id === id ? `${COL(id).label}${COL(id).scheme ? ` (${COL(id).scheme})` : ""}` : id);
      return `<div class="prov-wrap"><table class="prov"><thead><tr><th>Variety</th><th>Reading</th><th>Source</th></tr></thead><tbody>${rows
        .map(([c, r, s, conf]) => `<tr class="${s === "ml" ? "ml" : ""}"><td>${esc(label(c))}</td><td class="r">${esc(r)}</td><td>${esc(s)}${conf != null && s === "ml" ? ` · ${Math.round(conf * 100)}%` : ""}</td></tr>`).join("")}</tbody></table></div>`;
    },
  };
  $$("details.fold[data-fold]").forEach((d) => {
    const fn = lazy[d.dataset.fold];
    if (!fn) return;
    d.addEventListener("toggle", async () => {
      if (!d.open || d.dataset.loaded) return;
      d.dataset.loaded = "1";
      const body = d.querySelector(".fold-body");
      body.innerHTML = `<div class="loading"><span class="spinner"></span>Loading…</div>`;
      try { body.innerHTML = await fn(); }
      catch { body.innerHTML = `<div class="loading">Couldn't reach Wiktionary. Check your connection and try again.</div>`; delete d.dataset.loaded; }
    });
  });
}

// ------------------------------------------------- phrase / ruby rendering --
const MIN_LANGS = new Set(["Hokkien", SG, "Teochew"]);
// Word-level readings stored on each word's first character, per variety
// (Mandarin from CC-CEDICT/pypinyin; Cantonese, Taiwanese Hokkien and Teochew
// from Wiktionary): 銀行 ngan4 hong4, 行長 hong4 zoeng2, 快樂 kuai3 lag8.
const WORD_KEY = { Mandarin: "x", Cantonese: "xy", Hokkien: "xh", [SG]: "xg", Teochew: "xt" };
const HIST_SYS = { "Middle Chinese (Baxter)": "mc", "Old Chinese (Zhengzhang)": "zz", "Old Chinese": "bs", "Proto-Min": "pm", "Proto-Southern-Min": "psm", "Hokkien 1604": "omin", "Hokkien 1837": "omin", "Fuzhou 1600": "omin" };
const nfc = (t) => (t || "").normalize("NFC").toLowerCase();

/** "Also written 关 (simplified), 関 (Japan)", and whose readings are here. */
function formsNote(e, simp) {
  const KIND = { t: "traditional", j: "Japan", v: "another standard form", o: "main form" };
  const forms = [], add = (f, label, gave) => { if (f && f !== e.ch && !forms.some((x) => x.f === f)) forms.push({ f, label, gave }); };
  if (e.from || D.toTrad(e.ch) !== e.ch) add(D.toTrad(e.ch), "traditional", !!e.from);
  for (const [f, kind, gave] of e.sf || []) add(f, KIND[kind], !!gave);
  add(simp, "simplified");
  for (const x of [...forms]) if (x.label === "traditional") add(D.toSimp(x.f), "simplified");
  if (!forms.length) return "";
  const link = (x) => `<a href="#/c/${enc(x.f)}" class="han">${esc(x.f)}</a>`;
  const from = forms.filter((x) => x.gave).map(link);
  return `<div class="variant-note">Also written ${forms.map((x) => `${link(x)} (${x.label})`).join(", ")}.${from.length ? ` Readings recorded only under ${from.join(" or ")} are included.` : ""}</div>`;
}

/** First reading for a column at each position: [{ch, r, han, pos, poly, how}].
 *  A word reading wins over the character's first reading; a reading the
 *  user picked or a translator gave (`overrides`, keyed by pos: a reading or
 *  its text) wins over both. `poly` marks a
 *  character whose reading was a guess among several. With `literary`,
 *  Hokkien/Teochew take the literary (文讀) reading where one is marked, as
 *  classical poems are recited (and colloquial word readings are skipped). */
function perChar(list, ents, colId, { literary = false, overrides = null, base = "", names = null } = {}) {
  if (colId === "Japanese On") return jaCells(list, ents, { overrides, base, names });
  const k = D.colIdx(colId);
  const lit = literary && MIN_LANGS.has(colId);
  const ctx = WORD_KEY[colId] && !lit ? wordReadings(list, ents, WORD_KEY[colId]) : [];
  const taiwanese = colId === "Hokkien" && !lit && TW.isTaiwanese(list.join(""));
  return list.map((ch, i) => {
    const e = ents[i];
    const rs = e?.v?.[k] || [];
    let r = e ? ((lit && rs.find((x) => x.k === "l")) || rs[0] || e.i?.[k]?.[0] || null) : null;
    let how = "";
    if (ctx[i]) {
      const t = ctx[i].replace(/^~/, "");              // ~: how Hokkien at large says the word
      r = rs.find((x) => nfc(x.t) === nfc(t)) || (t === ctx[i] ? { t } : { t, s: "g" }); how = "word";
      if (r.s && t === ctx[i]) r = { ...r, s: "" };    // recorded for Singapore in this very word
    }
    const own = taiwanese && !ctx[i] && TW.usual(ch, list[i + 1]);
    if (own) { r = rs.find((x) => x.t === own.t && x.a) || own; how = "word"; }
    const pos = `${base}${i}`;
    const o = overrides?.get(pos);
    if (o) { r = rs.find((x) => x.t === (o.t || o)) || (o.t ? o : { t: o }); how = "picked"; }
    // reconstructions: the same sound-alike as the character page's IPA line,
    // and the form without the scholar's note: *sreŋ (or *s.reŋ ?)
    const sys = HIST_SYS[colId];
    if (sys && r?.t) {
      const { form } = N.splitNote(r.t);
      r = { ...r, t: form, e: N.analyse(form, sys).respell.replace(/ · .*/, "") };
    }
    return { ch, r, han: D.isHan(ch), pos, poly: !how && (sys ? N.mergeForms(rs) : rs).length > 1, how, known: !!e };
  });
}

/** Readings that depend on the word (長城 cháng chéng, 銀行 yín háng), over
 *  the words stored on each character's entry. */
function wordReadings(list, ents, key = "x") {
  const out = new Array(list.length).fill(null);
  const std = list.map((c, i) => D.wordForm(c, ents[i]));      // 関係 is stored as 關係
  const words = splitWords(list.length, (i, L) => {
    const ws = ents[i]?.[key];
    const p = (ws?.[list.slice(i, i + L).join("")] ?? ws?.[std.slice(i, i + L).join("")])?.split(" ");
    return p && p.length === L ? p : null;
  });
  for (const [i, p] of words) p.forEach((s, k) => { out[i + k] = s; });
  return out;
}

/** What the Japanese line shows: names, other readings, and kanji that are in
 *  no word or name the dictionaries have. */
function jaNote(cells) {
  const han = cells.filter((c) => c.han), loose = han.filter((c) => !c.word && !c.alone);
  const also = han.filter((c) => c.word?.also.length);
  const parts = [];
  const J = (t) => `<span class="han">${esc(t)}</span>`;
  const uniq = (cs) => [...new Map(cs.map((c) => [c.word.spelling, c])).values()];
  const named = uniq(han.filter((c) => c.word?.name)), sure = named.filter((c) => !c.word.unclear), unsure = named.filter((c) => c.word.unclear);
  if (sure.length) parts.push(`${sure.map((c) => J(c.word.spelling)).join(", ")}: read as ${sure.length > 1 ? "names" : "a name"}, from the Japanese names dictionary (JMnedict).`);
  if (unsure.length) parts.push(`${unsure.map((c) => `${J(c.word.spelling)} is a name read ${esc(c.r.t.split("／").join(" or "))}`).join("; ")}. Which one depends on the ${unsure.every((c) => c.word.given) ? "person" : "place or family"}.`);
  // 徹底度: worked out (readWhole in ja.js)
  const guess = uniq(han.filter((c) => c.word?.guess)), one = (c) => Array.from(c.ch).length < 2, sureG = guess.filter((c) => !c.word.unclear && !one(c)), added = guess.filter((c) => !c.word.unclear && one(c)), unsureG = guess.filter((c) => c.word.unclear);
  if (sureG.length) parts.push(`${sureG.map((c) => J(c.word.spelling)).join("、")}: not listed as a word of its own here, so read the way ${sureG.length > 1 ? "these" : "this"} usually ${sureG.length > 1 ? "are" : "is"} in other compounds.`);
  if (added.length) parts.push(`${added.map((c) => J(c.word.spelling)).join("、")}: read the way ${added.length > 1 ? "they usually are" : "it usually is"} when joined to a word.`);
  if (unsureG.length) parts.push(`${unsureG.map((c) => `${J(c.word.spelling)} could be ${c.r.t.split("／").map(J).join(" or ")}`).join("; ")}, going by other compounds.`);
  // 降ります: 降る or 降りる, written the same
  const either = uniq(han.filter((c) => c.word?.form && c.word.unclear));
  const of = (w, r) => (w.of?.[r] && w.of[r][0] !== w.form[0] ? ` (${w.of[r][0]})` : "");
  if (either.length) parts.push(`${either.map(({ word: w, r }) => { const [a, b] = r.t.split("／"); return `${J(w.spelling)} can be ${J(a)}${of(w, b) ? ` (${J(w.form[0])})` : ""} or ${J(b + of(w, b))}`; }).join("; ")}. Which one depends on what is meant.`);
  // one kanji by itself: 方 ほう or かた
  const byItself = (cs) => [...new Map(cs.map((c) => [c.ch + c.r.t + c.alone.also, c])).values()];
  const two = byItself(han.filter((c) => c.alone?.unclear));
  if (two.length) parts.push(`${two.map((c) => `${J(c.ch)} can be ${c.r.t.split("／").map(J).join(" or ")} here`).join("; ")}.`);
  const others = [...uniq(also).map(({ word: w }) => `${J(w.spelling)} ${J(w.also.map((r) => r + of(w, r)).join("、"))}`),
    ...byItself(han.filter((c) => c.alone?.also.length)).map((c) => `${J(c.ch)} ${J(c.alone.also.join("、"))}`)];
  if (others.length) parts.push(`Also read: ${others.join("; ")}.`);
  const asName = uniq(han.filter((c) => c.word?.asName));
  if (asName.length) parts.push(`As a name: ${asName.map((c) => `${J(c.word.spelling)} ${esc(c.word.asName.join("、"))}`).join("; ")}.`);
  if (loose.length) {
    const dict = loose[0].looked ? "The Japanese dictionaries here (JMdict, and JMnedict for names) don't" : "The Japanese dictionary (JMdict) doesn't";
    const cs = `<span class="han">${esc([...new Set(loose.map((c) => c.ch))].join(" "))}</span>`;
    parts.push(loose.length === han.length
      ? `${dict} have this as a word, so its reading isn't known here. Each kanji shows its own on'yomi (カタカナ) and kun'yomi (ひらがな). Names above all are often read with the kun'yomi, or in a way of their own.`
      : `${cs}: not part of a word ${loose[0].looked ? "or name in the Japanese dictionaries here" : "in the Japanese dictionary (JMdict)"}, so shown with its own on'yomi (カタカナ) and kun'yomi (ひらがな).`);
  }
  return parts.length ? `<p class="min-note">${parts.join(" ")}</p>` : "";
}

const CLAUSE_END = /[，,、；;：:。！？!?]/;
function rubyCell({ ch, r, han, pos, poly, known, word, alone, kun, kana }) {
  // a Japanese word: one reading over all its kanji, each still tappable
  if (word) {
    const tip = [word.form && word.form[0] !== word.spelling ? `A form of ${word.form.join(" ")}` : "", word.also.length ? `Also read ${word.also.join("、")}` : ""].filter(Boolean).join(". ");
    return `<span class="ruby word"${tip ? ` title="${esc(tip)}"` : ""}><span class="rt han${word.also.length ? " poly" : ""}">${esc(r.t)}</span><span class="rb">${D.chars(ch).map((c) =>
    D.isHan(c) ? `<button class="wk" data-ch="${esc(c)}">${esc(c)}</button>` : esc(c)).join("")}</span><span class="en">${esc(jaRoman(r.t))}</span></span>`;
  }
  if (!han) return `<span class="ruby punct"><span class="rt">&nbsp;</span><span class="rb">${esc(ch)}</span></span>`;
  const rt = r ? `<span class="rt${r.m ? " ml" : ""}${r.s ? " unsure" : ""}${poly ? " poly" : ""}">${esc(r.t)}</span>`
    : `<span class="rt none">—</span>`;
  const en = kana && r ? `<span class="en">${esc(jaRoman(r.t))}${kun ? ` · 訓 ${esc(kun)}` : ""}</span>`
    : r?.e ? `<span class="en">≈ ${esc(r.e)}</span>` : "";
  const tip = !r ? (known ? "No reading recorded in this variety" : "This character isn't in the dictionary yet")
    : alone ? (alone.also.length ? `Also read ${alone.also.join("、")}` : "")
    : poly ? "This character has other readings here: tap to choose" : "";
  return `<button class="ruby" data-ch="${esc(ch)}"${pos != null ? ` data-pos="${esc(pos)}"` : ""}${tip ? ` title="${esc(tip)}"` : ""}>${rt}<span class="rb">${esc(ch)}</span>${en}</button>`;
}
/** Characters with readings above. Punctuation sticks to the character
 *  before it so a line never starts with a comma (nor a small kana or ー),
 *  while other kana can wrap: a verb's ending can be long. With `clauses`, each
 *  clause (，。 …) gets its own line, as poems are usually set. */
function rubyLine(cells, { clauses = false } = {}) {
  const groups = [];
  for (const c of cells) {
    if (!c.han && groups.length && !/[ぁ-ヺ]/.test(c.ch.replace(/[ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮ]/, ""))) groups[groups.length - 1].push(c);
    else groups.push([c]);
  }
  const lines = [[]];
  for (const g of groups) {
    lines[lines.length - 1].push(g);
    if (clauses && CLAUSE_END.test(g[g.length - 1].ch)) lines.push([]);
  }
  return lines.filter((l) => l.length).map((l) => `<div class="ruby-line">${l.map((g) =>
    g.length === 1 ? rubyCell(g[0]) : `<span class="rg">${g.map(rubyCell).join("")}</span>`).join("")}</div>`).join("");
}

/** Play button for a whole line in one language. */
function lineAudio(colId, cells, text) {
  const han = cells.filter((c) => c.han);
  const tts = { Mandarin: "zh-CN", Cantonese: "zh-HK", "Korean (Hangul)": "ko-KR", Vietnamese: "vi-VN" }[colId];
  if (colId === "Mandarin" || colId === "Cantonese") return ttsBtn(text, tts, { label: `Play in ${langName(colId)}` });
  if (colId === "Korean (Hangul)" || colId === "Vietnamese") {
    const t = han.map((c) => c.r?.t).filter(Boolean).join(" ");
    return t ? ttsBtn(t, tts, { label: `Play in ${langName(colId)}` }) : "";
  }
  // Japanese: only when every kanji is in a word whose reading is known
  if (colId === "Japanese On")
    // (after a number the voice joins the two itself: 10分 じゅっぷん)
    return (han.length || cells.some((c) => c.num)) && han.every((c) => (c.word || c.alone) && !(c.word || c.alone).unclear)
      ? ttsBtn(cells.map((c) => (c.word && !c.num || c.alone && !c.alone.number ? c.r.t : c.ch)).join(""), "ja-JP", { label: "Play in Japanese" }) : "";
  if (MIN_LANGS.has(colId)) {
    // one syllable at a time, citation tone: no tone sandhi (see MIN_NOTE)
    const urls = han.map((c) => A.keyUrl(c.r?.a)).filter(Boolean);
    return urls.length ? urlBtn(urls, { gap: 180, label: `Play each syllable in ${langName(colId)} (citation tones, no sandhi)` }) : "";
  }
  return "";
}

/** Shown wherever Hokkien or Teochew is read as a phrase. */
const MIN_NOTE = `<p class="min-note">Read syllable by syllable in citation tones. In connected speech Min tones change before another syllable (tone sandhi). The app doesn't model that, so a phrase sounds like a list of single syllables.</p>`;

/** The same for Singaporean Hokkien, which has no recordings. */
const sgNote = (cells) => `<p class="min-note">No recordings of Singaporean Hokkien are available. Tones are citation tones.${
  cells.some((c) => c.r?.s) ? " Readings in grey italics aren't recorded for Singapore: they are general Hokkien, or worked out." : ""}</p>`;

async function phraseView(text) {
  const list = D.chars(text.trim()).slice(0, 80);
  view.innerHTML = `<div class="loading"><span class="spinner"></span>Looking up ${esc(text)}…</div>`;
  const ents = await D.entries(list);
  const names = mayHaveNames(list) ? await D.jaNames(list, ents).catch(() => null) : null;
  document.title = `${text} · 漢字音庫`;
  const hidden = new Set(settings.hidden);
  const langs = [...SINITIC().map((c) => c.id).filter((id) => !hidden.has(id)),
                 "Korean (Hangul)", "Vietnamese", "Japanese On", "Middle Chinese (Baxter)", "Old Chinese"];
  // two rival reconstructions, as on a character's page
  const oldChinese = () => {
    const rows = [["Old Chinese", "Baxter–Sagart"], ["Old Chinese (Zhengzhang)", "Zhengzhang"]].map(([id, who]) => {
      const cells = perChar(list, ents, id);
      return cells.some((c) => c.r) ? `<div class="oc-row"><span class="pill">${who}</span>${rubyLine(cells)}</div>` : "";
    }).join("");
    return rows && `<div class="lang-line" data-col="Old Chinese"><div class="head"><b>Old Chinese</b><span class="native">${esc(COL("Old Chinese")?.native || "")}</span></div>${rows}<p class="min-note">Reconstructed, for about 1000 BCE. Scholars disagree, so two systems are shown.</p></div>`;
  };
  const line = (id) => {
    if (id === "Old Chinese") return oldChinese();
    const cells = perChar(list, ents, id, { names });
    if (!cells.some((c) => c.r)) return "";
    const c = COL(id);
    const notes = (id === "Japanese On" ? jaNote(cells) : "") + (["Korean (Hangul)", "Vietnamese", "Japanese On"].includes(id) ? `<div class="xnotes"></div>` : "");
    return `<div class="lang-line" data-col="${esc(id)}"><div class="head"><b>${esc(langName(id))}</b><span class="native">${esc(id === "Japanese On" ? "日本語" : c?.native || "")}</span><span class="spacer"></span>${lineAudio(id, cells, text)}</div>${rubyLine(cells)}${notes}${id === SG ? sgNote(cells) : MIN_LANGS.has(id) && list.length > 1 ? MIN_NOTE : ""}</div>`;
  };
  // Mandarin to Teochew, a button for the other dialects, then Korean,
  // Vietnamese, Japanese, Middle Chinese and Old Chinese
  const lines = langs.map((id) => [id, line(id)]).filter(([, html]) => html);
  const pick = (ok) => lines.filter(([id]) => ok(id)), html = (ls) => ls.map(([, h]) => h).join("");
  const dialect = (id) => COL(id)?.section === "sinitic";
  const main = pick((id) => MAIN_LANGS.has(id)), more = pick((id) => dialect(id) && !MAIN_LANGS.has(id)), rest = pick((id) => !dialect(id));
  const blocks = html(main) + moreLangs(more.map(([id]) => langName(id)), html(more), !main.length && !rest.length) + html(rest);
  view.innerHTML = `<article class="fade-in">
    <div class="phrase-hero">${list.map((ch) => D.isHan(ch) ? `<a href="#/c/${enc(ch)}" class="han">${esc(ch)}</a>` : `<span class="han" style="font-size:40px;color:var(--muted)">${esc(ch)}</span>`).join("")}</div>
    <p class="page-sub">Tap any character for its full page. Mandarin, Cantonese, Hokkien, Teochew and Japanese use the word's own reading where the dictionary has the word; <span class="poly-key">dotted</span> readings are a guess among several.</p>
    <div class="card">${blocks || `<div class="empty">No readings found.</div>`}</div>
    ${list.length > 6 ? `<p style="margin-top:14px"><a class="btn" href="#/read" id="open-reader">${ICON.book}<span>Open in the reader</span></a></p>` : ""}
    ${footer()}
  </article>`;
  const or = $("#open-reader");
  if (or) or.onclick = () => D.store.set("readDraft", text);
  phraseDictNotes(text).catch(() => {});
}

// ------------------------------------- dictionary notes on the look-up pages --
// The Korean / Vietnamese words the dictionary has for what's on screen, with
// their hanja / chữ Hán / chữ Nôm: 學生 → 학생 "student", học sinh "pupil".
const hanOf = (s) => (s?.[1] || "").split(" · ")[0].split(" ").filter((x) => D.chars(x).some(D.isHan));

async function dictWords(q, lang, keep, max = 3) {
  if (!(await dictReady()) || !X.meta()?.langs?.[lang]) return [];
  const refs = await X.search(q, { limit: 30, langs: [lang] });
  const sums = await X.summaries(refs);
  const out = [];
  refs.forEach((ref, i) => { if (sums[i] && out.length < max && keep(sums[i])) out.push({ ref, s: sums[i] }); });
  return out;
}

/** Words written `han` in a language's dictionary: spelled exactly so, or, if
 *  there are none, in that language's spelling of the characters (審查 → 審査).
 *  formsOf: a summary's written forms. */
async function dictWordsWritten(han, lang, formsOf, max = 3) {
  const all = await dictWords(han, lang, () => true, 30);
  const own = X.spellings(han, lang);
  const pick = (ok) => all.filter(({ s }) => formsOf(s).some(ok)).slice(0, max);
  const exact = pick((f) => f === han);
  return exact.length ? exact : pick((f) => own.includes(f));
}

const dictNoteHTML = (words) => words.map(({ ref, s }) => {
  const han = hanOf(s);
  if (ref.startsWith("ja")) {                                  // 学生 がくせい gakusei · student
    const kana = (s[1] || "").split(" · ")[0];
    return `<a class="xnote" href="#/w/${ref}" title="Open in the Dictionary"><span class="han">${esc(s[0])}</span> <span class="han xhan">${esc(kana)}</span> <span>${esc(kana ? jaRoman(kana) : "")}</span><span class="xg">${esc(s[2] || "")}</span></a>`;
  }
  const word = D.chars(s[0]).some(D.isHan) ? (s[1] || "") : s[0];     // 𤌄: its reading
  return `<a class="xnote" href="#/w/${ref}" title="Open in the Dictionary"><span class="han">${esc(word)}</span>${han.length && !D.chars(s[0]).some(D.isHan) ? ` <span class="han xhan">${esc(han.join(" "))}</span>` : ""}<span class="xg">${esc(s[2] || "")}</span></a>`;
}).join("");

/** Under the Korean and Vietnamese lines of a word: the word as each language
 *  has it in the dictionary, if it does. */
async function phraseDictNotes(text) {
  const trad = D.chars(text.trim()).map(D.toTrad).join("");
  if (D.chars(trad).length < 2 || !D.chars(trad).every(D.isHan)) return;
  // each language has its own spelling of some characters (學生 is 学生 in
  // Japanese, 審查 is 審査 in Korean): match those too
  if (!(await dictReady())) return;
  for (const [lang, id] of [["ko", "Korean (Hangul)"], ["vi", "Vietnamese"], ["ja", "Japanese On"]]) {
    const box = view.querySelector(`.lang-line[data-col="${CSS.escape(id)}"] .xnotes`);
    if (!box) continue;
    const words = await dictWordsWritten(trad, lang, (s) => (lang === "ja" ? [s[0]] : hanOf(s)));
    if (words.length) box.innerHTML = dictNoteHTML(words);
    // Japanese: play the word as Japanese says it (がくせい), not kanji by kanji
    const kana = lang === "ja" && (words[0]?.s[1] || "").split(" · ")[0];
    const head = box.closest(".lang-line")?.querySelector(".head");
    if (kana && head && !head.querySelector("button.play")) head.insertAdjacentHTML("beforeend", ttsBtn(kana, "ja-JP", { label: `Play ${kana}` }));
  }
}

/** On a character's page: the Korean word written with it (학 學 "learning"),
 *  and the Vietnamese words: Hán tự (học 學) and its Nôm readings (家 → nhà). */
async function charDictNotes(ch) {
  const t = D.toTrad(ch);
  for (const [lang, label] of [["ko", "Korean"], ["vi", "Vietnamese"]]) {
    const box = view.querySelector(`.xnotes[data-lang="${lang}"]`);
    if (!box) continue;
    const words = await dictWordsWritten(t, lang, (s) => (s[0] === t ? [] : hanOf(s)));
    // the character's own Vietnamese entry: its Nôm readings (家 → nhà)
    let nom = "";
    if (lang === "vi") {
      const own = (await dictWords(t, "vi", (s) => s[0] === t, 1))[0];
      const r = own && (await X.entry(own.ref))?.r;
      if (r?.nom?.length) nom = `<a class="xnote" href="#/w/${own.ref}" title="Open in the Dictionary"><span class="xg" style="max-width:none">Nôm</span><span>${esc(r.nom.slice(0, 6).join(", "))}</span></a>`;
    }
    if (words.length || nom) box.innerHTML = `<span class="xlabel">In the ${label} dictionary</span>${nom}${dictNoteHTML(words)}`;
  }
}

/** Typing Korean or Vietnamese in the main search: the word's hanja / chữ. */
async function searchDictWords(q) {
  const lang = /[가-힣]/.test(q) ? "ko" : /[à-ỹđ]/i.test(q) ? "vi" : null;
  if (!lang) return "";
  const k = X.fold ? X.fold(q) : q.toLowerCase();
  const words = await dictWords(q, lang, (s) => (X.fold ? X.fold(s[0]) : s[0].toLowerCase()) === k, 6);
  if (!words.length) return "";
  const cards = words.map(({ ref, s }) => {
    const han = hanOf(s);
    return `<a class="res" href="${han.length ? `#/p/${enc(han[0])}` : `#/w/${ref}`}"><span class="g han">${esc(han[0] || s[0])}</span><span class="p">${esc(s[0])}</span><span class="d">${esc(s[2] || "")}</span><span class="c">${han.length ? (lang === "ko" ? "hanja" : "chữ") : "no characters"}</span></a>`;
  }).join("");
  return `<section class="section"><div class="section-head"><h2>${lang === "ko" ? "Korean" : "Vietnamese"} “${esc(q)}”</h2><span class="muted" style="font-size:12.5px">from the Dictionary</span></div><div class="results">${cards}</div></section>`;
}

// ----------------------------------------------------------- search view ----
async function searchView(q) {
  view.innerHTML = `<div class="loading"><span class="spinner"></span>Searching…</div>`;
  const [byReading, byEnglish, dictSec] = await Promise.all([D.searchReading(q), D.searchEnglish(q), searchDictWords(q).catch(() => "")]);
  // Korean / Vietnamese typed in: the dictionary's word, not English matches
  // on its letters (hải sản → "san" → 僧)
  if (dictSec) byEnglish.length = 0;
  const all = [...new Set([...byReading.map((x) => x.ch), ...byEnglish])];
  const ents = await D.entries(all);
  const E = Object.fromEntries(all.map((c, i) => [c, ents[i]]));
  const card = (ch, sub = "") => {
    const e = E[ch]; if (!e) return "";
    const p = (e.v?.[D.colIdx("Mandarin")] || [])[0]?.t || "";
    return `<a class="res" href="#/c/${enc(ch)}"><span class="g han">${esc(ch)}</span><span class="p">${esc(p)}</span><span class="d">${esc(e.d || "")}</span>${sub ? `<span class="c">${esc(sub)}</span>` : ""}</a>`;
  };
  // first 24 of each list, the rest behind "Show all"
  const paged = (cards, id) => cards.length <= 24 ? cards.join("")
    : cards.slice(0, 24).join("") + `<div class="more-wrap" id="${id}" hidden>${cards.slice(24).join("")}</div>`
      + `<button class="btn more-btn" data-more="${id}">Show all ${cards.length}</button>`;
  const rd = paged(byReading.map((x) => card(x.ch, x.col ? `${x.col.label}${x.col.scheme && x.col.section !== "local" ? " · " + x.col.scheme : ""}` : "")).filter(Boolean), "more-rd");
  const en = paged(byEnglish.map((c) => card(c)).filter(Boolean), "more-en");
  document.title = `${q} · 漢字音庫`;
  view.innerHTML = `<div class="fade-in">
    <h1 class="page-title">“${esc(q)}”</h1>
    ${dictSec}
    ${rd ? `<section class="section"><div class="section-head"><h2>Characters read “${esc(q)}”</h2><span class="muted" style="font-size:12.5px">${byReading.length}</span></div><div class="results">${rd}</div></section>` : ""}
    ${en ? `<section class="section"><div class="section-head"><h2>Meaning “${esc(q)}”</h2><span class="muted" style="font-size:12.5px">${byEnglish.length}</span></div><div class="results">${en}</div></section>` : ""}
    ${!rd && !en && !dictSec ? `<div class="empty"><span class="han">無</span>Nothing found. Try a single English word (“moon”), a reading (“tian”, “jat1”, “then”) or paste Chinese characters.</div>` : ""}
    ${footer()}
  </div>`;
  $$("[data-more]").forEach((b) => b.addEventListener("click", () => {
    const box = $("#" + b.dataset.more);
    box.hidden = false; box.style.display = "contents"; b.remove();
  }));
}

// ------------------------------------------------------------ bottom sheet --
async function peek(ch, pos = null, orElse = null) {
  const sheet = $("#sheet"), bd = $("#sheet-backdrop");
  sheet.innerHTML = `<div class="grab"></div><div class="loading"><span class="spinner"></span></div>`;
  sheet.hidden = bd.hidden = false;
  const e = await D.entry(ch);
  if (!e && orElse) return orElse();       // a chữ Nôm with no page: its word
  if (!e) { sheet.innerHTML = `<div class="grab"></div><div class="empty">No data for ${esc(ch)}</div>`; return; }
  const ids = ["Mandarin", "Cantonese", "Hokkien", "Teochew", "Hakka", "Wu", "Korean (Hangul)", "Vietnamese", "Japanese"];
  const rows = ids.map((id) => {
    const r = D.first(e, id);
    if (!r) return "";
    const all = (e.v?.[D.colIdx(id)] || []).slice(0, 3).map((x) => x.t).join(" · ") || r.t;
    return `<div><b>${esc(langName(id))}</b><span class="t">${esc(all)}</span></div>`;
  }).join("");
  // on the Read page: let the reader pick which reading this character has here
  let choose = "";
  if (pos != null && readerCtx) {
    const ja = readerCtx.lang === "Japanese On", own = e.v?.[D.colIdx(ja ? "Japanese" : readerCtx.lang)] || [];
    // in Japanese, the readings it has by itself come first
    const rs = ja ? [...new Set([...Object.values(e.xs || {}).flatMap((x) => x.split(/[,／]/)), ...own.map((r) => r.t)])].map((t) => ({ t })) : own;
    const curT = readerCtx.out.querySelector(`button.ruby[data-pos="${CSS.escape(pos)}"] .rt`)?.textContent;
    if (rs.length > 1) {
      choose = `<div class="peek-choose"><div class="eyebrow">Reading here in ${esc(langName(readerCtx.lang))}</div><div class="chips">${rs.map((r) =>
        `<button class="chip-btn${r.t === curT ? " on" : ""}" data-pick="${esc(r.t)}">${esc(r.t)}${r.k === "l" ? " 文" : r.k === "v" ? " 白" : ""}</button>`).join("")}</div></div>`;
    }
  }
  sheet.innerHTML = `<div class="grab"></div>
    <div class="peek-head"><span class="g">${esc(ch)}</span><div><div style="font-size:15px;color:var(--ink-2)">${esc(e.d || "")}</div>
    <div class="row-flex" style="margin-top:10px">${ttsBtn(ch, "zh-CN", { label: "Play Mandarin" })}<a class="btn primary" href="#/c/${enc(ch)}">Open full page</a></div></div></div>
    ${choose}<div class="peek-list">${rows}</div>`;
  sheet.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => {
    pickReading(pos, b.dataset.pick); closeSheet();
  }));
}
function closeSheet() { $("#sheet").hidden = true; $("#sheet-backdrop").hidden = true; }
$("#sheet-backdrop").addEventListener("click", closeSheet);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSheet(); });
document.addEventListener("click", (ev) => {
  const r = ev.target.closest("button.ruby[data-ch], button.wk[data-ch]");
  if (!r) return;
  const cell = r.closest(".ruby");
  // a page can show several readings at once (Translate): the one tapped
  for (let n = r; n; n = n.parentElement) if (n.reader) { readerCtx = n.reader; break; }
  const mx = cell.dataset.mw != null && r.closest(".tr-text")?.mx;
  if (r.closest(".recite, .recite-chars") && !cell.classList.contains("peek")) { cell.classList.add("peek"); return; }
  peek(r.dataset.ch, readerCtx?.out?.contains(r) ? r.dataset.pos : null, mx && (() => mixedSheet(mx, +cell.dataset.mw)));
});

// ------------------------------------------------------------------ reader --
// The reading on screen, so a tapped character can be given another reading.
let readerCtx = null;     // { lang, overrides: Map, E, literary, out }
const SENT_RE = /[^。！？；!?;\n]+[。！？；!?;]?/g;
function langSelect(id, value) {
  return `<select class="select" id="${id}">${READ_LANGS.filter((l) => COL(l)).map((l) =>
    `<option value="${esc(l)}" ${l === value ? "selected" : ""}>${esc(langName(l))}${COL(l)?.audio || ["Hokkien", "Teochew"].includes(l) ? "  🔊" : ""}</option>`).join("")}</select>`;
}

/** ``given``: a reading (or null) for each hanzi in turn, where a translator
 *  said how it reads the sentence. */
async function renderReading(text, lang, out, { big = false, literary = false, wrap = false, given = [] } = {}) {
  const sentences = (text.match(SENT_RE) || []).map((s) => s.trim()).filter(Boolean);
  const all = [...new Set(D.chars(text).filter(D.isHan))];
  out.innerHTML = `<div class="loading"><span class="spinner"></span>Reading ${all.length} characters…</div>`;
  const ents = await D.entries(all);
  const E = Object.fromEntries(all.map((c, i) => [c, ents[i]]));
  const names = lang === "Japanese On" && mayHaveNames(D.chars(text.trim())) ? await D.jaNames(all, ents).catch(() => null) : null;
  const ctx = readerCtx = out.reader = { lang, overrides: new Map(), E, literary, out };
  let nth = 0;
  if (given.length) sentences.forEach((s, si) => D.chars(s).forEach((c, i) => { if (D.isHan(c) && given[nth++]) ctx.overrides.set(`${si}:${i}`, given[nth - 1]); }));
  const sentenceHTML = (s, si) => {
    const list = D.chars(s);
    const cells = perChar(list, list.map((c) => E[c] || null), lang, { literary, overrides: ctx.overrides, base: `${si}:`, names });
    return `<div class="sentence"><div class="${big ? "big-ruby" : ""}">${rubyLine(cells, { clauses: big && !wrap })}</div><div>${lineAudio(lang, cells, s)}</div></div>`;
  };
  const note = lang === SG ? `<div class="sentence min">${sgNote([{ r: { s: "g" } }])}</div>` : !MIN_LANGS.has(lang) ? ""
    : `<div class="sentence min">${literary
        ? MIN_NOTE.replace("</p>", " Literary (文讀) readings are used where known, as classical poems are recited.</p>")
        : MIN_NOTE}</div>`;
  if (!sentences.length) { out.innerHTML = `<div class="empty">Paste or type some Chinese text above.</div>`; return; }
  // long texts: draw the first part at once, the rest in batches, so a pasted
  // chapter doesn't freeze the page
  const BATCH = 60;
  // a translation comes first, the note on how it's read after it
  out.innerHTML = (wrap ? "" : note) + sentences.slice(0, BATCH).map(sentenceHTML).join("");
  for (let i = BATCH; i < sentences.length; i += BATCH) {
    await new Promise((r) => setTimeout(r, 0));
    if (out.reader !== ctx) return;                   // a newer reading replaced this one
    out.insertAdjacentHTML("beforeend", sentences.slice(i, i + BATCH).map((s, j) => sentenceHTML(s, i + j)).join(""));
  }
  if (wrap && note) out.insertAdjacentHTML("beforeend", note);
}

/** Give one character on the Read page another reading (from the peek sheet). */
function pickReading(pos, t) {
  const ctx = readerCtx;
  if (!ctx) return;
  ctx.overrides.set(pos, t);
  const btn = ctx.out.querySelector(`button.ruby[data-pos="${CSS.escape(pos)}"]`);
  if (!btn) return;
  const e = ctx.E[btn.dataset.ch];
  const kana = ctx.lang === "Japanese On";
  const rs = e?.v?.[D.colIdx(kana ? "Japanese" : ctx.lang)] || [];
  const r = rs.find((x) => x.t === t) || { t };
  btn.outerHTML = rubyCell({ ch: btn.dataset.ch, r, han: true, pos, poly: false, known: !!e, kana });
}

async function readView(fromUrl = "") {
  document.title = "Read · 漢字音庫";
  const draft = fromUrl || D.store.get("readDraft", "");
  const samples = await D.passages().catch(() => []);
  view.innerHTML = `<div class="fade-in">
    <h1 class="page-title">Read</h1>
    <p class="page-sub">Paste any Chinese text and read it in the variety you choose, with a reading over every character. Tap a character to look it up.</p>
    <div class="card pad reader-controls">
      <label class="field">Text<textarea class="input" id="rd-text" lang="zh" placeholder="今天天氣很好，我想去公園散步。">${esc(draft)}</textarea></label>
      <div class="stack">
        <label class="field">Read in${langSelect("rd-lang", settings.readLang)}</label>
        <label class="field">Sample passage<select class="select" id="rd-sample"><option value="">Choose a sample…</option>${samples.map((s, i) => `<option value="${i}">${esc(s.title)}</option>`).join("")}</select></label>
      </div>
    </div>
    <div class="card reader-out" id="rd-out"></div>
    ${footer()}
  </div>`;
  const ta = $("#rd-text"), sel = $("#rd-lang"), out = $("#rd-out");
  const go = () => {
    D.store.set("readDraft", ta.value);
    // keep the text in the address too, so a reload or a shared link reopens it
    const t = ta.value.trim();
    history.replaceState(null, "", t && t.length <= 1500 ? `#/read/${enc(t)}` : "#/read");
    settings.readLang = sel.value; saveSettings();
    renderReading(ta.value || "今天天氣很好，我想去公園散步。你要不要一起來？", sel.value, out);
  };
  let t;
  ta.addEventListener("input", () => { clearTimeout(t); t = setTimeout(go, 450); });
  sel.addEventListener("change", go);
  $("#rd-sample").addEventListener("change", (ev) => {
    const s = samples[+ev.target.value];
    if (s) { ta.value = s.text; go(); }
  });
  go();
}

// --------------------------------------------------------------- translate --
// Any of the languages into any other (Taiwanese Hokkien once the relay is set
// up: translate.js). Korean comes out in mixed script, its
// words from Chinese in hanja, and Vietnamese in Hán tự and chữ Nôm, with the
// hangul or quốc ngữ above (mixed.js); Mandarin, Cantonese and Japanese with
// their readings, as on the Read page.
const MIXED = { ko: M.mixKorean, vi: M.mixVietnamese };
const PLAIN = { ko: "hangul", vi: "quốc ngữ" };
let trSeq = 0;

// Whether this device has a font with the character. Many chữ Nôm are in
// Unicode's later blocks, which phones often lack: they would show as boxes.
const shown = new Map();
let glyphOf = null;
async function checkGlyphs(chars) {
  const late = [...new Set(chars)].filter((c) => !shown.has(c) && (c.length > 1 || (c >= "㐀" && c <= "䶿")));
  if (!late.length) return;
  await document.fonts?.load?.('24px "Noto Serif TC", "Nom Na Tong"', late.join("")).catch(() => {});
  if (!glyphOf) {
    const cv = Object.assign(document.createElement("canvas"), { width: 32, height: 32 }), g = cv.getContext("2d", { willReadFrequently: true });
    const font = `24px ${getComputedStyle(document.documentElement).getPropertyValue("--font-han") || "serif"}`;
    glyphOf = (c) => {
      g.clearRect(0, 0, 32, 32); g.font = font; g.textBaseline = "top"; g.fillText(c, 2, 2);
      return g.getImageData(0, 0, 32, 32).data.filter((_, i) => i % 4 === 3).join();
    };
  }
  const none = new Set(["\u{3fff0}", "\u{2fff0}"].map(glyphOf));       // nothing is encoded there
  for (const c of late) shown.set(c, !none.has(glyphOf(c)));
}
const canShow = (form) => D.chars(form).every((c) => shown.get(c) !== false);

/** A mixed-script text: words from mixed.js, each with its reading above. */
function mixedHTML(ps, id) {
  const lines = [[[]]];
  // Korean: how each syllable is said, by its place in the text
  const said = id === "ko" ? ps.map((p) => p.t).join("").split(/(\s+)/).flatMap((w) => N.romanSyllables(w)) : [];
  let place = 0;
  const syl = (t, inner = [...t].map(esc), above = []) => { const h = [...t].map((c, k) => (id === "ko" ? `<span class="sy">${above[k] || ""}<span>${inner[k]}</span><i>${/[가-힣]/.test(c) ? esc(said[place + k]) : "&nbsp;"}</i></span>` : inner[k])).join(""); place += [...t].length; return h; };
  const group = () => lines[lines.length - 1], put = (h) => group()[group().length - 1].push(h);
  const plain = (t) => `<span class="ruby punct"><span class="rt">&nbsp;</span><span class="rb">${syl(t)}</span></span>`;
  ps.forEach((p, i) => {
    if (/[^\p{L}]/u.test(p.t) && !p.form && !p.options && !p.base) {
      for (const bit of p.t.split(/(\n|\s+)/)) {
        if (bit === "\n") { place++; lines.push([[]]); }
        else if (/^\s+$/.test(bit)) { place += bit.length; if (group()[group().length - 1].length) group().push([]); }
        else if (bit) put(plain(bit));
      }
      return;
    }
    put(mixedCell(p, i, id, plain, syl));
  });
  return lines.map((l) => l.filter((g) => g.length)).filter((l) => l.length)
    .map((l) => `<div class="ruby-line mx">${l.map((g) => `<span class="rg">${g.join("")}</span>`).join("")}</div>`).join("");
}
function mixedCell(p, i, id, plain, syl) {
  if (!p.form || !canShow(p.form)) {
    if (p.open) return `<button class="ruby mx-open" data-mx="${i}" title="More than one word is said this way: tap to choose"><span class="rt">?</span><span class="rb">${syl(p.t)}</span></button>`;
    if (!p.base && !p.options && !p.form) return plain(p.t);
    return `<button class="ruby mx-plain" data-mx="${i}"><span class="rt">&nbsp;</span><span class="rb">${syl(p.t)}</span></button>`;
  }
  const n = id === "ko" ? p.form.length : p.t.length;
  const form = D.chars(p.form).map((c) => (D.isHan(c) ? `<button class="wk" data-ch="${esc(c)}">${esc(c)}</button>` : esc(c)));
  const read = (t) => `<button class="rt" data-mx="${i}"${p.guess ? ` title="A guess among several: tap to choose"` : ""}>${esc(t)}</button>`;
  // Korean: one syllable to a hanja, so each has its own above it
  const own = id === "ko" && [...p.t.slice(0, n)].map((c, k) => (D.isHan(p.form[k]) ? read(c) : ""));
  return `<span class="ruby word${p.guess ? " mx-guess" : ""}" data-mw="${i}">${own ? "" : read(p.t.slice(0, n))}<span class="rb">${own ? syl(p.t.slice(0, n), form, own) : form.join("")}</span></span>${p.t.length > n ? plain(p.t.slice(n)) : ""}`;
}
/** The mixed text as plain characters, for copying. */
const mixedText = (ps, id) => ps.map((p) => (id === "ko" ? p.form + p.t.slice(p.form.length) : p.form || p.t)).join("")
  .replace(/(?<=\p{Script=Han}) +(?=\p{Script=Han})/gu, id === "vi" ? "" : "$&");

function mixedNote(ps, id) {
  const has = (k) => ps.some((p) => p[k]);
  const boxes = ps.filter((p) => p.form && !canShow(p.form)).length;
  return `<p class="min-note">${[
    id === "ko" ? "Words from Chinese are in hanja, with the hangul above each. Native Korean words have none. Below each syllable is how it's said here, in Revised Romanization."
      : "Chữ Nôm never had one standard spelling: each word has the best-known one recorded. Words in the Latin alphabet have none recorded here.",
    "Tap a character for its sounds, or the reading above it for the word.",
    has("open") ? `<b>?</b> More than one word is said this way: tap to choose.` : "",
    has("guess") ? `<span class="poly-key">Dotted</span> words are a guess among several.` : "",
    boxes ? `This device has no font for the characters of ${boxes} word${boxes > 1 ? "s" : ""}, so ${boxes > 1 ? "they are" : "it is"} in quốc ngữ. Tap ${boxes > 1 ? "one" : "it"} for the character.` : "",
  ].filter(Boolean).join(" ")}</p>`;
}

async function drawMixed(ctx) {
  await checkGlyphs(ctx.ps.flatMap((p) => [p.form, ...(p.options || []).map((o) => o.form)]).join(""));
  ctx.out.mx = ctx;
  ctx.out.innerHTML = `<div class="big-ruby">${mixedHTML(ctx.ps, ctx.id)}</div>${mixedNote(ctx.ps, ctx.id)}`;
}
document.addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-mx]"), ctx = b?.closest(".tr-text")?.mx;
  if (ctx) mixedSheet(ctx, +b.dataset.mx).catch(() => closeSheet());
});

/** The dictionary's entry for exactly this word. */
async function exactEntry(word, lang) {
  if (!(await dictReady()) || !X.meta()?.langs?.[lang]) return null;
  const refs = await X.search(word, { limit: 80, langs: [lang] }), sums = await X.summaries(refs), k = word.toLowerCase();
  const i = sums.findIndex((s) => s && s[0].toLowerCase() === k);
  return i < 0 ? null : X.entry(refs[i]);
}
/** The sheet of one word: its meaning, and the other words said the same. */
async function mixedSheet(ctx, i) {
  const p = ctx.ps[i], sheet = $("#sheet"), opts = p.options || [];
  sheet.innerHTML = `<div class="grab"></div><div class="loading"><span class="spinner"></span></div>`;
  sheet.hidden = $("#sheet-backdrop").hidden = false;
  const baseOf = (o) => o.base || p.base || p.t;
  const bases = [...new Set([baseOf(p), ...opts.map(baseOf)])];
  const E = Object.fromEntries(await Promise.all(bases.map(async (w) => [w, await exactEntry(w, ctx.id).catch(() => null)])));
  const gloss = (o) => {
    const all = E[baseOf(o)]?.d || [], ds = [...all.filter((d) => d.src === "KRDict"), ...all.filter((d) => d.src !== "KRDict")];
    let own = ds.filter((d) => (o.form ? (d.a || []).some(([f]) => f.startsWith(o.form)) : !d.a?.length));
    if (!own.length && !opts.length) own = ds;
    return [...new Set(own.map((d) => d.s?.[0]?.g).filter(Boolean))].slice(0, 2).join("; ") || (o.means || "").split("|")[0].trim().split(" ").slice(0, 5).join(", ");
  };
  const e = E[baseOf(p)], word = p.form && canShow(p.form) ? p.form : p.t;
  const code = (s) => D.chars(s).map((c) => `U+${c.codePointAt(0).toString(16).toUpperCase()}`).join(" ");
  const noFont = p.form && !canShow(p.form) ? `<p class="min-note">Written ${esc(code(p.form))} in chữ Nôm, which this device has no font for.</p>` : "";
  const choices = opts.length ? [...opts, ...(opts.some((o) => !o.form) ? [] : [{ form: "", none: true }])] : [];
  const isOn = (o) => !p.open && (o.form || "") === p.form;
  const tts = Tr.lang(ctx.id).tts;
  sheet.innerHTML = `<div class="grab"></div>
    <div class="peek-head mx-head"><span class="g">${esc(word)}</span><div><div class="mx-base">${esc(p.form ? baseOf(p) : "")}</div>
      <div style="font-size:15px;color:var(--ink-2)">${esc(p.open ? "Which word is it here?" : gloss(p))}</div>
      <div class="row-flex" style="margin-top:10px">${ttsBtn(baseOf(p), tts, { label: `Play ${baseOf(p)}` })}${e ? `<a class="btn" href="#/w/${e.ref}">Open in the Dictionary</a>` : ""}</div></div></div>
    ${choices.length ? `<div class="mx-opts" role="group" aria-label="Words said this way">${choices.map((o, k) =>
      `<button class="mx-opt${isOn(o) ? " on" : ""}" data-k="${k}"><b class="han">${esc(!o.form ? p.t : canShow(o.form) ? o.form : code(o.form))}</b><span>${o.none ? `Leave in ${PLAIN[ctx.id]}` : esc(gloss(o))}${!o.form && !o.none ? ` <i>(${PLAIN[ctx.id]})</i>` : ""}</span></button>`).join("")}</div>` : ""}
    ${noFont}${p.form ? `<div class="chips">${[...new Set(D.chars(p.form).filter((c) => D.isHan(c) && canShow(c)))].map((c) => `<a class="char-chip" href="#/c/${enc(c)}">${esc(c)}</a>`).join("")}</div>` : ""}`;
  sheet.querySelectorAll("[data-k]").forEach((b) => b.addEventListener("click", () => {
    const o = choices[+b.dataset.k];
    Object.assign(p, { form: o.form, base: o.base || p.base, open: false, guess: false });
    closeSheet(); drawMixed(ctx);
  }));
}

/** What the languages known for this text say, to tell apart words that sound
 *  the same: English words, and hanzi with their standard forms (駅 → 驛). */
async function trHints(got) {
  const cs = [...new Set(D.chars([got.zh, got.yue, got.ja].filter(Boolean).join("")).filter(D.isHan))];
  const ents = await D.entries(cs);
  return M.hints({ en: got.en || "", han: cs.flatMap((c, i) => [c, D.toTrad(c), D.wordForm(c, ents[i])]).join("") });
}

async function translateView(arg = "") {
  document.title = "Translate · 漢字音庫";
  const [, f = "", t = "", given = ""] = /^([a-z]+)-([a-z]+)(?:\/([\s\S]*))?$/.exec(arg) || [];
  const ok = (id) => !!Tr.lang(id);
  const st = { from: ok(f) ? f : "auto", to: ok(t) || t === "all" ? t : settings.trTo || "ko" };
  view.innerHTML = `<div class="fade-in">
    <h1 class="page-title">Translate <span class="han muted" style="font-size:20px">翻譯</span></h1>
    <p class="page-sub">Korean comes out with its hanja, Vietnamese in Hán tự and chữ Nôm, and you can tap any character.</p>
    <form class="card pad tr-form" id="tr-form">
      <textarea class="input" id="tr-text" maxlength="${Tr.MAX_CHARS}" aria-label="Text to translate" placeholder="Type in English, 中文, 廣東話, ${Tr.lang("nan") ? "臺語, " : ""}日本語, 한국어 or Tiếng Việt">${esc(given || D.store.get("trDraft", ""))}</textarea>
      <div class="tr-field"><span>To</span><div class="chips" role="group" aria-label="Translate to">${[...Tr.LANGS, { id: "all", name: "All" }].map((l) =>
        `<button type="button" class="chip-btn tr-to${l.id === st.to ? " on" : ""}" data-to="${l.id}" aria-pressed="${l.id === st.to}">${esc(l.name)}</button>`).join("")}</div></div>
      <div class="tr-row"><label class="tr-field"><span>From</span><select class="select" id="tr-from"><option value="auto">Detect language</option>${Tr.LANGS.map((l) =>
        `<option value="${l.id}"${l.id === st.from ? " selected" : ""}>${esc(l.name)}</option>`).join("")}</select></label>
        <button class="btn primary" type="submit">Translate</button></div>
      <p class="min-note">Your text is sent to MyMemory, an online translation service that may keep it${Tr.RELAY.url ? `, and to an AI model at Cloudflare, which doesn't keep it. Taiwanese Hokkien goes to ${esc(Tr.RELAY.by)}.` : "."} Don't enter anything private.</p>
    </form>
    <div id="tr-out"></div>
    ${footer()}
  </div>`;
  const ta = $("#tr-text"), out = $("#tr-out");
  const go = async () => {
    const text = ta.value.trim(), seq = ++trSeq;
    D.store.set("trDraft", ta.value);
    settings.trTo = st.to; saveSettings();
    history.replaceState(null, "", text ? `#/translate/${st.from}-${st.to}/${enc(text)}` : "#/translate");
    if (!text) { out.innerHTML = ""; return; }
    const done = runTranslate(text, st.from === "auto" ? Tr.detect(text) : st.from, st.to, out, () => seq === trSeq && out.isConnected);
    // on a phone the answer would start below the screen
    if (innerWidth < 760) { ta.blur(); out.scrollIntoView({ block: "start", behavior: "smooth" }); }
    await done;
  };
  $("#tr-form").addEventListener("submit", (ev) => { ev.preventDefault(); go(); });
  ta.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing && matchMedia("(pointer: fine)").matches) { ev.preventDefault(); go(); } });
  $("#tr-from").addEventListener("change", (ev) => { st.from = ev.target.value; });
  $$("[data-to]").forEach((b) => b.addEventListener("click", () => {
    st.to = b.dataset.to;
    $$("[data-to]").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b); });
    if (ta.value.trim()) go();
  }));
  if (given) go();
}

async function runTranslate(text, from, to, out, live) {
  const src = Tr.lang(from), targets = Tr.LANGS.filter((l) => l.id !== from && (to === "all" || l.id === to));
  const box = (l, title) => `<div class="lang-line" data-tr="${l.id}"><div class="head"><b>${esc(title || l.name)}</b><span class="native">${esc(l.native)}</span><span class="spacer"></span><span class="tr-tools row-flex"></span></div><div class="tr-text"><div class="loading"><span class="spinner"></span></div></div></div>`;
  const same = !targets.length, own = from !== "en" || same;
  out.innerHTML = (same ? `<p class="page-sub">That's already ${esc(src.name)}. Choose another language to translate it.</p>` : `<div class="card tr-card">${targets.map((l) => box(l)).join("")}</div>`)
    + (own ? `<div class="card tr-card">${box(src, "Your text")}</div>` : "")
    + (same ? "" : `<p class="min-note">Translated by machine (<a href="https://mymemory.translated.net/" target="_blank" rel="noopener">MyMemory</a>${Tr.polished(from, targets.map((l) => l.id)) ? ", wording improved by AI" : ""}${src.id === "nan" || targets.some((l) => l.id === "nan") ? `; Taiwanese Hokkien by <a href="${esc(Tr.RELAY.site)}" target="_blank" rel="noopener">${esc(Tr.RELAY.by)}</a>` : ""}), so it can be wrong.</p>`);
  const got = { [from]: text };
  const at = (id) => out.querySelector(`[data-tr="${id}"]`);
  const tools = (id, t, copy) => {
    const el = at(id).querySelector(".tr-tools"), l = Tr.lang(id);
    el.innerHTML = `${l.tts ? ttsBtn(t, l.tts, { label: `Play in ${l.name}` }) : ""}<button class="btn small tr-copy" type="button" aria-label="Copy the ${esc(l.name)}">${ICON.copy}</button>`;
    el.querySelector(".tr-copy").onclick = async () => toast(await copyText(copy()) ? "Copied" : "This browser blocked copying. Select the text and copy it yourself.");
  };
  const draw = async (id) => {
    const l = Tr.lang(id), el = at(id)?.querySelector(".tr-text"), t = got[id];
    if (!el) return;
    if (l.col) { await renderReading(t, l.col, el, { big: true, wrap: true, given: id === "nan" ? TW.readings(t, Tr.tailoOf(t)) : [] }); }
    else el.innerHTML = `<p class="tr-en">${esc(t)}</p>`;
    tools(id, t, () => t);
  };
  const fail = (id, err) => {
    at(id).querySelector(".tr-text").innerHTML = `<p class="tr-fail">${err instanceof Tr.Limit
      ? err.message ? "That's a lot of translations in one minute. Wait a moment and try again."
      : "Today's free translations are used up for this internet connection (5,000 characters a day). They come back tomorrow."
      : navigator.onLine === false || err instanceof TypeError ? "Couldn't reach the translation service. Check your connection and try again."
        : "The translation service had no answer for this. Try again, or put it another way."}</p>`;
  };
  const opt = { simplified: from === "zh" && D.chars(text).some((c) => D.toTrad(c) !== c) };
  if (own && !MIXED[from]) draw(from);
  await Promise.all(targets.map(async (l) => {
    try {
      const t = await Tr.translate(text, from, l.id, opt);
      if (!live()) return;
      got[l.id] = t;
      if (!MIXED[l.id]) await draw(l.id);
    } catch (err) { if (live()) fail(l.id, err); }
  }));
  // hanja and Nôm last: the other languages tell apart words that sound the same
  const mixed = Object.keys(MIXED).filter((id) => got[id] && at(id));
  if (!mixed.length || !live()) return;
  const tables = await Promise.all(mixed.map((id) => D.mixed(id)));
  const read = (H) => mixed.map((id, k) => MIXED[id](got[id], tables[k], H));
  let ps = read(await trHints(got));
  if (!got.en && ps.some((x) => x.some((p) => p.open || p.guess))) {
    got.en = await Tr.translate(text, from, "en", opt).catch(() => "");
    if (got.en) ps = read(await trHints(got));
  }
  if (!live()) return;
  await Promise.all(mixed.map(async (id, k) => {
    const ctx = { id, ps: ps[k], out: at(id).querySelector(".tr-text") };
    await drawMixed(ctx);
    tools(id, got[id], () => mixedText(ctx.ps, id));
  }));
}

// ------------------------------------------------------------------- poems --
// The poem source marks taboo-avoided characters (避諱) restored by the
// editors in brackets: [玄]宗. Show the character, marked, without brackets.
const TABOO_TIP = "Restored character: the source edition avoided it (避諱, a name taboo) and the editors put it back";
const tabooHTML = (t) => esc(t).replace(/\[([^\]]{1,4})\]/g, `<span class="taboo" title="${TABOO_TIP}">$1</span>`);
const unbracket = (t) => (t || "").replace(/\[([^\]]{1,4})\]/g, "$1");
const savedPoems = () => D.store.get("savedPoems", []);

const ANTH_ICON = { "唐詩三百首": "唐", "宋詞三百首": "宋", "詩經": "詩", "蒙學": "蒙" };
async function poemsView(anth) {
  document.title = "Poems · 漢字音庫";
  view.innerHTML = `<div class="loading"><span class="spinner"></span>Loading the library…</div>`;
  const poems = await D.poems();
  const anths = [...new Set(poems.map((p) => p.anthology))];
  const cur = anth && anths.includes(anth) ? anth : D.store.get("anth", anths[0]);
  view.innerHTML = `<div class="fade-in">
    <h1 class="page-title">Poems</h1>
    <p class="page-sub">Classical poetry to read aloud in any variety: the 300 Tang poems, 300 Song lyrics, the Book of Songs and the classic primers.</p>
    <div class="toolbar"><div class="seg" id="anth">${anths.map((a) => `<button data-a="${esc(a)}" class="${a === cur ? "on" : ""}"><span class="han">${esc(a)}</span></button>`).join("")}</div>
    <input class="input" id="poem-q" placeholder="Search title, author or a line: 李白, 静夜思…" style="max-width:320px" aria-label="Search poems">
    <select class="select" id="poem-author" style="max-width:220px" aria-label="Filter by author"></select>
    <select class="select" id="poem-sort" style="max-width:230px" aria-label="Sort poems"><option value="">Book order</option><option value="author">Author, by stroke count</option><option value="title">Title, by stroke count</option></select></div>
    <div class="card poem-list" id="plist" style="margin-top:14px"></div>
    ${footer()}
  </div>`;
  const list = $("#plist"), q = $("#poem-q"), au = $("#poem-author"), so = $("#poem-sort");
  let current = cur;
  const fillAuthors = () => {
    const n = {};
    poems.filter((p) => p.anthology === current).forEach((p) => { const a = unbracket(p.author); n[a] = (n[a] || 0) + 1; });
    const names = Object.keys(n).sort((a, b) => n[b] - n[a] || a.localeCompare(b, "zh-Hant"));
    au.innerHTML = `<option value="">All authors (${names.length})</option>` + names.map((a) => `<option value="${esc(a)}">${esc(a)} · ${n[a]}</option>`).join("");
  };
  const draw = () => {
    const raw = q.value.trim();
    // simplified input finds traditional titles (静夜思 → 靜夜思)
    const keys = [...new Set([raw, D.chars(raw).map(D.toTrad).join("")])].filter(Boolean);
    const hit = (t) => keys.some((k) => unbracket(t).includes(k));
    let pool = poems.filter((p) => p.anthology === current && (!au.value || unbracket(p.author) === au.value)
      && (!keys.length || hit(p.title) || hit(p.author) || p.lines.some(hit)));
    // Traditional-Chinese order is by stroke count (九 and 八 both have 2);
    // poems by an unknown author (不詳, 佚名, 無名氏) go after the named ones
    const unknown = (p) => so.value === "author" && /^(不詳|佚名|無名氏|闕名)$/.test(unbracket(p.author)) ? 1 : 0;
    if (so.value) pool = [...pool].sort((a, b) => unknown(a) - unknown(b)
      || unbracket(a[so.value]).localeCompare(unbracket(b[so.value]), "zh-Hant"));
    list.innerHTML = pool.length ? pool.slice(0, 400).map((p) => `<a class="poem-item" href="#/poem/${p.id}"><b>${tabooHTML(p.title)}</b><span>${tabooHTML(p.author)}</span><small>${tabooHTML(p.lines[0] || "")}</small></a>`).join("")
      : `<div class="empty">No poems match.</div>`;
  };
  fillAuthors();
  au.addEventListener("change", draw);
  so.addEventListener("change", draw);
  $("#anth").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-a]"); if (!b) return;
    current = b.dataset.a; D.store.set("anth", current);
    $$("#anth button").forEach((x) => x.classList.toggle("on", x === b));
    fillAuthors(); draw();
  });
  q.addEventListener("input", draw);
  draw();
}

async function poemView(id) {
  const poems = await D.poems();
  const p = poems.find((x) => x.id === id);
  if (!p) { view.innerHTML = `<div class="empty">Poem not found.</div>`; return; }
  document.title = `${unbracket(p.title)} · 漢字音庫`;
  const isSaved = savedPoems().includes(p.id);
  const hasTaboo = /\[[^\]]{1,4}\]/.test([p.title, p.author, ...p.lines].join(""));
  view.innerHTML = `<article class="fade-in">
    <div class="row-flex" style="margin-bottom:6px"><a class="btn ghost" href="#/poems">← All poems</a><span class="spacer"></span>
      <button class="btn ${isSaved ? "on" : ""}" id="save-poem">${ICON.star}<span>${isSaved ? "Saved" : "Save"}</span></button></div>
    <div class="poem-head"><h1>${tabooHTML(p.title)}</h1><p class="han">${tabooHTML(p.author)} · ${esc(p.anthology)}</p></div>
    <div class="toolbar" style="justify-content:center">
      <div style="min-width:200px">${langSelect("pm-lang", settings.readLang)}</div>
      <div class="seg" id="recite"><button data-r="" class="on">Read</button><button data-r="recite">Hide readings</button><button data-r="recite-chars">Hide characters</button></div>
    </div>
    <div class="card" style="margin-top:16px" id="pm-out"></div>
    ${p.note ? `<p class="note" style="margin-top:14px">${esc(p.note)}</p>` : ""}
    ${hasTaboo ? `<p class="note muted" style="margin-top:10px"><span class="taboo">Underlined</span> characters were avoided in the source edition (避諱, a name taboo) and restored by its editors.</p>` : ""}
    ${footer()}
  </article>`;
  const out = $("#pm-out"), sel = $("#pm-lang");
  const go = () => { settings.readLang = sel.value; saveSettings(); renderReading(p.lines.map(unbracket).join("\n"), sel.value, out, { big: true, literary: true }); };
  $("#save-poem").onclick = (ev) => {
    const list = savedPoems(), on = !list.includes(p.id);
    D.store.set("savedPoems", on ? [p.id, ...list] : list.filter((x) => x !== p.id));
    ev.currentTarget.classList.toggle("on", on);
    ev.currentTarget.querySelector("span").textContent = on ? "Saved" : "Save";
    toast(on ? `Saved ${unbracket(p.title)}` : `Removed ${unbracket(p.title)}`);
  };
  sel.addEventListener("change", go);
  $("#recite").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-r]"); if (!b) return;
    $$("#recite button").forEach((x) => x.classList.toggle("on", x === b));
    out.classList.remove("recite", "recite-chars");
    $$(".ruby.peek", out).forEach((r) => r.classList.remove("peek"));
    if (b.dataset.r) out.classList.add(b.dataset.r);
  });
  go();
}

// ----------------------------------------------------------- saved/settings --
async function savedView() {
  document.title = "Saved · 漢字音庫";
  const s = saved(), r = recent(), sp = savedPoems(), sw = savedWords();
  const allPoems = sp.length ? await D.poems().catch(() => []) : [];
  const poemById = Object.fromEntries(allPoems.map((x) => [x.id, x]));
  const chip = (c) => `<a class="char-chip" href="#/c/${enc(c)}">${esc(c)}</a>`;
  const langs = SINITIC();
  const hidden = new Set(settings.hidden);
  view.innerHTML = `<div class="fade-in">
    <h1 class="page-title">Saved</h1>
    <div class="card pad"><div class="eyebrow" style="margin-bottom:10px">Saved characters</div>
      ${s.length ? `<div class="chips">${s.map(chip).join("")}</div>` : `<p class="muted" style="margin:0">Tap ★ Save on any character to keep it here.</p>`}</div>
    <div class="card pad" style="margin-top:14px"><div class="eyebrow" style="margin-bottom:10px">Saved words</div>
      ${sw.length ? `<div class="results">${sw.map((w) => `<a class="res dres" href="#/dict/${enc(w.h)}"><span class="g han">${esc(w.h)}</span><span class="p"></span><span class="d">${esc(w.g || "")}</span><span class="c">${esc(X.LANG[w.lang]?.short || "")}</span></a>`).join("")}</div>`
        : `<p class="muted" style="margin:0">Tap ★ Save on any dictionary entry to keep it here.</p>`}</div>
    <div class="card pad" style="margin-top:14px"><div class="eyebrow" style="margin-bottom:10px">Saved poems</div>
      ${sp.length ? `<div class="poem-list">${sp.map((id) => poemById[id]).filter(Boolean).map((x) => `<a class="poem-item" href="#/poem/${x.id}"><b>${tabooHTML(x.title)}</b><span>${tabooHTML(x.author)}</span></a>`).join("")}</div>`
        : `<p class="muted" style="margin:0">Tap ★ Save on any poem to keep it here.</p>`}</div>
    <div class="card pad" style="margin-top:14px"><div class="eyebrow" style="margin-bottom:10px">Recently viewed</div>
      ${r.length ? `<div class="chips">${r.map(chip).join("")}</div>` : `<p class="muted" style="margin:0">Characters you look up appear here.</p>`}</div>
    <div class="row-flex" style="margin-top:12px;gap:8px">
      <button class="btn" id="export-btn">Export saved list</button>
      <label class="btn" style="cursor:pointer">Import…<input type="file" id="import-file" accept="application/json,.json" hidden></label>
    </div>

    <section class="section"><div class="section-head"><h2>Settings</h2></div>
    <div class="card settings">
      <div class="setting"><div class="txt"><b>Appearance</b><span>Follow the system, or pick one</span></div>
        <div class="seg" id="theme">${["auto", "light", "dark"].map((t) => `<button data-t="${t}" class="${settings.theme === t ? "on" : ""}">${t[0].toUpperCase() + t.slice(1)}</button>`).join("")}</div></div>
      <label class="setting" for="set-ipa"><span class="txt"><b>Show IPA</b><span>Phonetic transcription under each romanised reading</span></span>
        <span class="switch"><input type="checkbox" role="switch" id="set-ipa" ${settings.ipa ? "checked" : ""}><span></span></span></label>
      <label class="setting" for="set-en"><span class="txt"><b>Show ≈ English hints</b><span>A rough English sounds-like for each reading</span></span>
        <span class="switch"><input type="checkbox" role="switch" id="set-en" ${settings.en ? "checked" : ""}><span></span></span></label>
      <div class="setting" style="display:block"><div class="txt"><b>Varieties shown first</b><span>Tap to hide the ones you don't need; hidden ones stay one tap away.</span></div></div>
      <div class="lang-toggles" id="langs">${langs.map((c) => `<button data-id="${esc(c.id)}" class="${hidden.has(c.id) ? "" : "on"}" aria-pressed="${!hidden.has(c.id)}">${esc(c.label)} <span class="han">${esc(c.native)}</span></button>`).join("")}</div>
      <div class="setting"><div class="txt"><b>Use offline</b><span id="off-txt">Save every reading on this device (about ${Math.round((D.meta().offlineBytes || 0) / 1e6)} MB) so lookups work with no connection. Audio and Wiktionary still need the internet.</span></div>
        <span class="row-flex" style="gap:6px;flex:none"><button class="btn" id="off-btn" ${navigator.serviceWorker?.controller ? "" : "disabled"}>Download</button>
        <button class="btn ghost" id="off-rm" hidden>Remove</button></span></div>
      <div class="setting" style="display:block"><div class="txt"><b>Dictionary offline</b><span>Download a language to look its words up with no connection. Each is a one-off download; it's kept until the dictionary itself changes.</span></div></div>
      <div id="dict-off"></div>
    </div></section>

    <section class="section"><div class="section-head"><h2>About</h2></div>
    <div class="card pad note">
      <p style="margin-top:0"><b>漢字音庫</b> brings together the pronunciations of ${D.meta().chars.toLocaleString()} Chinese characters across ${langs.length} Sinitic varieties, ${Object.keys(D.cols().reduce((a, c) => (c.section === "local" ? (a[c.id] = 1, a) : a), {})).length} local dialect points, Middle and Old Chinese, and Japanese, Korean and Vietnamese.</p>
      <p>Readings come from Unihan, Wiktionary, kaikki.org, MCPDict (漢字音典), Baxter–Sagart, ytenx and qieyun-data. Japanese word and name readings come from JMdict and JMnedict (EDRDG, CC BY-SA). Readings marked <span class="badge-ml">ML</span> are predicted by a model, not attested. Hokkien readings are Taiwanese and Teochew readings are Swatow (Shantou), from Wiktionary's place-tagged readings, with dialect surveys for characters it lacks. Singaporean Hokkien is recorded for about 1,800 characters and 2,600 words (Wiktionary, and Wikipedia for a few words). Its other readings are labelled “general” (the reading Hokkien has at large) or “worked out” (from the places that agree with Singapore most often), and it has no audio. Teochew audio is from <a href="https://www.mogher.com" target="_blank" rel="noopener">mogher.com</a>, recorded by a Chaozhou-city speaker, so a few vowels differ from Swatow (Chaozhou -iêng / -uêng for Swatow -iang / -uang). Taiwanese Hokkien audio is ithuan.tw's <a href="https://ithuan.tw" target="_blank" rel="noopener">SuiSiann</a> voice. Both play one syllable at a time in citation tone: tone sandhi isn't applied. Mandarin syllables are recorded by Chen Wang (<a href="https://github.com/hugolpz/audio-cmn" target="_blank" rel="noopener">audio-cmn</a>, CC BY-SA). Vietnamese syllables are recorded by a Hanoi speaker on Lingua Libre (CC0), available for about one reading in five. Other voices are your device's own (<a href="https://github.com/zzz9269/hanzi-sound-library/blob/main/web/audio/CREDITS.md" target="_blank" rel="noopener">audio credits</a>).</p>
      <p style="margin-bottom:0">Data built ${esc(D.meta().built)} · <a href="https://github.com/zzz9269/hanzi-sound-library" target="_blank" rel="noopener">Source code and data credits</a></p>
    </div></section>
  </div>`;
  $("#theme").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-t]"); if (!b) return;
    settings.theme = b.dataset.t; saveSettings();
    $$("#theme button").forEach((x) => x.classList.toggle("on", x === b));
  });
  const offBtn = $("#off-btn");
  if (!navigator.serviceWorker?.controller) offBtn.title = "Available in the installed app (or after one reload)";
  const offV = D.store.get("offlineV", "");
  const offRm = $("#off-rm");
  if (offV === D.meta().v) { offBtn.textContent = "Downloaded ✓"; offRm.hidden = false; }
  else if (offV) { offBtn.textContent = "Update"; offBtn.title = "The dictionary has changed since you downloaded it"; offRm.hidden = false; }
  offRm.onclick = () => {
    navigator.serviceWorker?.controller?.postMessage({ type: "clear-offline" });
    D.store.set("offlineV", "");
    offBtn.textContent = "Download"; offRm.hidden = true;
    toast("Offline data removed");
  };
  offBtn.onclick = () => {
    const sw = navigator.serviceWorker?.controller;
    if (!sw) return;
    offBtn.disabled = true; offBtn.textContent = "Starting…";
    sw.postMessage({ type: "prefetch", urls: D.offlineUrls() });
  };
  dictOfflineUI();
  $("#export-btn").onclick = () => {
    const blob = new Blob([JSON.stringify({ app: "hanzi-sound-library", saved: saved(), savedPoems: savedPoems(), savedWords: savedWords(), recent: recent() }, null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = "hanzi-saved.json";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  $("#import-file").onchange = async (ev) => {
    const f = ev.target.files?.[0]; if (!f) return;
    try {
      const j = JSON.parse(await f.text());
      const merge = (key, list) => Array.isArray(list) && D.store.set(key, [...new Set([...D.store.get(key, []), ...list.filter((x) => typeof x === "string")])]);
      merge("saved", j.saved); merge("savedPoems", j.savedPoems);
      if (Array.isArray(j.savedWords)) {
        const have = savedWords(), key = (w) => `${w.lang}:${w.h}`, seen = new Set(have.map(key));
        D.store.set("savedWords", [...have, ...j.savedWords.filter((w) => w && typeof w.h === "string" && X.LANG[w.lang] && !seen.has(key(w)))]);
      }
      toast("Imported"); savedView();
    } catch { toast("That file isn't a saved-list export"); }
  };
  $("#set-ipa").onchange = (ev) => { settings.ipa = ev.target.checked; saveSettings(); };
  $("#set-en").onchange = (ev) => { settings.en = ev.target.checked; saveSettings(); };
  $("#langs").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-id]"); if (!b) return;
    const id = b.dataset.id;
    const h = new Set(settings.hidden);
    if (h.has(id)) h.delete(id); else h.add(id);
    settings.hidden = [...h]; saveSettings();
    b.classList.toggle("on", !h.has(id)); b.setAttribute("aria-pressed", !h.has(id));
  });
}

// ------------------------------------------------------------------- home ---
function homeView() {
  document.title = "漢字音庫 · Hanzi Sound Library";
  const common = D.meta().common || "";
  const r = recent().slice(0, 16);
  view.innerHTML = `<div class="fade-in">
    <div class="home-hero">
      <div class="big-seal">音</div>
      <h1>漢字音庫</h1>
      <p>How every Chinese character sounds, in Mandarin, Cantonese, Hokkien, Teochew, Hakka, Wu and more, through Middle and Old Chinese, and in Japanese, Korean and Vietnamese.</p>
      <div class="try">
        ${["天", "葉", "行", "愛", "龍"].map((c) => `<a href="#/c/${enc(c)}"><span class="han">${c}</span></a>`).join("")}
        <a href="#/p/${enc("你好")}"><span class="han">你好</span></a>
        <a href="#/p/${enc("飲茶")}"><span class="han">飲茶</span></a>
        <a href="#/s/moon">moon</a><a href="#/s/tian">tian</a>
      </div>
    </div>
    <div class="home-grid">
      <div class="card pad daily" id="daily">
        <a class="daily-main" href="#/" id="daily-link">
          <span class="glyph" id="daily-g"></span>
          <span><span class="eyebrow">Character of the day</span><br><span id="daily-r" class="ipa" style="font-size:20px"></span><br><span id="daily-d" class="muted"></span></span>
        </a>
        <div class="daily-words" id="daily-w"></div>
      </div>
      <div class="tiles">
        <a class="tile wide" href="#/translate"><span class="han">譯</span><b>Translate</b><span>${Tr.lang("nan") ? "Seven" : "Six"} languages, with Korean in hanja and Vietnamese in chữ Nôm</span></a>
        <a class="tile" href="#/read"><span class="han">讀</span><b>Read</b><span>Any text, with readings over every character</span></a>
        <a class="tile" href="#/poems"><span class="han">詩</span><b>Poems</b><span>Tang & Song poetry, recite mode</span></a>
        <a class="tile" href="#/s/water"><span class="han">英</span><b>Search English</b><span>Find characters by meaning</span></a>
        <a class="tile" href="#/saved"><span class="han">藏</span><b>Saved</b><span>Your characters and settings</span></a>
        <a class="tile wide" href="#/tones"><span class="han">聲</span><b>Tones: 平上去入 and 陰陽</b><span>Why one character's tone differs in every variety</span></a>
        <a class="tile wide" href="#/sounds"><span class="han">韻</span><b>Sound correspondences</b><span>What each Middle Chinese sound became in Japanese, Korean, Cantonese…</span></a>
      </div>
    </div>
    ${r.length ? `<section class="section"><div class="section-head"><h2>Recently viewed</h2></div><div class="chips">${r.map((c) => `<a class="char-chip" href="#/c/${enc(c)}">${esc(c)}</a>`).join("")}</div></section>`
      : `<section class="section"><div class="section-head"><h2>Most common characters</h2><span class="muted" style="font-size:12.5px">a place to start</span></div><div class="chips">${D.chars(common).slice(0, 24).map((c) => `<a class="char-chip" href="#/c/${enc(c)}">${esc(c)}</a>`).join("")}</div></section>`}
    ${footer()}
  </div>`;
  D.daily().then((row) => {
    if (!$("#daily")) return;
    if (!row) { $("#daily").hidden = true; return; }
    const [ch, man, can, meaning, words] = row;
    $("#daily-link").href = `#/zh/${enc(ch)}`;
    $("#daily-g").textContent = ch;
    $("#daily-r").textContent = [man, can].filter(Boolean).join("  ·  ");
    $("#daily-d").textContent = meaning || "";
    // the character and each word open their dictionary entries
    $("#daily-w").innerHTML = (words || []).map(([w, py, gl]) =>
      `<a class="daily-word" href="#/zh/${enc(w)}"><span class="han">${esc(w)}</span> <span class="ipa">${esc(py)}</span> <span class="muted">${esc(gl)}</span></a>`).join("");
  });
}

function footer() {
  return `<p class="footer">漢字音庫 · data from Unihan, Wiktionary (CC BY-SA), MCPDict & more · <a href="https://github.com/zzz9269/hanzi-sound-library/blob/main/DATA_SOURCES.md" target="_blank" rel="noopener">credits</a></p>`;
}

// ------------------------------------------------------------ tones guide --
// What the tone-class chips (陰平 … 陽入) mean: the four Middle Chinese
// tones, the 陰/陽 split by voicing, and how each variety merged the eight
// classes. Example readings come from the app's own data, so the tables
// always agree with the character pages.
const TONE_VARIETIES = [
  ["Mandarin", "Beijing", "4", "陰平 陽平 上聲 去聲", "入 lost its stops and spread over all four tones; 陽上 with b- d- g- type initials joined 去"],
  ["Cantonese", "Guangzhou / Hong Kong", "9", "陰平 陽平 陰上 陽上 陰去 陽去 陰入 中入 陽入", "kept all eight, and split 陰入 again by vowel length"],
  ["Teochew", "Shantou", "8", "陰平 陽平 陰上 陽上 陰去 陽去 陰入 陽入", "kept all eight"],
  ["Taiwanese Hokkien", "Taipei", "7", "陰平 陽平 上聲 陰去 陽去 陰入 陽入", "陽上 joined 陽去, so 上 is one tone"],
  ["Fuzhou", "Fuzhou", "7", "陰平 陽平 上聲 陰去 陽去 陰入 陽入", "上 did not split"],
  ["Hakka", "Sixian", "6", "陰平 陽平 上聲 去聲 陰入 陽入", "上 and 去 did not split"],
  ["Gan", "Nanchang", "7", "陰平 陽平 上聲 陰去 陽去 陰入 陽入", "上 did not split; aspiration also decides between two of its tones"],
  ["Xiang", "Changsha", "6", "陰平 陽平 上聲 陰去 陽去 入聲", "上 and 入 did not split; 入 lost its stops but is still a tone of its own"],
  ["Wu", "Shanghai", "5", "陰平 陰去 陽去 陰入 陽入", "陰上 joined 陰去; 陽平 and 陽上 joined 陽去"],
  ["Jin", "Taiyuan", "5", "平聲 上聲 去聲 陰入 陽入", "only 入 split"],
];

function tonePick(e, col) {
  return D.first(e, col);
}
function toneCell(e, col, { ipa = false, play = "" } = {}) {
  const r = tonePick(e, col);
  if (!r) return `<td class="muted">—</td>`;
  const k = D.colIdx(col);
  const i = ipa ? e?.i?.[k]?.[0] : null;
  return `<td><span class="tg-r">${esc(r.t)}</span>${toneHTML(r)}`
    + (i ? `<span class="tg-ipa">${esc(i.t)}</span>` : "")
    + (play ? ttsBtn(play === "vi-VN" ? r.t : e.ch, play, { small: true, label: `Play ${r.t}` }) : "") + `</td>`;
}
function toneTable(es, cols, { ipa = [], play = {}, first = "" } = {}) {
  const head = cols.map((c) => `<th>${esc(c === "Wu" ? "Shanghai" : D.cols().find((x) => x.id === c)?.label || c)}</th>`).join("");
  return `<div class="tg-wrap"><table class="tg"><thead><tr><th>${esc(first)}</th>${head}</tr></thead><tbody>${es.map((e) =>
    e ? `<tr><th><a class="han" href="#/c/${enc(e.ch)}">${esc(e.ch)}</a></th>${cols.map((c) =>
      toneCell(e, c, { ipa: ipa.includes(c), play: play[c] || "" })).join("")}</tr>` : "").join("")}</tbody></table></div>`;
}

/** #/sounds/<variety>/<ini|rime>: what each Middle Chinese initial and rhyme
 *  became there, with counts and examples from the app's readings. */
async function soundsView(lang = "kanon", kind = "ini") {
  document.title = "Sound correspondences · 漢字音庫";
  if (!C.SOUND_LANGS[lang]) lang = "kanon";
  if (kind !== "rime") kind = "ini";
  view.innerHTML = `<div class="loading"><span class="spinner"></span>Loading…</div>`;
  const corr = await D.corr();
  view.innerHTML = `<div class="fade-in">
    <h1 class="page-title">Sound correspondences</h1>
    <p class="page-sub">Take a Middle Chinese sound and see what it regularly became. The counts come from this app's readings, so each one can be checked by tapping its characters.</p>
    <div class="toolbar"><select class="select" id="sn-lang" aria-label="Variety">${Object.entries(C.SOUND_LANGS).map(([k, v]) => `<option value="${k}"${k === lang ? " selected" : ""}>${esc(v)}</option>`).join("")}</select>
      <div class="seg" id="sn-kind"><button data-k="ini">Initials</button><button data-k="rime">Rhymes</button></div>
      <input class="input" id="sn-q" type="search" aria-label="Filter" autocapitalize="off" autocomplete="off" style="max-width:260px"></div>
    <div class="card snd-list" id="sn-out"></div>
    <p class="cmp-key">Only clear cases count: characters with one Middle Chinese reading and one reading in the variety. Middle Chinese values are Baxter's, in IPA. A rhyme's name gives its lips (開 plain, 合 rounded), its division (一 to 四; 三A, 三B and 三C are the kinds of 三) and the rhyme; 入 marks its entering-tone (-p -t -k) half. Outcomes under 5% are left off the closed rows.</p>
    ${footer()}
  </div>`;
  const q = $("#sn-q");
  const draw = () => {
    $$("#sn-kind button").forEach((b) => { b.classList.toggle("on", b.dataset.k === kind); b.setAttribute("aria-pressed", b.dataset.k === kind); });
    q.placeholder = kind === "ini" ? "Filter: ŋ, b, 泥…" : "Filter: -ŋ, an, 陽…";
    $("#sn-out").innerHTML = C.soundsHTML(corr, lang, kind, q.value);
    history.replaceState(null, "", `#/sounds/${lang}/${kind}`);
  };
  $("#sn-lang").addEventListener("change", (ev) => { lang = ev.target.value; draw(); });
  $$("#sn-kind button").forEach((b) => b.addEventListener("click", () => { kind = b.dataset.k; q.value = ""; draw(); }));
  q.addEventListener("input", draw);
  draw();
}

async function tonesView() {
  document.title = "Tones: 平上去入 and 陰陽 · 漢字音庫";
  const get = (s) => D.entries(D.chars(s));
  const [four, pairs, eight, man, son, vi] = await Promise.all(
    ["東董凍督", "東同天田刀桃八白凍動", "詩史試時市事色錫食", "董動白十入葉六八國百客", "明馬入", "東同董動凍事督白"].map(get));
  const tbl = (rows) => `<div class="tg-wrap"><table class="tg">${rows}</table></div>`;
  view.innerHTML = `<div class="fade-in guide">
    <h1 class="page-title">Tones: 平上去入 and 陰陽</h1>
    <p class="page-sub">What the small labels next to each reading mean, like <span class="tc">陰平</span> or <span class="tc">陽入</span>, and why one character's tone is different in every variety.</p>

    <section class="card pad">
      <h2>1. Four tones, around 600 CE</h2>
      <p>Middle Chinese, the language of the 切韻 rhyme book, had four tones:
        <b>平</b> level, <b>上</b> rising, <b>去</b> departing, and <b>入</b> entering.
        An 入 syllable was short and ended in -p, -t or -k. Cantonese still shows all four in one row:</p>
      ${toneTable(four, ["Middle Chinese", "Cantonese", "Mandarin"], { play: { Cantonese: "zh-HK" } })}
      <p class="muted">In Baxter's spelling of Middle Chinese, -X marks 上, -H marks 去, and a final -p, -t or -k is 入.
        Mandarin lost the -k, so 督 dū no longer sounds like an 入 syllable.</p>
    </section>

    <section class="card pad">
      <h2>2. Voiceless and voiced</h2>
      <p>A consonant is <b>voiced</b> when your vocal cords buzz while you say it. Put your fingers on your throat
        and say "zzz", then "sss": only "zzz" buzzes. b, d, g, z are voiced; p, t, k, s are voiceless.</p>
      <p>Middle Chinese syllables began with three kinds of consonant:</p>
      ${tbl(`<thead><tr><th></th><th>Kind</th><th>Examples</th></tr></thead><tbody>
        <tr><th>清</th><td>voiceless: p t k s, and aspirated pʰ tʰ kʰ</td><td>東 t-, 天 tʰ-, 八 p-</td></tr>
        <tr><th>全濁</th><td>fully voiced: b d g z</td><td>同 d-, 白 b-, 動 d-</td></tr>
        <tr><th>次濁</th><td>sonorants, also voiced: m n ŋ l</td><td>明 m-, 馬 m-, 六 l-</td></tr></tbody>`)}
    </section>

    <section class="card pad">
      <h2>3. The split: 陰 and 陽</h2>
      <p>A voiced consonant pulls the pitch of the vowel after it down. That is simply how the throat works, in every language.
        So 同 (d-) was said a little lower than 東 (t-), though both were 平.</p>
      <p>Later most varieties lost b d g: they became p t k or pʰ tʰ kʰ. 東 and 同 would then have sounded the same,
        but the pitch difference stayed, and now it was the only thing keeping them apart. Each tone split in two:</p>
      <ul>
        <li><b>陰</b> "dark": the upper tone, for syllables that began voiceless</li>
        <li><b>陽</b> "light": the lower tone, for syllables that began voiced</li>
      </ul>
      <h3>Shanghai still has both halves</h3>
      <p>Wu kept b d g. So in Shanghainese a 陽 syllable still starts with a voiced consonant <i>and</i> has a low tone,
        the stage every other variety went through before its b d g were lost:</p>
      ${toneTable(pairs, ["Wu", "Mandarin", "Cantonese"], { ipa: ["Wu"], first: "" })}
      <p class="muted">Read down in pairs: 東 ton˥˧ against 同 don˨˧ differs in both the consonant and the pitch,
        while Mandarin dōng / tóng and Cantonese dung1 / tung4 keep only the pitch (and aspiration).
        At the start of a word Shanghai's b d g are only weakly voiced, with a breathy, murmured vowel;
        the IPA writes that d̥. Inside a word, after a vowel, they are fully voiced.
        Shanghai files 同 and 動 both under 陽去: see section 5, Merging.</p>
    </section>

    <section class="card pad">
      <h2>4. Eight classes</h2>
      <p>Four tones times two halves gives the eight classes the labels name:
        陰平 陽平 陰上 陽上 陰去 陽去 陰入 陽入. Cantonese kept them all, and split 陰入 once more by vowel length
        (short 陰入, long 中入), so one syllable, si, makes a famous drill:</p>
      ${toneTable(eight, ["Cantonese", "Middle Chinese", "Vietnamese"], { play: { Cantonese: "zh-HK" } })}
    </section>

    <section class="card pad">
      <h2>5. Merging</h2>
      <p>After the split, each variety merged some of the eight back together, each in its own way.
        That is why the same character carries different labels in different rows. A label with 陰 or 陽
        means the variety split that tone; a bare 平 上 去 入 means it did not.</p>
      ${tbl(`<thead><tr><th>Variety</th><th>Tones</th><th>Classes</th><th>What merged</th></tr></thead><tbody>${TONE_VARIETIES.map(([v, town, n, cls, what]) =>
        `<tr><th>${esc(v)}<br><span class="muted">${esc(town)}</span></th><td>${n}</td><td class="han">${esc(cls)}</td><td>${esc(what)}</td></tr>`).join("")}</tbody>`)}
      <h3>Mandarin merged the most</h3>
      ${toneTable(man, ["Mandarin", "Middle Chinese", "Cantonese"])}
      <ul>
        <li><b>上 with b- d- g- type initials moved to 去:</b> 董 dǒng stayed 上, but 動 became dòng.</li>
        <li><b>入 lost its stops and scattered:</b> fully voiced 入 mostly became 陽平 (白 bái, 十 shí);
          sonorant 入 became 去 (入 rù, 葉 yè, 六 liù); voiceless 入 went to all four tones with no clear rule
          (八 bā, 國 guó, 百 bǎi, 客 kè).</li>
      </ul>
      <p class="muted">So Mandarin is a poor guide to which characters were 入. Cantonese, Hokkien or Vietnamese show it at once.</p>
      <h3>Losing the stop is not losing the tone</h3>
      <p>Changsha (Xiang) and Jian'ou lost -p -t -k too, yet their 入 characters still share a tone of their own,
        so their labels still say 入. In Mandarin the 入 characters joined other tones, so the label names the tone they joined.</p>
    </section>

    <section class="card pad">
      <h2>6. Sonorants: voiced, but different</h2>
      <p>m n ŋ l are voiced but never lost their voicing, and varieties treat them in between.
        In 平 they go 陽 in Chinese (明 míng, like 同 tóng); in 上 Mandarin treats them like voiceless ones
        (馬 mǎ stays 上, unlike 動); in 入 Mandarin sends them to 去 (入 rù).
        Vietnamese mostly puts sonorant 平 in ngang, the 陰 tone: 明 minh.</p>
      ${toneTable(son, ["Mandarin", "Cantonese", "Vietnamese", "Middle Chinese"])}
    </section>

    <section class="card pad">
      <h2>7. Vietnamese did the same</h2>
      <p>Vietnamese had its own three-by-two system, which also came from a split by voicing,
        and Chinese tones lined up with it when the Hán-Việt readings were borrowed:</p>
      ${tbl(`<thead><tr><th>Class</th><th>Vietnamese tone</th><th>Class</th><th>Vietnamese tone</th></tr></thead><tbody>
        <tr><td class="han">陰平</td><td>ngang (đông 東)</td><td class="han">陽平</td><td>huyền (đồng 同)</td></tr>
        <tr><td class="han">陰上</td><td>hỏi (đổng 董)</td><td class="han">陽上</td><td>ngã (mã 馬)</td></tr>
        <tr><td class="han">陰去</td><td>sắc (đống 凍)</td><td class="han">陽去</td><td>nặng (sự 事)</td></tr>
        <tr><td class="han">陰入</td><td>sắc on -p -t -c (đốc 督)</td><td class="han">陽入</td><td>nặng on -p -t -c (bạch 白)</td></tr></tbody>`)}
      <p class="muted">Like Mandarin, Vietnamese moved fully voiced 上 to the 去 tone: 動 động (nặng), not ngã.</p>
      ${toneTable(vi, ["Vietnamese", "Middle Chinese"], { play: { Vietnamese: "vi-VN" } })}
    </section>

    <section class="card pad">
      <h2>Reading the labels</h2>
      <ul>
        <li>Each label is worked out from the reading itself: its tone mark (Pinyin, Pe̍h-ōe-jī, quốc ngữ …),
          its tone number (Jyutping, Peng'im …), or its pitch, looked up in MCPDict's tone table for the town.</li>
        <li>It names the reading's tone class in that variety. The character's original tone is on the Middle Chinese row.</li>
        <li>No label means the app couldn't be sure: Gan's tone 4 (it holds old 平 and 去 characters alike)
          and Haikou's 33 tone have none.</li>
      </ul>
    </section>
    ${footer()}
  </div>`;
}

// -------------------------------------------------------------- dictionary --
// Pleco-style dictionary for Chinese (every variety), Japanese, Korean and
// Vietnamese. Data: hanzihub/dictionary.py → hanzihub/dict_web.py → web/js/dict.js.
const DICT_FILTERS = [["all", "All"], ["zh", "中文"], ["ja", "日本語"], ["ko", "한국어"], ["vi", "Việt"]];
const ZH_READ = [["m", "Mandarin", "普通話", "zh-CN"], ["y", "Cantonese", "粵語", "zh-HK"],
  ["h", "Taiwanese Hokkien", "臺語", ""], ["hg", "Hokkien", "閩南語", ""], ["sg", "Singaporean Hokkien", "福建話", ""], ["t", "Teochew", "潮州話", ""],
  ["k", "Hakka (Sixian)", "客家話", ""], ["w", "Wu (Shanghai)", "吳語", ""]];
const TTS_LANG = { zh: "zh-CN", ja: "ja-JP", ko: "ko-KR", vi: "vi-VN" };
const savedWords = () => D.store.get("savedWords", []);
let dictTimer = 0, dictSeq = 0;

async function dictReady() {
  X.setDownloaded((l) => offDict()[l] === (D.meta().dictV || D.meta().v));
  // the dictionary was updated after this page loaded: reload once for the
  // new one (a second time in one visit means the update is still reaching
  // the server; say so rather than reload in a loop)
  X.setOnStale?.(() => {
    if (sessionStorage.getItem("dictStale")) { toast("The dictionary was just updated. Some results will show after a reload in a few minutes.", 5000); return; }
    sessionStorage.setItem("dictStale", "1");
    location.reload();
  });
  try { await X.init(D.meta().dictV || D.meta().v); } catch { /* offline: reported below */ }
  return X.available();
}

function resultHTML(ref, s, q) {
  if (!s) return "";
  const [h, r] = s, g = X.glossFor(q, s);
  const lang = ref.slice(0, 2);
  return `<a class="res dres" href="#/w/${ref}"><span class="g han">${esc(h)}</span><span class="p">${esc(r)}</span><span class="d">${esc(g)}</span><span class="c">${esc(X.LANG[lang].short)}</span></a>`;
}

async function dictResults(q, out) {
  const seq = ++dictSeq;
  if (!q.trim()) { out.innerHTML = dictHint(); return; }
  out.innerHTML = `<div class="loading"><span class="spinner"></span>Searching…</div>`;
  const filt = settings.dictLang || "all";
  const refs = await X.search(q, { limit: 60, langs: filt === "all" ? null : [filt] });
  const sums = await X.summaries(refs);
  if (seq !== dictSeq) return;                       // a newer keystroke won
  // offline, with some languages not downloaded: say so rather than imply
  // the word isn't in the dictionary
  const miss = X.status.offlineMiss || sums.some((x) => !x);
  const offNote = miss ? `<p class="muted dict-off">You're offline: only languages downloaded in Saved → Settings are searched.</p>` : "";
  if (!refs.length) { out.innerHTML = offNote || `<div class="empty"><span class="han">無</span>No entries for “${esc(q)}”.</div>`; return; }
  // one section per language, in the order the first hit of each appears
  const groups = new Map();
  refs.forEach((r, i) => { const l = r.slice(0, 2); if (!groups.has(l)) groups.set(l, []); groups.get(l).push(resultHTML(r, sums[i], q)); });
  out.innerHTML = offNote + [...groups].map(([l, items]) => groups.size > 1
    ? `<section class="section"><div class="section-head"><h2>${esc(X.LANG[l].name)}</h2><span class="han">${esc(X.LANG[l].native)}</span></div><div class="results">${items.join("")}</div></section>`
    : `<div class="results">${items.join("")}</div>`).join("");
}

function dictHint() {
  return `<div class="dict-hint">
    <p>Type a word in any of these and the results update as you type:</p>
    <div class="chips">${[["我們", "Chinese"], ["食べる", "kanji"], ["たべる", "kana"], ["학교", "hangul"], ["học", "chữ Quốc ngữ"],
      ["nihao", "pinyin"], ["sik6faan6", "Jyutping"], ["taberu", "romaji"], ["school", "English"]]
      .map(([w, l]) => `<a class="dict-eg" href="#/dict/${enc(w)}"><b>${esc(w)}</b><span>${esc(l)}</span></a>`).join("")}</div></div>`;
}

async function dictView(q = "") {
  document.title = "Dictionary · 漢字音庫";
  view.innerHTML = `<div class="fade-in">
    <h1 class="page-title">Dictionary <span class="han muted" style="font-size:20px">辭典</span></h1>
    <p class="page-sub">Chinese (Mandarin, Cantonese, Hokkien, Teochew, Hakka, Wu), Japanese, Korean and Vietnamese, with meanings and example sentences.</p>
    <div class="dict-box"><input id="dq" class="input" type="search" enterkeyhint="search" spellcheck="false" autocomplete="off"
      placeholder="漢字, かな, 한글, Quốc ngữ, pinyin or English" value="${esc(q)}" aria-label="Search the dictionary"></div>
    <div class="seg dict-filter" role="group" aria-label="Language">${DICT_FILTERS.map(([k, l]) =>
      `<button data-dl="${k}" class="${(settings.dictLang || "all") === k ? "on" : ""}">${esc(l)}</button>`).join("")}</div>
    <div id="dres"></div>
    ${footer()}
  </div>`;
  const out = $("#dres"), box = $("#dq");
  if (!(await dictReady())) {
    out.innerHTML = `<div class="empty"><span class="han">斷</span>The dictionary couldn't load. Check your connection and try again.</div>`;
    return;
  }
  const run = () => {
    const v = box.value;
    history.replaceState(null, "", v.trim() ? `#/dict/${enc(v.trim())}` : "#/dict");
    dictResults(v, out);
  };
  box.addEventListener("input", () => { clearTimeout(dictTimer); dictTimer = setTimeout(run, 160); });
  box.addEventListener("keydown", (ev) => { if (ev.key === "Enter") { clearTimeout(dictTimer); run(); box.blur(); } });
  $$("[data-dl]").forEach((b) => b.addEventListener("click", () => {
    settings.dictLang = b.dataset.dl; saveSettings();
    $$("[data-dl]").forEach((x) => x.classList.toggle("on", x === b));
    dictResults(box.value, out);
  }));
  dictResults(q, out);
  if (!q && matchMedia("(pointer: fine)").matches) box.focus();
}

// Hepburn for kana shown under Japanese headwords (the app's kanaRomaji)
const jaRoman = (k) => { try { return kanaRomaji(k); } catch { return ""; } };

function exampleHTML(x, lang) {
  const link = lang === "zh" && x.t.length <= 60 ? `href="#/p/${enc(x.t)}"` : "";
  return `<div class="dx"><${link ? "a" : "span"} class="dx-t han" ${link}>${esc(x.t)}</${link ? "a" : "span"}>${x.v ? `<span class="pill">${esc(x.v)}</span>` : ""}
    ${x.r ? `<div class="dx-r">${esc(x.r)}</div>` : ""}${x.e ? `<div class="dx-e">${esc(x.e)}</div>` : ""}</div>`;
}

const altHTML = (a) => (a || []).map(([f, l]) => `<span class="dalt"><span class="han">${esc(f)}</span><small>${esc(l)}</small></span>`).join("");

// a compound's parts as its etymology names them: cảng 港 "port" + hàng không
// 航空 "aviation". The fourth item is the part's own entry ("" = several could
// be meant: search; none = no entry, so no link).
function partsHTML(pt) {
  return `<div class="dparts">${pt.map(([w, g, a, ref]) => {
    const inner = `<span class="dpart-w"><b>${esc(w)}</b>${a?.length ? `<span class="han">${esc(a.join(" / "))}</span>` : ""}</span>${g ? `<small>${esc(g)}</small>` : ""}`;
    return ref === undefined ? `<span class="dpart">${inner}</span>`
      : `<a class="dpart" href="${ref ? `#/w/${ref}` : `#/dict/${enc(w)}`}">${inner}</a>`;
  }).join(`<span class="dplus" aria-hidden="true">+</span>`)}</div>`;
}

// a word no source spells: say where the characters shown come from
const PARTS_LABEL = "from its parts";
function partsNote(e, pt) {
  const a = e.a || [];
  if (a.some((x) => x[1] !== PARTS_LABEL)) return "";
  const say = a.length ? "No source spells the whole word. The characters above are its parts', put together."
    : pt.some((p) => p[2]?.length) ? "The whole word has no characters on record. These are its parts' own." : "";
  return say ? `<p class="dparts-note">${say}</p>` : "";
}

function blockHTML(b, lang, ownForms = false, ownParts = false) {
  const forms = (ownForms && b.a ? `<div class="dalts">${altHTML(b.a)}</div>` : "") +
    (ownParts && b.pt ? partsHTML(b.pt) : "");
  let prevPos = "", kanaSaid = 0;          // "usually kana": once per block
  const senses = (b.s || []).map((s) => `<li>
      ${s.p && s.p !== prevPos ? `<span class="dpos">${esc(prevPos = s.p)}</span>` : ""}${(s.l || []).filter((l) => l !== "usually kana" || !(kanaSaid++)).map((l) => `<span class="dlab">${esc(l)}</span>`).join("")}
      <span class="dg">${esc(s.g)}</span>${s.n ? `<span class="dn">${esc(s.n)}</span>` : ""}
      ${(s.x || []).map((x) => exampleHTML(x, lang)).join("")}</li>`).join("");
  return `<div class="dblock"><div class="dsrc"><b>${esc(b.src)}</b>${b.r ? ` · <span class="dsrc-r">${esc(b.r)}</span>` : ""}${b.p ? ` · <i>${esc(b.p)}</i>` : ""}</div>${forms}<ol class="dsenses">${senses}</ol></div>`;
}

/** #/zh/<word>: that word's Chinese dictionary entry (the character of the
 *  day links here, also from the Android widget), else a dictionary search. */
async function zhEntry(word) {
  view.innerHTML = `<div class="loading"><span class="spinner"></span>Loading…</div>`;
  const ref = (await dictReady()) ? await X.lookup(word, "zh") : null;
  location.replace(ref ? `#/w/${ref}` : `#/dict/${enc(word)}`);
}

async function wordView(ref) {
  view.innerHTML = `<div class="loading"><span class="spinner"></span>Loading…</div>`;
  if (!(await dictReady())) throw new Error("dictionary unavailable");
  X.status.offlineMiss = false;
  const e = await X.entry(ref);
  if (!e && X.status.offlineMiss) {
    view.innerHTML = `<div class="empty"><span class="han">斷</span>You're offline and this language isn't downloaded.<br><a class="btn" style="margin-top:14px" href="#/saved">Download it in Saved</a></div>`;
    return;
  }
  if (!e) { notFound(`w/${ref}`); return; }
  const lang = e.lang;
  document.title = `${e.h} · Dictionary · 漢字音庫`;
  const r = e.r || {};
  // other written forms: simplified, kana/kanji spellings, hanja, chữ Hán/Nôm
  // Korean / Vietnamese hanja belong to one etymology (사랑 "love" has none,
  // 사랑 "guest room" is 舍廊): in the header only when every block agrees
  const blocks = e.d || [];
  const perBlock = (lang === "ko" || lang === "vi") &&
    new Set(blocks.map((b) => JSON.stringify(b.a || []))).size > 1;
  const alts = perBlock ? "" : altHTML(e.a);
  // parts: once for the word when every meaning has the same, else per meaning
  const ptKeys = new Set(blocks.map((b) => JSON.stringify(b.pt || null)));
  const partsOnce = ptKeys.size === 1 && blocks[0]?.pt ? blocks[0].pt : null;
  const partsPerBlock = ptKeys.size > 1;
  let readings = "";
  if (lang === "zh") {
    // "nǐhǎo" and "nǐ hǎo" are one reading spaced two ways
    const uniq = (list) => [...new Map(list.map((x) => [x.replace(/[\s-]/g, ""), x])).values()];
    readings = ZH_READ.filter(([k]) => r[k]?.length).map(([k, name, native, tts]) =>
      `<div class="drow"><span class="dlang">${esc(name)}<small class="han">${esc(native)}</small></span><span class="dread">${esc(uniq(r[k]).join(" / "))}</span>${tts ? ttsBtn(e.h, tts, { small: true, label: `Play ${name}` }) : ""}</div>`).join("");
  } else if (lang === "ja") {
    const kana = r.kana || [];
    readings = kana.length ? `<div class="drow"><span class="dlang">Reading<small class="han">読み</small></span><span class="dread"><span class="han">${esc(kana.join(" / "))}</span> <span class="muted">${esc(kana.map(jaRoman).join(" / "))}</span></span>${ttsBtn(kana[0], "ja-JP", { small: true, label: "Play Japanese" })}</div>` : "";
  } else if (lang === "ko") {
    // pronunciation as KRDict gives it, in hangul: 학교 is said [학꾜]
    const pr = r.pr?.length ? ` <span class="muted">[${esc(r.pr.join(" / "))}]</span>` : "";
    readings = `<div class="drow"><span class="dlang">Korean<small class="han">한국어</small></span><span class="dread">${esc((r.rom || []).join(" / "))}${pr}</span>${ttsBtn(e.h, "ko-KR", { small: true, label: "Play Korean" })}</div>`;
  } else if (lang === "vi") {
    // a character's own entry (𤌄): read as Nôm (chả) and as Hán Việt (chử)
    const qn = [["nom", "Nôm"], ["hv", "Hán Việt"]].filter(([k]) => r[k]?.length);
    readings = qn.length
      ? qn.map(([k, name]) => `<div class="drow"><span class="dlang">${name}<small>Tiếng Việt</small></span><span class="dread">${esc(r[k].join(" / "))}</span>${ttsBtn(r[k][0], "vi-VN", { small: true, label: `Play ${r[k][0]}` })}</div>`).join("")
      : `<div class="drow"><span class="dlang">Vietnamese<small>Tiếng Việt</small></span><span class="dread"></span>${ttsBtn(e.h, "vi-VN", { small: true, label: "Play Vietnamese" })}</div>`;
  }
  // characters: the bridge to each character's pronunciation page
  const hanForms = [e.h, ...(e.a || []).map((a) => a[0])].join("");
  const chars = [...new Set(D.chars(hanForms).filter(D.isHan))].slice(0, 12);
  // keyed by language + headword: entry ids change from one build to the next
  const isMe = (w) => w.lang === lang && w.h === e.h;
  const saved = savedWords().some(isMe);
  const pleco = lang === "zh" ? `<a class="btn" href="plecoapi://x-callback-url/s?q=${enc(e.h)}">Pleco</a>` : "";
  view.innerHTML = `<article class="fade-in">
    <div class="dhead"><h1 class="dh han">${esc(e.h)}</h1><span class="pill">${esc(X.LANG[lang].name)}</span>${e.lv ? `<span class="pill" title="Learner level in the Korean Basic Dictionary">${["", "Beginner", "Intermediate", "Advanced"][e.lv]}</span>` : ""}</div>
    ${alts ? `<div class="dalts">${alts}</div>` : ""}
    <div class="hero-actions">
      <button class="btn ${saved ? "on" : ""}" id="dsave">${ICON.star}<span>${saved ? "Saved" : "Save"}</span></button>
      <button class="btn" id="dcopy">${ICON.copy}<span>Copy</span></button>${pleco}
    </div>
    ${readings ? `<div class="card dreads">${readings}</div>` : ""}
    ${partsOnce ? `<section class="section"><div class="section-head"><h2>Parts</h2><span class="muted" style="font-size:12.5px">Wiktionary etymology</span></div>
      ${partsHTML(partsOnce)}${partsNote(e, partsOnce)}</section>` : ""}
    <section class="section"><div class="section-head"><h2>Meanings</h2></div>
      <div class="card pad">${blocks.map((b) => blockHTML(b, lang, perBlock, partsPerBlock)).join("") || `<p class="muted">No definitions.</p>`}</div></section>
    ${e.id?.length ? `<section class="section"><div class="section-head"><h2>Idioms & proverbs</h2><span class="muted" style="font-size:12.5px">KRDict</span></div>
      <div class="card pad">${e.id.map((i) => `<div class="dx"><span class="dx-t han">${esc(i.w)}</span><div class="dx-e">${esc(i.g)}${i.n ? `<span class="dn">${esc(i.n)}</span>` : ""}</div></div>`).join("")}</div></section>` : ""}
    ${e.x?.length ? `<section class="section"><div class="section-head"><h2>Example sentences</h2><span class="muted" style="font-size:12.5px">Tatoeba</span></div>
      <div class="card pad">${e.x.map((x) => exampleHTML(x, lang)).join("")}</div></section>` : ""}
    ${chars.length ? `<section class="section"><div class="section-head"><h2>Characters</h2><span class="muted" style="font-size:12.5px">how each sounds, in every variety</span></div>
      <div class="chips">${chars.map((c) => `<a class="char-chip" href="#/c/${enc(c)}">${esc(c)}</a>`).join("")}</div></section>` : ""}
    <p class="dcredit">From ${esc([...new Set((e.d || []).map((b) => b.src))].join(", "))}${e.x?.length ? ", Tatoeba" : ""}. <a href="https://github.com/zzz9269/hanzi-sound-library/blob/main/DATA_SOURCES.md" target="_blank" rel="noopener">Licences</a></p>
    ${footer()}
  </article>`;
  $("#dcopy").onclick = () => copyText(e.h);
  $("#dsave").onclick = () => {
    const list = savedWords();
    const i = list.findIndex(isMe);
    if (i >= 0) list.splice(i, 1);
    else list.unshift({ lang, h: e.h, g: (e.d?.[0]?.s?.[0]?.g || "").slice(0, 60) });
    D.store.set("savedWords", list.slice(0, 500));
    const on = i < 0;
    $("#dsave").classList.toggle("on", on);
    $("#dsave span").textContent = on ? "Saved" : "Save";
    toast(on ? "Saved" : "Removed from Saved");
  };
}

// "Dictionary offline": one download per language. The service worker caches
// every file; offlineDict remembers which languages are complete, for which
// dictionary version (meta.dictV).
const offDict = () => D.store.get("offlineDict", {});
const offDictPartial = () => D.store.get("offlineDictPartial", {});   // started, not finished
let dictDownloading = null;

async function dictOfflineUI() {
  const box = $("#dict-off");
  if (!box) return;
  const sw = navigator.serviceWorker?.controller;
  if (!(await dictReady())) { box.innerHTML = `<p class="muted" style="margin:0 16px 12px">The dictionary needs a connection to set up.</p>`; return; }
  const dv = D.meta().dictV || D.meta().v, have = offDict();
  box.innerHTML = Object.entries(X.meta().langs).map(([l, info]) => {
    const state = have[l] === dv ? "done" : have[l] ? "old" : offDictPartial()[l] ? "part" : "";
    return `<div class="setting dict-off-row"><div class="txt"><b>${esc(X.LANG[l].name)} <span class="han">${esc(X.LANG[l].native)}</span></b>
      <span>${info.count.toLocaleString()} words · about ${Math.max(1, Math.round(info.bytes / 1e6))} MB</span></div>
      <span class="row-flex" style="gap:6px;flex:none">
        <button class="btn" data-dget="${l}" ${sw ? "" : "disabled"}>${dictDownloading === l ? "…" : state === "done" ? "Downloaded ✓" : state === "old" ? "Update" : state === "part" ? "Resume" : "Download"}</button>
        <button class="btn ghost" data-drm="${l}" ${state ? "" : "hidden"}>Remove</button></span></div>`;
  }).join("");
  if (!sw) box.querySelectorAll("[data-dget]").forEach((b) => { b.title = "Available in the installed app (or after one reload)"; });
  box.querySelectorAll("[data-dget]").forEach((b) => b.addEventListener("click", async () => {
    const l = b.dataset.dget;
    if (!navigator.serviceWorker?.controller || offDict()[l] === dv) return;
    if (dictDownloading) { toast("One language at a time: wait for the current download"); return; }
    b.disabled = true; b.textContent = "Starting…";
    const urls = await X.offlineUrls(l);
    if (!urls.length) { b.disabled = false; b.textContent = "Download"; toast("Couldn't list the files. Check your connection."); return; }
    dictDownload(l, urls);
  }));
  box.querySelectorAll("[data-drm]").forEach((b) => b.addEventListener("click", () => {
    const l = b.dataset.drm;
    navigator.serviceWorker?.controller?.postMessage({ type: "clear-offline", prefixes: [`data/d/${l}/`, `data/x/${l}/`, `data/x1/${l}/`] });
    const h = offDict(); delete h[l]; D.store.set("offlineDict", h);
    const part = offDictPartial(); delete part[l]; D.store.set("offlineDictPartial", part);
    toast(`${X.LANG[l].name} removed from this device`);
    dictOfflineUI();
  }));
}

// The page fetches every file and the service worker caches each one as it
// passes (cache-first for data/). Done from the page, not the worker: a
// worker's background task is stopped after a few minutes, which a 100 MB
// language on a phone connection can outlast. Leaving the page pauses it;
// the button then offers "Resume", and files already cached come back at once.
async function dictDownload(lang, urls) {
  dictDownloading = lang;
  const part = offDictPartial(); part[lang] = 1; D.store.set("offlineDictPartial", part);
  const id = `dict-${lang}`, total = urls.length, queue = urls.slice();
  let done = 0, failed = 0;
  const worker = async () => {
    while (queue.length) {
      const u = queue.shift();
      try { const r = await fetch(u); if (r.ok || r.status === 404) await r.arrayBuffer(); else failed++; }
      catch { failed++; }
      if (++done % 25 === 0 && done < total) dictProgress({ id, done, failed, total });
    }
  };
  try { await Promise.all(Array.from({ length: 12 }, worker)); }
  finally { dictDownloading = null; }
  dictProgress({ id, done, failed, total });
}

function dictProgress(m) {
  const l = m.id.slice(5);
  const b = $(`[data-dget="${l}"]`);
  if (m.done < m.total) { if (b) { b.disabled = true; b.textContent = `${Math.floor((m.done / m.total) * 100)}%`; } return; }
  if (m.failed) {
    // some files didn't arrive: not marked as downloaded, so search never
    // treats a missing file as an empty one
    toast(`${m.failed} files didn't download. Tap Download again to finish.`);
    if (b) { b.disabled = false; b.textContent = "Resume"; }
    return;
  }
  const h = offDict(); h[l] = D.meta().dictV || D.meta().v; D.store.set("offlineDict", h);
  const part = offDictPartial(); delete part[l]; D.store.set("offlineDictPartial", part);
  toast(`${X.LANG[l]?.name || l} dictionary saved for offline use`);
  dictOfflineUI();
}

// ------------------------------------------------------------------ router --
function setTab(tab) {
  $$("[data-tab]").forEach((a) => a.classList.toggle("active", a.dataset.tab === tab));
}
function notFound(raw) {
  document.title = "Not found · 漢字音庫";
  view.innerHTML = `<div class="empty"><span class="han">迷</span>There's no page at “${esc(raw)}”.<br><a class="btn" style="margin-top:14px" href="#/">Go to the home page</a></div>`;
}
async function route() {
  A.stop(); closeSheet(); hideToast();
  if (!location.hash.startsWith("#/read")) readerCtx = null;
  const raw = location.hash.replace(/^#/, "") || "/";
  const [, kind = "", ...rest] = raw.split("/");
  const arg = decodeURIComponent(rest.join("/"));
  const qbox = $("#q");
  try {
    if (kind === "c" && arg) { setTab("home"); qbox.value = arg; await charView(D.chars(arg)[0]); }
    else if (kind === "p" && arg) { setTab("home"); qbox.value = arg; await phraseView(arg); }
    else if (kind === "s" && arg && D.chars(arg).some(D.isHan)) { location.replace(queryHash(arg)); return; }
    else if (kind === "s" && arg) { setTab("home"); qbox.value = arg; await searchView(arg); }
    else if (kind === "read") { setTab("read"); qbox.value = ""; await readView(arg); }
    else if (kind === "translate") { setTab("translate"); qbox.value = ""; await translateView(arg); }
    else if (kind === "poems") { setTab("poems"); qbox.value = ""; await poemsView(arg); }
    else if (kind === "poem" && arg) { setTab("poems"); qbox.value = ""; await poemView(arg); }
    else if (kind === "tones") { setTab(""); qbox.value = ""; await tonesView(); }
    else if (kind === "sounds") { setTab(""); qbox.value = ""; await soundsView(rest[0], rest[1]); }
    else if (kind === "saved") { setTab("saved"); qbox.value = ""; await savedView(); }
    else if (kind === "dict") { setTab("dict"); qbox.value = ""; await dictView(arg); }
    else if (kind === "w" && arg) { setTab("dict"); qbox.value = ""; await wordView(arg); }
    else if (kind === "zh" && arg) { setTab("dict"); qbox.value = ""; await zhEntry(arg); }
    else if (!kind) { setTab("home"); qbox.value = ""; homeView(); }
    else { setTab(""); qbox.value = ""; notFound(raw); }
  } catch (err) {
    console.error(err);
    view.innerHTML = `<div class="empty"><span class="han">斷</span>Something went wrong loading this page. Check your connection and try again.</div>`;
  }
  $("#q-clear").hidden = !qbox.value;
  window.scrollTo({ top: 0 });
}

/** Where a typed query goes: one character → its page, more Chinese
 *  characters (simplified or traditional) → the phrase view, else search. */
function queryHash(q) {
  const han = D.chars(q).filter(D.isHan);
  if (han.length === 1 && D.chars(q).length <= 2) return `#/c/${enc(han[0])}`;
  if (han.length) return `#/p/${enc(q)}`;
  return `#/s/${enc(q)}`;
}
function submitQuery(q) {
  q = q.trim();
  if (!q) return;
  location.hash = queryHash(q);
  $("#q").blur();
}

async function main() {
  applySettings();
  $("#search").addEventListener("submit", (ev) => { ev.preventDefault(); submitQuery($("#q").value); });
  // "Look up" searches whatever is typed (and focuses the box when it's empty)
  $$('a[data-tab="home"]').forEach((a) => a.addEventListener("click", (ev) => {
    const q = $("#q").value.trim();
    ev.preventDefault();
    if (q) submitQuery(q);
    else { location.hash = "#/"; $("#q").focus(); }
  }));
  $("#q").addEventListener("input", () => { $("#q-clear").hidden = !$("#q").value; });
  // "/" jumps to the search box from anywhere (not while typing)
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "/" || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    if (ev.target.closest?.("input, textarea, select, [contenteditable]")) return;
    ev.preventDefault(); $("#q").focus(); $("#q").select();
  });
  $("#q-clear").addEventListener("click", () => { $("#q").value = ""; $("#q-clear").hidden = true; $("#q").focus(); });
  // "Skip to content" moves focus to the page; as a plain #view link the
  // router would read it as an address and open the home page instead
  $(".skip")?.addEventListener("click", (ev) => { ev.preventDefault(); view.focus(); });
  view.innerHTML = `<div class="loading"><span class="spinner"></span>Loading…</div>`;
  try { await D.init(); }
  catch {
    view.innerHTML = `<div class="empty"><span class="han">斷</span>Couldn't load the dictionary. Check your connection and reload.</div>`;
    return;
  }
  window.addEventListener("hashchange", route);
  route();
  if ("serviceWorker" in navigator && location.protocol === "https:") {
    // check for a new build on every open; when one takes over, reload once so
    // the page runs the new code instead of the copy it started with
    const hadController = !!navigator.serviceWorker.controller;
    let reloaded = false;
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      if (hadController && !reloaded) { reloaded = true; location.reload(); }
    });
    navigator.serviceWorker.register("sw.js", { updateViaCache: "none" })
      .then((reg) => reg.update()).catch(() => {});
    navigator.serviceWorker.addEventListener("message", (ev) => {
      const m = ev.data || {};
      if (m.type !== "prefetch-progress") return;
      const b = $("#off-btn");
      const finished = m.done >= m.total;
      if (finished) { D.store.set("offlineV", D.meta().v); toast("Every reading is saved for offline use"); }
      if (b) { b.textContent = finished ? "Downloaded ✓" : `${Math.round((m.done / m.total) * 100)}%`; b.disabled = !finished; }
    });
  }
}
main();
