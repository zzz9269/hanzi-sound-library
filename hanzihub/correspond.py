"""Sound correspondences, counted from the app's own data: what each Middle
Chinese initial and rhyme became in each variety, e.g. 泥 n- → kan-on d- in
most kanji (男 dan) but n- in others (年 nen). The family tree shows them as
the evidence behind a sound change, and #/sounds lets you browse them.

Only clear cases count: a character with one Middle Chinese reading and one
reading in the variety (for Hokkien, one literary 文讀 reading), so a reading
is never set against the wrong source. Written to web/data/corr.json by
build_web. The initials and finals here must match web/js/phono.js, which
splits the reading on screen (tests/test_phono.py compares them).
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict

LANGS = ("goon", "kanon", "ko", "vi", "cmn", "yue", "nan", "hak")
TOP, EXAMPLES = 8, 24
_MARKS = re.compile("[\u0300-\u0304\u0306\u0307\u0309-\u030d\u0323]")
_POS = re.compile(r"^(.)([開合]?)([一二三四])([ABC]?)(.+?)([平上去入])$")


def _bare(s: str) -> str:
    return unicodedata.normalize("NFC", _MARKS.sub("", unicodedata.normalize("NFD", s)))


# -- Japanese (modern kana) --
_KANA = {k: (c, "aiueo"[i]) for c, ks in {
    "k": "かきくけこ", "g": "がぎぐげご", "s": "さしすせそ", "z": "ざじずぜぞ", "t": "たちつてと", "d": "だぢづでど",
    "n": "なにぬねの", "h": "はひふへほ", "b": "ばびぶべぼ", "p": "ぱぴぷぺぽ", "m": "まみむめも", "r": "らりるれろ",
    "": "あいうえお"}.items() for i, k in enumerate(ks)}
_KANA.update({"や": ("y", "a"), "ゆ": ("y", "u"), "よ": ("y", "o"), "わ": ("w", "a"), "ゐ": ("w", "i"),
              "ゑ": ("w", "e"), "を": ("w", "o")})
_JA_CODA = {"": "", "ん": "n", "う": "u", "い": "i", "く": "ku", "き": "ki", "つ": "tsu", "ち": "chi", "ふ": "fu", "っ": "t"}


def split_ja(kana: str):
    h = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in kana)
    h = re.sub(r"[.\-・]", "", h)
    if not h or h[0] not in _KANA:
        return None
    ini, vow = _KANA[h[0]]
    i, med = 1, ""
    if len(h) > 1 and h[1] in "ゃゅょ":
        med, vow, i = "y", {"ゃ": "a", "ゅ": "u", "ょ": "o"}[h[1]], 2
    coda = _JA_CODA.get(h[i:])
    return None if coda is None else (ini, med + vow + coda)


# -- Korean --
_K_I = "k kk n t tt l m p pp s ss - c cc ch kh th ph h".replace("-", "").split(" ")
_K_V = "a ae ya yae eo e yeo ye o wa wae oe yo u weo we wi yu eu ui i".split()
_K_F = {0: "", 1: "k", 4: "n", 8: "l", 16: "m", 17: "p", 21: "ng"}


def split_ko(syl: str):
    c = ord(syl[0]) - 0xAC00 if len(syl) == 1 else -1
    if not 0 <= c < 11172 or c % 28 not in _K_F:
        return None
    return _K_I[c // 588], _K_V[c % 588 // 28] + _K_F[c % 28]


# -- Vietnamese --
_V_I = re.compile("(ngh|ng|nh|ch|gh|gi(?=[aăâeêoôơuư])|kh|ph|th|tr|q(?=u)|[bcdđghklmnrstvx])?")
_V_R = re.compile("([ou](?=[aăâeêơyi]))?(iê|yê|uô|ươ|ia|ua|ưa|[aăâeêioôơuưy])(ng|nh|ch|[ctpmniyou])?")
_V_R2 = re.compile("()(u|y|i|a|o|ê|ơ|ư|â)([iyou])")


def split_vi(t: str):
    s = re.sub("[\u0300\u0301\u0303\u0309\u0323]", "", unicodedata.normalize("NFD", t.lower()))
    s = unicodedata.normalize("NFC", s)
    ini = _V_I.match(s).group(1) or ""
    r = s[len(ini):]
    if not (_V_R.fullmatch(r) or _V_R2.fullmatch(r)):
        return None
    return {"ngh": "ng", "gh": "g", "q": "c", "k": "c"}.get(ini, ini), r


# -- Mandarin --
_C_R = re.compile("([iuü](?=[aeoê]))?([aeoiuüê])(ng|[nrio]|u)?")
_C_FULL = {"iu": "iou", "ui": "uei", "un": "uen", "ün": "üen", "in": "ien", "ing": "ieng", "ong": "ueng", "iong": "üeng"}


def split_cmn(t: str):
    s = _bare(re.sub("[ǖǘǚǜ]", "ü", t.lower()))
    if s.startswith("yu"):
        s = "ü" + s[2:]
    elif s.startswith(("yi", "wu")):
        s = s[1:]
    elif s[:1] == "y":
        s = "i" + s[1:]
    elif s[:1] == "w":
        s = "u" + s[1:]
    ini = re.match("(zh|ch|sh|[bpmfdtnlgkhjqxrzcs])?", s).group(1) or ""
    r = s[len(ini):]
    if ini in ("j", "q", "x") and r[:1] == "u":
        r = "ü" + r[1:]
    r = _C_FULL.get(r, r)
    return (ini, r) if _C_R.fullmatch(r) else None


# -- Cantonese --
_Y = re.compile("(gw|kw|ng(?=.*[aeiou])|m(?=.*[aeiou])|[bpfdtnlgkhzcsjw])?(aa|oe|eo|yu|[aeiou])?(ng|[ptkmniu])?")


def split_yue(t: str):
    m = _Y.fullmatch(re.sub("[1-6]$", "", t.lower()))
    return (m.group(1) or "", (m.group(2) or "") + (m.group(3) or "")) if m and (m.group(2) or m.group(3)) else None


# -- Hokkien (POJ), Hakka (PFS) --
_P = re.compile("(chh|tsh|kh|ph|th|ch|ts|ng(?=.*[aeiouɔ])|[pbmkghjlnstfvy](?=.*[aeiouɔṳmn]))?"
                "([iu](?=[aeouiɔ])|o(?=[ae]))?([aeiouɔṳ])?([iu])?(ⁿ)?(ng|[ptkhmn])?(ⁿ)?")


def split_poj(t: str):
    s = _bare(t.lower().replace("·", "\u0358")).replace("o\u0358", "ɔ")
    m = _P.fullmatch(s)
    if not m or not (m.group(3) or m.group(6)):
        return None
    g = [x or "" for x in m.groups()]
    return g[0], g[1] + g[2] + g[3] + (g[4] or g[6]) + g[5]


# -- Middle Chinese (Baxter's reading in IPA): initial and final --
_MC = re.compile("((?:[tdʈɖ]͡[szɕʑʂʐ]|[ptkbdgʈɖmnŋɲɳszɕʑʂʐxɣʔl])ʰ?)?(.+?)[¹²³⁴]*")


def split_mc(t: str):
    ini, fin = _MC.fullmatch(t).groups()
    if not ini and fin[0] == "j":                 # 以: the y- itself is the initial
        ini, fin = "j", fin[1:]
    return ini or "", fin.replace("ʷ", "")


SPLIT = {"goon": split_ja, "kanon": split_ja, "ko": split_ko, "vi": split_vi, "cmn": split_cmn,
         "yue": split_yue, "nan": split_poj, "hak": split_poj}
_COLS = {"ko": "Korean (Hangul)", "vi": "Vietnamese", "cmn": "Mandarin", "yue": "Cantonese", "nan": "Hokkien", "hak": "Hakka"}


def mc_keys(pos: str) -> tuple[str, str] | None:
    """泥開一覃平 → ("泥", "開一覃"); the entering tone has its own rhymes: 開一覃入."""
    m = _POS.match(pos or "")
    if not m:
        return None
    ini, hu, div, cls, rime, tone = m.groups()
    return ini, f"{hu}{div}{cls}{rime}" + ("入" if tone == "入" else "")


# Initials that act alike on the vowel after them (陽: 良 liáng, 張 zhāng, 莊
# zhuāng, 方 fāng), for counting a rhyme in the same setting
PLACES = ("幫滂並明", "端透定", "泥孃來", "知徹澄", "精清從心邪", "莊初崇生俟", "章昌常書船", "日", "見溪羣疑", "曉匣", "影云以")
SINITIC = {"cmn", "yue", "nan", "hak"}


def settings_of(pos: str, lang: str) -> tuple[str, str]:
    """The settings a sound is counted in: 並三B庚平 → ("並三B平", "幫滂並明三B庚").
    An initial splits by division (並 → p- or f-) and, in Chinese varieties, by
    平 or not (並 → p- or b-)."""
    ini, rime = mc_keys(pos)
    tone = ("平" if pos[-1] == "平" else "仄") if lang in SINITIC else ""
    return pos[:-2] + tone, next((p for p in PLACES if ini in p), ini) + rime


def readings_of(e: dict, colidx: dict) -> dict[str, str]:
    """{language: the character's one reading there}, unclear cases left out."""
    out, v = {}, e.get("v", {})
    for lang, col in _COLS.items():
        rs = [r for r in v.get(colidx[col], []) if not r.get("m")]
        if lang == "nan" and any(r.get("k") for r in rs):
            rs = [r for r in rs if r.get("k") == "l"]
        if len(rs) == 1:
            out[lang] = rs[0]["t"]
    on = (e.get("jt") or {}).get("o") or {}
    for lang, typ in (("goon", "goon"), ("kanon", "kan'on")):
        # an older spelling's types can be a selection (share_ja_types)
        rs = [k for k, ts in on.items() if typ in ts.split(",")]
        if len(rs) == 1:
            out[lang] = rs[0]
    return out


def correspondences(entries: dict, colidx: dict, rank) -> dict:
    """{"ini": {母: {lang: {"n": total, "r": [[reflex, count, examples]…]}}},
    "rime": {…}, "mc": {"ini": {母: IPA}, "rime": {韻: IPA}}}, examples
    commonest first. "ie" and "re" count initials and rhymes again, each in its
    own setting (settings_of), where there are four characters or more."""
    pos_col, ipa_col = colidx["Middle Chinese (position)"], colidx["Middle Chinese (Baxter)"]
    mc = {"ini": defaultdict(Counter), "rime": defaultdict(Counter)}
    got = {k: defaultdict(lambda: defaultdict(lambda: defaultdict(list))) for k in ("ini", "rime", "ie", "re")}
    for ch, e in entries.items():
        ps = e.get("v", {}).get(pos_col, [])
        keys = mc_keys(ps[0]["t"]) if len(ps) == 1 else None
        if not keys:
            continue
        ipa = e["v"].get(ipa_col, [])
        if len(ipa) == 1:
            for kind, key, x in zip(("ini", "rime"), keys, split_mc(ipa[0]["t"])):
                mc[kind][key][x] += 1
        for lang, t in readings_of(e, colidx).items():
            sp = SPLIT[lang](t)
            if sp:
                got["ini"][keys[0]][lang][sp[0]].append(ch)
                got["rime"][keys[1]][lang][sp[1]].append(ch)
                ie, re_ = settings_of(ps[0]["t"], lang)
                got["ie"][ie][lang][sp[0]].append(ch)
                got["re"][re_][lang][sp[1]].append(ch)
    out = {}
    for kind, by_key in got.items():
        out[kind] = {}
        few = kind in ("ie", "re")
        for key, langs in sorted(by_key.items()):
            for lang in LANGS:
                rs = langs.get(lang)
                if not rs or (few and sum(map(len, rs.values())) < 4):
                    continue
                top = sorted(rs.items(), key=lambda x: (-len(x[1]), x[0]))
                out[kind].setdefault(key, {})[lang] = {
                    "n": sum(len(x) for x in rs.values()),
                    "r": [[r, len(cs), "".join(sorted(cs, key=lambda c: (rank(c), c))[:6 if few else EXAMPLES])] for r, cs in top[:4 if few else TOP]]}
    out["mc"] = {kind: {k: c.most_common(1)[0][0] for k, c in sorted(d.items())} for kind, d in mc.items()}
    return out


# --------------------------------------------------------- reconstructions --
# Fields of MCPDict's 廣韻 table, in the order its source header names them
# (小韻號 … 切韻拼音 白一平拼音 古韻羅馬字 有女羅馬字 高本漢 王力1957 王力1985 李榮 …):
# output column "音標" is those 18 fields, then the rhyme position.
SYSTEMS = {4: "Karlgren 高本漢", 5: "Wang Li 王力 (1957)", 6: "Wang Li 王力 (1985)", 7: "Li Rong 李榮",
           8: "Shao Rongfen 邵榮芬", 9: "Pulleyblank 蒲立本", 10: "Zhengzhang Shangfang 鄭張尚芳",
           11: "Pan Wuyun 潘悟雲 (2000)", 13: "Pan Wuyun 潘悟雲 (2023)"}


def reconstructions(path) -> dict:
    """{"systems": [name…], "pos": {音韻地位: [form…]}}: each scholar's value for
    each rhyme position. A few positions carry a stray value in one rhyme
    entry, so the commonest one is taken; a tie is left blank."""
    votes = defaultdict(lambda: [Counter() for _ in SYSTEMS])
    with open(path, encoding="utf-8") as f:
        for line in f:
            cells = line.rstrip("\n").split("\t")
            p = cells[1].split("/") if len(cells) > 1 else []
            if line.startswith("#") or len(p) != 24:
                continue
            for c, k in zip(votes[p[18]], SYSTEMS):
                c[p[k]] += 1
    out = {}
    for pos, cs in sorted(votes.items()):
        row = []
        for c in cs:
            top = c.most_common(2)
            row.append("" if len(top) > 1 and top[0][1] == top[1][1] else top[0][0])
        out[pos] = row
    return {"systems": list(SYSTEMS.values()), "pos": out}
