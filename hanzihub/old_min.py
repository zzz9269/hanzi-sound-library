"""Old Min as it was written down at the time, from MCPDict's tables.

* Manila, early 1600s: the Hokkien of Zhangzhou people in Manila, in Spanish letters
  (*Dictionario Hispánico Sinicum*; MCPDict files it under 1604).
* Zhangpu, 1837: Hokkien from a missionary dictionary.
* Fuzhou, c. 1600: the rhyme dictionary 戚林八音. It sorts characters by first
  consonant and rhyme; the phonetic values are modern scholars'.

Readings are IPA with a tone class, in one numbering for all three: 1 陰平 2 陽平 3 上
5 陰去 6 陽去 7 陰入 8 陽入.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache

from opencc import OpenCC

from .reconstruct import dialect_readings, split_syllable
from .sources import mcpdict

MANILA, ZHANGPU, FUZHOU = "Hokkien 1604", "Hokkien 1837", "Fuzhou 1600"
COLUMNS = {MANILA: "1604馬尼拉漳州", ZHANGPU: "1837漳浦", FUZHOU: "1600福州"}
_CELL = re.compile(r"^([^\d\s]+)([1-8])([-=*?+@]?)(?:〚(.)[^{]*\{聲\}(.+?)入?\{韻\}〛)?$")
# 戚林八音 counts its tones differently: its 2 is 上, its 5 陽平, its 4 陰入
_FUZHOU_TONE = {"1": "1", "5": "2", "2": "3", "3": "5", "7": "6", "4": "7", "8": "8"}
_T2S, _S2T = OpenCC("t2s"), OpenCC("s2t")
MAX_SHOWN = 4
# one character with two code points: this app's, then the one MCPDict's tables use
SAME = {x[0]: x[1] for x in (
    "內内 沒没 麼麽 稅税 脫脱 為爲 悅悦 刪删 廄廐 彥彦 敘敍 痺痹 眥眦 腳脚 虛虚 蛻蜕 羌羗 鳧鳬 說説 絕絶 "
    "冊册 貓猫 床牀 蝨虱 犂犁 脈脉 顏顔 閱閲 蔥葱 別别 吶呐 毀毁 況况 滾滚 謠謡 躲躱 遙遥 搖摇 裡裏 晚晩 "
    "娛娱 恆恒 研硏 鄉鄕 隸隷 插挿 吳吴 真眞 衛衞 麵麪 眾衆 群羣 峰峯 強强 線綫 煙烟 銳鋭 溫温 戶户").split()}


def add_same(table: dict) -> dict:
    """The table with each reading also under this app's code point, where it has none."""
    for ours, theirs in SAME.items():
        if ours not in table and theirs in table:
            table[ours] = table[theirs]
    return table


def _rows(table: str):
    path = mcpdict.OUT_DIR / f"{table}.tsv"
    for line in path.read_text("utf-8").splitlines():
        cells = line.split("\t")
        if line.startswith("#") or len(cells) < 2 or len(cells[0]) != 1 or cells[0] == "□":
            continue
        m = _CELL.match(cells[1])
        if m and "η" not in m[1] and m[3] not in ("?", "*"):      # * another word's reading (今 as tã1 "now")
            yield cells[0], m, (cells[2] if len(cells) > 2 else "")


def _note(char: str, note: str) -> dict:
    """The table's Chinese remark: w the word it really writes, x an example."""
    note = _S2T.convert(re.sub(r"^\d+,?", "", note).strip())
    if m := re.search(r"本字(?:是)?(\w)", note):
        return {"w": m[1]} if m[1] != char else {}
    if re.fullmatch(r"\w{0,3}~\w{0,3}", note) and len(note) > 1:
        return {"x": note.replace("~", char)}
    return {}


def _parts(seg: str, tone: str) -> tuple[str, str, str]:
    return *split_syllable(unicodedata.normalize("NFD", seg)), tone


