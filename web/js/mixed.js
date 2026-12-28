// Korean in mixed script: 나는 내일 도서관에 간다 → 나는 來日 圖書館에 간다;
// and Vietnamese in Hán tự and chữ Nôm: ngày mai tôi đi → 𣈜𣈕 碎 𠫾.
// Tables come from hanzihub/mixed_script.py. A word is written in hanja only
// when the dictionary has it and, where several words share the spelling
// (의사 醫師 "doctor" / 意思 "intention"), when the other languages of the same
// sentence say which. Otherwise it stays in hangul, with the choices listed.
import { stem } from "./dict.js";

// ---------------------------------------------------------------- syllables --
const isSyl = (c) => c >= "가" && c <= "힣";
const split = (c) => { const n = c.charCodeAt(0) - 0xac00; return [Math.floor(n / 588), Math.floor((n % 588) / 28), n % 28]; };
const join = (i, v, f) => String.fromCharCode(0xac00 + i * 588 + v * 28 + f);
const FIN = { "": 0, ㄱ: 1, ㄴ: 4, ㄷ: 7, ㄹ: 8, ㅁ: 16, ㅂ: 17, ㅅ: 19, ㅆ: 20, ㅎ: 27 };
const V = { ㅏ: 0, ㅐ: 1, ㅓ: 4, ㅔ: 5, ㅕ: 6, ㅗ: 8, ㅘ: 9, ㅙ: 10, ㅚ: 11, ㅜ: 13, ㅝ: 14, ㅡ: 18, ㅣ: 20 };
const last = (s) => s[s.length - 1];
const coda = (s) => (isSyl(last(s)) ? split(last(s))[2] : -1);
const swapLast = (s, fn) => { const [i, v, f] = split(last(s)); return s.slice(0, -1) + join(...fn(i, v, f)); };

// ---------------------------------------------------------------- particles --
// after a noun: any run of these, the first agreeing with its last sound
const JOSA = ["이", "가", "은", "는", "을", "를", "의", "에", "에서", "에게", "에게서", "한테", "한테서", "께", "께서", "와", "과", "랑", "이랑", "하고",
  "로", "으로", "로서", "으로서", "로써", "으로써", "로부터", "으로부터", "부터", "까지", "만", "도", "뿐", "밖에", "조차", "마저", "마다", "처럼", "같이", "보다",
  "만큼", "대로", "들", "님", "나", "이나", "라도", "이라도", "든지", "이든지", "야", "요", "이요", "란", "이란", "라는", "이라는", "라고", "이라고", "에는", "에도", "에만", "에서는", "에서도",
  "치고", "커녕", "짜리", "마냥", "이니", "끼리", "답게", "만의", "만이", "만을", "만은", "만에", "이며", "며", "이고", "고", "째", "씩", "쯤", "여", "이여", "야말로", "이야말로"];
const FINAL_ONLY = { 이: 1, 은: 1, 을: 1, 과: 1, 이랑: 1, 으로: 1, 으로서: 1, 으로써: 1, 으로부터: 1, 이나: 1, 이라도: 1, 이란: 1, 이라는: 1, 이라고: 1, 이며: 1, 이고: 1, 가: 0, 는: 0, 를: 0, 와: 0, 랑: 0, 나: 0, 라도: 0, 란: 0, 라는: 0, 라고: 0, 며: 0 };
const JOSA_SET = new Set(JOSA);
const CLOSED = /^(이|가|은|는|을|를|의|와|과|도|나|이나)$/;      // nothing follows these: 역사가다 isn't 역사 + 가 + 다
function josaOK(noun, rest, depth = 0) {
  if (!rest) return true;
  if (depth && CLOSED.test(noun)) return false;
  const c = coda(noun);
  // 이다 "to be": 학생입니다, 의사였다 (이 drops only after a vowel)
  if (conjugates("이", rest) || /^(이에요|예요|이여서|여서)/.test(rest) || (c <= 0 && conjugates("이", "이" + rest))) return true;
  if (depth > 3) return false;
  for (let n = Math.min(4, rest.length); n > 0; n--) {
    const j = rest.slice(0, n);
    if (!JOSA_SET.has(j)) continue;
    const need = FINAL_ONLY[j];
    // 로 also follows ㄹ (서울로)
    if (need === 1 && (c === 0 || (j.startsWith("으로") && c === FIN.ㄹ))) continue;
    if (need === 0 && c > 0) continue;
    if (/^로/.test(j) && c > 0 && c !== FIN.ㄹ) continue;
    if (josaOK(j, rest.slice(n), depth + 1)) return true;
  }
  return false;
}

