"""Write data/raw/jmdict/ja_words.json: how Japanese reads each word written
in kanji, {"学生": "がくせい", "今日": "きょう,こんにち"}: the usual reading first,
then other current ones. A set of kanji often isn't its characters' on'yomi
put together (今日 is きょう, 大人 is おとな), so a phrase needs the word.

    python -X utf8 -m hanzihub.ja_words        (reads ~/hanzi-dict-src)

Source: JMdict (EDRDG, CC BY-SA 4.0). Run locally; the result is committed.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

from hanzihub.dictionary import _jm_rank

ROOT = Path(__file__).resolve().parent.parent
SRC = Path.home() / "hanzi-dict-src" / "JMdict_e.gz"
OUT = ROOT / "data" / "raw" / "jmdict" / "ja_words.json"
_HAN = "\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff"
_KANJI_WORD = re.compile(f"[{_HAN}][{_HAN}々]{{1,7}}")
_MIXED_WORD = re.compile(f"[{_HAN}][{_HAN}々ぁ-ヿ]{{1,7}}")
_OLD = {"archaic", "obsolete term", "historical term", "rare term", "dated term"}
_BAD_R = {"ik", "ok", "sk", "rk"}            # irregular, outdated, search-only, rare kana
_BAD_K = {"iK", "oK", "sK", "rK"}
# JMdict's marks put another reading first, or leave the usual one unmarked.
# Checked against human furigana (Wiktionary's examples) and Tatoeba
FIRST = {
    "通り": "とおり どおり", "出来": "でき", "何時": "なんじ いつ", "二度": "にど", "何人": "なんにん", "市場": "しじょう いちば",
    "故郷": "こきょう ふるさと", "何故": "なぜ", "未だ": "いまだ まだ", "一分": "いっぷん", "二分": "にふん にぶん", "三分": "さんぷん さんぶん",
    "四分": "よんぷん", "五分": "ごふん ごぶ", "七分": "ななふん", "九分": "きゅうふん",
    "何分": "なんぷん なにぶん", "二時": "にじ", "相対": "そうたい", "大家": "おおや たいか", "金星": "きんせい", "百歳": "ひゃくさい",
    "春風": "はるかぜ しゅんぷう", "根元": "ねもと", "一滴": "いってき",
}
# only inside longer words there (諸葛菜)
EXTRA = {"諸葛": "しょかつ", "諸葛亮": "しょかつりょう"}
# read so only in old texts, and in the way of 二年半, 三日間, 日比
DROP = {"年半", "時中", "間半", "日間", "日比"}


def words_of(el) -> list[tuple[str, tuple, list[str]]]:
    """[(written form, sort key, readings)] of one JMdict entry. The entry's
    readings stay in JMdict's order, commonest first; a reading limited to
    some spellings (re_restr) counts for those only."""
    pri = lambda x, tag: [p.text for p in x.findall(tag)]
    rebs = [(r.findtext("reb"), pri(r, "re_pri"), {x.text for x in r.findall("re_restr")},
             {x.text for x in r.findall("re_inf")})
            for r in el.findall("r_ele") if r.find("re_nokanji") is None]
    senses = [{m.text for m in s.findall("misc")} for s in el.findall("sense")]
    old = bool(senses) and all(m & _OLD for m in senses)
    out = []
    for k in el.findall("k_ele"):
        w, kpri = k.findtext("keb"), pri(k, "ke_pri")
        mixed = not _KANJI_WORD.fullmatch(w)
        if mixed and not (kpri and _MIXED_WORD.fullmatch(w)):
            continue
        rs = [r for r in rebs if not r[2] or w in r[2]]
        rs = [r for r in rs if not r[3] & _BAD_R] or rs
        if not rs:
            continue
        marked = [r for r in rs if r[1]]
        first = (marked or rs)[0]
        # also said another way: only what JMdict marks as common
        reads = [first[0]] + [r[0] for r in marked if r is not first]
        rare = bool({x.text for x in k.findall("ke_inf")} & _BAD_K)
        out.append((w, (old, rare, _jm_rank(kpri + first[1])), reads))
    return out


def build(src: Path = SRC) -> dict[str, str]:
    import xml.etree.ElementTree as ET
    found: dict[str, list] = {}
    with gzip.open(src, "rb") as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag != "entry":
                continue
            for w, key, reads in words_of(el):
                found.setdefault(w, []).append((key, reads))
            el.clear()
    out = {}
    for w, cands in found.items():
        cands.sort(key=lambda x: x[0])           # stable: JMdict order on a tie
        best = cands[0][0]
        reads = []
        for key, rs in cands:
            if key[:2] == best[:2]:              # not the archaic / rare ones as well
                reads += [r for r in rs if r not in reads]
        if w in DROP:
            continue
        usual = FIRST.get(w, "").split()
        reads = usual + [r for r in reads if r not in usual]
        out[w] = ",".join(reads[:3])
    return dict(sorted({**EXTRA, **out}.items()))


def main():
    d = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"[ja] {len(d):,} written words → {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
