// A line of Japanese: which words, names and changed verb forms it is made
// of, and how each is read.
//
// Words come from JMdict (ja_words.py), names from JMnedict (ja_names.py). A
// verb or adjective changes its ending, so 住んで and 食べました aren't in a
// dictionary. The part before the change (住, 食べ, 新し) and its reading come
// from JMdict (ja_verbs.py); what follows is always kana, so a form is read as
// that part plus the kana: 住 す + んで → すんで. The rules below say which
// kana can follow which kind of verb. That finds where the form ends, and
// tells 開けて (開ける, あける) from 開いて (開く, ひらく).
import * as D from "./data.js";
import { isKata } from "./notation.js";
import { numberWord, readAlone } from "./ja-alone.js";
import { readParts } from "./ja-parts.js";
import { kanjiValue, readNumber } from "./numbers.js";

// ------------------------------------------------------- how verbs change --
// "a>b": a, then whatever the list b allows. "=" ends on the 〜ます form
// without ます (書き); "*" is "can" or an order (書ける, 書け), which gives way
// to another verb of that spelling (入れた is 入れる, not "could enter")
const masu = "ます ました ましたら ましたり まして ません ませんでした ましょう ませ";
const adj = "い き く くて くても かった かったら かったり ければ かろう さ そう くな>adj くなきゃ すぎ>one";
const nai = "な>adj ず ずに ぬ ざる なきゃ なくちゃ なけりゃ";
const stem = `= ${masu} た>adj たが>r なさい ながら そう つつ やす>adj にく>adj づら>adj すぎ>one`;
const one = `${stem} ${nai} る た たら たり て ても ちゃ>w ろ よう れば られ>one させ>one *れ>one らんな>adj まい と>k`;
const put = (row, list) => list.split(" ").map((x) => (/^[=*]/.test(x) ? x[0] + row + x.slice(1) : row + x)).join(" ");
const T = "て ても た たら たり ちゃ ちゃ>w と>k", DE = "で でも だ だら だり じゃ じゃ>w ど>k";
/** A verb whose last sound moves along a row of the kana table (書か 書き 書く
 *  書け 書こ), with its own 〜て form (書いて, 読んで). */
const five = ([a, i, u, e, o], te, t = T) =>
  `${put(a, `${nai} れ>one せ>one${a === "さ" ? "" : " され>one ん"} ね ねえ`)} ${put(i, stem)} ${u} ${e}ば *${e} *${e}>one ${o}う ${put(te, t)}`;
const RULES = {
  adj, i: adj, j: "い", one, 1: one,
  k: five("かきくけこ", "い"), I: five("かきくけこ", "っ"), g: five("がぎぐげご", "い", DE), s: five("さしすせそ", "し"),
  c: five("たちつてと", "っ"), n: five("なにぬねの", "ん", DE), b: five("ばびぶべぼ", "ん", DE), m: five("まみむめも", "ん", DE),
  r: five("らりるれろ", "っ") + " んな>adj", w: five("わいうえお", "っ"), u: five("わいうえお", "う"),
  a: `${five("らりるれろ", "っ")} い ${put("い", masu)}`,                          // 下さい 下さいます
  S: `する すれば せ>zu せよ しろ しよう ${put("し", `${stem} な>adj なきゃ なくちゃ た たら たり て ても ちゃ>w`)} され>one させ>one さな>adj`,   // 愛する
  zu: "ず ずに ぬ",
  z: `ずる ずれば ぜず ${put("じ", one)}`,                                         // 演ずる
  // 来る, by how 来 is read: き ます, く る, こ ない
  x: `${stem} た たら たり て ても ちゃ>w`, y: "る れば", q: `${nai} い よう られ>one させ>one *れ>one`,
};
const FORMS = Object.fromEntries(Object.entries(RULES).map(([k, v]) => [k, v.split(" ").map((x) => {
  const mark = /^[=*]/.test(x) ? x[0] : "", [kana, next] = x.slice(mark.length).split(">");
  return [kana, next || "", mark];
})]));
const BASE = { k: "く", I: "く", g: "ぐ", s: "す", c: "つ", n: "ぬ", b: "ぶ", m: "む", w: "う", u: "う", i: "い", j: "い", S: "する", z: "ずる" };

