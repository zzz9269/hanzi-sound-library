"""Tables for writing Korean in mixed script (나는 來日 圖書館에 간다) and
Vietnamese in Hán tự and chữ Nôm (𣈜𣈕 碎 ...) on the Translate page. ``web/js/mixed.js`` does the reading; this only lists, for each
Korean word, the hanja of each word spelled that way.

``ko.json``:
  ``w``  hangul → its hanja form (``"圖書館"``, ``"先生님"``), or, where words of
         different origin share the spelling, ``[[form, words that mean it,
         learner level], …]`` with ``""`` for a native word (의사: 醫師 "doctor
         physician …", 意思 "mind intention …").
  ``v``  the same for the stems of verbs and adjectives (공부하 → 工夫하).
  ``n``  native words, ``s`` native stems: known, and left in hangul.
  ``r``  rarer words that look like a commoner one with a particle (배가: 倍加
         "doubling", or 배 "boat" + 가).
  ``m``  ``[means, level]`` of words with one origin that something else can
         look like (사고: 事故 "accident", or 사다 "buy" + 고).
  ``k``  the same for common native verbs.

Levels are the Korean Basic Dictionary's (1 beginner, 2, 3; 9 none), one per
origin, saved by ``save_levels`` in ``data/raw/krdict/ko_levels.json``.

``vi.json``: ``w`` word key → ``[[characters, means, source], …]``, one per
meaning written differently (năm 𢆥 "year", 𠄼 "five"); source "p" is worked out
from the word's parts, "n" from Nôm Na Việt. Keys are syllables with the tone as
a number (``viKey``), so hoà and hòa, lý and lí are the same.

Nôm never had one standard spelling: Wiktionary lists what old texts use, and
gives 㝵 first for both người "person" and ngày "day". Among the spellings it
attests, the one Nôm Na Việt's word list weighs most is used (người 𠊛, ngày 𣈜),
saved by ``save_nom`` in ``data/raw/nom/weights.json``.
"""
from __future__ import annotations

import gzip
import json
import re
import unicodedata
from collections import OrderedDict

from . import paths

DICT = paths.DATA_DIR / "dict"
LEVELS = paths.RAW_DIR / "krdict" / "ko_levels.json"
NOM = paths.RAW_DIR / "nom" / "weights.json"
_HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
_HANGUL = re.compile(r"[가-힣]+")
_MIXED = re.compile(r"[가-힣\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]+")
_STOP = set("""a an the of to in on at by for with from and or not be is are was been being as it its one's one
someone something somebody oneself that which who whom whose this these those such used use word words means mean
refer refers prefix suffix noun verb bound do does make makes made have has having certain other another thing things
person people state act kind type way when where into about than more very etc usually especially also so etc. can
get go come put take give up out off over under after before during between among through one two each any all some""".split())


def _means(d: dict) -> str:
    """The English words of a sense block, its glosses first."""
    out: OrderedDict[str, None] = OrderedDict()
    for key in ("g", "n"):
        for s in d["s"]:
            for w in re.findall(r"[a-z]{3,}", (s.get(key) or "").lower()):
                if w not in _STOP:
                    out.setdefault(w)
        if key == "g":
            out["|"] = None                       # glosses | definition words
    return " ".join(list(out)[:40])


# how a two- or three-syllable verb form can end (사고, 가지, 감기, 보기, 가요)
_VERB_END = set("고지기자면니나게는은을던며라다러서도가요해어아야세데건군네걸든")


def _short(means: str) -> str:
    g, _, d = means.partition("|")
    return " ".join(g.split()[:8] + ["|"] + d.replace("|", " ").split()[:5])


def _form(d: dict, h: str) -> str:
    return next((a[0] for a in d.get("a", []) if a[1] == "hanja" and _MIXED.fullmatch(a[0])
                 and len(a[0]) == len(h)), "")


def save_levels(src) -> int:
    """``{word: {hanja form or "": level}}`` for graded words, from the list
    ``hanzihub.krdict`` fetched (``src``/krdict/list.jsonl)."""
    from . import ko_hanja
    rank, out = {"초급": 1, "중급": 2, "고급": 3}, {}
    for line in open(src / "krdict" / "list.jsonl", encoding="utf-8"):
        try:
            it = json.loads(line)
        except ValueError:
            continue
        w = it["word"].strip()
        if _HANGUL.fullmatch(w):
            han = ko_hanja.from_origin(w, it["origin"])
            f = han[0] if han and _MIXED.fullmatch(han[0]) and len(han[0]) == len(w) else ""
            kind = "v" if w.endswith("다") and it.get("pos") in ("동사", "형용사", "보조 동사", "보조 형용사") else "n"
            lv = rank.get(it["grade"], 9)
            o = out.setdefault(w, {})
            o[kind + f] = min(lv, o.get(kind + f, 9))
    out = {w: o for w, o in sorted(out.items()) if min(o.values()) < 9}
    LEVELS.parent.mkdir(parents=True, exist_ok=True)
    LEVELS.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    return len(out)


