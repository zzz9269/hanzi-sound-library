// Machine translation for the Translate page, by MyMemory
// (https://mymemory.translated.net): free, no key, at most 500 bytes a request
// and 5,000 characters a day for each internet connection.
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
];
export const localYue = (yue, zh) => LOCAL.reduce((t, [has, re, by]) => has.test(zh) ? t.replace(re, by) : t, yue);

/** Languages that go by way of Mandarin. Cantonese does, both ways: straight
 *  from English 7 of 26 everyday sentences were wrong ("He stood me up" made
 *  him help me to my feet), by way of Mandarin none (2026-12-27). */
const byMandarin = (from, to) => from !== "zh" && to !== "zh" && (from === "yue" || to === "yue"
  || (from === "nan" || to === "nan") && !RELAY.langs.includes(from === "nan" ? to : from));

/** ``text`` in another language, line by line. */
export async function translate(text, from, to, { simplified = false } = {}) {
  if (from === to) return text;
  if (byMandarin(from, to)) return translate(await translate(text, from, "zh"), "zh", to);
  const relay = from === "nan" || to === "nan";
  const src = from === "zh" && simplified ? "zh-CN" : relay ? from : lang(from).code, pair = `${src}|${lang(to).code}`;
  const tailo = [];
  const one = relay ? async (c) => { const j = await askRelay(c, src.toLowerCase(), to); tailo.push(j.tailo || ""); return j.text; } : (c) => ask(c, pair);
  const glue = to === "zh" || to === "yue" || to === "nan" || to === "ja" ? "" : " ";
  const lines = [];
  for (const line of text.split("\n")) {
    const got = [];
    for (const c of chunks(line)) got.push(/[\p{L}\p{N}]/u.test(c) ? await one(c) : c);
    lines.push(got.join(glue));
  }
  const out = lines.join("\n");
  if (to === "nan") said.set(out, tailo.join(" . "));
  return to === "yue" ? localYue(out, text) : out;
}
