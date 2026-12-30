/** A compound no dictionary lists, read as a whole: 徹底度 てっていど.
 *  Each kanji's readings inside other compounds are weighed by where it
 *  stands, by on'yomi going with on'yomi, and by how neighbouring sounds
 *  change (がく + こう is がっこう). The numbers are learnt from the
 *  dictionary's own compounds (hanzihub/ja_parts.py). */

const ROWS = {};
for (const [r, cs] of Object.entries({ k: "かきくけこ", s: "さしすせそ", t: "たちつてと", h: "はひふへほ", p: "ぱぴぷぺぽ", g: "がぎぐげござじずぜぞだぢづでど", b: "ばびぶべぼ" })) for (const c of cs) ROWS[c] = r;
const end = (p) => (/[っんくつちきうい]$/.test(p) ? p.at(-1) : "o");
const start = (p) => ROWS[p[0]] || "o";

// a word the dictionary lacks is more often made of on'yomi than those it has
const ON = 1;

const parsed = new Map();
function partsOf(text) {
  if (!parsed.has(text)) parsed.set(text, text.split(" ").map((x) => { const [p, k, n] = x.split(":"); return { p, k, n: n.split(",").map(Number) }; }));
  return parsed.get(text);
}

/** `slots`: for each kanji {parts: its text in ja_parts.json, first, last}, or
 *  {read: "かんきょう"} for a word already known beside it. Returns
 *  [{parts: [reading of each slot], p: how sure (0–1)}…], best first. */
export function readParts(slots, rules) {
  let beam = [{ parts: [], s: 0 }];
  for (const x of slots) {
    let opts;
    if (x.read) opts = [{ p: x.read, k: "", s: 0 }];
    else {
      const rs = partsOf(x.parts), at = x.first ? 0 : x.last ? 2 : 1;
      const all = rs.reduce((t, r) => t + r.n[0] + r.n[1] + r.n[2], 0), here = rs.reduce((t, r) => t + r.n[at], 0);
      opts = rs.map((r) => ({ ...r, s: (r.k === "o" ? ON : 0) + Math.log((r.n[at] + 2 * ((r.n[0] + r.n[1] + r.n[2] + 0.1) / (all + 1))) / (here + 2)) }));
    }
    const next = [];
    for (const b of beam) for (const o of opts) {
      let s = b.s + o.s;
      if (b.last) s += (rules.s[end(b.last.p) + start(o.p)] || 0) + (b.last.k && o.k ? rules.t[b.last.k + o.k] || 0 : 0);
      next.push({ parts: [...b.parts, o.p], s, last: o });
    }
    beam = next.sort((a, b) => b.s - a.s).slice(0, 40);
  }
  if (/っ$/.test(beam[0]?.parts.at(-1) || "")) beam = beam.filter((b) => !/っ$/.test(b.parts.at(-1)));
  const total = beam.reduce((t, b) => t + Math.exp(b.s), 0);
  return beam.map((b) => ({ parts: b.parts, p: Math.exp(b.s) / total }));
}
