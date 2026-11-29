"""Example words for the character of the day (home page + Android widget).

For each of the 3,500 common characters: up to three everyday words that
contain it, most frequent first, each with its Mandarin reading and a short
CC-CEDICT gloss. Frequencies come from jieba's dictionary, which is only
installed locally, so the result is committed as hanzihub/data/daily_words.json
and build_web reads that file (CI has no jieba).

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


def build() -> dict:
    from pypinyin import Style, pinyin
    ced = cedict_entries()
    freq = jieba_freq()
    tgh = json.loads(TGH.read_text("utf-8"))
    common = sorted(tgh, key=tgh.get)[:3500]
    want = set(common)
    by_char = defaultdict(list)
    for w, n in freq.items():
        if 2 <= len(w) <= 3 and n >= 50:
            for c in set(w) & want:
                by_char[c].append((n, w))
    out = {}
    for c in common:
        words = []
        for n, w in sorted(by_char.get(c, []), reverse=True):
            # form, reading and gloss all come from one CC-CEDICT entry; where
            # a word has several readings (肚子 dǔzi tripe / dùzi belly), take
            # the one pypinyin also gives, else CEDICT's first usable one
            guess = "".join(s[0] for s in pinyin(w, style=Style.TONE))
            cands = [(t, p, short_gloss(g)) for t, p, g in ced.get(w, [])]
            cands = [x for x in cands if x[1] and x[2]]
            if not cands:
                continue
            trad, py, g = next((x for x in cands if x[1] == guess), cands[0])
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
