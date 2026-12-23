// Family-tree view of one character's pronunciation: Old Chinese at the far
// left, the historical stages in the middle, every modern variety on the
// right, each hanging where its branch split off.
//
// The shape follows the mainstream classification (Norman 1988, Li Rong /
// Language Atlas of China): Min split from Old Chinese around the Han, before
// the Qieyun (601 CE), and divides into Coastal and Inland Min; every other
// variety descends through Early and Late Middle Chinese. Group nodes
// (Northern, Hakka–Gan, Coastal / Inland / Southern Min) carry no reading:
// they mark where branches part, not a language with recorded forms.
//
// Three kinds of line: solid = passed down within Chinese; dashed = borrowed
// (Japanese, Korean, Vietnamese and Southern Min's literary readings); dotted =
// a grouping scholars dispute. Japanese go-on, kan-on and tō-on are separate
// borrowings from different times and places, so none comes from another.
import * as D from "./data.js";
import { mergeForms, tangReadings, hangulRR, kanaRomaji } from "./notation.js";
import { splitJa, splitKo, splitVi, splitCmn, splitYue, splitPoj, oldKanaRomaji, posKeys, sourceOf, settingsOf, showFin, koBase } from "./phono.js";
import { refList, minEvidence, southernMinEvidence, oldHokkienSource, oldFuzhouSource } from "./refs.js";

