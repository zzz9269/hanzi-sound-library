// Machine translation for the Translate page, by MyMemory
// (https://mymemory.translated.net): free, no key, at most 500 bytes a request
// and 5,000 characters a day for each internet connection.
import { inWords } from "./numbers.js";
import { isTaiwanese } from "./taigi.js";
const API = "https://api.mymemory.translated.net/get";
const MAX_BYTES = 480;
export const MAX_CHARS = 1000;

/** Taiwanese Hokkien comes from another translator, through a small relay
 *  (relay/README.md). Until the relay's address is here the page doesn't offer
 *  it. ``langs`` go to the relay as they are, the others by way of Mandarin. */
export const RELAY = { url: "https://relay.hanzi-sound.workers.dev/", by: "Lohankha", site: "https://translate.lohankha.tw/en/", langs: ["zh", "en", "ja", "ko"] };

export const LANGS = [
  { id: "en", name: "English", native: "English", code: "en" },
  { id: "zh", name: "Mandarin", native: "國語", code: "zh-TW", col: "Mandarin" },
  { id: "yue", name: "Cantonese", native: "廣東話", code: "yue", col: "Cantonese" },
  ...(RELAY.url ? [{ id: "nan", name: "Taiwanese Hokkien", native: "臺語", col: "Hokkien" }] : []),
  { id: "ja", name: "Japanese", native: "日本語", code: "ja", col: "Japanese On" },
  { id: "ko", name: "Korean", native: "한국어", code: "ko", tts: "ko-KR" },
  { id: "vi", name: "Vietnamese", native: "Tiếng Việt", code: "vi", tts: "vi-VN" },
];
export const lang = (id) => LANGS.find((l) => l.id === id);

const YUE = /[嘅唔喺咗哋冇嚟啲嗰咁嘢咩睇瞓攞啱嚿佢諗嗌氹]|[聽听琴尋寻]日|而家|邊度|边度|邊個|边个|點解|点解|幾多|溫書/;
const VI = /[ăđơưĩũạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/i;
/** The language of what was typed: kana, hangul, characters only Cantonese
 *  or Taiwanese uses, Vietnamese letters, any other hanzi, else English. */
export function detect(text) {
  const s = text.normalize("NFC");
  if (/[ぁ-ヺ]/.test(s)) return "ja";
  if (/[가-힣]/.test(s)) return "ko";
  if (lang("nan") && isTaiwanese(s)) return "nan";
  if (YUE.test(s)) return "yue";
  if (/\p{Script=Han}/u.test(s)) return "zh";
  return VI.test(s) ? "vi" : "en";
}

const bytes = (s) => new TextEncoder().encode(s).length;
/** Pieces small enough for one request: whole sentences where they fit, else
 *  cut at commas and spaces, else anywhere. */
export function chunks(text, max = MAX_BYTES) {
  const out = [];
  const add = (parts, deeper) => {
    let cur = "";
    for (const p of parts) {
      if (bytes(cur + p) <= max) { cur += p; continue; }
      if (cur.trim()) out.push(cur.trim());
      cur = "";
      if (bytes(p) <= max) cur = p;
      else deeper(p);
    }
    if (cur.trim()) out.push(cur.trim());
  };
  add(text.match(/[^。！？.!?]+[。！？.!?]*["”」』]?\s*|[。！？.!?]+/g) || [], (s) =>
    add(s.match(/[^，、,;；\s]+[，、,;；\s]*|[，、,;；\s]+/g) || [], (w) => add(Array.from(w), () => {})));
  return out;
}

const decode = (s) => s.replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n)).replace(/&quot;/g, '"')
  .replace(/&apos;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&");

/** The machine translation in a reply. Never one of the sentences people have
 *  stored: even for exactly these words they can be wrong ("How much does it
 *  cost?" in Vietnamese was about the cost of a bet) or a joke. */
export function pick(reply) {
  const m = (reply.matches || []).find((x) => x["created-by"] === "MT!");
  return m ? decode(m.translation).trim() : "";
}
export class Limit extends Error {}

// Leaves the public stored sentences out: with one of those at hand MyMemory
// doesn't translate at all.
const FRESH = { onlyprivate: 1, mt: 1 };
const cache = new Map();
/** One piece from MyMemory. Asked for once, also when two languages on the page
 *  want it at the same moment (Cantonese goes by way of the Mandarin). */
function ask(q, pair) {
  const key = `${pair}|${q}`;
  if (!cache.has(key)) cache.set(key, fetchOne(q, pair).catch((err) => { cache.delete(key); throw err; }));
  return cache.get(key);
}
async function fetchOne(q, pair) {
  const r = await fetch(`${API}?${new URLSearchParams({ q, langpair: pair, ...FRESH })}`, { referrerPolicy: "no-referrer", credentials: "omit" });
  const j = await r.json().catch(() => ({}));
  if (r.status === 429 || +j.responseStatus === 429 || j.quotaFinished) throw new Limit();
  const t = r.ok && +j.responseStatus === 200 ? pick(j) : "";
  if (!t) throw new Error(`no translation (${j.responseStatus || r.status})`);
  return t;
}

const KANA = /[\p{Script=Hiragana}\p{Script=Katakana}]/u, HANGUL = /\p{Script=Hangul}/u, HAN = /\p{Script=Han}/u;
/** Whether an answer to ``q`` can be in the language asked for; null when it
 *  could be Japanese or Chinese (學校). */
export function inLanguage(t, to, q = "") {
  if (t === q || !/\p{L}/u.test(t)) return true;              // a name or a number
  const stray = (re) => re.test(t) && !re.test(q);            // and not quoted from the question
  if (to === "ko") return HANGUL.test(t);
  if (to === "ja") return stray(HANGUL) ? false : KANA.test(t) || (HAN.test(t) ? null : false);
  if (to === "en") return (t.match(/\p{Script=Latin}/gu) || []).length * 2 > t.match(/\p{L}/gu).length;
  return HAN.test(t) && !stray(KANA) && !stray(HANGUL);
}

const relayed = new Map();
let turn = Promise.resolve();
/** One piece into or out of Taiwanese: {text, tailo}.
 *
 *  Lohankha answers in the wrong language when it works on two requests at
 *  once (seen 2026-12-27: Korean for English and Japanese). So this page asks
 *  one thing at a time, and as other people ask too, an answer in another
 *  language is asked for again, and never shown. */
function askRelay(q, from, to) {
  const key = `${from}|${to}|${q}`;
  const once = async () => {
    const r = await fetch(RELAY.url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ q, from, to }), referrerPolicy: "no-referrer", credentials: "omit", signal: AbortSignal.timeout?.(20000) });
    if (r.status === 429) throw new Limit("relay");
    const j = await r.json().catch(() => ({}));
    if (!r.ok || !j.text) throw new Error(`no translation (${r.status})`);
    return j;
  };
  const sure = async () => {
    for (let n = 0, before = ""; n < 4; n++) {
      if (n) await new Promise((ok) => setTimeout(ok, 300 * n));
      const j = await once(), fits = inLanguage(j.text, to, q);
      if (fits || (fits === null && j.text === before)) return j;
      before = j.text;
    }
    throw new Error("answers in another language");
  };
  if (!relayed.has(key)) {
    const mine = turn.then(sure);
    turn = mine.catch(() => {});
    relayed.set(key, mine.catch((err) => { relayed.delete(key); throw err; }));
  }
  return relayed.get(key);
}
const said = new Map();
/** How a Taiwanese translation is said, in Tâi-lô. */
export const tailoOf = (text) => said.get(text) || "";

