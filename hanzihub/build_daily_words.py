"""Example words for the character of the day (home page + Android widget).

Pitched at native speakers (the user asked for words they wouldn't meet every
day): characters ranked 800–5,000 in the 通用规范汉字表, each with up to two
four-character idioms and then less common words, all within a frequency band
that leaves out everyday vocabulary. A character makes the list only with two
or more words, one of them an idiom. Each word has its Mandarin reading and a
short CC-CEDICT gloss (the figurative sense for idioms). Frequencies come from
jieba's dictionary, which is only installed locally, so the result is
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


CHARS = (800, 5000)          # 通用规范汉字表 ranks: past the everyday characters
IDIOM_FREQ = (5, 250)        # jieba counts: real idioms, not the ones heard daily
WORD_FREQ = (20, 600)        # other words: known, but not everyday
# subject labels that make a dull or unreliable word of the day
_TECH = re.compile(r"\((chemistry|botany|zoology|medicine|geology|physics|math|mathematics|"
                   r"biology|anatomy|computing|pharm|TCM|chem|mineralogy|astronomy|Buddhism|"
                   r"Taoism|military|law|finance|electricity|linguistics|music|sports|slang|"
                   r"dialect|Tw|Cantonese|old|archaic|loanword|onom)", re.I)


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
    from pypinyin import Style, pinyin
    ced = cedict_entries()
    freq = jieba_freq()
    tgh = json.loads(TGH.read_text("utf-8"))
    chars = sorted(tgh, key=tgh.get)[CHARS[0]:CHARS[1]]
    want = set(chars)
    lo = min(IDIOM_FREQ[0], WORD_FREQ[0])
    hi = max(IDIOM_FREQ[1], WORD_FREQ[1])
    by_char = defaultdict(list)
    for w, n in freq.items():
        if 2 <= len(w) <= 4 and lo <= n <= hi and w in ced:
            for c in set(w) & want:
                by_char[c].append((n, w))

    def is_idiom(w):
        return len(w) == 4 and any("(idiom)" in g for _, _, g in ced[w])

    out = {}
    for c in chars:
        cands = sorted(by_char.get(c, []), reverse=True)
        idioms = [x for x in cands if is_idiom(x[1]) and IDIOM_FREQ[0] <= x[0] <= IDIOM_FREQ[1]][:2]
        others = [x for x in cands if not is_idiom(x[1]) and WORD_FREQ[0] <= x[0] <= WORD_FREQ[1]]
        words = []
        for n, w in idioms + others:
            # form, reading and gloss all come from one CC-CEDICT entry; where
            # a word has several readings, take the one pypinyin also gives,
            # else CEDICT's first usable one
            guess = "".join(s[0] for s in pinyin(w, style=Style.TONE))
            opts = [(t, p, hard_gloss(g)) for t, p, g in ced.get(w, [])]
            opts = [x for x in opts if x[1] and x[2]]
            if not opts:
                continue
            trad, py, g = next((x for x in opts if x[1] == guess), opts[0])
            if any(trad == x[0] for x in words):
                continue
            words.append([trad, py, g])
            if len(words) == 3:
                break
        idiom_forms = {ced[w][0][0] for _, w in idioms} | {t for _, w in idioms for t, _, _ in ced[w]}
        if len(words) >= 2 and any(x[0] in idiom_forms for x in words):
            out[c] = words
    return out


if __name__ == "__main__":
    d = build()
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"{len(d):,} characters with example words → {OUT}")