def _modern() -> dict[str, set[tuple[str, str, str]]]:
    """char -> its Hokkien and Teochew syllables today (tone classes 1-8, 4 as 6 in Hokkien)."""
    cls = dict(zip(("A1", "A2", "B1", "B2", "C1", "C2", "D1", "D2"), "12365678"))
    return add_same({c: {(r.onset, r.rhyme, cls[r.tone]) for w in "SC" for r in ws.get(w, ())}
                     for c, ws in dialect_readings().items()})


@lru_cache(maxsize=1)
def readings() -> dict[str, dict[str, list[dict]]]:
    """column -> char -> [{t, k "v"/"l", w, x, b (rhyme-book headings)}]"""
    raw: dict[str, dict[str, list[dict]]] = {}
    for col, table in COLUMNS.items():
        d = raw[col] = defaultdict(list)
        for char, m, note in _rows(table):
            tone = _FUZHOU_TONE[m[2]] if col == FUZHOU else m[2]
            r = {"t": unicodedata.normalize("NFC", m[1]) + tone, "p": _parts(m[1], tone)}
            if m[3] in "-=" and m[3]:
                r["k"] = "v" if m[3] == "-" else "l"
            if m[4]:
                r["b"] = f"{m[4]} {m[5]}"
            r |= _note(char, note)
            if all(r["t"] != o["t"] for o in d[char]):
                d[char].append(r)
        add_same(d)

    modern = _modern()
    out = {FUZHOU: {c: rs[:MAX_SHOWN] for c, rs in raw[FUZHOU].items()}}
    known = {c: set(s) for c, s in modern.items()}
    for col in (ZHANGPU, MANILA):
        same = _same_rhyme(raw[col], known)
        table = _unmix(raw[col], known, same) if col == MANILA else raw[col]
        out[col] = {}
        for c, rs in table.items():
            if len(rs) > 1:
                # several readings: only those the character still has, or that name their word
                ok = [r for r in rs if "w" in r or _attested(r["p"], known.get(c, ()), same)]
                rs = ok or rs[:2]
            out[col][c] = sorted(rs, key=lambda r: r.get("k") == "l")[:MAX_SHOWN]
        for c, rs in out[col].items():        # Zhangpu's then vouch for Manila's
            known.setdefault(c, set()).update(r["p"] for r in rs if "w" not in r)
    return out


def _same_rhyme(table, known) -> set[tuple[str, str]]:
    """Pairs of (old rhyme, later rhyme) that regularly answer to each other."""
    n: Counter = Counter()
    for c, rs in table.items():
        for o, f, t in {r["p"] for r in rs}:
            n.update({(f, f2) for o2, f2, t2 in known.get(c, ()) if (o2, t2) == (o, t)})
    tot = Counter()
    for (f, _), k in n.items():
        tot[f] += k
    return {p for p, k in n.items() if p[0] == p[1] or (k >= 4 and k >= .2 * tot[p[0]])}


def _attested(p, known, same) -> bool:
    return any(p[0] == o and p[2] == t and (p[1], f) in same | {(p[1], p[1])} for o, f, t in known)


def _unmix(table, known, same) -> dict[str, list[dict]]:
    """The Manila table was typed in simplified characters, so 后 holds 後's readings and
    几 holds 幾's: each goes to the characters that still have it."""
    groups = defaultdict(set)
    for c in sorted(set(known) | set(table)):
        groups[_T2S.convert(c)].add(c)
    out = {}
    for simp, chars in groups.items():
        if len(chars) == 1:
            c = next(iter(chars))
            if c in table:
                out[c] = table[c]
            continue
        for c in sorted(chars):
            # its own first, then the others' (without their examples: 后頭 is 後頭)
            pool: dict[str, dict] = {}
            for o in sorted(chars, key=lambda o: (o != c, o)):
                for r in table.get(o, ()):
                    pool.setdefault(r["t"], {k: v for k, v in r.items() if k != "x"})
            rs = [r for r in pool.values() if _attested(r["p"], known.get(c, ()), same)]
            if rs:
                out[c] = rs
    return out