// Mandarin turns of phrase that come through into Cantonese unchanged: what the
// Mandarin has, what the Cantonese then says, and what is said in Hong Kong.
const LOCAL = [
  [/[開开]玩笑/, /開玩笑/g, "講笑"],
  [/[鴿鸽]子/, /放((?:我|你|佢|人)哋?)鴿子/g, "放$1飛機"],
  [/受不了/, /受唔(?:到|了)/g, "頂唔順"],
  [/[擠挤]/, /好擠/g, "好迫"],
  [/[忘留落遺遗][在了]/, /唔見咗(?=[^，。！？]{1,8}喺)/g, "漏咗"],        // left behind, not lost
];
export const localYue = (yue, zh) => LOCAL.reduce((t, [has, re, by]) => has.test(zh) ? t.replace(re, by) : t, yue);

// Languages whose machine translation a language model puts right.
export const POLISHED = ["yue", "zh", "ja", "ko", "vi"];
const OWN = { ja: KANA, ko: HANGUL, vi: /\p{Script=Latin}/u };
const HANZI = /\p{Script=Latin}+|[\p{Script=Hiragana}\p{Script=Katakana}]+|\p{Script=Hangul}+|\d+/gu;
const FOREIGN = { ja: /\p{Script=Latin}+|\p{Script=Hangul}+|\d+/gu, ko: /\p{Script=Latin}+|[\p{Script=Hiragana}\p{Script=Katakana}]+|\p{Script=Han}+|\d+/gu,
  vi: /[\p{Script=Hiragana}\p{Script=Katakana}]+|\p{Script=Hangul}+|\p{Script=Han}+|\d+/gu };
// 7 giờ for "seven o'clock": figures the text has in words
const SPELT = Object.fromEntries("one một 一|two hai 二 兩 两|three ba 三|four bốn 四|five năm 五|six sáu 六|seven bảy 七|eight tám 八|nine chín 九|ten mười 十|eleven mười-một 十一|twelve mười-hai 十二"
  .split("|").map((row, i) => [i + 1, row.split(" ").map((w) => w.replace("-", " "))]));
