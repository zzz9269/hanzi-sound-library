"""Export the dataset as static JSON for the web app in ``web/``.

    python -m hanzihub.build_web            # → web/data/

The web app is a static PWA (GitHub Pages): no server, so everything the UI
shows per character is PRE-COMPUTED here with the same display logic the
Streamlit app uses at request time — Chao tone letters, ≈ English
approximations, Taiwanese Hokkien and Swatow Teochew selection, fanqie / MC-position breakdowns, the
mogher.com recording file for Teochew readings and the tâi-lô for ithuan.tw
Hokkien audio. The browser only fetches one small shard per lookup.

Layout of ``web/data/``::

    meta.json            columns, sections, labels, shard scheme, build info
    c/<hex>.json         {char: entry} for code points (cp >> 8) == hex
    p/<hex>.json         provenance rows {char: [[col, reading, source, conf]]}
    s/en/<a>.json        English word → [chars]          (first letter a–z)
    s/rd/<a>.json        reading key → [[char, colIdx]]   (first letter)
    s2t.json             simplified → traditional (single chars)
    poems.json, passages.json
    corr.json   Middle Chinese initial / rhyme → what it became, with counts
    n/<cp>>5>.json       Japanese names → reading, by first character
    recon.json  rhyme position → each scholar's reconstruction
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

from . import appkit as ak
from . import correspond, ja_names
from . import old_min, paths, reconstruct, singapore, southern_min, variants
from .sources import mcpdict, unihan_readings, wiktionary_zhpron
from .tone_class import tone_class

OUT = paths.ROOT / "web" / "data"

SINITIC = ["Mandarin", "Cantonese", "Hokkien", "Teochew", "Eastern Min (Fuzhou)",
           "Northern Min (Jian'ou)", "Hainanese (Haikou)", "Hakka", "Wu",
           "Hui (Shexian)", "Gan", "Xiang", "Jin"]
HIST = ["Old Chinese", "Old Chinese (Zhengzhang)", "Proto-Min", "Middle Chinese",
        "Middle Chinese (Baxter)", "Middle Chinese (position)", "Fanqie", "Tang"]
SINO = ["Japanese", "Japanese On", "Japanese Kun", "Okinawan", "Korean (Hangul)",
        "Korean (romanized)", "Vietnamese", "Zhuang"]

# label, native name, romanisation scheme shown under the label, audio kind
COLUMN_INFO = {
    "Mandarin": ("Mandarin", "普通話", "Pinyin", "tts:zh-CN"),
    "Cantonese": ("Cantonese", "粵語", "Jyutping", "tts:zh-HK"),
    "Hokkien": ("Taiwanese Hokkien", "臺語", "Pe̍h-ōe-jī", "ithuan"),
    singapore.COLUMN: ("Singaporean Hokkien", "福建話", "Pe̍h-ōe-jī", ""),
    "Teochew": ("Teochew (Swatow)", "潮州話 · 汕頭", "Peng'im", "mogher"),
    "Eastern Min (Fuzhou)": ("Fuzhou", "福州話", "Foochow Romanized", ""),
    "Northern Min (Jian'ou)": ("Jian'ou", "建甌話", "Kienning Colloquial", ""),
    "Hainanese (Haikou)": ("Hainanese", "海南話", "IPA · Haikou", ""),
    "Hakka": ("Hakka", "客家話", "Pha̍k-fa-sṳ", ""),
    "Wu": ("Wu", "吳語", "Wugniu · Shanghai", ""),
    "Hui (Shexian)": ("Hui", "徽語", "IPA · Shexian", ""),
    "Gan": ("Gan", "贛語", "Nanchang", ""),
    "Xiang": ("Xiang", "湘語", "Changsha", ""),
    "Jin": ("Jin", "晉語", "Taiyuan", ""),
    "Old Chinese": ("Old Chinese", "上古漢語", "Baxter–Sagart 2014", ""),
    "Old Chinese (Zhengzhang)": ("Old Chinese", "上古漢語", "Zhengzhang Shangfang", ""),
    "Proto-Min": ("Proto-Min", "原始閩語", "Norman's system", ""),
    southern_min.COLUMN: ("Proto-Southern-Min", "原始閩南語", "Kwok's system", ""),
    old_min.MANILA: ("Manila Hokkien, early 1600s", "馬尼拉閩南語", "IPA", ""),
    old_min.ZHANGPU: ("Zhangpu Hokkien, 1837", "漳浦話", "IPA", ""),
    old_min.FUZHOU: ("Fuzhou, c. 1600", "戚林八音", "IPA", ""),
    "Middle Chinese": ("Middle Chinese", "中古漢語", "Baxter transcription", ""),
    "Middle Chinese (Baxter)": ("Middle Chinese", "中古漢語", "IPA", ""),
    "Middle Chinese (position)": ("Rime position", "音韻地位", "initial · grade · rime · tone", ""),
    "Fanqie": ("Fanqie", "反切", "Guangyun spelling", ""),
    "Tang": ("Late Middle Chinese", "唐代", "Tang reading", ""),
    "Japanese": ("Japanese", "日本語", "kana", "tts:ja-JP"),
    "Japanese On": ("On'yomi", "音読み", "romaji", ""),
    "Japanese Kun": ("Kun'yomi", "訓読み", "romaji", ""),
    "Okinawan": ("Okinawan", "沖縄語", "kana", ""),
    "Korean (Hangul)": ("Korean", "한국어", "Hangul", "tts:ko-KR"),
    "Korean (romanized)": ("Korean", "한국어", "Yale", ""),
    "Vietnamese": ("Vietnamese", "Tiếng Việt", "Hán-Việt", "tts:vi-VN"),
    "Zhuang": ("Zhuang", "Vahcuengh", "Sawndip", ""),
}
# romanisation scheme for ≈ English / Chao conversion of Wiktionary readings
ROM_SCHEME = {**ak.ROM_SCHEME, "Cantonese": "jyutping"}
KEEP_NATIVE_TONES = {"Mandarin", "Cantonese"}      # pinyin / jyutping as written
TOKEN_SPLIT_COLS = {"Japanese", "Japanese On", "Japanese Kun", "Korean (Hangul)",
                    "Korean (romanized)", "Vietnamese"}
_HAN_NOTE = re.compile(r"\s*\([^)]*[㐀-鿿][^)]*\)")
_ALT_SPLIT = re.compile(r"\s*[|/]\s*")
_KANA = re.compile(r"[぀-ヿㇰ-ㇿ]")


def _strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").replace("≈", "").strip()


# --- Hokkien POJ → Tâi-lô (the spelling ithuan.tw's synthesiser reads) -----
_POJ_TONE_MARKS = "\u0300\u0301\u0302\u0304\u0306\u030c\u030d"
_POJ_RE = re.compile(r"[A-Za-z\u0300-\u036fⁿ-]+")


def is_poj(s: str) -> bool:
    """A POJ / Tâi-lô spelling (Latin letters, tone marks, ⁿ, o͘), not IPA."""
    return bool(s) and bool(_POJ_RE.fullmatch(unicodedata.normalize("NFD", s)))


def _tailo_syllable(syl: str) -> str:
    nfd = unicodedata.normalize("NFD", syl)
    nfd = re.sub(r"([oO])([\u0300-\u0357\u0359-\u036f]*)\u0358", r"\1\2o", nfd)   # o͘ → oo
    tone = next((c for c in nfd if c in _POJ_TONE_MARKS), "")
    t = "".join(c for c in nfd if not unicodedata.combining(c))
    t = t.replace("ⁿ", "nn")
    for a, b in (("chh", "tsh"), ("Chh", "Tsh"), ("ch", "ts"), ("Ch", "Ts"),
                 ("oa", "ua"), ("oe", "ue"), ("eng", "ing"), ("ek", "ik")):
        t = t.replace(a, b)
    if not tone:
        return unicodedata.normalize("NFC", t)
    # Tâi-lô puts the mark on a, else the first o of oo, else e / o, else
    # the second of iu / ui, else the lone i / u, else syllabic m / n(g)
    low = t.lower()
    vowels = [i for i, c in enumerate(low) if c in "aeiou"]
    if "a" in low:
        at = low.index("a")
    elif "oo" in low:
        at = low.index("oo")
    elif any(c in low for c in "eo"):
        at = min(low.index(c) for c in "eo" if c in low)
    elif vowels:
        at = vowels[-1]
    else:
        at = next((i for i, c in enumerate(low) if c in "mn"), 0)
    return unicodedata.normalize("NFC", t[:at + 1] + tone + t[at + 1:])


def poj_to_tailo(s: str) -> str:
    """POJ (``góa``, ``ngó͘``, ``thiⁿ``, ``chhiū``) → Tâi-lô (``guá``,
    ``ngóo``, ``thinn``, ``tshiū``), tone mark moved to where Tâi-lô puts it."""
    s = unicodedata.normalize("NFC", s or "")
    return "-".join(_tailo_syllable(x) for x in s.split("-"))


_YUE_INITIALS = [("t͡sʰ", "c"), ("t͡s", "z"), ("kʷʰ", "kw"), ("kʷ", "gw"), ("pʰ", "p"),
                 ("tʰ", "t"), ("kʰ", "k"), ("p", "b"), ("t", "d"), ("k", "g"), ("ŋ", "ng"),
                 ("m", "m"), ("n", "n"), ("l", "l"), ("f", "f"), ("h", "h"), ("s", "s"),
                 ("j", "j"), ("w", "w")]
_YUE_RHYME = [("aː", "aa"), ("ɛː", "e"), ("iː", "i"), ("ɔː", "o"), ("uː", "u"), ("œː", "oe"),
              ("yː", "yu"), ("ɐ", "a"), ("ɪ", "i"), ("ʊ", "u"), ("ɵ", "eo"), ("i̯", "i"),
              ("u̯", "u"), ("y̯", "i"), ("ŋ", "ng")]
_YUE_TONE = {"˥": 1, "˥˥": 1, "˥˧": 1, "˧˥": 2, "˧": 3, "˧˧": 3, "˨˩": 4, "˩": 4, "˩˩": 4,
             "˩˧": 5, "˨˧": 5, "˨": 6, "˨˨": 6}


def yue_ipa_to_jyutping(ipa: str) -> str:
    """Guangzhou IPA syllable ('hɔːŋ˨˩', 't͡sʰœːŋ˧˥') -> Jyutping ('hong4',
    'coeng2'); "" when it isn't a clean single syllable."""
    m = re.fullmatch(r"([^˥˦˧˨˩]+)([˥˦˧˨˩]+)", (ipa or "").strip().replace("̚", ""))
    if not m or m.group(2) not in _YUE_TONE:
        return ""
    seg, tone = m.group(1), _YUE_TONE[m.group(2)]
    if seg in ("ŋ̩", "m̩"):
        return ("ng" if seg == "ŋ̩" else "m") + str(tone)
    ini = ""
    for a, b in _YUE_INITIALS:
        if seg.startswith(a) and len(seg) > len(a):
            ini, seg = b, seg[len(a):]
            break
    for a, b in _YUE_RHYME:
        seg = seg.replace(a, b)
    if not re.fullmatch(r"(aa|a|e|i|o|u|oe|eo|yu)(i|u)?(m|n|ng|p|t|k)?", seg):
        return ""
    if seg[-1] in "ptk" and tone not in (1, 3, 6):
        return ""
    return f"{ini}{seg}{tone}"