// ------------------------------------------------------------------ endings --
const PRE = "(?:으?시|으?셨|었|았|였|겠|더)*";
const NOMINAL = "(?:기|음|는지|은지|을지|던지|는가|은가|던가|을까|냐|느냐)";       // these take particles: 가는지를
const END = `(?:다|고|고서|고는|고도|고요|고자|고만|지|지만|지는|지도|지를|지요|죠|게|게요|게는|게도|게끔|도록|거나|거든|거든요|거늘|자|자고|자마자|자면|네|네요|군|군요|구나|는|는데|는데도|는데요|는다|는다고|는다는|는다면|느라|느라고|은|은데|은데도|은데요|은들|을|을까요|을게|을게요|을래|을래요|을수록|을뿐더러|던|던데|던데요|든|든지|으면|으면서|으며|으니|으니까|으려|으려고|으려는|으려면|으러|으나|으므로|으라|으라고|으라는|면|면서|면서도|면은|며|니|니까|려|려고|려는|려면|려던|러|나|나요|므로|라|라고|라고요|라는|라서|라면|라도|소|오|세요|으세요|십시오|으십시오|습니다|습니다만|습니까|어|어요|어서|어도|어야|어야만|어라|었|아|아요|아서|아도|아야|아야만|아라|여|여요|여서|여도|여야|여야만|요|서|도|야|야지|야만|다가|다가도|다는|다고|다고요|다며|다면|다면서|다니|답니다|읍시다|느니|길래|기에|기로|건|데|지마는|듯|듯이|듯한|자는|냐고|니다|시오|더라|더라고|더라고요|잖아|잖아요|는구나|는걸|는걸요|을걸|을걸요|${NOMINAL})`;
const ENDING = new RegExp(`^${PRE}${END}?$`), NOMINALS = new RegExp(`^(${PRE}${NOMINAL})(.+)$`);
const HON = /^(신|실|심|십니다|십니까|신다|신다고|신다면|신다는|신데|신데요|신지|신가요|실까요|실지|셔|셔서|셔요|셔도|셔야|시죠|시지요)$/;
// what somebody says or suggests: 결혼한대, 도착했대요, 운동하재. Only where no noun
// looks the same: 시대, 군대 and 존재 aren't verbs.
const SAYS = /^(대|대요|댔어|댔어요)$/, URGES = /^(재|재요|냬|냬요)$/;
const endingOK = (r) => {
  if (/^(었|았|였|겠)/.test(r) && SAYS.test(r.slice(1))) return true;
  if (r === "" || ENDING.test(r) || HON.test(r)) return true;
  const m = NOMINALS.exec(r);
  return !!m && josaOK(m[1], m[2], 2);
};
// what can follow a stem that has taken ㄴ ㄹ ㅁ ㅂ: 간다, 갈까, 감을, 갑니다
const FUSED_REST = /^(데|데도|데요|지|지도|지를|지가|지는|다|다고|다는|다면|다며|다면서|다니|가|가요|가를|까|까요|게|게요|래|래요|수록|뿐더러|니다|니다만|니까|시다|들|을|이|은|과|도|에|답니다|걸|걸요|다더라|다니까)?$/;
const FUSED = { test: (r) => FUSED_REST.test(r) };

