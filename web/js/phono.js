// The parts of a syllable: initial, medial, vowel, coda. One splitter per
// spelling, so a reading can be set beside its Middle Chinese source and the
// correspondence tables (corr.json, built by hanzihub/correspond.py) can be
// looked up. correspond.py has the same initials and finals: tests/test_phono.py
// runs both over the same readings.
import { toHira } from "./notation.js";

const bare = (s) => s.normalize("NFD").replace(/[\u0300-\u0304\u0306\u0307\u0309-\u030d\u0323]/g, "").normalize("NFC");
const part = (ini, med, vow, coda) => ({ ini, med, vow, coda, fin: med + vow + coda });

// ------------------------------------------------------ Middle Chinese IPA --
const MC = /^((?:[tdʈɖ]͡[szɕʑʂʐ]|[ptkbdgʈɖmnŋɲɳszɕʑʂʐxɣʔl])ʰ?)?(j(?=[wjieæaouɨɛ]))?(w)?((?:[aeiouæɛɨə])+)(ŋʷ|kʷ|[ptkmnŋjw])?$/;
export function splitMC(t) {
  const m = MC.exec(t.replace(/^\*/, "").replace(/[¹²³⁴]+$/, ""));
  if (!m) return null;
  let [, ini = "", j = "", w = "", v, coda = ""] = m;
  if (!ini && j) { ini = "j"; j = ""; }                // 以: the y- itself is the initial
  return part(ini, j + w, v, coda.replace("ʷ", ""));
}

// ------------------------------------------------------------ Old Chinese --
/** Baxter–Sagart: *Cə.[g]ˤraŋ-s → initial Cə.gˤ, medial r, vowel a, coda ŋ-s. */
export function splitOC(t) {
  const s = t.replace(/ ?\([^()]*[ <?][^()]*\)/g, "").replace(/^\*/, "").replace(/[[\]()<>{}]/g, "");
  const m = /^((?:.*\.)?[^aeiouəA]*?)(r)?([aeiouəA])([^aeiouəA]*)$/.exec(s);
  return m ? part(m[1], m[2] || "", m[3], m[4]) : null;
}

// --------------------------------------------------------------- Japanese --
const ROWS = { k: "かきくけこ", g: "がぎぐげご", s: "さしすせそ", z: "ざじずぜぞ", t: "たちつてと", d: "だぢづでど",
  n: "なにぬねの", h: "はひふへほ", b: "ばびぶべぼ", p: "ぱぴぷぺぽ", m: "まみむめも", r: "らりるれろ", "": "あいうえお" };
const KANA = {};
for (const [c, ks] of Object.entries(ROWS)) [...ks].forEach((k, i) => { KANA[k] = [c, "aiueo"[i]]; });
Object.assign(KANA, { や: ["y", "a"], ゆ: ["y", "u"], よ: ["y", "o"], わ: ["w", "a"], ゐ: ["w", "i"], ゑ: ["w", "e"], を: ["w", "o"] });
const SMALL = { ゃ: "a", ゅ: "u", ょ: "o" }, BIG = { や: "a", ゆ: "u", よ: "o" };
/** One on'yomi in kana, today's or the historical spelling, by the kana's own
 *  row: ジョ z+yo, ぢよ d+yo, くわう k+wau, えふ ∅+e+fu. */
export function splitJa(kana, old = false) {
  const h = toHira(kana).replace(/[.\-・]/g, "");
  const first = KANA[h[0]];
  if (!first) return null;
  let [ini, vow] = first, i = 1, med = "";
  const y = SMALL[h[1]] || (old && vow === "i" && BIG[h[1]]);
  if (y) { med = "y"; vow = y; i = 2; }
  else if (old && vow === "u" && /[kg]/.test(ini) && h[1] === "わ") { med = "w"; vow = "a"; i = 2; }
  const rest = h.slice(i);
  const coda = { "": "", ん: "n", う: "u", い: "i", く: "ku", き: "ki", つ: "tsu", ち: "chi", ふ: "fu", っ: "t" }[rest];
  return coda === undefined ? null : part(ini, med, vow, coda);
}
/** Historical kana as letters, sound by sound: びやう byau, くわう kwau, えふ efu. */
export function oldKanaRomaji(kana) {
  const p = splitJa(kana, true);
  return p ? p.ini + p.fin : "";
}