# --- Min: Taiwanese Hokkien and Swatow (Shantou) Teochew --------------------
# Wiktionary's zh-pron tags Min readings by place: Hokkien ``mn=`` groups are
# ``codes:reading`` (tw = Taiwan general, tp Taipei, kh Kaohsiung …; xm Xiamen,
# qz Quanzhou, zz Zhangzhou …), and the Teochew ``mn-t_note`` says which
# readings are Chaozhou-city-only, Chaoyang-only and so on. Both notes also say
# which readings are vernacular (白) and which literary (文).
TW_CODES = {"tp", "kh", "tn", "tc", "yl", "hc"}          # major Taiwanese cities
TW_PLACES = ("taiwan", "taipei", "kaohsiung", "tainan", "taichung", "yilan", "hsinchu")
TEO_PLACES = ("chaozhou", "shantou", "swatow", "jieyang", "chenghai", "chaoyang", "puning",
              "huilai", "raoping", "chao'an", "chaoan", "nan'ao", "nanao", "haimen", "dahao",
              "pontianak", "bangkok", "singapore", "malaysia", "thailand", "kuching")
HOK_PLACES = ("xiamen", "amoy", "quanzhou", "zhangzhou", "jinjiang", "penang", "manila",
              "philippines", "medan", "lukang", "sanxia", "kinmen", "magong", "zhangpu")
SWATOW = ("shantou", "swatow")
_DASH = r"\s[-–—]\s"


def _split_top(s: str, sep: str = ";") -> list[str]:
    parts, depth, cur = [], 0, []
    for c in s:
        depth += c in "([{"
        depth -= c in ")]}" and depth > 0
        if c == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def min_note_info(note: str, home: tuple[str, ...]) -> dict[str, dict]:
    """``{reading: {"k": "v"|"l"|"", "places": set, "rare": bool}}`` from a
    zh-pron Min note such as ``"tin1 - vernacular; tiêng1/tiang1 - literary
    (tiêng1 - Chaozhou)"``. ``home`` are the place names this app reads for:
    a line scoped to other places (``"Xiamen, Quanzhou: koe - vernacular; ke
    - literary"``) doesn't label readings. ``rare`` marks readings the note
    limits to one word (地 ``tī - … only used in 土地公``)."""
    info: dict[str, dict] = {}
    if not note:
        return info

    def places(text: str) -> set:
        low = text.lower()
        return {p for p in TEO_PLACES + TW_PLACES + HOK_PLACES if p in low}

    note = unicodedata.normalize("NFC", note)
    for line in re.split(r"\n|<br\s*/?>", note):
        rare_line = bool(re.search(r"\bonly (?:used )?in\b", line))
        line = re.sub(r"\{\{[^{}]*\}\}", "", line)
        # a leading "Place, Place:" scopes the line to those places
        scope = re.match(r"^\s*([A-Z][A-Za-z' ]*(?:,\s*[A-Z][A-Za-z' ]*)*):", line)
        use_labels = True
        if scope:
            if places(scope.group(1)):
                use_labels = any(h in scope.group(1).lower() for h in home)
            line = line[scope.end():]                 # ("Other readings:" scopes nothing)
        _note_clauses(line, home, use_labels, rare_line, places, info)
    return info


def _note_clauses(note, home, use_labels, rare_line, places, info):
    for clause in _split_top(note, ";"):
        m = re.match(rf"(.+?){_DASH}(.*)$", clause, re.S)
        if not m:
            continue
        left, right = m.group(1).rsplit(":", 1)[-1], m.group(2)
        subs = re.findall(rf"\(([^()]*?){_DASH}([^()]*)\)", right)
        top = re.sub(rf"\([^()]*?{_DASH}[^()]*\)", "", right)
        # "vernacular (Xiamen, Zhangzhou), literary (Quanzhou, Taiwan)": the
        # stratum differs by place, so take the one naming a home place
        segs = [("l" if s.lower() == "literary" else "v", places(p or ""))
                for s, p in re.findall(r"(vernacular|colloquial|literary)\s*(?:\(([^()]*)\))?",
                                       top, re.I)]
        k = ""
        if len(segs) == 1:
            k = segs[0][0]
        elif segs:
            k = next((s for s, ps in segs if ps & set(home)),
                     next((s for s, ps in segs if not ps), ""))
        rare = rare_line and bool(re.search(r"\bonly (?:used )?in\b", clause))
        for r in (x.strip() for x in re.split(r"[/,]", left)):
            if r:
                d = info.setdefault(r, {"k": "", "places": set(), "rare": False})
                if use_labels and k:
                    d["k"] = k
                d["places"] |= places(top)
                d["rare"] |= rare
        for sub_left, sub_right in subs:
            for r in (x.strip() for x in re.split(r"[/,]", sub_left)):
                if r:
                    info.setdefault(r, {"k": "", "places": set(), "rare": False})["places"] |= places(sub_right)


def _min_groups(val: str):
    """``[(codes, reading)]`` from a zh-pron Min value (``tw,kh:kiâⁿ/hêng``)."""
    out = []
    for g in (val or "").split("/"):
        g = g.strip()
        if not g:
            continue
        codes, rd = (g.split(":", 1) if ":" in g else ("", g))
        codes = {c.strip() for c in codes.split(",") if c.strip()}
        for r in ([rd] if codes else rd.split(",")):
            r = unicodedata.normalize("NFC", r.split(">")[0].strip())
            if r and "=" not in r and not _HAN_CHAR.search(r):
                out.append((codes, r))
    return out


def taiwanese_readings(min_raw: list[dict]) -> list[tuple[str, str]]:
    """Taiwanese Hokkien readings ``[(poj, "v"|"l"|"")]`` from the raw Min
    parameters of every zh-pron on a page: readings tagged for Taiwan (or
    untagged, i.e. general), most widely used first, vernacular before
    literary as Wiktionary orders them. ``[]`` when none apply to Taiwan."""
    found = []                           # (reading, label, score, order, wide)
    for ti, t in enumerate(min_raw or []):
        info = min_note_info(t.get("mn_note", ""), TW_PLACES)
        groups = _min_groups(t.get("mn", ""))
        mixed = any(codes for codes, _ in groups)
        for codes, r in groups:
            # untagged = general; but an untagged reading listed beside
            # place-tagged ones (你 …/lú/ní) is not the main one, and one in
            # a later etymology (王 ōng "to rule", 樂 ngāu) yields to the main
            # etymology's Taiwanese reading
            score = ((3 if mixed else 6 if ti == 0 else 4) if not codes
                     else (5 if "tw" in codes else 0) + len(codes & TW_CODES))
            if info.get(r, {}).get("rare"):
                score = min(score, 1)
            # heard across Taiwan by name: untagged alone, or 3+ cities listed
            wide = (not codes and not mixed) or len(codes & TW_CODES) >= 3
            if score > 0 and r not in (x[0] for x in found):
                found.append((r, info.get(r, {}).get("k", ""), score, len(found), wide))
    # Wiktionary's order, grouped by label; readings heard in only one or two
    # Taiwanese cities (你 Taipei lú, Hsinchu lír) come last. When the main
    # etymology is literary in Taiwan, an everyday reading Wiktionary lists
    # for city after city leads instead (食 chia̍h before si̍t), but not a
    # Min-only word merely tagged "Taiwan" (地 tè, an alternative form of 塊).
    groups = list(dict.fromkeys([x[1] for x in found if x[2] >= 3]
                                + [x[1] for x in found]))
    if len(groups) > 1 and groups[0] == "l":
        nxt = next((x for x in found if x[1] == groups[1] and x[2] >= 3), None)
        if nxt and nxt[4]:
            groups[0], groups[1] = groups[1], groups[0]
    found.sort(key=lambda x: (x[2] < 3, groups.index(x[1]), -x[2], x[3]))
    return [(x[0], x[1]) for x in found]


def swatow_readings(min_raw: list[dict]) -> list[tuple[str, str]]:
    """Swatow (Shantou) Teochew readings ``[(pengim, "v"|"l"|"")]``: drops the
    readings Wiktionary's note limits to other places (Chaozhou city's
    -iêng/-uêng, Chaoyang's -u for -e …). Falls back to every reading when
    the note would leave none.

    Teochew readings are rarely labelled, so the zh-pron holding the leading
    Taiwanese reading goes first: each zh-pron is one etymology or stratum
    across Min, so 食's chia̍h sits with ziah8 and 人's lâng with nang5, and
    the everyday reading leads in Teochew too."""
    raw = list(min_raw or [])
    tw = taiwanese_readings(raw)
    if tw:
        lead = next((i for i, t in enumerate(raw)
                     if any(r == tw[0][0] for _, r in _min_groups(t.get("mn", "")))), 0)
        raw.insert(0, raw.pop(lead))
    every, kept = [], []
    for t in raw:
        info = min_note_info(t.get("mn-t_note", ""), SWATOW)
        for _, r in _min_groups(t.get("mn-t", "")):
            if r in (x[0] for x in every):
                continue
            d = info.get(r, {"k": "", "places": set(), "rare": False})
            every.append((r, d["k"]))
            if not d["places"] or any(p in d["places"] for p in SWATOW):
                kept.append((r, d["k"]))
    return kept or every


# Shantou dialect-survey IPA → Peng'im, for characters Wiktionary lacks
_TEO_INITIALS = [("t͡ɕʰ", "c"), ("tɕʰ", "c"), ("t͡ɕ", "z"), ("tɕ", "z"), ("d͡ʑ", "r"), ("dʑ", "r"),
                 ("ɕ", "s"), ("ᵐb", "bh"), ("ᵑg", "gh"),
                 ("t͡sʰ", "c"), ("tsʰ", "c"), ("t͡s", "z"), ("ts", "z"), ("d͡z", "r"),
                 ("dz", "r"), ("pʰ", "p"), ("tʰ", "t"), ("kʰ", "k"), ("p", "b"), ("t", "d"),
                 ("k", "g"), ("b", "bh"), ("g", "gh"), ("ŋ", "ng"), ("m", "m"), ("n", "n"),
                 ("l", "l"), ("s", "s"), ("z", "r"), ("h", "h")]