// Why a common character has no Proto-Min form, where a source explains it.
const MIN_NOTES = {
  人: "The everyday word for “person” in coastal Min (Hokkien lâng, Teochew nang) is a different word, 儂, that is usually just written 人 (Wiktionary, 儂; Kwok 2018 reconstructs it as Proto-Southern-Min *naŋ). So it doesn't show how 人 itself sounded.",
};

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// id, name, Chinese name, column (0 = oldest), parent, data columns, kind,
// colour family, era line, what the node is
const NODES = [
  { id: "oc", name: "Old Chinese", han: "上古漢語", x: 0, cols: ["Old Chinese (Zhengzhang)", "Old Chinese"],
    tags: ["Zhengzhang", "Baxter–Sagart"], kind: "stage", fam: "old", era: "c. 1000–200 BCE",
    about: "The language of the Zhou classics. Nothing records its sounds directly, so it is reconstructed from rhymes in the Shijing, the phonetic parts of characters and later forms. Two leading systems are shown: Zhengzhang Shangfang (2003) and Baxter–Sagart (2014)." },

  { id: "pmin", name: "Proto-Min", han: "原始閩語", x: 1, parent: "oc", cols: ["Proto-Min"], kind: "stage", fam: "min",
    era: "split c. Han dynasty", refs: ["ting", "bs33", "norman73"],
    about: "Min is the one branch that does not descend from Qieyun Middle Chinese: it split off around the Han dynasty and keeps distinctions Middle Chinese had already lost. Forms are in Jerry Norman's system: his own where they are published, otherwise worked out from everyday readings across the Min dialects. Words the dialects don't settle have no form here." },
  { id: "coastal", name: "Coastal Min", han: "沿海閩語", x: 2, parent: "pmin", kind: "group", fam: "min",
    about: "Norman's Coastal Min: Southern Min and Eastern Min (and Puxian, not shown)." },
  { id: "smin", name: "Southern Min", han: "閩南語", x: 3, parent: "coastal", cols: ["Proto-Southern-Min", "Hokkien 1604", "Hokkien 1837"], tags: ["Proto", "Manila 1600s", "Zhangpu 1837"], kind: "group", fam: "min",
    about: "Southern Min. Besides the vernacular (白讀) layer inherited from Proto-Min, it has a literary (文讀) layer borrowed from the Tang–Song standard language for reading texts aloud: the dashed line from Late Middle Chinese." },
  { id: "hok", name: "Taiwanese Hokkien", han: "臺語", x: 4, parent: "smin", cols: ["Hokkien"], fam: "min",
    about: "Taiwanese Hokkien, a Quanzhou–Zhangzhou blend. Readings are read in citation tone; Hokkien changes tones before another syllable (sandhi)." },
  { id: "sgh", name: "Singaporean Hokkien", han: "福建話", x: 4, parent: "smin", cols: ["Hokkien (Singapore)"], fam: "min",
    about: "Singaporean Hokkien grew out of the speech of settlers from Tong'an, Anxi, Nan'an and other towns around Xiamen, Quanzhou and Zhangzhou, with words taken from Teochew, Malay and English. A reading marked “general” or “worked out” isn't recorded for Singapore itself." },
  { id: "teo", name: "Teochew (Swatow)", han: "潮州話", x: 4, parent: "smin", cols: ["Teochew"], fam: "min",
    about: "Teochew of Swatow (Shantou), the Chaoshan branch of Southern Min." },
  { id: "hai", name: "Hainanese", han: "海南話", x: 4, parent: "smin", cols: ["Hainanese (Haikou)"], fam: "min",
    about: "Hainanese (Haikou). With Leizhou it forms the Qiong–Lei offshoot of Southern Min, which has drifted far from Hokkien (implosive ɓ- ɗ-, for example)." },
  { id: "easmin", name: "Eastern Min", han: "閩東語", x: 3, parent: "coastal", cols: ["Fuzhou 1600"], tags: ["Fuzhou c. 1600"], kind: "group", fam: "min",
    about: "Eastern Min, around Fuzhou. Its sounds were recorded early: the rhyme dictionary 戚林八音 sorts the characters of Fuzhou by first consonant, rhyme and tone." },
  { id: "emin", name: "Fuzhou", han: "福州話", x: 4, parent: "easmin", cols: ["Eastern Min (Fuzhou)"], fam: "min",
    about: "Eastern Min (Fuzhou), known for initial assimilation and vowel alternation between syllables in connected speech." },
  { id: "inland", name: "Inland Min", han: "內陸閩語", x: 2, parent: "pmin", kind: "group", fam: "min",
    about: "Norman's Inland Min, spoken in the hills of north-western Fujian." },
  { id: "nmin", name: "Northern Min", han: "閩北語", x: 4, parent: "inland", cols: ["Northern Min (Jian'ou)"], fam: "min",
    about: "Northern Min (Jian'ou). Its 'softened' initials are key evidence for reconstructing Proto-Min." },

  { id: "emc", name: "Early Middle Chinese", han: "中古漢語", x: 1, parent: "oc", cols: ["Middle Chinese", "Middle Chinese (Baxter)"],
    tags: ["Baxter", "IPA"], kind: "stage", fam: "mid", era: "Qieyun 切韻, 601 CE",
    about: "The sound system of the Qieyun rhyme dictionary (601 CE), reconstructed from its fanqie spellings and the later rhyme tables. Every non-Min variety's sounds can be traced back to its categories." },
  { id: "lmc", name: "Late Middle Chinese", han: "晚期中古漢語", x: 2, parent: "emc", cols: ["Tang"], tags: ["Stimson"],
    kind: "stage", fam: "mid", era: "Tang, c. 8th–10th c.",
    about: "The Tang standard of Chang'an. Its innovations, such as f- from p- before certain rimes, are shared by every non-Min variety. Reading: Stimson's Tang reconstruction (1976, via Unihan), where one exists." },
  { id: "north", name: "Northern Chinese", han: "北方話", x: 3, parent: "lmc", kind: "group", fam: "north",
    about: "Mandarin descends through Early Mandarin (the Zhongyuan Yinyun 中原音韻 of 1324), which had already lost the entering tone. Jin, in Shanxi, is closely related but keeps it; some classify Jin as Mandarin." },
  { id: "man", name: "Mandarin", han: "普通話", x: 4, parent: "north", cols: ["Mandarin"], fam: "north", about: "Standard Mandarin (Beijing)." },
  { id: "jin", name: "Jin", han: "晉語", x: 4, parent: "north", cols: ["Jin"], fam: "north", about: "Jin (Taiyuan)." },
  { id: "wu", name: "Wu", han: "吳語", x: 4, parent: "lmc", cols: ["Wu"], fam: "other",
    about: "Wu (Shanghai) still has the Middle Chinese voiced initials (b- d- g- z-), which outside Wu survive mainly in Old Xiang. Its colloquial layer keeps some older features too." },
  { id: "hui", name: "Hui", han: "徽語", x: 4, parent: "lmc", disputed: true, cols: ["Hui (Shexian)"], fam: "other",
    about: "Hui (Shexian), southern Anhui. Its classification is debated; it was once grouped with Wu." },
  { id: "xia", name: "Xiang", han: "湘語", x: 4, parent: "lmc", cols: ["Xiang"], fam: "other",
    about: "Xiang (Changsha, a New Xiang variety). Old Xiang varieties still keep voiced initials." },
  { id: "hg", name: "Hakka–Gan", han: "客贛", x: 3, parent: "lmc", disputed: true, kind: "group", fam: "other",
    about: "Hakka and Gan share a signature change: Middle Chinese voiced stops became aspirated in every tone. They are often grouped together, though not everyone accepts a single branch." },
  { id: "gan", name: "Gan", han: "贛語", x: 4, parent: "hg", cols: ["Gan"], fam: "other", about: "Gan (Nanchang)." },
  { id: "hak", name: "Hakka", han: "客家話", x: 4, parent: "hg", cols: ["Hakka"], fam: "other",
    about: "Hakka. Its ancestors moved south in waves from the Song dynasty onwards." },
  { id: "yue", name: "Cantonese", han: "粵語", x: 4, parent: "lmc", cols: ["Cantonese"], fam: "other",
    about: "Cantonese (Guangzhou / Hong Kong) keeps all six Middle Chinese codas (-p -t -k -m -n -ŋ) and splits every tone by the old voicing of the initial." },

  { id: "sk", name: "Sino-Korean", han: "漢字音", x: 4, parent: "lmc", cols: ["Korean (Hangul)"], fam: "loan", loan: true,
    era: "borrowed mainly 7th–8th c.", refs: ["sohnlee"],
    about: "Sino-Korean readings. Single words came in earlier, but most were borrowed in the 7th and 8th centuries." },
  { id: "sv", name: "Sino-Vietnamese", han: "漢越音", x: 4, parent: "lmc", cols: ["Vietnamese"], fam: "loan", loan: true,
    era: "borrowed in the Tang, 7th–10th c.", refs: ["alves", "phan"],
    about: "Sino-Vietnamese (Hán-Việt) readings, from the Chinese of the Tang period. Sources differ on whether that was early or late in the dynasty. An older, smaller layer of loans goes back to the Han." },
  { id: "toon", name: "Tō-on", han: "唐音", x: 4, parent: "lmc", ja: ["tōon", "soon"], fam: "loan", loan: true,
    era: "borrowed from the Song dynasty on", refs: ["kodansha", "shib121"],
    about: "Tō-on (also called sō-on 宋音): readings brought by Zen monks and merchants during and after the Song dynasty, from the speech of that time, often thought to be Hangzhou's. A few words each (行灯 andon, 椅子 isu), not a full set." },
  { id: "kanyo", name: "Kan'yō-on", han: "慣用音", x: 4, parent: "lmc", ja: ["kan'yōon"], fam: "loan", loan: true, noEdge: true,
    era: "changed in Japan", refs: ["coulmas"],
    about: "Kan'yō-on, 'customary' readings: mistaken or changed readings that Japanese came to accept. They follow neither go-on nor kan-on and have no source layer in Chinese, so no line leads here." },
  { id: "sj", name: "Sino-Japanese", han: "音読み", x: 4, parent: "lmc", ja: ["on", ""], fam: "loan", loan: true,
    era: "layer not recorded", about: "An on'yomi whose layer (go-on, kan-on, tō-on) the app's sources don't say." },
  { id: "kanon", name: "Kan-on", han: "漢音", x: 4, parent: "lmc", ja: ["kan'on"], fam: "loan", loan: true,
    era: "borrowed 7th–9th c.", refs: ["miyake104", "shib121", "frell275"],
    about: "Kan-on: the standard pronunciation of Tang Chang'an, brought back by Japanese who studied in China. It is a second borrowing beside go-on, not a later stage of it." },
  { id: "goon", name: "Go-on", han: "呉音", x: 4, parent: "emc", ja: ["goon"], fam: "loan", loan: true,
    era: "borrowed c. 5th–6th c.", refs: ["shib120", "frell275"],
    about: "Go-on: the oldest full layer of on'yomi, in Japan before kan-on and tied to Buddhism. It is widely believed to reflect the southern speech of Jiankang (Nanjing), but that can't be proved, and it looks like a mix of Chinese varieties that came through Korea." },
];
const BY_ID = Object.fromEntries(NODES.map((n) => [n.id, n]));
// Southern Min's literary readings: a borrowed layer, not descent
const EXTRA_EDGES = [{ from: "lmc", to: "smin", label: "文讀 literary layer" }];

// Periods to pick out: what the tree looked like then. Dates are rounded.
const PERIODS = [
  { id: "zhou", name: "Zhou", when: "c. 1000–250 BCE", nodes: ["oc"], text: "Old Chinese, the language of the Shijing. Everything else in the tree goes back to it." },
  { id: "han", name: "Han – 6th c.", when: "200 BCE – 589 CE", nodes: ["pmin", "coastal", "inland", "goon"],
    text: "Min parts from the rest, before Middle Chinese was fixed in the rhyme books. Late in this period Japan borrows go-on." },
  { id: "tang", name: "Sui – Tang", when: "581 – 907", nodes: ["emc", "lmc", "kanon", "sk", "sv"],
    text: "The Qieyun (601) records Early Middle Chinese; by the late Tang the standard has changed enough to be called Late Middle Chinese. Korean, Vietnamese and Japanese (kan-on) borrow from the Tang standard." },
  { id: "song", name: "Song – Ming", when: "960 – 1644", nodes: ["north", "toon", "hg", "smin", "easmin"],
    text: "The northern dialects lose the entering tone and Early Mandarin takes shape. Zen monks and merchants bring tō-on to Japan. The literary readings of Min settle in." },
  { id: "now", name: "Today", when: "", nodes: ["hok", "sgh", "teo", "hai", "emin", "nmin", "man", "jin", "wu", "hui", "xia", "gan", "hak", "yue", "sk", "sv", "toon", "kanyo", "sj", "kanon", "goon"],
    text: "The readings in use now, in Chinese and in the languages that borrowed them." },
];