/** Every way ``w`` can start with the verb stem ``s``: is the rest an ending? */
function conjugates(s, w) {
  if (!s || w.length < s.length) return false;
  const n = s.length, head = w.slice(0, n), rest = w.slice(n), c = coda(s);
  if (head.slice(0, -1) !== s.slice(0, -1)) return false;
  const [i, v, f] = split(last(s)), [i2, v2, f2] = split(last(head));
  if (head === s) {
    if (last(s) === "하" && /^(았|었|아|어)/.test(rest)) return false;
    if (last(s) === "하" && n > 1 && URGES.test(rest)) return true;
    // ㄷ- and ㅂ-irregulars keep their consonant only before a consonant
    return rest !== "" && endingOK(rest) && !(c > 0 && /^[면며니려러나ㄴ]/.test(rest) && c !== FIN.ㄹ);
  }
  if (last(s) === "시" && last(head) === "세") return /^요/.test(rest);       // 계시 → 계세요
  if (i2 !== i) return false;
  if (f === 0) {
    if (v2 === v && [FIN.ㄴ, FIN.ㄹ, FIN.ㅁ, FIN.ㅂ].includes(f2)) return FUSED.test(rest) || f2 === FIN.ㄴ && last(s) === "하" && n > 1 && SAYS.test(rest);
    const past = f2 === FIN.ㅆ, bare = f2 === 0;
    if (past || bare) {
      const ok = past ? (endingOK(rest) || SAYS.test(rest)) && rest !== "" : endingOK(rest) || /^(서|도|야|요|라|줘|주)/.test(rest);
      const to = { [V.ㅏ]: [V.ㅏ, V.ㅐ], [V.ㅓ]: [V.ㅓ], [V.ㅐ]: [V.ㅐ], [V.ㅔ]: [V.ㅔ], [V.ㅕ]: [V.ㅕ], [V.ㅗ]: [V.ㅘ], [V.ㅜ]: [V.ㅝ, V.ㅓ], [V.ㅣ]: [V.ㅕ], [V.ㅡ]: [V.ㅓ, V.ㅏ], [V.ㅚ]: [V.ㅙ] }[v] || [];
      if (to.includes(v2) && (v2 !== V.ㅐ || v === V.ㅐ || last(s) === "하")) return ok;
    }
    return false;
  }
  if (f === FIN.ㄹ && v2 === v) {          // 만들 → 만든, 만듭니다, 만드는
    if ([FIN.ㄴ, FIN.ㅁ, FIN.ㅂ].includes(f2)) return FUSED.test(rest);
    return f2 === 0 && /^(는|니|세|시|신|십|네|오|셨)/.test(rest);
  }
  if (f === FIN.ㅎ && v2 === v && [0, FIN.ㄴ, FIN.ㄹ].includes(f2)) return FUSED.test(rest) || endingOK(rest);
  if (f === FIN.ㅅ && v2 === v && f2 === 0) return /^(아|어|은|을|으|았|었)/.test(rest);
  if (f === FIN.ㄷ && v2 === v && f2 === FIN.ㄹ) return /^(아|어|은|을|으|았|었)/.test(rest);
  if (f === FIN.ㅂ && v2 === v && f2 === 0) return /^(우|워|웠|와|왔|운|울|움)/.test(rest);
  return false;
}
/** 흐르 → 흘러, 빠르 → 빨랐 */
function reu(s, w) {
  if (last(s) !== "르" || s.length < 2) return false;
  const st = swapLast(s.slice(0, -1), (i, v) => [i, v, FIN.ㄹ]);
  return w.startsWith(st) && /^[라러랐렀]/.test(w.slice(st.length));
}

// ----------------------------------------------------------------- counters --
const COUNTERS = { 년: "年", 월: "月", 일: "日", 시: "時", 분: "分", 초: "秒", 명: "名", 번: "番", 층: "層", 세: "歲", 주: "週", 개월: "個月", 주일: "週日", 도: "度", 회: "回", 권: "卷", 호: "號", 대: "臺", 인: "人", 원: "", 개: "個", 시간: "時間", 세기: "世紀", 년대: "年代", 학년: "學年", 월달: "月달", 번째: "番째", 년간: "年間", 일간: "日間", 주간: "週間" };

