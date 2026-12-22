// "Compare": one character's readings taken apart (initial, medial, vowel,
// coda, tone) beside the Middle Chinese they go back to, then every scholar's
// reconstruction of that Middle Chinese, each in its own notation. And the
// page behind it, #/sounds: what each Middle Chinese initial and rhyme became.
import * as D from "./data.js";
import { mergeForms, kanaRomaji, hangulRR } from "./notation.js";
import { onyomi } from "./tree.js";
import { SPLIT, judge, iniIPA, oldKanaRomaji, sourceOf, sourcesOf, spelled, showFin, koBase } from "./phono.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const enc = encodeURIComponent;

// each row's readings, first the usual one
const ja = (type) => (e) => {
  return onyomi(e, [type]).map(({ kana: k, old }) => {
    // the historical spelling is nearer the borrowed form: take that one apart
    return old ? { t: k, sub: `${kanaRomaji(k)} ← ${old} ${oldKanaRomaji(old)}`, split: () => SPLIT.ja(old, true) } : { t: k, sub: kanaRomaji(k) };
  });
};
const col = (id, pick = () => true) => (e) => (e.v?.[D.colIdx(id)] || []).filter(pick);
const ROWS = [
  { id: "oc", name: "Old Chinese", note: "Baxter–Sagart", sys: "oc", get: (e) => mergeForms(e.v?.[D.colIdx("Old Chinese")] || []).map((r) => ({ ...r, t: r.form })) },
  { id: "mc", name: "Middle Chinese", note: "Baxter, in IPA", sys: "mc", get: col("Middle Chinese (Baxter)") },
  { id: "goon", name: "Go-on 呉音", note: "Japanese", sys: "ja", corr: "goon", get: ja("goon") },
  { id: "kanon", name: "Kan-on 漢音", note: "Japanese", sys: "ja", corr: "kanon", get: ja("kan'on") },
  { id: "ko", name: "Sino-Korean", sys: "ko", corr: "ko", get: (e) => koBase(col("Korean (Hangul)")(e)).map((r) => ({ ...r, sub: hangulRR(r.t) })) },
  { id: "vi", name: "Sino-Vietnamese", sys: "vi", corr: "vi", get: col("Vietnamese") },
  { id: "cmn", name: "Mandarin", sys: "cmn", corr: "cmn", get: col("Mandarin") },
  { id: "yue", name: "Cantonese", sys: "yue", corr: "yue", get: col("Cantonese") },
  { id: "hak", name: "Hakka", sys: "hak", corr: "hak", get: col("Hakka") },
  { id: "nanl", name: "Hokkien 文", note: "literary", sys: "nan", corr: "nan", get: col("Hokkien", (r) => r.k === "l") },
  { id: "nanv", name: "Hokkien 白", note: "vernacular", sys: "nan", get: col("Hokkien", (r) => r.k === "v") },
  { id: "nan", name: "Hokkien", sys: "nan", get: (e) => (col("Hokkien")(e).some((r) => r.k) ? [] : col("Hokkien")(e)) },
];
const SAY = { kept: "same as Middle Chinese", changed: "changed", lost: "lost", new: "not in Middle Chinese" };

/** The table for one Middle Chinese reading (`at`). A character with several
 *  gets a button for each, and a row then shows the reading that goes back to
 *  that one (sourceOf), or says that none clearly does. */