// ------------------------------------------------------------ sound laws --
// Regular changes that shaped THIS character in each branch, from its Middle
// Chinese position (音韻地位, e.g. 透開四先平). First-order regularities only:
// colloquial layers and sporadic exceptions are what the readings themselves show.
const MUDDY_STOP = new Set("並定澄羣群從崇床");      // 全濁 stops / affricates
const MUDDY_FRIC = new Set("奉邪匣船常禪俟");         // 全濁 fricatives (+ ambiguous 船 禪)
const SONORANT = new Set("明微泥孃娘疑來日云雲以喻");
const ZHI = new Set("知徹澄孃娘");
const BILABIAL = new Set("幫滂並明");
const NASAL_INI = new Set("明泥孃娘");
const R_M = new Set("侵覃談鹽添咸銜嚴凡");
const R_N = new Set("真眞諄臻文殷欣魂痕寒桓刪山先仙元");
const R_NG = new Set("東冬鍾江陽唐庚耕清青蒸登");
const QINGCHUN = new Set("東鍾微虞廢文元陽尤凡");    // 輕脣十韻
const TONES = "平上去入", HU = "開合", DIV = "一二三四";

function parsePos(code) {
  const cs = Array.from((code || "").trim());
  if (cs.length < 3) return null;
  const tone = TONES.includes(cs[cs.length - 1]) ? cs.pop() : "";
  const ini = cs.shift();
  let hu = "", div = "", rime = "", cls = "";
  for (const c of cs) {
    if (HU.includes(c)) hu = c;
    else if (DIV.includes(c)) div = c;
    else if ("ABC".includes(c)) cls = c;
    else rime += c;
  }
  return tone ? { ini, hu, div, cls, rime, tone } : null;
}

/** {node id: [{ t: what changed, refs: [keys in refs.js], debated? }]}. A note
 *  without refs is the standard account, with no page checked for it. */
