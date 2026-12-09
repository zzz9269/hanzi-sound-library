"""Hanja for Korean dictionary words, always spelling the whole word.

A Korean word is often only partly Sino-Korean: 공항버스 is 空港 + bus,
선생님 is 先生 + -님, 여동생 is 女 + 동생. Showing just "空港" beside
공항버스 reads as if 空港 were the whole word, so a form is written the way
Korean dictionaries mix scripts: 空港버스, 先生님, 女동생.

``from_origin`` reads KRDict's 원어 field (空港bus, 先生님, 感歎/感嘆하다,
←Kristos敎, kon[紺]色, 困難▽): hanja and hangul each stand for one syllable
and a run of Latin letters (the loanword part) for the syllables left over.
``place`` puts a hanja-only form that covers part of a word (Wiktionary's or
the API's 先生 for 선생님) where each character's Korean reading fits.
Anything that can't be lined up exactly gets no hanja rather than a wrong one.
"""
from __future__ import annotations

import re
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

UNIHAN = Path(__file__).resolve().parent.parent / "data" / "raw" / "unihan" / "Unihan.zip"
_HAN = "\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff"   # CJK, compatibility ideographs, planes 2-3
IS_HAN = re.compile(f"[{_HAN}]")
_SYL = re.compile(r"[가-힣]")


@lru_cache(maxsize=1)
def readings() -> dict[str, set[str]]:
    """Unihan kHangul: 樂 → {락, 낙, 악, 요}."""
    out: dict[str, set[str]] = {}
    with zipfile.ZipFile(UNIHAN) as z:
        for line in z.read("Unihan_Readings.txt").decode("utf-8").splitlines():
            if "\tkHangul\t" in line:
                cp, _, v = line.split("\t")
                out.setdefault(chr(int(cp[2:], 16)), set()).update(x.split(":")[0] for x in v.split())
    return out


def _jamo(s: str):
    n = ord(s) - 0xAC00
    return n // 588, n % 588 // 28, n % 28


_Y = {2, 3, 6, 7, 12, 17, 20}          # ㅑ ㅒ ㅕ ㅖ ㅛ ㅠ ㅣ: 두음법칙 drops ㄴ/ㄹ before these
_N, _R, _O = 2, 5, 11                   # initial ㄴ ㄹ ㅇ


def fits(ch: str, syl: str) -> bool:
    """Whether hanja ch can be read as syllable syl, allowing the initial-sound
    law both ways (樂 락/낙, 女 녀/여, 李 리/이)."""
    rs = readings().get(ch)
    if not rs:
        return False
    if syl in rs:
        return True
    i, v, f = _jamo(syl)
    for r in rs:
        ri, rv, rf = _jamo(r)
        if (rv, rf) != (v, f):
            continue
        pair = {ri, i}
        if pair == {_R, _N} or (v in _Y and pair <= {_R, _N, _O}):
            return True
    return False


def _clean(origin: str) -> list[str]:
    """KRDict 원어 → its alternatives, markers removed: 感歎/感嘆하다 →
    [感歎하다, 感嘆하다]; ←Kristos敎 → [Kristos敎]; kon[紺]色 → [kon色]."""
    o = unicodedata.normalize("NFC", origin or "")       # 金 (U+F90A) → 金
    o = re.sub(r"\[[^\]]*\]", "", o)                       # the kanji of a Japanese loan
    o = re.sub(r"[▽▼←:]", "", o).strip()
    alts = [a.strip() for a in o.split("/") if a.strip()]
    if len(alts) > 1:
        # a shared ending is written once, on the last: 感歎/感嘆하다
        tail = re.search(r"[가-힣]*$", alts[-1]).group(0)
        if tail:
            alts = [a if a.endswith(tail) else a + tail for a in alts]
    return alts