// ------------------------------------------------------------------ reading --
/** Tables as sets, once. */
export function prepare(T) {
  if (T.ready) return T;
  T.native = new Set(T.n.split(" ")); T.nstem = new Set(T.s.split(" ")); T.rare = new Set(T.r.split(" "));
  // stems by first syllable (without its final): conjugation changes the end
  T.by = new Map();
  const add = (s, form) => { const [i, v] = split(s[0]); const k = s.length > 1 ? s[0] : `${i}`; if (!T.by.has(k)) T.by.set(k, []); T.by.get(k).push([s, form]); };
  for (const s of T.nstem) if (isSyl(s[0])) add(s, "");
  for (const [s, f] of Object.entries(T.v)) if (isSyl(s[0])) add(s, f);
  T.ready = true;
  return T;
}

/** The ways to read one hangul word: ``[{ base, kind, form, rest }]``. ``form``
 *  is its hanja, "" for native, or the list when several words share it. */
export function analyses(w, T) {
  const out = [];
  for (let n = w.length; n > 0; n--) {
    const base = w.slice(0, n), rest = w.slice(n);
    const f = T.w[base];
    if ((f !== undefined || T.native.has(base)) && josaOK(base, rest)) out.push({ base, kind: "n", form: f ?? "", rest });
  }
  const seen = new Set();
  const keys = [w[0], `${split(w[0])[0]}`];
  for (const k of keys) for (const [s, form] of T.by.get(k) || []) {
    if (seen.has(s) || !(conjugates(s, w) || reu(s, w))) continue;
    seen.add(s); out.push({ base: s, kind: "v", form, rest: w.slice(s.length) });
  }
  return out;
}

/** Two dictionary nouns written together: 의사결정 → 의사 + 결정. */
function compound(w, T) {
  for (let n = w.length - 2; n >= 2; n--) {
    const a = w.slice(0, n), f = T.w[a];
    if (f === undefined && !T.native.has(a)) continue;
    for (let m = w.length; m >= n + 2; m--) {
      const b = w.slice(n, m), g = T.w[b];
      if ((g !== undefined || T.native.has(b)) && josaOK(b, w.slice(m))) return [[a, f ?? ""], [b, g ?? ""], w.slice(m)];
    }
  }
  return null;
}

// ------------------------------------------------------------------ choosing --
const HAN = /\p{Script=Han}/u;
const words = (s) => (s.toLowerCase().match(/[a-z]{3,}/g) || []);
/** A word and what it may be a form of: colds → cold, tried → try. */
const forms = (w) => [w, stem(w), w.replace(/s$/, ""), w.replace(/es$/, ""), w.replace(/ies$|ied$/, "y"), w.replace(/ed$|ing$|er$/, ""), w.replace(/ed$|ing$/, "e")]
  .filter((x) => x.length > 2);
const said = (w, H) => forms(w).some((f) => H.en.has(f));
/** What the sentence says in other languages: English word stems, and hanzi. */
export function hints({ en = "", han = "", same = (c) => [c] } = {}) {
  return { en: new Set(words(en).flatMap(forms)), han: new Set([...han].filter((c) => HAN.test(c)).flatMap(same)) };
}
/** How well a word fits the other languages: a gloss word counts most, a
 *  character it shares with the Chinese or Japanese sentence likewise. */
function score(form, means, H) {
  const [g, d = ""] = (means || "").split("|");
  let s = 0;
  for (const w of g.trim().split(" ")) if (w && said(w, H)) s += 3;
  for (const w of d.trim().split(" ")) if (w && said(w, H)) s += 1;
  for (const c of form) if (H.han.has(c)) s += 3;
  return s;
}
/** Of ``[{ form, means, lv }]``, the one the sentence's other languages point
 *  to; else, as a guess, the one beginners learn when the rest are far rarer. */