_TEO_TONES_OPEN = {"˧": 1, "˧˧": 1, "˥˨": 2, "˥˧": 2, "˥˧˨": 2, "˨˩˧": 3, "˨˩˨": 3, "˨˩˧˨": 3,
                   "˥": 5, "˥˥": 5, "˧˥": 6, "˨˥": 6, "˩": 7, "˩˩": 7, "˨˩": 7, "˨˨": 7, "˨": 7}
_TEO_TONES_CHECKED = {"˨": 4, "˧˨": 4, "˨˩": 4, "˩": 4, "˧": 4,
                      "˦": 8, "˥": 8, "˥˦": 8, "˦˥": 8}


def shantou_ipa_to_pengim(ipa: str) -> str:
    """Shantou IPA syllable (``kʰɯ˨˩˧``, ``tʰĩ˧˧``, ``poiʔ˨``) → Peng'im
    (``ke3``, ``tin1``, ``boih4``); ``""`` if it doesn't parse cleanly."""
    m = re.fullmatch(r"([^˥˦˧˨˩]+)([˥˦˧˨˩]+)", unicodedata.normalize("NFD", (ipa or "").strip())
                     .replace("̚", "").replace("͡", "͡"))
    if not m:
        return ""
    seg, contour = unicodedata.normalize("NFC", m.group(1)).replace("ɡ", "g"), m.group(2)
    nasal = "̃" in unicodedata.normalize("NFD", seg)
    seg = unicodedata.normalize("NFC", unicodedata.normalize("NFD", seg).replace("̃", ""))
    seg = seg.replace("̩", "").replace("̍", "")        # syllabic marks
    if seg in ("m", "ŋ"):
        ini, rime = "", seg
    else:
        ini = ""
        for a, b in _TEO_INITIALS:
            if seg.startswith(a) and len(seg) > len(a):
                ini, seg = b, seg[len(a):]
                break
        rime = seg
    coda = ""
    for a, b in (("ŋ", "ng"), ("m", "m"), ("p", "b"), ("k", "g"), ("ʔ", "h")):
        if rime.endswith(a) and len(rime) > len(a):
            rime, coda = rime[:-len(a)], b
            break
    rime = rime.replace("ɯ", "E").replace("e", "ê").replace("E", "e").replace("au", "ao")
    if rime in ("m", "ŋ"):
        rime = "ng" if rime == "ŋ" else "m"
    if not re.fullmatch(r"(i|u)?(a|o|ê|e|i|u)(i|o|u)?", rime) and rime not in ("m", "ng"):
        return ""
    checked = coda in ("b", "g", "h")
    tone = (_TEO_TONES_CHECKED if checked else _TEO_TONES_OPEN).get(contour)
    if not tone:
        return ""
    return f"{ini}{rime}{'n' if nasal and not coda else ''}{coda}{tone}"


# Taipei dialect-survey IPA → POJ, for characters Wiktionary gives no Hokkien for
_POJ_INITIALS = [("tsʰ", "chh"), ("ts", "ch"), ("dz", "j"), ("pʰ", "ph"), ("tʰ", "th"), ("kʰ", "kh"), ("ŋ", "ng"),
                 *((c, c) for c in "pbmtnlskh"), ("g", "g")]
_POJ_RIMES = {"ien": "ian", "iet": "iat", "iɛn": "ian", "iɛt": "iat", "iɪŋ": "eng", "iɪk": "ek", "iŋ": "eng", "ik": "ek", "ue": "oe", "ua": "oa", "uai": "oai",
              "uan": "oan", "uat": "oat", "uaŋ": "oang"}
_TAIPEI_TONES = {("˦˦", 0): "", ("˥˧", 0): "\u0301", ("˩˩", 0): "\u0300", ("˨˦", 0): "\u0302",
                 ("˧˧", 0): "\u0304", ("˧˨", 1): "", ("˦", 1): "\u030d"}


# The survey's reading under these is another word's: 朮 phòe is "wood shavings"
# (柿), not the herb
SURVEY_OTHER_WORD = {"朮", "諏"}


def taipei_ipa_to_poj(ipa: str) -> str:
    """Taipei survey IPA syllable (``tsʰiũ˨˦``, ``tʰan˩˩``, ``tioʔ˦``) → POJ
    (``chhiûⁿ``, ``thàn``, ``tio̍h``); ``""`` if it doesn't parse cleanly."""
    m = re.fullmatch(r"([^˥˦˧˨˩]+)([˥˦˧˨˩]+)", unicodedata.normalize("NFD", (ipa or "").strip()).replace("ɡ", "g"))
    if not m:
        return ""
    nasal = "\u0303" in m[1]
    seg = re.sub("[\u0303\u0329\u030d\u0361\u031a]", "", m[1])     # nasal, syllabic, tie, unreleased
    ini = ""
    for a, b in _POJ_INITIALS:
        if seg.startswith(a) and len(seg) > len(a) and seg[len(a):] != "ʔ":
            ini, seg = b, seg[len(a):]
            break
    stop = "ʔ" if seg.endswith("ʔ") else ""
    seg = seg[:-1] if stop else seg
    checked = int(bool(stop) or seg[-1:] in ("p", "t", "k"))
    tone = _TAIPEI_TONES.get((m[2], checked))
    if tone is None or not re.fullmatch(r"[iu]?[aeiouɔɛɪ][iu]?[mnŋptk]?|[mŋ]", seg):
        return ""
    if stop and seg in _POJ_RIMES or not stop:
        seg = _POJ_RIMES.get(seg, seg)
    if re.search("[ɛɪ]", seg):
        return ""
    if nasal:                               # b, l and g are m, n and ng before a nasal vowel
        ini = {"b": "m", "l": "n", "g": "ng"}.get(ini, ini)
    seg = seg.replace("ŋ", "ng")
    marked = nasal and ini not in ("m", "n", "ng")          # hòⁿ, but ngó͘
    if seg.endswith("ɔ"):
        seg = seg[:-1] + ("o" if marked else "o\u0358")
    seg = seg.replace("ɔ", "o")
    # POJ marks the a, else the o or e, else the u of iu / ui
    at = next((seg.index(v) for v in ("a", "e", "o") if v in seg), None)
    if seg.startswith("oa") or seg.startswith("oe"):
        at = 1 if len(seg) > 2 else 0 if not checked else 1
    if at is None:
        at = seg.index("u") if "u" in seg else 0
    out = ini + seg[:at + 1] + tone + seg[at + 1:]
    if stop:
        out += "h"
    return unicodedata.normalize("NFC", out + ("ⁿ" if marked else ""))


def xlsx_to_pengim(r: str) -> str:
    """The Teochew spreadsheet's spelling → Peng'im where it is unambiguous:
    it writes ``e`` for ê and ``au`` for ao (it also writes ``u`` for the ɯ
    vowel, which can't be told apart from u, so that stays)."""
    r = (r or "").strip()
    if not re.fullmatch(r"[a-z]+[1-8]", r):
        return ""
    return r.replace("e", "ê").replace("au", "ao")


def _drop_chaozhou_doublets(xs: list[str], pat: str, repl: str) -> list[str]:
    """Drop Chaozhou-city -iêng/-uêng (IPA -ieŋ/-ueŋ) forms when the Swatow
    -iang/-uang counterpart is also listed (the survey data mixes both)."""
    return [x for x in xs if not (re.search(pat, x) and re.sub(pat, repl, x) in xs)]


def min_column(col, zh, bucket, ds_roms, wikt_roms):
    """Readings for Hokkien (Taiwanese) or Teochew (Swatow):
    ``(picked, local_ipa, unverified)`` where ``picked`` is
    ``[(reading, ml, "v"|"l"|"")]`` or ``None`` to keep the generic readings,
    and ``local_ipa`` the Taipei / Shantou survey IPA for the IPA line."""
    raw = (zh or {}).get("_min") or []
    if col == "Hokkien":
        loc = [a for a in _alts(bucket.get("dial:Min-Taipei", "")) if ak.has_ipa(a)]
        picked = [(r, False, k) for r, k in taiwanese_readings(raw)]
        # nothing recorded: the Taipei survey, spelled in POJ
        if not picked and all(ml for _, ml in wikt_roms):
            poj = [taipei_ipa_to_poj(a) for a in loc]
            if not loc:                     # other recorded IPA, if all of it is in that notation
                poj = [taipei_ipa_to_poj(_HAN_NOTE.sub("", a)) for a in _alts(bucket.get("Hokkien", ""))
                       if ak.has_ipa(a) and not a.endswith("[ML]")]
                poj = poj if all(poj) else []
            picked = [(c, False, "") for c in dict.fromkeys(poj) if c]
        return picked or None, list(dict.fromkeys(loc)), False
    loc = [a for a in _alts(bucket.get("dial:Min-Shantou", "")) if ak.has_ipa(a)]
    loc = _drop_chaozhou_doublets(list(dict.fromkeys(loc)), r"([iu])e(ŋ|k)", r"\1a\2")
    picked = swatow_readings(raw)
    if picked:
        return [(r, False, k) for r, k in picked], loc, False
    conv = [c for c in dict.fromkeys(shantou_ipa_to_pengim(a) for a in loc) if c]
    conv = _drop_chaozhou_doublets(conv, r"([iu])ê(ng|g)", r"\1a\2")
    if conv:
        return [(c, False, "") for c in conv], loc, False
    xl = [(xlsx_to_pengim(r), ml, "") for r, ml in ds_roms if xlsx_to_pengim(r)]
    return (xl, loc, True) if xl else ([], loc, False)


# Teochew syllables that exist in Chaozhou city, where mogher.com's recordings
# come from. Swatow -iang/-uang/-iag/-uag often stand where Chaozhou says
# -iêng/-uêng/-iêg/-uêg (天 tiang1 ~ tiêng1, 關 guang1 ~ guêng1), and mogher
# has no file for those, so such readings get no play button rather than a
# silent one. ``None`` = unknown, don't filter.
CZ_SYLLABLES: set | None = None
# Chaozhou dialect-survey tone contours → the Shantou ones shantou_ipa_to_pengim
# reads (checked against Wiktionary's Peng'im: 97-99% per tone)
_CZ_TONE = {"˧˧˨": "˧", "˥˨": "˥˨", "˨˩˧": "˨˩˧", "˨": "˨", "˥˥˦": "˥", "˨˥": "˧˥",
            "˨˩": "˩", "˥˦": "˦"}
_CZ_VOWEL = str.maketrans({"ə": "ɯ", "ɛ": "e", "ɜ": "e"})


