// Works cited for sound changes, as cited by the Wikipedia articles named in
// SOURCE_NOTE for the same claim. The books themselves weren't opened, and the
// app says so under every list.
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

export const REFS = {
  alves: "Alves (2009), “Loanwords in Vietnamese”, in Loanwords in the World's Languages, De Gruyter, pp. 623–628",
  baxter48: "Baxter (1992), A Handbook of Old Chinese Phonology, Mouton de Gruyter, p. 48",
  baxter283: "Baxter (1992), A Handbook of Old Chinese Phonology, Mouton de Gruyter, p. 283",
  brit: "ブリタニカ国際大百科事典, “呉音”",
  bs33: "Baxter & Sagart (2014), Old Chinese: A New Reconstruction, Oxford University Press, p. 33",
  bs102: "Baxter & Sagart (2014), Old Chinese: A New Reconstruction, Oxford University Press, pp. 102–108",
  coulmas: "Coulmas (1991), The Writing Systems of the World, p. 125",
  frell275: "Frellesvig (2010), A History of the Japanese Language, Cambridge University Press, p. 275",
  frell283: "Frellesvig (2010), A History of the Japanese Language, Cambridge University Press, p. 283",
  irwin250: "Irwin & Narrog (2012), “Late Middle Japanese”, in The Languages of Japan and Korea, Routledge, p. 250",
  kodansha: "Kodansha Encyclopedia of Japan (1983), p. 143",
  kondo102: "Kondō, Tsukimoto & Sugiura (2005), Nihongo no Rekishi, p. 102",
  labrune: "Labrune (2012), The Phonology of Japanese, Oxford University Press, p. 91 n. 9",
  langlog: "Language Log (2025), “Sino-Japanese n- / d- initial interchange”, with comments by J. Whitman and C. Button",
  leeramsey69: "Lee & Ramsey (2011), A History of the Korean Language, Cambridge University Press, p. 69",
  miller105: "Miller (1967), The Japanese Language, University of Chicago Press, pp. 105–110",
  miller106: "Miller (1967), The Japanese Language, University of Chicago Press, p. 106",
  miyake104: "Miyake (2003), Old Japanese: A Phonetic Reconstruction, RoutledgeCurzon, p. 104",
  miyake113: "Miyake (2003), Old Japanese: A Phonetic Reconstruction, RoutledgeCurzon, p. 113",
  miyake119: "Miyake (2003), Old Japanese: A Phonetic Reconstruction, RoutledgeCurzon, pp. 119–122",
  miyake129: "Miyake (2003), Old Japanese: A Phonetic Reconstruction, RoutledgeCurzon, p. 129",
  norman52: "Norman (1988), Chinese, Cambridge University Press, pp. 52–54",
  norman231: "Norman (1988), Chinese, Cambridge University Press, p. 231",
  norman73: "Norman (1973), “Tonal development in Min”, Journal of Chinese Linguistics 1(2), pp. 222–238",
  phan: "Phan (2013), Lacquered Words: The Evolution of Vietnamese under Sinitic Influences, Cornell dissertation",
  pull160: "Pulleyblank (1984), Middle Chinese: A Study in Historical Phonology, UBC Press, pp. 160–161",
  shib120: "Shibatani (1990), The Languages of Japan, Cambridge University Press, p. 120",
  shib121: "Shibatani (1990), The Languages of Japan, Cambridge University Press, p. 121",
  sohnlee: "Sohn & Lee (2003), in A History of Korean Literature, Cambridge University Press, pp. 23–24",
  ting: "Ting (1983), “Derivation time of colloquial Min from Archaic Chinese”, pp. 9–10",
  wang48: "Wang Li (1948), 漢越語研究, Lingnan Journal 9(1), pp. 13–27",
  yamaguchi: "Yamaguchi et al. (1997), Nihongo no Rekishi, University of Tokyo Press, pp. 86–87",
};
// Where Proto-Min forms come from: the short names used in data/gold, spelled out.
// Norman's 1973-1981 papers weren't opened: his forms are as Wikipedia and Wu quote them.
const MIN_REFS = {
  "Norman 1973": "Norman (1973), “Tonal development in Min”, Journal of Chinese Linguistics 1(2), pp. 222–238",
  "Norman 1974": "Norman (1974), “The initials of Proto-Min”, Journal of Chinese Linguistics 2(1), pp. 27–36",
  "Norman 1981": "Norman (1981), “The Proto-Min finals”, Proceedings of the International Conference on Sinology, Academia Sinica, pp. 35–73",
  "Norman 1988": "Norman (1988), Chinese, Cambridge University Press",
  "Wu 2009": "吳瑞文 (2009), 〈共同閩語 *y 韻母的構擬及相關問題〉, Language and Linguistics 10(2), pp. 205–237",
  "Wu 2010": "吳瑞文 (2010), 〈論梗攝開口字在共同閩語中的演變與層次〉, Language and Linguistics 11(2), pp. 297–334",
  "Wu 2012": "吳瑞文 (2012), 〈論山攝開口字在共同閩語中的演變與層次〉, Bulletin of Chinese Linguistics 6(1), pp. 177–238",
  "Wu 2014": "吳瑞文 (2014), 〈從比較閩語的觀點論南朝江東方言齊韻的擬測〉, 東方語言學 14, pp. 60–80",
  "Wu 2017": "吳瑞文 (2017), 〈蟹攝開口一等在原始閩語中的層次分析及相關問題〉, Bulletin of Chinese Linguistics 10, pp. 144–176",
  "Wu 2019": "吳瑞文 (2019), 〈論效攝細音字在原始閩語中的層次及其演變〉, 國文學報 65, pp. 75–118",
  "Wu 2020": "吳瑞文 (2020), 〈論原始閩語咸攝合口三等字的擬測及其層次〉, 政大中文學報 34, pp. 237–270",
  "Wu 2023": "吳瑞文 (2023), 〈論共同閩語中臻攝開口三等的擬測及層次問題〉, 聲韻論叢 30, pp. 41–98",
};
/** The works a short citation names: "Norman 1981:60 (via Wu 2012:178)" → both. */
const minRefs = (cite) => Object.keys(MIN_REFS).filter((k) => cite.includes(k)).map((k) => MIN_REFS[k]);
const citeText = (cite) => esc(cite).replace("via en.wikipedia Proto-Min", "as quoted on Wikipedia").replace(/\(via /, "(as quoted in ");

/** What a Proto-Min form rests on (the note build_web stores with it):
 *  { line: one short line, html: the fold under it with the full story }. */
export function minEvidence(note) {
  if (!note) return { line: "", html: "" };
  const fold = (say, cites) => {
    const refs = [...new Set(cites.filter(Boolean).flatMap(minRefs))];
    return `<details class="note pm-why"><summary>Where this comes from</summary>${say.map((t) => `<p>${t}</p>`).join("")}${refs.length ? `<ol>${refs.map((r) => `<li>${esc(r)}</li>`).join("")}</ol>` : ""}</details>`;
  };
  if (note.k === "part") {
    const what = note.i && note.f ? "first consonant and ending" : note.i ? "first consonant" : "ending (vowel and what follows)";
    const say = [`Only the ${what} of this word could be traced to print. The Min dialects compared here don't settle the rest, so it is left out rather than guessed.`];
    if (note.i) say.push(`First consonant: ${citeText(note.i)}.`);
    if (note.f) say.push(`Ending: ${citeText(note.f)}.`);
    if (note.i && note.f) say.push("The two are listed separately because they may belong to different words written with this character.");
    return { line: `Partial: only the ${what} ${note.i && note.f ? "are" : "is"} published`, html: fold(say, [note.i, note.f]) };
  }
  const fits = (note.w || []).map(([n, s]) => `${esc(n)} <b class="ipa">${esc(s)}</b>`).join(" · ");
  const line = note.k === "pub" ? `Published: ${citeText(note.c)}` : `Everyday readings it fits: ${fits}`;
  const say = [];
  if (note.k === "pub") say.push("This is Jerry Norman's own reconstruction, in his notation.");
  else {
    say.push("Worked out here in Jerry Norman's system. Each of his Proto-Min finals and initials turns up in a regular way in each Min dialect, and this is the only combination that fits all the readings listed. Brackets mark what these dialects leave open. Literary readings, borrowed later from northern Chinese, are left out.");
    if (note.x) say.push(`${note.x.map(esc).join(", ")}: no everyday reading that fits, so ${note.x.length > 1 ? "these may have" : "it may have"} borrowed the word or changed it.`);
    if (note.f) say.push(`The final (vowel and ending) is published for this word: ${citeText(note.f)}.`);
    if (note.i) say.push(`The initial consonant is published for this word: ${citeText(note.i)}.`);
    if (!note.f && !note.i) say.push("No published reconstruction of this word was found, so treat it as this app's own suggestion. It is shown only when at least four dialects from three branches of Min fit, and no more than one doesn't.");
  }
  return { line, html: fold(say, [note.c, note.f, note.i]) };
}

const KWOK = `Kwok (2018), Southern Min: Comparative Phonology and Subgrouping, Routledge, pp. 180–203, as listed in Wiktionary's <a href="https://en.wiktionary.org/wiki/Appendix:Proto-Southern_Min_reconstructions" target="_blank" rel="noopener">Proto-Southern Min appendix</a> (CC BY-SA 4.0)`;
const MCPDICT = '<a href="https://github.com/osfans/MCPDict" target="_blank" rel="noopener">MCPDict (漢字音典)</a>';
const fromFold = (paras, refs, title = "Where this comes from") => `<details class="note pm-why"><summary>${title}</summary>${paras.map((p) => `<p>${p}</p>`).join("")}<ol>${refs.map((r) => `<li>${r}</li>`).join("")}</ol></details>`;

/** Proto-Southern-Min: { line, html } for a form's note. A form with k "fit" was
 *  worked out here from Kwok's words; the others are his own. */
export function southernMinEvidence(note, form = "") {
  const what = "Proto-Southern-Min is the ancestor of Hokkien, Teochew and their close relatives: a later stage than Proto-Min, which is the ancestor of all Min.";
  if (note?.k !== "fit") return { line: "", html: fromFold([`${what} This is Kwok's published form, taken from Wiktionary's copy of the list. The book itself wasn't checked.`,
    "Kwok's list goes by meaning, so each form is shown with the meaning it was listed under. A few forms that belong to a different word than the character are left out."], [KWOK]) };
  const like = (xs) => (xs || []).map((x) => `<b class="ipa">${esc(x)}</b>`).join(", ");
  const twin = (note.f || []).find((x) => x.endsWith(` ${form}`));     // "冬 *taŋ1" for 東 *taŋ1
  return { line: `Worked out here, not published: ${twin ? `sounds the same as Kwok's ${like([twin])}` : `ending as in Kwok's ${like(note.f?.slice(0, 1))}, beginning as in ${like(note.i?.slice(0, 1))}`}`, html: fromFold([what,
    `Kwok has no form for this word, so this one was worked out from words that do. Its ending came out the same way everywhere as in ${like(note.f)}, and its beginning as in ${like(note.i)}.`,
    `Readings it explains: ${(note.w || []).map(([p, r]) => `${esc(p)} <b class="ipa">${esc(r)}</b>`).join(" · ")}`,
    "When Kwok's own words were hidden and worked out this way, about 19 in 20 matched the published form. A word that came in later through books may never have had a form this old, and where a character has several readings this explains only one."], [KWOK]) };
}

/** The recorded old readings: what each source is. */
export const oldHokkienSource = () => fromFold([
  "<b>Manila, early 1600s:</b> the Hokkien of Zhangzhou people living in Manila, written down in Spanish letters in the Dictionario Hispánico Sinicum. MCPDict dates it 1604.",
  "<b>Zhangpu, 1837:</b> the Hokkien of Zhangpu, near Zhangzhou, from missionary writings.",
  "The writers used their own spelling. The IPA is the reading of modern scholars, as typed up for MCPDict; the originals weren't checked. Where the table notes that a character stands in for another word, that word is named."],
  [`Manila: 《近四百年来漳州方言的语音演变》 and 《十六、七世紀之間呂宋的漳州方言》, via ${MCPDICT}`, `Zhangpu: 《19世纪闽南话的语音与词汇：传教士文献研究》, via ${MCPDICT}`], "Where the old readings come from");
export const oldFuzhouSource = () => fromFold([
  "The 戚林八音 is a Fuzhou rhyme dictionary. It has no phonetic spelling: it files each character under a word with the same first consonant, a word with the same rhyme, and a tone. MCPDict places it around 1600.",
  "So the grouping is the dictionary's own record, while the IPA is what modern scholars worked out for each group. It wasn't checked against the book."],
  [`戚林八音, from 字統网 (zi.tools), via ${MCPDICT}`], "Where the old readings come from");

const SOURCE_NOTE = "Page numbers as cited by Wikipedia (Sino-Xenic vocabularies, Go-on, Kan-on, Tō-on, Proto-Min, Historical Chinese phonology, Late Middle Japanese).";

/** Numbered marks for a claim, and the list they point to. */
export function refList() {
  const used = [];
  return {
    mark: (keys = []) => keys.filter((k) => REFS[k]).map((k) => {
      if (!used.includes(k)) used.push(k);
      return `<sup class="ref" title="${esc(REFS[k])}">${used.indexOf(k) + 1}</sup>`;
    }).join(""),
    html: () => refsHTML(used),
  };
}
export const refsHTML = (keys) => keys.length
  ? `<details class="t-refs"><summary>${keys.length} source${keys.length > 1 ? "s" : ""}</summary><ol>${keys.map((k) => `<li>${esc(REFS[k])}</li>`).join("")}</ol><p>${SOURCE_NOTE}</p></details>` : "";
