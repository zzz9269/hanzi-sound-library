"""Proto-Southern-Min: the ancestor of Hokkien, Teochew and their close relatives.

Kwok (2018: 180-203), as listed on Wiktionary's "Appendix:Proto-Southern Min
reconstructions" (:func:`forms`).

:func:`worked_out` extends it to words that sound the same way: 東 has the everyday
reading of 冬 *taŋ1 everywhere, so it gets *taŋ1. Each part of a form (first consonant,
ending, tone) must be one Kwok's words show turning into just those sounds, in at least
five places. ``python -m hanzihub.southern_min`` hides each of Kwok's words in turn and
scores the answer. These are never mixed with the published forms.

The list goes by meaning, so a form can belong to another word than its character
("affair" 事 has *tai6, which is 代). Each form was checked against the character's
Hokkien and Teochew readings and its Middle Chinese; SKIP holds the ones that failed.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter, defaultdict

from . import old_min
from .reconstruct import _tsv, dialect_readings

COLUMN = "Proto-Southern-Min"

# (character, form) left out -> why
SKIP = {
    ("事", "*tai6"): "the word is 代",
    ("層", "*tsʰan2"): "'field' is 田 / 塍",
    ("簪", "*tʰoi1"): "'hairpin' is 釵",
    ("鯉", "*tai4"): "another word for carp (鮘): no t- in 鯉",
    ("鹿", "*tɯk8"): "no t- in 鹿's Hokkien or Teochew readings",
    ("罩", "*tsau4"): "ts- and the tone don't fit 罩",
    ("夾", "*ŋoiʔ7"): "ŋ- doesn't fit 夾 (挾?)",
    ("樹", "*tsiu6"): "listed without the puff of air its dialect forms have (tsʰ-)",
    ("綴", "*tuø3"): "tone 3 against a departing-tone word: a likely slip for 5",
    ("麴", "*kʰɯk8"): "tone 8 against 7 in the dialects and the other form",
    ("蒂", "*tiʔ7"): "no reading of 蒂 ends in a stop",
}
# initial, vowels, ending, tone; 唔 *m6 is all ending
FORM = re.compile(r"^\*(tsʰ|ts|[ptk]ʰ|[mnŋ]h|[ptkbdɡmnŋlshz])??([aeiouøɯɿ\u0303]*)([mnŋptkʔ]?)([1-8])$")


def _gloss(s: str) -> str:
    s = re.sub(r"<ref.*", "", s)
    verb = "(v.)" in s
    s = ("to " if verb else "") + re.sub(r"\s*\((?:\d|n\.|v\.)\)", "", s).strip()
    s = s.replace("’", "'")
    return "measure word for " + s[8:] if s.startswith("CLF for ") else s


def forms() -> dict[str, list[dict]]:
    """char -> [{t form, g meanings, q 1 if the list marks it uncertain}]"""
    out: dict[str, dict[str, dict]] = {}
    for row in _tsv("proto_southern_min_kwok.tsv"):
        char = row["char"]
        for alt in row["notes"].split("~"):
            form = "*" + alt.replace("(?)", "").replace(" \u0303", "").strip().lstrip("*")
            form = form.replace("õ\u0303", "õ")            # 千: a doubled tilde
            if (char, form) in SKIP:
                continue
            if not FORM.match(unicodedata.normalize("NFD", form)):
                raise ValueError(f"{char}: unreadable Proto-Southern-Min form {form!r}")
            d = out.setdefault(char, {}).setdefault(form, {"t": form, "g": []})
            g = _gloss(row["gloss"])
            if g not in d["g"]:
                d["g"].append(g)
            if "(?)" in alt:
                d["q"] = 1
    res = {}
    for char, by_form in out.items():
        for d in by_form.values():
            # the plain meaning before the measure-word use
            d["g"] = "; ".join(sorted(d["g"], key=lambda g: g.startswith("measure word")))
        res[char] = list(by_form.values())
    return res


# ---------------------------------------------------------------- worked out --
TEOCHEW = ("汕頭", "潮州", "揭陽")
PLACE = {"泉州": "Quanzhou", "漳州": "Zhangzhou", "厦門": "Xiamen", "臺北": "Taipei",
         "汕頭": "Swatow", "潮州": "Chaozhou", "揭陽": "Jieyang"}
_CLASS = dict(zip("12345678", ("A1", "A2", "B1", "B2", "C1", "C2", "D1", "D2")))
_MC_TONE = {"平": "12", "上": "346", "去": "56", "入": "78"}
MIN_PLACES, SURE = 5, .9


def _split(form: str) -> tuple[str, str, str]:
    ini, vowels, coda, tone = FORM.match(unicodedata.normalize("NFD", form)).groups()
    return ini or "", vowels + coda, tone


def _join(parts: tuple[str, str, str]) -> str:
    return unicodedata.normalize("NFC", "*" + "".join(parts))


def _places() -> dict[str, dict[str, dict[tuple[str, str, str], bool]]]:
    """char -> place -> {(onset, rhyme, tone class): is it the bookish reading}"""
    out: dict = defaultdict(lambda: defaultdict(dict))
    for c, ws in dialect_readings().items():
        for w in "SC":
            for r in ws.get(w, ()):
                out[c][r.point][r.onset, r.rhyme, r.tone] = r.literary
    return old_min.add_same(out)


class _Model:
    """How each part of Kwok's forms came out in each place, counted from his words."""

    def __init__(self):
        self.places = _places()
        self.kwok = {c: [_split(f["t"]) for f in fs if not f.get("q")] for c, fs in forms().items()}
        # count[part 0-2][place][sound] -> Counter of proto parts
        self.count = [defaultdict(lambda: defaultdict(Counter)) for _ in range(3)]
        self.came_out = {(c, p): self._line_up(c, p) for c, ps in self.kwok.items() for p in ps}
        for (_, parts), at in self.came_out.items():
            self._add(parts, at, 1)
        old = old_min.readings()
        self.old = {col: {c: [(r["p"], r.get("k")) for r in rs if "w" not in r]
                          for c, rs in old[col].items()} for col in (old_min.MANILA, old_min.ZHANGPU)}
        # sounds each proto ending and consonant has in the old tables
        self.old_seen = {col: self._old_counts(col) for col in self.old}

    @staticmethod
    def _tone_ok(tone: str, cls: str) -> bool:
        return cls == _CLASS[tone] or {cls, _CLASS[tone]} == {"B2", "C2"}

    def _line_up(self, char: str, parts) -> dict:
        """place -> which of the character's readings continues this form"""
        if not hasattr(self, "_typical"):
            t = self._typical = (defaultdict(Counter), defaultdict(Counter))
            for c, ps in self.kwok.items():
                for p in ps:
                    for place, rs in self.places.get(c, {}).items():
                        for r in rs:
                            if self._tone_ok(p[2], r[2]):
                                t[0][p[0], place][r[0]] += 1
                                t[1][p[1], place][r[1]] += 1
        out = {}
        for place, rs in self.places.get(char, {}).items():
            best = (0, None)
            for r in rs:
                if self._tone_ok(parts[2], r[2]):
                    a, b = (self._typical[k][parts[k], place] for k in (0, 1))
                    best = max(best, (a[r[0]] / a.total() + b[r[1]] / b.total(), r),
                               key=lambda x: x[0])
            if best[0] > .35:
                out[place] = best[1]
        return out

    def _add(self, parts, at, by: int) -> None:
        for place, r in at.items():
            for k in range(3):
                self.count[k][place][r[k]][parts[k]] += by

    def _old_counts(self, col):
        n = (defaultdict(Counter), defaultdict(Counter))
        for c, ps in self.kwok.items():
            for (o, f, t), _ in self.old[col].get(c, ()):
                for p in ps:
                    if t == p[2].replace("4", "6"):
                        n[0][p[0]][o] += 1
                        n[1][p[1]][f] += 1
        return n

    def _old_agrees(self, char: str, parts, own=()) -> bool:
        """The old tables, where they have the character, must have a reading this form
        could give, and not only one marked bookish beside an everyday one."""
        for col, table in self.old.items():
            rs = table.get(char)
            if not rs:
                continue
            ini, fin = self.old_seen[col]
            less = 1 if parts in own else 0        # a hidden word can't vouch for itself
            fit = [k for (o, f, t), k in rs if t == parts[2].replace("4", "6")
                   and ini[parts[0]][o] > less and fin[parts[1]][f] > less]
            if not fit or (all(k == "l" for k in fit) and any(k == "v" for _, k in rs)):
                return False
        return True

    def form(self, char: str, mc_tones: set[str], *, hide: bool = False):
        """(parts, {place: reading}) or None; hide leaves the character's own word out."""
        own = self.kwok.get(char, ()) if hide else ()
        for p in own:
            self._add(p, self.came_out[char, p], -1)
        try:
            fits: dict = defaultdict(dict)
            for place, rs in self.places.get(char, {}).items():
                n = [self.count[k][place] for k in range(3)]
                for r, bookish in rs.items():
                    if bookish or any(r[k] not in n[k] for k in range(3)):
                        continue
                    opts = [[(p, x / c.total()) for p, x in c.items() if x >= least]
                            for c, least in zip((n[k][r[k]] for k in range(3)), (1, 1, 2))]
                    for i, a in opts[0]:
                        for f, b in opts[1]:
                            for t, c in opts[2]:
                                if a * b * c > fits[i, f, t].get(place, (0,))[0]:
                                    fits[i, f, t][place] = (a * b * c, r)
            full = {p: at for p, at in fits.items()
                    if len(at) >= MIN_PLACES and "泉州" in at and "漳州" in at
                    and any(x in at for x in TEOCHEW)
                    and (not mc_tones or any(p[2] in _MC_TONE[m] for m in mc_tones))}
            if not full:
                return None
            most = max(map(len, full.values()))
            like = {p: math.prod(s for s, _ in at.values()) ** (1 / most)
                    for p, at in full.items() if len(at) == most}
            best = max(like, key=like.get)
            if like[best] < SURE * sum(like.values()) or not self._old_agrees(char, best, own):
                return None
            return best, {place: r for place, (_, r) in full[best].items()}
        finally:
            for p in own:
                self._add(p, self.came_out[char, p], 1)

    def alike(self, parts, at, k: int, most: int = 3) -> list[str]:
        """Kwok's words with the same part k that came out the same way in every place"""
        hits = []
        for (c, p), theirs in self.came_out.items():
            both = theirs.keys() & at.keys()
            if p[k] == parts[k] and len(both) >= 4 and all(theirs[x][k] == at[x][k] for x in both):
                hits.append((-(p[k ^ 1] == parts[k ^ 1]) - (p[2] == parts[2]), -len(both), f"{c} {_join(p)}"))
        return [h[2] for h in sorted(hits)[:most]]