def chaozhou_pengim(ipa: str) -> str:
    """Chaozhou survey IPA (``tʰieŋ˧˧˨``, ``tsə˧˧˨``) → Peng'im (``tiêng1``,
    ``ze1``); ``""`` if it doesn't parse."""
    m = re.fullmatch(r"(.+?)([˥˦˧˨˩]+)", (ipa or "").strip())
    if not m or m.group(2) not in _CZ_TONE:
        return ""
    return shantou_ipa_to_pengim(m.group(1).translate(_CZ_VOWEL) + _CZ_TONE[m.group(2)])


def chaozhou_syllables(data: dict) -> set:
    return {p for bucket in data.values()
            for a in _alts(bucket.get("dial:Min-Chaozhou", ""))
            if (p := chaozhou_pengim(a))}


# Per-syllable recordings hosted with the app (web/audio/):
#   cmn/  Mandarin, hugolpz/audio-cmn "syllabs v.2" (speaker Chen Wang, CC BY-SA)
#   vie/  Vietnamese, Lingua Libre recordings by a Hanoi speaker
#         ("Penn Zero MSSJ", CC0, via Wikimedia Commons).
#         Southern-speaker recordings are left out: the readings are Northern.
# See web/audio/CREDITS.md. A syllable with no recording gets no key.
AUDIO_DIR = Path(__file__).resolve().parent.parent / "web" / "audio"
_TONE_MARK = {"\u0304": "1", "\u0301": "2", "\u030C": "3", "\u0300": "4"}


def _audio_files(sub: str) -> set:
    d = AUDIO_DIR / sub
    return {f.name for f in d.iterdir()} if d.is_dir() else set()


CMN_FILES = _audio_files("cmn")


# Teochew file names are spelt from the Peng'im (ak.pengim_to_mogher_file),
# and about one in eight spellings has no recording on mogher.com (梁 nion5 →
# nio~5.mp3). data/raw/mogher_files.json lists the names mogher answered for
# (checked one by one, slowly): a reading whose file isn't listed gets no play
# button. ``None`` = list missing, don't filter.
def _mogher_files() -> set | None:
    p = Path(__file__).resolve().parent.parent / "data" / "raw" / "mogher_files.json"
    try:
        return set(json.loads(p.read_text("utf-8"))["files"])
    except (OSError, ValueError, KeyError):
        return None


MOGHER_FILES = _mogher_files()
VIE_FILES = _audio_files("vie")


def pinyin_numbered(py: str) -> str:
    """xíng → xing2, lǜ → lv4. "" for the neutral tone (no recording exists)
    or anything that is not one plain pinyin syllable."""
    s = unicodedata.normalize("NFD", py.strip().lower())
    tone = ""
    for m, t in _TONE_MARK.items():
        if m in s:
            tone = t
            s = s.replace(m, "")
    s = s.replace("u\u0308", "v").replace("\u0308", "")
    s = unicodedata.normalize("NFC", s).replace("ê", "e")
    return s + tone if tone and re.fullmatch(r"[a-z]+", s) else ""


def vie_file(syl: str) -> str:
    """The recording's file name for one Vietnamese syllable."""
    s = unicodedata.normalize("NFC", syl.strip().lower())
    return f"{s}.mp3" if re.fullmatch(r"[a-zà-ỹđ]+", s) else ""


def _audio_key(col: str, rom: str) -> str:
    if col == "Mandarin":
        n = pinyin_numbered(rom)
        return f"c:{n}" if n and f"cmn-{n}.mp3" in CMN_FILES else ""
    if col == "Vietnamese":
        f = vie_file(rom)
        return f"v:{f}" if f and f in VIE_FILES else ""
    if col == "Teochew" and re.fullmatch(r"[a-zê]+\d", rom):
        if CZ_SYLLABLES and re.search(r"[iu]a(ng|g)\d$", rom) and rom not in CZ_SYLLABLES:
            return ""
        f = ak.pengim_to_mogher_file(rom)
        if f and MOGHER_FILES is not None and f not in MOGHER_FILES:
            return ""
        return f"m:{f}" if f else ""
    if col == "Hokkien" and is_poj(rom):          # (ak.has_ipa counts ⁿ as IPA)
        return "h:" + poj_to_tailo(rom)
    return ""


def _reading(t, e="", ml=False, a="", k="", q=False, c=""):
    """One reading for the app: t display text, e ≈English, m machine-
    predicted, a audio key, k "v" vernacular / "l" literary, q unverified,
    c tone class (陰平 … 陽入, see tone_class)."""
    r = {"t": t}
    if e:
        r["e"] = e
    if ml:
        r["m"] = 1
    if a:
        r["a"] = a
    if k:
        r["k"] = k
    if q:
        r["q"] = 1
    if c:
        r["c"] = c
    return r


def _ipa_en(col, alt):
    if col == "Old Chinese":
        return ak.baxter_sagart_approx(alt)
    if col == "Proto-Min":      # Norman's notation, respelled by web/js/notation.js
        return ""
    if col in ak.IPA_APPROX_COLS or col.startswith("dial:") or ak.has_ipa(alt):
        return ak.ipa_to_english(ak.tones_to_chao(alt, None if col.startswith("dial:") else col))
    return ""


def _alts(val):
    return [a.strip() for a in _ALT_SPLIT.split((val or "").strip()) if a.strip()]


# The Middle Chinese rows, lined up on the Guangyun (mc_align): set in build()
MC_SLOTS: dict | None = None
MC_COLS = ("Middle Chinese", "Middle Chinese (Baxter)", "Middle Chinese (position)", "Fanqie")
MAX_FANQIE_LINES = 8


def _mc_alts(col, mca, val):
    """A Middle Chinese row in Guangyun order, then what fits no entry."""
    slots = mca["slots"]
    if col == "Middle Chinese":
        first = [s["bax"] for s in slots if s["bax"]] + mca["bax_left"]
    elif col == "Middle Chinese (Baxter)":
        first = [s["ipa"] for s in slots if s["ipa"]] + mca["ipa_left"]
    elif col == "Middle Chinese (position)":
        first = [s["pos"] for s in slots] + _alts(val)
    else:
        # Unihan's copy may use a variant (樂 五敎 for 五教): one heading each
        own = [p for s in slots for p in ak.parse_fanqie_pairs(s["fq"])]
        folded = {ak.t2s_text(p) for p in own}
        first = own + [p for p in ak.parse_fanqie_pairs(val)
                       if p in own or ak.t2s_text(p) not in folded]
    return list(dict.fromkeys(first))


def _fanqie_line(pair, pos, targets, data):
    """How fanqie ``pair`` spells the reading at Guangyun position ``pos``
    (or, with no position, one of ``targets``)."""
    from . import mc_align
    if pos:
        up, lo = _speller(pair[0], pos, True, data), _speller(pair[1], pos, False, data)
    else:
        up = mc_align.agreed(_alts(data.get(pair[0], {}).get("Middle Chinese", "")), True)
        lo = mc_align.agreed(_alts(data.get(pair[1], {}).get("Middle Chinese", "")), False)
    info = ak.fanqie_explain(pair, up, lo, "|".join(targets))
    if not info:
        return None
    line = {"u": info["upper"], "l": info["lower"], "i": info["initial"], "f": info["final"],
            "tone": info["tone"], "c": info["composed"], "ok": 1 if info["matches"] else 0}
    if not info["matches"]:
        initial = "" if info["initial"] == "∅" else info["initial"]
        mark = {"上 rising": "X", "去 departing": "H"}.get(info["tone"], "")
        for t in targets:
            why = mc_align.respell(initial, info["final"], mark, t, pair[0], pair[1], up, lo)
            if why:
                line.update(c=t, ok=1, why=why)
                break
        else:
            if not pos:
                return None      # can't tell which reading it spells
            if targets:
                line["t"] = targets[0]
    return line


def _speller(c, pos, upper, data):
    """The reading of fanqie speller ``c`` that spells position ``pos``."""
    from . import mc_align
    sl = (MC_SLOTS or {}).get(c)
    if sl:
        return mc_align.speller_reading(sl["slots"], sl["bax_left"], pos, upper)
    return mc_align.speller_reading([], _alts(data.get(c, {}).get("Middle Chinese", "")), pos, upper)


MAX_ROMS = 6
CHANGED_TONE = re.compile(r"[a-z]+\d-\d")   # Jyutping 變音: jip6-2


PROTO_SM = southern_min.forms()     # build() adds the worked-out ones
MIN_HISTORY = [southern_min.COLUMN, *old_min.COLUMNS]
SINGAPORE = singapore.load()


def singapore_readings(ch: str) -> list[dict]:
    """The Singaporean Hokkien row: ``s`` marks a reading not recorded for
    Singapore ("g" general Hokkien, "f" worked out), ``w`` is the word a
    reading is recorded in."""
    out = []
    for t, kind, word, k in SINGAPORE["chars"].get(ch, []):
        r = _reading(t, ak.romanization_to_english(t, "poj-sg"), k=k, c=tone_class("Hokkien", t, "poj"))
        if kind:
            r["s"] = kind
        if word:
            r["w"] = word
        out.append(r)
    return out