# Words KRDict lists without an origin that mixed script does write in hanja
# (Wiktionary has it for the same meaning). Its others are only etymologies,
# never written so (응 應 "yes", 황소 黃소 "bull"), and stay in hangul.
_KO_ALSO = {"차": "茶", "동전": "銅錢", "홍수": "洪水", "무책임": "無責任", "팔각형": "八角形",
            "입대하다": "入隊하다", "장터": "場터", "누이동생": "누이同生", "담요": "毯요"}


def _senses(e: dict, lv: dict) -> list[tuple[str, str, str, int]]:
    """``[(form or "", "n" or "v", means, level)]``, one per origin. KRDict
    decides where it has the word (Wiktionary's rarer homographs would only add
    doubt), and Wiktionary adds its glosses for the same origins."""
    kr = [d for d in e["d"] if d["src"] == "KRDict"]
    out: OrderedDict[tuple[str, str], list] = OrderedDict()
    also = _KO_ALSO.get(e["h"]) if kr and any(not _form(d, e["h"]) for d in kr) else None
    for d in kr or e["d"]:
        verb = e["h"].endswith("다") and (d.get("p") or "") in ("verb", "adjective", "adj", "auxiliary verb", "auxiliary adjective")
        form = _form(d, e["h"])
        if also and not form:
            form = also
            lv = {**lv, ("v" if verb else "n") + also: lv.get("v" if verb else "n", 9)}
        out.setdefault((form, "v" if verb else "n"), []).append(d)
    for d in e["d"] if kr else ():
        if d["src"] != "KRDict":
            k = (_form(d, e["h"]), "v" if e["h"].endswith("다") and d.get("p") in ("verb", "adj") else "n")
            if k in out and (k[0] or len(out) == 1):
                out[k].append(d)
    return [(f, k, _means({"s": [s for d in ds for s in d["s"]]}), lv.get(k + f, 9)) for (f, k), ds in out.items()]


