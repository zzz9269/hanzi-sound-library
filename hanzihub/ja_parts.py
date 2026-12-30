"""Write data/raw/jmdict/ja_parts.json: how each kanji is read inside a
compound, so that one no dictionary lists is still read as a whole, the way a
reader of Japanese would: 徹底度 てっていど, not テツ テイ ド.

    python -X utf8 -m hanzihub.ja_parts

Learnt from the 100,000-odd compounds of ja_words.json (JMdict, EDRDG,
CC BY-SA 4.0): each reading is cut into one part per kanji (EM), then counted
at the start, in the middle and at the end of words. Two small tables hold
what neighbours do to each other: on'yomi go with on'yomi, and がく + こう is
がっこう. web/js/ja-parts.js puts them together.

{"k": {"学": "がく:o:159,466,1288 がっ:o:44,119,0"}, "s": {"っk": 0.9}, "t": {"ok": -1.26},
 "a": {"数": [40, 310]}}: "a" counts how many words the kanji is put before
(数 + 時間) and after (犯罪 + 数), which says where to cut a longer compound.
"""
from __future__ import annotations

import json
import math
import zipfile
from collections import defaultdict

from hanzihub import ja_words

OUT = ja_words.OUT.with_name("ja_parts.json")
SMALL = set("ゃゅょぁぃぅぇぉっんー")
ROWS = {c: r for r, cs in {"k": "かきくけこ", "s": "さしすせそ", "t": "たちつてと", "h": "はひふへほ", "p": "ぱぴぷぺぽ",
                           "g": "がぎぐげござじずぜぞだぢづでど", "b": "ばびぶべぼ"}.items() for c in cs}
VOICED = str.maketrans("がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ", "かきくけこさしすせそたちつてとはひふへほはひふへほ")
KEEP = 7                  # readings kept for one kanji


def hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def cuts(r: str, k: int):
    """A reading cut into k parts, none starting with a small kana."""
    if r[0] in SMALL:
        return
    if k == 1:
        if len(r) < 7:
            yield (r,)
        return
    for i in range(1, min(len(r) - k + 2, 7)):
        if r[i] not in SMALL:
            for rest in cuts(r[i:], k - 1):
                yield (r[:i], *rest)


def end(p: str) -> str:
    return p[-1] if p[-1] in "っんくつちきうい" else "o"


def start(p: str) -> str:
    return ROWS.get(p[0], "o")


def kind(p: str, on: set[str]) -> str:
    """"o" if a part is an on'yomi, also changed by its neighbours (がっ, ぱつ)."""
    base = {p, p[0].translate(VOICED) + p[1:]}
    if p[-1] == "っ":
        base |= {b[:-1] + c for b in list(base) for c in "くつちきう"}
    return "o" if base & on or {b[0].translate(VOICED) + b[1:] for b in base} & on else "k"


def onyomi() -> dict[str, set[str]]:
    """{kanji: its on'yomi in hiragana} (Unihan)."""
    from hanzihub.sources import unihan_readings
    out: dict[str, set[str]] = {}
    with zipfile.ZipFile(unihan_readings.ZIP) as z:
        for line in z.read("Unihan_Readings.txt").decode("utf-8").splitlines():
            if "\tkJapanese\t" in line:
                cp, _, val = line.split("\t")
                out[chr(int(cp[2:], 16))] = {hira(r) for r in val.split() if "ァ" <= r[0] <= "ヶ"}
    return out


def learn(words: dict[str, str], on: dict[str, set[str]], rounds: int = 5) -> dict:
    data = [(w, hira(r)) for w, r in words.items()]
    data = [(w, r, c) for w, r in data if 2 <= len(w) <= 5 and (c := list(cuts(r, len(w))))]
    prob: dict[str, dict[str, float]] = {}
    best = {}
    for turn in range(rounds):
        count: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for w, r, cs in data:
            like = [math.prod(prob[c].get(p, 1e-7) for c, p in zip(w, cut)) if turn else 1.0 for cut in cs]
            total = sum(like)
            for cut, x in zip(cs, like):
                if x > total / 100:
                    for c, p in zip(w, cut):
                        count[c][p] += x / total
            if turn == rounds - 1:
                best[w] = cs[like.index(max(like))]
        prob = {c: {p: v / (sum(d.values()) + 0.5) for p, v in d.items()} for c, d in count.items()}
    # 大蒜 にんにく can't be cut: a part seen nowhere else isn't the kanji's own
    seen: dict = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    sound: dict = defaultdict(float)
    kinds: dict = defaultdict(float)
    for w, cut in best.items():
        if min(prob[c][p] for c, p in zip(w, cut)) < 0.004:
            continue
        ks = [kind(p, on.get(c, set())) for c, p in zip(w, cut)]
        for i, (c, p) in enumerate(zip(w, cut)):
            seen[c][p, ks[i]][0 if i == 0 else 2 if i == len(w) - 1 else 1] += 1
        for i in range(len(cut) - 1):
            sound[end(cut[i]), start(cut[i + 1])] += 1
            kinds[ks[i], ks[i + 1]] += 1

    def lift(table):
        """How much oftener than chance two neighbours meet (log)."""
        n = sum(table.values())
        a, b = defaultdict(float), defaultdict(float)
        for (x, y), v in table.items():
            a[x] += v
            b[y] += v
        return {x + y: round(math.log((table.get((x, y), 0) + 0.3) * n / (a[x] * b[y])), 2) for x in a for y in b}
    out = {}
    for c, d in sorted(seen.items()):
        top = sorted(d.items(), key=lambda x: (-sum(x[1]), x[0]))[:KEEP]
        out[c] = " ".join(f"{p}:{k}:{','.join(map(str, n))}" for (p, k), n in top)
    joins: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for w in words:
        if len(w) > 2:
            joins[w[0]][0] += w[1:] in words
            joins[w[-1]][1] += w[:-1] in words
    return {"k": out, "s": lift(sound), "t": lift(kinds), "a": {c: n for c, n in sorted(joins.items()) if max(n) > 1}}


def main():
    d = learn({w: r.split(",")[0] for w, r in json.loads(ja_words.OUT.read_text("utf-8")).items() if ja_words._KANJI_WORD.fullmatch(w) and "々" not in w}, onyomi())
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"[ja] {len(d['k']):,} kanji in compounds → {OUT} ({OUT.stat().st_size / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
