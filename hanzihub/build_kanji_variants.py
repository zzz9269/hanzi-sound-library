"""Write hanzihub/data/kanji_variants.json: the other spellings a Chinese
character has in each dictionary language, so a query finds a word however
its characters are typed:

    kj  as Japanese kanji         學 → 学, 发 → 発 髪, 气 → 気
    hz  as Chinese characters     駅 → 驛, 査 → 查
    kh  as Korean hanja           查 → 査, 教 → 敎, 产 → 産, 內 → 内
    vh  as Vietnamese Hán / Nôm   學 for 学, 雞 鷄 for 鸡

    python -X utf8 -m hanzihub.build_kanji_variants

Sources: OpenCC's STCharacters (simplified → traditional), JPVariants
(traditional → Japanese shinjitai) and TW / HK variants, Apache-2.0; Unihan's
simplified, traditional, semantic and Z variants. A spelling is kept only
where that language's dictionary itself uses it. Run locally (CI's OpenCC
package lacks JPVariants); the result is committed.
"""
from __future__ import annotations

import collections
import gzip
import json
import re
import unicodedata
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "data" / "kanji_variants.json"
UNIHAN = ROOT / "data" / "raw" / "unihan" / "Unihan.zip"
_HAN = re.compile("[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
MAX_FORMS = 4


def _table(name):
    import opencc
    d = {}
    for line in open(Path(opencc.__file__).parent / "dictionary" / name, encoding="utf-8"):
        a, _, b = line.rstrip("\n").partition("\t")
        if a and b:
            d[a] = b.split()
    return d


def used_chars(lang: str) -> collections.Counter:
    """How many words of a dictionary each character is written in."""
    n = collections.Counter()
    with gzip.open(ROOT / "data" / "dict" / f"{lang}.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            forms = {e["h"], *(a[0] for a in e.get("a") or []),
                     *(a[0] for b in e.get("d") or [] for a in b.get("a") or [])}
            for form in forms:
                n.update(c for c in unicodedata.normalize("NFC", form) if _HAN.match(c))
    return n


def unihan_variants() -> dict[str, dict[str, list[str]]]:
    """{field: {char: [variant, …]}} for the simplified, traditional, semantic
    and Z variant fields."""
    want = {"kSimplifiedVariant", "kTraditionalVariant", "kSemanticVariant", "kZVariant"}
    out = {k: {} for k in want}
    text = zipfile.ZipFile(UNIHAN).read("Unihan_Variants.txt").decode("utf-8")
    for line in text.splitlines():
        p = line.split("\t")
        if len(p) == 3 and p[1] in want:
            vs = [chr(int(x.split("<")[0][2:], 16)) for x in p[2].split()]
            out[p[1]][chr(int(p[0][2:], 16))] = vs
    return out


class Neighbours:
    """The spellings one step from a character: the same character in another
    standard (simplified, traditional, Japanese, Taiwan, Hong Kong) and
    Unihan's semantic / Z variants (查 査), both ways."""

    def __init__(self):
        self.std, self.sem = collections.defaultdict(list), collections.defaultdict(list)
        u = unihan_variants()
        for name in ("STCharacters.txt", "JPVariants.txt", "TWVariants.txt", "HKVariants.txt"):
            for a, bs in _table(name).items():
                for b in bs:
                    self._link(self.std, a, b)
        for f in ("kSimplifiedVariant", "kTraditionalVariant"):
            for a, bs in u[f].items():
                for b in bs:
                    self._link(self.std, a, b)
        for f in ("kSemanticVariant", "kZVariant"):
            for a, bs in u[f].items():
                for b in bs:
                    self._link(self.sem, a, b)

    @staticmethod
    def _link(d, a, b):
        if a != b and _HAN.match(a) and _HAN.match(b):
            if b not in d[a]:
                d[a].append(b)
            if a not in d[b]:
                d[b].append(a)

    def of(self, c: str) -> dict[str, int]:
        """{spelling: steps away}: one step, or two through a standard form
        (产 → 產 → 産, 审 → 審)."""
        out = {}
        for x in [*self.std.get(c, []), *self.sem.get(c, [])]:
            out.setdefault(x, 1)
        for m in self.std.get(c, []):
            for x in [*self.std.get(m, []), *self.sem.get(m, [])]:
                if x != c:
                    out.setdefault(x, 2)
        for m in self.sem.get(c, []):
            for x in self.std.get(m, []):
                if x != c:
                    out.setdefault(x, 2)
        return out


def language_table(near: Neighbours, used: collections.Counter, skip: dict | None = None) -> dict[str, str]:
    """{character: its spellings used in this language's dictionary}, nearest
    first, then commonest."""
    out = {}
    for c in sorted(set(near.std) | set(near.sem)):
        opts = [(d, -used[x], x) for x, d in near.of(c).items() if used.get(x)]
        forms = [x for _, _, x in sorted(opts)]
        if skip:
            forms = [*skip.get(c, ""), *(x for x in forms if x not in skip.get(c, ""))]
        if forms:
            out[c] = "".join(forms[:MAX_FORMS])
    return out


def semantic_variants(sources: int) -> dict[str, list[str]]:
    """Unihan's semantic variants that at least ``sources`` dictionaries give."""
    found = collections.defaultdict(set)
    for line in zipfile.ZipFile(UNIHAN).read("Unihan_Variants.txt").decode("utf-8").splitlines():
        p = line.split("\t")
        if len(p) == 3 and p[1] == "kSemanticVariant":
            a = chr(int(p[0][2:], 16))
            for x in p[2].split():
                b, _, by = x.partition("<")
                found[tuple(sorted((a, chr(int(b[2:], 16)))))] |= {s.split(":")[0] for s in by.split(",") if s}
    out = collections.defaultdict(list)
    for (a, b), by in sorted(found.items()):
        if len(by) >= sources:
            out[a].append(b)
    return out


def same_character() -> dict:
    """The forms hanzihub/variants.py may treat as one character: Japan's
    form → its one traditional form (弁 stands for three, so it is left out),
    the Taiwan / Hong Kong / Z variants, and the looser rest."""
    jp, back = _table("JPVariants.txt"), collections.defaultdict(list)
    for t, js in jp.items():
        for j in js:
            if j != t:
                back[j].append(t)
    one = {j: ts[0] for j, ts in back.items() if len(ts) == 1}
    u = unihan_variants()
    pairs = lambda *tables: {tuple(sorted((a, b))) for d in tables for a, bs in d.items() for b in bs
                             if a != b and _HAN.match(a) and _HAN.match(b)}
    std = pairs(_table("TWVariants.txt"), _table("HKVariants.txt"), u["kZVariant"])
    # simplified → traditional, one way: 面 is written for 麵, but isn't it
    simp = {(s, t) for s, ts in _table("STCharacters.txt").items() for t in ts}
    simp |= {(s, t) for s, ts in u["kTraditionalVariant"].items() for t in ts}
    simp |= {(s, t) for t, ss in u["kSimplifiedVariant"].items() for s in ss}
    simp = {(s, t) for s, t in simp if s != t and _HAN.match(s) and _HAN.match(t)}
    either = {tuple(sorted(p)) for p in simp} | std
    loose = {p for p in pairs(semantic_variants(2)) if p not in either}
    return {"jp": one, "std": sorted(std), "simp": sorted(p for p in simp if tuple(sorted(p)) not in std),
            "loose": sorted(loose)}


def build() -> dict:
    st, jp = _table("STCharacters.txt"), _table("JPVariants.txt")
    ja = used_chars("ja")
    kj = {}
    for c in sorted(set(st) | set(jp)):
        out = []
        for t in [c] + st.get(c, []):
            for j in jp.get(t, [t]):
                if j != c and ja.get(j) and j not in out:
                    out.append(j)
        if out:
            kj[c] = "".join(out)
    # kanji → traditional, for a Japanese spelling typed into Chinese search
    hz = {}
    for t, js in jp.items():
        for j in js:
            if j != t:
                hz[j] = hz.get(j, "") + t
    near = Neighbours()
    # "trad" is only the Japanese → traditional part (vi_han.py) and "same" is
    # for variants.py; they stay here, the four search tables go to the app
    return {"trad": hz, "same": same_character(),
            "kj": language_table(near, ja, kj), "hz": language_table(near, used_chars("zh"), hz),
            "kh": language_table(near, used_chars("ko")), "vh": language_table(near, used_chars("vi"))}


def main():
    d = build()
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True), "utf-8")
    print("[kanji] " + ", ".join(f"{k} {len(v):,}" for k, v in d.items()) + f" → {OUT}")


if __name__ == "__main__":
    main()