def ko_table() -> dict:
    w, v, native, stems = {}, {}, set(), set()
    level, means, kin = {}, {}, {}
    graded = json.loads(LEVELS.read_text("utf-8"))
    with gzip.open(DICT / "ko.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            h = e["h"]
            if not _HANGUL.fullmatch(h):
                continue
            kr = any(d["src"] == "KRDict" for d in e["d"])
            every = _senses(e, graded.get(h, {}))
            for kind, table, plain in (("n", w, native), ("v", v, stems)):
                ss = [(f, m, lv) for f, k, m, lv in every if k == kind]
                key = h[:-1] if kind == "v" else h
                # a word only Wiktionary has, in one syllable, is too rare to trust
                if not ss or not key or (not kr and len(key) == 1):
                    continue
                best = min(lv for *_, lv in ss)
                if kind == "n":
                    level[h] = best
                    means[h] = " ".join(m for _, m, _ in ss)
                if not any(f for f, *_ in ss):
                    plain.add(key)
                    if kind == "v" and best < 9:
                        kin[key] = [ss[0][1], best]
                elif len(ss) == 1:
                    table[key] = ss[0][0][:-1] if kind == "v" else ss[0][0]
                else:
                    table[key] = [[f[:-1] if kind == "v" and f else f, m, lv] for f, m, lv in ss]
    nouns = w.keys() | native
    rare = {x for x in w if 2 <= len(x) <= 3 and x[-1] in "가의로이은는도만나에과와을를고며" and x[:-1] in nouns
            and level[x] > level[x[:-1]]}
    return {"w": w, "v": v, "n": " ".join(sorted(native - w.keys())), "s": " ".join(sorted(stems - v.keys())),
            "r": " ".join(sorted(rare)), "k": kin,
            "m": {x: [_short(means[x]), level[x]] for x in sorted(w) if isinstance(w[x], str)
                  and (x in rare or len(x) == 1 or len(x) <= 3 and x[-1] in _VERB_END)}}


# -------------------------------------------------------------- Vietnamese --
_TONE = {"\u0300": "2", "\u0301": "5", "\u0303": "4", "\u0309": "3", "\u0323": "6"}
_OLD = {"obsolete", "archaic", "historical", "dated", "rare", "only in compounds", "uncommon"}


# Common words where Wiktionary's old-text spellings leave out the usual one,
# or give only characters no font has: the word list's own.
_NOM_TOP = {"với": "貝", "ra": "𦋦", "vì": "爲", "và": "吧", "cùng": "共", "ngồi": "𡎢", "xem": "䀡", "đợi": "待", "làm việc": "𫜵役",
            "người ta": "𠊛些"}

# "inside" is 𥪝 in the word list; Wiktionary's 工 only stands for its sound.
_NOM_SWAP = {("trong", "工"): "𥪝"}

# Everyday words that are spelled more than one way, and the one meant unless
# the sentence says otherwise (đường 塘 "road", 糖 "sugar"). With "!" it is
# always that one: the others are rare, or the same word over again.
_VI_USUAL = """
tôi 碎! là 羅! cô 姑! đó 妬! được 得! lại 吏! thì 時! ai 埃! các 各! để 底! nhau 僥! hay 咍! mẹ 媄! chó 㹥! mèo 猫! chim 𪀄!
bà 婆! sau 𡢐! trong 𥪝 cần 懃 bằng 平 qua 過 chỉ 只 thật 實 điều 條 thứ 次 sao 牢 cách 格 thế 勢 hết 歇 thường 常 tự 自
đồ 圖 mùa 務 báo 報 ngôi 𡾵 bản 版 bài 排 thành 成 tất 悉 mang 芒 tàu 艚 động 動 vụ 務 dành 停 thương 傷 mơ 麻 kiếm 劍
bận 絆 vui 𢝙 trai 𤳇 tính 併 sống 𤯩 câu 句 giá 價 sáng 𠓇 hàng 行 thôi 催 hoa 花 chết 𣩂 nhỏ 𡮈 hạt 曷 bánh 餅 cao 高
tốt 卒 từ 自 tiền 錢 ba 𠀧 nước 渃 đường 塘 thích 適 trường 場 phòng 房 biển 𣷷 tên 𠸜 mùi 味 bóng 䏾 thư 書 nhận 認
áo 襖 bộ 部 bò 𤙭 ga 𥩤 kéo 矯 tắt 㴽 cắt 割 lát 𣋛 bảng 榜 vàng 鐄
xanh 青 đá 𥒥 bàn 盤 dao 刀 chiều 朝 ấm 蔭 sâu 溇 giỏi 㩡 gây 𨠳 trang 庄 giày 𩌂 năm 𠄼 thơ 詩 bức 幅 mai 枚 bay 拜
"""


def vi_key(word: str) -> str:
    """``Hoà bình`` → ``hoa2 binh2``: the same as viKey in mixed.js."""
    out = []
    for syl in re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", word.lower())):
        d = unicodedata.normalize("NFD", syl)
        tone = "".join(_TONE[c] for c in d if c in _TONE) or "1"
        base = unicodedata.normalize("NFC", "".join(c for c in d if c not in _TONE))
        out.append((re.sub(r"(?<=[^aeiouy])y$", "i", base) if len(base) > 1 else base) + tone)
    return " ".join(out)


def _telex(code: str) -> str:
    """Nôm Na Việt writes the tone after the vowel (``boosn`` bốn)."""
    from . import vi_han
    m = re.fullmatch(r"([^aeiouy]*(?:gi|qu)?[aeiouyw]+)([sfrxj])([a-z]+)", code)
    return vi_han.telex_syllable(m[1] + m[3] + m[2] if m else code)


def save_nom(src) -> int:
    """``{syllable key: {character: weight}}`` from Nôm Na Việt's list."""
    body = (src / "rime-nom-viet" / "nom_viet.dict.yaml").read_text("utf-8").split("\n...\n", 1)[-1]
    out: dict[str, dict[str, int]] = {}
    for line in body.splitlines():
        r = line.split("\t")
        if len(r) < 3 or len(r[0]) != 1 or not _HAN.match(r[0]) or not r[2].isdigit():
            continue
        s = _telex(r[1])
        if s and int(r[2]) > 55:                       # 55 is the list's "no data"
            o = out.setdefault(vi_key(s), {})
            o[r[0]] = max(int(r[2]), o.get(r[0], 0))
    NOM.parent.mkdir(parents=True, exist_ok=True)
    NOM.write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False, separators=(",", ":")), "utf-8")
    return len(out)