def _same(k: str, syl: str) -> bool:
    """A hangul syllable of the 원어 against the word's: the same, or the word's
    adds 사이시옷 (먼저 → 먼젓번) or drops ㄹ (쌀 → 싸전)."""
    if k == syl:
        return True
    ki, kv, kf = _jamo(k)
    si, sv, sf = _jamo(syl)
    return (ki, kv) == (si, sv) and ((kf == 0 and sf == 19) or (kf == 8 and sf == 0))


def _align(word: str, origin: str) -> str | None:
    """The word with each syllable that origin spells in hanja replaced by it:
    (공항버스, 空港bus) → 空港버스. None unless it lines up exactly."""
    syls = _SYL.findall(word)
    toks: list[tuple[str, str]] = []
    for c in origin:
        if IS_HAN.match(c):
            toks.append(("H", c))
        elif _SYL.match(c):
            toks.append(("K", c))
        elif c.isspace():
            continue
        elif toks and toks[-1][0] == "F":
            toks[-1] = ("F", toks[-1][1] + c)
        else:
            toks.append(("F", c))
    fixed = sum(t != "F" for t, _ in toks)
    runs = [i for i, (t, _) in enumerate(toks) if t == "F"]
    if len(runs) > 1 or not any(t == "H" for t, _ in toks):
        return None
    left = len(syls) - fixed
    if (runs and left < 1) or (not runs and left != 0):
        return None
    out, k = [], 0
    for t, c in toks:
        if t == "F":
            out += syls[k:k + left]
            k += left
            continue
        if t == "K":
            if not _same(c, syls[k]):
                return None
            c = syls[k]                       # 먼저番 → 먼젓番 (사이시옷), 쌀廛 → 싸廛
        out.append(c)
        k += 1
    # put the word's own spaces back: 대출 이자 → 貸出 利子
    it, res = iter(out), []
    for c in word:
        if c.isspace():
            res.append(c)
        elif _SYL.match(c):
            res.append(next(it))
        else:
            res.append(c)
    return "".join(res)


def from_origin(word: str, origin: str) -> list[str]:
    """Hanja spellings of a KRDict word from its 원어, whole-word, in KRDict's
    order; [] for a word with no hanja (라디오 radio) or one that doesn't line up."""
    out = []
    for alt in _clean(origin):
        f = _align(word, alt)
        if f and f not in out:
            out.append(f)
    return out


def place(word: str, form: str, check: bool = False) -> str | None:
    """A hanja form for a word: kept when it already spells the whole word
    (mixed or not; with check, only if every character's reading fits),
    otherwise put where its characters' readings fit the word's syllables, if
    exactly one place does (先生 in 선생님 → 先生님)."""
    form = unicodedata.normalize("NFC", form.strip())
    full = _align(word, form)
    if full and check:
        syls = _SYL.findall(word)
        cells = [c for c in full if not c.isspace()]
        if not all(fits(c, s) for c, s in zip(cells, syls) if IS_HAN.match(c)):
            return None
    if full:
        return full
    if not re.fullmatch(f"[{_HAN}]+", form):
        return None
    syls = _SYL.findall(word)
    n = len(form)
    spots = [p for p in range(len(syls) - n + 1) if all(fits(c, syls[p + j]) for j, c in enumerate(form))]
    if len(spots) != 1:
        return None
    p = spots[0]
    return _align(word, "".join(syls[:p]) + form + "".join(syls[p + n:]))


def split_alternatives(form: str) -> list[str]:
    """Wiktionary's 便紙/片紙 → [便紙, 片紙] (a shared hangul ending carried over)."""
    return _clean(form) if "/" in form else [form]


# etymology templates whose arguments spell the word's own parts:
# {{af|ko|열심(熱心)|-히}}, {{com|ko|어(魚)|묵}}, {{ko-etym-sino|亞|sub-|熱帶|tropics}}
_ETYM_TEMPLATES = {"af", "affix", "com", "compound", "suf", "suffix", "pre", "prefix",
                   "ko-etym-sino", "ko-etym-Sino", "etymid"}


