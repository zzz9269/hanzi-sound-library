"""Proto-Min, reconstructed from the colloquial readings of the Min dialects.

The reference system is Jerry Norman's (1973, 1974, 1981, 1988), written the way
he writes it: ``*tiaŋᴮ`` 鼎, ``*-peŋᴬ`` 崩. A form comes from one of two places:

* **Published.** Norman's own full reconstruction, where one could be traced to
  a citation (``data/gold/proto_min_norman.tsv``). Shown as he gives it.
* **Worked out here**, by the comparative method on nine witnesses from every
  branch of Min: Hokkien (Xiamen, Quanzhou, Zhangzhou, Taipei) and Teochew
  (Swatow, Chaozhou; Jieyang where they lack the word) in the south, Fuzhou and
  Fu'an in the east, Jian'ou and Jianyang in the north, Yong'an in the centre;
  Jiangle and Shaowu, half Gan by now, are asked about initials only. Each of
  Norman's finals has a regular reflex in each witness (:data:`FINALS`) and so has
  each initial and tone class (:func:`initial`). A character gets a form only when
  at least four dialects fit, from three branches or more, at most one doesn't,
  and a single final fits (:func:`finals`); where the final is in print, two
  branches are enough.

What is left out, on purpose
----------------------------
Most characters get no form. Min dialects hold several layers of borrowed
literary readings, and matching those would reconstruct the borrowing, not
Proto-Min. So a reading marked 文 never counts, and a word nobody has published
is dropped when its rhymes are the ones the literary layer also uses
(:class:`_Literary`), or when no published word of its Middle Chinese rime has
that final (:class:`_Licence`). So is a character that is two words in different
tones (間 "room" and "gap"). Before 2026-12 this module took each dialect's first
reading, literary or not, voted on the vowel and filled the rest in from Middle
Chinese: it covered 4,800 characters and got about a quarter of the published
finals right.

What the witnesses cannot tell apart is written as undecided, never guessed:
``*(-)t`` softened or plain, ``*l(h)`` aspirated or plain, ``*[ts]`` could also
be *tš. The inland dialects settle many of these. Jianyang turned the softened
*-t *-ts into l- and *-p into β- (:func:`_jianyang`); Jiangle and Shaowu still
give an aspirated nasal its own tone (:func:`_sonorant`); Yong'an, Jiangle and
Shaowu keep *ts and *tš apart (:func:`_inland_sibilant`).

``python -m hanzihub.eval_protomin`` scores all this on published words, with
the published answers switched off.
"""
from __future__ import annotations

import csv
import itertools
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import paths, segment
from .schema import SRC_NORMAN, SRC_RECON
from .sources import mcpdict

PROTO_COL = "Proto-Min"
MC_POS_COL = "Middle Chinese (position)"
GOLD = Path(paths.ROOT) / "data" / "gold"
MIN_WITNESSES = 4      # dialects that must fit a word nobody has published
MAX_MISFITS = 1        # … and how many may not
TWO_WORDS = 3          # dialects with a second reading in another tone: two words

# tone classes A B C D = 平 上 去 入. U+1D9C, because a superscript capital C
# (U+A7F2) is missing from most fonts.
SUP_CLASS = {"A": "ᴬ", "B": "ᴮ", "C": "ᶜ", "D": "ᴰ"}
_CLASS_OF = {v: k for k, v in SUP_CLASS.items()}

# witness -> (name shown, MCPDict tables)
WITNESSES = {
    "S": ("Hokkien", ("厦門", "泉州", "漳州", "臺北")),
    "C": ("Teochew", ("汕頭", "潮州", "揭陽")),
    "F": ("Fuzhou", ("福州",)),
    "A": ("Fu'an", ("福安",)),
    "J": ("Jian'ou", ("建甌",)),
    "Y": ("Jianyang", ("建陽",)),
    "O": ("Yong'an", ("永安",)),
    "L": ("Jiangle", ("將樂",)),
    "W": ("Shaowu", ("邵武",)),
}
# Branches of Min. Jiangle and Shaowu have taken in so much Gan that they are
# asked about initials only, never about a final.
BRANCH = {"S": "south", "C": "south", "F": "east", "A": "east",
          "J": "north", "Y": "north", "O": "central"}
_CORE = "SCFJ"                    # the four every form was first tested on

