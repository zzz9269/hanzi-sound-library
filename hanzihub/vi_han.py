"""chữ Hán for Sino-Vietnamese words (hải sản → 海產), from Wiktionary.

Two sources, both English Wiktionary (CC BY-SA), via kaikki.org:

* the Vietnamese entry's own etymology, ``{{vi-etym-sino|海|sea|產|product}}``
  ("Sino-Vietnamese word from 海產"): belongs to that one etymology;
* a Chinese entry's descendants, "Vietnamese: an toàn (安全)".

Accuracy first. A spelling is used only when it has one character per
syllable and each character's Sino-Vietnamese reading (Unihan kVietnamese,
MCPDict 越南) is that syllable. A descendant is used only when no Vietnamese
entry gives the word's characters, and when the Chinese entries agree on one
spelling (văn chương is listed under both 文章 and 紋章: neither is used).
"""
from __future__ import annotations

import itertools
import json
import re
import unicodedata
import zipfile
from pathlib import Path

from .sinoxenic import telex_to_vietnamese

ROOT = Path(__file__).resolve().parent.parent
_HAN = re.compile("^[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]+$")
_TONES = {"̀", "́", "̃", "̉", "̣"}


def syl_key(s: str) -> str:
    """hoà / hòa, thuỷ / thủy, lý / lí compare equal: the tone apart from where
    it is written, and final y as i."""
    d = unicodedata.normalize("NFD", s.lower().strip())
    tone = "".join(c for c in d if c in _TONES)
    base = unicodedata.normalize("NFC", "".join(c for c in d if c not in _TONES))
    base = re.sub(r"(?<=[^aeiouy])y$", "i", base) if len(base) > 1 else base
    return base + tone


def readings(kaikki_vi: Path | None = None) -> dict[str, set[str]]:
    """Every Sino-Vietnamese reading of each character."""
    R: dict[str, set[str]] = {}
    with zipfile.ZipFile(ROOT / "data" / "raw" / "unihan" / "Unihan.zip") as z:
        for line in z.open("Unihan_Readings.txt").read().decode("utf-8").splitlines():
            if "\tkVietnamese\t" in line:
                cp, _, val = line.split("\t")
                c = chr(int(cp[2:], 16))
                R.setdefault(c, set()).update(syl_key(v) for v in val.split())
    tsv = ROOT / "data" / "raw" / "mcpdict" / "output" / "越南.tsv"
    if tsv.exists():
        for line in tsv.read_text("utf-8").splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) >= 2:
                v = telex_to_vietnamese(parts[1])
                if v:
                    R.setdefault(parts[0], set()).add(syl_key(v))
    # Wiktionary's own: the entry "thuyết" is "Sino-Vietnamese reading of 說"
    if kaikki_vi and kaikki_vi.exists():
        with open(kaikki_vi, encoding="utf-8") as f:
            for line in f:
                if '"romanization"' not in line or "Sino-Vietnamese reading" not in line:
                    continue
                d = json.loads(line)
                for s in d.get("senses") or []:
                    for g in s.get("glosses") or []:
                        m = re.match(r"Sino-Vietnamese reading of ([^(“]+)", g)
                        if m:
                            for c in re.findall("[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]", m.group(1)):
                                R.setdefault(c, set()).add(syl_key(d["word"]))
    # MCPDict writes 説 絶, Wiktionary 說 絕: a character reads as its variants do
    var: dict[str, set[str]] = {}
    with zipfile.ZipFile(ROOT / "data" / "raw" / "unihan" / "Unihan.zip") as z:
        for line in z.open("Unihan_Variants.txt").read().decode("utf-8").splitlines():
            p = line.split("\t")
            if len(p) == 3 and p[1] in ("kZVariant", "kTraditionalVariant", "kSimplifiedVariant",
                                        "kSemanticVariant", "kSpecializedSemanticVariant"):
                a = chr(int(p[0][2:], 16))
                for v in re.findall(r"U\+([0-9A-F]+)", p[2]):
                    b = chr(int(v, 16))
                    var.setdefault(a, set()).add(b)
                    var.setdefault(b, set()).add(a)
    out = {}
    for c in set(R) | set(var):
        s = set(R.get(c, ()))
        for v in var.get(c, ()):
            s |= R.get(v, set())
        if s:
            out[c] = s
    return out