export function compareHTML(e, ch, C, at = 0) {
  const mcs = e.v?.[D.colIdx("Middle Chinese (Baxter)")] || [];
  const poses = (e.v?.[D.colIdx("Middle Chinese (position)")] || []).map((r) => r.t);
  const mc = mcs[at] && SPLIT.mc(mcs[at].t);
  if (!mc) return `<div class="empty">No Middle Chinese reading is recorded for ${esc(ch)}, so there is nothing to compare its readings with.</div>`;
  const single = mcs.length === 1, matched = !single && poses.length === mcs.length;
  const from = (row, r) => sourcesOf(C, row.corr, SPLIT[row.sys](r.t), r.c, poses).includes(at);
  const rows = ROWS.map((row) => {
    const all = row.get(e);
    if (!all.length) return "";
    let r = row.id === "mc" ? all[at] : all[0];
    if (!single && row.id !== "mc") {
      if (!row.corr || !matched) return "";                  // no way to tell which source it has
      r = all.find((x) => from(row, x));
      if (!r) return `<tr class="gone"><th scope="row">${esc(row.name)}${row.note ? `<small>${esc(row.note)}</small>` : ""}</th><td colspan="6">no reading clearly from this one</td></tr>`;
    }
    const p = spelled(row.sys, r.split ? r.split() : SPLIT[row.sys](r.t));
    // one Middle Chinese source: safe to say what was kept. Hokkien's
    // vernacular readings don't come from Middle Chinese, so they aren't judged
    const ok = p && !["mc", "oc", "nanv", "nan"].includes(row.id);
    const cell = (slot) => {
      if (!p) return `<td class="none">·</td>`;
      const v = p[slot], j = ok && (slot === "ini" || slot === "coda") ? judge(row.sys, slot, v, mc[slot], p, mc) : "";
      const ipa = slot === "ini" && v && row.sys !== "mc" && row.sys !== "oc" ? iniIPA(row.sys, v) : "";
      return `<td class="${j}"${j ? ` title="${SAY[j]}"` : ""}>${v ? esc(v) : j === "lost" ? "∅" : `<span class="none">–</span>`}${ipa && ipa !== v ? `<small>[${esc(ipa)}]</small>` : ""}</td>`;
    };
    const tone = row.sys === "oc" ? "" : r.c || "";
    return `<tr class="${row.id}"><th scope="row">${esc(row.name)}${row.note ? `<small>${esc(row.note)}</small>` : ""}</th>
      <td class="form">${esc(r.t)}${r.sub ? `<small>${esc(r.sub)}</small>` : ""}${r.m ? '<b class="badge-ml" title="Machine-predicted, not attested in a source">ML</b>' : ""}</td>
      ${["ini", "med", "vow", "coda"].map(cell).join("")}<td class="tone">${tone ? esc(tone) : `<span class="none">–</span>`}</td></tr>`;
  }).join("");
  const pick = single ? "" : `<div class="cmp-pick"><span>${esc(ch)} has ${mcs.length} Middle Chinese readings:</span><div class="chips">${mcs.map((r, i) =>
    `<button class="chip-btn${i === at ? " on" : ""}" data-mc="${i}" aria-pressed="${i === at}">${esc(r.t)}${poses[i] ? ` <span class="han">${esc(poses[i])}</span>` : ""}</button>`).join("")}</div></div>`;
  return `${pick}<div class="cmp-scroll"><table class="cmp"><thead><tr><th></th><th>Reading</th><th>Initial</th><th>Medial</th><th>Vowel</th><th>Coda</th><th>Tone</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="cmp-key">${single ? "" : "Each row shows the reading that goes back to the chosen one, judged by how those sounds usually turned out in that language. "}Initials and codas against Middle Chinese: <span class="kept">kept</span> <span class="changed">changed</span> <span class="lost">lost</span> <span class="new">new</span>. Vowels aren't marked, because how a Middle Chinese vowel sounded depends on the reconstruction.
      Letters are each language's own spelling, with IPA where the spelling misleads (pinyin b is a plain [p]). Pinyin iu, ui and un are written out as iou, uei and uen. ${single ? "Hokkien's vernacular reading isn't marked: it came down from Proto-Min, not from Middle Chinese. " : ""}Japanese is taken apart in the pre-1946 spelling where one is recorded.</p>
    <p class="cmp-key"><a href="#/sounds">Browse every sound correspondence</a>, counted from the app's readings.</p>`;
}

/** The Middle Chinese reading Mandarin's first one goes back to (0 if unclear). */
export function firstSource(e, C) {
  const poses = (e.v?.[D.colIdx("Middle Chinese (position)")] || []).map((r) => r.t);
  const r = (e.v?.[D.colIdx("Mandarin")] || [])[0];
  return r ? Math.max(0, sourceOf(C, "cmn", SPLIT.cmn(r.t), r.c, poses)) : 0;
}

