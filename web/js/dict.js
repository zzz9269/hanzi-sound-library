// Dictionary data: entries, summaries and the search index written by
// hanzihub/dict_web.py. fold() and bucket() must match that file exactly.
const BASE = "data/";
const cache = new Map();
let VER = "", META = null;
/** Set when a file couldn't be fetched because there's no connection (and
 *  the language isn't downloaded); the UI says results may be missing. */
export const status = { offlineMiss: false };
let isDownloaded = () => false;
/** fn(lang) → true when that language is saved for offline use. */
export const setDownloaded = (fn) => { isDownloaded = fn; };

function get(path) {
  if (!cache.has(path)) {
    const p = fetch(BASE + path + (VER ? `?v=${VER}` : "")).then((r) => {
      if (r.status === 404) return null;          // no key in this bucket
      if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
      return r.json();
    }, (err) => {
      // no connection: a downloaded language has every file that exists, so
      // a miss there is an empty bucket; other languages just can't be read
      const lang = (path.match(/^(?:d|x|x1)\/(\w\w)\//) || [])[1];
      if (!lang || !isDownloaded(lang)) status.offlineMiss = true;
      cache.delete(path);
      if (path === "dict.json") throw err;
      return null;
    });
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return cache.get(path);
}

/** ver: meta.json's dictV (the dictionary's own content hash). */
export async function init(ver) {
  VER = ver || "";
  if (!META) META = await get("dict.json");
  return META;
}
export const available = () => !!META && Object.keys(META.langs || {}).length > 0;
export const meta = () => META;

export const LANG = {
  zh: { name: "Chinese", native: "中文", short: "中" },
  ja: { name: "Japanese", native: "日本語", short: "日" },
  ko: { name: "Korean", native: "한국어", short: "한" },
  vi: { name: "Vietnamese", native: "Tiếng Việt", short: "Việt" },
};

const LATIN = /[a-zà-ỹđ]/;
export function fold(s) {
  s = s.toLowerCase().normalize("NFC");
  if (LATIN.test(s)) {
    s = s.replace(/đ/g, "d").replace(/[üǚ]/g, "u");
    s = s.normalize("NFD").replace(/\p{M}/gu, "");
    s = s.replace(/[^a-z぀-ヿ㐀-鿿가-힯\u{20000}-\u{3ffff}]/gu, "");
  } else {
    s = s.replace(/[\s·・\-'’,.!?。，、！？()（）]/g, "");
  }
  return s;
}

export function bucket(key, n = META?.buckets || 2048) {
  const head = Array.from(key).slice(0, 2).join("");
  let h = 0x811c9dc5;
  for (let i = 0; i < head.length; i++) {
    h ^= head.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return (h % n).toString(16).padStart(3, "0");
}

const parseRef = (ref) => ({ lang: ref.slice(0, 2), id: +ref.slice(2) });

/** Other spellings of a query in Chinese characters, from dict.json's
 *  tables: as Japanese kanji for Japanese (學校 → 学校, 气 → 気), as
 *  traditional characters for Chinese (駅 → 驛). Converted forms first. */
export function variants(k, table) {
  if (!table || !/[㐀-鿿]/.test(k)) return [];
  let out = [""];
  for (const ch of Array.from(k)) {
    const opts = [...Array.from(table[ch] || ""), ch];
    const next = [];
    for (const pre of out) for (const o of opts) if (next.length < 16) next.push(pre + o);
    out = next;
  }
  return out.filter((v) => v !== k).slice(0, 8);
}

/** Refs for a query, best first: exact key matches ranked by score (headword,
 *  then other spellings and readings, then English) and commonness, then keys
 *  that start with the query. ``langs`` limits the languages searched.
 *  Japanese is also searched with the query's kanji spellings, Chinese with
 *  the traditional spellings of Japanese kanji (see variants). */
export async function search(q, { limit = 60, langs = null } = {}) {
  const k = fold(q);
  if (!k) return [];
  status.offlineMiss = false;
  const L = (langs || Object.keys(META.langs)).filter((l) => META.langs[l]);
  const one = Array.from(k).length === 1;
  const jobs = [];                                   // [lang, key]
  for (const l of L) {
    jobs.push([l, k, 0]);
    const alt = l === "ja" ? META.kj : l === "zh" ? META.hz : null;
    for (const v of variants(k, alt)) jobs.push([l, v, 1]);
  }
  const files = await Promise.all(jobs.map(([l, key]) =>
    get(`${one ? "x1" : "x"}/${l}/${one ? bucket(key, META.buckets1 || 256) : bucket(key)}.json`)));
  const exact = [], prefix = [];
  // a converted spelling's hits rank after the hits for what was typed
  jobs.forEach(([lang, key, alt = 0], n) => {
    const f = files[n] || {};
    if (one) {
      const hit = f[key] || {};
      for (const c of hit.e || []) exact.push([alt * 5 + c % 5, Math.floor(c / 5), lang]);
      for (const id of hit.p || []) prefix.push([0, id, lang]);
      return;
    }
    for (const c of f[key] || []) exact.push([alt * 5 + c % 5, Math.floor(c / 5), lang]);
    const keys = Object.keys(f).filter((x) => x !== key && x.startsWith(key));
    keys.sort((x, y) => x.length - y.length);
    for (const x of keys) for (const c of f[x]) if (c % 5 < 2) prefix.push([x.length, Math.floor(c / 5), lang]);
  });
  exact.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  prefix.sort((x, y) => x[1] - y[1]);                 // commonest first
  const refs = [...exact, ...prefix].map(([, id, lang]) => lang + id);
  return [...new Set(refs)].slice(0, limit);
}

/** Every file of one language, for "Use offline" (absolute, versioned URLs). */
export async function offlineUrls(lang) {
  const files = await get("dict-files.json");
  const f = files?.[lang];
  if (!f) return [];
  const paths = ["dict.json", "dict-files.json"];
  for (let i = 0; i < f.d; i++) paths.push(`d/${lang}/${i}.json`);
  for (let i = 0; i < f.s; i++) paths.push(`d/${lang}/s${i}.json`);
  for (let i = 0; i < f.x.length; i += 3) paths.push(`x/${lang}/${f.x.slice(i, i + 3)}.json`);
  for (let i = 0; i < f.x1.length; i += 3) paths.push(`x1/${lang}/${f.x1.slice(i, i + 3)}.json`);
  return paths.map((p) => new URL(`${BASE}${p}?v=${VER}`, location.href).href);
}

/** [headword, reading, gloss] for each ref, loading the summary shards. */
export async function summaries(refs) {
  const S = META.sumShard;
  return Promise.all(refs.map(async (ref) => {
    const { lang, id } = parseRef(ref);
    const shard = await get(`d/${lang}/s${Math.floor(id / S)}.json`);
    return shard?.[id % S] || null;
  }));
}

export async function entry(ref) {
  const { lang, id } = parseRef(ref);
  const S = META.entryShard;
  const shard = await get(`d/${lang}/${Math.floor(id / S)}.json`);
  const e = shard?.[id % S];
  return e ? { ...e, lang, ref } : null;
}

/** The entry for an exact headword in one language, if any (used to link a
 *  character page to its dictionary entry). */
export async function lookup(word, lang) {
  const refs = await search(word, { limit: 20 });
  for (const r of refs) {
    if (!r.startsWith(lang)) continue;
    const [s] = await summaries([r]);
    if (s && s[0] === word) return r;
  }
  return null;
}
