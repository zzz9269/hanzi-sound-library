// How Japanese reads one kanji that isn't part of a longer word: 人 is ひと,
// にん after a number (3人) and じん after another word (アメリカ人).
//
// The readings for each place come from JMdict (ja_single.py, `xs`): "" by
// itself, "#" after a number, "~" after another word, "+" before one, and
// polite words like "お母". The rules here are for kanji where the words
// around them decide (食べる方 ほう, 食べ方 かた). A rule gives "usual,other",
// or "one／other" when both are likely, and then both are shown.

const HAN = /[\p{Script=Han}々]$/u, KATA = /[ァ-ヶーA-Za-zＡ-Ｚａ-ｚ]$/;
const DIGITS = /[0-9０-９]/;
// a number at the end of the text before; 統一 or 唯一 isn't one
const NUMBER = /(?:^|[^\p{Script=Han}々〇]|[第約毎計各月年時分日人回度前後])([一二三四五六七八九十百千万億〇数何幾]+)$/u;
const THIS = /[こそあど]の$/;
// words that end before the kanji without joining it: 昨日 + 人, not 昨日人
const APART = /(昨日|今日|明日|毎[日朝晩年月週]|[去昨今来先][年月週]|今[朝晩夜]|昨[夜晩]|先日|最近|普段|当時|現在|結局|全部|突然|時々|一番|一度|一体|全然|大変|本当|多分|勿論|絶対|[彼私僕俺君皆]|以[前来後]|午[前後]|[0-9０-９]+[年月日時分]|大体|直接|実際|相当|早速|一緒|折角)$/;
// kanji that stand by themselves even right before another word
const FREE = new Set([..."彼私僕俺君皆今昔朝昼夜春夏秋冬父母兄姉弟妹妻夫娘誰他又尚且"]);
// kanji that attach to whatever is before them
const TAIL = new Set([..."版達様君氏中後前用的等側間頃毎宛人年月日時分歳円回度目屋代"]);
// 学校中, 日本中: all over it or all through it, not in the middle of it
const ALL = /(世界|日本|国|町|街|村|市|県|家|部屋|学校|会社|体|身体|年|日|晩|夏|冬|春|秋|夜|地域|地球|家庭|アジア|ヨーロッパ|アメリカ|教室|店|顔|島|都市|全国)$/;

const NUMERAL = "0-9０-９一二三四五六七八九十百千数何";
const MONTHS = /^[ヶヵケカか][月所国年]/;
// 一部屋 ひとへや, 二切れ ふたきれ: counted with native words
const NATIVE = /^(部屋|晩|組|粒|皿|口|言|目|息|山|筋|握|切れ|回り|昔|休み|仕事|工夫|苦労|安心|段落|振り|かけら|つ)/;
const UNIT = "キロ|グラム|センチ|ミリ|メートル|ドル|ユーロ|ポンド|パーセント|ページ|リットル|トン|ワット|マイル|インチ|セント|フィート|ヘクタール|カロリー|ウォン|ヘルツ|ポイント|カップ|ケース|ラウンド|ゲーム|ビット|バイト|[％%A-Za-z十百千万億回階匹本杯個枚台人時分年月日度番歳冊件軒泊曜着頭羽組課巻秒週通種]";
const POLITE_O = /(願|守|手|前|茶|金|母|父|兄|姉|客|話|世話|礼|名前|店|家|宅|元気|天気|電話|洗濯|掃除|料理|弁当|菓子|土産|祭|風呂|嬢|正月|年|伽|尋|待|伝|知|断|召|互)/;