// ----------------------------------------------------------------- Korean --
const K_I = ["k", "kk", "n", "t", "tt", "l", "m", "p", "pp", "s", "ss", "", "c", "cc", "ch", "kh", "th", "ph", "h"];
const K_V = [["", "a"], ["", "ae"], ["y", "a"], ["y", "ae"], ["", "eo"], ["", "e"], ["y", "eo"], ["y", "e"], ["", "o"], ["w", "a"], ["w", "ae"],
  ["", "oe"], ["y", "o"], ["", "u"], ["w", "eo"], ["w", "e"], ["w", "i"], ["y", "u"], ["", "eu"], ["", "ui"], ["", "i"]];
const K_F = { 0: "", 1: "k", 4: "n", 8: "l", 16: "m", 17: "p", 21: "ng" };
export function splitKo(syl) {
  const c = syl.codePointAt(0) - 0xac00;
  if (c < 0 || c >= 11172 || syl.length !== 1 || K_F[c % 28] === undefined) return null;
  const [med, vow] = K_V[Math.floor((c % 588) / 28)];
  return part(K_I[Math.floor(c / 588)], med, vow, K_F[c % 28]);
}

// ------------------------------------------------------------- Vietnamese --
const V_I = /^(ngh|ng|nh|ch|gh|gi(?=[aăâeêoôơuư])|kh|ph|th|tr|q(?=u)|[bcdđghklmnrstvx])?/;
export function splitVi(t) {
  // tone marks off, vowel letters (ă â ê ô ơ ư) kept
  const s = t.toLowerCase().normalize("NFD").replace(/[\u0300\u0301\u0303\u0309\u0323]/g, "").normalize("NFC");
  let ini = V_I.exec(s)[1] || "", r = s.slice(ini.length);
  ini = { ngh: "ng", gh: "g", q: "c", k: "c" }[ini] ?? ini;
  let m = /^([ou](?=[aăâeêơyi]))?(iê|yê|uô|ươ|ia|ua|ưa|[aăâeêioôơuưy])(ng|nh|ch|[ctpmniyou])?$/.exec(r);
  if (!m) m = /^()(u|y|i|a|o|ê|ơ|ư|â)([iyou])$/.exec(r);
  return m ? part(ini, m[1] || "", m[2], m[3] || "") : null;
}

// --------------------------------------------------------------- Mandarin --
export function splitCmn(t) {
  let s = bare(t.toLowerCase().replace(/[ǖǘǚǜ]/g, "ü"));
  if (/^yu/.test(s)) s = "ü" + s.slice(2);
  else if (/^yi/.test(s)) s = s.slice(1);
  else if (s[0] === "y") s = "i" + s.slice(1);
  else if (/^wu/.test(s)) s = s.slice(1);
  else if (s[0] === "w") s = "u" + s.slice(1);
  const ini = /^(zh|ch|sh|[bpmfdtnlgkhjqxrzcs])?/.exec(s)[1] || "";
  let r = s.slice(ini.length);
  if (/^[jqx]$/.test(ini) && r[0] === "u") r = "ü" + r.slice(1);
  r = { iu: "iou", ui: "uei", un: "uen", ün: "üen" }[r] ?? r;
  if (r === "in") r = "ien"; else if (r === "ing") r = "ieng"; else if (r === "ong") r = "ueng"; else if (r === "iong") r = "üeng";
  const m = /^([iuü](?=[aeoê]))?([aeoiuüê])(ng|[nrio]|u)?$/.exec(r);
  return m ? part(ini, m[1] || "", m[2], m[3] || "") : null;
}

// -------------------------------------------------------------- Cantonese --
export function splitYue(t) {
  const m = /^(gw|kw|ng(?=.*[aeiou])|m(?=.*[aeiou])|[bpfdtnlgkhzcsjw])?(aa|oe|eo|yu|[aeiou])?(ng|[ptkmniu])?$/.exec(t.toLowerCase().replace(/[1-6]$/, ""));
  return m && (m[2] || m[3]) ? part(m[1] || "", "", m[2] || "", m[3] || "") : null;
}

// ------------------------------------------- Hokkien (POJ), Hakka (PFS) --
export function splitPoj(t) {
  const s = bare(t.toLowerCase().replace(/[\u0358·]/g, "\u0358")).replace(/o\u0358/g, "ɔ");
  const m = /^(chh|tsh|kh|ph|th|ch|ts|ng(?=.*[aeiouɔ])|[pbmkghjlnstfvy](?=.*[aeiouɔṳmn]))?([iu](?=[aeouiɔ])|o(?=[ae]))?([aeiouɔṳ])?([iu])?(ⁿ)?(ng|[ptkhmn])?(ⁿ)?$/.exec(s);
  if (!m || !(m[3] || m[6])) return null;
  return part(m[1] || "", m[2] || "", m[3] || "", (m[4] || "") + (m[5] || m[7] || "") + (m[6] || ""));
}

