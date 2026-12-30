// Data layer: lazy JSON shards built by `python -m hanzihub.build_web`.
const BASE = "data/";
const cache = new Map();

let VER = "";        // dataset hash from meta.json; keeps cached shards in step

let FILES = null;    // every shard / index file the build wrote (meta.offline)

function getJSON(path) {
  // a shard or index the build never wrote (〇 々 live in U+30xx, which has
  // no readings): answer empty instead of asking the server for a 404
  if (FILES && /^(c|s|n)\//.test(path) && !FILES.has(path)) return Promise.resolve({});
  if (!cache.has(path)) {
    const url = BASE + path + (VER && path !== "meta.json" ? `?v=${VER}` : "");
    const p = fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
      return r.json();
    });
    p.catch(() => cache.delete(path));     // a failed fetch can be retried
    cache.set(path, p);
  }
  return cache.get(path);
}

let META = null, COLS = null, COLIDX = null, S2T = null, T2S = null;

export async function init() {
  const meta = await getJSON("meta.json");
  VER = meta.v || meta.built || "";
  const s2t = await getJSON("s2t.json");
  META = meta;
  if (meta.offline?.length) FILES = new Set(meta.offline);
  COLS = meta.columns;
  COLIDX = Object.fromEntries(COLS.map((c, i) => [c.id, i]));
  S2T = s2t;
  T2S = {};
  for (const [s, t] of Object.entries(s2t)) if (!(t in T2S)) T2S[t] = s;
  return META;
}
export const meta = () => META;

/** Today's row of daily.json (shared with the Android widget):
 *  [char, Mandarin, Cantonese, meaning, [[word, pinyin, gloss]…]] or null. */
export async function daily() {
  const days = (await getJSON("daily.json").catch(() => null))?.days;
  if (!days?.length) return null;
  const day = Math.floor((Date.now() - new Date().getTimezoneOffset() * 6e4) / 864e5);
  return days[(day * 7919) % days.length];
}
export const cols = () => COLS;
export const colIdx = (id) => COLIDX[id];
export const toTrad = (ch) => S2T[ch] || ch;
export const toSimp = (ch) => T2S[ch] || ch;

export const isHan = (c) => /\p{Script=Han}/u.test(c);
export const chars = (s) => Array.from(s || "");

function shardKey(ch) { return (ch.codePointAt(0) >> META.shardShift).toString(16); }

export async function rawEntry(ch) {
  if (!ch || !isHan(ch)) return null;        // ✓, a, 1: not in the dictionary
  const shard = await getJSON(`c/${shardKey(ch)}.json`).catch(() => ({}));
  return shard[ch] || null;
}

// x / xy / xh / xg / xt / xj = word readings (Mandarin, Cantonese, Taiwanese Hokkien,
// Singaporean Hokkien, Teochew, Japanese);
// xv = Japanese verb and adjective stems (ja.js)
const MAPS = ["v", "i", "n", "w", "l", "x", "xy", "xh", "xg", "xt", "xj", "xv"];
/** Entry for a character with empty columns back-filled from its traditional
 *  form (the dataset is keyed by traditional characters). `from` = the
 *  traditional char used, when any back-fill happened. */
export async function entry(ch) {
  const own = await rawEntry(ch);
  const trad = S2T[ch];
  // sf: the character's other forms (関 for 關), [form, kind, gave readings?];
  // their readings are already in the entry (hanzihub/variants.py)
  if (!trad || trad === ch) return own ? { ...own, ch } : null;
  const t = await rawEntry(trad);
  if (!t) return own ? { ...own, ch } : null;
  if (!own) return { ...t, ch, from: trad };
  const out = { ...own, ch };
  if (t.cf && !own.cf) out.cf = t.cf;
  const sf = [...(own.sf || []), ...(t.sf || [])].filter(([f], i, all) => f !== ch && all.findIndex((x) => x[0] === f) === i);
  if (sf.length) out.sf = sf;
  // reading types describe the Japanese column they came with
  const ja = COLIDX["Japanese"];
  if (!own.jt && t.jt && !own.v?.[ja]) out.jt = t.jt;
  // jf: the character's other kanji spellings in Japanese (學 → 学)
  if (t.jf) out.jf = [...new Set((own.jf || "") + t.jf)].join("");
  let used = false;
  for (const m of MAPS) {
    if (!t[m]) continue;
    out[m] = { ...(own[m] || {}) };
    for (const [k, v] of Object.entries(t[m])) {
      if (!(k in out[m])) { out[m][k] = v; used = true; }
      else if ((m === "v" || m === "i") && Array.isArray(v)) {
        // same column on both forms: add the readings only the traditional has
        const have = new Set(out[m][k].map((r) => r.t));
        const more = v.filter((r) => !have.has(r.t));
        if (more.length) { out[m][k] = [...out[m][k], ...more]; used = true; }
      }
    }
  }
  if (!out.d && t.d) { out.d = t.d; used = true; }
  if (used) out.from = trad;
  return out;
}