def vi_table() -> dict:
    nom = json.loads(NOM.read_text("utf-8"))
    words: dict[str, list] = {}
    with gzip.open(DICT / "vi.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            e = json.loads(line)
            key = vi_key(e["h"])
            syl = key.split()
            if not 1 <= len(syl) <= 6:
                continue
            groups: OrderedDict[str, list] = OrderedDict()
            for d in e["d"]:
                if d.get("p") in ("character", "romanization", "syllable", "punct", "symbol"):
                    continue
                fs = [(a[0], a[1]) for a in d.get("a", []) if len(a[0]) == len(syl) and all(map(_HAN.match, a[0]))]
                form, src = "", ""
                if fs:
                    # the attested spelling the word list weighs most, else the first
                    # (of two the list doesn't have, the one more fonts have)
                    w = lambda x: (sum(nom.get(k, {}).get(c, 0) for k, c in zip(syl, x[0])), -max(map(ord, x[0])) >> 16)
                    fs = [x for x in fs if all(ord(c) < 0x30000 for c in x[0])] or fs     # no font has those yet
                    top = max(fs, key=w)
                    # a longer word's first spelling stands unless its characters are
                    # hardly known for it (bánh mì 𥹘𫗗, 餅麵); a name's always does
                    if fs[0][1] != "Hán Nôm" or len(syl) > 1 and (e["h"][0].isupper() or w(top)[0] < w(fs[0])[0] + 15):
                        top = fs[0]
                    form = top[0]
                    src = "p" if "part" in top[1] else "n" if "Na Việt" in top[1] else ""
                old = all(_OLD & set(s.get("l", [])) for s in d["s"])
                groups.setdefault(form, []).append((d, src, old))
            if not groups:
                continue
            rows = [[form, _means({"s": [s for d, *_ in ds for s in d["s"]]}), ds[0][1], all(o for *_, o in ds)]
                    for form, ds in groups.items()]
            if any(not r[3] for r in rows):
                rows = [r for r in rows if not r[3]]      # drop obsolete senses beside living ones
            # one spelling and senses without any: the same word (phải 沛 "right", "must")
            if len([r for r in rows if r[0]]) == 1:
                one = next(r for r in rows if r[0])
                rows = [[one[0], " ".join(r[1].replace("|", " ") for r in rows), one[2], False]]
            # a given name or a surname beside an ordinary word is no real choice
            if len(rows) > 1:
                named = {f for f, ds in groups.items() if all(d.get("p") == "name" for d, *_ in ds)}
                rows = [r for r in rows if r[0] not in named] or rows
            for r in rows:
                r[0] = _NOM_SWAP.get((e["h"], r[0]), r[0])
            if e["h"] in _NOM_TOP:
                rows = [[_NOM_TOP[e["h"]], " ".join(r[1].replace("|", " ") for r in rows), "n"]]
            words.setdefault(key, [])
            words[key] += [r[:3] for r in rows if r[0] not in [x[0] for x in words[key]]]
    # a syllable Wiktionary gives no spelling for: the word list's, when one
    # stands well clear of the rest (vì 為, họ 户)
    for key, rows in words.items():
        if " " not in key and not any(r[0] for r in rows):
            c = sorted(nom.get(key, {}).items(), key=lambda x: -x[1])
            if c and c[0][1] >= 70 and (len(c) == 1 or c[0][1] >= c[1][1] + 5):
                rows[:] = [[c[0][0], " ".join(r[1] for r in rows), "n"]]
    usual = {}
    for m in re.finditer(r"(\S+) (\S)(!?)", _VI_USUAL):
        rows = words.get(k := vi_key(m[1]), [])
        if not any(r[0] == m[2] for r in rows):
            continue                                  # tests/test_translate.py says which
        if len(rows) > 1 and m[3]:
            rows[:] = [[m[2], "", next(r[2] for r in rows if r[0] == m[2])]]
        elif len(rows) > 1:
            usual[k] = m[2]
    return {"u": usual, "w": {k: ([r[0], "", r[2]] if len(rows) == 1 and (r := rows[0]) else rows) for k, rows in words.items()}}


def build(out_dir) -> dict[str, int]:
    out = out_dir / "tr"
    out.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for name, table in (("ko", ko_table()), ("vi", vi_table())):
        p = out / f"{name}.json"
        p.write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")), "utf-8")
        sizes[name] = p.stat().st_size
    return sizes
