"""Export the dictionaries (data/dict/<lang>.jsonl.gz, made by
hanzihub.dictionary) for the web app. Called from hanzihub.build_web; needs
nothing beyond the standard library, so it runs in CI.

Layout under web/data/ (one index per language, so each language can be
downloaded for offline use on its own):
  d/<lang>/<n>.json       full entries, ENTRY_SHARD per file, in commonness order
  d/<lang>/s<n>.json      one-line summaries [headword, reading, gloss, other meanings?],
                          SUM_SHARD per file, for result lists
  x/<lang>/<bucket>.json  search keys of 2+ characters, bucketed by a hash of
                          the key's first two characters: {key: [code, …]}
  x1/<lang>/<bucket>.json single-character keys: {char: {"e": [code, …],
                          "p": [id, …] of the commonest words starting with it}}
  dict.json               languages, counts, sizes, shard sizes
  dict-files.json         per language: shard counts and the buckets that
                          exist, for "Use offline"
A code is id * 5 + score (score 0 headword … 4 English elsewhere; see _keys);
ids count from 0 in commonness order within a language. Keys are folded (see
fold): lower case, no accents or tone marks, no spaces or punctuation, so
"Nǐ hǎo", "ni3hao3" and "nihao" all meet at "nihao"; CJK, kana and hangul are
kept as written.
web/js/dict.js must fold and hash exactly the same way.
"""
from __future__ import annotations

import collections
import gzip
import hashlib
import heapq
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DICT_DIR = ROOT / "data" / "dict"
LANGS = ["zh", "ja", "ko", "vi"]
ENTRY_SHARD = 400
SUM_SHARD = 1000
BUCKETS = 2048       # x/ buckets (2+ character keys)
BUCKETS1 = 256       # x1/ buckets (single characters): few files to download
PER_KEY = 60          # refs kept per key and language
PREFIX_TOP = 80       # refs kept per single-character prefix

_STOP = set("a an the of to in on at for by with from as or and is be sb sth one's "
            "something somebody someone etc used also".split())


def fold(s: str) -> str:
    """Search-key folding, mirrored in web/js/dict.js."""
    s = unicodedata.normalize("NFC", s.lower())
    if re.search(r"[a-zà-ỹđ]", s):
        s = s.replace("đ", "d").replace("ü", "u").replace("ǚ", "u")
        s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
        s = re.sub(r"[^a-z぀-ヿ㐀-鿿가-힯\U00020000-\U0003ffff]", "", s)
    else:
        s = re.sub(r"[\s·・\-'’,.!?。，、！？()（）]", "", s)
    return s