// kanji → (text before, text after, place, whether a word follows)
const RULES = {
  何: (p, q) => (new RegExp(`^(${UNIT}|[ヶケヵカか][国月所年]|で[すあしもは]|と(?!ぞ)|の|だ|な[のんらぞ]|じゃ|って|て|ち[ゃゅ]|ら)`).test(q) ? "なん" : /^で/.test(q) ? "なん,なに" : "なに"),
  方: (p, q) => {
    if (/(あなた|先生|皆様|皆さん)$/.test(p)) return "がた";
    if (THIS.test(p)) return /^[がにへ]/.test(q) ? "ほう／かた" : "かた";
    if (/^が/.test(q) && /[のなたいるうくすむぶぬつぐ]$/.test(p) && !/([とて]いう|たい)$/.test(p)) return "ほう";
    if (/の$/.test(p) && /^([へにで]|から)/.test(q)) return "ほう,かた";
    if (/[りしきちみびぎえけせてねべめれげじ]$/.test(p)) return "かた";
    return "ほう／かた";
  },
  後: (p, q) => (/^ほど/.test(q) ? "のち" : /その$/.test(p) && !/^[でに]/.test(q) ? "ご,あと" : HAN.test(p) || KATA.test(p) ? "ご" : "あと,のち"),
  前: (p, q, near, word) => (/紀元$/.test(p) ? "ぜん" : near || !word || HAN.test(p) || !/^(大統領|首相|社長|会長|市長|知事|監督|夫|妻|回|半|日|世紀|期|年度|学期|作|任)/.test(q) ? "まえ" : "ぜん"),
  間: (p, q) => (/[0-9０-９一二三四五六七八九十数][ 　]?[年月日週時分秒]$/.test(p) ? "かん" : /(いつの|いう|つかの)$/.test(p) || /^(もな|を[置おあ空]|が[悪持抜]|に合|の[悪抜])/.test(q) ? "ま" : /その$/.test(p) ? "あいだ,かん" : ""),
  金: (p, q) => (/^(メダル|と銀|や銀|、銀)/.test(q) ? "きん" : /^の/.test(q) ? "かね／きん" : ""),
  風: (p) => (/([こそあど]んな|いう|ような|た)$/.test(p) ? "ふう" : ""),
  種: (p) => (/(この|その|あの|どの|ある|同じ)$/.test(p) ? "しゅ,たね" : ""),
  様: (p, q) => (HAN.test(p) || KATA.test(p) || /(ちら|ちゃん|さん)$|[おご御][^、。の]{1,4}$/.test(p) ? "さま" : /^[なにだで]/.test(q) ? "よう" : "さま,よう"),
  度: (p, q) => (/^[がを]/.test(q) ? "ど" : "たび,ど"),
  年: (p, q) => (new RegExp(`^に[${NUMERAL}]`).test(q) ? "ねん" : ""),
  月: (p) => (new RegExp(`[${NUMERAL}][ヶヵケカか]$`).test(p) ? "げつ" : ""),
  今: (p, q) => (/^(学期|年度|シーズン|世紀|大会|場所|期|回)/.test(q) ? "こん" : ""),
  中: (p, q, near) => (near === "~" ? (ALL.test(p) ? "じゅう,ちゅう" : "ちゅう") : /[みえけ]$/.test(p) || /^ロ[^ー]/.test(q) ? "ちゅう" : ""),
  主: (p, q) => (/^として/.test(q) ? "しゅ" : /^(な|に|たる)/.test(q) ? "おも" : /の$/.test(p) ? "ぬし,あるじ" : "しゅ／ぬし"),
  実: (p, q) => (/^(を(結|つけ|付)|が(な|成|熟|つ|付))/.test(q) ? "み" : "じつ"),
  空: (p, q) => (/^(っぽ|に[なしす])/.test(q) ? "から" : /^の/.test(q) ? "そら／から" : "そら"),
  上: (p, q) => (/^[一二]段/.test(q) ? "かみ" : /^の空/.test(q) ? "うわ" : ""),
  下: (p, q) => (/^[一二]段/.test(q) ? "しも" : /^[でに]/.test(q) && /(監督|指導|命令|支配|条件|法|名|庇護|影響|教え|太陽|空|旗)の$/.test(p) ? "もと" : ""),
  夜: (p, q) => (/^(が[明更]|を徹|[もは]更|な夜)/.test(q) ? "よ" : ""),
  米: (p, q, near, word) => (word || KATA.test(q[0] || "") || /[日英中韓露仏独欧、]、?$/.test(p) && !/^[をが]/.test(q) ? "べい" : ""),
  額: () => "がく／ひたい",
  真: (p, q) => (/^に受/.test(q) ? "ま" : "しん"),
  愛: (p, q) => (/^で[るたてれ]/.test(q) ? "め" : ""),
  幸: (p) => (/の$/.test(p) ? "さち" : "さいわい,さち"),
  件: (p, q) => (/^の/.test(q) && /^$|[、。「\s]$/.test(p) ? "くだん" : ""),
  便: (p, q) => (/交通の$/.test(p) || /^[がの][良よい悪]/.test(q) ? "べん" : ""),
  極: (p, q) => (/^[のにをが]/.test(q) ? "きょく" : "ごく"),
  毎: (p, q) => (KATA.test(q[0] || "") ? "まい" : ""),
  爺: (p, q) => (/^(さん|ちゃん|さま)/.test(q) ? "じい" : ""),
  婆: (p, q) => (/^(さん|ちゃん|さま)/.test(q) ? "ばあ" : ""),
  角: (p, q) => (/(鹿|牛|羊|獣|鬼|サイ|動物)の$/.test(p) || /^[がを](生|は)/.test(q) ? "つの" : ""),
  際: (p) => (/[りえれ]$/.test(p) ? "ぎわ" : ""),
  声: (p) => (/[ぎきりびけえ]$/.test(p) ? "ごえ" : ""),
  高: (p, q) => (KATA.test(q[0] || "") ? "こう" : ""),
  草: (p) => (/ほうれん$/.test(p) ? "そう" : ""),
  悪: (p, q) => (/^[のをとがにで]/.test(q) ? "あく" : ""),
  大: (p, q, near, word) => (word || KATA.test(q[0] || "") ? "だい／おお" : ""),
  御: (p, q) => (POLITE_O.test(q.slice(0, 2)) ? "お" : ""),
  欲: (p, q) => (/^[すせし]/.test(q) ? "ほっ" : ""),
  要: (p, q) => (/^は/.test(q) ? "よう" : ""),
  表: () => "おもて／ひょう",
  生: (p, q) => (/^[のでだ]/.test(q) ? "なま" : "なま／せい"),
  辺: (p) => (THIS.test(p) ? "へん" : "へん,あたり"),
  人: (p, q, near) => (near === "~" ? "じん" : ""),
  色: (p, q, near) => (near === "#" && /[7７七]$/.test(p) ? "いろ" : ""),
  分: (p, q, near) => (near === "#" && new RegExp(`^の[${NUMERAL}]`).test(q) ? "ぶん" : ""),
  一: (p, q) => (MONTHS.test(q) ? "いっ" : NATIVE.test(q) ? "ひと" : ""),
  二: (p, q) => (NATIVE.test(q) ? "ふた" : ""),
  四: (p, q) => (/^[人時年円]/.test(q) ? "よ" : /^月/.test(q) ? "し" : ""),
  六: (p, q) => (MONTHS.test(q) ? "ろっ" : ""),
  七: (p, q) => (/^[時月]/.test(q) ? "しち" : ""),
  八: (p) => (/一か$/.test(p) ? "ばち" : ""),
  九: (p, q) => (/^[時月]/.test(q) ? "く" : ""),
  十: (p, q) => (MONTHS.test(q) ? "じゅっ" : ""),
};