const spelt = (n, given) => (SPELT[n] || []).some((w) => HAN.test(w) ? given.includes(w) : new RegExp(`(?<!\\p{L})${w}(?!\\p{L})`, "u").test(given));
/** Whether a corrected ``draft`` can stand in for it: one line of the language
 *  about as long, with no other script and no number that wasn't ``given``. */
export function soundFix(t, draft, given, to = "yue") {
  const n = Array.from(t).length, m = Array.from(draft).length;
  const slack = to === "vi" ? 10 : 4;                          // set phrases: Bảo trọng! Giữ gìn sức khỏe nhé!
  const strays = (t.match(FOREIGN[to] || HANZI) || []).filter((w) => w !== "AA"), own = to === "ja" && !KANA.test(draft) ? HAN : OWN[to] || HAN;
  return own.test(t) && !["\n", ":", "：", "/"].some((c) => t.includes(c) && !given.includes(c)) && n <= m * 1.6 + slack && n >= m * 0.4 - slack / 2
    && strays.every((w) => given.toLowerCase().includes(w.toLowerCase()) || spelt(w, given.toLowerCase()));
}
/** Whether the model has a hand in any of these. What Lohankha translates is
 *  shown as it came. */
export const polished = (from, tos) => !!RELAY.url && (from === "yue" || tos.some((to) => POLISHED.includes(to) && !(from === "nan" && RELAY.langs.includes(to))));
const fixed = new Map();
/** A machine translation put right by a language model behind the relay. When it has no usable answer the ``draft`` stands: the
 *  model is a bonus with a daily limit. */
function polish(q, from, to, draft) {
  const key = `${from}|${to}|${q}|${draft}`;
  if (!RELAY.url) return draft;
  const once = async () => {
    const r = await fetch(RELAY.url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ q, from, to, drafts: [draft] }), referrerPolicy: "no-referrer", credentials: "omit", signal: AbortSignal.timeout?.(POLISH_MS) });
    return r.ok ? ((await r.json()).text || "").trim() : "";
  };
  if (!fixed.has(key)) fixed.set(key, (async () => {
    let again;
    try {
      const t = await Promise.race([once(), new Promise((ok, no) => { again = setTimeout(() => once().then(ok, no), SLOW_MS); })]);
      if (soundFix(t, draft, `${q} ${draft}`, to)) return t;
    } catch { /* offline, too slow or used up */ } finally { clearTimeout(again); }
    fixed.delete(key);
    return draft;
  })());
  return fixed.get(key);
}
// It takes half a second. One in a hundred hangs, and asking again then is quicker.
const SLOW_MS = 2500, POLISH_MS = 8000;

/** ``text`` line by line, in pieces the translator takes. */
async function pieces(text, to, one) {
  const glue = to === "zh" || to === "yue" || to === "nan" || to === "ja" ? "" : " ", lines = [];
  for (const line of text.split("\n")) {
    const got = [];
    for (const c of chunks(line)) got.push(/[\p{L}\p{N}]/u.test(c) ? await one(c) : c);
    lines.push(got.join(glue));
  }
  return lines.join("\n");
}

/** ``text`` in another language.
 *
 *  Cantonese goes by way of Mandarin, both ways: straight from English 7 of 26
 *  everyday sentences were wrong ("He stood me up" made him help me to my
 *  feet), by way of Mandarin none (2026-12-27). Showing the language model
 *  the straight one as well fixed nothing.
 *
 *  All of it comes correct but stiff, like a textbook, so the language model
 *  says it the way people talk (2026-12-28). ``raw`` leaves that out, for Mandarin on the way to another
 *  language. */
export const translate = async (text, from, to, opt) => inWords(text, await translateText(text, from, to, opt), to);
async function translateText(text, from, to, { simplified = false, raw = false } = {}) {
  if (from === to) return text;
  const opt = { simplified }, relay = from === "nan" || to === "nan";
  if (from === "yue" && to !== "zh" || to === "yue" && from === "nan" || relay && !RELAY.langs.includes(from === "nan" ? to : from))
    return translate(await translate(text, from, "zh", { ...opt, raw: from !== "yue" }), "zh", to);
  if (to === "yue") return pieces(text, to, async (c) => {
    const zh = from === "zh" ? c : await translate(c, from, "zh", { raw: true });
    const yue = localYue(await pieces(zh, to, (z) => ask(z, `${from === "zh" && simplified ? "zh-CN" : "zh-TW"}|yue`)), zh);
    return localYue(await polish(c, from, to, yue), zh);
  });
  const src = from === "zh" && simplified ? "zh-CN" : relay ? from : lang(from).code;
  if (!relay) return pieces(text, to, async (c) => {
    const t = await ask(c, `${src}|${lang(to).code}`);
    return !raw && POLISHED.includes(to) ? polish(c, from, to, t) : t;
  });
  const tailo = [];
  const out = await pieces(text, to, async (c) => { const j = await askRelay(c, src.toLowerCase(), to); tailo.push(j.tailo || ""); return j.text; });
  if (to === "nan") said.set(out, tailo.join(" . "));
  return out;
}