def syllables(word: str) -> list[str]:
    return re.findall(r"[^\W\d_]+", word)


def fits(word: str, han: str, R: dict[str, set[str]], own: bool = False) -> bool:
    """One character per syllable, each read as that syllable. For a word's
    own etymology (``own``), a character with no recorded reading at all
    passes: the tables have gaps (顏), and the entry itself names it."""
    syl, chars = syllables(word), list(han)
    if not _HAN.match(han) or len(syl) != len(chars):
        return False
    return all(syl_key(s) in R[c] if c in R else own for s, c in zip(syl, chars))


def traditional(han: str, hz: dict[str, str]) -> str:
    """Japanese forms some etymologies use (徳 焼 楽) → the traditional ones
    Vietnamese writes (德 燒 樂)."""
    return "".join(hz.get(c, c) for c in han)


def load_hz() -> dict[str, str]:
    p = Path(__file__).resolve().parent / "data" / "kanji_variants.json"
    try:
        return json.loads(p.read_text("utf-8")).get("trad", {})
    except (OSError, ValueError):
        return {}


def etym_han(d: dict) -> str:
    """The characters a Vietnamese entry's etymology names, or ""."""
    for t in d.get("etymology_templates") or []:
        if t.get("name") == "vi-etym-sino":
            a = t.get("args") or {}
            # 1, 3, 5 …: characters; 2, 4, 6 …: their glosses
            return "".join(a.get(str(i), "") for i in range(1, 20, 2))
    return ""


# {{vi-etym-sino|公主|hv=n|3=công chủ}}: "Non-Sino-Vietnamese reading of
# Chinese 公主 (SV: công chủ)", the word công chúa. Any of these flags, set to
# anything, makes parameter 3 the standard reading instead of characters.
_NON_SV = ("hv", "preMC", "nat")


def _alts(arg: str) -> list[str]:
    """倡/唱, 士, 仕 → each spelling; 倚; 奇; 其 (a list of guesses) → none."""
    if ";" in arg:
        return []
    return [x for x in re.split(r"\s*[/,，]\s*", arg.strip()) if _HAN.match(x)]


def etym_spellings(d: dict) -> list[tuple[str, bool]]:
    """Every spelling a Vietnamese entry's etymology names, with whether the
    word reads it the Sino-Vietnamese way:

    * 海 sea 產 product → 海產;
    * 四靈, then its parts 四 four 靈 spirit → 四靈;
    * 倡/唱 → both;
    * hv=n, công chúa from 公主 (SV công chủ) → 公主, not read as Sino-Vietnamese.
    """
    out: list[tuple[str, bool]] = []
    for t in d.get("etymology_templates") or []:
        if t.get("name") != "vi-etym-sino":
            continue
        a = t.get("args") or {}
        if any(a.get(f) for f in _NON_SV):
            out += [(x, False) for x in _alts(a.get("1", ""))]
            continue
        parts = [_alts(a[str(i)]) for i in range(1, 20, 2) if a.get(str(i))]
        if not parts or not all(parts):
            continue
        out += [(x, True) for x in parts[0]]
        if len(parts) > 1:
            out += [("".join(p), True) for p in itertools.product(*parts)][:6]
    return list(dict.fromkeys(out))


def attested(R: dict[str, set[str]], kaikki_vi: Path) -> dict[str, set[str]]:
    """R plus the readings Wiktionary's etymologies give a character in two
    different words or more. 命 is mạng in cách mạng, tính mạng and sinh mạng;
    潮 is trào in phong trào and cao trào; 主 is chúa in công chúa and Thiên
    Chúa. A reading seen in one word only is not enough: thoát y vũ names
    脫衣無, a slip for 舞, and phô trương thanh thế only repeats phô trương.
    Only words of two syllables or more count, and only where another of
    their syllables has its usual reading, so that the characters line up
    with the syllables."""
    seen: dict[tuple[str, str], set[str]] = {}
    with open(kaikki_vi, encoding="utf-8") as f:
        for line in f:
            if "vi-etym-sino" not in line:
                continue
            d = json.loads(line)
            syl = syllables(d.get("word") or "")
            if len(syl) < 2 or d.get("pos") == "romanization":
                continue
            for h, _ in etym_spellings(d):
                if len(h) != len(syl):
                    continue
                keys = [syl_key(s) for s in syl]
                new = [(c, k) for c, k in zip(h, keys) if k not in R.get(c, ())]
                if len(new) < len(syl):
                    for p in new:
                        seen.setdefault(p, set()).add(" ".join(keys))
    out = {c: set(v) for c, v in R.items()}
    for (c, k), words in seen.items():
        # phô trương thanh thế repeats phô trương: one word, not two
        own = [w for w in words if not any(o != w and f" {o} " in f" {w} " for o in words)]
        if len(own) >= 2:
            out.setdefault(c, set()).add(k)
    return out