def build_entry(ch, bucket, zh, meta, rank, data, colidx, proto_min, uh=None):
    e = {}
    if bucket.get("Definition"):
        e["d"] = bucket["Definition"]
    m = meta.get(ch, {})
    k = [m.get("strokes") or 0, m.get("radical") or 0, rank or 0]
    if any(k):
        e["k"] = k
    if ch in SURVEY_OTHER_WORD:
        bucket = {k: x for k, x in bucket.items() if k not in ("Hokkien", "dial:Min-Taipei")}
    v, ipa, notes, wik = {}, {}, {}, {}
    for col in SINITIC:
        val, rom_w = bucket.get(col, ""), (zh or {}).get(col, "")
        roms, ipas, ipa_raw = [], [], []
        for alt in _alts(val):
            ml = alt.endswith("[ML]")
            a = _HAN_NOTE.sub("", alt.removesuffix("[ML]")).strip()
            if not a:
                continue
            if ak.has_ipa(a):
                chao = ak.tones_to_chao(a, col)
                ipas.append(_reading(chao, _ipa_en(col, a), ml, c=tone_class(col, chao)))
                ipa_raw.append((a, ml))
            else:
                roms.append((a, ml))
        scheme = ROM_SCHEME.get(col)
        ds_roms = list(roms)                     # the dataset's own (pre-Wiktionary)
        if rom_w and col == "Hakka":       # Sixian Pha̍k-fa-sṳ only (see appkit.is_pfs)
            rom_w = " / ".join(r for r in re.split(r"\s*[/,]\s*", rom_w) if ak.is_pfs(r.strip()))
        if rom_w:
            roms = [(r.strip(), False) for r in rom_w.split(" / ") if r.strip()]
            # Cantonese changed tones (變音, "jip6-2") are word-bound: Wiktionary's
            # zh-pron lists them without saying which words, so a bare
            # "jip6-2" chip reads like a second pronunciation. Leave them out.
            roms = [(r, ml) for r, ml in roms if not CHANGED_TONE.fullmatch(r)] or roms
            wik[colidx[col]] = 1
        # every reading, not just the main one: the dataset keeps a single
        # pinyin/jyutping per character (長 had zhǎng but not cháng)
        extra = []
        if col == "Mandarin" and uh:
            extra = [(r, False) for r in uh[0]]
        elif col == "Cantonese":
            extra = [(yue_ipa_to_jyutping(a), ml) for a, ml in ipa_raw]
            extra += [(r, False) for r in (uh[1] if uh else [])]
        have = {r for r, _ in roms}
        for r, ml in extra:
            if r and r not in have and len(roms) < MAX_ROMS:
                roms.append((r, ml))
                have.add(r)
        if col == "Mandarin" and uh and uh[0] and uh[0][0] in have:
            # kMandarin is Unihan's "most customary" reading: lead with it
            # (Wiktionary lists 的 as dì, dí, de, dī)
            roms.sort(key=lambda x: x[0] != uh[0][0])
        labels, unverified = {}, False
        if col in ("Hokkien", "Teochew"):
            picked, loc_ipa, unverified = min_column(col, zh, bucket, ds_roms, roms)
            if col == "Hokkien" and picked and not taiwanese_readings((zh or {}).get("_min") or []):
                e["hs"] = 1                 # from the survey: variants.fill reads and drops this
            if picked is not None:
                roms = [(r, ml) for r, ml, _ in picked]
                labels = {r: k for r, _, k in picked if k}
            if loc_ipa:
                ipas = [_reading(ak.tones_to_chao(a, col), _ipa_en(col, a),
                                 c=tone_class(col, ak.tones_to_chao(a, col))) for a in loc_ipa]
        # alternatives packed into one value: "hàng/hèn", Wu "chia˨˧,chi˨˧",
        # Hakka "sái, chhí" (a space inside a part is a word, kept whole)
        roms = [(part, ml) for r, ml in roms
                for part in (re.split(r"\s*[/,，]\s*", r) if re.search(r"[,，]", r)
                             else r.split("/") if "/" in r and " " not in r else [r]) if part]
        out = []
        for r, ml in roms:
            disp = r if col in KEEP_NATIVE_TONES else ak.wikt_rom_to_chao(r, scheme)
            if col == "Teochew" and disp == r:
                disp = ak.tones_to_chao(r, col)
            en = ak.romanization_to_english(r, scheme) if scheme else ""
            audio = "" if unverified else _audio_key(col, r)
            out.append(_reading(disp, en, ml, audio, labels.get(r, ""), unverified,
                                tone_class(col, r, scheme)))
        out = list({r["t"]: r for r in out}.values())
        ipas = list({r["t"]: r for r in ipas}.values())
        if out:
            v[colidx[col]] = out
        if ipas:
            ipa[colidx[col]] = ipas
        # (no tone-sandhi hints: the app reads Min syllable by syllable in
        # citation tones; positional sandhi was not reliable enough to show)
    if singapore.COLUMN in colidx and (sg := singapore_readings(ch)):
        v[colidx[singapore.COLUMN]] = sg
    mca = (MC_SLOTS or {}).get(ch)
    for col in HIST + SINO + ["Definition"]:
        if col == "Definition" or not (bucket.get(col) or (mca and col in MC_COLS)):
            continue
        val = bucket.get(col, "")
        if mca and col in MC_COLS:
            alts = _mc_alts(col, mca, val)
        elif col in TOKEN_SPLIT_COLS:
            alts = ak.split_opts(val)
        elif col in ("Middle Chinese (position)", "Fanqie"):
            alts = _alts(val) if col != "Fanqie" else ak.split_opts(val)
        else:
            alts = _alts(val)
        out = []
        for alt in alts:
            ml = alt.endswith("[ML]")
            a = alt.removesuffix("[ML]").strip()
            if col in ("Japanese On", "Japanese Kun", "Korean (romanized)"):
                a = a.lower()
            if col == "Old Chinese (Zhengzhang)":
                # ytenx spells Zhengzhang's aspirated s (清母 *sʰ-) "sh": 雎 *sʰa,
                # not an English "sh". He has no ʃ in Old Chinese.
                a = a.replace("sh", "sʰ")
            disp = ak.tones_to_chao(a, col)
            en = _ipa_en(col, a) if col not in SINO else ""
            out.append(_reading(disp, en, ml, _audio_key(col, a) if col == "Vietnamese" else "",
                                c=tone_class(col, a)))
        out = list({r["t"]: r for r in out}.values())
        if out:
            v[colidx[col]] = out
        if col == "Fanqie":
            # one line per Guangyun entry, each read against its own position:
            # 下浪 spells hangH with 浪's departing reading (langH), not its
            # level one (lang, 滄浪)
            lines = []
            if mca:
                todo = [(pp[0], s["pos"], [(s["bax"] or "").removesuffix("[ML]").strip()])
                        for s in mca["slots"] for pp in [ak.parse_fanqie_pairs(s["fq"])] if pp]
            else:
                # no Guangyun entry (a Unihan fanqie): only where each speller's
                # readings agree on what it lends
                own = [a.removesuffix("[ML]").strip() for a in _alts(bucket.get("Middle Chinese", ""))]
                todo = [(pair, "", own) for pair in ak.parse_fanqie_pairs(val)]
            for pair, pos, targets in todo[:MAX_FANQIE_LINES]:
                line = _fanqie_line(pair, pos, [t for t in targets if t], data)
                if line:
                    lines.append(line)
            if lines:
                notes[colidx[col]] = lines
        if col == "Middle Chinese (position)":
            if mca:
                codes = [s["pos"] for s in mca["slots"]]
                mc_ipas = [(s["ipa"] or "").removesuffix("[ML]").strip() for s in mca["slots"]]
                codes += [c for c in _alts(val) if c not in codes]
                mc_ipas += [""] * (len(codes) - len(mc_ipas))
            else:
                codes = _alts(val)
                ipas_ = _alts(bucket.get("Middle Chinese (Baxter)", ""))
                mc_ipas = (ipas_ if len(ipas_) == len(codes)
                           else ipas_[:1] * len(codes) if len(ipas_) == 1 else [""] * len(codes))
            lines = []
            for code, mc_ipa in zip(codes, mc_ipas):
                parts = ak.mc_position_breakdown(code, mc_ipa)
                if parts:
                    lines.append({"code": code, "syl": ak.mc_readable_syllable(code, mc_ipa),
                                  "parts": [[g, x] for g, x in parts]})
            if lines:
                notes[colidx[col]] = lines
    if ch in proto_min:
        notes[colidx["Proto-Min"]] = [proto_min[ch]]
    if ch in PROTO_SM:
        k = colidx[southern_min.COLUMN]
        v[k] = [_reading(f["t"]) for f in PROTO_SM[ch]]
        notes[k] = [{x: y for x, y in f.items() if x != "t"} for f in PROTO_SM[ch]]
    for col, table in old_min.readings().items():
        if ch in table:
            k = colidx[col]
            v[k] = [_reading(r["t"], k=r.get("k", "")) for r in table[ch]]
            if any(r.keys() & set("wxb") for r in table[ch]):
                notes[k] = [{x: r[x] for x in "wxb" if x in r} for r in table[ch]]
    loc = {}
    for col, val in bucket.items():
        if col.startswith("dial:") and val:
            loc[colidx[col]] = [_reading(ak.tones_to_chao(a), ak.ipa_to_english(ak.tones_to_chao(a)))
                                for a in _alts(val)]
    for key, d in (("v", v), ("i", ipa), ("n", notes), ("w", wik), ("l", loc)):
        if d:
            e[key] = d
    return e


_HAN_CHAR = re.compile(r"[㐀-鿿豈-﫿\U00020000-\U0003134f]")


def word_pinyin(entries: dict, man_idx: int) -> dict[str, dict[str, str]]:
    """Context readings for Mandarin: ``{first_char: {word: "cháng chéng"}}``
    for every CC-CEDICT word (traditional and simplified) whose pinyin in
    pypinyin's phrase dictionary differs from its characters' default
    readings. 長城 is cháng chéng, not zhǎng chéng; 銀行 is yín háng. Only the
    differences are kept, so the reader can fall back to per-character
    readings everywhere else."""
    from pypinyin import Style, lazy_pinyin
    from pypinyin.constants import PHRASES_DICT

    from .reading import _cedict

    key = str(man_idx)

    def default(c):
        e = entries.get(c) or entries.get(ak.s2t_text(c)) or {}
        r = e.get("v", {}).get(man_idx) or e.get("v", {}).get(key)
        return r[0]["t"] if r else None

    out: dict[str, dict[str, str]] = defaultdict(dict)
    for w in _cedict():
        if not 2 <= len(w) <= 8 or not all(_HAN_CHAR.fullmatch(c) for c in w):
            continue
        s = ak.t2s_text(w)
        if len(s) != len(w) or s not in PHRASES_DICT:
            continue
        py = [unicodedata.normalize("NFC", p) for p in lazy_pinyin(s, style=Style.TONE)]
        if len(py) != len(w) or py == [default(c) for c in w]:
            continue
        out[w[0]][w] = " ".join(py)
    return out


# Wiktionary word readings (kaikki.org extract, data/raw/kaikki/zh_words.json,
# made by ``python -m hanzihub.zh_words``): Cantonese Jyutping and Hokkien POJ
# for multi-character words, each POJ form tagged General Taiwanese ("gt"),
# other Taiwanese places ("tw"), Taiwan variant ("tv"), places outside Taiwan
# only ("x") or no place ("").
ZH_WORDS = paths.RAW_DIR / "kaikki" / "zh_words.json"
# Japanese reading types from Wiktionary's kanji categories (呉音, 漢音, 訓…)
JA_KANJI = paths.RAW_DIR / "kaikki" / "ja_kanji.json"
JA_HISTORICAL = paths.RAW_DIR / "kaikki" / "ja_historical.json"
_JA_TYPES = ("goon", "kan'on", "tōon", "kan'yōon", "soon", "on")


def _kata(s: str) -> str:
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)


