// Taiwanese Hokkien on the Translate page. The translator gives the sentence in
// characters and in Tâi-lô; the app writes Hokkien in Pe̍h-ōe-jī, one reading
// over each character.
const MARK = /[\u0300-\u0302\u0304\u0306\u030b-\u030d]/;
const HAN = /\p{Script=Han}/u;

/** One syllable, Tâi-lô → Pe̍h-ōe-jī: tshiûnn → chhiûⁿ, kuāi → koāi, hōo → hō͘. */
export function poj(tailo) {
  const nfd = tailo.normalize("NFD").toLowerCase(), mark = MARK.exec(nfd)?.[0] || "";
  const [, dash, body] = /^(-*)(.*)$/s.exec(nfd.replace(MARK, ""));
  let s = body.replace(/^tsh/, "chh").replace(/^ts/, "ch").replace(/(?<=[aeioum])(h?)nn(h?)$/, "$1$2ⁿ")
    .replace(/oo/, "o\u0358").replace(/u(?=[ae])/, "o").replace(/ing$/, "eng").replace(/ik$/, "ek");
  if (mark) {
    const at = toneAt(s);
    s = s.slice(0, at + 1) + mark + s.slice(at + 1);
  }
  return dash + s.normalize("NFC");
}
/** Which letter carries the tone mark in Pe̍h-ōe-jī. */
function toneAt(s) {
  const v = /[aeiou]\u0358?[aeiou]*/.exec(s);
  if (!v) return Math.max(s.search(/ng/), s.search(/m/), 0);            // ñg, m̄
  const run = v[0], ends = /^ⁿ?$/.test(s.slice(v.index + run.length));
  const put = (c) => v.index + run.indexOf(c);
  if (/^o[ae]$/.test(run) && ends) return put("o");                      // kòa, kòaⁿ, ōe; but koán, boa̍h
  for (const c of "aeo") if (run.includes(c)) return put(c);
  return v.index + Math.max(run.indexOf("u"), 0);                        // iú, kúi
}

// a number or a word in Latin letters counts as one, however long: 25歲
const UNITS = /\p{Script=Han}|\p{N}+|[^\P{L}\p{Script=Han}]+/gu;
const PUNCT = /[^\p{L}\p{M}\p{N}\s\u0358ⁿ-]+/u;
/** The readings of a romanised clause, one a syllable: "khah sio̍k--leh" →
 *  khah, sio̍k, --leh. */
const syllables = (s) => (s.match(/(?:--)?[\p{L}\p{M}\p{N}\u0358ⁿ]+/gu) || []);

/** A reading for each hanzi of the sentence, in order, in Pe̍h-ōe-jī. A clause
 *  whose syllables don't match its characters one for one gets none (null). */
export function readings(han, tailo) {
  const parts = (s, n) => s.normalize("NFC").split(PUNCT).map(n).filter((x) => x.length);
  const cs = parts(han, (x) => x.match(UNITS) || []);
  const rs = parts(tailo, syllables);
  const all = cs.flat(), said = rs.flat();
  const pairs = cs.length === rs.length ? cs.map((c, i) => [c, rs[i]]) : [[all, said]];
  return pairs.flatMap(([c, r]) => {
    const fits = c.length === r.length;
    return c.map((x, i) => HAN.test(x) ? (fits ? { t: poj(r[i]), a: `h:${r[i].toLowerCase()}` } : null) : 0).filter((x) => x !== 0);
  });
}

// not 毋庸, 佇立, 聯袂, 華佗 or the surname 阮, which Mandarin has too
const ONLY = /𪜶|毋(?:知|是|通|過|捌|免|好|敢|愛|對)|佇(?!立|候|足)|(?<![分聯联])袂|佗(?:位|一)|[遮遐](?:爾|的|仔)|囡仔|恁|阮(?:兜|阿|的)|啥(?:物|人)|今仔日|明仔載|昨昏|逐家|歹勢|食飽/u;
/** Whether hanzi are written the Taiwanese way: 毋知, 佇佗位, 今仔日. */
export const isTaiwanese = (s) => ONLY.test(s);

// Characters that Taiwanese text uses for one everyday word, whose first
// reading in the dictionary is another: 毋 is bû in 毋忘 but m̄ "not" here. In
// Tâi-lô, as in the Ministry of Education's recommended characters. Only for
// text written the Taiwanese way, and only outside the words the app knows.
const USUAL = Object.fromEntries(("毋 m̄ 矣 --ah 阮 guán 遮 tsia 遐 hia 欲 beh 共 kā 較 khah 佗 tó 敢 kám 的 ê 袂 bē 濟 tsē 媠 suí 歹 pháinn "
  + "覓 māi 𪜶 in 夆 hông 咱 lán 落 lo̍h 徛 khiā 提 the̍h 揣 tshuē").match(/\S+ \S+/gu).map((x) => x.split(" ")));
/** {t, a}: how ``c`` is read in a Taiwanese sentence before ``next``, or null. */
export function usual(c, next = "") {
  const more = HAN.test(next);
  const r = c === "咧" ? (more ? "teh" : "--leh")                       // 咧食 "is eating"; 來咧 at the end
    : c === "這" ? (more && next !== "是" ? "tsit" : "tse")               // 這本 "this (book)"; 這是 "this is"
      : c === "彼" ? (more && next !== "是" ? "hit" : "he") : USUAL[c];
  return r ? { t: poj(r), a: `h:${r}` } : null;
}
