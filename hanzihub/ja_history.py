"""Write data/raw/kaikki/ja_historical.json: how each kanji's on'yomi was
written before the 1946 spelling reform, {"平": {"びょう": "びやう"}}. The old
spelling keeps sounds modern Japanese has merged: ō was once au, ou, ofu or
wau (陽 やう yau, 用 よう you, 葉 えふ yefu: all yō today).

    python -X utf8 -m hanzihub.ja_history        (reads ~/hanzi-dict-src)

Source: English Wiktionary (kaikki.org), which gives a word's historical
hiragana and its reading kanji by kanji: 病院 = 病 びょう + 院 いん, historical
びやうゐん. The historical form is cut into one piece per kanji so that each
piece reads as that kanji's modern reading by the regular rules (`modern`).
A word with more than one possible cut is not used. Only readings whose
spelling changed are kept, and only the form most words agree on.
Run locally; the result is committed.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path.home() / "hanzi-dict-src" / "kaikki.org-dictionary-Japanese.jsonl"
OUT = ROOT / "data" / "raw" / "kaikki" / "ja_historical.json"
_HAN = re.compile("[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
_COL = {c: v for v, cs in {"a": "あかがさざただなはばぱまやらわ", "i": "いきぎしじちぢにひびぴみりゐ",
                           "e": "えけげせぜてでねへべぺめれゑ", "o": "おこごそぞとどのほぼぽもよろを"}.items() for c in cs}
_TO_O = dict(zip("あかがさざただなはばぱまやらわ", "おこごそぞとどのほぼぽもよろお"))
_TO_I = dict(zip("えけげせぜてでねへべぺめれゑ", "いきぎしじちぢにひびぴみりい"))
_BIG = str.maketrans("ゃゅょっ", "やゆよつ")
_YOTSU = str.maketrans("ぢづゐゑを", "じずいえお")


def modern(old: str) -> str:
    """One on'yomi in historical spelling → its modern spelling: びやう → びょう,
    くわう → こう, えふ → よう, ぢやう → じょう, ゐん → いん, しふ → しゅう."""
    s = re.sub("(?<=.)ふ$", "う", old)
    s = re.sub("くわ", "か", s)
    s = re.sub("ぐわ", "が", s)
    m = re.fullmatch("(.*?)([やゆよ])(う|く|つ|ん|)", s)
    if m and m.group(1) and _COL.get(m.group(1)[-1]) == "i":       # びやう, しゆく
        y = "よ" if m.group(2) == "や" and m.group(3) == "う" else m.group(2)
        s = m.group(1) + {"や": "ゃ", "ゆ": "ゅ", "よ": "ょ"}[y] + m.group(3)
    elif s.endswith("う") and len(s) >= 2:
        head, c = s[:-2], s[-2]
        if c in _TO_O:                                             # あう → おう
            s = head + _TO_O[c] + "う"
        elif c in _TO_I:                                           # けう → きょう
            s = head + (_TO_I[c] + "ょう" if c not in "えゑ" else "よう")
        elif _COL.get(c) == "i":                                   # しう → しゅう
            s = head + (c + "ゅう" if c not in "いゐ" else "ゆう")
    return s.translate(_YOTSU)


def cuts(old: str, reads: list[str]):
    """Every way to cut ``old`` into pieces that read as ``reads``."""
    if not reads:
        return [[]] if not old else []
    out = []
    for n in range(1, len(old) - len(reads) + 2):
        if modern(old[:n]) == reads[0] or old[:n] == reads[0]:
            out += [[old[:n], *rest] for rest in cuts(old[n:], reads[1:])]
    return out


def build(src: Path = SRC, onyomi: dict | None = None) -> dict:
    votes: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    with open(src, encoding="utf-8") as f:
        for line in f:
            if '"historical"' not in line:
                continue
            e = json.loads(line)
            forms = e.get("forms") or []
            olds = [x["form"].strip("-") for x in forms
                    if "historical" in (x.get("tags") or []) and "hiragana" in (x.get("tags") or [])]
            ruby = next((x["ruby"] for x in forms if x.get("ruby")
                         and "canonical" in (x.get("tags") or []) and x["form"].strip("-") == e["word"].strip("-")), None)
            if not olds or not ruby or not all(len(k) == 1 and _HAN.match(k) for k, _ in ruby):
                continue
            if "".join(k for k, _ in ruby) != e["word"].strip("-"):      # okurigana: a native word
                continue
            reads = [r for _, r in ruby]
            for old in dict.fromkeys(olds):
                ways = cuts(old, reads)
                if len(ways) != 1:
                    continue
                for (k, r), piece in zip(ruby, ways[0]):
                    votes[k][r][piece] += 1
    out = {}
    for k, rs in votes.items():
        on = {r.replace("・", "") for t, v in (onyomi or {}).get(k, {}).items()
              if t not in ("kun", "joyo") for r in v}
        keep = {}
        for r, c in rs.items():
            top = c.most_common(2)
            tie = len(top) > 1 and top[0][1] == top[1][1]
            # しゆ for しゅ is only the old way to write a small kana
            if r in on and top[0][0].translate(_BIG) != r.translate(_BIG) and not tie:
                keep[r] = top[0][0]
        if keep:
            out[k] = dict(sorted(keep.items()))
    return dict(sorted(out.items()))


def main():
    kanji = json.loads((ROOT / "data" / "raw" / "kaikki" / "ja_kanji.json").read_text("utf-8"))
    d = build(onyomi=kanji)
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"[ja] historical spelling of {sum(map(len, d.values())):,} on'yomi, {len(d):,} kanji → {OUT}")


if __name__ == "__main__":
    main()