export function soundLaws(code, man = "") {
  const p = parsePos(code);
  if (!p) return {};
  const { ini, div, cls, rime, tone } = p;
  const stop = MUDDY_STOP.has(ini), fric = MUDDY_FRIC.has(ini), muddy = stop || fric;
  const son = SONORANT.has(ini), ent = tone === "入";
  const coda = R_M.has(rime) ? "m" : R_N.has(rime) ? "n" : R_NG.has(rime) ? "ŋ" : "";
  // 明 in the 東 and 尤 rimes stayed m- (夢 mèng, 謀 móu)
  const qingchun = BILABIAL.has(ini) && div === "三" && QINGCHUN.has(rime)
    && !(ini === "明" && (rime === "東" || rime === "尤"));
  // the character's Mandarin onset, so a note never claims a change it did not undergo
  const manOn = man.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const labialIni = BILABIAL.has(ini) || "非敷奉微".includes(ini);
  const N = {};
  const add = (id, t, refs = [], debated = "") => (N[id] = N[id] || []).push({ t, refs, debated });

  // Late Middle Chinese: shared by every non-Min descendant
  if (qingchun) add("lmc", ini === "明" ? "輕脣化: m- became labiodental ʋ- here (later w- in Mandarin)"
    : "輕脣化: the bilabial became labiodental here (p- pʰ- b- → f-), so non-Min varieties have f-", ["baxter48"]);
  if (ZHI.has(ini)) add("lmc", "知 series: the retroflex stop ʈ- became an affricate, merging with the 照 series (Mandarin zh- / ch-)");

  // Proto-Min: split before those changes
  if (qingchun) add("pmin", "stays bilabial p- / b- / m-: f- arose in Late Middle Chinese, after Min had split off");
  if (ZHI.has(ini)) add("pmin", "知 series stays a plain dental t- (Min split before it became retroflex)", ["norman231", "bs102"]);
  if (ent) add("pmin", "entering tone kept with its stop coda; daughters show -p -t -k, a glottal -ʔ, or (Northern Min) only a separate tone");

  // Mandarin
  if (ent) {
    add("man", "entering tone lost: the -p/-t/-k coda dropped (already gone in Early Mandarin, 1324)");
    add("man", stop || fric ? "全濁 entering syllables mostly went to tone 2"
      : son ? "次濁 entering syllables mostly went to tone 4"
      : "清 entering syllables were scattered over all four tones (no single rule)");
  }
  if (stop) add("man", tone === "平" ? "voiced stop devoiced to an ASPIRATED one because the tone is 平 (b- → pʰ-)"
    : "voiced stop devoiced to a plain one because the tone is not 平 (b- → p-)");
  if (fric) add("man", {
    匣: "voiced ɦ- devoiced to x- (h-)", 邪: "voiced z- devoiced to s-", 奉: "voiced labiodental devoiced to f-",
  }[ini] || "voiced initial devoiced (in 平 these often became the affricate ch-)");
  if ("見溪羣群曉匣".includes(ini) && /^[jqx]/.test(manOn))
    add("man", "velar palatalised before i / ü in the Qing era (k- kʰ- x- → j- q- x-)");
  if ("精清從心邪".includes(ini) && /^[jqx]/.test(manOn))
    add("man", "dental sibilant palatalised before i / ü (ts- s- → j- x-), merging with the velars: 尖團合流");
  if ((ini === "微" || (qingchun && ini === "明")) && manOn.startsWith("w")) add("man", "labiodental ʋ- → w-");
  if (coda === "m" && !ent) add("man", "-m merged into -n");
  if (!ent) {
    if (tone === "平") add("man", muddy || son ? "陽平 → tone 2 (平 with a voiced initial)" : "陰平 → tone 1 (平 with a voiceless initial)", ["norman52"]);
    else if (tone === "上") add("man", muddy ? "全濁上 became 去: tone 4 (濁上變去)" : "上聲 → tone 3");
    else add("man", "去聲 → tone 4");
  }

  // Jin
  if (ent) add("jin", "keeps the entering tone as a short -ʔ syllable: the main trait separating Jin from Mandarin");
  if (stop) add("jin", tone === "平" ? "voiced stop → aspirated in 平, like Mandarin" : "voiced stop → plain in non-平 tones, like Mandarin");

  // Wu
  if (muddy) add("wu", "keeps the VOICED initial (murmured b- d- g- z- ɦ-)");
  if (ent) add("wu", "entering coda reduced to a glottal stop -ʔ (a short tone)");
  if (muddy || son) add("wu", "lower (陽) tone register, from the voiced or sonorant initial");

  // Cantonese
  if (ent) add("yue", "keeps the stop coda; the entering tone split into three by voicing and vowel length");
  if (coda === "m") add("yue", labialIni ? `after a labial initial -${ent ? "p" : "m"} dissimilated to -${ent ? "t" : "n"} (法 faat, 凡 faan)`
    : `keeps the labial -${ent ? "p" : "m"} coda`);
  if (stop) add("yue", tone === "平" || tone === "上" ? "voiced stop → aspirated, as usual in 平 and 上 (陽平 / 陽上)"
    : "voiced stop → plain, as usual in 去 and 入 (陽去 / 陽入)");
  if (muddy || son) add("yue", "lower (陽) tone register, from the voiced or sonorant initial");
  if (qingchun) add("yue", "f- from the Late Middle Chinese labiodental");

  // Hakka / Gan
  for (const id of ["hak", "gan"])
    if (stop) add(id, "voiced stop → ASPIRATED in every tone (b- → pʰ- even outside 平): the Hakka–Gan signature");
  if (ent && coda !== "m") add("hak", `keeps the stop coda (-${coda === "n" ? "t" : coda === "ŋ" ? "k" : "p / -t / -k"})`);
  if (coda === "m") add("hak", ent ? "keeps the labial -p" : "keeps the -m coda");

  // Xiang
  if (stop) add("xia", "voiced stop → plain voiceless in Changsha (Old Xiang varieties keep the voicing)");

  // Hui
  if (ent) add("hui", "entering coda lost or reduced; often still a separate tone");

  // Japanese: each layer kept what its own source had. Codas changed alike in
  // both, to fit Japanese syllables.
  for (const id of ["goon", "kanon"]) {
    if (ent) add(id, {
      m: "-p became its own syllable, -pu, then -fu, now a long vowel (葉 epu → efu → yō)",
      n: "-t became its own syllable, -ti / -tu, now -chi / -tsu",
      "ŋ": "-k became its own syllable, -ku or, after i / e, -ki" }[coda] || "the stop coda became its own syllable", ["frell283", "miller105"]);
    else if (coda === "ŋ") add(id, "-ŋ became a nasal vowel, then plain -u or -i: today's long ō / ū and -ei", ["miller105", "frell283"]);
    else if (coda === "m") add(id, "-m merged with -n later, inside medieval Japanese", ["kondo102", "irwin250"]);
    if ("幫滂非敷".includes(ini) || (id === "kanon" && "並奉".includes(ini)))
      add(id, "p- weakened in Japanese itself: p- → f- → h- (f- is left before u)");
  }
  if (muddy) {
    add("goon", "keeps the voiced initial (b- d- g- z-) of its source", ["brit"]);
    add("kanon", "voiceless where go-on is voiced: by the time of this second borrowing the voiced initials of the Tang capital had devoiced", ["brit"]);
  }
  if (ini === "明" || ini === "泥" || ini === "孃" || ini === "娘") {
    const [n, d] = ini === "明" ? ["m-", "b-"] : ["n-", "d-"];
    add("goon", `keeps the nasal ${n} of its source`, ["brit"]);
    if (coda === "ŋ" && !ent) add("kanon", `stays nasal, ${n}: the regular exception. Kan-on has ${d} for this initial, except in syllables that ended in -ŋ (明 mei, 寧 nei)`, ["miller106"]);
    else add("kanon", `${n} → ${d}, 'denasalised'`, ["brit", "langlog"],
      `The change itself is certain; how the sound was made isn't. The usual account is that Tang northern speech, Chang'an's perhaps included, said the nasals with a stop release (${ini === "明" ? "ᵐb-" : "ⁿd-"}), and Japanese took them as its own voiced ${d}, which at the time may have been prenasalised too.`);
  }
  if (ini === "疑") for (const id of ["goon", "kanon"]) add(id, "ŋ- → g-: Japanese has no ŋ- at the start of a word");
  if (ini === "日") { add("goon", "ɲ- → n-"); add("kanon", "ɲ- → z- / j-, part of the same loss of nasality as m- → b- and n- → d-", ["langlog"], "How ɲ- sounded in the Tang capital is reconstructed, not recorded."); }

  // Sino-Korean
  if (ent && coda !== "m") add("sk", coda === "n" ? "-t appears as -l (ㄹ), regularly. The likely reason is Chinese: a northern variety of the time had already weakened final -t to an r-like sound" : "keeps the -k stop",
    coda === "n" ? ["leeramsey69", "miyake113"] : []);
  if (coda === "m") add("sk", ent ? "keeps the -p" : "keeps the -m");

  // Sino-Vietnamese
  if (BILABIAL.has(ini) && div === "三" && cls === "A") add("sv", "labials became dentals here (重紐 class A: 必 tất, 名 danh)", ["baxter283"]);
  else if (qingchun) add("sv", "ph- (f) or v-: the Late Middle Chinese labiodentals", ["miyake129"]);
  else if ("幫端".includes(ini)) add("sv", ini === "幫" ? "p- → b (ɓ)" : "t- → đ (ɗ)", ["wang48", "miyake119"]);
  if ("精心".includes(ini)) add("sv", `${ini === "精" ? "ts-" : "s-"} → s- → t-`, ["wang48", "miyake119"]);
  if (ent) add("sv", `keeps the stop coda; entering tone → ${muddy || son ? "nặng (voiced initial)" : "sắc (voiceless initial)"}`, ["pull160"]);
  else if (tone === "平") add("sv", muddy || son ? "平 with a voiced initial → huyền" : "平 with a voiceless initial → ngang", ["pull160"]);
  else if (tone === "上") add("sv", muddy || son ? "上 with a voiced initial → ngã (some 全濁 words nặng)" : "上 with a voiceless initial → hỏi", ["pull160"]);
  else add("sv", muddy || son ? "去 with a voiced initial → nặng" : "去 with a voiceless initial → sắc", ["pull160"]);
  return N;
}

// ---------------------------------------------------------------- layout --
const STRAT = { v: ["白", "vernacular (白讀)"], l: ["文", "literary (文讀)"] };
const COL_W = 188, CARD_W = 168, LEAF_W = 212, ROW_H = 70, PAD_Y = 56;

// the correspondence tables' name for a node (corr.json), and its splitter
const CORR = { goon: ["goon", splitJa], kanon: ["kanon", splitJa], sk: ["ko", splitKo], sv: ["vi", splitVi],
  man: ["cmn", splitCmn], yue: ["yue", splitYue], hok: ["nan", splitPoj], hak: ["hak", splitPoj] };

/** One layer's on'yomi: [{kana, rom, old, oldRom}]. old = the spelling before
 *  1946, where Wiktionary records one that differs (びやう for びょう). */