export function choose(list, H) {
  const rs = list.map((x) => ({ ...x, s: score(x.form, x.means, H) })).sort((a, b) => b.s - a.s || a.lv - b.lv);
  if (rs[0].s >= 3 && rs[0].s >= rs[1].s + 2) return { pick: rs[0], options: rs };
  // both mean what the sentence says (授業, 受業 "lesson"): the one listed first
  if (rs[0].s >= 3 && rs[0].s === rs[1].s) { const a = list.findIndex((x) => x.form === rs[0].form), b = list.findIndex((x) => x.form === rs[1].form); return { pick: a < b ? rs[0] : rs[1], options: rs, guess: true }; }
  const by = [...rs].sort((a, b) => a.lv - b.lv);
  if (by[0].form === "" && by[0].lv < by[1].lv && rs[0].s < 3) return { pick: by[0], options: rs };   // stays in hangul
  if (by[0].lv <= 2 && by[1].lv >= by[0].lv + 2 && by[0].s >= rs[0].s - 1) return { pick: by[0], options: rs, guess: true };
  return { pick: null, options: rs };
}

/** The part of ``w`` that hanja writes: 운동해 (運動하) → 運動 over 운동. */
function written(w, base, form) {
  let k = -1;
  for (let i = 0; i < form.length; i++) if (HAN.test(form[i])) k = i;
  return k >= 0 && w.slice(0, k + 1) === base.slice(0, k + 1) ? form.slice(0, k + 1) : "";
}
const piece = (w, form, more = {}) => [{ t: w, form, ...more }];

const listOf = (f, base, T, kind) => (Array.isArray(f) ? f.map(([form, means, lv]) => ({ form, means, lv }))
  : [{ form: f, means: (kind === "v" ? T.k : T.m)[base]?.[0] || "", lv: (kind === "v" ? T.k : T.m)[base]?.[1] ?? 9 }]);

// ------------------------------------------------------ words read in place --
const SINO = { 일: "一", 이: "二", 삼: "三", 사: "四", 오: "五", 육: "六", 칠: "七", 팔: "八", 구: "九", 십: "十", 백: "百", 천: "千", 만: "萬", 억: "億" };
const SINO_NUM = /^(?!(?:오이|구이|이만)$)[일이삼사오육칠팔구십백천만억]+$/;
const HOW_MANY = /^(한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|스무|몇|몇몇|여러|수십|수백|서너|매|열두|열한|하루에|첫)$/;
const NATIVE_COUNT = { 번: "番", 번째: "番째", 명: "名", 개: "個", 시: "時", 시간: "時間", 장: "張", 권: "卷", 대: "臺", 층: "層", 잔: "盞", 병: "甁", 주: "週", 분: "" };
// (오백 주세요: "give me", not weeks)
const counter = (w, table) => /^주[세시십실셔]/.test(w) ? undefined : [3, 2, 1].map((n) => w.slice(0, n)).find((x) => x in table && josaOK(x, w.slice(x.length)));
/** Small words whose neighbours decide: 할 수 있다 (native), 2년 전 (前). */
function inPlace(w, prev, next, T, H) {
  const c0 = prev ? coda(prev) : -1, one = w[0], r = w.slice(1);
  if (SINO_NUM.test(w) && next && counter(next, COUNTERS) && !HOW_MANY.test(w) && !(w === "이" || w === "만" || w === "일")) return piece(w, [...w].map((c) => SINO[c]).join(""));
  if ((w === "일" || w === "이") && /^(년|월|개월|분|초|세기|층|학년)/.test(next)) return piece(w, SINO[w]);
  if (SINO_NUM.test(prev) && (prev !== "이" && prev !== "만" || /^(년|월|개월|분|초|세기|층|학년)/.test(w))) { const c = counter(w, COUNTERS); if (c && COUNTERS[c]) return piece(w, COUNTERS[c]); }
  if (HOW_MANY.test(prev)) { const c = counter(w, NATIVE_COUNT); if (c && NATIVE_COUNT[c]) return piece(w, NATIVE_COUNT[c]); }
  if (one === "수" && c0 === FIN.ㄹ && josaOK("수", r)) return piece(w, "");
  if (one === "중" && prev && josaOK("중", r) && (/는$/.test(prev) || T.w[prev] || T.native.has(prev))) return piece(w, "中");
  if (one === "전" && josaOK("전", r)) {
    if (/(기|간|년|월|일|주|주일|시간|분|달|며칠|얼마|오래|한참|훨씬|조금|직|바로)$/.test(prev)) return piece(w, "前");
    if (!r && /^(세계|국민|인류|직원|국가|과목|세대|지역|재산|과정)/.test(next)) return piece(w, "全");
    if (/^(에|에는|에도|부터|까지)$/.test(r)) return piece(w, "前");
  }
  if (w === "가장") return piece(w, "");                             // "most"; 家長 takes a particle
  if (/^거(야|예요|에요|지|지요|죠|고|니까|면|든|라고|라면|였어|였어요|냐|니|잖아|잖아요)$/.test(w) || /^거래요?$/.test(w) && c0 === FIN.ㄹ && !T.w[prev]) return piece(w, "");   // 할 거야 "going to", not 去夜
  if (/^이래요?$/.test(w) && (!prev || /^(왜|자꾸|너|얘|쟤)$/.test(prev))) return piece(w, "");   // 왜 이래? "like this", not 以來
  if (/^(온|한|난)대요?$/.test(w) && !next) return piece(w, "");      // 못 온대 "they say"; 溫帶 has words after it
  if (one === "사" && josaOK("사", r) && !SINO_NUM.test(prev) && !SINO_NUM.test(next) && !analyses(w, T).some((a) => a.kind === "n" && a.base.length > 1)) return piece(w, "");   // 안 사 "buy"; four comes with other numbers or a counter
  if (/^자신/.test(w) && josaOK("자신", w.slice(2))) return piece(w, said("confident", H) || said("confidence", H) || /^(있|없|만만|넘)/.test(next) ? "自信" : "自身");
  if (/^(다음|지난|이번|저번)주/.test(w) && josaOK("주", w.slice(3))) return [{ t: w.slice(0, 2), form: "" }, ...piece(w.slice(2), "週")];
  if (/^위(해|하|한|함)/.test(w) && /[을를기]$/.test(prev)) return piece(w, "爲");
  if (/^대(해|하|한)/.test(w) && /에$/.test(prev)) return piece(w, "對");
  if (/^의(해|하|한)/.test(w) && /에$/.test(prev)) return piece(w, "依");
  if (/^인(해|하|한)/.test(w) && /로$/.test(prev)) return piece(w, "因");
  if (/^통(해|하|한)/.test(w) && /[을를]$/.test(prev)) return piece(w, "通");
  if (/^이상/.test(w) && (prev === "더" || /\d$|[십백천만년명개번]$/.test(prev)) && josaOK("이상", w.slice(2))) return piece(w, "以上");
  return null;
}