/** Every way `kana` can begin with an ending of kind `c`: [[length, mark]…]. */
export function endings(c, kana, at = 0, mark = "") {
  const out = [];
  for (const [k, next, m] of FORMS[c] || []) {
    if (!kana.startsWith(k, at)) continue;
    const end = at + k.length, mk = mark || m;
    if (next) out.push(...endings(next, kana, end, mk));
    else out.push([end, mk]);
  }
  return out;
}

// Forms two verbs share, by what stands before them: [how it starts, before
// it, the reading]. "" fits anything; the first that fits counts
const BEFORE = [
  ["降", /[雨雪雹霰霜露][^を]*$/, "ふ"], ["降", /(を|から|で)$/, "お"],
  ["空", /(腹|電車|道|道路|車内|店内)[^を]*$/, "す"], ["通", /[にへ]$|(校|大学|塾|病院|教室|園|ジム)[^を]*$/, "かよ"],
  ["行", /(道|通り|坂|橋)を[^をにへ]*$/, "い"], ["行", /(へ|まで|[いきぎしちびみりえけせてべめれ]に)$/, "い"], ["覆", /が$/, "くつがえ"],
  [/^開か[れせ]/, "", "ひら"], ["開", /[がはも]$/, "あ"], ["描", /(絵|図|画|マンガ|イラスト)を$/, "か"],
  ["辛", /料理|カレー|ラーメン|キムチ|スープ|味|唐|塩|食/, "から"], ["辛", /人生|別れ|仕事|生活|気持|心|立場|思い|病/, "つら"],
  ["抱", /(夢|希望|疑問|疑い|不安|感情|感|心|思い|恐怖|憎しみ|コンプレックス|イメージ|望|念)[をはも]$/, "いだ"], ["開け", /(道|視界|眺め|展望|運|未来)[がはも]$/, "ひら"],
  [/^入れ(な[いかく]|ませ)/, /^[^を]*[にへ][はも]?$/, "はい"], ["表", /意を$/, "ひょう"],
  ["出そう", /を/, "だ"], ["出そう", "", "で"],
];
// readings only right where one of those says so: 使い辛い, 中に入れない
const HINTED = /^(づら|がた|はいれ)/;
// and those that nothing settles: 降ります is ふります or おります
const EITHER = /^(降|下り|辛[いくかけ])/;

/** The verb and adjective forms that start at `i`: Map(length → {w, reads…}). */
function formsAt(list, ents, i) {
  const out = new Map(), xv = ents[i]?.xv;
  if (!xv) return out;
  const found = new Map();
  for (const [st, ways] of Object.entries(xv)) {
    const s = D.chars(st);
    if (!s.every((c, k) => c === list[i + k] || (k + i < list.length && (ents[i + k]?.jf || "").includes(c)))) continue;
    let kana = "", at = i + s.length;
    while (at < list.length && kana.length < 20 && /[ぁ-ゖ]/.test(list[at])) kana += list[at++];
    for (const way of ways.split(" ")) {
      const [, read, c, t, rare] = /^([^a-zA-Z0-9]+)([a-zA-Z0-9])(t?)(-?)$/.exec(way);
      const base = c === "x" || c === "q" ? [st + "る", read.slice(0, -1) + "くる"] : [st + (BASE[c] || "る"), read + (BASE[c] || "る")];
      for (const [n, mark] of endings(c, kana)) {
        const f = { w: st + kana.slice(0, n), read: read + kana.slice(0, n), base, t: !!t, rare: !!rare, mark, kind: c, kanji: s.every(D.isHan) ? s.length : 0 };
        const add = (L, g) => (found.get(L) || found.set(L, []).get(L)).push(g);
        add(s.length + n, f);
        // 食べ方 たべかた: "way of …"
        if (mark === "=" && n === kana.length && list[at] === "方" && !/[法向面程位]/.test(list[at + 1] || "")) add(s.length + n + 1, { ...f, w: f.w + "方", read: f.read + "かた", mark: "" });
      }
    }
  }
  for (const [L, all] of found) {
    // the ordinary verb before a rare one, a plain form before 書き, and
    // both before "can"
    const common = all.some((f) => !f.rare) ? all.filter((f) => !f.rare) : all;
    const best = ["", "=", "*"].find((m) => common.some((f) => f.mark === m));
    const fs = common.filter((f) => f.mark === best || HINTED.test(f.read));
    // 見に行く: one kanji alone is only taken for a verb there
    if (L < 2 && !/^に[行来いき]/.test(list.slice(i + L, i + L + 2).join(""))) continue;
    out.set(L, { w: fs[0].w, fs, bare: best === "=", rare: fs[0].rare, cost: fs[0].rare ? 0.15 : 0 });
  }
  return out;
}