export function onyomi(e, types) {
  const o = e.jt?.o || {};
  const ks = Object.keys(o).filter((k) => !k.endsWith("ッ") && o[k].split(",").some((t) => types.includes(t)));
  // the usual reading first, as the plain on'yomi list has them (葉 ヨウ, ショウ),
  // when it has them all (it lacks 平's ビョウ, so it can't rank ベン)
  const list = (e.v?.[D.colIdx("Japanese On")] || []).map((r) => r.t), at = (k) => list.indexOf(kanaRomaji(k));
  if (ks.every((k) => at(k) >= 0)) ks.sort((a, b) => at(a) - at(b));
  return ks.map((k) => { const old = e.jt.h?.[k] || ""; return { kana: k, rom: kanaRomaji(k), old, oldRom: old ? oldKanaRomaji(old) : "" }; });
}

function readings(e, node) {
  if (node.ja) {
    let rs = onyomi(e, node.ja).slice(0, 3).map((r) => ({ t: `${r.kana} ${r.rom}`, old: r.old && `${r.old} ${r.oldRom}` }));
    // no layer on record: the plain list, in its own box
    if (node.id === "sj" && !e.jt?.o) rs = (e.v?.[D.colIdx("Japanese On")] || []).slice(0, 3);
    return rs.length ? [{ tag: "", rs }] : [];
  }
  const out = [];
  node.cols?.forEach((c, i) => {
    const k = D.colIdx(c);
    // scholarly notes in parentheses stay out of the small boxes
    let raw = e.v?.[k] || e.i?.[k] || [];
    if (c === "Tang") raw = tangReadings(raw).map((r) => ({ ...r, t: r.form }));
    let rs = mergeForms(raw).map((r) => ({ ...r, t: r.form }));
    if (c === "Old Chinese (Zhengzhang)") rs = rs.map((r) => ({ ...r, t: r.t.replace(/^\*?/, "*") }));
    if (node.id === "sk") rs = koBase(rs);
    rs = rs.slice(0, 2);
    // the 1837 readings only where Manila has none
    if (c === "Hokkien 1837" && out.some((g) => g.tag === node.tags[1])) rs = [];
    if (rs.length) out.push({ tag: c === "Proto-Southern-Min" && e.n?.[k]?.[0]?.k === "fit" ? "Proto, worked out"
      : { g: "general", f: "worked out" }[rs[0].s] || node.tags?.[i] || "", rs });
  });
  // 행 (haeng): romanized from the Hangul itself. Unihan's romanized list is
  // in a different order (行 lists hayng before hang), so it can't be paired.
  if (node.id === "sk") out.forEach((g) => { g.rs = g.rs.map((r) => ({ ...r, t: `${r.t} (${hangulRR(r.t)})` })); });
  return out;
}

// The less common dialects, left out until the button is pressed, as on the
// Readings view. The historical stages and the borrowed readings always show.
const MORE = new Set(["hai", "emin", "nmin", "jin", "wu", "hui", "xia", "gan", "hak"]);

/** `all`: with the less common dialects. Left out, they show only when there
 *  is no other modern reading to show. */
export function treeHTML(e, ch, all) {
  const R = Object.fromEntries(NODES.map((n) => [n.id, n.cols || n.ja ? readings(e, n) : []]));
  const more = NODES.filter((n) => MORE.has(n.id) && R[n.id].length);
  all ??= !NODES.some((n) => !n.kind && !MORE.has(n.id) && R[n.id].length);
  // which nodes show: leaves with a reading, groups with a visible child,
  // stages always (structural), Proto-Min only when a Min daughter has a
  // reading, folded away or not
  const hasMin = NODES.some((n) => n.fam === "min" && n.kind !== "stage" && R[n.id].length);
  const kids = {};
  NODES.forEach((n) => n.parent && (kids[n.parent] = kids[n.parent] || []).push(n.id));
  const vis = {};
  const visit = (id) => {
    const n = BY_ID[id];
    const childVis = (kids[id] || []).map(visit).some(Boolean);
    vis[id] = n.kind === "stage" ? (id === "pmin" ? hasMin : true)
      : n.kind === "group" ? childVis || R[id].length > 0 : R[id].length > 0 && (all || !MORE.has(id));
    return vis[id];
  };
  visit("oc");

  // leaves top to bottom in tree order; parents centred on their children
  const pos = {};
  let row = 0;
  const place = (id) => {
    const ch2 = (kids[id] || []).filter((k) => vis[k]);
    if (!ch2.length) { pos[id] = row++ * ROW_H; return; }
    ch2.forEach(place);
    const ys = ch2.map((k) => pos[k]);
    pos[id] = (Math.min(...ys) + Math.max(...ys)) / 2;
  };
  place("oc");
  const H = (row - 1) * ROW_H + 2 * PAD_Y - 6, W = 4 * COL_W + LEAF_W + 8;
  const X = (n) => n.x * COL_W + 4, Y = (id) => pos[id] + PAD_Y;

  const curve = (a, b, cls, label = "") => {
    const x1 = X(a) + CARD_W, y1 = Y(a.id), x2 = X(b), y2 = Y(b.id), mx = (x1 + x2) / 2;
    const d = `M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2} ${y2}`;
    // a wide unseen copy takes the tap; the node it leads to has the same text
    return `<g data-edge="${a.id}>${b.id}"><path class="${cls}" d="${d}"/><path class="t-hit" d="${d}"><title>${esc(a.name)} → ${esc(b.name)}</title></path>`
      // label runs vertically beside the near-vertical curve
      + (label ? `<text class="t-elabel" x="${mx - 5}" y="${(y1 + y2) / 2}" text-anchor="middle" transform="rotate(-90 ${mx - 5} ${(y1 + y2) / 2})">${esc(label)}</text>` : "") + "</g>";
  };
  const edges = NODES.filter((n) => vis[n.id] && n.parent && vis[n.parent] && !n.noEdge)
    .map((n) => curve(BY_ID[n.parent], n, n.loan ? "t-edge loan" : n.disputed ? "t-edge disputed" : "t-edge")).join("")
    + EXTRA_EDGES.filter((x) => vis[x.from] && vis[x.to])
      .map((x) => curve(BY_ID[x.from], BY_ID[x.to], "t-edge layer", x.label)).join("");

  const card = (n) => {
    const rd = R[n.id].map((g) => `<span class="t-rd">${g.tag && (R[n.id].length > 1 || n.kind === "group" || n.id === "sgh") ? `<i>${esc(g.tag)}</i>` : ""}${
      g.rs.map((r) => esc(r.t) + (STRAT[r.k] ? `<sup class="t-k ${r.k}" title="${STRAT[r.k][1]}">${STRAT[r.k][0]}</sup>` : "")
        + (r.m ? '<b class="badge-ml" title="Machine-predicted, not attested in a source">ML</b>' : "")).join(" · ")}</span>${
      g.rs.some((r) => r.old) ? `<span class="t-old" title="Spelling before 1946, closer to the older sound">earlier ${esc(g.rs.filter((r) => r.old).map((r) => r.old).join(" · "))}</span>` : ""}`).join("");
    const part = n.id === "pmin" && (e.n?.[D.colIdx("Proto-Min")] || [])[0];
    const empty = part?.k === "part" ? `<span class="t-rd">${esc(part.p.join(" · "))}</span><span class="t-era">only this part is published</span>`
      : n.kind === "stage" && !rd ? `<span class="t-rd none">${n.id === "pmin" ? "no reliable form" : "no reading recorded"}</span>` : "";
    return `<button class="t-node ${n.kind || "leaf"} f-${n.fam}${n.loan ? " loan" : ""}" data-node="${n.id}"
      style="left:${X(n)}px;top:${Y(n.id)}px${n.x === 4 ? `;width:${LEAF_W}px` : ""}">
      <span class="t-name">${esc(n.name)}${n.kind === "group" ? "" : ` <span class="han">${esc(n.han)}</span>`}</span>
      ${rd}${empty}${n.era ? `<span class="t-era">${esc(n.era)}</span>` : ""}</button>`;
  };
  const head = ["Zhou", "Han – Sui", "Tang", "Song – Yuan", "Today"].map((t, i) =>
    t ? `<span class="t-col" style="left:${i * COL_W + 4}px">${t}</span>` : "").join("");
  const line = (cls) => `<svg class="t-line" width="30" height="8" aria-hidden="true"><path class="t-edge ${cls}" d="M1 4H29"/></svg>`;

  return `<div class="t-periods" role="group" aria-label="Pick out a period">${PERIODS.map((x) =>
      `<button data-period="${x.id}" aria-pressed="false"><b>${esc(x.name)}</b>${x.when ? `<small>${esc(x.when)}</small>` : ""}</button>`).join("")}</div>
    <p class="t-period-text" id="t-period-text" hidden></p>
    ${more.length ? `<div class="t-more"><button class="btn" id="t-more" aria-expanded="${all}">${all ? "Hide" : "Show"} ${more.length} more dialect${more.length > 1 ? "s" : ""}</button>${
      all ? "" : `<span>${esc(more.map((n) => n.name).join(", "))}</span>`}</div>` : ""}
    <p class="tree-hint">Swipe sideways to follow each branch from Old Chinese to today →</p>
    <div class="tree-scroll"><div class="tree" style="width:${W}px;height:${H}px">
      ${head}
      <svg class="t-svg" width="${W}" height="${H}" aria-hidden="true">${edges}</svg>
      ${NODES.filter((n) => vis[n.id]).map(card).join("")}
    </div></div>
    <div class="tree-detail" id="tree-detail" aria-live="polite"><p class="muted">Tap a box, or a line between two boxes, to see how ${esc(ch)} got its form there, why, and what the evidence is.</p></div>
    <p class="tree-legend">
      ${line("")} passed down &nbsp; ${line("loan")} borrowed &nbsp; ${line("disputed")} grouping disputed<br>
      <span class="sw f-min"></span>Min (split before Middle Chinese)
      <span class="sw f-north"></span>Northern
      <span class="sw f-other"></span>other branches
      <span class="sw f-loan"></span>Japanese, Korean, Vietnamese
      · Boxes in the first columns are reconstructions; the readings on the right are recorded, and so are the older ones in the Southern and Eastern Min boxes (numbers there are tone classes). Groups without a reading mark where branches part; columns are rough periods, and the dates of the group splits are approximate. Simplified: Puxian, Pinghua, Leizhou and others are not shown.</p>`;
}

