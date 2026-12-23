// Reading the historical reconstructions: Old Chinese (Baxter–Sagart 2014,
// Zhengzhang 2003), Middle Chinese (Baxter's system in IPA) and Proto-Min in
// Norman's notation. Each form is split into symbols, every symbol gets a plain-English
// explanation, and the same pass builds a rough respelling an English reader
// can say (*l̥ˤi[n] → "hleen · throaty").
//
// Systems: "bs" Baxter–Sagart, "zz" Zhengzhang, "mc" Middle Chinese, "pm" Proto-Min.

const COMBINING_VOICELESS = /[̥̊]/;   // ̥ ̊
const NONSYL = "̯";                         // ̯

const CONS = {
  p: ["p", "p as in “spin”: no puff of air"],
  t: ["t", "t as in “stop”: no puff of air"],
  k: ["k", "k as in “skin”: no puff of air"],
  b: ["b", "a fully voiced b"],
  d: ["d", "a fully voiced d"],
  g: ["g", "a fully voiced g as in “go”"],
  "ɡ": ["g", "a fully voiced g as in “go”"],
  q: ["k", "a k made further back, at the uvula (like Arabic q)"],
  "ɢ": ["g", "a g made far back, at the uvula"],
  c: ["ky", "a stop between t and k, with the tongue on the hard palate"],
  "ʔ": ["'", "a glottal stop, the catch in “uh-oh”"],
  s: ["s", "s as in “see”"],
  z: ["z", "z as in “zoo”"],
  h: ["h", "h as in “hat”"],
  x: ["kh", "the rasping ch of Scottish “loch”"],
  "χ": ["kh", "a rasping ch made at the uvula, further back than “loch”"],
  "ɣ": ["gh", "a voiced “loch” sound: a soft, gargled g"],
  "ɦ": ["h", "a breathy, voiced h, as in “ahead”"],
  "ɕ": ["sh", "sh with the tongue pushed forward, as in “sheep”"],
  "ʑ": ["zh", "the voiced partner of ɕ: the s in “measure”, tongue forward"],
  "ʂ": ["shr", "sh with the tongue tip curled back (retroflex)"],
  "ʐ": ["zhr", "the voiced partner of ʂ, tongue tip curled back"],
  "ʈ": ["tr", "t with the tongue tip curled back (retroflex)"],
  "ɖ": ["dr", "d with the tongue tip curled back (retroflex)"],
  "ɳ": ["n", "n with the tongue tip curled back (retroflex)"],
  m: ["m", "m as in “me”"],
  n: ["n", "n as in “no”"],
  "ŋ": ["ng", "ng as in “sing”; it can also begin a syllable"],
  "ɲ": ["ny", "ny as in “canyon”"],
  "ȵ": ["ny", "ny as in “canyon”"],
  l: ["l", "l as in “leaf”"],
  r: ["r", "an r, probably tapped or trilled"],
  j: ["y", "y as in “yes”"],
  w: ["w", "w as in “wet”"],
};
const AFFRICATES = {
  ts: ["ts", "ts as in “cats”"], dz: ["dz", "dz as in “adze”"],
  "tɕ": ["ch", "ch as in “cheap”, tongue forward"], "dʑ": ["j", "j as in “jeep”, tongue forward"],
  "tʂ": ["chr", "ch with the tongue tip curled back (retroflex)"], "dʐ": ["jr", "j with the tongue tip curled back"],
};
const VOWELS = {
  i: ["ee", "ee as in “see”"],
  u: ["oo", "oo as in “food”"],
  e: ["e", "e as in “bed”, a little closer (like French é)"],
  o: ["oh", "a pure o, as in “go” without the glide"],
  a: ["ah", "a as in “father”"],
  "ə": ["uh", "uh, the vowel in “about”"],
  "ɨ": ["ih", "a central i, between “ee” and “oo” with spread lips"],
  "ɯ": ["uh", "an “oo” said with spread, unrounded lips"],
  "æ": ["a", "a as in “cat”"],
  "ɛ": ["eh", "e as in “bed”"],
  "ɔ": ["aw", "aw as in “law”"],
  "ɑ": ["ah", "a far back in the mouth, as in “spa”"],
  "ʌ": ["uh", "u as in “cup”"],
  "ɐ": ["uh", "a short, central “uh”, between the vowels of “cut” and “cat”"],
  "ɤ": ["uh", "an o said with unrounded lips, a back “uh”"],
  y: ["ü", "ee said with rounded lips (German ü)"],
  "ø": ["ö", "e said with rounded lips (German ö)"],
};
const SUP = { "¹": 1, "²": 2, "³": 3, "⁴": 4, "⁵": 5, "⁶": 6, "⁷": 7, "⁸": 8 };
const MC_TONE = { 1: "平 level", 2: "上 rising", 3: "去 departing", 4: "入 entering (checked: ends in -p, -t or -k)" };

/** "*l̥ˤi[n] (W dialect: …)" → { form: "*l̥ˤi[n]", note: "W dialect: …" }.
 *  A parenthesis holding prose (spaces, arrows, ?, :) is a note, not markup. */