export const SPLIT = { mc: splitMC, oc: splitOC, ja: splitJa, ko: splitKo, vi: splitVi, cmn: splitCmn, yue: splitYue, nan: splitPoj, hak: splitPoj };

// --------------------------------------------------- what a letter stands for --
// Each spelling's initials and codas in IPA, to tell "kept" from "changed":
// pinyin b is a plain p. Vowels are not judged: how a Middle Chinese vowel
// sounded depends on whose reconstruction is used.
const INI = {
  cmn: { b: "p", p: "pʰ", d: "t", t: "tʰ", g: "k", k: "kʰ", h: "x", j: "t͡ɕ", q: "t͡ɕʰ", x: "ɕ", zh: "ʈ͡ʂ", ch: "ʈ͡ʂʰ", sh: "ʂ", r: "ʐ", z: "t͡s", c: "t͡sʰ" },
  yue: { b: "p", p: "pʰ", d: "t", t: "tʰ", g: "k", k: "kʰ", gw: "kʷ", kw: "kʷʰ", ng: "ŋ", z: "t͡s", c: "t͡sʰ" },
  nan: { ph: "pʰ", th: "tʰ", kh: "kʰ", ch: "t͡s", chh: "t͡sʰ", ts: "t͡s", tsh: "t͡sʰ", ng: "ŋ", j: "d͡z" },
  ko: { t: "t", kh: "kʰ", th: "tʰ", ph: "pʰ", c: "t͡ɕ", ch: "t͡ɕʰ" },
  vi: { b: "ɓ", đ: "ɗ", d: "z", gi: "z", ph: "f", th: "tʰ", kh: "x", ch: "t͡ɕ", tr: "ʈ͡ʂ", nh: "ɲ", ng: "ŋ", c: "k", g: "ɣ", x: "s", s: "ʂ", r: "ʐ" },
  ja: { y: "j" },
};
INI.hak = { ...INI.nan, y: "j" };
export const iniIPA = (sys, ini) => (ini === "" ? "" : INI[sys]?.[ini] ?? ini);
const CODA = { ng: "ŋ", nh: "ŋ", ch: "k", c: "k", i: "j", u: "w", y: "j", o: "w" };
/** "kept", "changed", "lost" or "new", against Middle Chinese; "" when both
 *  have nothing there, or when it can't be said. `p` and `src` are the two
 *  syllables' parts. */
export function judge(sys, slot, mine, mc, p = {}, src = {}) {
  // Middle Chinese j- often sits in the medial's place now: yè, 엽
  if (slot === "ini" && mc === "j" && !mine) {
    if (/^[iyü]/.test(p.med || "")) return "kept";
    if (/^[iü]/.test(p.vow || "")) return "";              // yí: glide and vowel in one
  }
  if (slot === "coda" && mc === "j" && !mine) {
    if (src.vow === "i") return "";                        // -ij is Baxter's way to write 脂
    if (sys === "ko" && /^(y?ae|y?e|oe|wae|we|wi|ui)$/.test((p.med || "") + (p.vow || ""))) return "changed";   // 애 was a + i
  }
  const m = slot === "ini" ? iniIPA(sys, mine) : (sys === "ja" ? mine : CODA[mine] ?? mine);
  if (!m && !mc) return "";
  // no letter for a glottal stop in these spellings
  if (slot === "ini" && mc === "ʔ") return m ? "changed" : "";
  if (!m) return "lost";
  if (!mc) return "new";
  return m === mc || (sys === "ja" && m === { w: "u", j: "i" }[mc]) ? "kept" : "changed";
}

// ------------------------------------------- which source a reading fits --
/** 泥開一覃平 → { ini: 泥, rime: 開一覃, tone: 平 }, the keys of corr.json. */
export function posKeys(pos) {
  const m = /^(.)(.+)(.)$/u.exec(pos || "");
  return m && { ini: m[1], rime: m[2] + (m[3] === "入" ? "入" : ""), tone: m[3] };
}
const VOICED = new Set("並定澄從邪崇俟船常羣匣奉");
/** Could a modern tone class come from this Middle Chinese tone? null = the
 *  variety's tone says nothing. 全濁上 joined 去 in most varieties. */