def _mc_tones(mc: dict, char: str) -> set[str]:
    return {p["tone"] for p in mc.get(char, ())}


def worked_out(mc: dict[str, list[dict]]) -> dict[str, dict]:
    """char -> {t form, k "fit", w [[place, reading]], f / i Kwok's words with the same
    ending / first consonant}, for characters without a published form.
    ``mc``: reconstruct._mc_positions."""
    m, published, out = _Model(), forms(), {}
    for char in sorted(m.places):
        if char in published or not (got := m.form(char, _mc_tones(mc, char))):
            continue
        parts, at = got
        tone = {v: k for k, v in _CLASS.items()}
        out[char] = {"t": _join(parts), "k": "fit",
                     "w": [[PLACE[p], unicodedata.normalize("NFC", at[p][0] + at[p][1]) + tone[at[p][2]]]
                           for p in PLACE if p in at],
                     "f": m.alike(parts, at, 1), "i": m.alike(parts, at, 0)}
    return {c: d for c, d in out.items() if d["f"] and d["i"]}


def score(mc: dict[str, list[dict]]) -> tuple[int, dict[str, tuple[str, str]]]:
    """(how many of Kwok's words get an answer when hidden, {char: (his, ours)} misses)"""
    m, n, wrong = _Model(), 0, {}
    for char, theirs in m.kwok.items():
        if not theirs or not (got := m.form(char, _mc_tones(mc, char), hide=True)):
            continue
        n += 1
        if got[0] not in theirs:
            wrong[char] = (" ".join(map(_join, theirs)), _join(got[0]))
    return n, wrong


if __name__ == "__main__":
    import sys

    import pandas as pd

    from . import paths
    from .reconstruct import _mc_positions

    sys.stdout.reconfigure(encoding="utf-8")
    positions = _mc_positions(pd.read_parquet(paths.ROOT / "data" / "out" / "readings_long.parquet",
                                              columns=["char", "column", "reading"]))
    asked, misses = score(positions)
    print(f"hidden words answered {asked}, right {asked - len(misses)} ({1 - len(misses) / asked:.1%})")
    print("  ".join(f"{c} {a} > {b}" for c, (a, b) in misses.items()))
    new = worked_out(positions)
    print(f"{len(new):,} more characters, e.g.",
          *(f"{c} {new[c]['t']}" for c in "東同通公分經都機加京全化書人中" if c in new))
    print(new.get("東"))