/** Can't this Hokkien or Teochew reading come from this Proto-Southern-Min form? A nasal
 *  vowel or a glottal stop never became a full -n, -ng or -k: *tsuĩ2 isn't the source of
 *  Teochew cuang 全, which is the bookish reading. (õi did: 前 *tsõi2 > chêng, 懸 > koân.) */
export function notFrom(proto, t, teochew) {
  const p = proto.normalize("NFD"), r = t.normalize("NFD").replace(/[^a-zⁿ]/gi, "").toLowerCase();
  if (!teochew && /o\u0303i/.test(p) && /(eng|oan)$/.test(r)) return false;
  if (p.includes("\u0303")) return (teochew ? /[aiou]ng$|m$/ : /[aeiou](n|ng|m)$/).test(r);
  return p.includes("ʔ") && (teochew ? /[gbdk]$/ : /[ptk]$/).test(r);
}

/** The reading a box is explained by: { t, c: tone class, sp: its parts }. */
function mainReading(e, n) {
  const [lang, split] = CORR[n.id] || [];
  if (!lang) return {};
  if (n.ja) { const t = onyomi(e, n.ja)[0]?.kana; return t ? { t, sp: split(t) } : {}; }
  let rs = e.v?.[D.colIdx(n.cols[0])] || [];
  if (lang === "ko") rs = koBase(rs);
  const r = (lang === "nan" ? rs.find((x) => x.k === "l") : null) || rs[0];
  return r ? { t: r.t, c: r.c, sp: split(r.t) } : {};
}

/** How regular this character's initial and rhyme are in one variety: counts
 *  from the app's own data (corr.json). "" when the source reading is unclear. */
function evidenceHTML(e, n, C, pos) {
  const [lang] = CORR[n.id] || [], { sp } = mainReading(e, n), keys = posKeys(pos);
  if (!lang || !C || !keys || !sp) return "";
  const at = settingsOf(pos, lang);
  const line = (kind, mine, label, show) => {
    const near = C[kind === "ini" ? "ie" : "re"]?.[at[kind === "ini" ? "ie" : "re"]]?.[lang];
    const d = near || C[kind]?.[keys[kind]]?.[lang];
    if (!d || d.n < 4) return "";
    const mark = (r) => esc(show(r) || "no consonant");
    const hit = d.r.find(([r]) => r === mine), top = d.r[0];
    const chars = (cs) => Array.from(cs).filter((c) => c !== e.ch).slice(0, 5).map((c) => `<a class="han" href="#/c/${encodeURIComponent(c)}">${esc(c)}</a>`).join(" ");
    const like = (cs) => { const x = chars(cs); return x ? `, like ${x}` : ""; };
    const src = C.mc?.[kind]?.[keys[kind]];
    const from = `${label} <span class="han">${esc(keys[kind])}</span>${src ? ` ${esc(kind === "ini" ? `${src}-` : `-${src}`)}` : ""}`;
    // too few characters in the same setting: the split over all of them,
    // which rhyme and tone decide, so no verdict on this one
    if (!near && !(hit === top && top[1] * 2 >= d.n))
      return d.r.length > 1 ? `<li>${from} has several outcomes, depending on the sounds around it: ${d.r.slice(0, 4).map(([r, n]) => `${mark(r)} ${Math.round(100 * n / d.n)}%`).join(", ")}.</li>` : "";
    const where = !near ? "" : kind === "ini"
      ? ` with ${at.ie.slice(1).replace(/[平仄]$/, "") ? `<span class="han">${esc(at.ie.slice(1).replace(/[平仄]$/, ""))}</span> rhymes` : "these rhymes"}${/平$/.test(at.ie) ? " in the 平 tone" : /仄$/.test(at.ie) ? " outside the 平 tone" : ""}`
      : ` after <span class="han">${esc([...at.place].join(" "))}</span>`;
    if (hit === top && top[1] * 2 >= d.n) return `<li><b class="ok">Regular.</b> ${from}${where} gives ${mark(top[0])} in ${top[1]} of ${d.n} characters${like(top[2])}.</li>`;
    if (hit && hit[1] * 5 >= d.n) return `<li><b class="half">One of several.</b> ${from}${where} gives ${mark(mine)} in ${hit[1]} of ${d.n} characters${like(hit[2])}${hit === top ? "" : `; ${mark(top[0])} is commoner (${top[1]})`}.</li>`;
    return `<li><b class="odd">Unusual.</b> ${from}${where} usually gives ${mark(top[0])} (${top[1]} of ${d.n} characters${like(top[2])}), not ${mark(mine)}.</li>`;
  };
  const li = line("ini", sp.ini, "Initial", (r) => r && `${r}-`) + line("rime", sp.fin, "Rhyme", (r) => r && `-${showFin(lang, r)}`);
  return li ? `<h4>How regular is it?</h4><ul class="t-ev">${li}</ul><p class="t-small">Counted from the readings in this app: characters with one Middle Chinese reading and one ${esc(n.name)} reading${lang === "nan" ? " (literary)" : ""}. <a href="#/sounds/${lang}">See every correspondence</a></p>` : "";
}