// ------------------------------------------------------------- counters --
// a counter's first sound after 1, 3, 6, 8, 10: 本 is ほん, いっぽん, さんぼん
const VOICED = { 階: "がい", 軒: "げん", 足: "ぞく" };           // after 3 and 何
const P_THREE = new Set([..."分泊発版編班品歩拍筆"]);                 // さんぷん, not さんぶん
const SHIFTS = new Set([...P_THREE, ..."本杯匹票遍百"]);               // not はこ, ふくろ
const shift = (r, dakuten) => String.fromCharCode(r.charCodeAt(0) + dakuten) + r.slice(1);
const value = (s) => s.replace(/[０-９]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0)).replace(/[^0-9]/g, "");
function counter(ch, r, num) {
  const d = DIGITS.test(num) ? value(num) : "", zeros = d.match(/0*$/)[0].length;
  const last = d ? (zeros ? (zeros === d.length ? "〇" : ["", "十", "百", "千", "万"][Math.min(zeros, 4)]) : d.slice(-1)) : num.slice(-1);
  const three = /^[3三千万何]$/.test(last);
  if (three && VOICED[ch] && !/^[千万]$/.test(last)) return VOICED[ch];
  if (ch === "百" && three) return "びゃく";
  if (ch === "千" && /^[3三何]$/.test(last)) return "ぜん";
  if (!SHIFTS.has(ch)) return r;
  if (/^[168一六八十百]$/.test(last)) return shift(r, 2);
  if (three) return shift(r, P_THREE.has(ch) ? 2 : 1);
  if (/^[4四]$/.test(last) && /[分泊発]/.test(ch)) return shift(r, 2);
  return r;
}