# --------------------------------------------------------------------------
# Correspondences
# --------------------------------------------------------------------------
# Norman's final -> rows of regular reflexes: Hokkien | Teochew | Fuzhou | Fu'an |
# Jian'ou | Jianyang | Yong'an | Jiangle | Shaowu (empty: none of his words has one).
# Learnt from his own example words (the "norman" rows of proto_min_finals.tsv);
# the "wu" rows of that file were kept out of it, as the test.
_FINALS = {
    "y": ["u ɯ i | ɯ ə | y øy | øi i | y | y | y | y | y"],
    "uə": ["ue e | iu o | œ | œ | u | o | ɔu | u y | u"],
    "e": ["ue e | oi | ɛ a | ɛ œ | ai | ai ɔi | e | æ | ie"],
    "ie": ["ue e | oi | ie | i | ai | ai | e | e | əi",
          "i | i | ie | i | i | ie | e | ie i | i ie"],
    "əi": ["ai | ai | ai | ai ei | ɛ | e | a ia | æ e | ə"],
    "oi": ["e ə ue | o ue | ɔy ui | ɔi uoi | o | ui | ue | uæ | oi əi"],
    "ɑi": ["ua | ua | ai | ai | uɛ | ue | uɔ | æ | ai"],
    "iɑi": ["ua ia | ua ia | ie ia | e | yɛ | ye | ya | e | i"],
    "yəi": ["ui | ui | ui | øi | yɛ | | ue | uæ | əi"],
    "yi": ["ui | ui | ui | | y | y | yi | uæ | "],
    "iɑ": ["io | io ie | yo | i | iɔ | iɔ | iɯ | yo | io"],
    "io": ["u | u | uo | u | iɔ | iɔ | iɯ | o | io"],
    "au": ["a | a | a | a | au | au | o | au | au"],
    "iau": ["io | io ie | iu | ieu | iau | iɔ | iɯ | iau au | iau"],
    "eu": ["iau | iau iou | ɛu | ɛu ieu | iau | iɔ | iɯ o | iau | iau"],
    "ɑm": ["ã | ã | aŋ | aŋ | aŋ ɔŋ | aŋ ɔŋ | õ ɔm | aŋ ɛ̃ | an on"],
    "iam": ["ĩ iam | ĩ iam iɜm | ieŋ | iŋ iaŋ | iŋ | ieiŋ | eiŋ ieiŋ | iɛ̃ | ien"],
    "in": ["in | iŋ | iŋ ɛiŋ | eiŋ | eiŋ | ɔiŋ | ã iã | ĩ | in ən"],
    "it": ["it | ik | iʔ ɛiʔ | eik | i | ɔi | i | i | i"],
    "yn": ["un in ɯn | ɯŋ əŋ | yŋ øyŋ | øŋ | yiŋ uiŋ | yeiŋ | uã | uɛ̃ ɛ̃ | yen en in"],
    "un": ["un | uŋ | ouŋ ɔuŋ | ɔuŋ | ɔŋ | uŋ | uã | uɛ̃ | ən uən on"],
    "ut": ["ut | uk | ouʔ ɔuʔ | ɔuk | o | ui | ui | u | uei"],
    "ən": ["an | aŋ | ɛiŋ aiŋ | eiŋ ɛiŋ | aiŋ | aiŋ | ĩ | ɛ̃ | en an"],
    "ət": ["at | ak | ɛiʔ aiʔ | ɛik | ɛ | ɔi e | a | a i | ə"],
    "an": ["iŋ uĩ an | oĩ | ɛiŋ aiŋ ieŋ | ɛiŋ uaŋ | aiŋ | aiŋ | eiŋ | ɛ̃ | ien an"],
    "at": ["eʔ ueʔ | oiʔ | ɛiʔ aiʔ | ɛik | ai | ai | a | a | ə"],
    "ɑn": ["uã | uã ua | aŋ | aŋ | uiŋ | ueiŋ | um | uɛ̃ ɛ̃ | on an"],
    "ɑt": ["uaʔ | uaʔ | aʔ | | uɛ | ue | uɔ | o | "],
    "ian": ["ĩ | ĩ | ieŋ | iŋ | iŋ | ieiŋ | eiŋ ieiŋ | iɛ̃ ɛ̃ | ien in"],
    "iat": ["iʔ | iʔ | ieʔ | | iɛ | ie | e | ie | ie"],
    "iɑn": ["iã uã | iã uã | iaŋ | iaŋ | yiŋ uiŋ | yeiŋ | yeiŋ ieiŋ eiŋ | iɛ̃ ɛ̃ | ien in"],
    "iɑt": ["uaʔ iaʔ | uaʔ iaʔ | iaʔ | | yɛ | |  | | "],
    "ek": ["ak | ak | ɔyʔ øyʔ | œk | ɛ | e | a | a | ə"],
    "oŋ": ["ŋ̍ | ŋ̍ əŋ | ouŋ ɔuŋ | ɔuŋ | ɔŋ | ɔŋ | ɔm | ɔŋ | oŋ on"],
    "aŋ": ["ĩ ɛ̃ ẽ | ẽ ɛ̃ | aŋ | aŋ | aŋ | aŋ | õ | aŋ iaŋ | aŋ iaŋ"],
    "ak": ["eʔ ɛʔ | eʔ ɛʔ | aʔ | ak | a | a | ɔ | a | a"],
    "iaŋ": ["iã | iã | iaŋ | iaŋ | iaŋ | iaŋ | iõ | iaŋ | iaŋ"],
    "iak": ["iaʔ | iaʔ | iaʔ | | ia | ia | iɔ i | ia i | ia"],
    "iok": ["ioʔ | ioʔ ieʔ | uoʔ yoʔ | ik | iɔ | iɔ | iɯ | yo | io"],
}


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


FINALS = {f: [dict(zip("SCFAJYOLW", (frozenset(x.split()) for x in _nfd(r).split("|"))))
              for r in rows] for f, rows in _FINALS.items()}

# Finals whose usual reflexes are also what the literary layer sounds like: only
# a published word gets one of these.
_PUBLISHED_ONLY = {"in", "it", "un", "ut", "y", "yi", "yəi", "iɑ", "io", "eu"}

# Jian'ou tone number -> what it allows, per tone class and register (1 upper,
# 2 lower). Norman's Jian'ou tone 4 is numbered 8 in MCPDict.
_JIANOU_TONES = {("A", 1): {1, 3}, ("A", 2): {5, 3}, ("B", 1): {3}, ("B", 2): {6, 8},
                 ("C", 1): {5, 3}, ("C", 2): {6}, ("D", 1): {7, 3}, ("D", 2): {6, 8}}