/** Later changes inside Japanese, where the pre-1946 spelling records them. */
function laterJapanese(e, n, mark) {
  const out = [];
  for (const r of onyomi(e, n.ja || [])) {
    if (!r.old) continue;
    const why = [];
    if (/^[kg]wa/.test(r.oldRom)) why.push(`kwa → ka, kept in some speech into the 19th century${mark(["labrune"])}`);
    if (/a[u]$/.test(r.oldRom)) why.push(`au → a long open ō, later one sound with ō from ou${mark(["yamaguchi"])}`);
    else if (/eu$/.test(r.oldRom)) why.push(`eu → yō${mark(["yamaguchi"])}`);
    else if (/[aeiou]fu$/.test(r.oldRom)) why.push("-fu (older -pu) lost its consonant, and the two vowels became one long one");
    if (/^d[iy]/.test(r.oldRom)) why.push("ぢ and じ fell together");
    if (/^w[ieo]/.test(r.oldRom)) why.push("w- was lost before i, e and o");
    out.push(`<li><span class="han">${esc(r.old)}</span> ${esc(r.oldRom)} → <span class="han">${esc(r.kana)}</span> ${esc(r.rom)}${why.length ? `: ${why.join("; ")}` : ""}.</li>`);
  }
  return out.length ? `<h4>Later, inside Japanese</h4><ul>${out.join("")}</ul>` : "";
}

