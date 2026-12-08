"""Revised Romanization of Korean (2000), for dictionary words that have no
romanisation from Wiktionary.

RR spells the standard pronunciation, except: tensing isn't written (학교
[학꾜] hakgyo), 의 and 계 keep their spelling (희망 huimang), and, as in
Wiktionary's romanisations shown beside these, ㅎ after ㄱ/ㄷ/ㅂ is written
(착하다 [차카다] chakhada) and so is 사이시옷 (바닷가 [바다까] badatga).

``romanize(word, pron)`` uses KRDict's standard pronunciation when there is
one. Without it the pronunciation is worked out from the spelling (linking,
final-consonant rules, nasal and ㄹ assimilation, ㅎ, palatalisation), but
only where those rules settle it: a word where ㄴ could be inserted (솜이불
[솜니불]) or where ㄴ+ㄹ could be [ㄹㄹ] or [ㄴㄴ] (신라 [실라], 생산량
[생산냥]) gets no romanisation rather than a guessed one.
"""
from __future__ import annotations

import re

_I = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_V = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_F = ["", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ",
      "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"]

R_I = dict(zip(_I, ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch",
                    "k", "t", "p", "h"]))
R_V = dict(zip(_V, ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u",
                    "wo", "we", "wi", "yu", "eu", "ui", "i"]))
R_F = {"": "", "ㄱ": "k", "ㄴ": "n", "ㄷ": "t", "ㄹ": "l", "ㅁ": "m", "ㅂ": "p", "ㅇ": "ng"}

# the sound a final consonant has before another consonant or a pause
_NEUTRAL = {"ㄱ": "ㄱ", "ㄲ": "ㄱ", "ㅋ": "ㄱ", "ㄳ": "ㄱ", "ㄺ": "ㄱ", "ㄴ": "ㄴ", "ㄵ": "ㄴ", "ㄶ": "ㄴ",
            "ㄷ": "ㄷ", "ㅅ": "ㄷ", "ㅆ": "ㄷ", "ㅈ": "ㄷ", "ㅊ": "ㄷ", "ㅌ": "ㄷ", "ㅎ": "ㄷ",
            "ㄹ": "ㄹ", "ㄼ": "ㄹ", "ㄽ": "ㄹ", "ㄾ": "ㄹ", "ㅀ": "ㄹ", "ㄻ": "ㅁ", "ㅁ": "ㅁ",
            "ㅂ": "ㅂ", "ㅍ": "ㅂ", "ㅄ": "ㅂ", "ㄿ": "ㅂ", "ㅇ": "ㅇ", "": ""}
# a double final before a vowel: the first stays, the second moves on
_SPLIT = {"ㄳ": ("ㄱ", "ㅅ"), "ㄵ": ("ㄴ", "ㅈ"), "ㄶ": ("ㄴ", "ㅎ"), "ㄺ": ("ㄹ", "ㄱ"), "ㄻ": ("ㄹ", "ㅁ"),
          "ㄼ": ("ㄹ", "ㅂ"), "ㄽ": ("ㄹ", "ㅅ"), "ㄾ": ("ㄹ", "ㅌ"), "ㄿ": ("ㄹ", "ㅍ"), "ㅀ": ("ㄹ", "ㅎ"),
          "ㅄ": ("ㅂ", "ㅅ")}
# a final before ㅎ: what stays, and the aspirate it makes
_H_BEFORE = {"ㄱ": ("", "ㅋ"), "ㄲ": ("", "ㅋ"), "ㄷ": ("", "ㅌ"), "ㅅ": ("", "ㅌ"), "ㅌ": ("", "ㅌ"),
             "ㅈ": ("", "ㅊ"), "ㅊ": ("", "ㅊ"), "ㅂ": ("", "ㅍ"), "ㅍ": ("", "ㅍ"),
             "ㄺ": ("ㄹ", "ㅋ"), "ㄵ": ("ㄴ", "ㅊ"), "ㄼ": ("ㄹ", "ㅍ")}
