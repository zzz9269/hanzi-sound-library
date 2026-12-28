// Numbers in words: 500 is 五百 in Japanese and Chinese, 오백 in Korean, and
// how Japanese reads one, also before what it counts (300 さんびゃく, 10分 じゅっ).
const HAN = "〇一二三四五六七八九", HANGUL = "영일이삼사오육칠팔구";

/** A whole number written out: "ja" 百十, "zh" 一百一十, "ko" 백십. */
export function written(n, to) {
  if (!Number.isSafeInteger(n) || n < 0 || n >= 1e12) return "";
  const [d, unit, big] = to === "ko" ? [HANGUL, ["", "십", "백", "천"], ["", "만", "억"]] : [HAN, ["", "十", "百", "千"], to === "ja" ? ["", "万", "億"] : ["", "萬", "億"]];
  if (!n) return to === "zh" ? "零" : d[0];
  const zh = to === "zh";
  let out = "", gap = false;
  for (let p = 11; p >= 0; p--) {
    const k = Math.floor(n / 10 ** p) % 10, u = p % 4, block = Math.floor(n / 10 ** (p - u)) % 10000;
    if (k) {
      if (zh && gap && out) out += "零";
      gap = false;
      // 十五, not 一十五, but 一百一十五; Japanese and Korean leave the one out
      out += (k === 1 && u && (!zh || u === 1 && !out) ? "" : d[k]) + unit[u];
    } else if (n >= 10 ** p) gap = true;
    if (!u && p && block) out = (to === "ko" && out === "일" ? "" : out) + big[p / 4];
  }
  return out;
}

const plain = (s) => s.replace(/[０-９．，]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0));
/** The value of a number in kanji (二千三百), or null when it isn't one. */
export function kanjiValue(s) {
  if (!/^[一二三四五六七八九十百千万億]{2,}$/.test(s) || !/[十百千万億]/.test(s)) return null;
  let all = 0, part = 0, k = 0;
  for (const c of s) {
    const u = { 十: 10, 百: 100, 千: 1000 }[c], b = { 万: 1e4, 億: 1e8 }[c];
    if (u) { part += (k || 1) * u; k = 0; } else if (b) { all += (part + k) * b; part = k = 0; } else k = HAN.indexOf(c);
  }
  all += part + k;
  return written(all, "ja") === s ? all : null;
}

const ONES = ["", "いち", "に", "さん", "よん", "ご", "ろく", "なな", "はち", "きゅう"];
const HUNDREDS = { 1: "ひゃく", 3: "さんびゃく", 6: "ろっぴゃく", 8: "はっぴゃく" }, THOUSANDS = { 1: "せん", 3: "さんぜん", 8: "はっせん" };
const NATIVE = ["", "ひと", "ふた", "みっ", "よっ", "いつ", "むっ", "なな", "やっ", "ここの"];
const block = (n) => {
  const [t, h, x, o] = [Math.floor(n / 1000), Math.floor(n / 100) % 10, Math.floor(n / 10) % 10, n % 10];
  return (t ? THOUSANDS[t] || `${ONES[t]}せん` : "") + (h ? HUNDREDS[h] || `${ONES[h]}ひゃく` : "") + (x ? `${x > 1 ? ONES[x] : ""}じゅう` : "") + ONES[o];
};
/** How Japanese reads a number (figures, or a value) before ``next``, the text after it.
 *  ``count`` is how the kanji there is read as a counter (本 ほん). "" when
 *  that can't be told: a phone number, a code. */
export function readNumber(figures, next = "", count = "") {
  const [whole, part] = plain(String(figures)).replace(/,/g, "").split(".");
  if (!/^(0|[1-9]\d{0,11})$/.test(whole)) return "";
  const n = +whole, c = next[0] || "";
  const big = [[1e8, "おく"], [1e4, "まん"]];
  let out = "", rest = n;
  for (const [v, name] of big) {
    const k = Math.floor(rest / v);
    if (k) out += block(k).replace(/^せん$/, "いっせん") + name;
    rest %= v;
  }
  out += block(rest);
  const short = (s) => s.replace(/いち$/, "いっ").replace(/はち$/, "はっ").replace(/じゅう$/, "じゅっ");
  if (part !== undefined) return part ? `${n ? short(out) : "れい"}てん${[...part].map((x) => (x === "0" ? "ゼロ" : ONES[x])).join("")}` : "";
  if (!n) return /[時点度対]/.test(c) ? "れい" : "ゼロ";
  if (c === "つ") return n < 10 ? NATIVE[n] : out;
  if (n < 3 && /[箱袋組皿晩株束]/.test(c)) return NATIVE[n];
  const end = (from, to) => (out.endsWith(from) ? out.slice(0, -from.length) + to : out);
  if (/^[かヶヵケカ][月所国年]/.test(next)) return short(end("ろく", "ろっ")).replace(/ひゃく$/, "ひゃっ");
  if (/^[人時年円]/.test(c) && out.endsWith("よん")) return end("よん", "よ");
  if (c === "月" && out.endsWith("よん")) return end("よん", "し");
  if (/[時月日]/.test(c) && out.endsWith("なな")) return end("なな", "しち");
  if (/[時月日]/.test(c) && out.endsWith("きゅう")) return end("きゅう", "く");
  if (c === "万" && n === 1000) return "いっせん";
  if (/[キク]/.test(c)) return end("ろく", "ろっ").replace(/じゅう$/, "じゅっ");
  if (/[パ%％]/.test(c)) return out.replace(/じゅう$/, "じゅっ");
  if (!count) return out;
  if ("分泊発版編班品歩拍筆本杯匹票遍百".includes(c)) return short(end("ろく", "ろっ")).replace(/ひゃく$/, "ひゃっ");
  if (/^[かきくけこ]/.test(count)) return end("ろく", "ろっ").replace(/いち$/, "いっ").replace(/じゅう$/, "じゅっ").replace(/ひゃく$/, "ひゃっ");
  if (/^[さしすせそたちつてと]/.test(count)) return short(out);
  return out;
}

/** A translation that came back as bare figures, in words when the text was in
 *  words: "five hundred" → 五百, not 500. */
export function inWords(text, out, to) {
  const m = /^(\d{1,3}(?:,\d{3})+|\d+)([.。]?)$/.exec(plain(out.trim()));
  if (!m || /\p{N}/u.test(text.replace(/\p{Script=Han}/gu, "")) || !["ja", "zh", "yue", "ko"].includes(to)) return out;
  return written(+m[1].replace(/,/g, ""), to === "yue" ? "zh" : to) || out;
}
