"""Tone class (調類) of one reading: 陰平 陽平 上聲 陰去 … 陽入.

Each modern variety's tones are named after the Middle Chinese tone they come
from (平 上 去 入) and, where it split, the initial's voicing (陰 voiceless, 陽
voiced). The class is read off the reading itself, the way each scheme writes
it: a tone mark (Pinyin, Pe̍h-ōe-jī, Pha̍k-fa-sṳ, Foochow Romanized, quốc ngữ),
a tone number (Jyutping, Peng'im, Wiktionary's Gan / Xiang / Jin / Wugniu), or
a pitch contour looked up in MCPDict's tone table for the reference town.

Names per variety follow MCPDict's tables (data/raw/mcpdict/tones.json) for the
same town. Anything not covered gets no class: a missing label beats a wrong
one.
"""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from . import appkit as ak

ROOT = Path(__file__).resolve().parent.parent

_GRAVE, _ACUTE, _CIRC, _TILDE, _MACRON, _BREVE, _CARON, _HOOK, _DOT = (
    "̀", "́", "̂", "̃", "̄", "̆", "̌", "̉", "̣")

# tone number → class, per scheme
_NUMBERED = {
    # Cantonese Jyutping (open syllables; checked ones below)
    "jyutping": {"1": "陰平", "2": "陰上", "3": "陰去", "4": "陽平", "5": "陽上", "6": "陽去"},
    # Teochew Peng'im (MCPDict 汕頭)
    "teochew": {"1": "陰平", "2": "陰上", "3": "陰去", "4": "陰入",
                "5": "陽平", "6": "陽上", "7": "陽去", "8": "陽入"},
    # Hokkien Pe̍h-ōe-jī, Taiwanese (MCPDict 臺北: 陽上 merged into 陽去)
    "poj": {"1": "陰平", "2": "上聲", "3": "陰去", "4": "陰入",
            "5": "陽平", "7": "陽去", "8": "陽入"},
    # Hakka Pha̍k-fa-sṳ, Sixian (MCPDict 臺灣四縣腔); 5 is Hailu's 陽去
    "pfs": {"1": "陰平", "2": "陽平", "3": "上聲", "4": "去聲", "6": "陰入", "7": "陽入"},
    # Eastern Min Foochow Romanized (MCPDict 福州)
    "buc": {"1": "陰平", "2": "上聲", "3": "陰去", "4": "陰入",
            "5": "陽平", "6": "陽去", "7": "陽入"},
    # Wiktionary's Wu (Shanghai) Wugniu. Shanghai has five tones; 2 3 4 are
    # the older classes it merged, so they get none.
    "wugniu": {"1": "陰平", "5": "陰去", "6": "陽去", "7": "陰入", "8": "陽入"},
    # Wiktionary's Gan (Nanchang): Chinese entry guidelines/Gan. Its tone 4 is
    # "dark departing (or light level B)", and more of its characters were
    # 平 than 去: no label.
    "gan": {"1": "陰平", "2": "陽平", "3": "上聲", "5": "陽去",
            "6": "陰入", "7": "陽入"},
    # Wiktionary's Xiang (Changsha)
    "xiang": {"1": "陰平", "2": "陽平", "3": "上聲", "4": "陰去", "5": "陽去", "6": "入聲"},
    # Wiktionary's Jin (Taiyuan)
    "jin": {"1": "平聲", "2": "上聲", "3": "去聲", "4": "陰入", "5": "陽入"},
}
_ENTERING = {k for t in _NUMBERED.values() for k, v in t.items() if "入" in v}

# columns whose readings are IPA with Chao contours → MCPDict town
CONTOUR_TOWN = {
    "Hainanese (Haikou)": "海口",
    "Hui (Shexian)": "歙縣",
    "Northern Min (Jian'ou)": "建甌",
}

_CHAO = re.compile(r"[˥˦˧˨˩]+")
_LETTER = re.compile(r"[^\W\d_]")
_STOP_IPA = re.compile(r"[ptkʔ]̚?$")


def _nfd(s: str) -> str:
    return unicodedata.normalize("NFD", s)


def _one_syllable(r: str) -> bool:
    return bool(r) and not re.search(r"[\s\-/,]", r.strip())


def mandarin(r: str) -> str:
    if not _one_syllable(r) or not _LETTER.search(r):
        return ""
    d = _nfd(r.lower())
    for mark, name in ((_MACRON, "陰平"), (_ACUTE, "陽平"), (_CARON, "上聲"), (_GRAVE, "去聲")):
        if mark in d:
            return name
    return "輕聲" if re.fullmatch(r"[a-zü̈]+", d) else ""


def cantonese(r: str) -> str:
    m = re.fullmatch(r"([a-z]+)([1-6])", r or "")
    if not m:
        return ""
    if m.group(1).endswith(("p", "t", "k")):
        return {"1": "陰入", "3": "中入", "6": "陽入"}.get(m.group(2), "")
    return _NUMBERED["jyutping"][m.group(2)]


def _checked(base: str, finals) -> bool:
    return base.lower().endswith(finals)