_ASPIRATE = {"ㄱ": "ㅋ", "ㄷ": "ㅌ", "ㅂ": "ㅍ", "ㅈ": "ㅊ"}
_PALATAL = {"ㅑ": "ㅏ", "ㅒ": "ㅐ", "ㅕ": "ㅓ", "ㅖ": "ㅔ", "ㅛ": "ㅗ", "ㅠ": "ㅜ"}
_TENSE = {"ㄲ": "ㄱ", "ㄸ": "ㄷ", "ㅃ": "ㅂ", "ㅆ": "ㅅ", "ㅉ": "ㅈ"}


def split(syl: str):
    n = ord(syl) - 0xAC00
    return _I[n // 588], _V[n % 588 // 28], _F[n % 28]


def _is_syl(c: str) -> bool:
    return "가" <= c <= "힣"


def pronounce(word: str) -> str | None:
    """The standard pronunciation of one word worked out from its spelling, as
    [(initial, vowel, final)], or None where the rules don't settle it."""
    S = [list(split(c)) for c in word]
    n = len(S)
    for i in range(n - 1):
        f, (ni, nv, _) = S[i][2], S[i + 1]
        if f and ni == "ㅇ" and nv in "ㅣㅑㅕㅛㅠ":
            return None                         # ㄴ-insertion is possible (솜이불, 태평양), or 같이 [가치]
        if f in ("ㄼ", "ㄽ", "ㄾ", "ㄿ") or (f == "ㄺ" and ni != "ㅎ"):
            return None                         # 밟다 [밥따] but 넓다 [널따]; 닭고기 [닥꼬기] but 읽고 [일꼬]
        if f in ("ㅈ", "ㅊ", "ㄵ") and ni == "ㅎ":
            return None                         # 맞히다 [마치다] but 맞흥정 [마틍정]
        if ni == "ㅇ" and f and f not in "ㄱㄴㄹㅁㅂㅇㅎㄶㅀ":
            return None                         # 웃어 [우서] but 맛없다 [마덥따], 값이 [갑씨] but 값어치 [가버치]
        if (_NEUTRAL[f] == "ㄴ" and ni == "ㄹ") or (_NEUTRAL[f] == "ㄹ" and ni == "ㄴ" and f != "ㄹ"):
            return None                         # 신라 [실라] or 생산량 [생산냥]
    P = [list(s) for s in S]
    for i in range(n - 1):
        a, b = P[i], P[i + 1]
        f = a[2]
        if not f:
            continue
        if b[0] == "ㅇ":                         # linking
            if f in ("ㄶ", "ㅀ"):                  # 싫어 [시러]
                a[2], b[0] = "", _SPLIT[f][0]
            elif f == "ㅎ":
                a[2] = ""
            elif f != "ㅇ":
                a[2], b[0] = "", f
            continue
        if f in ("ㅎ", "ㄶ", "ㅀ") and b[0] in _ASPIRATE:   # 좋고 [조코]
            a[2], b[0] = ("" if f == "ㅎ" else _SPLIT[f][0]), _ASPIRATE[b[0]]
            continue
        if f in ("ㅎ", "ㄶ", "ㅀ") and b[0] == "ㅅ":         # 좋소 [조쏘]
            a[2] = "" if f == "ㅎ" else _SPLIT[f][0]
            continue
        if f in ("ㅎ", "ㄶ", "ㅀ") and b[0] == "ㄴ":         # 놓는 [논는], 않는 [안는]
            a[2] = "ㄴ" if f in ("ㅎ", "ㄶ") else "ㄹ"
            if f == "ㅀ":
                b[0] = "ㄹ"
            continue
        if b[0] == "ㅎ" and f in _H_BEFORE:                  # 축하 [추카], 맞히다 [마치다], 밝히다 [발키다]
            a[2], b[0] = _H_BEFORE[f]
            if b[0] == "ㅌ" and f in "ㄷㅌ" and b[1] == "ㅣ":
                b[0] = "ㅊ"                                    # 묻히다 [무치다]
            continue
        a[2] = _NEUTRAL[f]
        if b[0] == "ㄹ" and a[2] in "ㅁㅇㄱㄷㅂ":            # 종로 [종노], 백로 [뱅노], 핫라인 [한나인]
            b[0] = "ㄴ"
        if b[0] in "ㄴㅁ":                                    # 국민 [궁민]
            a[2] = {"ㄱ": "ㅇ", "ㄷ": "ㄴ", "ㅂ": "ㅁ"}.get(a[2], a[2])
        if a[2] == "ㄹ" and b[0] == "ㄴ":                    # 설날 [설랄]
            b[0] = "ㄹ"
    if P:
        P[-1][2] = _NEUTRAL[P[-1][2]]
    return "".join(chr(0xAC00 + (_I.index(i) * 21 + _V.index(v)) * 28 + _F.index(f)) for i, v, f in P)


def _rr(spelling: str, pron: str) -> str | None:
    if len(spelling) != len(pron) or not all(map(_is_syl, spelling + pron)):
        return None
    S = [split(c) for c in spelling]
    P = [list(split(c)) for c in pron]
    for i in range(1, len(P)):              # a pronunciation that leaves 놀이 unlinked: [밴놀이] baennori
        if P[i][0] == "ㅇ" and P[i - 1][2] not in ("", "ㅇ"):
            P[i][0], P[i - 1][2] = P[i - 1][2], ""
    out = []
    for i, (s, p) in enumerate(zip(S, P)):
        ini = p[0]
        # tensing isn't written (학교 [학꾜] hakgyo, 없이 [업씨] eopsi); a
        # consonant that moved from a double final is the one compared
        lax = s[0]
        if lax == "ㅇ" and i and S[i - 1][2]:
            lax = _SPLIT.get(S[i - 1][2], (None, S[i - 1][2]))[1]
        if i and ini in _TENSE and lax == _TENSE[ini]:
            ini = lax
        if p[2] not in R_F:
            return None
        if (i and s[0] == "ㅎ" and ini in "ㅋㅌㅍ" and not P[i - 1][2]
                and _NEUTRAL[S[i - 1][2]] == {"ㅋ": "ㄱ", "ㅌ": "ㄷ", "ㅍ": "ㅂ"}[ini]):
            out[-1] += R_F[_NEUTRAL[S[i - 1][2]]]            # 축하 chukha, 깨끗하다 kkaekkeuthada
            ini = "ㅎ"
        elif i and p[0] in _TENSE and not P[i - 1][2] and S[i - 1][2] == "ㅅ" and s[0] == _TENSE[p[0]]:
            out[-1] += "t"                                     # 사이시옷: 바닷가 badatga
        head = R_I[ini]
        if ini == "ㄹ" and i and P[i - 1][2] == "ㄹ":
            head = "l"                                         # 신라 Silla
        v = s[1]                                               # 희망 huimang, 기회 gihoe
        if ini in "ㅈㅉㅊ" and v in _PALATAL:
            v = _PALATAL[v]                                    # 가져 [가저] gajeo, 쟤 jae
        out.append(head + R_V[v] + R_F[p[2]])
    return "".join(out)


def romanize(word: str, pron: str | None = None) -> str | None:
    """RR for a word (spaces kept), from KRDict's standard pronunciation when
    given (the first if there are several), else from the spelling where the
    rules settle it; None when they don't."""
    word = word.strip()
    if not word or not re.fullmatch(r"[가-힣]+(?: [가-힣]+)*", word):
        return None
    if pron:
        pron = re.sub(r"[ː:\[\]]", "", pron.split("/")[0]).strip()
        if pron.replace(" ", "") and len(pron.replace(" ", "")) == len(word.replace(" ", "")):
            r = _rr(word.replace(" ", ""), pron.replace(" ", ""))
            if r:
                return _respace(word, r, pron.replace(" ", ""))
    parts = []
    for w in word.split(" "):
        p = pronounce(w)
        if p is None:
            return None
        r = _rr(w, p)
        if r is None:
            return None
        parts.append(r)
    return " ".join(parts)


def _respace(word: str, rr: str, pron: str) -> str:
    """Put a multi-word headword's spaces back into its romanisation."""
    if " " not in word:
        return rr
    out, k = [], 0
    for w in word.split(" "):
        r = _rr(w, pron[k:k + len(w)])
        k += len(w)
        if r is None:
            return rr
        out.append(r)
    return " ".join(out)