/** Which verb a form is, when several are written the same way: by を (行う
 *  takes an object, 行く doesn't), by the words before it, else the commoner.
 *  `line` is the text before it, the last verb in it ended at `done`, and
 *  `joined` says it follows a verb's 〜ます form: 使い辛い づらい. */
function choose(m, line, done, joined) {
  let fs = m.fs;
  const from = Math.max(...[..."、。，．！？!?「」"].map((c) => line.lastIndexOf(c))) + 1;
  const all = line.slice(from), clause = line.slice(Math.max(from, done));      // since the last verb
  const hint = joined && fs.some((f) => /^(づら|がた)/.test(f.read)) ? ["", "", /^辛/.test(m.w) ? "づら" : "がた"] : BEFORE.find(([k, re, r]) => (k.test ? k.test(m.w) : m.w.startsWith(k)) && (!re || re.test(all)) && fs.some((f) => f.read.startsWith(r)));
  const first = (ok) => { fs = [...fs.filter(ok), ...fs.filter((f) => !ok(f))]; };
  if (/を/.test(clause) && fs.some((f) => f.t)) first((f) => f.t);
  if (/が$/.test(clause) && fs.some((f) => !f.t)) first((f) => !f.t);
  if (hint) first((f) => f.read.startsWith(hint[2]));
  fs = fs.filter((f, k) => (k === 0 && hint) || !HINTED.test(f.read));
  const reads = [...new Set(fs.map((f) => f.read))];
  return { w: m.w, reads, form: fs[0].base, of: Object.fromEntries(fs.map((f) => [f.read, f.base])),
    unclear: reads.length > 1 && !hint && EITHER.test(m.w) };
}

// ------------------------------------------------------ splitting a line --
/** Split a line into the words `word(i, L)` knows (it returns a word's data,
 *  or null): [[start, data, length]…]. Longest words are matched from the
 *  start and from the end; the split with fewer pieces wins, and the one from
 *  the end on a tie: 學科學 is 學 + 科學 (o̍h kho-ha̍k), not 學科 + 學. */
export function splitWords(n, word) {
  const fwd = [], bwd = [];
  for (let i = 0; i < n;) {
    let m = null;
    for (let L = Math.min(8, n - i); L >= 2 && !m; L--) { const p = word(i, L); if (p) m = [i, p, L]; }
    if (m) { fwd.push(m); i += m[2]; } else i++;
  }
  for (let j = n; j > 0;) {
    let m = null;
    for (let L = Math.min(8, j); L >= 2 && !m; L--) { const p = word(j - L, L); if (p) m = [j - L, p, L]; }
    if (m) { bwd.unshift(m); j = m[0]; } else j--;
  }
  const pieces = (ws) => ws.length + n - ws.reduce((s, [, , L]) => s + L, 0);
  return pieces(fwd) < pieces(bwd) ? fwd : bwd;
}

/** The same for Japanese with kana: the split that leaves the fewest kanji
 *  over, then the one with the fewest words. 電話した is 電話 + した, not
 *  電 + 話した. A kanji is left over sooner where it often joins a word: 犯罪 +
 *  数, not 犯 + 罪数. On a tie the last word is the longest. */