def numbered(r: str, scheme: str) -> str:
    """A trailing tone number (Peng'im, Gan, Xiang, Jin) or Wugniu's leading
    one. An entering class needs a stop final, and the other way round, where
    the scheme still writes one."""
    table = _NUMBERED.get(scheme)
    if not table or not _one_syllable(r):
        return ""
    m = (re.fullmatch(r"(\d)([^\W\d_]+)", r) if scheme == "wugniu"
         else re.fullmatch(r"([^\W\d_]+)(\d)", r))
    if not m:
        return ""
    base, n = (m.group(2), m.group(1)) if scheme == "wugniu" else (m.group(1), m.group(2))
    name = table.get(n, "")
    stop = {"teochew": r"([bhptk]|(?<!n)g)$", "wugniu": r"q$", "gan": r"[th]$",
            "jin": r"h$"}.get(scheme)
    if name and stop and ("入" in name) != bool(re.search(stop, base)):
        return ""
    return name


def marked(r: str, scheme: str) -> str:
    """Tone-mark schemes: Pe̍h-ōe-jī, Pha̍k-fa-sṳ, Foochow Romanized."""
    if not _one_syllable(r):
        return ""
    n = ak._diacritic_tone(r, scheme)
    name = _NUMBERED[scheme].get(n, "")
    base = "".join(c for c in _nfd(r) if not unicodedata.combining(c))
    if name and ("入" in name) != _checked(base, ak._CHECKED_FINALS[scheme]):
        return ""
    return name


def vietnamese(r: str) -> str:
    """Sino-Vietnamese tones: ngang 陰平, huyền 陽平, hỏi 陰上, ngã 陽上,
    sắc 陰去 (陰入 on -p -t -c -ch), nặng 陽去 (陽入 on a stop)."""
    if not _one_syllable(r) or not _LETTER.search(r):
        return ""
    d = _nfd(r.lower())
    stop = re.search(r"(p|t|c|ch)$", "".join(c for c in d if not unicodedata.combining(c)))
    if _ACUTE in d:
        return "陰入" if stop else "陰去"
    if _DOT in d:
        return "陽入" if stop else "陽去"
    if stop:
        return ""
    for mark, name in ((_GRAVE, "陽平"), (_HOOK, "陰上"), (_TILDE, "陽上")):
        if mark in d:
            return name
    return "陰平"


def middle_chinese(r: str) -> str:
    """Baxter's IPA row: a tone superscript ¹²³⁴ = 平 上 去 入."""
    m = re.search(r"([¹²³⁴])$", r or "")
    return {"¹": "平聲", "²": "上聲", "³": "去聲", "⁴": "入聲"}[m.group(1)] if m else ""


# MCPDict's Haikou table files the 33 tone under number 6 (陽去's slot) but
# names it 陽上, and it holds 去 and 入 characters more than 上 ones: no label.
_DOUBTFUL = {"海口": {"˧˧"}}


def baxter(r: str) -> str:
    """Baxter's Middle Chinese transcription: -X 上, -H 去, a stop final 入,
    else 平 (yep 入, xawX 上, xawH 去, tuwng 平)."""
    if not re.fullmatch(r"[a-zA-Z'+ɨæ]+", r or ""):
        return ""
    if r.endswith("X"):
        return "上聲"
    if r.endswith("H"):
        return "去聲"
    return "入聲" if r.endswith(("p", "t", "k")) else "平聲"


@lru_cache(None)
def _town(town: str) -> list[tuple[str, str]]:
    p = ROOT / "data" / "raw" / "mcpdict" / "tones.json"
    try:
        t = json.loads(p.read_text("utf-8"))[town]["聲調"]
    except (OSError, KeyError, ValueError):
        return []
    out = []
    for v in t.values():
        name = v[3]
        if len(name) == 1:
            name += "聲"
        chao = ak.contour_to_chao(v[0])
        if chao not in _DOUBTFUL.get(town, ()):
            out.append((chao, name))
    return out


def by_contour(ipa: str, town: str) -> str:
    """An IPA reading's Chao contour looked up in the town's table: used only
    when exactly one class has that contour (a stop final picks the entering
    one when two share it)."""
    if not _one_syllable(ipa):
        return ""
    m = _CHAO.search(ipa)
    if not m or m.end() != len(ipa):
        return ""
    names = {n for c, n in _town(town) if c == m.group(0)}
    if len(names) > 1:
        stop = bool(_STOP_IPA.search(ipa[:m.start()]))
        names = {n for n in names if ("入" in n) == stop}
    return names.pop() if len(names) == 1 else ""


def tone_class(col: str, raw: str, scheme: str | None = None) -> str:
    """The class of one reading in a column, from its raw (pre-display) form,
    or ""."""
    r = (raw or "").strip()
    if col == "Mandarin":
        return mandarin(r)
    if col == "Cantonese":
        return cantonese(r)
    if col == "Vietnamese":
        return vietnamese(r)
    if col == "Middle Chinese (Baxter)":
        return middle_chinese(r)
    if col == "Middle Chinese":
        return baxter(r)
    if col in CONTOUR_TOWN:
        return by_contour(r, CONTOUR_TOWN[col])
    if scheme in ("poj", "pfs", "buc"):
        return marked(r, scheme)
    if scheme in _NUMBERED:
        return numbered(r, scheme)
    return ""
