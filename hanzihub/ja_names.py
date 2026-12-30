"""Write data/raw/jmnedict/ja_names.tsv.gz: how Japanese reads place names,
surnames, people and organisations written in kanji (藻岩 もいわ, 新宿
しんじゅく). JMdict, which ja_words.py reads, has few of them.

    python -X utf8 -m hanzihub.ja_names        (reads ~/hanzi-dict-src)

One line per spelling: spelling, tab, readings. JMnedict lists every reading
ever recorded in kana order and marks none as usual (新宿 starts with
あらじゅく), so the usual one is worked out from the longer names built on it:
新宿駅 and 新宿区 are both しんじゅく. "?" before the readings means no reading
is clearly the usual one. "!" marks a name better known than the ordinary word
JMdict has for the same kanji: 上野 is うえの, though JMdict has only the old
province こうずけ. A name that shares its kanji with an everyday word (平野 へいや)
or isn't widely used itself (山上 やまがみ) has no mark.

"=" marks a surname that people listed in JMnedict have; "=" alone, one JMdict
already reads. A given name is kept under "*": "*一郎" いちろう, to be read only
after a surname, and only with the readings real people have (three or more).

"@" before a given name of two or three kanji: how it is read standing alone
(徹子 てつこ), "@!" where that is better known than the ordinary word (和子 かずこ,
not わこ). JMnedict lists 徹子 as あきらこ, てつこ and とおるこ. The reading real
people have comes first; where few or none are listed, the one whose parts are
usual in other people's names (徹 てつ, 子 こ; by_parts).

Left out: little-used names that are ordinary Chinese words (明天, a surname
めいてん), as someone typing one almost always means the word.

Source: JMnedict (EDRDG, CC BY-SA 4.0). Run locally; the result is committed.
"""
from __future__ import annotations

import gzip
import json
import math
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path.home() / "hanzi-dict-src" / "jmnedict" / "JMnedict.xml.gz"
JMDICT = Path.home() / "hanzi-dict-src" / "JMdict_e.gz"
ZH = ROOT / "data" / "dict" / "zh.jsonl.gz"
WORDS = ROOT / "data" / "raw" / "jmdict" / "ja_words.json"
OUT = ROOT / "data" / "raw" / "jmnedict" / "ja_names.tsv.gz"
_HAN = "\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff"
_NAME = re.compile(f"[{_HAN}][{_HAN}々ヶケノのがツ]{{1,7}}")
_KANJI = re.compile(f"[{_HAN}々]+")
_KANA = re.compile("[ぁ-ヿ]+")
_PERSON = "full name of a particular person"
_GIVEN = {"female given name or forename", "male given name or forename",
          "given name or forename, gender not specified"}
_SKIP = _GIVEN | {"unclassified name"}
_CHINESE = {"一起", "和好", "大三"}         # everyday Chinese words, though three or more people have the name
_CITY = set("市区県都府")
_FAMOUS = 40        # score from which a name outranks an ordinary word: 上野 186, 飛鳥 46; not 山上 15


def hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def pairs_of(el) -> list[tuple[str, str]]:
    """(spelling, reading) pairs of one entry, keeping re_restr."""
    rebs = [(r.findtext("reb"), {x.text for x in r.findall("re_restr")}) for r in el.findall("r_ele")]
    return [(w, r) for w in (k.findtext("keb") for k in el.findall("k_ele"))
            for r, only in rebs if not only or w in only]


def weight(rest: str, types: set[str]) -> int:
    """How much a longer name says about the name it starts with, by what
    follows it: 神戸 + 市 names the city itself."""
    if rest in _CITY:
        return 10
    if "railway station" in types:
        return 3
    return 2 if _PERSON in types else 1


def support(names: dict[str, list[str]], longer) -> dict[str, dict[str, int]]:
    """{spelling: {reading: score}}, over (spelling, reading, types) of every
    longer name. Each counts for the longest reading it can start with:
    三田尻 みたじり for みた, 三田市 さんだし for さんだ and not さん."""
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for w, r, types in longer:
        h = hira(r)
        for n in range(2, len(w)):
            rs = names.get(w[:n])
            if not rs or len(rs) < 2:
                continue
            fits = [x for x in rs if h.startswith(hira(x)) and len(h) > len(x)]
            if fits:
                out[w[:n]][max(fits, key=len)] += weight(w[n:], types)
    return out


def begins(names: dict[str, list[str]], longer) -> dict[str, int]:
    """How much is built on each name with a single reading, which support()
    has no need to score: 札幌駅, 札幌市."""
    out: dict[str, int] = defaultdict(int)
    for w, r, types in longer:
        for n in range(2, len(w)):
            rs = names.get(w[:n])
            if rs and len(rs) == 1 and hira(r).startswith(hira(rs[0])):
                out[w[:n]] += weight(w[n:], types)
    return out