def bucket(key: str, n: int = BUCKETS) -> str:
    """FNV-1a over the UTF-16 code units of the key's first two characters,
    mod n (BUCKETS, or BUCKETS1 for single characters)."""
    head = "".join(list(key)[:2]).encode("utf-16-le")
    h = 0x811C9DC5
    for i in range(0, len(head), 2):
        h ^= head[i] | (head[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return format(h % n, "03x")


def _gloss(e: dict) -> str:
    for b in e.get("d", []):
        for s in b.get("s", []):
            g = re.sub(r"\s*\([^)]*\)", "", s.get("g", "")).strip(" ;,")
            if g:
                return g[:70]
    return ""


def _more(e: dict) -> list:
    """The other meanings English search finds the entry by (the senses _keys
    reads), so the list can show the one that matched: 수렴 is found by
    "convergence", its second meaning, not by "collection"."""
    first, out = _gloss(e), []
    for b in e.get("d", []):
        for s in b.get("s", [])[:6]:
            g = re.sub(r"\s*\([^)]*\)", "", s.get("g", "")).strip(" ;,")[:70]
            if g and g != first and g not in out:
                out.append(g)
    return out


def _summary(lang: str, e: dict) -> list:
    """[headword, reading, gloss] and, when it has others, its other meanings."""
    s = [e["h"], _reading(lang, e), _gloss(e)]
    more = _more(e)
    return [*s, more] if more else s


def _reading(lang: str, e: dict) -> str:
    r = e.get("r", {})
    if lang == "zh":
        return " · ".join(x for x in ((r.get("m") or [""])[0], (r.get("y") or [""])[0]) if x)
    if lang == "ja":
        return (r.get("kana") or [""])[0]
    if r.get("nom") or r.get("hv"):        # a Vietnamese character entry: 𤌄 chả · chử
        return " · ".join([*r.get("nom", [])[:3], *r.get("hv", [])[:2]])
    # Korean: hanja · romanisation; Vietnamese: chữ Hán / Nôm. When the
    # etymologies disagree (사랑) the list shows none rather than a wrong one.
    forms = {json.dumps(b.get("a") or []) for b in e.get("d", [])}
    han = " ".join(f for f, _ in e.get("a", [])[:2]) if len(forms) == 1 or e.get("ah") else ""
    return " · ".join(x for x in (han, (r.get("rom") or [""])[0]) if x)


def _keys(lang: str, e: dict):
    """(key, score) pairs an entry is found under; lower scores list first.
    0 headword · 1 other spelling or reading · then English: 2 the word is a
    whole gloss ("school" → 學校), 3 in the first sense, 4 anywhere else."""
    yield e["h"], 0
    for form, _ in e.get("a", []):
        yield form, 1
    r = e.get("r", {})
    for k in ("m", "y", "kana", "rom", "nom", "hv"):
        for v in r.get(k, []):
            yield v, 1
    best = {}
    n = 0
    for b in e.get("d", []):
        for s in b.get("s", [])[:6]:
            raw = s.get("g", "").lower()
            g = re.sub(r"\([^)]*\)", " ", raw)
            # a whole, unqualified gloss: "school", "to love" (not "school (of
            # thought)"); a classifier note isn't a qualifier: 學校 "school (CL:所[suo3])"
            bare = re.sub(r"\s*\((?:cl|classifier)\b[^)]*\)", "", raw)
            whole = {re.sub(r"^(to|a|an|the) ", "", x.strip()) for x in re.split(r"[;,]", bare) if "(" not in x}
            for w in re.findall(r"[a-z][a-z'\-]+", g):
                if w in _STOP or len(w) < 2:
                    continue
                sc = 2 if (w in whole and n == 0) else 3 if (w in whole or n == 0) else 4
                if sc < best.get(w, 9):
                    best[w] = sc
            n += 1
    yield from best.items()


_GLOSS_STOP = _STOP | set("being person thing state act way kind form".split())


def _words(b: dict) -> set:
    return {w for s in b.get("s", []) for w in re.findall(r"[a-z]{3,}", s.get("g", "").lower())} - _GLOSS_STOP


def split_homographs(e: dict, lang: str = "ko") -> list[dict]:
    """One entry per word: Korean 동화 holds 童話 "children's story" and 同化
    "assimilation", which are different words. When an entry's meanings name
    different hanja (or Hán tự / Nôm) and no character is shared between
    them, each spelling becomes its own entry, in the order it first comes
    (KRDict's commonest first); meanings with no characters make one more.
    Entry-wide extras (level, frequency, example sentences, pronunciation)
    stay with the first. Spellings that share a character (Nôm variants of
    one word: ở 於扵唹 / 於扵菸) are left together."""
    blocks = e.get("d") or []
    groups: dict[str, list] = {}
    for b in blocks:
        groups.setdefault(json.dumps(b.get("a") or [], ensure_ascii=False), []).append(b)
    if lang == "ko":
        # spellings of one word from two sources (KRDict 女동생, Wiktionary
        # 女同生) agree wherever both use hanja: one group, both spellings
        from .ko_hanja import compatible
        merged: dict[str, list] = {}
        for k, bs in groups.items():
            forms = [f for f, _ in json.loads(k)]
            into = next((m for m in merged if m != "[]" and forms and any(
                compatible(f, g) for f in forms for g, _ in json.loads(m))), None)
            if into is None:
                merged[k] = list(bs)
                continue
            have = json.loads(into)
            both = have + [x for x in json.loads(k) if x[0] not in {f for f, _ in have}]
            merged[json.dumps(both, ensure_ascii=False)] = merged.pop(into) + bs
        groups = merged
    sets = [{f for f, _ in json.loads(k)} for k in groups if k != "[]"]
    if not sets or any(a & b for i, a in enumerate(sets) for b in sets[i + 1:]):
        return [e]
    if lang == "vi" and len(sets) < 2:   # Wiktionary's Vietnamese meanings without
        return [e]                       # Nôm are mostly the same word's: left as they were
    # a meaning without characters (KRDict gives none for 편지 "letter") joins
    # the one spelling whose meanings share a word with it; 사랑 "love" shares
    # none with 舍廊 "guest room" and stays apart
    bare = []
    for b in groups.pop("[]", []):
        hits = [k for k, bs in groups.items() if _words(b) & set().union(*map(_words, bs))]
        (groups[hits[0]] if len(hits) == 1 else bare).append(b)
    if bare:
        groups["[]"] = bare
    groups = dict(sorted(groups.items(), key=lambda kv: min(blocks.index(b) for b in kv[1])))
    if len(groups) == 1:                # one word after all: its spelling is agreed
        return [{**e, "a": json.loads(next(iter(groups))), "ah": 1}]
    out = []
    for k, bs in groups.items():
        x = {"h": e["h"], "d": bs}
        r = {kk: v for kk, v in (e.get("r") or {}).items() if kk == "rom"}
        if r:
            x["r"] = r
        forms = json.loads(k)
        if forms:
            x["a"] = forms
            x["ah"] = 1
        if not out:                     # the first keeps what belongs to the whole headword
            x = {**{kk: v for kk, v in e.items() if kk not in ("d", "a")}, **x}
            x["r"] = e.get("r") or {}
        out.append(x)
    return out


def link_parts(entries: list[dict], lang: str) -> None:
    """A compound's parts ("pt": [part, gloss, characters]) get the ref of
    their own entry as a fourth item: the one spelled with those characters
    when the part is split into homographs (bay 拜 "to fly", not bay 𨭍
    "trowel"), else the one whose meaning is the gloss, else "" (several
    could be meant: the app searches for it). No fourth item: no entry."""
    from .vi_han import _senses
    idx: dict[str, list[int]] = {}
    for i, e in enumerate(entries):
        idx.setdefault(e["h"], []).append(i)

    def means(e, gloss):
        want = _senses(gloss)
        return bool(want) and any(want & _senses(s.get("g", "")) for b in e.get("d") or [] for s in b.get("s") or [])

    for e in entries:
        for b in e.get("d") or []:
            for p in b.get("pt") or []:
                w, g, chars = p[:3]
                ids = next((idx[k] for k in dict.fromkeys((w, w.lower(), w.capitalize(), w.strip("-")))
                            if k in idx), [])
                if not ids:
                    continue
                if len(ids) > 1:
                    pick = [i for i in ids if set(chars) & {f for f, _ in entries[i].get("a") or []}]
                    if len(pick) != 1:
                        pick = [i for i in ids if means(entries[i], g)]
                    ids = pick if len(pick) == 1 else []
                p[3:] = [f"{lang}{ids[0]}" if ids else ""]


def export(out: Path, verbose: bool = True) -> dict:
    meta = {"langs": {}, "entryShard": ENTRY_SHARD, "sumShard": SUM_SHARD, "buckets": BUCKETS,
            "buckets1": BUCKETS1}
    files = {}
    for lang in LANGS:
        p = DICT_DIR / f"{lang}.jsonl.gz"
        if not p.exists():
            continue
        entries = [json.loads(l) for l in gzip.open(p, "rt", encoding="utf-8")]
        if lang in ("ko", "vi"):
            entries = [x for e in entries for x in split_homographs(e, lang)]
        if lang == "vi":
            link_parts(entries, lang)
        if lang == "zh":                # words recorded for Singaporean Hokkien
            from . import singapore
            sg = singapore.load()
            sg = {**{c: [r[0] for r in rs if not r[1] and not r[2]] for c, rs in sg["chars"].items()}, **sg["words"]}
            for e in entries:
                if sg.get(e["h"]):
                    e["r"] = {**(e.get("r") or {}), "sg": sg[e["h"]][:4]}
        # every file of the language carries this build's stamp (an array's
        # last item, an index's "" key; dict.json has it as langs[lang].t), so
        # the app can tell a file from another build: ids are positions, and
        # an index from one build read with summaries from another lists the
        # wrong words (a page left open across an update caches the new file
        # under the old version)
        stamp = hashlib.sha1(json.dumps(entries, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:10]
        size = 0
        d = out / "d" / lang
        for i in range(0, len(entries), ENTRY_SHARD):
            size += _dump(d / f"{i // ENTRY_SHARD}.json", [*entries[i:i + ENTRY_SHARD], stamp])
        for i in range(0, len(entries), SUM_SHARD):
            size += _dump(d / f"s{i // SUM_SHARD}.json",
                          [*(_summary(lang, e) for e in entries[i:i + SUM_SHARD]), stamp])
        # key -> heap of the PER_KEY best (score, id); entries come in
        # commonness order, so ties keep the commoner word
        keys: dict[str, list] = {}
        for i, e in enumerate(entries):
            mine = {}
            for k, sc in _keys(lang, e):
                fk = fold(k)
                if fk and sc < mine.get(fk, 9):
                    mine[fk] = sc
            for fk, sc in mine.items():
                h = keys.setdefault(fk, [])
                item = (-sc, -i)                     # max-heap on (score, id)
                if len(h) < PER_KEY:
                    heapq.heappush(h, item)
                elif item > h[0]:
                    heapq.heapreplace(h, item)
        # 2+ character keys → hashed buckets; single characters → x1 with a
        # "starts with" list built from every key's first character
        multi = collections.defaultdict(dict)
        single = collections.defaultdict(dict)
        starts = collections.defaultdict(set)
        for k, h in keys.items():
            ranked = sorted((-sc, -ni) for sc, ni in h)
            codes = [i * 5 + sc for sc, i in ranked]
            if len(k) == 1:
                single[bucket(k, BUCKETS1)].setdefault(k, {})["e"] = codes
            else:
                multi[bucket(k)][k] = codes
                starts[k[0]].update(i for sc, i in ranked[:3] if sc < 2)
        for ch, ids in starts.items():
            single[bucket(ch, BUCKETS1)].setdefault(ch, {})["p"] = sorted(ids)[:PREFIX_TOP]
        for b, m in multi.items():
            size += _dump(out / "x" / lang / f"{b}.json", {"": stamp, **m})
        for b, m in single.items():
            size += _dump(out / "x1" / lang / f"{b}.json", {"": stamp, **m})
        meta["langs"][lang] = {"count": len(entries), "bytes": size, "t": stamp}
        files[lang] = {"d": -(-len(entries) // ENTRY_SHARD), "s": -(-len(entries) // SUM_SHARD),
                       "x": "".join(sorted(multi)), "x1": "".join(sorted(single))}
        if verbose:
            print(f"[web] dictionary {lang}: {len(entries):,} entries, {size / 1e6:.0f} MB")
    _dump(out / "dict-files.json", files)
    # each character's other spellings in each language, so 审查, 審查 and 審査
    # all find the same word (build_kanji_variants.py)
    kv = Path(__file__).resolve().parent / "data" / "kanji_variants.json"
    if kv.exists():
        t = json.loads(kv.read_text("utf-8"))
        meta.update({k: t[k] for k in ("kj", "hz", "kh", "vh")})
    _dump(out / "dict.json", meta)
    return meta


DICT_PREFIXES = ("d/", "x/", "x1/", "dict.json", "dict-files.json")


def is_dict_file(rel: str) -> bool:
    """Web data paths that belong to the dictionary (versioned on their own)."""
    return rel.startswith(DICT_PREFIXES)


def _dump(p: Path, obj) -> int:
    p.parent.mkdir(parents=True, exist_ok=True)
    b = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    p.write_bytes(b)
    return len(b)
