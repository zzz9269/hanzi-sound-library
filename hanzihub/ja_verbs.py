"""Write data/raw/jmdict/ja_verbs.json: the part of each Japanese verb and
adjective that stays the same, how it is read, and how the rest changes, so
the app can read 住んで and 食べました and not only 住む and 食べる.

    python -X utf8 -m hanzihub.ja_verbs        (reads ~/hanzi-dict-src)

{"住": "すm", "行": "いI おこなwt"}: 住む keeps 住 (す) and changes like む verbs;
行 begins both 行く and 行う, the commoner first. After the reading comes the
way it changes (a letter, see CLASS and web/js/ja.js), then "t" for a verb
that takes an object (会議を行う) and "-" for one JMdict doesn't mark as common.

Source: JMdict (EDRDG, CC BY-SA 4.0). Run locally; the result is committed.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

from hanzihub.dictionary import _jm_rank
from hanzihub.ja_words import _BAD_K, _BAD_R, _HAN, _OLD

ROOT = Path(__file__).resolve().parent.parent
SRC = Path.home() / "hanzi-dict-src" / "JMdict_e.gz"
OUT = ROOT / "data" / "raw" / "jmdict" / "ja_verbs.json"
_WORD = re.compile(f"[{_HAN}][{_HAN}々ぁ-ヿ]{{0,8}}")

_PHRASE = re.compile("を|が(?![らりるれろすさ]|$)")     # 目をつむる, 気がある; not 曲がる, 剥がす

# JMdict's part of speech → (how it changes, what the dictionary form ends in)
CLASS = [
    ("Godan verb - Iku/Yuku special class", "I", "く"),      # 行って, not 行いて
    ("Godan verb - -aru special class", "a", "る"),          # 下さいます
    ("Godan verb with 'ru' ending (irregular verb)", "r", "る"),
    ("Godan verb with 'u' ending (special class)", "u", "う"),   # 問うて
    ("Godan verb with 'bu' ending", "b", "ぶ"), ("Godan verb with 'gu' ending", "g", "ぐ"),
    ("Godan verb with 'ku' ending", "k", "く"), ("Godan verb with 'mu' ending", "m", "む"),
    ("Godan verb with 'nu' ending", "n", "ぬ"), ("Godan verb with 'ru' ending", "r", "る"),
    ("Godan verb with 'su' ending", "s", "す"), ("Godan verb with 'tsu' ending", "c", "つ"),
    ("Godan verb with 'u' ending", "w", "う"),
    ("Ichidan verb - zuru verb", "z", "ずる"),               # 演ずる, 演じる
    ("Ichidan verb", "1", "る"),
    ("Kuru verb", "K", "来る"),
    ("suru verb - special class", "S", "する"), ("suru verb - included", "S", "する"),
    ("adjective (keiyoushi) - yoi/ii class", "i", "い"), ("adjective (keiyoushi)", "i", "い"),
]
# Written the same in some form (行って, 勝った) or in every form (弾く): the
# usual verb first. JMdict's marks don't settle these. Checked against the
# human furigana of Wiktionary's examples and against counts in Tatoeba
FIRST = {
    "行": "い おこな", "勝": "か まさ", "放": "はな ほう", "競": "きそ せ", "解": "と かい わか", "表": "あらわ ひょう",
    "出": "だ で", "射": "い さ", "集": "つど", "居": "い お", "反": "はん そ かえ", "空": "あ す", "退け": "しりぞけ", "難": "かた がた", "吐": "は つ", "尊": "とうと", "弾": "ひ はじ",
    "摘": "つ つま", "描": "えが か", "抱": "だ いだ", "退": "しりぞ ど", "適": "かな", "解せ": "げせ", "脅か": "おびやか おどか",
    "止め": "とめ やめ とどめ", "留め": "とめ とどめ", "書き留め": "かきとめ", "辛": "から つら づら",
}
SPARE = 10**7                 # a reading JMdict lists but not as common: only for FIRST
# 如く ごとく, 若き わかき, 同じよう おなじよう, 愛 + で, 出 + で
_DROP = {("如", "し"), ("若", "し"), ("同", "どう"), ("同じ", "どうじ"), ("愛で", "めで"), ("出で", "いで"), ("笑", "さ"), ("得るところがあ", "うるところがあ")}


def hira(t: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in t)


def way(pos: set[str]) -> list[tuple[str, str]]:
    """The ways a word changes, from its parts of speech."""
    out = []
    for p in pos:
        hit = next(((c, end) for name, c, end in CLASS if p.startswith(name)), None)
        if hit and hit not in out:
            out.append(hit)
    return sorted(out)


def verbs_of(el) -> list[tuple[str, str, str, int, bool]]:
    """[(stem, its reading, way + "t", rank, common)] of one JMdict entry."""
    senses = el.findall("sense")
    pos, now = set(), []
    for s in senses:                                    # an empty <pos> means "as above"
        now = [p.text for p in s.findall("pos")] or now
        if not {m.text for m in s.findall("misc")} & _OLD:
            pos |= set(now)
    ways = way(pos)
    if not ways:
        return []
    t = "t" if "transitive verb" in pos else ""
    pri = lambda x, tag: [p.text for p in x.findall(tag)]
    out = []
    for k in el.findall("k_ele"):
        w, kpri = k.findtext("keb"), pri(k, "ke_pri")
        if not _WORD.fullmatch(w) or {x.text for x in k.findall("ke_inf")} & _BAD_K:
            continue
        if not kpri and (_PHRASE.search(w) or re.search(f"[にはと](?=[{_HAN}])", w)):
            continue                                    # a phrase: only the common ones (気がする)
        shape = re.compile("".join(re.escape(hira(c)) if "ぁ" <= c <= "ヿ" else ".+" for c in w))
        rs = [r for r in el.findall("r_ele") if r.find("re_nokanji") is None
              and not {x.text for x in r.findall("re_inf")} & _BAD_R
              and (not r.findall("re_restr") or w in {x.text for x in r.findall("re_restr")})]
        marked = [r for r in rs if pri(r, "re_pri")]
        for r in rs:
            kana, spare = r.findtext("reb"), r not in (marked or rs[:1])
            for c, end in ways:
                last = "くる" if c == "K" else end
                if c == "i" and w.endswith("良い") and kana.endswith("いい"):
                    c = "j"                             # いい itself; the rest is よく, よかった
                elif not shape.fullmatch(hira(kana)):
                    continue                            # 気持ちがよい isn't きもちがいい
                if not (w.endswith(end) and kana.endswith(last)) or len(w) == len(end) and c != "K":
                    continue
                rank = SPARE if spare else _jm_rank(kpri + pri(r, "re_pri")) if kpri else 10**6
                stem, read = w[:-len(end)], kana[:-len(last)]
                if c == "K":                            # 来る: く る, き ます, こ ない
                    out += [(stem + "来", read + x, y, rank, bool(kpri)) for x, y in (("き", "x"), ("く", "y"), ("こ", "q"))]
                elif (stem, read) in _DROP or c == "I" and read.endswith("ゆ") or w == "言う" and read == "ゆ":
                    continue                            # ゆく and ゆう: no 行って, 言って of their own
                else:
                    out.append((stem, read, c + t, rank, bool(kpri)))
    return out


def build(src: Path = SRC) -> dict[str, str]:
    import xml.etree.ElementTree as ET
    found: dict[str, dict] = {}
    with gzip.open(src, "rb") as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag != "entry":
                continue
            for stem, read, c, rank, common in verbs_of(el):
                have = found.setdefault(stem, {})
                key = (read, c[0])
                if key not in have or rank < have[key][0]:
                    have[key] = (rank, "t" if "t" in c[1:] or key in have and have[key][1] else "", common)
            el.clear()
    out = {}
    for stem, vs in found.items():
        usual = FIRST.get(stem, "").split()
        for r in usual:
            assert any(k[0] == r for k in vs), (stem, r)
        vs = {k: (usual.index(k[0]) - 9, t, True) if k[0] in usual else (rank, t, common) for k, (rank, t, common) in vs.items()
              if k[0] in usual or rank < SPARE}
        vs = sorted(vs.items(), key=lambda x: x[1][0])  # stable: JMdict order on a tie
        if vs:
            out[stem] = " ".join(read + c + t + ("" if common else "-") for (read, c), (rank, t, common) in vs)
    out["良"] += " いj"                          # 良い is also said いい
    return dict(sorted(out.items()))


def main():
    d = build()
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"[ja] {len(d):,} verb and adjective stems → {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