def usual(reads: list[str], score: dict[str, int], entry: dict[str, int] | None = None,
          people: frozenset | set = frozenset()) -> tuple[bool, list[str]]:
    """(is one clearly usual, the readings to show, best first). The others are
    shown only where they are really in use: a tenth of the first's score.
    ``entry`` says which entry each reading is from: two in one entry are two
    ways to say the same place (公州 こうしゅう, コンジュ), so neither puts the
    other in doubt. With nothing to go by, a known person (``people``: 李白
    りはく) comes before a surname no one is listed under (すえしろ)."""
    if len(reads) == 1:
        return True, reads
    entry = entry or {}
    got = lambda r: score.get(r, 0)                                       # noqa: E731
    rs = sorted(reads, key=lambda r: (-got(r), r not in people))          # stable: file order on a tie
    top = got(rs[0])
    rivals = [r for r in rs[1:] if r not in entry or entry[r] != entry.get(rs[0])]
    if not top and rs[0] in people:
        rivals = [r for r in rivals if r in people]
    second = max(map(got, rivals), default=-1)
    if second < 0 or (top >= 3 and top >= 3 * second) or (top >= 10 and top >= 2 * second):
        return True, [r for r in rs if r == rs[0] or got(r) * 10 >= top][:3]
    used = [r for r in rs if got(r) * 3 >= top] if top else rs
    return False, (used if len(used) > 1 else rs)[:3]


def people_say(persons, surnames, given):
    """({surname: how many people have it}, {given name: {reading: people}}),
    from full names split where both halves are listed: 鈴木一郎 すずきいちろう."""
    fam: dict[str, int] = defaultdict(int)
    own: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for w, r in persons:
        h = hira(r)
        for n in range(max(1, len(w) - 3), len(w)):
            s, g = w[:n], w[n:]
            for x in surnames.get(s, ()):
                rest = h[len(x):]
                if h.startswith(hira(x)) and rest in given.get(g, ()):
                    fam[s] += 1
                    own[g][rest] += 1
    return fam, own


def _cuts(r: str, k: int):
    """A reading cut into k parts, one for each kanji."""
    if k == 1:
        yield (r,)
        return
    for i in range(1, len(r) - k + 2):
        for rest in _cuts(r[i:], k - 1):
            yield (r[:i], *rest)


def by_parts(own, given, rounds: int = 6):
    """A score for (name, reading): how usual each kanji's part of it is in
    given names. Which kana belong to which kanji is worked out from all the
    names together (EM). Those of real people count most."""
    data = [(w, r, min(n, 5)) for w, d in own.items() for r, n in d.items()]
    data += [(w, r, 0.1) for w in sorted(given) for r in sorted(given[w])]
    prob: dict[str, dict[str, float]] = {}
    for turn in range(rounds):
        count: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for w, r, n in data:
            cuts = list(_cuts(r, len(w)))
            like = [math.prod(prob[c].get(p, 1e-6) for c, p in zip(w, cut)) if turn else 1.0 for cut in cuts]
            for cut, x in zip(cuts, like):
                for c, p in zip(w, cut):
                    count[c][p] += n * x / sum(like)
        prob = {c: {p: v / (sum(d.values()) + 1) for p, v in d.items()} for c, d in count.items()}
    return lambda w, r: max((math.prod(prob.get(c, {}).get(p, 1e-5) for c, p in zip(w, cut)) for cut in _cuts(r, len(w))), default=0.0)


def alone(reads, got: dict[str, int], score) -> str:
    """How a given name is read by itself: "てつこ", or "?" and the two likeliest.
    Of names kept out of the counts, the first reading was right for 92% where
    three people have it, about 85% where its parts are ten times likelier than
    the next one's; the right one was among two for 92%."""
    rs = sorted(reads)
    if len(rs) == 1:
        return rs[0]
    if sum(got.values()) >= 3:
        clear, show = usual(sorted(rs, key=lambda r: -got.get(r, 0)), got)
        show = [r for r in show if got.get(r)]
        return ("" if clear or len(show) < 2 else "?") + ",".join(show)
    # one or two people: some evidence, but not enough by itself
    val = {r: score(r) * (1 + 3 * got.get(r, 0)) for r in rs}
    rs.sort(key=lambda r: -val[r])
    return rs[0] if val[rs[0]] >= 10 * val[rs[1]] else "?" + ",".join(rs[:2])


def tidy(w: str, reads: list[str]) -> list[str]:
    """藤原 ふじわら, ふじわらの: the second is the first with the の of old
    court names, unless の is written (上野)."""
    return reads if w[-1] in "野之乃埜の" else [r for r in reads if not (r.endswith("の") and r[:-1] in reads)]


def chinese_words(path: Path = ZH) -> set[str]:
    """Ordinary Chinese words in either spelling. CC-CEDICT writes names with a
    capital (Kagoshima), so an entry with only such meanings isn't one."""
    out = set()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            gs = [s.get("g", "").lstrip("( ") for d in e["d"] for s in d.get("s", [])]
            if any(g[:1].islower() and not g.startswith(("see ", "surname", "variant", "a surname")) for g in gs):
                out |= {e["h"], *(a[0] for a in e.get("a", []))}
    return out


