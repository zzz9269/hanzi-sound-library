"""Write hanzihub/data/kanji_variants.json: which Japanese kanji a Chinese
character can be written as (学 for 學, 発/髪 for 发, 気 for 气 …), and the
other way round. The Dictionary searches Japanese with these spellings, so a
query typed in Chinese characters still finds Japanese words.

    python -X utf8 -m hanzihub.build_kanji_variants

Source: OpenCC's STCharacters (simplified → traditional) and JPVariants
(traditional → Japanese shinjitai), Apache-2.0. Kept only where the Japanese
form is used in the Japanese dictionary itself. Run locally (CI's OpenCC
package lacks JPVariants); the result is committed.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import opencc

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "data" / "kanji_variants.json"


def _table(name):
    d = {}
    for line in open(Path(opencc.__file__).parent / "dictionary" / name, encoding="utf-8"):
        a, _, b = line.rstrip("\n").partition("\t")
        if a and b:
            d[a] = b.split()
    return d


def build() -> dict:
    st, jp = _table("STCharacters.txt"), _table("JPVariants.txt")
    used = set()
    with gzip.open(ROOT / "data" / "dict" / "ja.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            used.update(ch for ch in json.loads(line)["h"] if ch >= "㐀")
    kj = {}
    for c in sorted(set(st) | set(jp)):
        out = []
        for t in [c] + st.get(c, []):
            for j in jp.get(t, [t]):
                if j != c and j in used and j not in out:
                    out.append(j)
        if out:
            kj[c] = "".join(out)
    # kanji → traditional, for a Japanese spelling typed into Chinese search
    hz = {}
    for t, js in jp.items():
        for j in js:
            if j != t:
                hz[j] = hz.get(j, "") + t
    return {"kj": kj, "hz": hz}


def main():
    d = build()
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True), "utf-8")
    print(f"[kanji] {len(d['kj']):,} hanzi → kanji, {len(d['hz']):,} kanji → hanzi → {OUT}")


if __name__ == "__main__":
    main()
