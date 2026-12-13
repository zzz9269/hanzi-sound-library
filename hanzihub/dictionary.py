"""Dictionary mode: build compact per-language dictionaries from open sources.

    python -m hanzihub.dictionary [--src C:/Users/zacha/hanzi-dict-src] [zh ja ko vi]

Reads the raw downloads (kept OUTSIDE the repo: about 2 GB, see DATA_SOURCES.md)
and writes data/dict/<lang>.jsonl.gz, one entry per line, which are committed.
hanzihub.build_web turns those into the web app's shards and search index
(CI never sees the raw files).

Sources
  zh  CC-CEDICT (Mandarin), CC-Canto + its Cantonese readings for CC-CEDICT,
      English Wiktionary via kaikki.org (readings in every variety, labelled
      senses, examples), Tatoeba sentences (cmn, yue, nan, wuu, hak)
  ja  JMdict (EDRDG), English Wiktionary (examples), Tatoeba (jpn)
  ko  English Wiktionary (hanja, senses, examples), Tatoeba (kor)
  vi  English Wiktionary (chữ Hán / chữ Nôm, senses, examples), Tatoeba (vie)

Entry shape (short keys keep the shards small):
  h   headword (Chinese: traditional; Japanese: first kanji form or kana;
      Korean: hangul; Vietnamese: quốc ngữ)
  a   other written forms [[form, label]] — simplified, kana, hanja, chữ Nôm …
  r   readings {variety: [reading …]}
  d   definition blocks, one per source:
      {"src": "CC-CEDICT", "r": reading this block is for (optional),
       "s": [{"p": part of speech, "l": [labels], "g": gloss, "x": [examples]}]}
  x   extra example sentences (Tatoeba) [{"t": text, "e": English}]
  f   commonness rank (lower = more common; absent = unknown)
Example: {"t": text, "r": romanisation, "e": English}
"""
from __future__ import annotations

import bz2
import collections
import gzip
import io
import json
import re
import sys
import tarfile
import unicodedata
import zipfile
from pathlib import Path

from . import ko_hanja, ko_rom

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "dict"
DEFAULT_SRC = Path.home() / "hanzi-dict-src"

KAIKKI = {"zh": "kaikki.org-dictionary-Chinese.jsonl", "ja": "kaikki.org-dictionary-Japanese.jsonl",
          "ko": "kaikki.org-dictionary-Korean.jsonl", "vi": "kaikki.org-dictionary-Vietnamese.jsonl"}
TATOEBA_LANGS = {"zh": ["cmn", "yue", "nan", "wuu", "hak"], "ja": ["jpn"], "ko": ["kor"], "vi": ["vie"]}
TATOEBA_LABEL = {"cmn": "Mandarin", "yue": "Cantonese", "nan": "Hokkien", "wuu": "Wu", "hak": "Hakka"}

# ------------------------------------------------------------------ pinyin --
_MARKS = {"a": "āáǎà", "e": "ēéěè", "i": "īíǐì", "o": "ōóǒò", "u": "ūúǔù", "ü": "ǖǘǚǜ"}


def _syl_marks(syl: str) -> str:
    m = re.fullmatch(r"([a-zü]+)([1-5])", syl)
    if not m:
        return syl
    s, t = m.group(1), int(m.group(2))
    if t == 5:
        return s
    i = s.find("a") if "a" in s else s.find("e") if "e" in s else \
        s.find("o") if "ou" in s else max(s.rfind(v) for v in "iouü")
    return s if i < 0 else s[:i] + _MARKS[s[i]][t - 1] + s[i + 1:]


def cedict_pinyin(py: str) -> str:
    """CEDICT 'Bei3 jing1' → 'Běijīng'; 'xing2 ren2' → 'xíngrén'; keeps
    capitals and separates syllables only where pinyin would (xī'ān)."""
    out = []
    for raw in py.replace("u:", "ü").replace("U:", "Ü").split():
        cap = raw[:1].isupper()
        low = raw.lower()
        if not re.fullmatch(r"[a-zü]+[1-5]", low):
            out.append(raw if raw not in ",·" else " ")
            continue
        s = _syl_marks(low)
        if out and out[-1] and out[-1][-1:].isalpha() and s[0] in "aeoāáǎàēéěèōóǒò":
            s = "'" + s
        out.append(s[:1].upper() + s[1:] if cap else s)
    return re.sub(r"\s+", " ", "".join(x if x != " " else " " for x in out)).strip()


_CEDICT_LINE = re.compile(r"^(\S+) (\S+) \[([^\]]*)\](?: \{([^}]*)\})? /(.*)/\s*$")


def read_cedict_like(lines):
    """(trad, simp, pinyin, jyutping, [glosses]) from CC-CEDICT-format lines
    (CC-Canto and the Cantonese readings file add {jyutping})."""
    for line in lines:
        if line.startswith("#"):
            continue
        m = _CEDICT_LINE.match(line.rstrip("\n"))
        if not m:
            continue
        trad, simp, py, jp, gl = m.groups()
        yield trad, simp, py, (jp or "").strip(), [g for g in gl.split("/") if g]