# {{com|vi|sân|bay|t1=yard, field|t2=to fly}}: the parts a compound is made of
_COMPOUND = ("com", "compound", "com+", "af", "affix")
_TAG = re.compile(r"<[^>]+>")
_HAN_RUN = re.compile("[㐀-鿿豈-﫿\U00020000-\U0003ffff]+")


def _keys(text: str) -> list[str]:
    return [syl_key(s) for s in syllables(text)]


def compound_parts(d: dict) -> list[tuple[str, str, str]]:
    """The parts a Vietnamese entry's etymology says the word is made of, when
    they spell the word, each with the gloss given there and the characters
    named there, if any: sân bay → sân "yard, field" + bay "to fly";
    sân bay quốc tế → sân bay "airport" + quốc tế 國際 "international".
    Nothing when the parts aren't the word's own syllables (mã độc names
    mã nguồn + độc hại, the words it was clipped from)."""
    w = d.get("word") or ""
    for t in d.get("etymology_templates") or []:
        if t.get("name") not in _COMPOUND:
            continue
        a = t.get("args") or {}
        out = []
        for i in range(2, 40):
            raw = a.get(str(i))
            if raw is None:
                break
            raw = _TAG.sub("", raw).split("#")[0].strip()
            if not raw:
                continue
            gloss, han = a.get(f"t{i - 1}") or a.get(f"gloss{i - 1}") or "", ""
            hm = _HAN_RUN.search(gloss)                    # t1=價, price
            if hm:
                han, gloss = hm.group(0), _HAN_RUN.sub("", gloss).strip(" ,;:")
            m = re.match(r"^(.*?)\s*\((.*)\)$", raw)        # quốc tế (國際, “international”)
            if m:
                raw, inner = m.group(1).strip(), m.group(2)
                hm = _HAN_RUN.search(inner)
                han = han or (hm.group(0) if hm else "")
                gm = re.search(r"“([^”]*)”", inner)
                gloss = gloss or (gm.group(1) if gm else "")
            out.append((raw, gloss.strip(), han))
        if len(out) > 1 and _keys(" ".join(p for p, _, _ in out)) == _keys(w):
            return out
    return []


def _senses(text: str) -> set[str]:
    """"goods; product (merchandise)" → {"goods", "product"}"""
    text = re.sub(r"\([^)]*\)", "", text.lower())
    out = set()
    for x in re.split(r"[,;:/]", text):
        x = re.sub(r"^(a|an|the)\s+", "", x.strip(" .\"'“”"))
        if len(x) > 2:
            out.add(x)
    return out


def part_spelling(blocks: list[dict], gloss: str) -> list[str] | None:
    """The characters of one part of a compound, from the part's own entry
    (its meaning blocks, each with its spellings "a" and senses "s"): the
    spelling all its meanings share, or else the one whose meaning is the
    gloss the compound gives for it (âm "sound" → 音, not 陰 "yin"). [] when
    the part has none, None when which one can't be told (bao is 包 in every
    meaning, but nghỉ "to rest" and nghỉ "he" are spelled differently)."""
    spell = lambda b: tuple(f for f, _ in b.get("a") or [])
    sets = {spell(b) for b in blocks}
    if len(sets) == 1:
        return list(sets.pop())
    want = _senses(gloss)
    hits = {spell(b) for b in blocks
            if want & set().union(*(_senses(s.get("g", "")) for s in b.get("s") or []))}
    if len(hits) == 1:
        return list(hits.pop())
    return None