// the numeral before it: 六匹 ろっぴき, 八冊 はっさつ, 一箱 ひとはこ
const SHORT = { 一: "いっ", 六: "ろっ", 八: "はっ", 十: "じゅっ", 百: "ひゃっ" };
function numeral(ch, usual, next, r) {
  if (ch === "一" && /[箱袋組皿晩株束]/.test(next)) return "ひと";
  if (ch === "二" && /[箱袋組皿晩株束]/.test(next)) return "ふた";
  if (ch === "四" && /[人時年円]/.test(next)) return "よ";
  const short = SHIFTS.has(next) ? "一六八十百" : /^[かきくけこ]/.test(r) ? "一六十百" : /^[さしすせそたちつてと]/.test(r) ? "一八十" : "";
  return short.includes(ch) ? SHORT[ch] : usual.split(",")[0];
}

const DAYS = { 2: "ふつか", 3: "みっか", 4: "よっか", 5: "いつか", 6: "むいか", 7: "なのか", 8: "ようか", 9: "ここのか", 10: "とおか", 14: "じゅうよっか", 20: "はつか", 24: "にじゅうよっか" };
/** A number and 人 or 日 read as one word: 1人 ひとり, 3日 みっか. Not at the
 *  end of a range (2、3日 is に、さんにち). */
export function numberWord(list, i, L) {
  const w = list.slice(i, i + L).join(""), m = /^([0-9０-９]{1,2})[ 　]?(人|日)(中|暮らし|前)?$/.exec(w);
  if (!m || DIGITS.test(list[i - 1] || "") || /[0-9０-９][.．,，、・~〜～\-－―/／]$/.test(list.slice(Math.max(0, i - 2), i).join(""))) return null;
  const k = +value(m[1]), next = list[i + L] || "", one = (r) => ({ w, reads: r.split(","), cost: -20 });
  if (m[2] === "人") {
    const r = { 1: "ひとり", 2: "ふたり" }[k];
    if (!r || m[3] === "中" || !m[3] && /[前称]/.test(next)) return null;
    return one(m[3] === "前" ? (k === 1 ? "いちにんまえ" : "ににんまえ") : m[3] ? `${r}ぐらし` : r);
  }
  if (k === 1) return m[3] === "中" ? one("いちにちじゅう") : m[3] ? null : one(list[i - 1] === "月" ? "ついたち" : "いちにち,ついたち");
  return DAYS[k] && !m[3] ? one(DAYS[k]) : null;
}

/** The reading of a kanji (`chs`, its spellings) between the texts `p` and `q`, as {reads,
 *  unclear}, or null when it can't be told. `xs` are its readings by place.
 *  `loose`: the kanji before is itself unread, so the two are likely a word
 *  the dictionaries lack; `next` is the same for the kanji after ("loose"), or
 *  "word". `count` is how that kanji is read as a counter. */
export function readAlone(chs, xs, p, q, { loose = false, next = "", noun = true, count = "" } = {}) {
  if (!xs) return null;
  const ch = chs.find((c) => RULES[c] || VOICED[c] || P_THREE.has(c)) || chs[0];
  const say = (r) => ({ reads: r.split(/[,／]/), unclear: r.includes("／") });
  const digits = /[0-9０-９][0-9０-９,，.．]*(?=[ 　]?$)/.exec(p)?.[0], num = digits || NUMBER.exec(p)?.[1];
  if (num && (xs["#"] || ch === "分")) {
    const r = /[分色]/.test(ch) && RULES[ch](p, q, "#");
    if (r) return say(r);
    const c = xs["#"].split(",")[0];
    return { ...say(counter(ch, c, num)), number: true };
  }
  if (loose) return null;
  if (next === "loose" && count && /[一二三四五六七八九十百千]/.test(ch) && !HAN.test(p)) return say(numeral(ch, xs[""], q[0], count));
  // お母さん, ご飯; not after a word ending in お
  const polite = Object.keys(xs).filter((k) => k.length > 1 && (p.endsWith(k[0]) || p.endsWith("御")) && q.startsWith(k.slice(2))).sort((a, b) => b.length - a.length)[0];
  if (polite) return say(xs[polite]);
  const joins = (HAN.test(p) || KATA.test(p)) && !APART.test(p);
  if (next === "loose" && !FREE.has(ch) && !TAIL.has(q[0]) && !FREE.has(q[0])) return null;
  const near = joins ? "~" : "", r = (next || noun) && RULES[ch]?.(p, q, near, next === "word");
  if (r) return say(r);
  if (!joins && (next === "word" || KATA.test(q[0] || "")) && !FREE.has(ch) && xs["+"]) return say(xs["+"].split(",")[0]);
  if (!next && !noun) return null;                                  // more of a word: 偉そう
  const usual = near ? xs["~"] || xs[""] : xs[""];
  return usual ? say(usual) : null;
}