def ja_reading_types() -> dict[str, dict]:
    """``{kanji: {"o": {katakana: "type[,type]"}, "k": [kun…], "j": 1}}``: which on'yomi
    Wiktionary attests and of what type, its kun'yomi (okurigana dot
    dropped, as in the Japanese column), and whether the kanji is jōyō. "h":
    on'yomi whose spelling changed, in historical kana (ja_history.py):
    {"ビョウ": "びやう"}."""
    if not JA_KANJI.exists():
        return {}
    old = json.loads(JA_HISTORICAL.read_text("utf-8")) if JA_HISTORICAL.exists() else {}
    out = {}
    for c, d in json.loads(JA_KANJI.read_text("utf-8")).items():
        o = {}
        for t in _JA_TYPES:
            for r in d.get(t, []):
                ts = o.setdefault(_kata(r.replace("・", "")), [])
                if t not in ts:
                    ts.append(t)
        k = list(dict.fromkeys(r.replace("・", "").replace("-", "") for r in d.get("kun", [])))
        e = {}
        if o:   # a reading can be several types: 水 スイ is go-on and kan-on
            e["o"] = {r: ",".join(ts) for r, ts in o.items()}
            h = {_kata(r): x for r, x in old.get(c, {}).items() if _kata(r) in o}
            if h:
                e["h"] = h
        if k:
            e["k"] = k
        if e:
            if d.get("joyo"):
                e["j"] = 1
            out[c] = e
    return out


def share_ja_types(jt: dict, entries: dict, colidx: dict) -> dict[str, dict]:
    """Reading types for older spellings, from the form Japanese writes now:
    Wiktionary files ガク go-on under 学, not 學. Only for on'yomi the older
    character itself lists, and only when the two are one word by Middle
    Chinese position (or the modern form has none): 瀋 is written 沈 too, but
    isn't 沈. "f" names the form the types came from."""
    from .dictionary import kana_romaji
    if not KANJI_VARIANTS.exists():
        return {}
    kj = json.loads(KANJI_VARIANTS.read_text("utf-8"))["kj"]
    on, pos = colidx["Japanese On"], colidx["Middle Chinese (position)"]
    get = lambda c, k: {r["t"] for r in entries.get(c, {}).get("v", {}).get(k, [])}
    out = {}
    for c, forms in kj.items():
        src = jt.get(forms[0], {})
        if c not in entries or jt.get(c, {}).get("o") or not src.get("o"):
            continue
        mine, theirs = get(c, pos), get(forms[0], pos)
        if theirs and mine != theirs:
            continue
        listed = get(c, on)
        o = {k: t for k, t in src["o"].items() if kana_romaji(k) in listed}
        if o:
            e = {**jt.get(c, {}), "o": o, "f": forms[0]}
            h = {k: x for k, x in src.get("h", {}).items() if k in o}
            out[c] = {**e, "h": h} if h else e
    return out


# How Japanese reads each written word, from JMdict (ja_words.py)
JA_WORDS = paths.DATA_DIR / "raw" / "jmdict" / "ja_words.json"
JA_VERBS = JA_WORDS.with_name("ja_verbs.json")      # and its verbs' stems (ja_verbs.py)
JA_PARTS = JA_WORDS.with_name("ja_parts.json")
JA_SINGLE = JA_WORDS.with_name("ja_single.json")    # and one kanji by itself (ja_single.py)
KANJI_VARIANTS = Path(__file__).resolve().parent / "data" / "kanji_variants.json"


def word_readings_ja(entries: dict, source: Path = JA_WORDS) -> tuple[dict[str, dict], dict[str, str]]:
    """({first: {word: "がくせい" or "きょう,こんにち"}}, {char: its other kanji
    spellings in Japanese}), or the same for JA_VERBS. Words keep their Japanese spelling (学生) and sit
    on every character their first kanji can be typed as (学 and 學), so the
    app matches them after respelling the text with the second table."""
    if not source.exists():
        return {}, {}
    words = json.loads(source.read_text("utf-8"))
    kj = json.loads(KANJI_VARIANTS.read_text("utf-8"))["kj"]
    typed = defaultdict(list)                       # 学 → [學, …]
    for c, js in kj.items():
        for j in js:
            typed[j].append(c)
    out = defaultdict(dict)
    for w, r in words.items():
        for first in {w[0], *typed.get(w[0], [])}:
            if first in entries:
                out[first][w] = r
    return dict(out), {c: js for c, js in kj.items() if c in entries}


def kanji_alone_ja(entries: dict) -> dict[str, dict[str, str]]:
    """{人: {"": "ひと", "#": "にん", "~": "じん"}}: one kanji by itself, by
    what is around it, also under the characters it can be typed as (國 for 国)."""
    by = word_readings_ja(entries, JA_SINGLE)[0]
    return {c: m.get(c) or next(iter(m.values())) for c, m in by.items()}


class _Words(defaultdict):
    """``{first: {spelling: reading}}``. Two words can share a simplified
    spelling (反復, 反覆 → 反复): one that doesn't just read like its characters
    goes before one that does."""

    def __init__(self):
        super().__init__(dict)
        self.plain = set()

    def put(self, spelled: str, sy: list[str], firsts: list):
        plain = [unicodedata.normalize("NFC", f or "").lower() for f in firsts] == [s.lstrip("~") for s in sy]
        if plain and spelled in self[spelled[0]] and spelled not in self.plain:
            return
        (self.plain.add if plain else self.plain.discard)(spelled)
        self[spelled[0]][spelled] = " ".join(sy)


def word_readings_yue_nan(entries: dict, colidx: dict, nan: dict | None = None) -> dict[str, dict]:
    """Context readings for Cantonese and Taiwanese Hokkien, like
    ``word_pinyin``: ``{"xy": {first: {word: "hong4 zoeng2"}}, "xh": {...}}``.
    Simplified spellings of each word are added too, so simplified text is read
    the same way. drop_plain_words then takes out those that read like their
    characters.
    ``nan``, if given, collects every word's Hokkien forms, Taiwan's first."""
    if not ZH_WORDS.exists():
        return {"xy": {}, "xh": {}}
    words = json.loads(ZH_WORDS.read_text("utf-8"))
    yi, hi = str(colidx["Cantonese"]), str(colidx["Hokkien"])

    def reads(c, k):
        e = entries.get(c) or entries.get(ak.s2t_text(c)) or {}
        v = e.get("v", {})
        return [r["t"] for r in (v.get(int(k)) or v.get(k) or [])]

    def syl_yue(form):
        sy = form.split()
        ok = all(re.fullmatch(r"[a-z]+[1-6]", x) for x in sy)   # no 變音 (hong4-2)
        return sy if ok else None

    def syl_nan(form):
        sy = [unicodedata.normalize("NFC", x).lower() for x in re.split(r"[-\s]+", form) if x]
        return sy if sy and not any(re.search(r"[\d.,;()]", x) for x in sy) else None

    out = {"xy": _Words(), "xh": _Words()}

    def store(key, w, sy, k):
        if len(sy) != len(w):
            return
        firsts = [(reads(c, k) or [None])[0] for c in w]
        for spelled in {w, ak.t2s_text(w)}:
            if len(spelled) == len(w):
                out[key].put(spelled, sy, firsts)

    for w, d in words.items():
        if not 2 <= len(w) <= 8 or not all(_HAN_CHAR.fullmatch(c) for c in w):
            continue
        for f in d.get("y", []):
            sy = syl_yue(f)
            if sy:
                store("xy", w, sy, yi)
                break
        forms = d.get("h", [])
        # Forms said in Taiwan (General Taiwanese or named Taiwanese places)
        # before a "Taiwan (variant)": 大學 tāi-ha̍k, not tōa-o̍h.
        tw = ([f for f, t in forms if t in ("gt", "tw")]
              or [f for f, t in forms if t == "tv"])
        pool = tw or [f for f, _ in forms]
        abroad = not tw and any(t == "x" for _, t in forms)
        # (a reading only the dialect survey has doesn't choose between them)
        owns = [[] if entries.get(c, {}).get("hs") else
                [unicodedata.normalize("NFC", r).lower() for r in reads(c, hi)] for c in w]
        best, score = None, -1
        for f in pool:
            sy = syl_nan(f)
            if not sy or len(sy) != len(w):
                continue
            # the form sharing most syllables with the characters' own readings
            sc = sum(x in o for x, o in zip(sy, owns))
            if abroad:
                # said only outside Taiwan (親情五十 chhin-chiâⁿ-gǒ͘-cha̍p, Quanzhou
                # 五 gǒ͘): keep the syllables Taiwan shares, and the character's
                # Taiwanese reading where it differs (五 gō͘)
                sy = [x if x in o or not o else o[0] for x, o in zip(sy, owns)]
            if sc > score:
                best, score = sy, sc
        if best:
            store("xh", w, best, hi)
            if nan is not None:
                nan[w] = [best] + [sy for f, _ in forms if (sy := syl_nan(f)) and len(sy) == len(w) and sy != best]
    return out


# Teochew word readings: the Peng'im Wiktionary gives each word, as kept in the
# dictionary data (快樂 kuai³ lag⁸, 音樂 im¹ ghaoh⁸)
DICT_ZH = paths.DATA_DIR / "dict" / "zh.jsonl.gz"
_SUP_DIGIT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _teochew_disp(raw: str) -> str:
    """A Peng'im syllable as the Teochew row shows it (lag8 → lag˦)."""
    disp = ak.wikt_rom_to_chao(raw, ROM_SCHEME.get("Teochew"))
    return ak.tones_to_chao(raw, "Teochew") if disp == raw else disp


# Wiktionary often spells a word's syllables the Chaozhou-city way; Swatow
# has -iang/-iag/-uang/-uag/-iao for Chaozhou -iêng/-iêg/-uêng/-uêg/-iou
# (發展 huêg diêng = Swatow huag diang, 要 iou = iao).
_CZ_TO_SWATOW = (("iêng", "iang"), ("iêg", "iag"), ("uêng", "uang"), ("uêg", "uag"), ("iou", "iao"))


def _swatow(syl: str, own: list[str]) -> str:
    """The character's own Swatow reading that Peng'im ``syl`` spells, as
    displayed, or "" when it has none."""
    for x in [syl] + [syl.replace(a, b) for a, b in _CZ_TO_SWATOW if a in syl]:
        d = unicodedata.normalize("NFC", _teochew_disp(x)).lower()
        if d in own:
            return d
    return ""