# ---------------------------------------------------------------- tatoeba ---
def tatoeba(src: Path, langs: list[str]) -> dict[str, list[tuple[str, str]]]:
    """{lang: [(sentence, English translation)]} for sentences that have an
    English translation (Tatoeba, CC BY 2.0 FR)."""
    want: dict[int, tuple[str, str]] = {}
    for l in langs:
        p = src / f"{l}_sentences.tsv.bz2"
        if not p.exists():
            continue
        with bz2.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 3:
                    want[int(parts[0])] = (l, parts[2])
    eng_ids = collections.defaultdict(list)
    with tarfile.open(src / "links.tar.bz2", "r:bz2") as tf:
        member = next(m for m in tf.getmembers() if m.name.endswith("links.csv"))
        with io.TextIOWrapper(tf.extractfile(member), encoding="utf-8") as f:
            for line in f:
                a, _, b = line.rstrip("\n").partition("\t")
                a = int(a)
                if a in want:
                    eng_ids[int(b)].append(a)
    out = collections.defaultdict(list)
    seen = set()
    with bz2.open(src / "eng_sentences.tsv.bz2", "rt", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                continue
            for sid in eng_ids.get(int(parts[0]), ()):
                if sid in seen:
                    continue
                seen.add(sid)
                l, text = want[sid]
                out[l].append((text, parts[2]))
    return out


_EN_STOP = set("the and for with from that this one one's sth something somebody someone used "
               "also etc not are was were has have had his her its their our your you who what "
               "which into onto out off over under very more most some any all".split())


def _stems(e: dict) -> set[str]:
    """Crude English stems of an entry's glosses: "schools" and "school"
    both give "scho"."""
    out = set()
    for b in e.get("d", []):
        for s in b.get("s", []):
            for w in re.findall(r"[a-z]{3,}", re.sub(r"\([^)]*\)", " ", s.get("g", "").lower())):
                if w not in _EN_STOP:
                    out.add(w[:4])
    return out


def translation_fits(e: dict, eng: str) -> bool:
    """A sentence is kept as an example only if its English translation
    shares a word with the entry's glosses: a word found by splitting the
    sentence wrongly (你好香 "you smell good" is 你 好香, not 你好) fails."""
    stems = _stems(e)
    return any(t[:4] in stems for t in re.findall(r"[a-z]{3,}", (eng or "").lower()))


def attach_examples(entries: dict, sentences, tokens, per_entry: int = 3, min_len: int = 1):
    """Give each entry up to ``per_entry`` of the shortest sentences that
    contain its headword as a whole token (``tokens(sentence)`` → set of
    tokens). Returns {headword: count of sentences containing it} as a rough
    commonness signal."""
    hits = collections.defaultdict(list)
    for text, eng in sentences:
        if len(text) > 60:
            continue
        for tok in tokens(text):
            if tok in entries and len(tok) >= min_len and translation_fits(entries[tok], eng):
                hits[tok].append((len(text), text, eng))
    counts = {}
    for h, lst in hits.items():
        counts[h] = len(lst)
        lst.sort()
        seen, keep = set(), []
        for _, t, e in lst:
            # "你好。" only repeats the headword: not an example of its use
            if re.sub(r"[\W_]", "", t) == h:
                continue
            if t not in seen:
                seen.add(t)
                keep.append({"t": t, "e": e})
            if len(keep) == per_entry:
                break
        entries[h].setdefault("x", []).extend(keep)
    return counts


# --------------------------------------------------------------- wiktionary --
def kaikki_lines(path: Path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except ValueError:
                return                                    # a partial download


_FORM_OF = re.compile(r"^(alternative|obsolete|archaic|dated|nonstandard|"
                      r"simplified|traditional|variant|eye dialect|abbreviation|"
                      r"misspelling|alternative spelling|romanization|"
                      r"Hán tự form|Nôm form|hanja form|kyūjitai form)", re.I)


def wikt_senses(d: dict, *, ex_filter=None) -> list[dict]:
    """Senses of one kaikki entry, each {"g", "l", "x"} — gloss with its
    labels pulled out ("(Cantonese) to eat" → l=["Cantonese"], g="to eat")."""
    out = []
    for s in d.get("senses", []):
        raw = (s.get("raw_glosses") or s.get("glosses") or [""])[0].strip()
        if not raw or "no-gloss" in (s.get("tags") or []):
            continue
        labels = []
        m = re.match(r"^\(([^()]*)\)\s*", raw)
        if m:
            labels = [x.strip() for x in m.group(1).split(",") if x.strip()]
            raw = raw[m.end():]
        ex = []
        for e in s.get("examples", []):
            if ex_filter and not ex_filter(e):
                continue
            t = (e.get("text") or "").strip()
            if not t or len(t) > 90:
                continue
            item = {"t": t}
            if e.get("roman"):
                item["r"] = e["roman"].strip()
            eng = (e.get("english") or e.get("translation") or "").strip()
            if eng:
                item["e"] = eng
            if item not in ex:
                ex.append(item)
            if len(ex) == 3:
                break
        sense = {"g": raw}
        if labels:
            sense["l"] = labels
        if ex:
            sense["x"] = ex
        if "form_of" in s or "alt_of" in s:
            sense["fo"] = 1
        out.append(sense)
    return out


_IS_HAN = re.compile("[㐀-鿿豈-﫿\U00020000-\U0003ffff]")


def write(lang: str, entries) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / f"{lang}.jsonl.gz"
    n = 0
    with gzip.open(p, "wt", encoding="utf-8", compresslevel=9) as f:
        for e in entries:
            # an entry with no meaning at all (啤啤夫) would show "No definitions"
            if not any(s.get("g") for b in e.get("d") or [] for s in b.get("s") or []):
                continue
            f.write(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n")
            n += 1
    print(f"[dict] {lang}: {n:,} entries → {p} ({p.stat().st_size / 1e6:.1f} MB)")
    return p


# ------------------------------------------------------------------ Chinese --
_TW_PLACES = {"Taipei", "Kaohsiung", "Tainan", "Taichung", "Hsinchu", "Lukang", "Sanxia",
              "Yilan", "Taiwan", "Taiwanese", "Penghu", "Magong", "Kinmen"}


_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _merge_blocks(blocks: list[dict]) -> list[dict]:
    """One block per source + reading (CC-Canto lists 食飯 twice)."""
    out, at = [], {}
    for b in blocks:
        k = (b.get("src"), b.get("r"), b.get("p")) if b.get("r") else None
        if k and k in at:
            have = at[k]["s"]
            for s in b["s"]:
                if not any(s.get("g") == h.get("g") for h in have):
                    have.append(s)
            continue
        if k:
            at[k] = b
        out.append(b)
    return out


def zh_readings(sounds: list[dict]) -> dict[str, list[str]]:
    """One place per variety, as the rest of the app: Mandarin (Standard
    pinyin), Cantonese (Guangzhou Jyutping), Hokkien (Taiwanese POJ where the
    page gives it, else Wiktionary's general Hokkien POJ as "hg"), Teochew
    (Peng'im), Hakka (Sixian Pha̍k-fa-sṳ), Wu (Shanghai Wugniu)."""
    r = collections.defaultdict(list)

    def add(k, v):
        for x in re.split(r"\s*/\s*|,\s+", v or ""):
            x = re.sub(r"\s*\(.*?\)\s*$", "", x).strip()
            if k == "y":          # sik⁶ faan⁶ → sik6 faan6, as CC-Canto writes it
                x = x.translate(_SUP)
            if x and x not in r[k] and len(r[k]) < 3:
                r[k].append(x)
    # Taiwanese forms in Wiktionary's order, "Taiwan (variant)" last
    # (大學 tāi-ha̍k, then tōa-o̍h)
    tw = []
    for s in sounds:
        p, tags, raw = s.get("zh_pron"), set(s.get("tags") or []), set(s.get("raw_tags") or [])
        if not p:
            continue
        if {"Mandarin", "Standard", "Pinyin"} <= tags and len(tags) == 3:
            add("m", p)
        elif {"Cantonese", "Guangzhou", "Jyutping"} <= tags:
            add("y", p)
        elif {"Hokkien", "POJ"} <= tags:
            if (tags | raw) & _TW_PLACES or "General Taiwanese" in raw:
                variant = {"Taiwan", "variant"} <= tags and "General Taiwanese" not in raw
                tw.append((variant, len(tw), p))
            elif tags == {"Min-Nan", "Hokkien", "POJ"}:
                add("hg", p)
        elif {"Teochew", "Peng'im"} <= tags:
            add("t", p)
        elif tags == {"Hakka", "Sixian", "Phak-fa-su"}:
            add("k", p)
        elif "Wu" in tags and "Shanghai" in tags and "Wugniu" in raw:
            add("w", p)
    for _, _, p in sorted(tw):
        add("h", p)
    if r.get("h"):
        r.pop("hg", None)
    return dict(r)


def _trad_example(e: dict) -> bool:
    tags = set(e.get("tags") or [])
    return "Simplified-Chinese" not in tags


def build_zh(src: Path):
    import jieba
    from opencc import OpenCC
    t2s = OpenCC("t2s")
    E: dict[str, dict] = {}

    def entry(trad, simp=None):
        e = E.get(trad)
        if e is None:
            e = E[trad] = {"h": trad}
        # a simplified form has one character per character (Wiktionary's forms
        # sometimes hold a decomposition, 你好 → 亻尔女子), and a character
        # wherever the traditional has one: not slang spellings (政府 → ZF,
        # 就是 → 94, 爺 → 👴)
        if simp and simp != trad and len(simp) == len(trad) \
                and all(_IS_HAN.match(s) for t, s in zip(trad, simp) if _IS_HAN.match(t)) \
                and not any(a[0] == simp for a in e.get("a", [])):
            e.setdefault("a", []).append([simp, "simplified"])
        return e

    # CC-CEDICT (fresh MDBG export), one block per pinyin reading
    with gzip.open(src / "cedict_1_0_ts_utf-8_mdbg.txt.gz", "rt", encoding="utf-8") as f:
        for trad, simp, py, _, gl in read_cedict_like(f):
            e = entry(trad, simp)
            pm = cedict_pinyin(py)
            e.setdefault("d", []).append({"src": "CC-CEDICT", "r": pm, "s": [{"g": g} for g in gl]})
            rr = e.setdefault("r", {}).setdefault("m", [])
            if pm not in rr:
                rr.append(pm)
    # Cantonese readings for CC-CEDICT words, and CC-Canto's own words
    with zipfile.ZipFile(src / "cccedict-canto-readings-150923.zip") as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        for trad, simp, py, jp, _ in read_cedict_like(io.TextIOWrapper(z.open(name), encoding="utf-8")):
            if trad in E and jp:
                rr = E[trad].setdefault("r", {}).setdefault("y", [])
                if jp not in rr:
                    rr.append(jp)
    with zipfile.ZipFile(src / "cccanto-170202.zip") as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        for trad, simp, py, jp, gl in read_cedict_like(io.TextIOWrapper(z.open(name), encoding="utf-8")):
            e = entry(trad, simp)
            e.setdefault("d", []).append({"src": "CC-Canto", "r": jp, "s": [{"g": g} for g in gl]})
            if jp:
                rr = e.setdefault("r", {}).setdefault("y", [])
                if jp not in rr:
                    rr.append(jp)
    print(f"[dict] zh: {len(E):,} words from CC-CEDICT + CC-Canto")

    # Wiktionary: skip pages that only point elsewhere (simplified forms etc.)
    n = 0
    for d in kaikki_lines(src / KAIKKI["zh"]):
        w = d.get("word", "")
        if not w or not re.search(r"[㐀-鿿\U00020000-\U0003ffff]", w):
            continue
        senses = wikt_senses(d, ex_filter=_trad_example)
        if not senses or all(s.get("fo") for s in senses):
            continue
        simp = next((f["form"] for f in d.get("forms", []) if "Simplified-Chinese" in (f.get("tags") or [])), None)
        e = entry(w, simp)
        for s in senses:
            s.pop("fo", None)
        block = {"src": "Wiktionary", "s": senses}
        if d.get("pos"):
            block["p"] = d["pos"]
        e.setdefault("d", []).append(block)
        for k, v in zh_readings(d.get("sounds", [])).items():
            rr = e.setdefault("r", {}).setdefault(k, [])
            for x in v:
                if x not in rr and len(rr) < 3:
                    rr.append(x)
        n += 1
    print(f"[dict] zh: {n:,} Wiktionary entries merged → {len(E):,} words")
    for e in E.values():
        e["d"] = _merge_blocks(e.get("d", []))

    # commonness: jieba's word frequency (simplified)
    jieba.initialize()
    freq = jieba.dt.FREQ
    simp_of = {k: (next((a[0] for a in e.get("a", []) if a[1] == "simplified"), k)) for k, e in E.items()}
    ranked = sorted((-(freq.get(simp_of[k]) or freq.get(k) or 0), k) for k in E)
    for i, (negf, k) in enumerate(ranked):
        if negf < 0:
            E[k]["f"] = i + 1

    # Tatoeba sentences, matched on jieba's word boundaries
    by_simp = collections.defaultdict(list)
    for k, s in simp_of.items():
        by_simp[s].append(k)
    sents = tatoeba(src, TATOEBA_LANGS["zh"])

    def tokens(text):
        simp = t2s.convert(text)
        toks, i = set(), 0
        for tok in jieba.cut(simp, HMM=False):
            orig = text[i:i + len(tok)] if len(simp) == len(text) else tok
            i += len(tok)
            if orig in E:
                toks.add(orig)
            else:
                cands = by_simp.get(tok, [])
                if cands:
                    toks.add(min(cands, key=lambda k: E[k].get("f", 10**9)))
        return toks
    def dialect_words(text):
        # every 1–4 character stretch that is a headword (jieba doesn't know
        # 佢哋 or 唔該); own() and translation_fits() keep this honest
        return {text[i:i + n] for n in (4, 3, 2, 1) for i in range(len(text) - n + 1)
                if text[i:i + n] in E}

    # jieba splits by Mandarin usage, which misreads dialect sentences
    # (Cantonese 你好可靠 "you're very reliable" is 你 好可靠, not 你好): their
    # sentences go only to words the sources give as that variety's own
    def own(k, label):
        e = E[k]
        if label == "Cantonese" and any(b["src"] == "CC-Canto" for b in e.get("d", [])):
            return True
        return any(label in l for b in e.get("d", []) if b["src"] == "Wiktionary"
                   for s in b["s"] for l in s.get("l", []))
    for lang, lst in sents.items():
        label = TATOEBA_LABEL[lang]
        tagged = [(t, e) for t, e in lst]
        before = {k: len(E[k].get("x", [])) for k in E}
        tok = tokens if lang == "cmn" else (lambda text, _l=label: {k for k in dialect_words(text) if own(k, _l)})
        attach_examples(E, tagged, tok, per_entry=3 if lang == "cmn" else 2)
        for k, e in E.items():
            for x in e.get("x", [])[before.get(k, 0):]:
                x["v"] = label
        print(f"[dict] zh: Tatoeba {lang}: {len(lst):,} sentences")
    # Tatoeba often has one sentence in both scripts (我去学校 / 我去學校): keep one
    for e in E.values():
        if e.get("x"):
            seen = set()
            e["x"] = [x for x in e["x"] if not (t2s.convert(x["t"]) in seen or seen.add(t2s.convert(x["t"])))]
    return sorted(E.values(), key=lambda e: (e.get("f", 10**9), e["h"]))


# ----------------------------------------------------------------- Japanese --
_JM_PRI_RANK = {"news1": 1, "ichi1": 1, "spec1": 1, "gai1": 1, "news2": 2, "ichi2": 2, "spec2": 2, "gai2": 2}


def _jm_rank(pris: list[str]) -> int:
    """JMdict priority → a sortable commonness (nf01 = top 500 words …)."""
    best = 10**6
    for p in pris:
        if p.startswith("nf"):
            best = min(best, int(p[2:]) * 500)
        elif p in _JM_PRI_RANK:
            best = min(best, 24000 * _JM_PRI_RANK[p])
    return best


_HIRA = ("あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわゐゑをん"
         "がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽぁぃぅぇぉゔ")
_ROMA = ("a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho "
         "ma mi mu me mo ya yu yo ra ri ru re ro wa i e o n ga gi gu ge go za ji zu ze zo da ji zu de do "
         "ba bi bu be bo pa pi pu pe po a i u e o vu").split()
_KANA = dict(zip(_HIRA, _ROMA))


def kana_romaji(kana: str) -> str:
    """Modified Hepburn for search keys: きょう → kyou, がっこう → gakkou,
    しんぶん → shinbun (long vowels kept as written, which is how people type)."""
    s = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in kana)
    out, i = [], 0
    while i < len(s):
        c = s[i]
        nxt = s[i + 1] if i + 1 < len(s) else ""
        if nxt and nxt in "ゃゅょ" and c in _KANA and _KANA[c].endswith("i"):
            base = _KANA[c][:-1]
            v = {"ゃ": "a", "ゅ": "u", "ょ": "o"}[nxt]
            out.append(base + v if base in ("sh", "ch", "j") else base + "y" + v)
            i += 2
            continue
        if c == "っ":
            r = _KANA.get(nxt, "")
            out.append("t" if r.startswith("ch") else r[:1])
        elif c == "ー":
            out.append(out[-1][-1:] if out else "")
        elif c in _KANA:
            out.append(_KANA[c])
        else:
            out.append(c)
        i += 1
    return "".join(out)


# ElementTree expands JMdict's entities to their long descriptions; these are
# the short names a dictionary shows (Pleco/Jisho style)
_UK = "word usually written using kana alone"
_JM_LABEL = {_UK: "usually kana", "rare term": "rare", "historical term": "historical",
             "obsolete term": "obsolete", "dated term": "dated", "formal or literary term": "formal",
             "onomatopoeic or mimetic word": "onomatopoeia", "idiomatic expression": "idiom",
             "honorific or respectful (sonkeigo) language": "honorific (sonkeigo)",
             "polite (teineigo) language": "polite (teineigo)",
             "humble (kenjougo) language": "humble (kenjougo)",
             "familiar language": "familiar", "vulgar expression or word": "vulgar",
             "children's language": "children's", "female term or language": "feminine",
             "male term or language": "masculine", "work of art, literature, music, etc. name": "title",
             "jocular, humorous term": "jocular", "sensitive": "sensitive",
             "Kansai-ben": "Kansai dialect", "Kantou-ben": "Kantō dialect"}


def _jm_pos(p: str) -> str:
    p = p.replace("noun (common) (futsuumeishi)", "noun")
    p = p.replace("adjectival nouns or quasi-adjectives (keiyodoshi)", "na-adjective")
    p = p.replace("adjective (keiyoushi)", "i-adjective")
    p = p.replace("nouns which may take the genitive case particle 'no'", "no-adjective")
    p = p.replace("noun or participle which takes the aux. verb suru", "suru verb")
    p = p.replace("expressions (phrases, clauses, etc.)", "expression")
    p = p.replace("noun or verb acting prenominally", "prenominal")
    p = re.sub(r"Godan verb with '(\w+)' ending", r"godan verb (-\1)", p)
    p = p.replace("Ichidan verb", "ichidan verb")
    return re.sub(r"\s*\((?:fukushi|kandoushi|rentaishi|meishi)\)", "", p)


def build_ja(src: Path):
    import xml.etree.ElementTree as ET
    E: dict[str, dict] = {}
    order = []
    with gzip.open(src / "JMdict_e.gz", "rb") as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag != "entry":
                continue
            kebs = [(k.findtext("keb"), [p.text for p in k.findall("ke_pri")],
                     [i.text for i in k.findall("ke_inf")]) for k in el.findall("k_ele")]
            rebs = [(r.findtext("reb"), [p.text for p in r.findall("re_pri")],
                     [i.text for i in r.findall("re_inf")], r.find("re_nokanji") is not None)
                    for r in el.findall("r_ele")]
            # leave out rare/irregular/outdated spellings unless they are all there is
            good_k = [k for k in kebs if not set(k[2]) & {"rK", "iK", "oK", "sK", "ateji"}] or kebs
            good_r = [r for r in rebs if not set(r[2]) & {"ik", "ok", "sk"}] or rebs
            senses, pos = [], []
            for s in el.findall("sense"):
                pos = [p.text for p in s.findall("pos")] or pos
                gl = [g.text for g in s.findall("gloss") if g.text]
                if not gl:
                    continue
                labels = [m.text for m in s.findall("misc")] + [m.text for m in s.findall("field")] \
                    + [m.text for m in s.findall("dial")]
                sense = {"g": "; ".join(gl)}
                if pos:
                    sense["p"] = _jm_pos(pos[0])
                if labels:
                    sense["l"] = [_JM_LABEL.get(x, x) for x in labels]
                    if _UK in labels:
                        sense["uk"] = 1
                senses.append(sense)
            if not senses:
                el.clear()
                continue
            usually_kana = bool(senses[0].get("uk"))
            for s in senses:
                s.pop("uk", None)
            head = good_r[0][0] if (usually_kana or not good_k) else good_k[0][0]
            e = {"h": head, "r": {"kana": [r[0] for r in good_r][:4],
                                  "rom": [kana_romaji(good_r[0][0])]},
                 "d": [{"src": "JMdict", "s": senses}]}
            # a written form without kanji (１つ, ７) isn't "kanji"
            alts = [[k[0], "kanji" if _IS_HAN.search(k[0]) else "other form"] for k in good_k if k[0] != head] + \
                   [[r[0], "kana"] for r in good_r if r[0] != head and r[0] not in e["r"]["kana"][:1]]
            if alts:
                e["a"] = alts[:6]
            rank = _jm_rank([p for k in kebs for p in k[1]] + [p for r in rebs for p in r[1]])
            if rank < 10**6:
                e["f"] = rank
            key = (head, e["r"]["kana"][0])
            if key in E:                       # homographs: keep separate entries
                key = (head, e["r"]["kana"][0], len(order))
            E[key] = e
            order.append(key)
            el.clear()
    print(f"[dict] ja: {len(E):,} JMdict entries")
    # Wiktionary: example sentences (with romaji + English) for the same word
    by_form = collections.defaultdict(list)
    for k, e in E.items():
        for form in [e["h"]] + [a[0] for a in e.get("a", [])]:
            by_form[form].append(e)
    n = 0
    for d in kaikki_lines(src / KAIKKI["ja"]):
        w = d.get("word", "")
        targets = by_form.get(w)
        if not targets:
            continue
        senses = [s for s in wikt_senses(d) if not s.get("fo")]
        senses = [s for s in senses if s.get("x") or s.get("l")] and senses
        if not senses:
            continue
        kana = next((a.get("args", {}).get("1") for a in d.get("head_templates", [])
                     if a.get("name", "").startswith("ja-") and a.get("args", {}).get("1")), None)
        for e in targets:
            if kana and re.fullmatch(r"[぀-ヿー]+", kana) and kana not in e["r"]["kana"]:
                continue
            block = {"src": "Wiktionary", "s": senses}
            if d.get("pos"):
                block["p"] = d["pos"]
            if len(e["d"]) < 4:
                e["d"].append(block)
                n += 1
            break
    print(f"[dict] ja: {n:,} Wiktionary blocks attached")
    # Tatoeba: kanji spellings only (kana words would match inside other words)
    sents = tatoeba(src, ["jpn"]).get("jpn", [])
    by_kanji = {}
    for e in E.values():
        for form in [e["h"]] + [a[0] for a in e.get("a", []) if a[1] == "kanji"]:
            if re.search(r"[㐀-鿿]", form) and len(form) >= 2:
                by_kanji.setdefault(form, e)
    forms_by_first = collections.defaultdict(set)
    for form in by_kanji:
        forms_by_first[form[0]].add(form)
    hits = collections.defaultdict(list)
    for text, eng in sents:
        if len(text) > 45:
            continue
        found = set()
        for i, c in enumerate(text):
            for form in forms_by_first.get(c, ()):
                if text.startswith(form, i):
                    found.add(form)
        for form in found:
            if translation_fits(by_kanji[form], eng):
                hits[id(by_kanji[form])].append((len(text), text, eng, by_kanji[form]))
    for lst in hits.values():
        lst.sort(key=lambda x: x[:2])
        e = lst[0][3]
        seen = []
        forms = {e["h"], *(a[0] for a in e.get("a", []))}
        for _, t, en, _ in lst:
            if re.sub(r"[\W_]", "", t) in forms:      # "食べる。" just repeats the word
                continue
            if t not in seen:
                seen.append(t)
                e.setdefault("x", []).append({"t": t, "e": en})
            if len(seen) == 3:
                break
    print(f"[dict] ja: Tatoeba examples for {len(hits):,} words")
    return sorted(E.values(), key=lambda e: (e.get("f", 10**7), e["h"]))


# -------------------------------------------------------- Korean, Vietnamese --
# ------------------------------------------------------------------ KRDict --
_KO_POS = {"명사": "noun", "대명사": "pronoun", "수사": "numeral", "조사": "particle", "동사": "verb",
           "형용사": "adjective", "관형사": "determiner", "부사": "adverb", "감탄사": "interjection",
           "접사": "affix", "의존 명사": "bound noun", "보조 동사": "auxiliary verb",
           "보조 형용사": "auxiliary adjective", "어미": "ending"}
_KO_LEVEL = {"초급": 1, "중급": 2, "고급": 3}



# KRDict gives grammar words a romanisation as their "English" (가 → "ga",
# 못하다 → "motada"). Such a gloss parses as Revised Romanization, one
# syllable per hangul syllable, starting with the headword's first consonant.
_RR_SYL = r"(?:kk|tt|pp|ss|jj|ch|[gkndtrlmbpsjh])?(?:yae|yeo|wae|ae|ya|eo|ye|oe|wa|yo|wo|we|wi|yu|eu|ui|[aeiou])(?:ng|[kntlmpgdbshr])?"
_KO_GRAMMAR = {"조사", "접사", "어미", "의존 명사", "보조 동사", "보조 형용사", "품사 없음"}
_RR_INIT = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]


def _is_romanisation(gloss: str, word: str) -> bool:
    syl = [c for c in word if "가" <= c <= "힣"]
    g = re.sub(r"[- ]", "", gloss.lower())
    if not syl or not re.fullmatch(r"[a-z]+", g):
        return False
    first = _RR_INIT[(ord(syl[0]) - 0xAC00) // 588]
    if first == "r":
        first = "(?:r|n|l)"
    elif first == "":
        first = "[aeiouwy]"
    return bool(re.fullmatch(f"(?={first}){_RR_SYL}(?:{_RR_SYL}){{{len(syl) - 1}}}", g))

def krdict_merge(E: dict, src: Path) -> int:
    """Korean Basic Dictionary (hanzihub.krdict fetched it into src/krdict):
    one block per KRDict entry, put before Wiktionary's. English per sense
    (with KRDict's English definition as a note), Korean example phrases and
    sentences, hanja for that entry only (from 원어 marked 한자), the learner
    level and the standard pronunciation. Idioms go in e["id"]."""
    d = src / "krdict"
    if not (d / "list.jsonl").exists():
        print("[dict] ko: no KRDict data (python -m hanzihub.krdict) — skipped")
        return 0
    views = {}
    if (d / "view.jsonl").exists():
        for line in open(d / "view.jsonl", encoding="utf-8"):
            try:
                v = json.loads(line)
            except ValueError:
                continue
            if not v.get("missing"):
                views[v["code"]] = v
    items, seen = [], set()
    for line in open(d / "list.jsonl", encoding="utf-8"):
        try:
            it = json.loads(line)
        except ValueError:
            continue                           # a line still being written
        if it["code"] not in seen:
            seen.add(it["code"])
            items.append(it)
    # examples and idioms the API view stage hasn't fetched: KRDict's own
    # 2023 export, matched by headword + definition (hanzihub.krdict_xls)
    from . import krdict_xls
    xls = krdict_xls.views([it for it in items if it["code"] not in views])
    print(f"[dict] ko: KRDict views {len(views):,} from the API, {len(xls):,} from the 2023 export")
    views.update(xls)
    n, touched = 0, set()
    for it in items:
        v = views.get(it["code"], {})
        w = it["word"].strip()
        raw = v.get("senses") or it["senses"]
        senses = []
        for s in raw:
            en, dfn = s.get("en", ""), s.get("dfn", "")
            if (en and dfn and (v.get("pos") or it["pos"]) in _KO_GRAMMAR
                    and not re.search(r"[A-Za-z]", it["origin"]) and _is_romanisation(en, w)):
                en = ""      # grammar words (가 → "ga"), not loanwords (달러 "dollar"): use the definition
            g = en or dfn
            if not g:
                continue                       # no English: nothing to show
            sense = {"g": g}
            if en and dfn:
                sense["n"] = dfn
            ex = s.get("x") or []
            # collocations first (학교에 가다), then whole sentences
            picked = [x["t"] for x in ex if x["type"] == "구"][:2] + \
                     [x["t"] for x in ex if x["type"] in ("문장", "대화")][:2]
            if picked:
                sense["x"] = [{"t": t} for t in picked]
            senses.append(sense)
        if not senses:
            continue
        e = E.get(w)
        if e is None:
            e = E[w] = {"h": w, "d": []}
        lv = _KO_LEVEL.get(v.get("grade") or it["grade"], 9)
        block = {"src": "KRDict", "s": senses, "_k": (lv, int(it["sup"] or 0))}
        pos = _KO_POS.get(v.get("pos") or it["pos"])
        if pos:
            block["p"] = pos
        # hanja spelling the whole word, from the 원어: 空港버스 (空港bus),
        # 先生님, 感歎하다 / 感嘆하다; a loanword's source (radio) gives none.
        # The API view's 한자 is the hanja part only (空港), so it's placed in
        # the word when the 원어 gives nothing
        han = ko_hanja.from_origin(w, it["origin"]) or \
            [f for f in (ko_hanja.place(w, h) for h in v.get("hanja") or []) if f]
        # romanisation from KRDict's standard pronunciation, each one it allows
        # (맛있다 [마딛따/마싣따] maditda / masitda); where it gives none (the
        # same as the spelling, or a loanword) from the spelling
        prons = [x.strip() for p in (v.get("pron") or [it["pron"]]) if p for x in p.split("/") if x.strip()]
        rrs = tuple(dict.fromkeys(r for r in (ko_rom.romanize(w, x) for x in prons) if r))
        spelled = ko_rom.romanize(w)
        block["_rr"] = (rrs, True) if rrs else ((spelled,) if spelled else (), False)
        for h in han[:3]:
            block.setdefault("a", []).append([h, "hanja"])
            if not any(a[0] == h for a in e.get("a", [])):
                e.setdefault("a", []).append([h, "hanja"])
        # standard pronunciation, for THIS homograph (배 "belly" [배], 배 "times" [배ː])
        prs = [p for p in dict.fromkeys(prons) if p != w][:3]
        if prs:
            block["r"] = "[" + " / ".join(prs) + "]"
        e["d"].insert(sum(1 for b in e["d"] if b["src"] == "KRDict"), block)
        if lv < e.get("lv", 9):
            e["lv"] = lv
        # an idiom with several senses comes once per sense: keep its first.
        # KRDict's short English is word for word ("eat and fall off"), so
        # the English definition goes under it as the meaning
        for idm in v.get("idioms", []):
            ids = e.setdefault("id", [])
            if len(ids) >= 6:
                break
            if (idm.get("en") or idm.get("dfn")) and not any(i["w"] == idm["w"] for i in ids):
                i = {"w": idm["w"], "g": idm.get("en") or idm["dfn"], "u": idm.get("unit", "")}
                if idm.get("en") and idm.get("dfn"):
                    i["n"] = idm["dfn"]
                ids.append(i)
        if not e.get("id"):
            e.pop("id", None)
        touched.add(w)
        n += 1
    # homographs at the same level come in KRDict's numbering, which isn't by
    # use (배치 背馳 "contradiction" before 配置 "arrangement"). Between
    # Sino-Korean ones, order by how common the same word is in Chinese.
    import jieba
    from opencc import OpenCC
    jieba.initialize()
    freq, t2s = jieba.dt.FREQ, OpenCC("t2s")

    def zh_freq(b):
        han = "".join(re.findall(r"[㐀-鿿]+", b["a"][0][0])) if b.get("a") else ""
        return freq.get(t2s.convert(han), 0) if len(han) > 1 else None

    for w in touched:
        e = E[w]
        kr = sorted((b for b in e["d"] if b["src"] == "KRDict"), key=lambda b: b["_k"])
        for lv in {b["_k"][0] for b in kr}:
            slots = [i for i, b in enumerate(kr) if b["_k"][0] == lv and zh_freq(b) is not None]
            for i, b in zip(slots, sorted((kr[i] for i in slots), key=lambda b: -zh_freq(b))):
                kr[i] = b                      # native words keep their place
        for b in kr:
            del b["_k"]
        e["d"] = kr + [b for b in e["d"] if b["src"] != "KRDict"]
        # romanisation: from KRDict's standard pronunciation over Wiktionary's
        # (신입 [시닙] sinip, not sinnip), if the homographs agree; from the
        # spelling only where Wiktionary has none
        got = [b.pop("_rr") for b in kr]
        std = {r for r, given in got if given}
        spelled = {r for r, _ in got}
        if len(std) == 1:
            e.setdefault("r", {})["rom"] = list(std.pop())
        elif not std and not e.get("r", {}).get("rom") and len(spelled) == 1 and () not in spelled:
            e.setdefault("r", {})["rom"] = list(spelled.pop())
        # one pronunciation for every homograph: say it once, at the top
        rs = {b.get("r") for b in kr}
        if len(rs) == 1 and None not in rs:
            e.setdefault("r", {})["pr"] = rs.pop()[1:-1].split(" / ")
            for b in kr:
                del b["r"]
    print(f"[dict] ko: {n:,} KRDict entries merged ({len(views):,} with examples) → {len(E):,} words")
    return n


# etymology sources that are Chinese (a Sino-Vietnamese word, not a loanword)
_VI_HAN_SOURCES = {"zh", "ltc", "och", "lzh", "cmn", "yue", "nan", "hak", "wuu", "sit", "vi", "mkh", "aav",
                   "mkh-vie", "tai", "None", None}
NNV_FILE = DEFAULT_SRC / "rime-nom-viet" / "nom_viet.dict.yaml"


def compound_parts(E: dict[str, dict], R: dict[str, set[str]]) -> int:
    """Each Vietnamese compound's parts, as its etymology names them (block
    "_pt" → "pt": [part, gloss, characters]): cảng hàng không → cảng 港 "port"
    + hàng không 航空 "aviation". The characters are the word's own spelling
    cut at the parts when it has one (luật quốc tế 律國際 → 律 + 國際), else
    the ones its etymology names for the part, else the part's own entry's
    (vi_han.part_spelling: none when the part has several meanings spelled
    differently and the gloss doesn't pick one). The parts say nothing about
    how the whole word is written: sân bay is sân + bay, with no spelling of
    its own. Returns how many words got parts."""
    from . import vi_han

    def entry_of(p):
        for k in dict.fromkeys((p, p.lower(), p.capitalize(), p.strip("-"))):
            if k in E:
                return E[k]
        return None

    n = 0
    for e in E.values():
        got = False
        for b in e["d"]:
            pt = b.pop("_pt", None)
            if not pt:
                continue
            names = [p for p, _, _ in pt]
            cuts = [c for c in (vi_han.slice_parts(e["h"], f, names) for f, _ in b.get("a") or []) if c]
            out = []
            for i, (p, g, h) in enumerate(pt):
                if cuts:
                    chars = list(dict.fromkeys(c[i] for c in cuts))
                elif h and vi_han.fits(p, h, R, own=True):
                    chars = [h]
                else:
                    pe = entry_of(p)
                    chars = vi_han.part_spelling([x for x in pe["d"] if x.get("p") != "romanization"], g) \
                        if pe else None
                out.append([p, g, (chars or [])[:3]])
            b["pt"] = out
            got = True
        n += got
    return n


PARTS_LABEL = "from its parts"


def spell_from_parts(E: dict[str, dict]) -> int:
    """A word no source spells, written with its parts' characters, labelled
    PARTS_LABEL: cảng hàng không → 港航空 (cảng 港 + hàng không 航空), sân bay
    quốc tế → 𡓏拜國際 (sân bay is itself sân + bay). Each part gives its first
    form. Only when every syllable is covered; a part with no characters of
    its own counts only through its own parts. The parts row of a part spelled
    this way shows it too. Returns how many words got one."""
    from . import vi_han

    def entry_of(p):
        for k in dict.fromkeys((p, p.lower(), p.capitalize(), p.strip("-"))):
            if k in E:
                return E[k]
        return None

    def compose(pt, depth):
        out = ""
        for p, _, chars in pt:
            f = chars[0] if chars else None
            if f is None and depth < 3 and len(vi_han.syllables(p)) > 1:
                pe = entry_of(p)
                pts = {json.dumps(b.get("pt"), ensure_ascii=False) for b in (pe or {}).get("d", [])
                       if b.get("p") != "romanization"}
                if len(pts) == 1 and pts != {"null"}:
                    f = compose(json.loads(pts.pop()), depth + 1)
            if not f or len(f) != len(vi_han.syllables(p)):
                return None
            out += f
        return out

    made: dict[int, str] = {}
    for e in E.values():
        if e.get("a"):
            continue
        for b in e["d"]:
            if b.get("pt"):
                s = compose(b["pt"], 0)
                if s and len(s) == len(vi_han.syllables(e["h"])):
                    made[id(b)] = s
    n = 0
    for e in E.values():
        if e.get("a"):
            continue
        forms = []
        for b in e["d"]:
            if id(b) in made:
                b["a"] = [[made[id(b)], PARTS_LABEL]]
                forms.append(made[id(b)])
        if forms:
            e["a"] = [[f, PARTS_LABEL] for f in dict.fromkeys(forms)][:3]
            n += 1
    # a part spelled this way: its parts row shows it (sân bay 𡓏拜)
    for e in E.values():
        for b in e["d"]:
            for p in b.get("pt") or []:
                pe = entry_of(p[0])
                if not p[2] and pe and len(vi_han.syllables(p[0])) > 1 and \
                        [a[1] for a in pe.get("a") or []] == [PARTS_LABEL]:
                    p[2] = [pe["a"][0][0]]
    return n


def build_wikt(lang: str, src: Path):
    """Korean and Vietnamese, from English Wiktionary. Hanja (ko) and chữ Hán /
    chữ Nôm (vi) come from the entry's own forms; romanisation (ko, Revised
    Romanization) likewise."""
    # only forms given as THE hanja / chữ Hán-Nôm: "sometimes" forms beside
    # "usually no hanja" (사랑 → 思郞) are folk spellings, so left out
    han_tags = {"ko": [("hanja",)], "vi": [("Hán-Nôm",), ("CJK",)]}[lang]
    label = {"ko": "hanja", "vi": "Hán Nôm"}[lang]
    E: dict[str, dict] = {}
    if lang == "vi":
        from . import vi_han
        vR, vhz = vi_han.readings(src / KAIKKI["vi"]), vi_han.load_hz()
        vA = vi_han.attested(vR, src / KAIKKI["vi"])

        def own_han(d, w):
            """chữ Hán the entry's etymology names, if they fit: hải sản → 海產,
            cách mạng → 革命, công chúa → 公主 (read the Vietnamese way), Trung
            → 中 or 忠. At most three. A one-syllable word read other than
            the Sino-Vietnamese way (u from 嫗) names where it comes from, not
            how it is written, so it gets none. A word borrowed from Literary
            or Middle Chinese or from Japanese (tiêu hoá ← 消化) is used only
            when the entry names no other, and only for two syllables or
            more."""
            multi = len(vi_han.syllables(w)) > 1
            out = []
            for h, sino in vi_han.etym_spellings(d):
                if not sino and not multi:
                    continue
                for cand in (h, vi_han.traditional(h, vhz)):
                    if vi_han.fits(w, cand, vA, own=multi):
                        if cand not in out:
                            out.append(cand)
                        break
            if not out and multi:
                for h in vi_han.loan_spellings(d):
                    for cand in (h, vi_han.traditional(h, vhz)):
                        if vi_han.fits(w, cand, vA) and cand not in out:
                            out.append(cand)
                            break
            return out[:3]
    for d in kaikki_lines(src / KAIKKI[lang]):
        w = (d.get("word") or "").strip()
        if not w:
            continue
        # (a sense whose gloss is only a label, "(onomatopoeia)", says nothing)
        senses = [s for s in wikt_senses(d) if not s.get("fo") and s.get("g")]
        if not senses:
            continue
        e = E.get(w)
        if e is None:
            e = E[w] = {"h": w}
        block = {"src": "Wiktionary", "s": senses}
        if d.get("pos"):
            block["p"] = d["pos"]
        e.setdefault("d", []).append(block)
        forms = [f for f in d.get("forms", []) if "source" not in f]
        for f in forms:
            t = tuple(f.get("tags") or [])
            form = f.get("form", "").strip()
            if t in han_tags and re.search(r"[㐀-鿿\U00020000-\U0003ffff]", form) and len(form) <= 8:
                # Korean: whole-word spellings only (先生 for 선생님 → 先生님,
                # or none if it can't be placed), one per alternative (便紙/片紙)
                alts = [form] if lang != "ko" else \
                    [x for x in (ko_hanja.place(w, a) for a in ko_hanja.split_alternatives(form)) if x]
                for form in alts:
                    if any(a[0] == form for a in block.get("a", [])) or len(block.get("a", [])) >= 3:
                        continue
                    # per etymology: 사랑 "love" has none, 사랑 "guest room" is 舍廊
                    block.setdefault("a", []).append([form, label])
                    if not any(a[0] == form for a in e.get("a", [])):
                        e.setdefault("a", []).append([form, label])
            elif "romanization" in t and lang == "ko":
                rr = e.setdefault("r", {}).setdefault("rom", [])
                if form not in rr:
                    rr.append(form)
        if lang == "ko" and not block.get("a"):
            # no hanja form, but the etymology spells the parts: 열심(熱心) + -히
            f = ko_hanja.from_etymology(w, d.get("etymology_templates") or [])
            if f:
                block["a"] = [[f, label]]
                if not any(a[0] == f for a in e.get("a", [])):
                    e.setdefault("a", []).append([f, label])
        if lang == "ko" and not block.get("a"):
            # borrowed from a Chinese variety: 찌창 ← Mandarin 機場 (jīchǎng)
            loan = ko_hanja.chinese_loan(w, d)
            if loan:
                block["a"] = [loan]
                if not any(a[0] == loan[0] for a in e.get("a", [])):
                    e.setdefault("a", []).append(loan)
        if lang == "vi" and re.match(r"[㐀-鿿\U00020000-\U0003ffff]", w):
            # a character's own entry (𤌄): its quốc ngữ readings, Nôm (chả)
            # and Sino-Vietnamese (chử), so it isn't shown without Vietnamese
            r = e.setdefault("r", {})
            for rel in d.get("related") or []:
                k = {"nom-reading": "nom", "han-viet-reading": "hv"}.keys() & set(rel.get("tags") or [])
                if k and rel.get("word"):
                    lst = r.setdefault({"nom-reading": "nom", "han-viet-reading": "hv"}[k.pop()], [])
                    if rel["word"] not in lst:
                        lst.append(rel["word"])
            for s in senses:
                m = re.match(r"chữ (Nôm|Hán) form of ([^(“,;]+?)\s*(?:\(|$)", s.get("g", ""))
                if m:
                    lst = r.setdefault("nom" if m.group(1) == "Nôm" else "hv", [])
                    if m.group(2) not in lst:
                        lst.append(m.group(2))
            if not r:
                e.pop("r")
        if lang == "vi" and d.get("pos") != "romanization":
            if vi_han.etym_han(d):
                block["_e"] = 1               # has its own etymology: no guessing
            if any(t.get("name") in ("bor", "bor+", "lbor", "der", "der+", "ubor", "translit")
                   and (t.get("args") or {}).get("2") not in _VI_HAN_SOURCES
                   for t in d.get("etymology_templates") or []):
                block["_loan"] = 1            # ti vi < French: no Nôm (卑微 is a pun)
            for i, h in enumerate(own_han(d, w)):
                if not any(a[0] == h for a in block.get("a", [])):
                    block.setdefault("a", []).insert(i, [h, "Hán tự"])
                if not any(a[0] == h for a in e.get("a", [])):
                    e.setdefault("a", []).insert(i, [h, "Hán tự"])
            if vi_han.compound_parts(d):
                block["_pt"] = vi_han.compound_parts(d)
    if lang == "vi":
        # a Chinese entry's "Vietnamese: an toàn (安全)", for words whose own
        # entry doesn't say: only words of two syllables or more (one syllable
        # is a homophone too often: cá "fish" is listed under 個), only when
        # the Chinese entries agree, and only on blocks with no etymology
        n = 0
        for w, hs in vi_han.descendants(src / KAIKKI["zh"]).items():
            keys = [k for k in (w, w.capitalize(), w.title()) if k in E]
            if len(hs) != 1 or not keys or len(vi_han.syllables(w)) < 2:
                continue
            h = next(iter(hs))
            e = E[keys[0]]
            if e.get("a") or not vi_han.fits(e["h"], h, vR):
                continue
            blocks = [b for b in e["d"] if b.get("p") != "romanization" and not b.get("_e")]
            if blocks and len(blocks) == sum(1 for b in e["d"] if b.get("p") != "romanization"):
                for b in blocks:
                    b["a"] = [[h, "Hán tự"]]
                e["a"] = [[h, "Hán tự"]]
                n += 1
        # Nôm Na Việt's word list, for native words Wiktionary has no Nôm
        # for (hôm nay → 𣋚𫢩): one spelling that passes the reading check
        nnv = vi_han.nnv_words(NNV_FILE)
        vN = vi_han.nom_readings(vR, src / KAIKKI["vi"]) if nnv else {}
        m = 0
        for e in E.values():
            w = e["h"]
            if e.get("a") or len(vi_han.syllables(w)) < 2 or re.search(r"[㐀-鿿\d]", w):
                continue
            blocks = [b for b in e["d"] if b.get("p") != "romanization"]
            if not blocks or any(b.get("_e") or b.get("_loan") for b in blocks):
                continue
            hs = {h for h in nnv.get(vi_han.word_key(w), ()) if vi_han.fits(w, h, vN)}
            if len(hs) != 1:
                continue
            h = hs.pop()
            for b in blocks:
                b["a"] = [[h, vi_han.NNV_LABEL]]
            e["a"] = [[h, vi_han.NNV_LABEL]]
            m += 1
        k = compound_parts(E, vA)
        sp = spell_from_parts(E)
        for e in E.values():
            for b in e["d"]:
                b.pop("_e", None)
                b.pop("_loan", None)
        print(f"[dict] vi: {sum(1 for e in E.values() if e.get('a')):,} words with chữ Hán/Nôm "
              f"({n:,} from Chinese entries, {m:,} from Nôm Na Việt, {sp:,} from their parts); "
              f"{k:,} with their parts")
    print(f"[dict] {lang}: {len(E):,} Wiktionary words")
    if lang == "ko":
        krdict_merge(E, src)
        # not Korean words: Wiktionary's entries for single hanja (㐘 "rice"; the
        # character pages have their Korean readings), braille cells, punctuation
        for w in [w for w, e in E.items() if not re.search(r"[가-힣ㄱ-ㆎᄀ-ᇿA-Za-z]", w)
                  or re.search(r"[⠀-⣿]", w)
                  or all(b.get("p") == "punct" for b in e["d"])]:
            del E[w]

        def rom_of(w):
            r = E.get(w, {}).get("r", {}).get("rom") or []
            return r[0] if len(r) == 1 else ko_rom.romanize(w)

        # the rest: a phrase word by word (건강 관리: each word's own), a prefix
        # or suffix without its hyphen (남- nam-), otherwise from the spelling
        # where the rules settle the pronunciation
        n = 0
        for e in E.values():
            if e.get("r", {}).get("rom"):
                continue
            h = e["h"]
            core = h.strip("-")
            if " " in core:
                parts = [rom_of(x) for x in core.split(" ")]
                rr = " ".join(parts) if all(parts) else None
            else:
                rr = ko_rom.romanize(core)
            if rr:
                rr = ("-" if h.startswith("-") else "") + rr + ("-" if h.endswith("-") and core else "")
                e.setdefault("r", {})["rom"] = [rr]
                n += 1
        print(f"[dict] ko: {sum(bool(e.get('r', {}).get('rom')) for e in E.values()):,} of {len(E):,} words "
              f"romanised ({n:,} from the spelling alone)")
    sents = tatoeba(src, TATOEBA_LANGS[lang]).get(TATOEBA_LANGS[lang][0], [])
    if lang == "vi":
        heads = {}
        for k in E:          # "người" over a capitalised "Người"
            if k.lower() not in heads or k == k.lower():
                heads[k.lower()] = k

        def tokens(text):
            syl = re.findall(r"[^\W\d_]+", text.lower())
            out = set()
            for n in (1, 2, 3, 4):
                for i in range(len(syl) - n + 1):
                    k = heads.get(" ".join(syl[i:i + n]))
                    if k:
                        out.add(k)
            return out
    else:
        nouns = {k for k, e in E.items() if not k.endswith("다") and len(k) >= 2}

        def tokens(text):
            out = set()
            for word in re.findall(r"[가-힯]+", text):
                for n in range(len(word), 1, -1):     # noun + particle: 학교에서 → 학교
                    if word[:n] in nouns:
                        out.add(word[:n])
                        break
            return out
    counts = attach_examples(E, sents, tokens, per_entry=3)
    print(f"[dict] {lang}: Tatoeba examples for {len(counts):,} words")
    # commonness: how often a word turns up in Tatoeba, then KRDict's learner
    # level (beginner words first), then richer entries
    ranked = sorted(E, key=lambda k: (-counts.get(k, 0), E[k].get("lv", 9),
                                      -sum(len(b["s"]) for b in E[k]["d"]), len(k)))
    for i, k in enumerate(ranked):
        if counts.get(k) or E[k].get("lv"):
            E[k]["f"] = i + 1
    return sorted(E.values(), key=lambda e: (e.get("f", 10**7), e["h"]))


BUILDERS = {"zh": build_zh, "ja": build_ja, "ko": lambda s: build_wikt("ko", s),
            "vi": lambda s: build_wikt("vi", s)}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    src = DEFAULT_SRC
    if "--src" in argv:
        i = argv.index("--src")
        src = Path(argv[i + 1])
        del argv[i:i + 2]
    for lang in argv or list(BUILDERS):
        write(lang, BUILDERS[lang](src))


if __name__ == "__main__":
    main()