/** The spelling a character's words are stored under: 関 → 關, 裏 → 裡. */
export const wordForm = (ch, e) => e?.cf || S2T[ch] || ch;

export function entries(list) {
  return Promise.all(list.map((c) => (isHan(c) ? entry(c) : Promise.resolve(null))));
}

export const provenance = async (ch) =>
  (await getJSON(`p/${shardKey(ch)}.json`).catch(() => ({})))[ch] || [];

/** A lookup in the Japanese names dictionary (hanzihub/ja_names.py) for names
 *  starting on any of these characters: 藻岩 → "もいわ". "?" before the readings:
 *  none is clearly the usual one; "!": better known than the ordinary word;
 *  "=": a surname, which a given name ("*一郎") can follow; "@徹子": a given
 *  name standing alone. */
export async function jaNames(list, ents) {
  const key = (c) => c.codePointAt(0) >> 5, got = new Map();
  list.forEach((c, i) => { if (isHan(c)) for (const x of [c, ...Array.from(ents[i]?.jf || "")]) got.set(key(x), {}); });
  await Promise.all([...got.keys()].map(async (k) => got.set(k, await getJSON(`n/${k.toString(16)}.json`).catch(() => ({})))));
  return (w) => {
    const d = got.get(key(/^[*@]/.test(w) ? w.slice(1) : w));
    return d && Object.hasOwn(d, w) ? d[w] : "";
  };
}

/** How the sounds of a Japanese compound affect each other (ja-parts.js). */
export const jaPartRules = () => META?.japarts;

/** What each Middle Chinese initial and rhyme became, with counts, and each
 *  scholar's reconstruction by rhyme position (hanzihub/correspond.py). */
export const corr = () => getJSON("corr.json");
export const recon = () => getJSON("recon.json");

/** First reading of a column for a character entry, or null. */
export function first(e, colId) {
  const k = COLIDX[colId];
  const r = e?.v?.[k]?.[0] || e?.i?.[k]?.[0];
  return r || null;
}

// --- search ---------------------------------------------------------------
export function fold(s) {
  return (s || "").replace(/ⁿ/g, "n").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
}

export async function searchReading(q) {
  const k = fold(q).replace(/\s+/g, "");
  if (!/^[a-z][a-z0-9'\-]*$/.test(k)) return [];
  const idx = await getJSON(`s/rd/${k[0]}.json`).catch(() => ({}));
  const hit = idx[k] || idx[k.replace(/[0-9]+$/, "")] || [];
  return hit.map(([ch, ci]) => ({ ch, col: COLS[ci] }));
}

export async function searchEnglish(q) {
  const words = fold(q).split(/[^a-z'\-]+/).filter((w) => w.length > 1);
  if (!words.length) return [];
  const lists = await Promise.all(words.map(async (w) => {
    const idx = await getJSON(`s/en/${w[0]}.json`).catch(() => ({}));
    return idx[w] || (w.endsWith("s") ? idx[w.slice(0, -1)] : null) || [];
  }));
  if (lists.length === 1) return lists[0];
  const [head, ...rest] = lists;
  const sets = rest.map((l) => new Set(l));
  const both = head.filter((c) => sets.every((s) => s.has(c)));
  return both.length ? both : [...new Set(lists.flat())].slice(0, 60);
}

/** Absolute, versioned URLs of every file needed to use the app offline. */
export const offlineUrls = () =>
  (META.offline || []).map((p) => new URL(`${BASE}${p}?v=${VER}`, location.href).href);

/** Words with their hanja (ko) or Hán tự and chữ Nôm (vi), for mixed.js. */
export const mixed = (lang) => getJSON(`tr/${lang}.json`);

export const poems = () => getJSON("poems.json");
export const passages = () => getJSON("passages.json");

// --- tiny persistent store (localStorage, never required) ------------------
export const store = {
  get(key, fallback) {
    try { const v = localStorage.getItem("hz." + key); return v == null ? fallback : JSON.parse(v); }
    catch { return fallback; }
  },
  set(key, val) { try { localStorage.setItem("hz." + key, JSON.stringify(val)); } catch { /* private mode */ } },
};