/** Read one word (no spaces, hangul only). Returns pieces ``[{ t, form,
 *  base, options, guess, open }]``: ``form`` is written for the first syllables
 *  of ``t`` (운동해: 運動 + 해), ``base`` is the dictionary's word, ``open``
 *  marks a word that could be several and is left in hangul. */
function readWord(w, T, H, prev, next) {
  const placed = inPlace(w, prev, next, T, H);
  if (placed) return placed;
  const as = analyses(w, T);
  if (!as.length) {
    // 오백 五百, 삼천에 三千 + 에, 오백이 五百 + 이
    const num = /^(?:[이삼사오육칠팔구]?[십백천]|[일이삼사오육칠팔구](?=[만억]|$)|[만억])+/.exec(w)?.[0];
    for (let n = (num?.length || 0) - (/[십백천만억]이$/.test(num || "") && num === w ? 1 : 0); n > 1; n--) if (/[십백천만억]/.test(w.slice(0, n)) && !(n < w.length && w[n - 1] === "만") && (n === w.length || josaOK(w.slice(0, n), w.slice(n)))) return piece(w, [...w.slice(0, n)].map((x) => SINO[x]).join(""));
    const two = w.length >= 4 && compound(w, T);
    if (!two) {                                 // 세명이, 만명이다
      const m = /^(한|두|세|네|다섯|여섯|일곱|여덟|아홉|열|몇|여러|스무)(.+)$/.exec(w), c = m && counter(m[2], NATIVE_COUNT);
      if (c && NATIVE_COUNT[c]) return [{ t: m[1], form: "" }, ...piece(m[2], NATIVE_COUNT[c])];
      const n = /^([일이삼사오육칠팔구십백천만억]+)(.+)$/.exec(w), d = n && counter(n[2], COUNTERS);
      if (d && COUNTERS[d]) return [...piece(n[1], [...n[1]].map((x) => SINO[x]).join("")), ...piece(n[2], COUNTERS[d])];
      return [{ t: w, form: "", unknown: true }];
    }
    const part = ([t, f]) => settle(t, listOf(f, t, T, "n").map((x) => ({ ...x, base: t, kind: "n" })), H);
    return [...part(two[0]), ...part(two[1]), ...(two[2] ? [{ t: two[2], form: "" }] : [])];
  }
  const nouns = as.filter((a) => a.kind === "n"), verbs = as.filter((a) => a.kind === "v");
  const N = nouns[0], short = N && T.rare.has(N.base) && nouns.find((a) => a.base === N.base.slice(0, -1));
  const V1 = Math.max(0, ...verbs.map((a) => a.base.length)), nLen = N ? N.base.length : 0;
  // 나의 isn't 儺儀; 지구의 is 地球 + 의 rather than 地球儀, unless only that fits
  const best = (a) => Math.max(...listOf(a.form, a.base, T, "n").map((x) => score(x.form, x.means, H)));
  const odd = short && (best(N) < 3 || best(N) <= best(short));
  const take = [odd ? null : N, short, ...verbs.filter((a) => a.base.length === V1 && (V1 >= nLen - 1 || nLen <= 2))].filter(Boolean);
  const cands = take.flatMap((a) => listOf(a.form, a.base, T, a.kind).map((x) => ({ ...x, base: a.base, kind: a.kind })));
  return settle(w, cands, H);
}
function settle(w, cands, H) {
  // readings that come out the same are one: 工夫 + 하다, 工夫하다
  const by = new Map();
  for (const c of cands) {
    const f = written(w, c.base, c.form), o = by.get(f);
    if (!o) by.set(f, { ...c, form: f });
    else { o.lv = Math.min(o.lv, c.lv); if (c.means && c.means !== o.means) o.means = `${c.means.split("|")[0]} ${o.means}`; }
  }
  const word = (c) => c.base + (c.kind === "v" ? "다" : "");
  if (by.size === 1) { const [f, c] = [...by][0]; return piece(w, f, { base: word(c) }); }
  const r = choose([...by.values()], H);
  const options = r.options.map((c) => ({ form: c.form, means: c.means, base: word(c) }));
  if (r.pick) return piece(w, r.pick.form, { base: word(r.pick), options, ...(r.guess ? { guess: true } : {}) });
  // one syllable that could be a native word is nearly always that one
  if (by.has("") && Math.max(...[...by.keys()].map((f) => f.length)) === 1) return piece(w, "", { options });
  return [{ t: w, form: "", options, open: true }];
}