# The other inland dialects: tone number -> tone classes it can stand for.
_INLAND_TONES = {
    "Y": {"A": {1, 2, 9}, "B": {3, 5, 6}, "C": {5, 6, 9}, "D": {7, 8}},
    "O": {"A": {1, 2}, "B": {3, 4, 5}, "C": {5}, "D": {4, 7}},
    "L": {"A": {1, 2, 7}, "B": {3, 6, 7}, "C": {5, 6}, "D": {3, 5, 7, 8}},
    "W": {"A": {1, 2, 7}, "B": {3, 6}, "C": {5, 6}, "D": {6, 7}},
}
_SONORANT_JIANOU = {"A": {5}, "B": {3, 6, 8}, "C": {6}, "D": {6, 8}}

# Initial sounds of the daughters, sorted into the classes that matter here.
_ONSETS = ["tsʰ", "tɕʰ", "tʃʰ", "tʃ", "ʃ", "β", "ɦ", "j", "w", "dʑ", "dz", "ts", "tɕ", "pʰ", "tʰ", "kʰ", "ᵐb", "ᵑg", "ⁿd",
           "p", "t", "k", "b", "d", "g", "ɡ", "m", "n", "ŋ", "l", "s", "ɕ", "ɬ", "h",
           "x", "f", "v", "z", "ɓ", "ɗ", "ʔ", "ȵ"]
_PLACE = {"p": "p", "pʰ": "ph", "t": "t", "tʰ": "th", "k": "k", "kʰ": "kh",
          "ts": "ts", "tsʰ": "tsh", "tɕ": "ts", "tɕʰ": "tsh", "s": "s", "ɕ": "s",
          "tʃ": "ts", "tʃʰ": "tsh", "ʃ": "s", "β": "β", "ɦ": "ɦ",
          "h": "h", "x": "h", "": "0", "ʔ": "0", "j": "0", "w": "0", "m": "m", "b": "m", "ᵐb": "m",
          "n": "n", "l": "l", "ŋ": "ŋ", "g": "ŋ", "ɡ": "ŋ", "ᵑg": "ŋ",
          "dz": "z", "dʑ": "z", "z": "z"}

# Middle Chinese initials whose Proto-Min sibilant series is regular
_DENTAL_SIB = set("精清從")
_PALATAL_SIB = set("章昌船書常禪")


@dataclass(frozen=True)
class Reading:
    """One dialect reading of a character."""
    onset: str
    rhyme: str
    tone: str          # tone class + register, "A1" … "D2"
    num: int           # the table's own tone number
    literary: bool
    point: str         # dialect table

    @property
    def place(self) -> str:
        return _PLACE.get(self.onset, "?")


@dataclass
class Proto:
    char: str
    form: str                       # "*tiaŋᴮ"
    final: str
    tone: str                       # A B C D
    published: str = ""             # citation of the whole form
    final_cite: str = ""            # citation of the final alone
    initial_cite: str = ""
    witnesses: dict[str, str] = field(default_factory=dict)   # name -> syllable
    misfits: list[str] = field(default_factory=list)          # have the word, don't fit


# --------------------------------------------------------------------------
# Dialect tables
# --------------------------------------------------------------------------
_CELL = re.compile(r"^([^\d\s]+?)(\d+)([-=+*/\\@?]*)$")
_CLASS8 = {1: "A1", 2: "A2", 3: "B1", 4: "B2", 5: "C1", 6: "C2", 7: "D1", 8: "D2"}
_CLASS_TEOCHEW = {1: "A1", 5: "A2", 2: "B1", 6: "B2", 3: "C1", 7: "C2", 4: "D1", 8: "D2"}
_CLASS_JIANYANG = {**_CLASS8, 9: "A2"}
_CLASSES = {"汕頭": _CLASS_TEOCHEW, "潮州": _CLASS_TEOCHEW, "建陽": _CLASS_JIANYANG}


def split_syllable(s: str) -> tuple[str, str]:
    """(onset, rhyme) of a table's IPA syllable; a syllabic nasal is all rhyme."""
    for o in _ONSETS:
        if s.startswith(o) and len(s) > len(o):
            if s[len(o)] in "̩̍":
                return "", s
            return o, s[len(o):]
    return "", s


@lru_cache(maxsize=1)
def dialect_readings() -> dict[str, dict[str, tuple[Reading, ...]]]:
    """char -> witness -> its readings, from the MCPDict tables."""
    out: dict[str, dict[str, list[Reading]]] = defaultdict(lambda: defaultdict(list))
    for w, (_name, points) in WITNESSES.items():
        for point in points:
            classes = _CLASSES.get(point, _CLASS8)
            for line in (mcpdict.OUT_DIR / f"{point}.tsv").read_text("utf-8").splitlines():
                cells = line.split("\t")
                if line.startswith("#") or len(cells) < 2 or len(cells[0]) != 1:
                    continue
                if point == "揭陽" and w in out[cells[0]]:      # only fills gaps
                    if any(r.point != point for r in out[cells[0]][w]):
                        continue
                for r in cells[1].split("/"):
                    m = _CELL.match(r.strip())
                    if not m or int(m[2]) not in classes:
                        continue
                    num, tag = int(m[2]), m[3]
                    out[cells[0]][w].append(Reading(
                        *split_syllable(_nfd(m[1])), classes[num], num,
                        any(t in tag for t in "=?@"), point))
    return {c: {w: tuple(rs) for w, rs in d.items()} for c, d in out.items()}


