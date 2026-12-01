"""Example words for the character of the day (home page + Android widget).

Pitched at native speakers (the user's own words: "words that native speakers
may have a harder time remembering/deciphering but are still used in everyday
speech/text, not 文言 or overly technical terms"): words common enough in
everyday text (jieba count ≥ 30) that contain a character native speakers
rarely write, ranked 3,500–6,500 by how often it occurs (躊躇, 蒞臨, 執拗,
千里迢迢). The rare character is the character of the day, with up to three
such words, commonest first. Literary, archaic, vulgar and technical senses
(CC-CEDICT labels), sound words and particles, and chemistry characters are
left out. Frequencies come
from jieba's dictionary, which is only installed locally, so the result is
committed as hanzihub/data/daily_words.json and build_web reads that file
(CI has no jieba).

    python -m hanzihub.build_daily_words
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from pathlib import Path

from . import appkit as ak
from .reading import _cedict

OUT = Path(__file__).parent / "data" / "daily_words.json"
TGH = Path(__file__).resolve().parent.parent / "data" / "raw" / "unihan" / "tgh.json"

# senses that make a poor example word: names, cross-references, old usages
_SKIP = re.compile(r"^(surname|variant of|old variant|see |also written|abbr\. for|used in|"
                   r"\(old\)|\(archaic\)|\(classical\)|\(literary\)|\(dialect\)|\(Tw\)|"
                   r"\(Cantonese\)|\(Buddhism\)|\(slang\)|\(onom\.\)|erhua variant|"
                   r"\(bound form\)|CL:|\(loanword\)|\(computing\))", re.I)
_PAREN = re.compile(r"\s*\([^)]*\)")


def short_gloss(g: str) -> str:
    """'to strive; to go all out/to work hard' → 'strive'."""
    for sense in g.split("/"):
        sense = sense.split(";")[0].strip()
        if not sense or _SKIP.match(sense) or sense[0].isupper():
            continue
        s = _PAREN.sub("", sense).strip()
        s = re.sub(r"^(to |a |an |the )", "", s)
        if s and len(s) <= 28 and not re.search(r"[㐀-鿿]", s):
            return s
    return ""


CEDICT_U8 = Path(__file__).resolve().parent.parent / "atcre" / ".cache" / "cedict_ts.u8"
_ENTRY = re.compile(r"^(\S+) (\S+) \[([^\]]+)\] /(.*)/\s*$")
_MARKS = {"a": "āáǎà", "e": "ēéěè", "i": "īíǐì", "o": "ōóǒò", "u": "ūúǔù", "ü": "ǖǘǚǜ"}


def numbered_to_marks(py: str) -> str:
    """CEDICT 'pin1 bo2' → 'pīnbó' (neutral tone 5 unmarked)."""
    out = []
    for syl in py.lower().replace("u:", "ü").split():
        m = re.fullmatch(r"([a-zü]+)([1-5])", syl)
        if not m:
            return ""
        s, t = m.group(1), int(m.group(2))
        if t < 5:
            # tone mark goes on a/e, else the o of ou, else the last vowel
            i = s.find("a") if "a" in s else s.find("e") if "e" in s else \
                s.find("o") if "ou" in s else max(s.rfind(v) for v in "iouü")
            if i < 0:
                return ""
            s = s[:i] + _MARKS[s[i]][t - 1] + s[i + 1:]
        # apostrophe before a later syllable starting with a/e/o (xī'ān)
        out.append(("'" if out and s[0] in "aeoāáǎàēéěèōóǒò" else "") + s)
    return "".join(out)


def cedict_entries() -> dict[str, list[tuple[str, str, str]]]:
    """simplified word → [(traditional, pinyin with marks, gloss)] in file order."""
    out = defaultdict(list)
    with open(CEDICT_U8, encoding="utf-8") as f:
        for line in f:
            m = _ENTRY.match(line)
            if not m or line.startswith("#"):
                continue
            trad, simp, py, gloss = m.groups()
            if py[:1].isupper():                       # proper names
                continue
            out[simp].append((trad, numbered_to_marks(py), gloss))
    return out


def jieba_freq() -> dict[str, int]:
    import jieba
    p = os.path.join(os.path.dirname(jieba.__file__), "dict.txt")
    out = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            w, n, *_ = line.split()
            out[w] = int(n)
    return out


RARE = (3500, 6500)          # character frequency ranks a native rarely writes
MIN_WORD = 30                # jieba count: the word is still in everyday use
# subject labels that make a dull or unreliable word of the day
_TECH = re.compile(r"\((chemistry|botany|zoology|medicine|geology|physics|math|mathematics|"
                   r"biology|anatomy|computing|pharm|TCM|chem|mineralogy|astronomy|Buddhism|"
                   r"Taoism|military|law|finance|electricity|linguistics|music|sports|slang|"
                   r"dialect|Tw|Cantonese|old|archaic|loanword|onom)", re.I)
_LITERARY = re.compile(r"\((literary|classical|archaic|old|vulgar|derog|offensive)", re.I)
_CHEM = re.compile(r"chemical|chemistry|element|\(chem|compound|radical", re.I)
# sound words and particles: no meaning worth learning (嘁, 嘁嘁喳喳, 噗)
_SOUND = re.compile(r"\(onom|onomatop|sound|phonetic|particle|interj|exclamation|"
                    r"chirp|chatter|twitter|buzz", re.I)


def hard_gloss(g: str) -> str:
    """A short English gloss; for an idiom its figurative sense."""
    if _TECH.search(g.split("/")[0]):
        return ""
    m = re.search(r"fig\. ([^/;]+)", g)
    if m:
        s = _PAREN.sub("", m.group(1)).strip()
        return s if len(s) <= 40 else ""
    for sense in g.split("/"):
        s = re.sub(r"^\((idiom|literary|formal|classical)\)\s*", "", sense.split(";")[0].strip())
        if not s or _SKIP.match(s) or s[0].isupper() or s.startswith("lit."):
            continue
        s = re.sub(r"^(to |a |an |the )", "", _PAREN.sub("", s).strip())
        if s and len(s) <= 40 and not re.search(r"[㐀-鿿]", s):
            return s
    return ""


def build() -> dict:
    from collections import Counter
    from pypinyin import Style, pinyin
    ced = cedict_entries()
    freq = jieba_freq()
    cf = Counter()
    for w, n in freq.items():
        for c in w:
            cf[c] += n
    order = [c for c, _ in cf.most_common() if "一" <= c <= "鿿"]
    rank = {c: i for i, c in enumerate(order)}

    def rare(c):
        return RARE[0] <= rank.get(c, 1 << 30) < RARE[1] and             not any(_CHEM.search(g) or _SOUND.search(g) for _, _, g in ced.get(c, []))

    by_char = defaultdict(list)
    for w, n in freq.items():
        if not 2 <= len(w) <= 4 or n < MIN_WORD or w not in ced:
            continue
        if any(_SOUND.search(g) for _, _, g in ced[w]) or                 (len(w) == 4 and w[0] == w[1] and w[2] == w[3]):     # AABB: 嘰嘰喳喳
            continue
        hard = [c for c in w if rare(c)]
        if hard:
            by_char[max(hard, key=rank.get)].append((n, w))
    out = {}
    for c in sorted(by_char, key=rank.get):
        words = []
        for n, w in sorted(by_char[c], reverse=True):
            # form, reading and gloss all come from one CC-CEDICT entry; where
            # a word has several readings, take the one pypinyin also gives,
            # else CEDICT's first usable one
            guess = "".join(s[0] for s in pinyin(w, style=Style.TONE))
            opts = [(t, p, hard_gloss(g)) for t, p, g in ced[w] if not _LITERARY.search(g)]
            opts = [x for x in opts if x[1] and x[2]]
            if not opts:
                continue
            trad, py, g = next((x for x in opts if x[1] == guess), opts[0])
            if any(trad == x[0] for x in words):
                continue
            words.append([trad, py, g])
            if len(words) == 3:
                break
        if words:
            out[c] = words
    return out


if __name__ == "__main__":
    d = build()
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"{len(d):,} characters with example words → {OUT}")