/** Each scholar's Middle Chinese for this character's rhyme positions. */
export async function reconHTML(e, ch) {
  const ps = (e.v?.[D.colIdx("Middle Chinese (position)")] || []).map((r) => r.t);
  const R = await D.recon();
  const known = ps.filter((p) => R.pos[p]);
  if (!known.length) return "";
  const own = (e.v?.[D.colIdx("Middle Chinese (Baxter)")] || []).map((r) => r.t.replace(/[¹²³⁴]+$/, ""));
  const aligned = own.length === ps.length;
  return `<div class="cmp-scroll"><table class="cmp recon"><thead><tr><th>Scholar</th>${known.map((p) => `<th class="han">${esc(p)}</th>`).join("")}</tr></thead><tbody>
    ${R.systems.map((s, i) => `<tr><th scope="row">${esc(s)}</th>${known.map((p) => `<td class="form">${R.pos[p][i] ? `*${esc(R.pos[p][i])}` : `<span class="none">–</span>`}</td>`).join("")}</tr>`).join("")}
    ${aligned ? `<tr><th scope="row">Baxter 白一平<small>a spelling system, here in IPA</small></th>${known.map((p) => `<td class="form">${esc(own[ps.indexOf(p)])}</td>`).join("")}</tr>` : ""}</tbody></table></div>
    <p class="cmp-key">Nobody recorded Middle Chinese sounds. The rhyme books record only which characters sounded alike: that is the position <span class="han">${esc(known[0])}</span> in the heading. Each scholar then works out what it sounded like, so these are competing answers, not variants to mix. Tones are left out. Values: nk2028's Qieyun data, through MCPDict.</p>`;
}

// ------------------------------------------------------------- #/sounds --
export const SOUND_LANGS = { kanon: "Japanese kan-on 漢音", goon: "Japanese go-on 呉音", ko: "Sino-Korean", vi: "Sino-Vietnamese",
  cmn: "Mandarin", yue: "Cantonese", nan: "Hokkien (literary)", hak: "Hakka" };
// 36 initials in rhyme-table order
const INI_ORDER = [..."幫滂並明端透定泥來知徹澄孃精清從心邪莊初崇生俟章昌常書船日見溪羣疑影曉匣云以"];

export function soundsHTML(C, lang, kind, q) {
  const S = C[kind], mc = C.mc[kind];
  const show = (r, own = true) => (r ? (kind === "ini" ? `${r}-` : `-${own ? showFin(lang, r) : r}`) : "none");
  const keys = Object.keys(S).filter((k) => S[k][lang]);
  keys.sort(kind === "ini" ? (a, b) => INI_ORDER.indexOf(a) - INI_ORDER.indexOf(b) : (a, b) => S[b][lang].n - S[a][lang].n);
  const want = q.trim().toLowerCase().replace(/^\*/, "");
  const bare = want.replace(/^-|-$/g, "");
  const hit = (k) => {
    if (!want) return true;
    const d = S[k][lang], v = mc[k] || "";
    if (/[㐀-鿿]/.test(want)) return k.includes(want) || d.r.some(([, , cs]) => cs.includes(want));
    // "ŋ" or "-ŋ" finds rhymes ending in it; otherwise the Middle Chinese or
    // the modern sound itself, where that is a usual outcome (a tenth or more)
    const end = kind === "rime" && want.startsWith("-") && v.endsWith(bare);
    return end || v === bare || d.r.some(([r, n]) => (r === bare || (kind === "rime" && showFin(lang, r) === bare)) && n * 10 >= d.n);
  };
  const rows = keys.filter(hit).map((k) => {
    const d = S[k][lang];
    const pct = (n) => Math.round((100 * n) / d.n);
    return `<details class="snd"><summary><span class="snd-k"><b class="han">${esc(k)}</b> <span>${esc(mc[k] !== undefined ? show(mc[k], false) : "")}</span></span>
      <span class="snd-r">${d.r.slice(0, 3).filter(([, n], i) => i === 0 || pct(n) >= 5).map(([r, n]) => `<span><b>${esc(show(r))}</b> ${pct(n)}%</span>`).join("")}</span><span class="snd-n">${d.n}</span></summary>
      <div class="snd-body">${d.r.map(([r, n, cs]) => `<div><span class="snd-bar" style="--w:${pct(n)}%"><b>${esc(show(r))}</b> ${n}</span><span class="snd-cs">${Array.from(cs).map((c) => `<a class="han" href="#/c/${enc(c)}">${esc(c)}</a>`).join("")}${n > Array.from(cs).length ? ` <small>+${n - Array.from(cs).length}</small>` : ""}</span></div>`).join("")}</div></details>`;
  });
  return rows.length ? rows.join("") : `<div class="empty">Nothing matches “${esc(q)}”.</div>`;
}
