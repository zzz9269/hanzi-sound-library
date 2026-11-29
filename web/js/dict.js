// Dictionary data: entries, summaries and the search index written by
// hanzihub/dict_web.py. fold() and bucket() must match that file exactly.
const BASE = "data/";
const cache = new Map();
let VER = "", META = null;

function get(path) {
  if (!cache.has(path)) {
    const p = fetch(BASE + path + (VER ? `?v=${VER}` : "")).then((r) => {
      if (r.status === 404) return null;          // no key in this bucket
      if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
      return r.json();
    });
    p.catch(() => cache.delete(path));
    cache.set(path, p);
  }
  return cache.get(path);
}

export async function init(ver) {
  VER = ver || "";
  if (!META) META = await get("dict.json");
  return META;
}
export const available = () => !!META && Object.keys(META.langs || {}).length > 0;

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

export function bucket(key) {
  const head = Array.from(key).slice(0, 2).join("");
  let h = 0x811c9dc5;
  for (let i = 0; i < head.length; i++) {
    h ^= head.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return (h % (META?.buckets || 4096)).toString(16).padStart(3, "0");
}

const parseRef = (ref) => ({ lang: ref.slice(0, 2), id: +ref.slice(2) });

/** Refs for a query: exact key first, then keys that start with it
 *  (commonest first within each language). */
export async function search(q, { limit = 60 } = {}) {
  const k = fold(q);
  if (!k) return [];
  if (Array.from(k).length === 1) {
    const b = (await get(`x1/${bucket(k)}.json`)) || {};
    const hit = b[k] || {};
    return [...new Set([...(hit.e || []), ...(hit.p || [])])].slice(0, limit);
  }
  const b = (await get(`x/${bucket(k)}.json`)) || {};
  const exact = b[k] || [];
  const prefix = [];
  for (const [key, refs] of Object.entries(b)) {
    if (key !== k && key.startsWith(k)) prefix.push([key.length, refs]);
  }
  prefix.sort((a, b) => a[0] - b[0]);
  const rank = (r) => parseRef(r).id;
  const more = [...new Set(prefix.flatMap(([, refs]) => refs))].sort((a, b) => rank(a) - rank(b));
  return [...new Set([...exact, ...more])].slice(0, limit);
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
