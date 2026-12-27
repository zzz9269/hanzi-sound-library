"""The web font for rare characters: chữ Nôm and other hanzi from Unicode's
later blocks, which phones mostly have no font for.

Cut from Nom Na Tong (Vietnamese Nôm Preservation Foundation, MIT licence,
https://github.com/nomfoundation/font), keeping only what the dictionary and the
Translate page write, in four files with the commonest characters first. A
browser downloads a file only when the page has one of its characters.

    python -m hanzihub.nom_font path/to/NomNaTong-Regular.otf

writes web/fonts/nom-*.woff2 and web/css/nom.css, both committed: needed again
only when the dictionary gains Nôm characters (tests/test_translate.py says so).
Needs fonttools and brotli.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import mixed_script as MS
from . import paths

WEB = paths.ROOT / "web"
# Ordinary characters of the Translate page that the app's main web font, Noto
# Serif TC, has none of (checked against its unicode-range list, 2026-12-27).
# Phones do show them, but in a plainer style than the words around them.
NOT_IN_NOTO = (
    "咹恄聀惵芇庯鈘鐄佊脿跢溇蝼襊醝捛姅焒粓躗痗橷噅葻襘哰嚊纀哴偨揕菍浽眜槢洅螠啀螉鴶橯哠陿蓸洡嚛瞙堛"
    "唹蹥鞕梌炪椌抪捠冘抇墫劸簜捇埣縿唫恾掑榾炶噡椳挗戁蛫踸忊虶墆霮挏侅矑硭櫗緤曥捹搒狓梞吘抸姂柨耚拫"
    "跮刾崪蔠鐁鐯鮉埬迡肔帋嚉捦趃踤猉麘梮黰鞢汿蝔猚栣撊挰嫷扜酟梄檊蘝觡粃叿嶤渨籺觫搳哬芌菛榩綡啒濓垉"
    "攊畱僤笿鎫恗鸏懱笀偭槾縸溂蝳嘫釞銋擟唋焾檂腬懧唈懥炥熑揁侱噒苚摪趠苲橑嗊搮椘蓡鮹鶮箻杄熣鋿噞絩鞁"
    "鑥溕楱鯜棤虸勨捤蠬塳淎橅挬賖鬠撦跴袑僄嗃刟濧墥桗鮦賥菶禫庉隖"
)
SIZES = (500, 1000, 1400)                # characters in each file; the rest in the last


def rare(c: str) -> bool:
    return 0x3400 <= ord(c) < 0x4DC0 or 0x20000 <= ord(c) < 0x40000 or c in NOT_IN_NOTO


def wanted() -> list[str]:
    """Rare characters the app writes, commonest first."""
    table = MS.vi_table()["w"]
    forms = lambda v: [r[0] for r in (v if isinstance(v[0], list) else [v])]
    n: Counter[str] = Counter()
    # in the Vietnamese example sentences, then in the words of the Translate
    # page, then anywhere in the dictionary
    said: Counter[str] = Counter()
    for lang in ("vi", "zh"):
        with gzip.open(MS.DICT / f"{lang}.jsonl.gz", "rt", encoding="utf-8") as f:
            for line in f:
                n.update({c: 1 for c in set(line) if rare(c)})
                if lang == "vi":
                    for x in json.loads(line).get("x", []):
                        said.update(MS.vi_key(x["t"]).split())
    for k, v in table.items():
        for form in forms(v):
            for c in form:
                if rare(c):
                    n[c] += 1000 + (1000 * said[k] if " " not in k else 0)
    return [c for c, _ in sorted(n.items(), key=lambda x: (-x[1], x[0]))]


def _ranges(cps: list[int]) -> str:
    out, cps = [], sorted(cps)
    while cps:
        k = 1
        while k < len(cps) and cps[k] == cps[0] + k:
            k += 1
        out.append(f"U+{cps[0]:X}" + (f"-{cps[k - 1]:X}" if k > 1 else ""))
        cps = cps[k:]
    return ",".join(out)


def _cut(job) -> bytes:
    import io
    from fontTools import subset
    src, cps = job
    opt = subset.Options(flavor="woff2", hinting=False, layout_features=[], notdef_outline=True, name_IDs=[0, 1, 2, 5, 13])
    font = subset.load_font(src, opt)
    s = subset.Subsetter(opt)
    s.populate(unicodes=cps)
    s.subset(font)
    buf = io.BytesIO()
    subset.save_font(font, buf, opt)
    return buf.getvalue()


def build(src: Path) -> None:
    from fontTools.ttLib import TTFont
    has = TTFont(src, lazy=True).getBestCmap()
    chars = [ord(c) for c in wanted()]
    lost = [c for c in chars if c not in has]
    chars = [c for c in chars if c in has]
    parts, i = [], 0
    for size in (*SIZES, len(chars)):
        if chars[i:i + size]:
            parts.append(chars[i:i + size])
        i += size
    (WEB / "fonts").mkdir(exist_ok=True)
    with ProcessPoolExecutor(len(parts)) as ex:
        fonts = list(ex.map(_cut, [(str(src), p) for p in parts]))
    for old in (WEB / "fonts").glob("nom-*.woff2"):
        old.unlink()
    css = ["/* Written by hanzihub/nom_font.py. Nom Na Tong, (c) 2011-2026 Vietnamese Nôm\n"
           "   Preservation Foundation, MIT licence: fonts/NomNaTong-LICENSE.txt */"]
    for n, (cps, data) in enumerate(zip(parts, fonts), 1):
        name = f"nom-{n}-{hashlib.sha1(data).hexdigest()[:8]}.woff2"     # a new font is a new address
        (WEB / "fonts" / name).write_bytes(data)
        css.append(f'@font-face {{ font-family: "Nom Na Tong"; src: url("../fonts/{name}") format("woff2"); '
                   f"font-weight: 400 900; font-display: swap;\n  unicode-range: {_ranges(cps)}; }}")
        print(f"{name}: {len(cps)} characters, {len(data) / 1024:.0f} KB")
    (WEB / "css" / "nom.css").write_text("\n".join(css) + "\n", "utf-8", newline="\n")
    print(f"not in the font: {len(lost)} of {len(lost) + len(chars)}")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