function splitJa(list, word, ents = []) {
  const joins = (k) => {
    const num = (x) => NUMERAL.test(list[x] || "");
    if (num(k)) return !num(k - 1) && !num(k + 1) && D.isHan(list[k + 1] || "") && !/[月日人]/.test(list[k + 1]) ? 2.6 : 0;      // 三 + 時間
    if (list[k] === "目" && list[k - 1] === "番") return 0;                                       // 三 + 番目
    const [, pre, suf] = ents[k]?.xp || [], han = (x) => D.isHan(list[x] || "");
    return Math.min(3, Math.max(han(k + 1) ? Math.log1p(BEFORE_WORD.has(list[k]) ? 99 : pre || 0) : 0, han(k - 1) ? Math.log1p(suf || 0) : 0)) * 0.8;
  };
  const inNumber = (i) => (NUMERAL.test(list[i - 1] || "") && NUMERAL.test(list[i] || "") ? 2 : 0);      // 十八 + 歳, not 十 + 八歳
  // 蜜蜂の巣 isn't 蜜 + 蜂の巣, 橋の上流 isn't 橋の上 + 流, 床一面 isn't the name 床一 + 面
  const cutsOff = (i, p, L) => !p.fs && (/の/.test(p.w || "") && [list[i - 1], list[i + L]].some((c) => D.isHan(c || "")) || p.name && NUMERAL.test(list[i + L - 1]) && D.isHan(list[i + L] || ""));
  const n = list.length, cost = [0], from = [null];
  for (let j = 1; j <= n; j++) {
    cost[j] = Infinity;
    for (let L = Math.min(20, j); L >= 1; L--) {
      const p = cost[j - L] + 1 < cost[j] && word(j - L, L), c = p && cost[j - L] + 1 + (p.cost || 0) + (cutsOff(j - L, p, L) ? 3 : 0) + inNumber(j - L);
      if (p && c < cost[j]) { cost[j] = c; from[j] = [j - L, p, L]; }
    }
    const skip = cost[j - 1] + (inNumber(j - 1) || inNumber(j) ? 7 : D.isHan(list[j - 1]) ? 10 - joins(j - 1) : 0.1);      // 7: 四十八 is read as a number
    if (skip < cost[j]) { cost[j] = skip; from[j] = null; }
  }
  const out = [];
  for (let j = n; j > 0;) if (from[j]) { out.unshift(from[j]); j = from[j][0]; } else j--;
  return out;
}

// put before any word: 各部屋 is 各 + 部屋, not 各部 + 屋
const BEFORE_WORD = new Set("各毎全約同両当某数何幾他");
// said one way after a name: 札幌駅 さっぽろえき
const NAME_TAIL = { 君: "くん", 駅: "えき", 市: "し", 区: "く", 県: "けん", 氏: "し", 様: "さま" };
const JA_NAME_MAX = 8;      // longer text without kana is Chinese, not a name
// written like a form that is commoner than the noun: 滑り すべり, not ぬめり
const FORM_FIRST = new Set(["滑り", "紛れ", "出掛け", "熟し"]);
// said with a voiced sound right after a noun: 予定通り よていどおり
const SUFFIX = { 通り: "どおり", 好き: "ずき", 作り: "づくり", 絡み: "がらみ" };
// kana that can come right after a noun. Others belong to its last kanji:
// 成人向け is 成人 + 向け, not the word 成人向 + け
const AFTER_NOUN = /^([はがをにのともでへやかねよさしだなどばごじちおあこそほわぜぞゆ]|す(?!ぎ)|ま(?![なずれせ])|ら(?![なずれせ])|せ(?=[ずよりぬねん]|ざる)|くらい|ください|くん|くれ|ぐらい|っぽ|って|つ[きい]|み[たなん]|た[ちだめら]|き[りっ]|い[たるまてなくらかつ]|け[どれん]|ず[つくっ]|んち|め[がち]|う[ちしえ]|てき|えば)/;
const COUNTED = /^[一二三四五六七八九十百千][個円頭品台本枚匹回度番階人年月日時分秒歳才週室窓石ヶケか]/;
const NUMERAL = /^[一二三四五六七八九十百千万億]$/;
const hasKana = (list) => list.some((c) => /[ぁ-ヿ]/.test(c));
/** Whether to look for Japanese names in this text. */
export const mayHaveNames = (list) => list.length <= JA_NAME_MAX || hasKana(list);

/** A line as Japanese reads it. A set of kanji is read as a word (今日 きょう,
 *  東京 とうきょう), so a word JMdict has is one cell with its own reading.
 *  Text in Chinese spelling is matched through each character's kanji
 *  spellings (學生 → 学生). `names` (D.jaNames) adds place names, surnames and
 *  people (藻岩 もいわ). Text without kana may be Chinese, so there names count
 *  only when words and names together account for every kanji. A verb or
 *  adjective is read in the form it is in (食べました), and one kanji by
 *  itself by what is around it (人 ひと, 3人 にん; ja-alone.js). A kanji in none
 *  of these shows its on'yomi and a kun'yomi: which applies isn't known. */
