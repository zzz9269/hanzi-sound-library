"""Proto-Southern-Min: the ancestor of Hokkien, Teochew and their close relatives.

Kwok (2018: 180-203), as listed on Wiktionary's "Appendix:Proto-Southern Min
reconstructions". Published forms only: nothing is worked out or filled in here.

The list goes by meaning, so a form can belong to another word than its character
("affair" 事 has *tai6, which is 代). Each form was checked against the character's
Hokkien and Teochew readings and its Middle Chinese; SKIP holds the ones that failed.
"""
from __future__ import annotations

import re
import unicodedata

from .reconstruct import _tsv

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