/** A Korean sentence as pieces: ``[{ t, form, options, guess, open }]``;
 *  anything that isn't hangul comes through as it is. */
export function mixKorean(text, T, H = hints()) {
  prepare(T);
  const out = [], toks = [...text.matchAll(/[가-힣]+|[^가-힣]+/g)].map((m) => m[0]);
  toks.forEach((w, i) => {
    if (!isSyl(w[0])) { out.push({ t: w, form: "" }); return; }
    const gap = toks[i - 1] || "", prev = gap.trim() ? gap.trim() : toks[i - 2] || "";
    if (/\d\s?$/.test(gap)) {
      const c = counter(w, COUNTERS);
      if (c) { out.push(...piece(w, COUNTERS[c])); return; }
    }
    out.push(...readWord(w, T, H, prev, /^\s*$/.test(toks[i + 1] ?? "x") ? toks[i + 2] || "" : ""));
  });
  return out;
}

// -------------------------------------------------------------- Vietnamese --
const TONE = { "\u0300": "2", "\u0301": "5", "\u0303": "4", "\u0309": "3", "\u0323": "6" };
/** A syllable with its tone as a number, so hoà and hòa, lý and lí match:
 *  the same as vi_key in hanzihub/mixed_script.py. */
export function viKey(s) {
  let tone = "1", base = "";
  for (const c of s.toLowerCase().normalize("NFD")) if (TONE[c]) tone = TONE[c]; else base += c;
  base = base.normalize("NFC");
  if (base.length > 1) base = base.replace(/([^aeiouy])y$/, "$1i");
  return base + tone;
}
const YEAR = /^(nay|ngoái|sau|trước|tới|qua|học|mới|đó|này|kia|ấy|nào)$/;