function toneFits(c, k) {
  if (!c) return null;
  if (k.tone === "上") return c.includes("上") || (VOICED.has(k.ini) && c.includes("去"));
  if (k.tone === "入") return c.includes("入") ? true : null;      // Mandarin scattered it
  return c.includes(k.tone);
}
/** The Middle Chinese readings a modern one can go back to: indexes into
 *  `poses`, best first, whose initial and rhyme most often give this
 *  reading's (counts in corr.json). Several only when they differ in nothing
 *  but tone and the variety has no tones to choose by (看 カン); none when no
 *  source clearly fits better than the others. */
export function sourcesOf(C, lang, sp, c, poses) {
  if (!sp || !poses.length) return [];
  if (poses.length === 1) return [0];
  const share = (kind, key, mine) => {
    const d = C[kind]?.[key]?.[lang];
    const hit = d?.r.find(([r]) => r === mine);
    return hit ? Math.max(hit[1] / d.n, 0.01) : 0.01;
  };
  const keys = poses.map(posKeys);
  const score = keys.map((k) => k ? share("ini", k.ini, sp.ini) * share("rime", k.rime, sp.fin) * (toneFits(c, k) === false ? 0.1 : 1) : 0);
  const best = score.indexOf(Math.max(...score));
  const same = (i) => i === best || (!c && keys[i] && keys[i].ini === keys[best]?.ini && keys[i].rime === keys[best].rime);
  const rest = Math.max(0, ...score.filter((_, i) => !same(i)));
  return score[best] >= 0.005 && score[best] >= 3 * rest ? [best, ...score.keys()].filter((i, n) => (n === 0 || i !== best) && same(i)) : [];
}
export const sourceOf = (...a) => sourcesOf(...a)[0] ?? -1;

// -------------------------------------------------- counting like with like --
const PLACES = ["幫滂並明", "端透定", "泥孃來", "知徹澄", "精清從心邪", "莊初崇生俟", "章昌常書船", "日", "見溪羣疑", "曉匣", "影云以"];
const SINITIC = new Set(["cmn", "yue", "nan", "hak"]);
/** The settings corr.json counts a sound in, as correspond.py settings_of:
 *  並三B庚平 → { ie: 並三B平, re: 幫滂並明三B庚, place: 幫滂並明 }. */
export function settingsOf(pos, lang) {
  const k = posKeys(pos);
  if (!k) return null;
  const place = PLACES.find((p) => p.includes(k.ini)) || k.ini;
  return { ie: pos.slice(0, -2) + (SINITIC.has(lang) ? (k.tone === "平" ? "平" : "仄") : ""), re: place + k.rime, place };
}

/** A final as the variety spells it. The splitters write pinyin finals out in
 *  full (ing = i + e + ng) so that they line up with the others. */
const PINYIN = { ien: "in", ieng: "ing", iou: "iu", uei: "ui", uen: "un", ueng: "ong", üen: "ün", üeng: "iong" };
export const showFin = (lang, fin) => (lang === "cmn" ? PINYIN[fin] ?? fin : fin.replace("ɔ", "o\u0358"));
/** The parts as spelled: píng = i + ng, not i + e + ng. */
export function spelled(sys, p) {
  if (!p) return p;
  if (sys !== "cmn") return p.vow === "ɔ" ? { ...p, vow: "o\u0358" } : p;
  const as = { ien: ["", "i"], ieng: ["", "i"], üen: ["", "ü"], üeng: ["i", "o"], ...(p.ini && { ueng: ["", "o"] }) }[p.fin];
  return as ? { ...p, med: as[0], vow: as[1] } : p;
}

/** Korean drops or softens ㄹ and ㄴ at the start of a word (來 래 → 내, 女 녀 →
 *  여), and some lists give that form first. The base reading goes first here. */
export function koBase(rs) {
  const first = rs[0] && splitKo(rs[0].t);
  if (!first) return rs;
  const rank = (r) => { const p = splitKo(r.t); return p && p.fin === first.fin ? { r: 2, l: 2, n: 1 }[p.ini] || 0 : -1; };
  const best = rs.reduce((a, b) => (rank(b) > rank(a) ? b : a), rs[0]);
  return rank(best) > 0 && (first.ini === "" || first.ini === "n") ? [best, ...rs.filter((r) => r !== best)] : rs;
}
