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