/** A Vietnamese sentence as pieces ``[{ t, form, src, options, guess, open }]``:
 *  words the dictionary has, longest first, in Hán tự or Nôm. */
export function mixVietnamese(text, T, H = hints()) {
  const toks = text.normalize("NFC").match(/\p{L}+|[^\p{L}]+/gu) || [], out = [];
  const isWord = (t) => t !== undefined && /\p{L}/u.test(t);
  for (let i = 0; i < toks.length;) {
    if (!isWord(toks[i])) { out.push({ t: toks[i], form: "" }); i++; continue; }
    const syl = [viKey(toks[i])];
    // syllables of one word have only a space between them
    for (let j = i + 1; syl.length < 6 && toks[j] === " " && isWord(toks[j + 1]); j += 2) syl.push(viKey(toks[j + 1]));
    let n = syl.length, row;
    for (; n > 0; n--) {
      row = T.w[syl.slice(0, n).join(" ")];
      if (row && (n === 1 || (Array.isArray(row[0]) ? row.some((r) => r[0]) : row[0]))) break;
    }
    if (!n) { out.push({ t: toks[i], form: "", unknown: true }); i++; continue; }
    // 8 giờ | tối, tối | ngày 3: a time and a date, not one word
    if (n === 2 && (syl[0] === "giơ2" && /\d\s*$/.test(toks[i - 1] || "") || syl[1] === "ngay2" && /^\s*\d/.test(toks[i + 3] || "")) && T.w[syl[0]]) { n = 1; row = T.w[syl[0]]; }
    const t = toks.slice(i, i + 2 * n - 1).join(""), near = (l) => (l || "").trim();
    const prev = near(toks.slice(0, i).filter(near).pop()), next = near(toks.slice(i + 2 * n - 1).find(near));
    out.push({ t, vi: true, ...chooseVi(t, row, T, H, prev, next) });
    i += 2 * n - 1;
  }
  return out;
}
function chooseVi(t, row, T, H, prev, next) {
  const low = t.toLowerCase();
  // a word that only colours the end of a sentence: Thật á? Ai cơ?
  if (t === "á" || low === "cơ" && next[0] === "?") return { form: "" };
  if (!Array.isArray(row[0])) return { form: row[0], src: row[2] };
  if (low === "năm") {
    const year = /\d$/.test(prev) || /^\d{3}/.test(next) || YEAR.test(next) || /^(hai|ba|bốn|sáu|bảy|tám|chín|mười|mấy|nhiều|hàng|mỗi|trăm|vài|một)$/i.test(prev);
    return { form: year ? "𢆥" : "𠄼", src: "", options: row.map(([form, means]) => ({ form, means })) };
  }
  if (low === "mai" && said("tomorrow", H)) return { form: "𣈕", src: "", options: row.map(([form, means]) => ({ form, means })) };
  const list = row.map(([form, means, src]) => ({ form, means, src, lv: 9 }));
  const usual = T.u[viKey(low)];
  const rs = list.map((x) => ({ ...x, s: score(x.form, x.means, H) })).sort((a, b) => b.s - a.s);
  const options = rs.map(({ form, means }) => ({ form, means }));
  if (rs[0].form && rs[0].s >= 3 && rs[0].s >= rs[1].s + 2) return { form: rs[0].form, src: rs[0].src, options };
  if (usual) return { form: usual, src: "", options, ...(rs.some((r) => r.form !== usual && r.s >= 3) ? { guess: true } : {}) };
  return { form: "", options, open: true };
}
