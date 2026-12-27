// Machine translation for the Translate page, by MyMemory
// (https://mymemory.translated.net): free, no key, at most 500 bytes a request
// and 5,000 characters a day for each internet connection.
const API = "https://api.mymemory.translated.net/get";
const MAX_BYTES = 480;
export const MAX_CHARS = 1000;

export const LANGS = [
  { id: "en", name: "English", native: "English", code: "en" },
  { id: "zh", name: "Mandarin", native: "國語", code: "zh-TW", col: "Mandarin" },
  { id: "yue", name: "Cantonese", native: "廣東話", code: "yue", col: "Cantonese" },
  { id: "ja", name: "Japanese", native: "日本語", code: "ja", col: "Japanese On" },
  { id: "ko", name: "Korean", native: "한국어", code: "ko", tts: "ko-KR" },
  { id: "vi", name: "Vietnamese", native: "Tiếng Việt", code: "vi", tts: "vi-VN" },
];
export const lang = (id) => LANGS.find((l) => l.id === id);

const YUE = /[嘅唔喺咗哋冇嚟啲嗰咁嘢咩睇瞓攞啱嚿佢諗嗌氹]|[聽听琴尋寻]日|而家|邊度|边度|邊個|边个|點解|点解|幾多|溫書/;
const VI = /[ăđơưĩũạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/i;
/** The language of what was typed: kana, hangul, characters only Cantonese
 *  uses, Vietnamese letters, any other hanzi, else English. */
export function detect(text) {
  const s = text.normalize("NFC");
  if (/[ぁ-ヺ]/.test(s)) return "ja";
  if (/[가-힣]/.test(s)) return "ko";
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

/** The translation in a reply. MyMemory's own pick can be a stored sentence
 *  that is only like the one asked for, so: its machine translation, or a
 *  stored one for exactly these words. */
export function pick(reply) {
  const ms = reply.matches || [];
  const m = ms.find((x) => x["created-by"] === "MT!") || ms.find((x) => +x.match >= 1);
  return m ? decode(m.translation).trim() : "";
}
export class Limit extends Error {}

const cache = new Map();
async function ask(q, pair) {
  const key = `${pair}|${q}`;
  if (cache.has(key)) return cache.get(key);
  const r = await fetch(`${API}?${new URLSearchParams({ q, langpair: pair })}`, { referrerPolicy: "no-referrer", credentials: "omit" });
  const j = await r.json().catch(() => ({}));
  if (r.status === 429 || +j.responseStatus === 429 || j.quotaFinished) throw new Limit();
  const t = r.ok && +j.responseStatus === 200 ? pick(j) : "";
  if (!t) throw new Error(`no translation (${j.responseStatus || r.status})`);
  cache.set(key, t);
  return t;
}

/** ``text`` in another language, line by line. */
export async function translate(text, from, to, { simplified = false } = {}) {
  if (from === to) return text;
  const pair = `${from === "zh" && simplified ? "zh-CN" : lang(from).code}|${lang(to).code}`;
  const glue = to === "zh" || to === "yue" || to === "ja" ? "" : " ";
  const lines = [];
  for (const line of text.split("\n")) {
    const got = [];
    for (const c of chunks(line)) got.push(/[\p{L}\p{N}]/u.test(c) ? await ask(c, pair) : c);
    lines.push(got.join(glue));
  }
  return lines.join("\n");
}
