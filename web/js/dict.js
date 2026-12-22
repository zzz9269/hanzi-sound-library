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

const langOf = (path) => (path.match(/^(?:d|x|x1)\/(\w\w)\//) || [])[1];
// the build stamp dict_web.py puts in every file: an array's last item, an
// index's "" key
const stampOf = (data) => (Array.isArray(data) ? data[data.length - 1] : data?.[""]);
let onStale = () => {};
/** fn() runs when this page's dictionary is older than the files it reads. */
export const setOnStale = (fn) => { onStale = fn; };

async function fetchJSON(path, init) {
  let r;
  try { r = await fetch(BASE + path + (VER ? `?v=${VER}` : ""), init); }
  catch (err) { err.network = true; throw err; }
  if (r.status === 404) return null;                // no key in this bucket
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

// A file from another build of the dictionary would point search hits at
// the wrong words (ids are positions). That happens when a page left open
// across an update fetches a file it hadn't cached: the server sends the new
// one, filed under the old version. Fetch it again past every cache; if it
// still doesn't match, this page's dictionary is the old one: onStale.
async function load(path) {
  const want = META?.langs?.[langOf(path)]?.t;
  let data = await fetchJSON(path);
  if (!data || !want || stampOf(data) === want) return data;
  data = await fetchJSON(path, { cache: "reload" });
  if (data && stampOf(data) === want) return data;
  onStale();
  throw Object.assign(new Error(`${path}: from another dictionary build`), { stale: true });
}

function get(path) {
  if (!cache.has(path)) {
    const p = load(path).catch((err) => {
      cache.delete(path);
      if (err.stale) return null;
      if (!err.network) throw err;
      // no connection: a downloaded language has every file that exists, so
      // a miss there is an empty bucket; other languages just can't be read
      const lang = langOf(path);
      if (!lang || !isDownloaded(lang)) status.offlineMiss = true;
      if (path === "dict.json") throw err;
      return null;
    });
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

// English word forms: convergent, converge, convergence and converging all
// stem to "converg", so a search for one finds glosses using another. Only
// these endings, and only stems of 5+ letters: "general" and "generation"
// stay apart (no -al), and so do "present" and "press" ("pres" is too short).
// No -er (office, officer), and a bare word never matches itself plus -e
// (scrap, scrape): see related().
const SUFFIXES = ["ations", "ation", "ences", "encies", "ence", "ency", "ances", "ance", "ancy",
  "ities", "ity", "iness", "ness", "ions", "ion", "ents", "ent", "ants", "ant", "ives", "ive",
  "ingly", "ings", "ing", "edly", "ied", "ies", "ed", "es", "ly", "s", "e", "y"];
export function stem(w) {
  if (!/^[a-z]+$/.test(w)) return "";
  for (const s of SUFFIXES) if (w.endsWith(s) && w.length - s.length >= 5) return w.slice(0, -s.length);
  return w.length >= 5 ? w : "";
}
const words = (g) => (g.toLowerCase().match(/[a-z][a-z'\-]+/g) || []).map((w) => w.replace(/['\-]/g, ""));

/** The meaning to list for a summary found by an English query: the first
 *  one with the word itself, else the first with another form of it, else the
 *  first meaning. 수렴 searched as "convergent" lists "convergence", not
 *  "collection". Summaries carry the other meanings as their 4th item. */
export function glossFor(q, s) {
  const k = fold(q), all = [s[2] || "", ...(s[3] || [])];
  const ws = englishWords(q);
  if (ws.length) {
    const has = (g, w) => { const st = stem(w); return words(g).some((x) => x === w || (st && related(w, x, st))); };
    return all.find((g) => ws.every((w) => has(g, w))) || all[0];
  }
  if (!/^[a-z]+$/.test(k)) return all[0];
  const st = stem(k);
  return all.find((g) => words(g).includes(k))
    || (st && all.find((g) => words(g).some((w) => related(k, w, st))))
    || all[0];
}

/** Whether key x is another form of query word k whose stem is st. */
export function related(k, x, st) {
  if (x === k || !x.startsWith(st) || stem(x) !== st) return false;
  return !((x === st && k === st + "e") || (k === st && x === st + "e"));
}

/** Other spellings of a query in Chinese characters, from dict.json's
 *  tables: as Japanese kanji (學校 → 学校, 气 → 気), as Chinese characters
 *  (駅 → 驛), as Korean hanja (审查 / 審查 → 審査: 查 and 査 look alike but are
 *  two characters to a computer), as Vietnamese Hán / Nôm. Converted forms
 *  first. */
export function variants(k, table) {
  if (!table || !/[㐀-鿿]/.test(k)) return [];
  let out = [""];
  for (const ch of Array.from(k)) {
    const opts = [...Array.from(table[ch] || ""), ch];
    const next = [];
    for (const pre of out) for (const o of opts) if (next.length < 32) next.push(pre + o);
    out = next;
  }
  return out.filter((v) => v !== k).slice(0, 24);
}
const TABLE = { ja: "kj", zh: "hz", ko: "kh", vi: "vh" };
/** The query itself and its other spellings in one language's dictionary. */
export const spellings = (k, lang) => [k, ...variants(k, META?.[TABLE[lang]])];

// English words the index leaves out (mirrors _STOP in hanzihub/dict_web.py)
const STOP = new Set(("a an the of to in on at for by with from as or and is be sb sth ones " +
  "something somebody someone etc used also").split(" "));

/** The words of an English query of more than one word, without the ones
 *  the index leaves out: "younger sister" → [younger, sister], "to eat" → [eat]. */
export function englishWords(q) {
  if (!/[a-z]\s+[a-z]/i.test(q) || /[^\x00-\x7f]/.test(q)) return [];
  return [...new Set(q.toLowerCase().split(/[^a-z'\-]+/).map(fold).filter((w) => w.length > 1 && !STOP.has(w)))];
}

// a meaning that is the phrase itself: "fairy tale" in "fairy tale; folktale"
const isPhrase = (g, q) => (g || "").toLowerCase().split(/[;,]/)
  .some((x) => x.replace(/\([^)]*\)/g, "").trim().replace(/^(to|a|an|the) /, "") === q);

/** Entries whose English has every word of a multi-word query (or another
 *  form of it: "younger sisters"), as [score, id, lang], best first: the
 *  index keeps single words, so "younger sister" is found as both. */
async function allWords(q, L) {
  const ws = englishWords(q);
  if (ws.length < 2) return [];
  const phrase = q.toLowerCase().trim().replace(/\s+/g, " ").replace(/^(to|a|an|the) /, "");
  const out = [];
  await Promise.all(L.map(async (lang) => {
    const files = await Promise.all(ws.map((w) => get(`x/${lang}/${bucket(w)}.json`)));
    let best = null;                                   // id -> summed score
    ws.forEach((w, n) => {
      const f = files[n] || {}, st = stem(w), mine = new Map();
      const add = (c, extra) => {
        const id = Math.floor(c / 5), sc = c % 5 + extra;
        if (!mine.has(id) || sc < mine.get(id)) mine.set(id, sc);
      };
      for (const c of f[w] || []) add(c, 0);
      if (st) for (const x of Object.keys(f)) if (related(w, x, st)) for (const c of f[x]) add(c, 1);
      if (!best) { best = mine; return; }
      const next = new Map();
      for (const [id, sc] of best) if (mine.has(id)) next.set(id, sc + mine.get(id));
      best = next;
    });
    // the best 60 by score, with meanings that are the phrase itself first
    const top = [...(best || [])].sort((x, y) => x[1] - y[1] || x[0] - y[0]).slice(0, 60);
    const sums = await summaries(top.map(([id]) => lang + id));
    top.forEach(([id, sc], i) => {
      const s = sums[i];
      out.push([s && [s[2], ...(s[3] || [])].some((g) => isPhrase(g, phrase)) ? sc - 20 : sc, id, lang]);
    });
  }));
  return out.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
}

/** Refs for a query, best first: exact key matches ranked by score (headword,
 *  then other spellings and readings, then English) and commonness, then keys
 *  that start with the query. ``langs`` limits the languages searched.
 *  Each language is also searched with its own spellings of the query's
 *  characters (see variants). */
export async function search(q, { limit = 60, langs = null } = {}) {
  const ew = englishWords(q);
  const k = ew.length === 1 ? ew[0] : fold(q);            // "to eat" is searched as "eat"
  if (!k) return [];
  status.offlineMiss = false;
  const L = (langs || Object.keys(META.langs)).filter((l) => META.langs[l]);
  const one = Array.from(k).length === 1;
  const jobs = [];                                   // [lang, key]
  for (const l of L) {
    spellings(k, l).forEach((v, n) => jobs.push([l, v, n ? 1 : 0]));
  }
  const files = await Promise.all(jobs.map(([l, key]) =>
    get(`${one ? "x1" : "x"}/${l}/${one ? bucket(key, META.buckets1 || 256) : bucket(key)}.json`)));
  const exact = [], forms = [], prefix = [];
  const st = one ? "" : stem(k);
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
    // other English forms of the word (a stem shares the query's first two
    // letters, so its keys are in this same file)
    if (st && key === k) {
      for (const x of Object.keys(f)) {
        if (!related(key, x, st)) continue;
        for (const c of f[x]) if (c % 5 >= 2) forms.push([c % 5, Math.floor(c / 5), lang]);
      }
    }
  });
  exact.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  forms.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
  prefix.sort((x, y) => x[1] - y[1]);                 // commonest first
  const multi = await allWords(q, L);
  // several English words: the run-together key ("icecream") stands for a
  // headword or reading ("ni hao"); in English it comes after the entries
  // that have each word ("ice-cream freezer" after アイスクリーム "ice cream")
  const head = ew.length > 1 ? exact.filter((x) => x[0] % 5 < 2) : exact;
  const late = ew.length > 1 ? exact.filter((x) => x[0] % 5 >= 2) : [];
  const refs = [...head, ...multi, ...late, ...forms, ...prefix].map(([, id, lang]) => lang + id);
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