def merge(word: str, forms: list[str]) -> str | None:
    """Whole-word forms of one word combined (亞열대 + 아熱帶 → 亞熱帶);
    None if two put different hanja on one syllable."""
    if not forms:
        return None
    out = list(forms[0])
    for f in forms[1:]:
        if len(f) != len(out):
            return None
        for i, c in enumerate(f):
            if IS_HAN.match(c):
                if IS_HAN.match(out[i]) and out[i] != c:
                    return None
                out[i] = c
    return "".join(out)


def from_etymology(word: str, templates: list[dict]) -> str | None:
    """The hanja a Wiktionary entry's etymology gives for the word's own parts
    (열심(熱心) + -히 → 熱心히), each part placed where its readings fit."""
    runs = []
    for t in templates:
        if t.get("name") not in _ETYM_TEMPLATES or (t.get("args") or {}).get("1") not in ("ko", None):
            continue
        for k, v in (t.get("args") or {}).items():
            if k.isdigit() and k != "1" or t.get("name", "").startswith("ko-etym"):
                runs += re.findall(f"[{_HAN}]+", re.sub(r"<[^>]*>", "", str(v)))
    placed = [f for f in (place(word, r, check=True) for r in dict.fromkeys(runs)) if f]
    return merge(word, placed)


# a word borrowed from a Chinese variety's own pronunciation, as the start of
# its etymology says: 찌창 "From Mandarin 機場／机场 (jīchǎng)"
_LOAN_TEXT = re.compile(r"^(?:From |Borrowed from |Borrowing from |Phonetic borrowing of )?(?:dialectal )?"
                        rf"(Mandarin|Cantonese|Hokkien|Chinese) \^?([{_HAN}]+(?:[，,] ?[{_HAN}]+)*)(.*)", re.S)


def chinese_loan(word: str, d: dict) -> list[str] | None:
    """[characters, label] for a word Wiktionary says was borrowed from a
    Chinese variety: 찌창 → [機場, "from Mandarin"], 딤섬 → [點心, "from
    Cantonese"]. These are where the word comes from, not hanja: 機場 read
    the Korean way is 기장. One read the Sino-Korean way after all (영성모
    from Chinese 零聲母) is labelled "hanja". Only when the etymology starts
    by saying so and tags it a borrowing: not a calque (세모꼴, after 三角形),
    a guess ("Likely from Chinese 滷麵"), or a word that came through
    Japanese or English (라면, 타이페이)."""
    m = _LOAN_TEXT.match((d.get("etymology_text") or "").strip())
    if not m:
        return None
    lang, han, rest = m.groups()
    if " + " in rest.split(". ")[0]:          # 우어: 吳 + -어(語), only part of the word
        return None
    han = re.sub(r"[，,] ?", " ", han)       # 虎死留皮，人死留名 → 虎死留皮 人死留名
    if not any(t.get("name") in ("bor", "bor+", "lbor", "der", "der+")
               and (t.get("args") or {}).get("2") in ("cmn", "yue", "nan", "nan-hbl", "zh")
               for t in d.get("etymology_templates") or []):
        return None
    syl, chars = _SYL.findall(word), IS_HAN.findall(han)
    if len(syl) == len(chars) and all(fits(c, s) for c, s in zip(chars, syl)):
        return [han, "hanja"]
    return [han, f"from {lang}"]


def compatible(a: str, b: str) -> bool:
    """Two spellings of one word: wherever both use hanja they agree, and they
    share at least one (女동생 and 女同生, but not 時間 and 時艱)."""
    a, b = a.replace(" ", ""), b.replace(" ", "")
    if len(a) != len(b):
        return False
    shared = False
    for x, y in zip(a, b):
        if IS_HAN.match(x) and IS_HAN.match(y):
            if x != y:
                return False
            shared = True
    return shared