export function bindTree(root, e) {
  const poses = (e.v?.[D.colIdx("Middle Chinese (position)")] || []).map((r) => r.t);
  const mcIPA = (e.v?.[D.colIdx("Middle Chinese (Baxter)")] || []).map((r) => r.t);
  const man = (e.v?.[D.colIdx("Mandarin")] || [])[0]?.t || "";
  let C = null;
  /** The Middle Chinese reading a box goes back to: its own reading's best
   *  fit; for a box with no counts, the one Mandarin's first reading fits.
   *  -1 = can't tell. */
  const sourceIdx = (n) => {
    if (poses.length < 2) return poses.length - 1;
    if (!C) return -1;
    const own = CORR[n.id] ? n : BY_ID.man, r = mainReading(e, own);
    return sourceOf(C, CORR[own.id][0], r.sp, r.c, poses);
  };
  const detail = root.querySelector("#tree-detail");
  // the button: draw the tree again with or without the less common dialects,
  // keeping the period, the sideways scroll and the open explanation
  const more = root.querySelector("#t-more");
  more?.addEventListener("click", () => {
    const card = root.querySelector(".tree-card"), left = root.querySelector(".tree-scroll").scrollLeft;
    const period = root.querySelector('[data-period][aria-pressed="true"]')?.dataset.period;
    const node = root.querySelector(".t-node.sel")?.dataset.node, edge = root.querySelector("[data-edge].sel")?.dataset.edge;
    const text = detail.innerHTML;
    card.innerHTML = treeHTML(e, e.ch || "", more.getAttribute("aria-expanded") !== "true");
    bindTree(root, e);
    if (period) root.querySelector(`[data-period="${period}"]`).click();
    const box = node && root.querySelector(`.t-node[data-node="${node}"]`);
    if (box) {
      box.classList.add("sel");
      if (edge) root.querySelector(`[data-edge="${edge}"]`)?.classList.add("sel");
      root.querySelector("#tree-detail").innerHTML = text;
    }
    root.querySelector(".tree-scroll").scrollLeft = left;
    root.querySelector("#t-more").focus({ preventScroll: true });
  });
  // fade the right edge while more of the tree is off-screen; hide the swipe
  // hint when it all fits
  const sc = root.querySelector(".tree-scroll"), hint = root.querySelector(".tree-hint");
  if (sc) {
    const update = () => {
      if (!sc.clientWidth) return;                        // hidden (list view)
      const can = sc.scrollWidth > sc.clientWidth + 4;
      sc.classList.toggle("can-scroll", can);
      sc.classList.toggle("at-end", sc.scrollLeft + sc.clientWidth >= sc.scrollWidth - 4);
      if (hint) hint.hidden = !can;
    };
    sc.addEventListener("scroll", update, { passive: true });
    if (window.ResizeObserver) new ResizeObserver(update).observe(sc);
    update();
  }
  // (a group's recorded readings aren't what its branches descend from)
  const formOf = (n) => readings(e, n).filter((g) => n.kind !== "group" || /^Proto/.test(g.tag)).flatMap((g) => g.rs.slice(0, 1)).slice(0, 1).map((r) => r.t).join("") || "";
  const kindOf = (n, layer) => layer || n.loan ? ["loan", n.noEdge ? "Changed in Japan" : "Borrowed"] : n.disputed ? ["disputed", "Grouping disputed"] : ["", "Passed down"];
  const show = async (n, from, layer) => {
    if (!C) {
      detail.innerHTML = `<h3>${esc(n.name)} <span class="han">${esc(n.han)}</span></h3><div class="loading"><span class="spinner"></span>Loading…</div>`;
      C = await D.corr().catch(() => null);
    }
    const idx = sourceIdx(n), pos = poses[idx] || "";
    const laws = soundLaws(pos, man);
    root.querySelectorAll(".sel").forEach((x) => x.classList.remove("sel"));
    root.querySelector(`.t-node[data-node="${n.id}"]`)?.classList.add("sel");
    const src = from || (n.parent && !n.noEdge ? BY_ID[n.parent] : null);
    if (src) root.querySelector(`[data-edge="${src.id}>${n.id}"]`)?.classList.add("sel");
    const L = refList(), notes = layer ? [] : laws[n.id] || [];
    const aboutRefs = L.mark(layer ? [] : n.refs);           // numbered from the top
    const li = notes.map((x) => `<li>${esc(x.t)}${L.mark(x.refs)}${x.debated ? `<div class="t-debated"><b>Debated.</b> ${esc(x.debated)}</div>` : x.refs.length ? "" : ' <span class="t-std" title="The standard account. No page was checked for it.">standard account</span>'}</li>`).join("");
    const status = n.kind === "stage" ? "Reconstructed" : n.kind === "group" ? (readings(e, n).map((g) => /^Proto/.test(g.tag) ? "reconstructed ancestor" : "recorded readings").join(" and ").replace(/^./, (x) => x.toUpperCase()) || "A grouping, no recorded reading") : n.id === "sgh" && readings(e, n)[0]?.tag ? "Not recorded for Singapore" : "Recorded";
    const [kc, kt] = kindOf(n, layer);
    // several Middle Chinese readings: name the one this reading goes back to
    const many = poses.length > 1;
    // Min: the everyday reading is the one passed down; the bookish one was borrowed
    const own = n.fam === "min" && !n.kind ? readings(e, n)[0]?.rs || [] : null, min = own?.find((r) => r.k === "v") || own?.[0];
    const a = !src || min?.k === "l" || (min && src.id === "smin" && notFrom(formOf(src), min.t, n.id === "teo")) ? "" : src.id === "emc" ? mcIPA[idx] || "" : many ? "" : formOf(src);
    const b = layer && n.kind ? "" : n.id === "emc" ? mcIPA.join(" · ") || formOf(n) : min?.t || mainReading(e, n).t || formOf(n);
    const way = src ? `<p class="t-way"><span class="pill ${kc}">${kt}</span> ${esc(src.name)}${a ? ` <b>${esc(a)}</b>` : ""} → ${esc(n.name)}${b ? ` <b>${esc(b)}</b>` : ""}</p>` : "";
    const lawHTML = li
      ? `<h4>What changed for this character${pos ? ` <span class="han">(${esc(pos)})</span>` : ""}</h4><ul>${li}</ul>`
      : layer || n.kind || n.noEdge || ["toon", "sj"].includes(n.id) ? "" : pos && !layer ? `<p class="muted">No textbook sound change singles this character out here; its form follows the branch's regular correspondences.</p>` : "";
    const ev = n.id === "pmin" ? minEvidence((e.n?.[D.colIdx("Proto-Min")] || [])[0]) : null;
    const psm = n.id === "smin" && !layer && e.v?.[D.colIdx("Proto-Southern-Min")] ? southernMinEvidence((e.n?.[D.colIdx("Proto-Southern-Min")] || [])[0], e.v[D.colIdx("Proto-Southern-Min")][0].t) : null;
    const old = layer ? "" : n.id === "easmin" && readings(e, n).length ? oldFuzhouSource() : n.id === "smin" && readings(e, n).some((g) => !/^Proto/.test(g.tag)) ? oldHokkienSource() : "";
    const confHTML = psm || old ? `${psm?.line ? `<p class="pm-line">${psm.line}</p>` : ""}${psm?.html || ""}${old}` : !ev ? "" : ev.line ? `<p class="pm-line">${ev.line}</p>${ev.html}`
      : `<p class="muted">${esc(e.ch || "This character")} has no Proto-Min form here: no full form was found in print, and its Min readings don't settle on one.${MIN_NOTES[e.ch] ? ` ${MIN_NOTES[e.ch]}` : ""}</p>`;
    const evidence = layer ? "" : evidenceHTML(e, n, C, pos);
    const which = !many || !C || layer || !(li || CORR[n.id]) ? ""
      : idx < 0 ? `<p class="t-small">${esc(e.ch || "This character")} has ${poses.length} Middle Chinese readings (<span class="han">${esc(poses.join("、"))}</span>), and none clearly fits this one, so no sound changes are given.</p>`
        : `<p class="t-small">${esc(e.ch || "This character")} has ${poses.length} Middle Chinese readings. ${CORR[n.id] ? "This one" : "Mandarin's first reading"} fits <span class="han">${esc(pos)}</span>${mcIPA[idx] ? ` ${esc(mcIPA[idx])}` : ""} best, going by how those sounds usually turned out, so that is the one explained here.</p>`;
    const about = layer ? "Southern Min also borrowed a literary (文讀) layer from the Tang–Song standard, used for reading texts aloud. It sits beside the vernacular (白讀) readings that came down from Proto-Min, which is why one character can have two." : n.about;
    detail.innerHTML = `<h3>${esc(n.name)} <span class="han">${esc(n.han)}</span></h3>
      <p class="t-era">${[layer ? "" : n.era, status].filter(Boolean).map(esc).join(" · ")}</p>${way}
      <p>${esc(about)}${aboutRefs}</p>${confHTML}${lawHTML}${layer ? "" : laterJapanese(e, n, L.mark) + which}
      ${evidence}${L.html()}`;
    const r = detail.getBoundingClientRect();
    if (r.bottom > innerHeight - 70 || r.top < 0) detail.scrollIntoView({ block: "nearest", behavior: "smooth" });
  };
  root.querySelectorAll(".t-node").forEach((b) => b.addEventListener("click", () => show(BY_ID[b.dataset.node])));
  root.querySelectorAll("[data-edge]").forEach((g) => g.addEventListener("click", () => {
    const [a, b] = g.dataset.edge.split(">");
    show(BY_ID[b], BY_ID[a], EXTRA_EDGES.some((x) => x.from === a && x.to === b));
  }));
  // a period: its boxes stay lit, the rest fade
  const text = root.querySelector("#t-period-text"), tree = root.querySelector(".tree");
  root.querySelectorAll("[data-period]").forEach((b) => b.addEventListener("click", () => {
    const on = b.getAttribute("aria-pressed") !== "true";
    root.querySelectorAll("[data-period]").forEach((x) => x.setAttribute("aria-pressed", String(on && x === b)));
    const p = PERIODS.find((x) => x.id === b.dataset.period);
    tree.classList.toggle("dim", on);
    root.querySelectorAll(".t-node").forEach((x) => x.classList.toggle("lit", on && p.nodes.includes(x.dataset.node)));
    text.hidden = !on;
    text.innerHTML = on ? `${esc(p.text)} <span class="t-lit">${NODES.filter((n) => p.nodes.includes(n.id) && root.querySelector(`.t-node[data-node="${n.id}"]`))
      .map((n) => `<button class="chip-btn" data-show="${n.id}">${esc(n.name)}</button>`).join("")}</span>` : "";
    text.querySelectorAll("[data-show]").forEach((x) => x.addEventListener("click", () => show(BY_ID[x.dataset.show])));
    const first = on && [...root.querySelectorAll(".t-node.lit")].sort((x, y) => x.offsetLeft - y.offsetLeft)[0];
    if (first && sc) sc.scrollTo({ left: Math.max(0, first.offsetLeft - 20), behavior: "smooth" });
  }));
}