def slice_parts(word: str, han: str, parts: list[str]) -> list[str] | None:
    """A compound's own spelling, cut where its parts are: 律國際 for luật quốc
    tế → 律, 國際. None unless it has one character per syllable."""
    n = [len(syllables(p)) for p in parts]
    if not _HAN.match(han) or len(han) != len(syllables(word)) or sum(n) != len(han):
        return None
    out, i = [], 0
    for k in n:
        out.append(han[i:i + k])
        i += k
    return out


# a borrowing written with characters ({{bor|vi|ltc|消化}}, {{der|vi|ja|経済}}),
# not a colloquial one read the Cantonese or Mandarin way (xá xíu 叉燒)
_LOAN_SOURCES = {"zh", "ltc", "lzh", "och", "ja"}


def loan_spellings(d: dict) -> list[str]:
    """The characters of a word borrowed from Literary or Middle Chinese, or
    from Sino-Japanese, that the entry's etymology names."""
    out = []
    for t in d.get("etymology_templates") or []:
        a = t.get("args") or {}
        if t.get("name") in ("bor", "bor+", "lbor", "der", "der+") and a.get("2") in _LOAN_SOURCES:
            h = (a.get("3") or "").strip().rstrip("/")
            if _HAN.match(h) and h not in out:
                out.append(h)
    return out


def descendants(src: Path) -> dict[str, set[str]]:
    """Vietnamese word → the Chinese spellings whose entries list it."""
    out: dict[str, set[str]] = {}
    with open(src, encoding="utf-8") as f:
        for line in f:
            if '"Vietnamese"' not in line:
                continue
            d = json.loads(line)
            for ds in d.get("descendants") or []:
                if ds.get("lang") == "Vietnamese" and ds.get("word"):
                    han = (ds.get("roman") or "").strip()
                    if _HAN.match(han):
                        out.setdefault(ds["word"].strip().lower(), set()).add(han)
    return out


# ------------------------------------------------- Nôm Na Việt word list --
# rime-nom-viet (MIT, © 2025 Nôm Na Việt), an input-method word list:
# ~/hanzi-dict-src/rime-nom-viet/nom_viet.dict.yaml, pinned by its COMMIT
# file. Nôm has no standard spelling, and the list agrees with Wiktionary only
# about 6 times in 10, so it is used only for words Wiktionary gives nothing
# for, only when exactly one of its spellings passes the reading check, and
# it is labelled with its source.
NNV_LABEL = "Nôm · Nôm Na Việt"


def telex_syllable(tok: str) -> str:
    """Telex with the tone key anywhere (``boojc`` → ``bộc``)."""
    def ok(v):          # f j w z aren't Vietnamese letters: a tone key left in
        return v if v and not re.search(r"[fjwz]", v) else ""
    v = ok(telex_to_vietnamese(tok))
    if v:
        return v
    for i, ch in enumerate(tok):
        if i > 0 and ch in "sfrxj":
            v = ok(telex_to_vietnamese(tok[:i] + tok[i + 1:] + ch))
            if v:
                return v
    return ""


def word_key(word: str) -> str:
    return " ".join(syl_key(s) for s in syllables(word))


def nnv_words(path: Path) -> dict[str, set[str]]:
    """quốc ngữ word key → the Nôm Na Việt spellings of words of 2+ syllables."""
    out: dict[str, set[str]] = {}
    if not path.exists():
        return out
    body = path.read_text("utf-8").split("\n...\n", 1)[-1]
    for line in body.splitlines():
        r = line.split("\t")
        if len(r) < 2 or " " not in r[1] or not _HAN.match(r[0]):
            continue
        syl = [telex_syllable(t) for t in r[1].split()]
        if all(syl) and len(syl) == len(r[0]):
            out.setdefault(" ".join(syl_key(s) for s in syl), set()).add(r[0])
    return out


def nom_readings(R: dict[str, set[str]], kaikki_vi: Path) -> dict[str, set[str]]:
    """R plus Wiktionary's own Nôm for one-syllable words (mây → 𩄲): what a
    Nôm character can be read as."""
    out = {c: set(v) for c, v in R.items()}
    with open(kaikki_vi, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            w = d.get("word") or ""
            if len(syllables(w)) != 1 or d.get("pos") == "romanization":
                continue
            for fm in d.get("forms") or []:
                c = fm.get("form", "")
                if "CJK" in (fm.get("tags") or []) and len(c) == 1:
                    out.setdefault(c, set()).add(syl_key(w))
    return out