def _tsv(name: str) -> list[dict[str, str]]:
    path = GOLD / name
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader((ln for ln in f if not ln.lstrip().startswith("#")),
                                   delimiter="\t"))


# --------------------------------------------------------------------------
# The literary layer
# --------------------------------------------------------------------------
class _Literary:
    """Which rhymes the borrowed literary readings use, per Middle Chinese rime.

    From the readings the tables mark 文. A rhyme never found there, for a rime
    that does have marked readings, points to the inherited layer."""

    def __init__(self, table: dict, mc: dict[str, list[dict]]):
        self.mc = mc
        self.seen: dict[tuple, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
        for char, d in table.items():
            for w, rs in d.items():
                for r in rs:
                    if r.literary:
                        for k in self._keys(char):
                            self.seen[k][w][r.rhyme] += 1

    def _keys(self, char: str) -> set[tuple]:
        return {(p["rime"], p["tone"] == "入") for p in self.mc.get(char, [])}

    def inherited(self, char: str, w: str, rhymes: set[str]) -> bool:
        keys = self._keys(char)
        if not any(self.seen[k][w] for k in keys):
            return False
        return not any(self.seen[k][w][r] for k in keys for r in rhymes)


# --------------------------------------------------------------------------
# Finals and tone classes
# --------------------------------------------------------------------------
def _tone_fits(w: str, r: Reading, tone: str) -> bool:
    if w == "J":
        return any(r.num in _JIANOU_TONES[tone, reg] for reg in (1, 2)) \
            or r.num in _SONORANT_JIANOU[tone]
    if w in _INLAND_TONES:
        return r.num in _INLAND_TONES[w][tone]
    # 陽上 has merged with 陽去 outside Quanzhou and Teochew; Jieyang mixes them
    if r.point == "揭陽" and r.tone in ("B2", "C2"):
        return tone in "BC"
    return r.tone[0] == tone or (tone == "B" and w != "C" and r.tone == "C2")


def match(readings: dict[str, tuple[Reading, ...]], final: str, tone: str
          ) -> dict[str, tuple[Reading, ...]]:
    """The readings of each witness that fit a final and tone class (best row)."""
    return _match(readings, final, tone)[0]


def _match(readings, final: str, tone: str) -> tuple[dict, set[str]]:
    """:func:`match`, and the witnesses that have the word but don't fit. One
    whose reflex of the final isn't known is neither."""
    best: tuple[dict, set[str]] = ({}, set())
    for row in FINALS.get(final, []):
        got = {}
        for w, rs in readings.items():
            ok = tuple(r for r in rs if not r.literary and r.rhyme in row[w]
                       and _tone_fits(w, r, tone))
            exact = tuple(r for r in ok if r.tone[0] == tone)
            if ok:
                got[w] = exact if exact and w in "SCFA" else ok
        if _weight(got) > _weight(best[0]):
            best = got, {w for w in readings if w in BRANCH and row[w] and w not in got}
    return best


def _reflex(w: str, final: str) -> bool:
    """Is this witness's regular reflex of the final known?"""
    return any(row[w] for row in FINALS[final])


def _weight(got: dict) -> int:
    """How many witnesses speak for a final (Jiangle and Shaowu aren't asked)."""
    return sum(w in BRANCH for w in got)


def _branches(got: dict) -> set[str]:
    return {BRANCH[w] for w in got if w in BRANCH}


def _enough(got: dict) -> bool:
    """Do these readings carry a word nobody has published?"""
    return _weight(got) >= MIN_WITNESSES and len(_branches(got)) >= 3


def _best_tone(fits: list[tuple[str, str, dict]]) -> list[tuple[str, str, dict]]:
    """Of one final's tone classes, the one most witnesses fit; none on a tie, or
    when the character is two words (間 "room" A, "gap" C)."""
    most = max((_weight(g) for *_, g in fits), default=0)
    top = [x for x in fits if _weight(x[2]) == most]
    if len(top) != 1:
        return []
    best = top[0][2]
    for _, _, g in fits:
        apart = {w: g[w] for w in g if w in BRANCH and set(g[w]) - set(best.get(w, ()))}
        if g is not best and _weight(apart) >= TWO_WORDS and len(_branches(apart)) > 1:
            return []
    return top


def finals(readings: dict[str, tuple[Reading, ...]]) -> list[tuple[str, str, dict]]:
    """Every (final, tone class, matching readings) the dialects support: at least
    MIN_WITNESSES fit, at most MAX_MISFITS don't, from three branches or more, and
    no branch that has the word is left out."""
    labial = any(r.rhyme.endswith("m") for w in "SC" for r in readings.get(w, ()))
    out = []
    for f in FINALS:
        # *-iam and *-ian meet as ĩ : ĩ : ieŋ : iŋ; a surviving -m tells them apart
        if (f == "ian" and labial) or (f == "iam" and not labial):
            continue
        fits = []
        for tone in "D" if f[-1] in "ptk" else "ABC":
            got, misfits = _match(readings, f, tone)
            if (_enough(got) and len(misfits) <= MAX_MISFITS
                    and {BRANCH[w] for w in misfits} <= _branches(got)):
                fits.append((f, tone, got))
        if fits:
            out += _best_tone(fits) or fits
    return out


class _Licence:
    """Which Middle Chinese rimes each final is published for.

    The dialects alone can't separate every pair of Norman's finals (*-oŋ and
    *-on meet in most of them), and :data:`FINALS` holds only those he is quoted for.
    So an unpublished word takes a final only from a rime where a published word
    has it: 蒜 (桓韻) does not get the *-oŋ of 霜 (陽韻)."""

    def __init__(self, mc: dict[str, list[dict]]):
        self.mc = mc
        self.words: dict[tuple, set[str]] = defaultdict(set)
        for row in _tsv("proto_min_finals.tsv"):
            for k in self._keys(row["char"]):
                self.words[row["final"], k].add(row["char"])

    def _keys(self, char: str) -> set[tuple]:
        return {(p["rime"], p["division"], p["openness"], p["tone"] == "入")
                for p in self.mc.get(char, [])}

    def allows(self, char: str, final: str) -> bool:
        """Does another word, of the same rime, have this final in print?"""
        return any(self.words[final, k] - {char} for k in self._keys(char))


def _trusted(char: str, final: str, got: dict, lit: _Literary, licence: _Licence) -> bool:
    """Is this unpublished word's match the inherited layer, not a borrowing?"""
    if final in _PUBLISHED_ONLY or not licence.allows(char, final):
        return False
    rh = {w: {r.rhyme for r in rs} for w, rs in got.items()}
    old = {w for w in _CORE if w in got and lit.inherited(char, w, rh[w])}
    if len(old) < 2 and "S" not in old:
        return False
    if final == "oi":               # Xiamen e : Quanzhou ə, not the ue of *-uə
        return any((r.point, r.rhyme) in {("厦門", "e"), ("泉州", "ə")} for r in got.get("S", ()))
    if final == "iam":
        return any(r.rhyme == _nfd("ĩ") for r in got.get("S", ()))
    if final == "ie":               # only the 雞 row; i : i : ie : i is also literary
        return "S" not in rh or not rh["S"] <= {"i"}
    if final == "ən":               # -an is the literary reading of the 山 rimes
        return not any(p["rime"] in "寒刪山先仙元" for p in lit.mc.get(char, []))
    return True


# --------------------------------------------------------------------------
# Initials
# --------------------------------------------------------------------------
_VOICED = {"p": "b", "t": "d", "k": "g", "ts": "dz", "tš": "dž"}
_SOFT = {  # Jian'ou tones that show a softened / a plain initial
    ("A", 1): ({3}, set()), ("C", 1): ({3}, {5}), ("D", 1): ({3}, {7}),
    ("A", 2): ({3}, {5}), ("B", 2): ({8}, {6}), ("D", 2): ({8}, {6}),
}


_REGISTER_YONGAN = {("A", 1): {1}, ("A", 2): {2}, ("B", 1): {3}, ("B", 2): {4, 5},
                    ("C", 1): {5}, ("C", 2): {5}, ("D", 1): {7}, ("D", 2): {4}}


def _register(got: dict, tone: str, aspirated: bool) -> int | None:
    """1 upper, 2 lower, from the coastal tones; None when they disagree."""
    regs = set()
    for w in "SCF":
        if w not in got:
            continue
        if any(x.point == "揭陽" and x.tone in ("B2", "C2") for x in got[w]):
            regs.add(2)
            continue
        r = {int(x.tone[1]) for x in got[w]}
        # Fuzhou puts *Dh words of class C in the upper register
        if w == "F" and tone == "C" and aspirated:
            continue
        if len(r) > 1:
            return None
        regs |= r
    return regs.pop() if len(regs) == 1 else None


def _sibilant(char: str, mc: dict, fricative: bool, got: dict) -> str:
    """"s" (*ts series), "š" (*tš series) or "[s]" when either is possible."""
    inis = {p["initial"] for p in mc.get(char, [])}
    dental = _DENTAL_SIB | (set("心") if fricative else set())
    if inis and inis <= dental:
        return "s"
    if inis and inis <= _PALATAL_SIB:
        return "š"
    # 醒 席 象: *tš series for Norman, though the inland dialects have ts- and s-
    if inis & set("心邪"):
        return "[s]"
    return _inland_sibilant(got)


# Yong'an, Jiangle and Shaowu still keep *ts and *tš apart; so does Jianyang,
# where *tsh became tʰ, but its tsʰ can be either.
_SERIES = {"O": {"ts": "s", "tsʰ": "s", "s": "s", "tʃ": "š", "tʃʰ": "š", "ʃ": "š"},
           "W": {"ts": "s", "tsʰ": "s", "s": "s", "tʰ": "s", "tɕ": "š", "tɕʰ": "š", "ɕ": "š"},
           "Y": {"tʰ": "s"}}
_SERIES["L"] = _SERIES["O"]


def _inland_sibilant(got: dict) -> str:
    """The series two or more inland dialects show, if they all show the same."""
    said = {}
    for w, onsets in _SERIES.items():
        # before ɿ Yong'an and Jiangle have merged the two
        v = {onsets[r.onset] for r in got.get(w, ())
             if r.onset in onsets and not r.rhyme.startswith("ɿ")}
        if len(v) == 1:
            said[w] = v.pop()
        elif v:
            return "[s]"
    return next(iter(said.values())) if len(said) > 1 and len(set(said.values())) == 1 else "[s]"


def initial(char: str, tone: str, got: dict, mc: dict) -> tuple[str, dict] | None:
    """Norman's initial for the matching readings, with what the witnesses leave
    open in brackets, and the readings it rests on. None when they contradict each
    other.

    The coast (Hokkien, Teochew, Fuzhou or else Fu'an) is compared with Jian'ou;
    where Jian'ou alone is at odds (聽 with the wrong tone), with Yong'an."""
    coast = {w: got[w] for w in "SC" if w in got}
    if "F" in got or "A" in got:
        coast["F"] = got.get("F") or got["A"]
    inland = [w for w in "JO" if w in got]
    for w in inland or [None]:
        use = {**coast, **({w: got[w]} if w else {})}
        ini = _combine(char, tone, use, got, mc)
        if ini is not None:
            drop = set() if w != "O" else {"J"}
            return ini, {k: v for k, v in got.items() if k not in drop}
    return None


def _combine(char: str, tone: str, use: dict, got: dict, mc: dict) -> str | None:
    """A witness may have the rhyme with two initials (成 siã and tsʰiã): every
    combination is tried, and the initial counts only if a single one works."""
    places = {w: sorted({r.place for r in rs}) for w, rs in use.items()}
    found = set()
    for combo in itertools.product(*places.values()):
        pl = dict(zip(places, combo))
        found.add(_one_initial(char, tone, pl, mc, {
            **{w: got[w] for w in "AYLWO" if w in got},
            **{w: tuple(r for r in rs if r.place == pl[w]) for w, rs in use.items()}}))
    found.discard(None)
    return found.pop() if len(found) == 1 else None


def _one_initial(char: str, tone: str, pl: dict[str, str], mc: dict, got: dict) -> str | None:
    coast = {pl[w] for w in "SCF" if w in pl}
    inland = pl.get("J", pl.get("O"))
    jianou = "J" in pl
    tones = {r.num for r in got["J" if jianou else "O"]} if inland is not None else set()
    allowed = _JIANOU_TONES if jianou else _REGISTER_YONGAN
    every = set(pl.values())
    jt = tones if jianou else set()

    # sonorants
    if every <= {"m"}:
        return _sonorant("m", tone, got, pl, jt)
    if coast <= {"n", "l", "z", "h"} and coast & {"n", "l", "z"}:
        if inland == "s":
            return "lh"
        if pl.get("F") == "l" or (inland == "l" and "F" not in pl):
            return _sonorant("l", tone, got, pl, jt) if inland in ("l", None) else None
        if pl.get("F") == "n" and inland in ("n", None, *(() if jianou else ("ŋ",))):
            return _sonorant("n", tone, got, pl, jt)
        return None
    if coast <= {"ŋ", "h"} and "ŋ" in coast and inland in ("ŋ", None):
        return _sonorant("ŋ", tone, got, pl, jt)

    # obstruents
    aspirated = bool(coast) and all(p.endswith("h") and len(p) > 1 for p in coast)
    if not aspirated and any(p.endswith("h") and len(p) > 1 for p in every):
        return None
    reg = _register(got, tone, aspirated)
    if reg is None:
        return None
    if tones and not tones & allowed[tone, reg]:
        return None
    if len(coast) == 1 and coast <= {"ph", "th", "kh"}:
        c = next(iter(coast))
        if inland not in (c, None):
            return None
        return c if reg == 1 else _VOICED[c[0]] + "h"
    if len(coast) == 1 and coast <= {"p", "t", "k"}:
        c = next(iter(coast))
        if inland not in (c, "0", None) or (inland == "0" and (c == "t" or not jianou)):
            return None
        return _soften(c if reg == 1 else _VOICED[c], tone, reg, got, pl)
    if coast == {"tsh"}:
        if inland not in ("tsh", None) and not (inland == "s" and reg == 2):
            return None
        s = "š" if inland == "s" and jianou else _sibilant(char, mc, False, got)
        return _sib(("t" if reg == 1 else "d") + "{}h", s, reg)
    if coast == {"ts"} or (coast == {"ts", "s"} and pl.get("F") == "s" and reg == 2):
        if inland not in ("ts", "0", None) or (inland == "0" and not jianou):
            return None
        s = "š" if inland == "0" else _sibilant(char, mc, False, got)
        return _soften(_sib(("t" if reg == 1 else "d") + "{}", s, reg), tone, reg, got, pl)
    if every <= {"s"}:
        return _sib("{}", _sibilant(char, mc, True, got), reg)
    if every <= {"h"}:
        return "x" if reg == 1 else "ɣ"
    if every <= {"0"}:
        return "ʔ" if reg == 1 else "(ɦ)"
    return None


def _sib(pattern: str, s: str, reg: int) -> str:
    """"t{}h" + "š" -> tšh; "[s]" brackets the whole sound: [ts], [dz], [s]."""
    letter = s.strip("[]")
    if reg == 2:
        letter = {"s": "z", "š": "ž"}[letter]
    out = pattern.format(letter)
    if s[0] != "[":
        return out
    return f"[{out[:-1]}]h" if out.endswith("h") else f"[{out}]"


def _soften(c: str, tone: str, reg: int, got: dict, pl: dict[str, str]) -> str:
    """Add the hyphen of Norman's softened series, "(-)" when it isn't settled."""
    jt = {r.num for r in got["J"]} if "J" in pl else set()
    return _softness(c, tone, reg, jt, pl.get("J"),
                     [(r.onset, r.num) for r in got.get("Y", ())])


def _softness(c: str, tone: str, reg: int, jt: set[int], inland: str | None,
              jianyang: list[tuple[str, int]] = ()) -> str:
    soft, plain = _SOFT.get((tone, reg), (set(), set()))
    said = set()
    if inland == "0" or (jt and jt <= soft):
        said.add("-")
    elif jt and jt <= plain:
        said.add("")
    heard = {_jianyang(c, tone, reg, o, n) for o, n in jianyang}
    if len(heard) == 1:
        y = heard.pop()
        # tone 1 is plain only when both have it: softened 飢 has it in Jianyang
        if y == "" and (tone, reg) == ("A", 1) and jt != {1}:
            y = None
        if y is not None:
            said.add(y)
    return ({"-": "-" + c, "": c}[said.pop()]) if len(said) == 1 else "(-)" + c


def _jianyang(c: str, tone: str, reg: int, onset: str, num: int) -> str | None:
    """What one Jianyang reading says: "-" softened, "" plain, None neither.

    There the softened *-t *-ts are l-, *-p is β- or ɦ-, and their tones are 9
    (classes A and C) and 8 (upper D)."""
    bare = c.strip("[]")
    if num == 9 or ((tone, reg) == ("D", 1) and num == 8):
        return "-"
    if tone == "A" and num == 2 and onset in ("l", "β", "ɦ"):     # 重 leiŋ2, 平 βɔiŋ2
        return None
    if onset in ("β", "ɦ", "") or (onset == "l" and bare[0] in "td"):
        return "-"
    if onset not in ("p", "t", "k", "ts"):
        return None
    if bare[0] in "td":
        # 指 is softened, with ts-: *tš is only safe where the tone shows it
        return "" if tone == "A" or not set(c) & set("[šž") else None
    # 吠 拔 縣 厚 are softened, yet have p- k- and no tone of their own
    return "" if tone == "A" or reg == 1 else None


# Tone numbers of a (plain, aspirated) sonorant, per tone class
_ASPIRATED_TONES = {
    "F": {"C": ({6}, {5})}, "A": {"C": ({6}, {5})},
    "L": {"A": ({2}, {7}), "C": ({6}, {5}), "D": ({8}, {5})},
    "W": {"A": ({2}, {7}), "C": ({6}, {5}), "D": ({6}, {7})},
}


def _sonorant(c: str, tone: str, got: dict, pl: dict, jt: set[int]) -> str | None:
    """Plain or aspirated *m *n *ŋ *l: a Southern h-, an inland s- for *lh, or the
    tones of Fuzhou, Fu'an, Jiangle and Shaowu."""
    if jt and not jt & (_SONORANT_JIANOU[tone] | {8}):
        return None
    if c != "l" and "h" in (pl.get("S"), pl.get("C")):
        return c + "h"
    if c == "l" and any(r.onset == "s" for r in got.get("Y", ())):
        return "lh"
    votes = {}
    for w, table in _ASPIRATED_TONES.items():
        nums = {r.num for r in got.get(w, ())}
        plain, asp = table.get(tone, (set(), set()))
        if nums and nums <= asp:
            votes[w] = "h"
        elif nums and nums <= plain:
            votes[w] = ""
    for w in "OLW":
        if c == "l" and any(r.onset in ("s", "ʃ", "ɕ") for r in got.get(w, ())):
            votes[w] = "h"
    # Fuzhou's tones alone are enough; the others count from two
    if len(set(votes.values())) == 1 and (len(votes) > 1 or "F" in votes):
        return c + next(iter(votes.values()))
    return c + "(h)"


# --------------------------------------------------------------------------
# Published words
# --------------------------------------------------------------------------
# The same word in another spelling: what is published for one holds for both.
_SAME_WORD = [("葯", "藥"), ("閑", "閒"), ("牀", "床"), ("踦", "徛"), ("竈", "灶"),
              ("脚", "腳"), ("粿", "餜"), ("柏", "栢"), ("值", "値")]


def _both_spellings(table: dict) -> dict:
    for a, b in _SAME_WORD:
        for x, y in ((a, b), (b, a)):
            if x in table and y not in table:
                table[y] = table[x]
    return table


def published_forms() -> dict[str, tuple[str, str]]:
    """char -> (Norman's full form with a raised tone class, citation)."""
    out = {}
    for row in _tsv("proto_min_norman.tsv"):
        form = row["proto_min"].strip()
        out[row["char"].strip()] = (form[:-1] + SUP_CLASS[form[-1]], row["citation"].strip())
    return _both_spellings(out)


def published_finals() -> dict[str, tuple[str, str]]:
    """char -> (Norman's final, citation)."""
    return _both_spellings({r["char"]: (r["final"], r["citation"])
                            for r in _tsv("proto_min_finals.tsv")})


def published_initials() -> dict[str, tuple[str, str]]:
    """char -> (Norman's initial, citation); a character listed twice is left out."""
    seen = defaultdict(list)
    for r in _tsv("proto_min_norman_initials.tsv"):
        # Norman later gave up *ń, which no dialect keeps apart from *n
        seen[r["char"]].append((r["proto_onset"].strip().lstrip("*").replace("ń", "n"),
                                r["citation"].strip()))
    return _both_spellings({c: v[0] for c, v in seen.items() if len({o for o, _ in v}) == 1})


_BARE = re.compile(r"[\[\]()-]")


def _same_series(pub: str, ours: str | None) -> bool:
    """Do a published initial and ours describe the same word (淡 *-ts, "insipid",
    is not the 淡 that the dialects read with t-)?"""
    if ours is None:
        return True
    def series(o: str) -> str:
        o = _BARE.sub("", o).replace("š", "s").replace("ž", "z")
        o = o[:-1] if len(o) > 1 and o.endswith("h") else o
        return {"b": "p", "d": "t", "g": "k", "dz": "ts", "z": "s", "ɣ": "x",
                "ɦ": "0", "∅": "0", "ʔ": "0"}.get(o, o)
    return series(pub) == series(ours)


# --------------------------------------------------------------------------
# Putting it together
# --------------------------------------------------------------------------
def _mc_positions(long_df: pd.DataFrame) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    sub = long_df[long_df["column"] == MC_POS_COL]
    for char, reading in zip(sub["char"], sub["reading"]):
        for part in segment.iter_readings(reading):
            p = segment.parse_mc_position(part)
            if p:
                out[char].append(p)
    return out


def reconstruct(long_df: pd.DataFrame, *, use_published: bool = True) -> dict[str, Proto]:
    """char -> its Proto-Min form. ``use_published=False`` leaves the published
    answers out, for testing the method on them."""
    table = dialect_readings()
    mc = _mc_positions(long_df)
    lit, licence = _Literary(table, mc), _Licence(mc)
    forms = published_forms() if use_published else {}
    pub_f = published_finals() if use_published else {}
    pub_i = published_initials() if use_published else {}

    out: dict[str, Proto] = {}
    for char, readings in table.items():
        if char in forms:
            continue
        cite_f = cite_i = ""
        if char in pub_f:
            final, cite_f = pub_f[char]
            fits = _best_tone([(final, t, match(readings, final, t))
                               for t in ("D" if final[-1] in "ptk" else "ABC")])
            fits = [x for x in fits if _weight(x[2]) >= 2]
            # Hokkien and Teochew are one branch: two of a kind don't reach Proto-Min,
            # unless nothing is left to work out (*ŋhiakᴰ 額: a stop is class D)
            if not (char in pub_i and final[-1] in "ptk"):
                fits = [x for x in fits if len(_branches(x[2])) > 1]
        else:
            fits = finals(readings)
        if len(fits) != 1:
            continue
        final, tone, got = fits[0]
        if char not in pub_f and not _trusted(char, final, got, lit, licence):
            continue
        ini, got = initial(char, tone, got, mc) or (None, got)
        if char in pub_i and _same_series(pub_i[char][0], ini):
            ini, cite_i = pub_i[char]
        elif char in pub_i or ini is None or not (cite_f or _enough(got)):
            continue
        ini = ini.replace("∅", "")
        out[char] = Proto(char, f"*{ini}{final}{SUP_CLASS[tone]}", final, tone, "",
                          cite_f, cite_i, _shown(got), [
                              WITNESSES[w][0] for w in WITNESSES if w in BRANCH
                              and w in readings and w not in got and _reflex(w, final)])
    for char, (form, cite) in forms.items():
        out[char] = Proto(char, form, "", _CLASS_OF[form[-1]], cite)
    for a, b in _SAME_WORD:             # a spelling the tables don't list
        for x, y in ((a, b), (b, a)):
            if x in out and y not in table:
                out[y] = replace(out[x], char=y)
    return out


def evidence(p: Proto) -> dict:
    """What a form rests on, for the reader: k "pub" with its citation c, or
    "fit" with the matching syllables w, the dialects x whose readings don't fit,
    and any published part (f final, i initial)."""
    if p.published:
        return {"k": "pub", "c": p.published}
    out: dict = {"k": "fit", "w": [[n, s] for n, s in p.witnesses.items()]}
    if p.misfits:
        out["x"] = p.misfits
    if p.final_cite:
        out["f"] = p.final_cite
    if p.initial_cite:
        out["i"] = p.initial_cite
    return out


def partials(long_df: pd.DataFrame, forms: dict[str, Proto]) -> dict[str, dict]:
    """char -> its published initial and/or final, for characters without a form:
    k "part", with i or f (their citations) and p, the parts as "*x-" or "*-iaŋ".

    The two are never joined up: they may come from different words written with one
    character (鹽 "salt", "to salt"). An initial at odds with the dialects' own word
    (淡 成) is left out."""
    blind = reconstruct(long_df, use_published=False)
    out: dict[str, dict] = {}
    for char, (ini, cite) in published_initials().items():
        ours = blind.get(char)
        if ours:
            ini_here = ours.form[1:-1].removesuffix(ours.final)
            if not _same_series(ini, ini_here):
                continue
        out[char] = {"k": "part", "p": [f"*{ini}-"], "i": cite}
    for char, (final, cite) in published_finals().items():
        d = out.setdefault(char, {"k": "part", "p": []})
        d["p"].append(f"*-{final}")
        d["f"] = cite
    return {c: d for c, d in out.items() if c not in forms}


def _shown(got: dict) -> dict[str, str]:
    """The matching syllable of each witness, for the reader."""
    return {WITNESSES[w][0]: unicodedata.normalize("NFC", got[w][0].onset + got[w][0].rhyme)
            for w in WITNESSES if w in got}


def proto_min(long_df: pd.DataFrame, *, verbose: bool = True) -> list[dict]:
    """Proto-Min records for the long table."""
    forms = reconstruct(long_df)
    if verbose:
        n = sum(bool(p.published) for p in forms.values())
        print(f"[recon] Proto-Min: {n} published forms, {len(forms) - n} worked out "
              f"from matching colloquial readings")
    return [{"char": p.char, "column": PROTO_COL, "reading": p.form,
             "source": SRC_NORMAN if p.published else SRC_RECON,
             "locality": "", "conf": None} for p in forms.values()]


def run(long_df: pd.DataFrame, *, verbose: bool = True) -> pd.DataFrame:
    """Append Proto-Min rows to the long table."""
    recs = proto_min(long_df, verbose=verbose)
    if not recs:
        return long_df
    return pd.concat([long_df, pd.DataFrame.from_records(recs)],
                     ignore_index=True)
