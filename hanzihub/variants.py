"""One character, several forms: 関 is 關 as Japan writes it, 裡 and 裏 are the
Taiwan and Hong Kong forms of one character. The sources file most readings
under one form only, so each form is given the rows the others have.

(Simplified forms aren't handled here: the app reads those from s2t.json.)

Which forms belong together comes from hanzihub/data/kanji_variants.json
("same", written by build_kanji_variants)::

    jp     Japan's form → the traditional one it stands for (OpenCC)
    std    Taiwan's and Hong Kong's forms (OpenCC), Unihan's Z variants
    simp   other simplified forms → traditional (OpenCC, Unihan)
    loose  Unihan's semantic variants that two dictionaries or more give
    see    pages on Wiktionary that say "a form of X, see there" (盃 → 杯)

A form can also be an old character in its own right (芸 yún is not 藝 yì), so
the readings have to agree:

* jp, std: a shared Mandarin reading, and no conflict in Middle Chinese. A
  Japanese form with neither a shared reading nor any Middle Chinese of its
  own (伝 for 傳) is linked too: nothing else is known about it.
* see: as jp and std, but only the character that sends you on is filled in.
* simp, loose: the main Mandarin reading, Cantonese and Korean agree, and one
  side has no Middle Chinese reading at all. Only that side is filled in, and
  never from its own simplified form (颱 isn't 台). Where both sides have one,
  the pair disagrees 30% of the time: those are left.

A form only takes rows from one whose main reading it has too: 着 isn't read
zhù, so it doesn't take 著's.
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

TABLE = Path(__file__).resolve().parent / "data" / "kanji_variants.json"
PER_COLUMN = ("v", "i", "n", "w", "l")
WORDS = ("x", "xy", "xh", "xg", "xt")
JAPANESE = ("Japanese", "Japanese On", "Japanese Kun")
MC = "Middle Chinese (Baxter)"
# Listed as variants, but words of their own (or only part of the other's use)
NOT_SAME = {frozenset(p) for p in ("她他", "氯綠", "諮嗞", "瀕濱", "磁瓷", "菇菰", "蛋蜑", "搜蒐", "掂敁", "鎏鏐",
                                   "揸楂", "揸摣", "睾皋", "朐鴝", "朐鸜", "墈磡", "啃齦", "睪睾", "參蔘", "只衹")}
# Japan's (and often Hong Kong's) form, though an older 証 "admonish" existed.
# Its Korean and Middle Chinese are that word's: the other form's go in instead
SURE = {("証", "證")}
# Lesser forms → the main one, where an old dictionary's reading of the lesser
# form (or its missing from the tables) hides that they are one character
SAME = {"銹": "鏽", "綳": "繃", "閑": "閒", "譭": "毀", "榦": "幹", "翫": "玩", "鈡": "鐘", "垻": "壩",
        "孃": "娘", "凈": "淨", "綉": "繡"}
# On'yomi of an older character that looks like the Japanese form: 虫 キ is
# 虺's word, not 蟲. They stay with the Japanese form and don't move over.
OTHER_WORD = {"万": "モク ボク", "虫": "ケ キ", "亘": "ガン セン カン", "灯": "チョウ テイ", "県": "キョウ",
              "囲": "トウ", "殻": "バイ", "証": "セイ"}


def table() -> dict:
    return json.loads(TABLE.read_text("utf-8")).get("same", {}) if TABLE.exists() else {}


def _by_col(entry: dict, field: str, k: int):
    d = entry.get(field) or {}
    return d.get(k, d.get(str(k)))


class Readings:
    """Attested readings (no predicted ones) of a set of entries."""

    def __init__(self, entries: dict, colidx: dict):
        self.e, self.k = entries, colidx

    def list(self, c: str, col: str) -> list[str]:
        k = self.k.get(col)
        return [r["t"].lower() for r in _by_col(self.e.get(c, {}), "v", k) or [] if not r.get("m")]

    def clash(self, a: str, b: str, col: str) -> bool:
        x, y = set(self.list(a, col)), set(self.list(b, col))
        return bool(x and y and not x & y)

    def share_mandarin(self, a: str, b: str) -> bool:
        x, y = self.list(a, "Mandarin"), self.list(b, "Mandarin")
        return bool(x and y) and (x[0] in y or y[0] in x)

    def same_mandarin(self, a: str, b: str) -> bool:
        x, y = self.list(a, "Mandarin"), self.list(b, "Mandarin")
        return bool(x and y) and x[0] in y and y[0] in x

    def size(self, c: str) -> int:
        return sum(any(not r.get("m") for r in rs) for rs in (self.e.get(c, {}).get("v") or {}).values())


def links(entries: dict, colidx: dict, s2t: dict, tab: dict | None = None) -> dict[str, list[tuple[str, str]]]:
    """``{form: [(other form, kind), …]}``, best source first. Kinds: "t" the
    other is the traditional form of this Japanese one, "j" the other is its
    Japanese form, "v" another standard's form, "o" a form this one is a
    lesser variant of."""
    tab = table() if tab is None else tab
    R, out = Readings(entries, colidx), collections.defaultdict(list)
    std = {frozenset(p) for p in tab.get("std", ())}
    for j, t in tab.get("jp", {}).items():
        if j not in entries or t not in entries or R.clash(j, t, MC) and (j, t) not in SURE:
            continue
        # 沪 is 滬's simplified form, not only 濾's Japanese one
        if not R.share_mandarin(j, t) and (R.list(j, MC) or s2t.get(j, t) != t):
            continue
        # 峰 is Japan's form of 峯 and the usual one everywhere else too
        out[t].append((j, "v" if frozenset((j, t)) in std and R.same_mandarin(j, t) else "j"))
        if s2t.get(j) != t:
            out[j].append((t, "t"))
    done = {frozenset((a, b)) for a, bs in out.items() for b, _ in bs}
    for a, b in tab.get("std", ()):
        if (a not in entries or b not in entries or s2t.get(a) == b or s2t.get(b) == a
                or frozenset((a, b)) in done | NOT_SAME or not R.share_mandarin(a, b) or R.clash(a, b, MC)):
            continue
        done.add(frozenset((a, b)))
        for x, y in ((a, b), (b, a)):
            if R.list(y, "Mandarin")[0] in R.list(x, "Mandarin"):
                out[x].append((y, "v"))
    for a, b in SAME.items():
        if a in entries and b in entries and a not in s2t and frozenset((a, b)) not in done:
            done.add(frozenset((a, b)))
            out[a].append((b, "o"))
    for a, b in tab.get("see", ()):
        if (a not in entries or b not in entries or a in s2t or frozenset((a, b)) in done | NOT_SAME
                or not R.share_mandarin(a, b) or R.clash(a, b, MC)
                or R.list(b, "Mandarin")[0] not in R.list(a, "Mandarin")):
            continue
        done.add(frozenset((a, b)))
        out[a].append((b, "o"))
    for kind in ("simp", "loose"):
        for a, b in tab.get(kind, ()):
            if a not in entries or b not in entries or frozenset((a, b)) in done | NOT_SAME or not R.same_mandarin(a, b):
                continue
            if bool(R.list(a, MC)) == bool(R.list(b, MC)) or R.clash(a, b, "Cantonese") or R.clash(a, b, "Korean (Hangul)"):
                continue
            less, more = (b, a) if R.list(a, MC) else (a, b)
            if less not in s2t and not (kind == "simp" and less == b):
                out[less].append((more, "o"))
    order = {"t": 0, "v": 1, "o": 2, "j": 3}
    return {c: sorted(xs, key=lambda x: (order[x[1]], -R.size(x[0]), x[0])) for c, xs in out.items()}


def _attested(entry: dict, k, fields=("v", "i")) -> bool:
    return any(not r.get("m") for f in fields for r in _by_col(entry, f, k) or [])


def _union(first: list, second: list) -> list:
    have = {r["t"] for r in first}
    return first + [r for r in second if r["t"] not in have]


def _merge_types(mine: dict | None, theirs: dict | None, form: str) -> dict | None:
    """Go-on / kan-on labels of both forms (關 has カン, 関 also ケン)."""
    not_ours = OTHER_WORD.get(form, "").split()
    o = {k: t for k, t in ((theirs or {}).get("o") or {}).items() if k not in not_ours}
    if not o:
        return mine
    mine = mine or {}
    out = {**mine, "o": {**o, **(mine.get("o") or {})}}
    if h := {k: x for k, x in {**(theirs.get("h") or {}), **(mine.get("h") or {})}.items() if k in out["o"]}:
        out["h"] = h
    if theirs.get("k"):
        out["k"] = sorted({*theirs["k"], *(mine.get("k") or [])})
    if not mine.get("j"):
        out["f"] = form
    return out


def fill(entries: dict, colidx: dict, s2t: dict, tab: dict | None = None) -> tuple[dict, dict]:
    """Uses up the "hs" flag (Hokkien known only from the dialect survey). New entries for the linked forms, and ``{form: {column id: other form}}``
    for the columns that came from another one. Each new entry has "sf", its
    other forms as ``[form, kind, 1 if it gave anything]``."""
    L = links(entries, colidx, s2t, tab)
    ids = {k: c for c, k in colidx.items()}
    ja = {colidx[c] for c in JAPANESE if c in colidx}
    spoken = {colidx[c] for c in ("Mandarin", "Cantonese") if c in colidx}
    new, taken = {}, {}
    for c, others in L.items():
        e = dict(entries[c])
        for f in PER_COLUMN:
            e[f] = {int(k): x for k, x in (e.get(f) or {}).items()}
        got, sf = {}, []
        for o, kind in others:
            src, gave = entries[o], False
            for k in sorted({int(x) for f in ("v", "i") for x in src.get(f) or {}}):
                if not _attested(src, k) or (kind == "j" and k not in ja) or (
                        kind == "o" and ids[k].startswith("dial:")):
                    continue
                older = (c, o) in SURE and k not in spoken | ja
                if older or not _attested(e, k) or _attested(src, k, "v") and not _attested(e, k, "v"):
                    # 衆's Hokkien is only in IPA, 眾's is spelled too: keep both
                    sounds = [r for r in _by_col(e, "i", k) or [] if not r.get("m") and not older]
                    for f in PER_COLUMN:
                        e[f].pop(k, None)
                        if (x := _by_col(src, f, k)) is not None:
                            e[f][k] = x
                    if sounds:
                        e["i"][k] = _union(e["i"].get(k) or [], sounds)
                    got[ids[k]], gave = o, True
                elif kind == "t" and k in spoken:
                    # Japan's form as read in Chinese: 傳 chuán before 伝's own yún
                    a, b = _by_col(src, "v", k) or [], e["v"].get(k) or []
                    if (both := _union(a, b)) != b:
                        e["v"][k], gave = both, True
                elif e.get("hs") and ids[k] == "Hokkien" and kind != "j" and not src.get("hs"):
                    # 煅 has only the survey's toān; 鍛 has the dictionary's toàn
                    a, b = _by_col(src, "v", k) or [], e["v"].get(k) or []
                    if (both := _union(a, b)) != b:
                        e["v"][k], gave = both, True
                elif SAME.get(c) == o and k in spoken:
                    # 綉 is read xiù like 繡; its rare tòu comes after
                    a, b = _by_col(src, "v", k) or [], e["v"].get(k) or []
                    if a and b and b[0]["t"] != a[0]["t"] and a[0]["t"] in {r["t"] for r in b}:
                        e["v"][k] = sorted(b, key=lambda r: r["t"] != a[0]["t"])
            if kind in "jv":
                jt = _merge_types(e.get("jt"), src.get("jt"), o)
                if jt != e.get("jt"):
                    e["jt"], gave = jt, True
            if not e.get("d") and src.get("d"):
                e["d"], gave = src["d"], True
            sf.append([o, kind, int(gave)])
        for f in PER_COLUMN:
            if not e[f]:
                e.pop(f)
        e["sf"] = sf
        new[c], taken[c] = e, got
    for e in (*entries.values(), *new.values()):
        e.pop("hs", None)
    return new, taken


def fill_words(entries: dict) -> None:
    """Word readings under every form. A lesser form gets "cf", the form its
    words are spelled with (関 → 關), and that form's words, so 関係 is found
    as 關係. Changes ``entries``."""
    cf = {}
    for c, e in entries.items():
        for o, kind, _ in e.get("sf") or []:
            if kind == "o" or (kind in "tv" and _leads(o, c, entries)):
                cf[c] = o
                break
    for c, o in list(cf.items()):                  # 裏 → 裡 → …: straight to the last
        seen = {c}
        while o in cf and o not in seen:
            seen.add(o)
            o = cf[o]
        cf[c] = o
    cf = {c: o for c, o in cf.items() if o != c}
    for m in WORDS:
        for e in [e for e in entries.values() if e.get(m)]:
            for w, r in list(e[m].items()):
                std = "".join(cf.get(x, x) for x in w)
                if std != w and std[0] in entries:
                    entries[std[0]].setdefault(m, {}).setdefault(std, r)
    for c, o in cf.items():
        entries[c]["cf"] = o
        for m in WORDS:
            if entries[o].get(m):
                entries[c][m] = dict(sorted({**entries[o][m], **(entries[c].get(m) or {})}.items()))


def _leads(a: str, b: str, entries: dict) -> bool:
    """Is ``a`` the form more words are spelled with?"""
    n = lambda c: (sum(len(entries[c].get(m) or {}) for m in WORDS), c)
    return n(a) > n(b)