def word_readings_teochew(entries: dict, colidx: dict) -> dict[str, dict]:
    """Teochew (Swatow) readings in context, like ``xh`` for Hokkien:
    ``{"xt": {first: {word: "kuai˨˩˧ lag˦"}}}``. A word's form is used only
    when every syllable is one of its character's own Swatow readings, so the
    word plays and respells like its characters (樂 is ghaoh8 "music" first,
    lag8 in 快樂)."""
    if not DICT_ZH.exists():
        return {"xt": {}}
    ti = str(colidx["Teochew"])

    def own(c):
        e = entries.get(c) or entries.get(ak.s2t_text(c)) or {}
        v = e.get("v", {})
        return [unicodedata.normalize("NFC", r["t"]).lower() for r in (v.get(int(ti)) or v.get(ti) or [])]

    out = _Words()
    with gzip.open(DICT_ZH, "rt", encoding="utf-8") as f:
        for line in f:
            if '"t":[' not in line:
                continue
            e = json.loads(line)
            w, forms = e.get("h", ""), (e.get("r") or {}).get("t") or []
            if not forms or not 2 <= len(w) <= 8 or not all(_HAN_CHAR.fullmatch(c) for c in w):
                continue
            owns = [own(c) for c in w]
            for form in forms:
                sy = [unicodedata.normalize("NFC", x) for x in form.translate(_SUP_DIGIT).split()]
                if len(sy) != len(w) or not all(re.fullmatch(r"[a-zê]+[1-8]", x) for x in sy):
                    continue
                disp = [_swatow(x, o) for x, o in zip(sy, owns)]
                if not all(disp):
                    continue        # a reading the characters don't have
                for sp in {w} | {a[0] for a in e.get("a", []) if a[1] == "simplified" and len(a[0]) == len(w)}:
                    out.put(sp, disp, [o[0] for o in owns])
                break
    return {"xt": out}


def word_readings_singapore(entries: dict, colidx: dict, nan: dict | None = None) -> dict[str, dict]:
    """Words recorded for Singapore, like ``xh`` for Taiwanese Hokkien:
    ``{"xg": {first: {word: "hak8 seng1"}}}``. Every one is kept, even where
    it matches the characters' first readings, since the word is recorded and
    those may not be.

    Other words take one of the forms Hokkien has for them (``nan``, Taiwan's
    first): the one closest to how Singapore reads the characters (火山
    hóe-soaⁿ, where Taiwan's first is hé-soaⁿ). With Singapore's own words
    hidden a quarter at a time, that found 90.5% of them (Taiwan's form
    85.5%). These are marked "~" (東方 "~tang ~hong")."""
    gi = colidx[singapore.COLUMN]

    def own(c):
        v = (entries.get(c) or entries.get(ak.s2t_text(c)) or {}).get("v", {})
        return [r["t"] for r in (v.get(gi) or v.get(str(gi)) or [])]

    def fits(c, x):
        rows = SINGAPORE["chars"].get(c) or []
        return next(((.6 if r[1] else 1) - .1 * i for i, r in enumerate(rows) if r[0] == x), 0)

    out = _Words()
    for w, forms in (nan or {}).items():
        # a few have a stray neutral-tone mark in a syllable (呢 "--neh")
        forms = [f for f in forms if all(s[:1].isalpha() for s in f)]
        if not forms:
            continue
        sy = max(forms, key=lambda f: sum(map(fits, w, f)))
        if w in SINGAPORE["words"]:
            continue
        for spelled in {w, ak.t2s_text(w)}:
            if len(spelled) == len(w):
                out.put(spelled, ["~" + s for s in sy], [(own(c) or [None])[0] for c in w])
    for w, forms in SINGAPORE["words"].items():
        if not 2 <= len(w) <= 8 or not all(_HAN_CHAR.fullmatch(c) for c in w):
            continue
        paired = [[s for _, s in p] for f in forms if (p := singapore._syllables(w, f))]
        if not paired:
            continue
        owns = [own(c) for c in w]
        # of several ways to say it, the one closest to the characters' first readings
        best = max(paired, key=lambda sy: sum(o[:1] == [x] for x, o in zip(sy, owns)))
        for spelled in {w, ak.t2s_text(w)}:
            if len(spelled) == len(w):
                out[spelled[0]][spelled] = " ".join(best)
    return {"xg": out}


def drop_plain_words(entries: dict, colidx: dict, s2t: dict) -> int:
    """Take out the words that read just as their characters' first readings
    would in the app (行長 hong4 zoeng2 stays: 行 alone is haang4). Run last, on
    each spelling as it stands: 台子 stays though 檯子 goes, since 台 alone is
    ji4. Words recorded for Singapore all stay."""
    n = 0
    nfc = lambda s: unicodedata.normalize("NFC", s).lower()
    for m, col in (("xy", "Cantonese"), ("xh", "Hokkien"), ("xt", "Teochew"), ("xg", singapore.COLUMN)):
        k, firsts = colidx[col], {}

        def first(c):
            if c not in firsts:
                es = [entries.get(x) or {} for x in dict.fromkeys((c, s2t.get(c, c)))]
                rs = next((r for f in ("v", "i") for e in es if (r := _col(e, f, k))), None)
                firsts[c] = nfc(rs[0]["t"]) if rs else None
            return firsts[c]

        for e in entries.values():
            for w, r in list((e.get(m) or {}).items()):
                sy = r.split()
                if m == "xg" and not all(s.startswith("~") for s in sy):
                    continue
                if [nfc(s.lstrip("~")) for s in sy] == [first(c) for c in w]:
                    del e[m][w]
                    n += 1
            if m in e and not e[m]:
                del e[m]
    return n


def _col(e: dict, f: str, k: int):
    d = e.get(f) or {}
    return d.get(k) or d.get(str(k))


# definitions that only point at another character ("(same as 嘛)")
_XREF = re.compile(r"\W*(same as|variant of|ancient form of|old form of|non-classical form|"
                   r"simplified form of|abbreviated form of|interchangeable with|corrupted form)", re.I)

_STOP = set("a an the of to in on and or for with by as at is be it its into from "
            "used also etc one two kind type sort name surname variant same character "
            "radical number kangxi".split())


def _en_words(defn):
    words = re.findall(r"[a-z][a-z'\-]+", (defn or "").lower())
    return [w.strip("'-") for w in words if w.strip("'-") not in _STOP and len(w) > 1]


def _fold(s):
    s = unicodedata.normalize("NFD", (s or "").replace("ⁿ", "n"))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _dump(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), "utf-8")


