"""Wiktionary word readings for the Read page: data/raw/kaikki/zh_words.json.

From the kaikki.org Chinese dump, for every word of 2–8 characters: its
Cantonese forms ``y`` (Jyutping) and its Hokkien forms ``h`` (POJ), each POJ
form tagged with where Wiktionary says it is said, best first:

    "gt"  General Taiwanese: the form Taiwan uses (大學 tāi-ha̍k)
    "tw"  named Taiwanese places only (Lukang, Tamsui…)
    "tv"  "Taiwan (variant)": heard in Taiwan too, not the main form (tōa-o̍h)
    "x"   places outside Taiwan only (Quanzhou, Penang…)
    ""    no place given

build_web reads one form per word from it (``word_readings_yue_nan``).

    python -m hanzihub.zh_words [--src DIR]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from .dictionary import DEFAULT_SRC, KAIKKI, kaikki_lines

OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "kaikki" / "zh_words.json"
_HAN = re.compile(r"[㐀-鿿豈-﫿\U00020000-\U0003ffff]")
# Taiwanese places zh-pron names (Kinmen and Matsu are left out: Kinmen speech
# is Quanzhou-type and Wiktionary lists it beside the mainland points)
TW_PLACES = {"Taipei", "Kaohsiung", "Tainan", "Taichung", "Hsinchu", "Lukang", "Sanxia", "Yilan",
             "Penghu", "Magong", "Tamsui", "Chiayi", "Anping", "Dalinpu", "Dongshi", "Xiyu",
             "Yongjing", "Taiwan", "Taiwanese", "Changhua", "Pingtung", "Hualien", "Taitung",
             "Taoyuan", "Keelung", "Miaoli", "Nantou", "Yunlin", "Pingxi"}
RANK = {"gt": 0, "tw": 1, "tv": 2, "x": 3, "": 4}
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def poj_tag(tags: set, raw: set) -> str:
    """Where one Hokkien POJ line of a kaikki entry is said (see above)."""
    places = tags | raw
    if "General Taiwanese" in raw:
        return "gt"
    if "Taiwan" in tags and "variant" in tags:
        return "tv"
    if places & TW_PLACES:
        return "tw"
    if places - {"Min-Nan", "Hokkien", "POJ", "variant"}:
        return "x"
    return ""


def word_forms(d: dict) -> dict:
    """``{"y": [jyutping…], "h": [[poj, tag]…]}`` for one kaikki entry."""
    y, h = [], {}
    for s in d.get("sounds") or []:
        p = s.get("zh_pron")
        if not p:
            continue
        tags, raw = set(s.get("tags") or []), set(s.get("raw_tags") or [])
        if {"Cantonese", "Guangzhou", "Jyutping"} <= tags:
            for x in re.split(r"\s*,\s*|\s*/\s*", p.translate(_SUP)):
                if x and x not in y:
                    y.append(x)
        elif {"Hokkien", "POJ"} <= tags:
            t = poj_tag(tags, raw)
            if p not in h or RANK[t] < RANK[h[p]]:
                h[p] = t
    out = {}
    if h:
        out["h"] = [[p, t] for p, t in h.items()]
    if y:
        out["y"] = y
    return out


def build(src: Path = DEFAULT_SRC, out: Path = OUT) -> dict:
    words: dict[str, dict] = {}
    for d in kaikki_lines(src / KAIKKI["zh"]):
        w = d.get("word") or ""
        if not 2 <= len(w) <= 8 or not all(_HAN.fullmatch(c) for c in w):
            continue
        f = word_forms(d)
        if not f:
            continue
        have = words.setdefault(w, {})
        for p, t in f.get("h", []):        # a word can have several entries
            old = dict(have.get("h", []))
            if p not in old or RANK[t] < RANK[old[p]]:
                old[p] = t
                have["h"] = [[q, old[q]] for q in old]
        for x in f.get("y", []):
            if x not in have.setdefault("y", []):
                have["y"].append(x)
        if not have.get("y"):
            have.pop("y", None)
    out.write_text(json.dumps(words, ensure_ascii=False, separators=(",", ":"), sort_keys=True), "utf-8")
    return words


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    src = Path(argv[argv.index("--src") + 1]) if "--src" in argv else DEFAULT_SRC
    words = build(src)
    n_h = sum(1 for v in words.values() if v.get("h"))
    n_gt = sum(1 for v in words.values() if any(t == "gt" for _, t in v.get("h", [])))
    print(f"[zh_words] {len(words):,} words; Hokkien {n_h:,} ({n_gt:,} with a General Taiwanese form); "
          f"Cantonese {sum(1 for v in words.values() if v.get('y')):,}")


if __name__ == "__main__":
    main()