export function jaCells(list, ents, { overrides = null, base = "", names = null } = {}) {
  // 500, 300円, 三百人: just a number and what it counts is Japanese here too
  const n = list.length, kana = hasKana(list) || /^([0-9０-９][0-9０-９,，.．]*|[一二三四五六七八九十百千万億]{2,})\p{Script=Han}{0,2}[。！？!?]?$/u.test(list.join(""));
  const spelled = (i, L) => {
    let out = [""];
    for (let k = i; k < i + L; k++) {
      const next = [];
      for (const pre of out) for (const c of [list[k], ...Array.from(ents[k]?.jf || "")]) if (next.length < 32) next.push(pre + c);
      out = next;
    }
    return out;
  };
  const after = (at) => { let t = ""; for (let k = at; k < n && k < at + 4 && /[ぁ-ゖ]/.test(list[k]); k++) t += list[k]; return t; };
  const forms = new Map(), formsOf = (i) => forms.get(i) || forms.set(i, formsAt(list, ents, i)).get(i);
  // the word would take the kanji a verb starts with: 雨降 + れば
  const cuts = (i, L, name) => {
    const t = after(i + L), z = i + L - 1;
    return t && D.isHan(list[z]) && (name && t.startsWith("って") || !AFTER_NOUN.test(t)) && [...formsOf(z)].some(([l, f]) => l > 1 && !f.rare);
  };
  const listed = (i, L) => {
    const xj = ents[i]?.xj;
    if (!xj || L < 2 || L > 8) return null;
    const w = spelled(i, L).find((x) => Object.hasOwn(xj, x));
    if (!w) return null;
    // the greeting こんにちは; in a sentence it is 今日 きょう + は
    if (w === "今日は" && (i > 0 || !/^[。！!～〜]?$/.test(list[i + L] || ""))) return null;
    const joined = L === 2 && SUFFIX[w] && /[\p{Script=Han}ァ-ヶー]/u.test(list[i - 1] || "") && !/[超私僕君彼俺皆番今的]/.test(list[i - 1]) ? [SUFFIX[w]] : null;
    if (w === "臭い" && list[i - 1] === "の") return { w, reads: ["におい"], joined: true };      // ごみの臭い
    return { w, reads: joined || xj[w].split(","), joined, cost: cuts(i, L) ? 11 : 0 };
  };
  const form = (i, L) => {
    const f = formsOf(i).get(L);
    // 指示した is 指示 + した, not 指し示した
    if (!f || list[i - 1] === "お" && /^腹[をが]/.test(f.w)) return null;       // お腹 おなか, not はら
    if (f.fs[0].kind === "s" && f.fs[0].kanji > 1 && listed(i, f.fs[0].kanji)) return null;
    return /^語っ?て/.test(f.w) && /[ァ-ヶー]/.test(list[i - 1] || "") ? null : f;       // アラビア語って
  };
  const word = (i, L) => {
    if (/[0-9０-９]/.test(list[i])) return kana && L > 1 && L < 7 ? numberWord(list, i, L) : null;
    const d = listed(i, L), f = form(i, L);
    if (!d || !f || d.joined) return d || f;
    // both a word of its own and a form: 話し. The word wins (怒り いかり,
    // 初めて はじめて), unless it is only read so after another word (済み is
    // ずみ in 使用済み, else すみ) or isn't the usual one
    const same = f.fs.some((x) => d.reads.includes(x.read)), r = f.fs[0].read;
    const joined = d.reads[0] !== r && d.reads[0].normalize("NFD")[0] + d.reads[0].slice(1) === r;
    if (joined ? !/[\p{Script=Han}ァ-ヶー]/u.test(list[i - 1] || "") : FORM_FIRST.has(d.w)) return f;
    return same && !f.bare ? { ...f, more: d.reads } : d;
  };
  const name = (i, L) => {
    if (!names || L < 2 || L > JA_NAME_MAX || !D.isHan(list[i])) return null;
    if (n > L && list.slice(i, i + L).every((c) => NUMERAL.test(c))) return null;          // 二万, not the surname にま
    // 水の, 三頭: in a sentence, a noun and の, a number and what it counts
    if (L < n && (/[のはがをにともで]/.test(list[i + L - 1]) || kana && COUNTED.test(list.slice(i, i + 2).join("")))) return null;
    for (const w of spelled(i, L)) {
      const r = names(w), t = r.replace(/^[=?!]+/, "");
      if (t) return { w, reads: t.split(","), name: true, unclear: r.includes("?"), first: r.includes("!"), cost: kana ? (cuts(i, L, true) ? 11 : 0.5) : 0 };
    }
    return null;
  };
  // a run of kanji that is a person, or a name with a title or 駅, 市…:
  // 鈴木 + 一郎, 佐藤 + 氏. Looked for before anything else, as a listed name
  // can end in the middle (鈴木一)
  const surname = (i, L) => {
    const w = spelled(i, L).find((x) => names(x).startsWith("="));
    return w ? (names(w).length > 1 ? name(i, L) : word(i, L)) : null;
  };
  const given = (i, L) => {
    for (const mark of "*@") {
      const w = spelled(i, L).find((x) => names(mark + x)), r = w && names(mark + w);
      if (r) return { w, reads: r.replace(/^[!?]+/, "").split(","), name: true, given: mark === "@", unclear: r.includes("?") };
    }
    return null;
  };
  const person = (a, b) => {
    if (word(a, b - a) || name(a, b - a)) return [];
    const c = spelled(b - 1, 1).find((x) => NAME_TAIL[x]), tail = c ? [[b - 1, { w: c, reads: [NAME_TAIL[c]] }, 1]] : [];
    for (const end of c ? [b, b - 1] : [b]) {
      const rest = end < b ? tail : [];
      const alone = rest.length && end - a > 1 && (name(a, end - a) || surname(a, end - a));
      if (alone) return [[a, alone, end - a], ...rest];
      for (const L of [3, 2]) {
        const left = end - a - L, s = left > 0 && left < 4 && surname(a, L), g = s && given(a + L, left);
        if (g) return [[a, s, L], [a + L, g, left], ...rest];
      }
    }
    return [];
  };
  const full = (ws) => list.every((c, i) => !D.isHan(c) || ws.some(([s, , L]) => i >= s && i < s + L));
  const split = (look) => (kana || n <= JA_NAME_MAX ? splitJa(list, look, ents) : splitWords(n, look));
  let words = split(word);
  if (names) {
    const known = [];
    for (let a = 0; a < n; a++) {
      let b = a;
      while (b < n && D.isHan(list[b])) b++;
      if (b - a > 2) known.push(...person(a, b));
      a = Math.max(a, b);
    }
    const withKnown = (ws) => [...ws.filter(([i, , L]) => !known.some(([s, , l]) => i < s + l && s < i + L)), ...known].sort((x, y) => x[0] - y[0]);
    if (known.length || !full(words)) {
      let ws = withKnown(words);
      if (!full(ws)) ws = withKnown(split((i, L) => word(i, L) || name(i, L)));
      if (full(ws) || kana) words = ws;
    }
    // the whole of it is one name (高田馬場 たかだのばば, not 高田 + 馬場)
    const whole = words.length > 1 && n <= JA_NAME_MAX && name(0, n);
    if (whole && !whole.unclear) words = [[0, whole, n]];
    // both an ordinary word and a name: 平野 へいや, as a name ひらの
    words = words.map(([i, d, L]) => {
      const m = !d.name && !d.fs && L > 1 ? name(i, L) : null;
      if (!m) return [i, d, L];
      if (m.first && !m.unclear) return [i, { ...m, reads: [...new Set([...m.reads, ...d.reads])] }, L];
      const other = m.reads.filter((r) => !d.reads.includes(r));
      return [i, other.length ? { ...d, asName: other } : d, L];
    });
  }
  // a given name standing alone: 徹子, or 徹子さんは. Without kana only when it is
  // all there is, as other text may be Chinese
  if (names) {
    const runs = [];
    for (let a = 0; a < n; a++) {
      let b = a;
      while (b < n && D.isHan(list[b])) b++;
      if (b > a) runs.push([a, b]);
      a = Math.max(a, b);
    }
    const covered = (a, b) => Array.from({ length: b - a }, (_, k) => a + k).every((i) => words.some(([s, , L]) => i >= s && i < s + L));
    for (const [a, b] of runs) {
      if (b - a < 2 || b - a > 4 || (!kana && runs.length > 1) || /[ァ-ヶー]/.test((list[a - 1] || "") + (list[b] || ""))) continue;
      if (covered(a, b)) {                                     // also an ordinary word: 和子 わこ, 正義 せいぎ
        const at = words.findIndex(([s, d, L]) => s === a && L === b - a && !d.name && !d.fs);
        const r = at >= 0 ? names("@" + words[at][1].w) : "";
        if (!r) continue;
        const d = words[at][1], reads = r.replace(/^[!?]+/, "").split(",");
        words[at] = [a, r[0] === "!" ? { ...d, reads: [...new Set([...reads, ...d.reads])], name: true, given: true } : { ...d, asName: [...new Set([...(d.asName || []), ...reads.filter((x) => !d.reads.includes(x))])] }, b - a];
        continue;
      }
      for (const end of NAME_TAIL[list[b - 1]] ? [b, b - 1] : [b]) {
        const w = end - a > 1 && !(end === b && cuts(a, b - a, true)) && spelled(a, end - a).find((x) => names("@" + x)), r = w && names("@" + w);
        if (!r) continue;
        const tail = end < b ? [[b - 1, { w: list[b - 1], reads: [NAME_TAIL[list[b - 1]]] }, 1]] : [];
        words = [...words.filter(([s, , L]) => s + L <= a || s >= b), [a, { w, reads: r.replace(/^[!?]+/, "").split(","), name: true, given: true, unclear: r[0] === "?" }, end - a], ...tail].sort((x, y) => x[0] - y[0]);
        break;
      }
    }
  }
  // which verb, now that the words before it are known
  let done = 0, stemEnd = -1;
  words = words.map(([i, d, L]) => {
    const joined = stemEnd === i;
    if (L > 1 && !d.name && form(i, L)?.bare) stemEnd = i + L;
    if (!d.fs) return [i, d, L];
    const line = list.slice(0, i).join(""), m = choose(d, line, list.slice(0, done).join("").length, joined);
    done = i + L;
    return [i, { ...m, reads: [...new Set([...m.reads, ...(d.more || [])])] }, L];
  });
  const at = new Map(words.map(([i, d, L]) => [i, { ...d, L }]));
  const cells = [];
  // a kanji by itself: only in text with kana, as other text may be Chinese
  let unread = false;                                         // the one just before had no sure reading
  const alone = (i) => {
    const xs = ents[i]?.xs, p = list.slice(Math.max(0, i - 8), i).join(""), q = list.slice(i + 1, i + 9).join("");
    const next = D.isHan(list[i + 1] || "") ? (at.has(i + 1) ? "word" : "loose") : "";
    return kana ? readAlone(spelled(i, 1), xs, p, q, { loose: unread, next, noun: !/^[ぁ-ゖ]/.test(q) || AFTER_NOUN.test(q), count: ents[i + 1]?.xs?.["#"] }) : null;
  };
  // a number, in figures or kanji, and how it is read before what follows
  const number = (i) => {
    const text = list.slice(i, i + 24).join(""), run = (/^[0-9０-９]+([,，][0-9０-９]{3})*([.．][0-9０-９]+)?/.exec(text) || /^[一二三四五六七八九十百千万億]{2,}/.exec(text))?.[0];
    if (!run || /[0-9０-９A-Za-zＡ-Ｚａ-ｚ.．:：/／\-－−#＃一二三四五六七八九十百千万億]/.test(list[i - 1] || "") || /^[:：/／\-－−.．,，]?[0-9０-９]/.test(text.slice(run.length))) return null;
    const L = Array.from(run).length, own = /^[0-9０-９]/.test(run) ? run : kana ? kanjiValue(run) : null;
    // 八百屋, 二十日: a word that goes on after the number
    for (let k = i; k < i + L; k++) if (at.has(k) && k + at.get(k).L > i + L) return null;
    const t = own === null ? "" : readNumber(own, text.slice(run.length), ents[i + L]?.xs?.["#"]?.split(",")[0]);
    return t ? { t, L, w: run } : null;
  };
  for (let i = 0; i < list.length;) {
    const num = !overrides?.get(`${base}${i}`) && number(i);
    if (num) {
      const han = D.isHan(list[i]);
      cells.push({ ch: num.w, r: { t: num.t, e: "" }, han, pos: `${base}${i}`, how: "word", known: true, num: true, word: { spelling: num.w, also: [], looked: !!names } });
      i += num.L;
      unread = false;
      continue;
    }
    const m = at.get(i), ch = list[i], pos = `${base}${i}`;
    if (m) {
      const k = m.unclear ? 2 : 1;                            // no usual reading: show two
      cells.push({ ch: list.slice(i, i + m.L).join(""), r: { t: m.reads.slice(0, k).join("／"), e: "" }, han: true, pos, how: "word", known: true,
        word: { spelling: m.w, also: m.reads.slice(k), name: m.name, given: m.given, unclear: m.unclear, asName: m.asName, looked: !!names, form: m.form, of: m.of } });
      i += m.L;
      unread = false;
      continue;
    }
    const e = ents[i], rs = e?.v?.[D.colIdx("Japanese")] || [];
    // the kun'yomi: the first one on the character's own list, which is in
    // order of use (見 みる), that Wiktionary also has; its list is alphabetical
    const on = rs.find((r) => isKata(r.t)), kuns = rs.filter((r) => !isKata(r.t)).map((r) => r.t), att = e?.jt?.k;
    const kun = (att && (kuns.find((k) => att.includes(k)) || att[0])) || kuns[0] || "";
    let r = on ? { ...on } : kun ? { t: kun } : null;
    const o = overrides?.get(pos), a = !o && D.isHan(ch) && alone(i);
    if (o) r = { t: o };
    if (a) r = { t: a.reads.slice(0, a.unclear ? 2 : 1).join("／") };
    unread = D.isHan(ch) && !o && !a;
    cells.push({ ch, r, han: D.isHan(ch), pos, poly: a ? a.unclear || a.reads.length > 1 : !o && rs.length > 1, how: o ? "picked" : "", known: !!e,
      kun: !o && !a && on ? kun.replace(/[.\-]/g, "") : "", kana: true, looked: !!names,
      alone: a ? { also: a.reads.slice(a.unclear ? 2 : 1), unclear: a.unclear, number: a.number } : null });
    i++;
  }
  return kana || n <= JA_NAME_MAX ? readWhole(cells, list, ents, { kana, base, spelled }) : cells;
}

/** Kanji beside each other that no dictionary has as a word (徹底 + 度), read
 *  together from how each is read in other compounds. The words among them
 *  keep their own reading. */
function readWhole(cells, list, ents, { kana, base, spelled }) {
  const rules = D.jaPartRules?.();
  if (!rules) return cells;
  const out = [];
  let i = 0;                                                    // where the cell starts in the text
  const kanji = (c) => c.han && Array.from(c.ch).every((x) => D.isHan(x) || x === "々");
  const loose = (c) => !c.word && !c.alone && c.how !== "picked";
  for (let a = 0; a < cells.length;) {
    let b = a, len = 0;
    while (b < cells.length && kanji(cells[b])) len += Array.from(cells[b++].ch).length;
    if (b === a) { i += Array.from(cells[a].ch).length; out.push(cells[a++]); continue; }
    const run = cells.slice(a, b), from = i, next = list.slice(i + len, i + len + 4).join("");
    a = b;
    i += len;
    // 大忙しい: the last kanji goes on in kana
    const cut = /^[ぁ-ゖ]/.test(next) && !AFTER_NOUN.test(next) && !/^[やもかよねさ]/.test(next);
    if (len < 2 || !run.some(loose) || cut && loose(run.at(-1))) { out.push(...run); continue; }
    const open = run.map(loose);
    let at = from;
    const slots = run.map((c, k) => {
      const p = at;
      at += Array.from(c.ch).length;
      if (!open[k]) return { read: hiraOf(c.r.t.split("／")[0]) };
      const xp = ents[p]?.xp?.[0];
      return { parts: xp, first: p === from && !/[ァ-ヶー]/.test(list[p - 1] || ""), last: k === run.length - 1 };
    });
    if (slots.some((s) => s.read === "" || !s.read && !s.parts)) { out.push(...run); continue; }
    const best = readParts(slots, rules);
    for (let k = 0; k < run.length;) {
      if (!open[k]) { out.push(run[k++]); continue; }
      let e = k;
      while (e < run.length && open[e]) e++;
      const by = new Map();
      for (const x of best) { const t = x.parts.slice(k, e).join(""); by.set(t, (by.get(t) || 0) + x.p); }
      const rs = [...by].sort((x, y) => y[1] - x[1]), unclear = rs.length > 1 && rs[0][1] < 1.5 * rs[1][1];
      const ch = run.slice(k, e).map((c) => c.ch).join("");
      out.push({ ch, r: { t: rs.slice(0, unclear ? 2 : 1).map((x) => x[0]).join("／"), e: "" }, han: true, pos: run[k].pos, how: "word", known: true,
        word: { spelling: ch, also: rs.slice(unclear ? 2 : 1, 3).filter((x) => x[1] > 0.15).map((x) => x[0]), unclear, guess: true, looked: run[k].looked } });
      k = e;
    }
  }
  return out;
}
const hiraOf = (s) => s.replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 96));