def build(out: Path = OUT, verbose=True):
    t0 = time.time()
    data, cols = ak.load_combined(str(paths.COMBINED_PARQUET.with_suffix(".csv")))
    global CZ_SYLLABLES
    CZ_SYLLABLES = chaozhou_syllables(data) or None
    meta = ak.char_meta()
    zh = wiktionary_zhpron.load()
    uh = unihan_readings.load()
    try:
        tgh = json.loads((paths.RAW_DIR / "unihan" / "tgh.json").read_text("utf-8"))
    except Exception:
        tgh = {}
    prov_rows = defaultdict(list)
    proto_min = {}
    lp = paths.ROOT / "data" / "out" / "readings_long.parquet"
    if lp.exists():
        ldf = pd.read_parquet(lp, columns=["char", "column", "reading", "source", "conf"])
        # what each Proto-Min form rests on, for the forms the dataset holds
        shown = dict(ldf.loc[ldf["column"] == "Proto-Min", ["char", "reading"]].itertuples(index=False))
        forms = reconstruct.reconstruct(ldf)
        proto_min = {c: reconstruct.evidence(p) for c, p in forms.items() if shown.get(c) == p.form}
        # … and, where there is no form, the published beginning or ending alone
        proto_min |= {c: d for c, d in reconstruct.partials(ldf, forms).items() if c not in shown}
        PROTO_SM.update({c: [d] for c, d in
                         southern_min.worked_out(reconstruct._mc_positions(ldf)).items()})
        for r in ldf.itertuples(index=False):
            if len(r.char) != 1:
                continue
            conf = None if r.conf is None or r.conf != r.conf else round(float(r.conf), 2)
            prov_rows[r.char].append([r.column, r.reading, r.source, conf])

    # Middle Chinese rows on one Guangyun backbone (mc_align)
    from . import mc_align
    global MC_SLOTS
    gy, pos_bax = mc_align.load_guangyun(), mc_align.load_position_spelling()
    mc_ipa = {c: _alts(b["Middle Chinese (Baxter)"]) for c, b in data.items()
              if b.get("Middle Chinese (Baxter)")}
    pos_ipa = mc_align.learn_ipa(gy, mc_ipa)
    MC_SLOTS = {c: mc_align.line_up(ents, _alts(data.get(c, {}).get("Middle Chinese", "")),
                                    mc_ipa.get(c, []), pos_bax, pos_ipa)
                for c, ents in gy.items()}
    n_fill = 0
    for c, lu in MC_SLOTS.items():
        for s in lu["slots"]:
            if s["filled"] and c in data:
                prov_rows[c].append(["Middle Chinese", s["bax"], "mcpdict", 1.0])
                n_fill += 1
    if verbose:
        print(f"[web] Middle Chinese: {len(MC_SLOTS):,} chars lined up on the Guangyun; "
              f"{n_fill:,} spellings filled from their position")

    dial_cols = sorted([c for c in cols if c.startswith("dial:")],
                       key=lambda c: (c.split(":")[1].split("-")[0], c))
    # these come last, so the other columns keep their numbers
    all_cols = SINITIC + HIST + SINO + dial_cols + MIN_HISTORY + [singapore.COLUMN]
    colidx = {c: i for i, c in enumerate(all_cols)}
    columns = []
    for c in all_cols:
        if c.startswith("dial:"):
            m = re.match(r"^dial:([^-]+)-(.+)$", c)
            columns.append({"id": c, "label": m.group(2), "branch": m.group(1),
                            "section": "local"})
            continue
        label, native, scheme, audio = COLUMN_INFO.get(c, (c, "", "", ""))
        sec = "sinitic" if c in SINITIC or c == singapore.COLUMN else "hist" if c in HIST + MIN_HISTORY else "sino"
        columns.append({"id": c, "label": label, "native": native, "scheme": scheme,
                        "audio": audio, "section": sec})

    if out.exists():
        # delete files but keep the folders: OneDrive often refuses rmdir on
        # a synced folder (WinError 5) even when it is empty
        for f in out.rglob("*"):
            if f.is_file():
                f.unlink()
    shards = defaultdict(dict)
    pshards = defaultdict(dict)
    en_idx = defaultdict(dict)       # word -> {char: score}
    rd_idx = defaultdict(dict)       # key -> {char: colIdx}
    def rank_of(c):
        r = tgh.get(c)
        if r is None:
            s = ak.t2s_text(c)
            r = tgh.get(s) if len(s) == 1 else None
        return r or 99999
    for ch, bucket in data.items():
        entry = build_entry(ch, bucket, zh.get(ch), meta, rank_of(ch) if rank_of(ch) < 99999 else 0,
                            data, colidx, proto_min, uh.get(ch))
        if not entry:
            continue
        key = f"{ord(ch) >> 8:x}"
        shards[key][ch] = entry
        if prov_rows.get(ch):
            pshards[key][ch] = prov_rows[ch]
        xref = 100000 if _XREF.match(entry.get("d", "")) else 0
        for pos, w in enumerate(_en_words(entry.get("d", ""))):
            s = rank_of(ch) + (0 if pos == 0 else 20000 + pos) + xref
            if s < en_idx[w].get(ch, 10**9):
                en_idx[w][ch] = s
        # Singapore last: a match another column already has stays that one's
        for ci, reads in sorted(entry.get("v", {}).items(), key=lambda x: x[0] == colidx[singapore.COLUMN]):
            col = all_cols[ci]
            if col in ("Middle Chinese (position)", "Fanqie", "Old Chinese",
                       *MIN_HISTORY, "Japanese", "Korean (Hangul)", "Okinawan"):
                continue
            for r in reads:
                if r.get("s"):          # not recorded for Singapore: not searched by sound
                    continue
                for tok in re.split(r"[\s|/,;·()\[\]]+", r["t"]):
                    f = _fold(tok.strip("*"))
                    f = re.sub(r"[˥˦˧˨˩]+$", "", f)
                    if not re.fullmatch(r"[a-z][a-z0-9'\-]{0,11}", f):
                        continue
                    for k in sorted({f, f.rstrip("0123456789")}):  # sorted: stable across hash seeds
                        if len(k) > 1:
                            rd_idx[k].setdefault(ch, ci)
    # word-level Mandarin readings, stored on each word's first character
    # (simplified-only characters get a stub entry holding just their words)
    all_entries = {c: e for d in shards.values() for c, e in d.items()}
    n_words = 0
    for first, words in word_pinyin(all_entries, colidx["Mandarin"]).items():
        key = f"{ord(first) >> 8:x}"
        shards[key].setdefault(first, {})["x"] = dict(sorted(words.items()))
        n_words += len(words)
    if verbose:
        print(f"[web] {n_words:,} word readings (Mandarin, in context)")
    jt = ja_reading_types()
    jt |= share_ja_types(jt, all_entries, colidx)
    for c, t in jt.items():
        key = f"{ord(c) >> 8:x}"
        if c in shards[key]:
            shards[key][c]["jt"] = t
    # what each Middle Chinese initial and rhyme became, counted from the data
    _dump(out / "corr.json", correspond.correspondences(all_entries, colidx, rank_of))
    gy = mcpdict.OUT_DIR / "廣韻.tsv"
    if gy.exists():
        _dump(out / "recon.json", correspond.reconstructions(gy))
    if verbose and jt:
        print(f"[web] {len(jt):,} kanji with Wiktionary reading types (jt)")
    nan = {}
    yn = {**word_readings_yue_nan(all_entries, colidx, nan), **word_readings_teochew(all_entries, colidx)}
    yn.update(word_readings_singapore(all_entries, colidx, nan))
    for mk, by_first in yn.items():
        for first, words in by_first.items():
            key = f"{ord(first) >> 8:x}"
            shards[key].setdefault(first, {})[mk] = dict(sorted(words.items()))
        if verbose:
            name = {"xy": "Cantonese", "xh": "Taiwanese Hokkien", "xt": "Teochew (Swatow)",
                    "xg": "Singaporean Hokkien"}[mk]
            print(f"[web] {sum(len(w) for w in by_first.values()):,} word readings ({mk}: {name}, in context)")
    # one character's forms (関 關, 裡 裏) share their readings. After the
    # sound search index and the counts above, which keep one form of each, and
    # after the words, so linking never changes how a word is read
    s2t = {}
    for ch in sorted(set(data) | set(tgh)):
        t = ak.s2t_text(ch)
        if t != ch and len(t) == 1 and t in data:
            s2t[ch] = t
    see = [(c, z["_see"]) for c, z in zh.items() if z.get("_see")]
    filled, taken = variants.fill(all_entries, colidx, s2t, {**variants.table(), "see": see})
    for c, e in filled.items():
        all_entries[c] = shards[f"{ord(c) >> 8:x}"][c] = e
        rows = [[col, r, f"{s} · under {o}", *rest] for col, o in taken[c].items()
                for cc, r, s, *rest in prov_rows.get(o, []) if cc == col and s != "ml"]
        if rows:
            p = pshards[f"{ord(c) >> 8:x}"]
            p[c] = [x for x in p.get(c, []) if x[0] not in taken[c]] + rows
    if verbose:
        print(f"[web] {sum(map(bool, taken.values())):,} characters filled in from another form of themselves")
    all_entries = {c: e for d in shards.values() for c, e in d.items()}
    variants.fill_words(all_entries)
    gone = drop_plain_words(all_entries, colidx, s2t)
    if verbose:
        print(f"[web] {gone:,} words left out: they read like their characters")
    xj, jf = word_readings_ja(all_entries)
    for first, words in xj.items():
        shards[f"{ord(first) >> 8:x}"][first]["xj"] = dict(sorted(words.items()))
    for first, stems in word_readings_ja(all_entries, JA_VERBS)[0].items():
        shards[f"{ord(first) >> 8:x}"][first]["xv"] = dict(sorted(stems.items()))
    for first, reads in kanji_alone_ja(all_entries).items():
        shards[f"{ord(first) >> 8:x}"][first]["xs"] = reads
    ja_part = json.loads(JA_PARTS.read_text("utf-8"))
    for c, text in ja_part["k"].items():                 # its readings inside compounds (ja_parts.py)
        if c in all_entries:
            shards[f"{ord(c) >> 8:x}"][c]["xp"] = [text, *ja_part["a"].get(c, [0, 0])]
    for c, js in jf.items():
        shards[f"{ord(c) >> 8:x}"][c]["jf"] = js
    if verbose and xj:
        print(f"[web] {len({w for ws in xj.values() for w in ws}):,} word readings (xj: Japanese)")
    jn = defaultdict(dict)
    for w, r in ja_names.load().items():
        jn[f"{ord(w.lstrip('*@')[0]) >> 5:x}"][w] = r
    for key, d in jn.items():
        _dump(out / "n" / f"{key}.json", d)
    if verbose and jn:
        print(f"[web] {sum(map(len, jn.values())):,} Japanese names in {len(jn)} files")
    for key, d in shards.items():
        _dump(out / "c" / f"{key}.json", d)
    for key, d in pshards.items():
        _dump(out / "p" / f"{key}.json", d)
    by_letter = defaultdict(dict)
    for w, chs in en_idx.items():
        by_letter[w[0]][w] = [c for c, _ in sorted(chs.items(), key=lambda x: x[1])[:200]]
    for letter, d in by_letter.items():
        _dump(out / "s" / "en" / f"{letter}.json", d)
    by_letter = defaultdict(dict)
    for k, chs in rd_idx.items():
        if not k or not k[0].isalpha():
            continue
        # Mandarin matches first, then Cantonese, Hokkien… (column order),
        # most common characters first within each
        top = sorted(chs.items(), key=lambda x: (x[1], rank_of(x[0])))[:80]
        by_letter[k[0]][k] = [[c, ci] for c, ci in top]
    for letter, d in by_letter.items():
        _dump(out / "s" / "rd" / f"{letter}.json", d)
    _dump(out / "s2t.json", s2t)
    # poems + sample passages (already bundled with the package)
    pz = paths.ROOT / "hanzihub" / "data" / "poems.json.gz"
    if pz.exists():
        _dump(out / "poems.json", json.loads(gzip.decompress(pz.read_bytes())))
    sp = paths.ROOT / "hanzihub" / "data" / "sample_passages.json"
    if sp.exists():
        _dump(out / "passages.json", json.loads(sp.read_text("utf-8")))
    common = sorted(tgh, key=tgh.get)[:3500]
    # Character of the day, shared by the home page and the Android widget
    # (android/): days[(localDay * 7919) % len(days)], where localDay counts
    # local-midnight days since 1970-01-01. One row per common character that
    # has example words (hanzihub/data/daily_words.json: everyday words with
    # a character native speakers rarely write):
    # [traditional char, Mandarin, Cantonese, meaning, [[word, pinyin, gloss]…]].
    # The list doesn't depend on the date, so it never goes stale.
    def _first_t(e, col):
        k = colidx[col]
        v, i = e.get("v", {}), e.get("i", {})
        r = (v.get(k) or v.get(str(k)) or i.get(k) or i.get(str(k)) or [{}])[0]
        return r.get("t", "")
    dw_path = paths.ROOT / "hanzihub" / "data" / "daily_words.json"
    daily_words = json.loads(dw_path.read_text("utf-8")) if dw_path.exists() else {}
    days = []
    for c in sorted(tgh, key=tgh.get):
        if c not in daily_words:
            continue
        words = daily_words[c]
        t = ak.s2t_text(c)
        t = t if len(t) == 1 else c
        e = shards[f"{ord(t) >> 8:x}"].get(t) or shards[f"{ord(c) >> 8:x}"].get(c)
        if not words or not e:
            continue
        days.append([t if shards[f"{ord(t) >> 8:x}"].get(t) else c,
                     _first_t(e, "Mandarin"), _first_t(e, "Cantonese"), e.get("d", ""), words])
    _dump(out / "daily.json", {"days": days})
    # hanja and chữ Nôm for the Translate page
    from . import mixed_script
    mixed_script.build(out)
    # the dictionary (data/dict/*.jsonl.gz from hanzihub.dictionary)
    from . import dict_web
    dict_web.export(out, verbose=verbose)
    # content hash: the app appends ?v=<hash> to every data request, so the
    # service worker never serves a shard from one build with meta from another
    # The dictionary has its own hash (dictV), so a change to the readings
    # doesn't make anyone download a 100 MB dictionary again, and vice versa.
    h, hd = hashlib.sha1(), hashlib.sha1()
    offline = []                                  # files "Use offline" downloads
    size = 0
    for f in sorted(out.rglob("*.json")):
        rel = f.relative_to(out).as_posix()
        if rel == "meta.json":
            continue
        b = f.read_bytes()
        if dict_web.is_dict_file(rel):
            hd.update(rel.encode() + b)
            continue
        h.update(rel.encode() + b)
        # phrases load on demand, the dictionary has its own download, and
        # translating needs a connection anyway
        if not rel.startswith(("p/", "tr/")):
            offline.append(rel)
            size += len(b)
    columns_json = json.dumps(columns, ensure_ascii=False, sort_keys=True).encode()
    h.update(columns_json)
    _dump(out / "meta.json", {
        "japarts": {k: ja_part[k] for k in "st"},
        "built": time.strftime("%Y-%m-%d"), "v": h.hexdigest()[:10], "dictV": hd.hexdigest()[:10],
        "chars": len(data),
        "columns": columns, "shardShift": 8, "common": "".join(common),
        "offline": offline, "offlineBytes": size,
    })
    if verbose:
        size = sum(f.stat().st_size for f in out.rglob("*.json"))
        print(f"[web] {len(data):,} chars → {len(shards)} shards, "
              f"{size / 1e6:.1f} MB raw JSON in {time.time() - t0:.0f}s → {out}")


if __name__ == "__main__":
    build()