export function splitNote(t) {
  const notes = [];
  const form = t.replace(/\s*\(([^()]*[\s<>:?!,][^()]*)\)/g, (_, n) => { notes.push(n.trim()); return ""; }).trim();
  return { form, note: notes.join("; ") };
}

/** Merge readings that only differ by a note: same form shown once, notes joined. */
export function mergeForms(rs) {
  const out = [];
  for (const r of rs) {
    const { form, note } = splitNote(r.t);
    const hit = out.find((o) => o.form === form);
    if (hit) { if (note && !hit.notes.includes(note)) hit.notes.push(note); continue; }
    out.push({ ...r, form, notes: note ? [note] : [] });
  }
  return out;
}

function tokenize(s) {
  s = s.normalize("NFD").replace(/[͜͡]/g, "");   // tie bars
  const toks = [];
  for (let i = 0; i < s.length;) {
    const two = s.slice(i, i + 2);
    let base;
    if (AFFRICATES[two]) { base = two; i += 2; } else { base = s[i]; i++; }
    let mods = "";
    while (i < s.length && /[̀-ͯ]/.test(s[i])) { mods += s[i]; i++; }
    toks.push(base + mods);
  }
  return toks;
}


/** Analyse one form. Returns { respell, parts: [[symbol, explanation]] }. */
export function analyse(form, sys) {
  if (sys === "tang") return analyseTang(form);
  if (sys === "pm") return analyseMin(form);
  if (sys === "psm" || sys === "omin") return analyseSouthernMin(form, sys === "omin");
  const toks = tokenize(form);
  const parts = [], seen = new Set();
  const add = (sym, txt) => { const k = sym + "|" + txt; if (!seen.has(k)) { seen.add(k); parts.push([sym, txt]); } };
  let out = "", depth = 0, optional = false, throaty = false, longV = false, sawVowel = false;
  const nextReal = (i) => { for (let j = i + 1; j < toks.length; j++) if (!/^[\])>]$/.test(toks[j])) return toks[j]; return ""; };
  const prevReal = (i) => { for (let j = i - 1; j >= 0; j--) if (!/^[\[(<]$/.test(toks[j])) return toks[j]; return ""; };
  const atEnd = (i) => { const n = nextReal(i); return !n || n === "-" || SUP[n] != null; };

  toks.forEach((tk, i) => {
    const b = tk[0];
    const voiceless = COMBINING_VOICELESS.test(tk);
    const nonsyl = tk.includes(NONSYL);
    if (tk === "*") { add("*", "reconstructed: worked out by comparison, not directly recorded"); return; }
    if (tk === "[") { depth++; add("[ ]", "uncertain: the evidence also allows a different sound here"); return; }
    if (tk === "]") { depth--; return; }
    if (tk === "(") { optional = true; add("( )", "may or may not have been present"); return; }
    if (tk === ")") { optional = false; return; }
    if (tk === "<" || tk === ">") { add("< >", "an infix: a sound inserted inside the word"); return; }
    if (tk === "-") { add("-", "a boundary between the root and a prefix or suffix"); out += "-"; return; }
    if (tk === ".") { add(".", "a loose “preinitial”: a lightly attached consonant before the main syllable, later lost"); return; }
    if (tk === "·") { add("·", "a loose preinitial consonant (Zhengzhang's notation), later lost"); return; }
    if (tk === "'" || tk === "ʼ") {
      if (sys === "zz" && prevReal(i).startsWith("l"))
        add("l'", "Zhengzhang's second l-sound, kept apart from plain l: it became t- / d- in Middle Chinese, where plain l became y-");
      else out += "'";
      return;
    }
    if (tk === "C") { add("C", "some consonant was here, but the evidence doesn't show which"); return; }
    if (tk === "N") { add("N", "a nasal consonant of uncertain type"); out += "n"; return; }
    if (SUP[tk] != null) {
      const n = SUP[tk];
      if (sys === "mc") add(tk, `tone ${n}: ${MC_TONE[n] || ""}`);
      return;
    }
    if (tk === "ʰ") {
      add("ʰ", "aspirated: a strong puff of air after the consonant (respelt h, so “th” is t + puff, not the th of “thin”)");
      if (!/(^|[^t])s$/.test(out)) out += "h";   // s + h would read as English “sh” (ts + h is fine)
      return;
    }
    if (tk === "ʷ") {
      if (sawVowel && atEnd(i) && /(ng|k)$/.test(out)) {   // rounded coda: heard as -wng / -wk
        add("ʷ", "the final consonant is lip-rounded, heard as a w before it (Baxter writes -wng, -wk)");
        if (!/(oo|oh)(ng|k)$/.test(out)) out = out.replace(/(ng|k)$/, "w$1");   // after oo / oh it's already round
      } else { add("ʷ", "lip-rounded: said with rounded lips, like adding a w"); out += "w"; }
      return;
    }
    if (tk === "ʲ") { add("ʲ", "palatalised: with a y-like colour"); out += "y"; return; }
    if (tk === "ˤ") {
      throaty = true;
      add("ˤ", sys === "bs"
        ? "pharyngealised: the throat is tightened while saying the sound, giving a darker, deeper quality. It marks a “type A” syllable in Baxter–Sagart (type B syllables later gained a -y- glide)"
        : "pharyngealised: the throat is tightened, giving a darker, deeper quality");
      return;
    }
    if (tk === "ː") {
      longV = true;
      add("ː", sys === "zz"
        ? "a long vowel. Zhengzhang marks “type A” syllables with vowel length, where Baxter–Sagart writes pharyngealisation ˤ"
        : "a long vowel");
      return;
    }
    if (optional) {                         // uncertain extra sound: explain, don't respell
      const c = CONS[b] || VOWELS[b];
      if (c) add(`(${tk.normalize("NFC")})`, `possibly ${c[1]}`);
      return;
    }
    const sym = tk.normalize("NFC");
    if (AFFRICATES[tk]) { add(sym, AFFRICATES[tk][1]); out += AFFRICATES[tk][0]; return; }
    // i / u next to another vowel is a glide even where it isn't marked as one
    const isV = (t) => !!t && VOWELS[t[0]] && !t.includes(NONSYL);
    if (VOWELS[b] && !nonsyl && "iu".includes(b) && !optional) {
      const nx = toks[i + 1], pv = toks[i - 1];
      const glide = (isV(nx) && nx[0] !== b) ? "on" : (isV(pv) && pv[0] !== b && !"iu".includes(pv[0])) ? "off" : "";
      if (glide) {
        add(sym, `a short glide (${b === "i" ? "y" : "w"}) ${glide === "on" ? "before" : "after"} the main vowel`);
        out += b === "i" ? "y" : "w";
        return;
      }
    }
    if (VOWELS[b] && !nonsyl) {
      sawVowel = true;
      add(sym, VOWELS[b][1]);
      let r = VOWELS[b][0];
      if (r === "e" && atEnd(i)) r = "eh";
      out += r;
      return;
    }
    if (VOWELS[b] && nonsyl) {
      add(sym, `a short glide (${b === "i" ? "y" : "w"}), not a vowel of its own`);
      out += b === "i" ? "y" : b === "u" ? "w" : VOWELS[b][0];
      return;
    }
    const c = CONS[b];
    if (!c) { if (/\S/.test(b)) out += b; return; }
    const final = atEnd(i) && sawVowel;
    if (voiceless) {
      add(sym, `a voiceless ${c[0]}: breathed rather than voiced, like an h and ${c[0]} at once${b === "l" ? " (Welsh “ll”)" : ""}`);
      out += "h" + c[0];
      return;
    }
    // final consonants with a job of their own
    if (final && (sys === "bs" || sys === "zz") && b === "ʔ") {
      add("-ʔ", "a final glottal stop: the source of the later rising tone (上聲)"); out += "'"; return;
    }
    if (final && (sys === "bs" || sys === "zz") && b === "s") {
      add("-s", "a final -s suffix: the source of the later departing tone (去聲)"); out += "s"; return;
    }
    const beforeS = sys === "zz" && sawVowel && toks[i + 1] === "s" && atEnd(i + 1);
    if ((final || beforeS) && sys === "zz" && "bdgɡ".includes(b)) {
      add(`-${sym}`, `a final stop: Zhengzhang writes final stops as -b -d -ɡ (Baxter–Sagart -p -t -k); it was unreleased, like the k in “book” said without letting go`);
      out += { b: "p", d: "t", g: "k", "ɡ": "k" }[b];
      return;
    }
    if (final && "ptk".includes(b)) {
      add(`-${sym}`, `a final ${b}, unreleased (like the k in “book” said without letting go)${sys === "mc" ? ": the entering tone (入聲)" : ""}`);
      out += b; return;
    }
    if (final && b === "j") { add("-j", "a final -y glide, as in “boy”"); out += "y"; return; }
    if (final && b === "w") { add("-w", "a final -w glide, as in “cow”"); out += "w"; return; }
    if (!(sys === "zz" && b === "l" && /^['ʼ]$/.test(toks[i + 1] || ""))) add(sym, c[1]);   // l' explained as one
    out += c[0];
  });
  out = tidy(out.replace(/^-+|-+$/g, "").replace(/-{2,}/g, "-"));
  const tags = [throaty && "throaty", longV && sys === "zz" && "long vowel"].filter(Boolean);
  return { respell: out + (tags.length ? ` · ${tags.join(", ")}` : ""), parts };
}

/** Glides after a vowel, said the English way: ahy → igh (high), ahw → ow
 *  (cow), ohy → oy (boy), ehy → ay (day), aw-ending ohw → oh. */
function tidy(s) {
  return s.replace(/yy+/g, "y")                    // -jie- (清 bjiek): one y-glide, not two
    .replace(/ahy(?![aeiou])/g, "igh").replace(/ahw(?![aeiou])/g, "ow")
    .replace(/ohy(?![aeiou])/g, "oy").replace(/ehy(?![aeiou])/g, "ay").replace(/ohw(?![aeiou])/g, "oh")
    .replace(/eey(?![aeiou])/g, "ee").replace(/oow(?![aeiou])/g, "oo");   // -ij, -uw: the glide is the vowel
}

// ----------------------------------------------------------- Proto-Min --
// Norman's notation (1974, 1981): h after a letter is a puff of air, a leading
// hyphen marks his "softened" initials, š ž tš dž are palatal, and the raised
// letter is a tone class. Brackets are ours: what the dialects compared here
// can't settle (hanzihub/reconstruct.py).
const MIN_INI = {
  p: ["p", "p as in “spin”: no puff of air"], t: ["t", "t as in “stop”: no puff of air"],
  k: ["k", "k as in “skin”: no puff of air"], ts: ["ts", "ts as in “cats”"],
  "tš": ["ch", "roughly ch as in “cheap”, without a puff of air"],
  ph: ["ph", "p with a puff of air, as in “pin” (not an f)"], th: ["th", "t with a puff of air, as in “tin” (not the th of “thin”)"],
  kh: ["kh", "k with a puff of air, as in “kin”"], tsh: ["tsh", "ts with a puff of air"],
  "tšh": ["chh", "ch with a puff of air"],
  b: ["b", "a voiced b"], d: ["d", "a voiced d"], g: ["g", "a voiced g as in “go”"],
  dz: ["dz", "dz as in “adze”"], "dž": ["j", "roughly j as in “jeep”"],
  bh: ["bh", "a voiced b with a puff of air. Every Min dialect has pʰ- here"],
  dh: ["dh", "a voiced d with a puff of air. Every Min dialect has tʰ- here"],
  gh: ["gh", "a voiced g with a puff of air. Every Min dialect has kʰ- here"],
  dzh: ["dzh", "a voiced dz with a puff of air"], "džh": ["jh", "a voiced j with a puff of air"],
  m: ["m", "m as in “me”"], n: ["n", "n as in “no”"], "ŋ": ["ng", "ng as in “sing”, here at the start of the word"], l: ["l", "l as in “leaf”"],
  mh: ["mh", "an m said with a puff of breath: a second series of m, n, ng and l that Norman set up because the dialects split them by tone or sound"],
  nh: ["nh", "an n said with a puff of breath: Norman's second n, kept apart by its tones and by h- in some Southern Min words"],
  "ŋh": ["ngh", "an ng said with a puff of breath: Norman's second ng, which Southern Min turned into h-"],
  lh: ["lh", "an l said with a puff of breath: Norman's second l, which Northern Min (Jian'ou) turned into s-"],
  s: ["s", "s as in “see”"], "š": ["sh", "roughly sh as in “sheep”"], z: ["z", "z as in “zoo”"], "ž": ["zh", "the s in “measure”"],
  x: ["h", "an h made at the back of the mouth, like the ch of Scottish “loch”"], "ɣ": ["gh", "the voiced partner of x: a soft, gargled g"],
  "ɦ": ["h", "a breathy, voiced h, as in “ahead”"], "ʔ": ["'", "a glottal stop, the catch in “uh-oh”"],
};
const MIN_V = {
  a: ["a", "an open a, further forward than ɑ: Norman keeps the two apart"], "ɑ": ["ah", "a far back in the mouth, as in “spa”"],
  e: ["e", "e as in “bed”"], o: ["oh", "a pure o, as in “go” without the glide"], "ə": ["uh", "uh, the vowel in “about”"],
  i: ["ee", "ee as in “see”"], u: ["oo", "oo as in “food”"], y: ["ü", "ee said with rounded lips (German ü)"],
};
const MIN_CLASS = {
  "ᴬ": ["A", "平, the class of Middle Chinese level-tone words"], "ᴮ": ["B", "上, the class of Middle Chinese rising-tone words"],
  "ᶜ": ["C", "去, the class of Middle Chinese departing-tone words"], "ᴰ": ["D", "入, words ending in -p, -t or -k"],
};
const MIN_RE = /^\*(\(-\)|-)?(\(ɦ\)|\[(?:ts|dz|s|z)\]h?|tšh?|džh?|tsh?|dzh?|[pbtdkgmnŋl](?:h|\(h\))?|[szšžxɣɦʔ])?([aɑeoəiuy]+)([mnŋptk]?)([ᴬᴮᶜᴰ])$/;

/** A published beginning "*x-" or ending "*-iaŋ" on its own: explained as part
 *  of a made-up whole word, minus the made-up part. */
function analyseMinPart(form) {
  const REST = "only part of the word is published; the rest isn't known";
  const star = ["*", "reconstructed: worked out by comparison, not directly recorded"];
  if (form === "*∅-") return { respell: "", parts: [star, ["∅-", "the word began with its vowel, with no consonant before it"], ["…", REST]] };
  const ini = form.match(/^\*(.+)-$/), fin = !ini && form.match(/^\*-([aɑeoəiuy]+[mnŋptk]?)$/);
  if (!ini && !fin) return null;
  const whole = analyseMin(ini ? `*${ini[1]}aᴬ` : `*${fin[1]}ᴬ`).parts;
  return whole.length ? { respell: "", parts: [star, ...whole.slice(1, ini ? -2 : -1), ["…", REST]] } : null;
}

function analyseMin(form) {
  const part = analyseMinPart(form.normalize("NFC"));
  if (part) return part;
  const m = form.normalize("NFC").match(MIN_RE);
  if (!m) return { respell: "", parts: [] };
  const [, soft = "", ini = "", vowels, coda, cls] = m;
  const parts = [["*", "reconstructed: worked out by comparison, not directly recorded"]];
  if (soft === "-") parts.push(["-", "a “softened” initial: a series Norman set up because Northern Min gives these words a different tone or a weaker consonant. How it sounded isn't known"]);
  if (soft === "(-)") parts.push(["(-)", "this may have been one of Norman's “softened” initials; the dialects compared here don't show which"]);
  let out = "";
  const open = ini.match(/^\[(.+)\](h?)$/);
  if (ini === "(ɦ)") parts.push(["(ɦ)", "the word may have begun with a breathy, voiced h; the dialects compared here don't show it"]);
  else if (open) {
    const a = open[1] + open[2], b = a.replace("s", "š").replace("z", "ž");
    parts.push([ini, `${a} or ${b}: ${MIN_INI[a][1]}, or ${MIN_INI[b][1]}. The dialects compared here don't separate the two`]);
    out = MIN_INI[a][0];
  } else if (ini.endsWith("(h)")) {
    const a = ini.slice(0, -3);
    parts.push([ini, `${MIN_INI[a][1]}. Norman has two series, ${a} and ${a}h (with a puff of breath); the dialects compared here don't show which this was`]);
    out = MIN_INI[a][0];
  } else if (ini) { parts.push([ini, MIN_INI[ini][1]]); out = MIN_INI[ini][0]; }
  // the main vowel is the most open one; i u y around it are glides
  const vs = [...vowels];
  let main = vs.findIndex((v) => !"iuy".includes(v));
  if (main < 0) main = 0;
  vs.forEach((v, i) => {
    if (i === main) {
      parts.push([v, MIN_V[v][1]]);
      out += v === "e" && i === vs.length - 1 && !coda ? "eh" : v === "a" && (i === vs.length - 1 && !coda || vs[i + 1]) ? "ah" : MIN_V[v][0];
    } else if (v === "y") { parts.push([v, "a short glide with rounded lips, like ü, before the main vowel"]); out += "ü"; }
    else {
      const on = i < main;
      parts.push([v, `a short glide (${v === "i" ? "y" : "w"}) ${on ? "before" : "after"} the main vowel`]);
      out += v === "i" ? "y" : "w";
    }
  });
  if (coda) {
    parts.push([`-${coda}`, "ptk".includes(coda) ? `a final ${coda}, unreleased (like the k in “book” said without letting go)` : `a final ${coda === "ŋ" ? "ng as in “sing”" : coda}`]);
    out += coda === "ŋ" ? "ng" : coda;
  }
  parts.push([cls, `tone class ${MIN_CLASS[cls][0]}: ${MIN_CLASS[cls][1]}. A class, not a pitch: how the Proto-Min tones sounded isn't known`]);
  return { respell: tidy(out), parts };
}

// -------------------------------------------------- Proto-Southern-Min --
// Kwok's notation (2018): IPA with the eight traditional tone classes as numbers.
// The recorded old Min readings ("omin") are written the same way.
const SMIN_INI = {
  p: ["p", "p as in “spin”: no puff of air"], t: ["t", "t as in “stop”: no puff of air"], k: ["k", "k as in “skin”: no puff of air"],
  ts: ["ts", "ts as in “cats”"], "pʰ": ["ph", "p with a puff of air, as in “pin” (not an f)"],
  "tʰ": ["th", "t with a puff of air, as in “tin” (not the th of “thin”)"], "kʰ": ["kh", "k with a puff of air, as in “kin”"],
  "tsʰ": ["tsh", "ts with a puff of air"], b: ["b", "a voiced b"], d: ["d", "a voiced d"], "ɡ": ["g", "a voiced g as in “go”"], z: ["z", "z as in “zoo”"],
  m: ["m", "m as in “me”"], n: ["n", "n as in “no”"], "ŋ": ["ng", "ng as in “sing”, here at the start of the word"],
  mh: ["mh", "an m said with a puff of breath: some dialects now have m- here, others h-"],
  nh: ["nh", "an n said with a puff of breath: some dialects now have n- here, others h-"],
  "ŋh": ["ngh", "an ng said with a puff of breath: some dialects now have ng- here, others h-"],
  l: ["l", "l as in “leaf”"], s: ["s", "s as in “see”"], h: ["h", "h as in “hat”"], dz: ["dz", "dz as in “adze”"],
};
const SMIN_V = {
  a: "ah, as in “spa”", e: "e as in “bed”", i: "ee as in “see”", o: "a pure o, as in “go” without the glide", u: "oo as in “food”",
  "ɔ": "aw, as in “law”", "ɛ": "an open e, as in “bed”", y: "ee said with rounded lips (German ü)",
  "ø": "e said with rounded lips (German ö)", "ɯ": "oo said with the lips spread, not rounded", "ɿ": "a buzzing vowel held after s or ts, as in Mandarin sī 絲",
};
const SMIN_SAY = {
  iau: "yow", uai: "wye", ioi: "yoy", uoi: "woy", au: "ow", ai: "eye", oi: "oy", ou: "oh", ui: "wee", iu: "yoo", ia: "yah", io: "yoh",
  ie: "yeh", ieu: "yeh-oo", eu: "eh-oo", ei: "ay", uei: "way", ya: "ü-ah", y: "ü", "ɔ": "aw", "iɔ": "yaw", "ɔu": "aw-oo", "ɛ": "eh",
  ua: "wah", ue: "weh", uo: "woh", "uø": "wö", a: "ah", e: "eh", i: "ee", o: "oh", u: "oo", "ø": "ö", "ɯ": "uh", "ɿ": "zz", "": "",
};
const SMIN_END = {
  m: ["m", "a final m"], n: ["n", "a final n"], "ŋ": ["ng", "a final ng, as in “sing”"],
  p: ["p", "a final p, cut off without a release"], t: ["t", "a final t, cut off without a release"], k: ["k", "a final k, cut off without a release"],
  "ʔ": ["'", "a glottal stop: the vowel is cut short, like the catch in “uh-oh”"],
  "mʔ": ["m'", "a final m, cut short"], "ŋʔ": ["ng'", "a final ng, cut short"],
};
const SMIN_TONE = ["陰平", "陽平", "陰上", "陽上", "陰去", "陽去", "陰入", "陽入"];
const SMIN_RE = /^(\*?)(tsʰ|ts|dz|[ptk]ʰ|[mnŋ]h|[ptkbdɡmnŋlshz])??([aeiouyøɔɛɯɿ\u0303]*)(mʔ|ŋʔ|[mnŋptkʔ])?([1-8])$/;

function analyseSouthernMin(form, recorded) {
  const m = form.normalize("NFD").replace(/[\u030d\u0329]/g, "").match(SMIN_RE);
  if (!m) return { respell: "", parts: [] };
  const [, star, ini = "", marked, coda = "", tone] = m, vowels = marked.replace(/\u0303/g, ""), nasal = vowels !== marked;
  const parts = star ? [["*", "reconstructed: worked out by comparison, not directly recorded"]] : [];
  if (ini) parts.push([`${ini}-`, SMIN_INI[ini][1]]);
  for (const c of new Set(vowels)) parts.push([c, SMIN_V[c]]);
  if (nasal) parts.push(["◌̃", "said through the nose, like French “bon”: there is no n at the end"]);
  if (coda) parts.push(vowels ? [`-${coda}`, SMIN_END[coda][1]] : [coda, `${coda[0] === "m" ? "an m" : "an ng"} hummed as the vowel of the syllable`]);
  parts.push([tone, recorded ? `tone class ${tone}, ${tone === "3" ? "上" : SMIN_TONE[tone - 1]}. A class, not a pitch`
    : `tone class ${tone}, ${SMIN_TONE[tone - 1]}. A class, not a pitch, and not today's Taiwanese tone number (there 2 is 陰上)`]);
  return { respell: `${ini ? SMIN_INI[ini][0] : ""}${SMIN_SAY[vowels] ?? vowels}${nasal ? "ⁿ" : ""}${coda ? SMIN_END[coda][0] : ""}`, parts };
}

// ---------------------------------------------------------------- Tang --
// Stimson's Late Middle Chinese spelling (T'ang Poetic Vocabulary, 1976, as
// given in Unihan kTang). It is pinyin-like: b d g are PLAIN (unaspirated)
// p t k, p t k carry a puff of air, and bh dh gh are the voiced (濁) initials.
// Each initial's Middle Chinese value was checked against the 音韻地位 of the
// characters in this dataset. [spelling, respelling, explanation]
const TANG_INI = [
  ["jrh", "jr", "a voiced j with the tongue tip curled back (Middle Chinese 崇 initial)"],
  ["jh", "j", "a voiced j, as in “jeep” (Middle Chinese 船 initial)"],
  ["dzh", "dz", "dz, voiced (Middle Chinese 從 initial)"],
  ["djh", "dr", "a voiced d with the tongue tip curled back (Middle Chinese 澄 initial)"],
  ["bh", "b", "a voiced b (Middle Chinese 並 initial); Stimson writes voiced sounds with h"],
  ["dh", "d", "a voiced d (Middle Chinese 定 initial)"],
  ["gh", "g", "a voiced g (Middle Chinese 羣 initial)"],
  ["dj", "tr", "a plain t with the tongue tip curled back (Middle Chinese 知 initial)"],
  ["tj", "trh", "an aspirated t with the tongue tip curled back (Middle Chinese 徹 initial)"],
  ["tz", "ts", "ts as in “cats”, no puff of air (Middle Chinese 精 initial)"],
  ["ts", "tsh", "ts with a puff of air (Middle Chinese 清 initial)"],
  ["ch", "chh", "ch with a puff of air (Middle Chinese 昌 / 初 initials)"],
  ["zh", "zh", "a voiced sh, like the s in “measure” (Middle Chinese 常 initial)"],
  ["sh", "sh", "sh as in “she” (Middle Chinese 書 / 生 initials)"],
  ["nj", "ny", "ny as in “canyon” (Middle Chinese 日 initial)"],
  ["ng", "ng", "ng as in “sing”, here at the start of a syllable (Middle Chinese 疑 initial)"],
  ["b", "p", "a plain p, no puff of air (Middle Chinese 幫 initial); Stimson spells it b, as pinyin does"],
  ["p", "ph", "p with a puff of air (Middle Chinese 滂 initial)"],
  ["d", "t", "a plain t, no puff of air (Middle Chinese 端 initial); spelt d, as in pinyin"],
  ["t", "th", "t with a puff of air (Middle Chinese 透 initial)"],
  ["g", "k", "a plain k, no puff of air (Middle Chinese 見 initial); spelt g, as in pinyin"],
  ["k", "kh", "k with a puff of air (Middle Chinese 溪 initial)"],
  ["j", "ch", "a plain ch, no puff of air (Middle Chinese 章 / 莊 initials); spelt j, as in pinyin"],
  ["q", "'", "a glottal stop, the catch in “uh-oh” (Middle Chinese 影 initial)"],
  ["x", "kh", "the rasping ch of Scottish “loch” (Middle Chinese 曉 initial)"],
  ["h", "h", "a voiced, breathy h (Middle Chinese 匣 / 云 initials)"],
  ["z", "z", "z as in “zoo” (Middle Chinese 邪 initial)"],
  ["s", "s", "s as in “see”"],
  ["m", "m", "m as in “me”"],
  ["n", "n", "n as in “no”"],
  ["l", "l", "l as in “leaf”"],
];
const TANG_V = {
  a: ["ah", "a as in “father”"], "ɑ": ["ah", "a far back in the mouth, as in “spa”"],
  "æ": ["a", "a as in “cat”"], "ɛ": ["eh", "e as in “bed”"], E: ["eh", "an e-type vowel (Stimson's E)"],
  e: ["e", "e as in “bed”, a little closer (like French é)"], "ə": ["uh", "uh, the vowel in “about”"],
  i: ["ee", "ee as in “see”"], o: ["oh", "a pure o, as in “go”"], u: ["oo", "oo as in “food”"],
};
const TANG_TONE = { "\u0300": ["◌̀", "a grave accent marks the departing tone (去聲)"],
                    "\u030C": ["◌̌", "a caron marks the rising tone (上聲)"] };

/** Unihan kTang can hold several space-separated readings, and lists a
 *  reading both with and without Stimson's * ("*qit qit"): split them, and
 *  show each reading once (starred if any copy is). */
export function tangReadings(rs) {
  const all = rs.flatMap((r) => r.t.split(/\s+/).filter(Boolean).map((t) => ({ ...r, t })));
  const starred = new Set(all.filter((r) => r.t.startsWith("*")).map((r) => r.t.slice(1)));
  return mergeForms(all.filter((r) => r.t.startsWith("*") || !starred.has(r.t)));
}

function analyseTang(form) {
  const parts = [], seen = new Set();
  const add = (sym, txt) => { const k = sym + "|" + txt; if (!seen.has(k)) { seen.add(k); parts.push([sym, txt]); } };
  let s = form.trim().normalize("NFD"), out = "", tone = "";
  if (s.startsWith("*")) {
    add("*", "Stimson's mark for a reading that is common in Tang poetry; here it does not mean “reconstructed”");
    s = s.slice(1);
  }
  const ini = TANG_INI.find(([sp]) => s.startsWith(sp) && !(sp === "ts" && s.startsWith("tsh")));
  if (ini) {
    add(ini[0], ini[2]); out += ini[1]; s = s.slice(ini[0].length);
    if (s.startsWith("r")) {        // shr, jr, chr…: the retroflex 莊 series
      add(ini[0] + "r", "r after the consonant: the tongue tip curled back (retroflex; Middle Chinese 莊 series)");
      out += "r"; s = s.slice(1);
    }
  }
  else if (/^[aɑæɛEeəiou]/.test(s)) add("(none)", "no initial consonant (Middle Chinese 以 initial, a y- sound)");
  let sawV = false;
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (TANG_TONE[c]) { tone = c; add(...TANG_TONE[c]); continue; }
    if (c === "(" ) { const j = s.indexOf(")", i); add(s.slice(i, j + 1).normalize("NFC"), "may or may not have been present"); i = j; continue; }
    if (c === "y" || ((c === "i" || c === "u") && !sawV && /[aɑæɛEeəiou]/.test(s[i + 1] || "") && s[i + 1] !== c)) {
      add(c === "y" ? "y" : `${c}-`, `a short glide (${c === "u" ? "w" : "y"}) before the main vowel`);
      out += c === "u" ? "w" : "y"; continue;
    }
    const v = TANG_V[c];
    if (v) {
      sawV = true; add(c, v[1]);
      // e / E with nothing after read "eh"; before a consonant plain e (bed)
      out += v[0] === "e" && !/[a-z]/i.test(s.slice(i + 1).replace(/[̀-ͯ]/g, "")) ? "eh" : v[0];
      continue;
    }
    const rest = s.slice(i);
    if (rest.startsWith("ng")) { add("-ng", "a final ng as in “sing”"); out += "ng"; i++; continue; }
    if ("ptk".includes(c)) { add(`-${c}`, `a final ${c}, unreleased (like the k in “book” said without letting go): the entering tone (入聲)`); out += c; continue; }
    if ("nm".includes(c)) { add(`-${c}`, `a final ${c}`); out += c; continue; }
    out += c;
  }
  // a vowel ending in i / u after the main vowel is a glide: respell -y / -w
  out = tidy(out.replace(/(a|ah|eh|e|uh|oh)ee$/, "$1y").replace(/(a|ah|eh|e|uh|ee|oh)oo$/, "$1w").replace(/ooo$/, "ou"));
  if (!tone && !/[ptk]$/.test(out)) add("(no mark)", "no tone mark: the level tone (平聲)");
  return { respell: out + (tone ? ` · ${tone === "\u0300" ? "falling" : "rising"}` : ""), parts };
}

export const SYSTEM_NAME = { bs: "Baxter–Sagart", zz: "Zhengzhang", mc: "Middle Chinese (Baxter, IPA)", pm: "Proto-Min (Norman's notation)", psm: "Proto-Southern-Min (Kwok's notation)", omin: "Old Min (IPA)", tang: "Stimson (Tang)" };

// Hangul syllable → Revised Romanization (single syllables, no assimilation),
// as on the character page: 행 haeng, 금 geum, 김 gim.
const RR_I = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"];
const RR_V = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu", "ui", "i"];
const RR_F = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t"];
export function hangulRR(s) {
  return [...s].map((ch) => {
    const c = ch.codePointAt(0) - 0xac00;
    return c >= 0 && c < 11172 ? RR_I[Math.floor(c / 588)] + RR_V[Math.floor((c % 588) / 28)] + RR_F[c % 28] : ch;
  }).join("");
}

// -------------------------------------------------------------- kana --
// kana → Hepburn as typed (long vowels as written: びょう byou)
const KANA = (() => {
  const rows = {
    "": "あいうえお", k: "かきくけこ", s: "さしすせそ", t: "たちつてと", n: "なにぬねの",
    h: "はひふへほ", m: "まみむめも", y: "や ゆ よ", r: "らりるれろ", w: "わゐ ゑを",
    g: "がぎぐげご", z: "ざじずぜぞ", d: "だぢづでど", b: "ばびぶべぼ", p: "ぱぴぷぺぽ",
  };
  const m = {};
  for (const [c, ks] of Object.entries(rows))
    [...ks].forEach((k, i) => { if (k !== " ") m[k] = c + "aiueo"[i]; });
  Object.assign(m, { し: "shi", ち: "chi", つ: "tsu", ふ: "fu", じ: "ji", ぢ: "ji", づ: "zu",
    ゐ: "i", ゑ: "e", を: "o", ん: "n", ぁ: "a", ぃ: "i", ぅ: "u", ぇ: "e", ぉ: "o" });
  return m;
})();
const SMALL_Y = { ゃ: "a", ゅ: "u", ょ: "o" };
export const toHira = (s) => s.replace(/[ァ-ヶ]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0x60));
export function kanaRomaji(kana) {
  const h = toHira(kana).replace(/[.\-・]/g, "");
  let out = "", dbl = false;
  for (let i = 0; i < h.length; i++) {
    const c = h[i];
    if (c === "っ") { dbl = true; continue; }
    if (c === "ー") { out += out.slice(-1); continue; }
    let r = KANA[c];
    if (r == null) { out += c; continue; }
    const sm = SMALL_Y[h[i + 1]];
    if (sm && r.endsWith("i") && r !== "i") {     // きゃ kya, しゃ sha, じゃ ja
      r = /^(sh|ch|j)/.test(r) ? r.slice(0, -1) + sm : r.slice(0, -1) + "y" + sm;
      i++;
    }
    if (dbl) { out += r.startsWith("ch") ? "t" : r[0]; dbl = false; }
    out += r;
  }
  return dbl ? out + "-" : out;     // ガッ: a geminating form (gat-, gak-)
}
export const isKata = (s) => /[ァ-ヶ]/.test(s) && !/[ぁ-ゖ]/.test(s);