def build(src: Path = SRC, jmdict: Path = JMDICT) -> dict[str, str]:
    import xml.etree.ElementTree as ET
    names: dict[str, list[str]] = defaultdict(list)
    entry: dict[str, dict[str, int]] = defaultdict(dict)
    people: dict[str, set[str]] = defaultdict(set)
    surnames: dict[str, set[str]] = defaultdict(set)
    given: dict[str, set[str]] = defaultdict(set)
    persons, longer, everyday, no = [], [], set(), 0
    for path in (src, jmdict):
        with gzip.open(path, "rb") as f:
            for _, el in ET.iterparse(f, events=("end",)):
                if el.tag != "entry":
                    continue
                no += 1
                types = {t.text for t in el.iter("name_type")}
                # newspaper counts (news, nf) can't tell 青山 せいざん from the name
                if any(x.text[:4] in ("ichi", "spec", "gai1") for t in ("ke_pri", "re_pri") for x in el.iter(t)):
                    everyday |= {k.text for k in el.iter("keb")} if path == jmdict else set()
                for w, r in pairs_of(el):
                    if "family or surname" in types:
                        surnames[w].add(r)
                    if types & _GIVEN and len(w) <= 3 and _KANJI.fullmatch(w):
                        given[w].add(hira(r))
                    if _PERSON in types and _KANJI.fullmatch(w):
                        persons.append((w, r))
                    if len(w) > 2 and not types & _SKIP:      # not 日出子 ひでこ for 日出
                        longer.append((w, r, types))
                    if path == src and types - _SKIP and _NAME.fullmatch(w) and _KANA.fullmatch(r) and r not in names[w]:
                        names[w].append(r)
                        entry[w][r] = no
                        if types == {_PERSON}:
                            people[w].add(r)
                el.clear()
    names = {w: tidy(w, rs) for w, rs in names.items() if rs}
    own = begins(names, longer)
    score = support(names, longer)
    words, zh = json.loads(WORDS.read_text("utf-8")), chinese_words()
    fam, first = people_say(persons, surnames, given)
    out = {}
    for g, got in first.items():
        if max(got.values()) >= 3:
            clear, show = usual(sorted(got, key=lambda r: -got[r]), got)
            show = [r for r in show if got[r] >= 2]
            out["*" + g] = ("" if clear or len(show) < 2 else "?") + ",".join(show)
    parts = by_parts(first, given)
    for g in sorted(given):
        got = first.get(g, {})
        had = sum(got.values())
        if len(g) < 2 or g in words and had < 10 or g in zh and had < 3 or g in _CHINESE \
                or len(g) == 2 and g[0] in "一二三四五六七八九十百千万" and had < 3:
            continue                                         # an ordinary word (明天), or 百人, 二機
        r = alone(given[g], got, lambda r: parts(g, r))                     # noqa: B023
        if g not in words:
            out["@" + g] = r
        elif r.lstrip("?").split(",")[0] not in words[g].split(","):
            # 和子 かずこ is better known than the word わこ; 正義 せいぎ isn't, nor 陽子 ようし,
            # a proton
            out["@" + g] = ("!" if g not in everyday and g != "陽子" and r[0] != "?" and had >= 20 else "") + r
    for w, rs in names.items():
        got = score.get(w, {})
        clear, show = usual(rs, got, entry[w], people[w])
        # an ordinary word needs to be a common surname too: 高木, not 大家 (大家好)
        sur = "=" if fam.get(w, 0) >= (10 if w in words or w in zh else 2) else ""
        mark = sur + ("" if clear else "?")
        if w in words:
            # an ordinary word too: worth adding only where another reading is
            # clearly in use as a name
            if show[0] in words[w].split(",") or got.get(show[0], 0) < 10:
                if sur:
                    out[w] = "="
                continue
            if clear and w not in everyday and got[show[0]] >= _FAMOUS:
                mark = sur + "!"
        elif w in zh and not sur and got.get(show[0], 0) < 10 and own.get(w, 0) < 10:
            continue
        out[w] = mark + ",".join(show)
    return dict(sorted(out.items()))


def load(path: Path = OUT) -> dict[str, str]:
    if not path.exists():
        return {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return dict(line.rstrip("\n").split("\t") for line in f)


def main():
    d = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(f"{w}\t{r}\n" for w, r in d.items()).encode()
    OUT.write_bytes(gzip.compress(body, 9, mtime=0))        # same input, same file
    print(f"[ja] {len(d):,} names, {sum('?' in r for r in d.values()):,} with no clear reading, "
          f"{sum(w[0] in '*@' for w in d):,} given names, {sum('=' in r for r in d.values()):,} known surnames → "
          f"{OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
