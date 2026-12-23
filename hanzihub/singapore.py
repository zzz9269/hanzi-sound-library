"""Singaporean Hokkien readings.

Wiktionary's Hokkien readings carry place codes, and ``sg`` is Singapore. About
440 characters have it on their own page and about 2,700 words have it on
theirs; a word also shows how each of its characters is read, which brings the
characters with a Singapore reading to about 1,850. For the rest, the Hokkien
readings of other places are ranked by how those places agree with Singapore
where Singapore is recorded.

Every reading says which it is::

    ""   recorded for Singapore on the character's own page, or, with an
         example word, inside a word recorded for Singapore
    "g"  general Hokkien: given for Hokkien at large, not for Singapore
    "f"  worked out: places differ, and this is the likeliest for Singapore

    python -m hanzihub.singapore            # rebuild the table, print the score
    python -m hanzihub.singapore --fetch    # fetch the Wiktionary pages first

The table is committed, so the web build needs neither the network nor
scikit-learn.
"""
from __future__ import annotations

import collections
import json
import re
import sys
import time
import unicodedata

from .paths import DATA_DIR, RAW_DIR

COLUMN = "Hokkien (Singapore)"
PAGES = RAW_DIR / "wiktionary" / "singapore.json"      # {title: [[mn, mn_note], …]}
TABLE = DATA_DIR / "singapore.json"
API = "https://en.wiktionary.org/w/api.php"

# From Wikipedia's "Singaporean Hokkien" tables, in Pe̍h-ōe-jī: words Wiktionary
# has no Singapore reading for. Rows whose tones contradict every other source
# (清 tseng, 厝 tshū, 山 suānn) are left out.
WIKIPEDIA = {
    "死景": "sí-kéng", "活景": "oa̍h-kéng", "掠無球": "lia̍h-bô-kiû", "俏母": "chhiò-bú",
    "舊早": "kū-chá", "鬥跤手": "tàu-kha-chhiú", "當今": "tong-kim", "定著": "tiāⁿ-tio̍h",
    "食風": "chia̍h-hong", "無便": "bô-piàn", "雪文": "sap-bûn", "按怎": "án-chóaⁿ",
    "冷": "léng", "英": "eng", "政": "chèng", "明": "bêng", "零": "lêng",
}

_PLACES = ["", "ml", "xm", "qz", "zz", "tw", "jj", "ph", "pn", "ha", "na", "km", "tp", "lk", "tn",
           "kh", "hc", "mg", "sx", "yl", "tc", "ct", "zp", "ly", "yc", "kl", "dh", "ta"]
_MAIN = {"xm", "qz", "zz", "tw"}
MAX_SHOWN = 5


def norm(s: str) -> str:
    return unicodedata.normalize("NFC", s.replace("#", "").strip().lstrip("-").lower())


# --------------------------------------------------------------- fetching --
def fetch() -> None:
    import requests

    from .sources.wiktionary_zhpron import _templates
    from .scrapers import _HTML_COMMENT_RE, _split_top_pipes
    s = requests.Session()
    s.headers["User-Agent"] = "hanzi-dictionary-build/1.0 (generic client)"

    def api(**p):
        p.update(action="query", format="json", formatversion="2", maxlag="5")
        for i in range(8):
            try:
                r = s.post(API, data=p, timeout=90)
                d = r.json()
                if r.ok and "error" not in d:
                    return d
            except (requests.RequestException, ValueError):
                pass
            time.sleep(4 * (i + 1))
        raise SystemExit("Wiktionary didn't answer")

    titles, off = [], 0
    while off is not None:
        d = api(list="search", srlimit=500, srprop="", srnamespace=0, sroffset=off,
                srsearch=r'insource:"zh-pron" insource:/[=,\/]sg[,:]/')
        titles += [x["title"] for x in d["query"]["search"]]
        off = d.get("continue", {}).get("sroffset")
    out = {}
    for i in range(0, len(titles), 50):
        d = api(prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 50]))
        for p in d["query"]["pages"]:
            if "revisions" in p:
                text = p["revisions"][0]["slots"]["main"]["content"]
                rows = _params(_HTML_COMMENT_RE.sub("", text), _templates, _split_top_pipes)
                if rows:
                    out[p["title"]] = rows
        time.sleep(0.5)
    save_pages(out)


def _params(text, templates, split) -> list[list[str]]:
    """[[mn, mn_note]] of each zh-pron that has a Singapore reading."""
    rows = []
    for tpl in templates(text, "zh-pron"):
        kv = dict((x.split("=", 1) + [""])[:2] for x in split(tpl.strip()[2:-2]) if "=" in x)
        kv = {k.strip(): v.strip() for k, v in kv.items()}
        if any("sg" in codes for codes, _ in _groups(kv.get("mn", ""))):
            rows.append([kv["mn"], kv.get("mn_note", "")])
    return rows


def save_pages(out: dict) -> None:
    PAGES.write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False, indent=0), "utf-8")


# ---------------------------------------------------------------- reading --
def _groups(mn: str):
    for g in (mn or "").split("/"):
        m = re.match(r"\s*([a-z]+(?:,[a-z]+)*):(.+)$", g)
        yield (set(m[1].split(",")), m[2].strip()) if m else (set(), g.strip())


def _syllables(word: str, form: str):
    """The word's characters with their syllables, or [] when they don't pair
    up (今仔日 kiaⁿ-ji̍t is a contraction)."""
    han = [c for c in word if not re.match(r"[，,、·\s]", c)]
    syl = [norm(x) for x in re.split(r"[-\s,，]+", form) if x]
    ok = len(syl) == len(han) and all(ord(c) > 0x2E7F for c in han)
    return list(zip(han, syl)) if ok else []


def recorded() -> tuple[dict, dict]:
    """``(own, words)``: ``{char: [(reading, "v"|"l"|"")]}`` from characters'
    own pages and ``{word: [form, …]}`` from words' pages."""
    from .build_web import TW_PLACES, min_note_info
    own, words = {}, {}
    for title, rows in json.loads(PAGES.read_text("utf-8")).items():
        for mn, note in rows:
            sg, tw = min_note_info(note, ("singapore",)), min_note_info(note, TW_PLACES)
            for codes, form in _groups(mn):
                if "sg" not in codes:
                    continue
                if re.search(r"[\u2e80-\u9fff]", form):     # 仔 "sg:仔": see that page
                    continue
                if len(title) == 1:
                    r = norm(form)
                    k = sg.get(r, {}).get("k") or tw.get(r, {}).get("k") or ""
                    if r not in (x for x, _ in own.setdefault(title, [])):
                        own[title].append((r, k))
                else:
                    f = unicodedata.normalize("NFC", form.replace("#", ""))
                    if f not in words.setdefault(title, []):
                        words[title].append(f)
    for w, f in WIKIPEDIA.items():
        f = unicodedata.normalize("NFC", f)
        if len(w) == 1:
            own.setdefault(w, [(f, "")])
        else:
            words.setdefault(w, [f])
    return own, words


def in_words(words: dict) -> dict[str, dict[str, list[str]]]:
    """``{char: {syllable: [word, …]}}``"""
    out: dict = collections.defaultdict(lambda: collections.defaultdict(list))
    for w, forms in words.items():
        for f in forms:
            for c, s in _syllables(w, f):
                if w not in out[c][s]:
                    out[c][s].append(w)
    return out


# ------------------------------------------------------------ working out --
def candidates(raw: list[dict]) -> dict[str, dict]:
    """Every Hokkien reading of a character with where it is said."""
    from .build_web import _min_groups, min_note_info, taiwanese_readings
    tw = [norm(r) for r, _ in taiwanese_readings(raw)]
    out: dict = {}
    for ti, t in enumerate(raw or []):
        info = min_note_info(t.get("mn_note", ""), ("singapore",))
        groups = _min_groups(t.get("mn", ""))
        mixed = any(c for c, _ in groups)
        for j, (codes, r) in enumerate(groups):
            i, f = info.get(r, {}), norm(r)
            if not re.fullmatch(r"[^\W\d_]+", "".join(
                    c for c in unicodedata.normalize("NFD", f) if not unicodedata.combining(c))):
                continue
            o = out.setdefault(f, {"at": set(), "ti": ti, "j": j, "k": i.get("k", ""),
                                   "rare": i.get("rare", False), "mixed": mixed})
            o["at"] |= {""} if not codes else codes - {"sg"}
    for f, o in out.items():
        o["tw"] = tw.index(f) if f in tw else 5
        o["n"] = len(out)
        o["gen"] = bool(o["at"] & {"", "ml"}) or _MAIN <= o["at"]
    return out


def _features(form: str, o: dict, strata: set) -> list[float]:
    at = o["at"]
    bare = "".join(c for c in unicodedata.normalize("NFD", form) if not unicodedata.combining(c))
    return [float(x) for x in (
        *(p in at for p in _PLACES), len(at), o["ti"], min(o["j"], 6), o["ti"] == o["j"] == 0,
        o["k"] == "v", o["k"] == "l", o["rare"], o["mixed"], min(o["tw"], 5), o["tw"] == 0,
        o["n"], o["n"] == 1, "v" in strata and o["k"] == "l", "ir" in bare,
        bool(re.search(r"er[hn]?$", bare)), _MAIN <= at, len(at & {"tp", "kh", "tn", "tc"}))]


def _model():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=0.3))


def _table(cands: dict):
    rows = [(c, f, _features(f, o, {x["k"] for x in fs.values()}))
            for c, fs in cands.items() for f, o in fs.items()]
    return [(c, f) for c, f, _ in rows], [x for *_, x in rows]


def _said(own, by_word) -> dict[str, set]:
    said = {c: {r for r, _ in rs} for c, rs in own.items()}
    for c, d in by_word.items():
        said.setdefault(c, set()).update(d)
    return said


def _word_ranks() -> dict[str, int]:
    """``{word: frequency rank}``, to show an everyday word as the example."""
    import gzip
    p = DATA_DIR / "dict" / "zh.jsonl.gz"
    if not p.exists():
        return {}
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return {e["h"]: e["f"] for e in map(json.loads, f) if e.get("f")}


def build() -> dict:
    from .old_min import add_same
    from .sources import wiktionary_zhpron
    own, words = recorded()
    by_word = in_words(words)
    said = _said(own, by_word)
    cands = {c: x for c, v in wiktionary_zhpron.load().items() if (x := candidates(v.get("_min") or []))}
    rank = _word_ranks()
    keys, X = _table(cands)
    known = [i for i, (c, _) in enumerate(keys) if c in said]
    m = _model().fit([X[i] for i in known], [keys[i][1] in said[keys[i][0]] for i in known])
    prob: dict = collections.defaultdict(dict)
    for (c, f), p in zip(keys, m.predict_proba(X)[:, 1]):
        prob[c][f] = p

    chars = {}
    for c in sorted(set(said) | set(cands)):
        cs, uses = cands.get(c, {}), by_word.get(c, {})
        n = {f: len(ws) for f, ws in uses.items()}
        # the reading most of Singapore's words have goes first
        rows = [[f, "", "", k] for f, k in sorted(own.get(c, []), key=lambda x: (-n.get(x[0], 0), x[1] == "l"))]
        have = {r[0] for r in rows}
        for f, ws in sorted(uses.items(), key=lambda x: -len(x[1])):
            # heard in one word only, and nowhere else in Hokkien: that word's own quirk
            if f in have or (len(ws) == 1 and f not in cs and (rows or len(uses) > 1)):
                continue
            rows.append([f, "", min(ws, key=lambda w: (len(w) > 3, rank.get(w, 10**9), len(w))), cs.get(f, {}).get("k", "")])
        if c not in own:
            ranked = sorted(prob.get(c, {}).items(), key=lambda x: -x[1])
            for i, (f, p) in enumerate(ranked):
                if f not in {r[0] for r in rows} and (p >= (0.5 if uses else 0.4) or (i == 0 and not rows)):
                    rows.append([f, "g" if cs[f]["gen"] else "f", "", cs[f]["k"]])
        # a page's separate words each keep their general reading (為 ûi "to do",
        # ūi "because")
        for ti in sorted({o["ti"] for o in cs.values()} - {cs[r[0]]["ti"] for r in rows if r[0] in cs}):
            f = max((f for f, o in cs.items() if o["ti"] == ti and o["gen"] and not o["rare"]),
                    key=lambda f: prob[c][f], default=None)
            if f and len(rows) < MAX_SHOWN and f not in {r[0] for r in rows}:
                rows.append([f, "g", "", cs[f]["k"]])
        # only everyday readings recorded: the general bookish one as well (方 png,
        # and hong as in 東方), and the other way round
        strata = {r[3] for r in rows}
        if strata & {"v", "l"}:
            for f, o in cs.items():
                if o["k"] in {"v", "l"} - strata and o["gen"] and not o["rare"] and f not in {r[0] for r in rows}:
                    rows = rows[:MAX_SHOWN - 1] + [[f, "g", "", o["k"]]]
                    break
        if rows:
            chars[c] = rows[:MAX_SHOWN]
    return {"chars": add_same(chars), "words": dict(sorted(words.items()))}


def score() -> dict:
    """Hide each character's Singapore readings, work them out, compare."""
    import numpy as np
    from sklearn.model_selection import GroupKFold

    from .sources import wiktionary_zhpron
    own, words = recorded()
    by_word = in_words(words)
    said = _said(own, by_word)
    load = wiktionary_zhpron.load()
    cands = {c: x for c in sorted(said) if (x := candidates(load.get(c, {}).get("_min") or []))}
    keys, X = _table(cands)
    X, y = np.array(X), np.array([f in said[c] for c, f in keys])
    at = {c: i for i, c in enumerate(cands)}
    g = np.array([at[c] for c, _ in keys])
    p = np.zeros(len(y))
    for tr, te in GroupKFold(8).split(X, y, g):
        p[te] = _model().fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    best: dict = {}
    for (c, f), q, ok in zip(keys, p, y):
        if q > best.get(c, (-1,))[0]:
            best[c] = (q, f, ok)
    full = {c for c in best if c in own or sum(map(len, by_word.get(c, {}).values())) >= 5}
    sets = {"one Hokkien reading everywhere": [c for c in best if len(cands[c]) == 1],
            "general": [c for c in full if cands[c][best[c][1]]["gen"]],
            "worked out": [c for c in full if not cands[c][best[c][1]]["gen"]],
            "well recorded": list(full), "all": list(best)}
    return {k: (sum(bool(best[c][2]) for c in cs), len(cs)) for k, cs in sets.items()}


def load() -> dict:
    return json.loads(TABLE.read_text("utf-8")) if TABLE.exists() else {"chars": {}, "words": {}}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--fetch" in sys.argv:
        fetch()
    t = build()
    TABLE.write_text(json.dumps(t, ensure_ascii=False, separators=(",", ":")), "utf-8")
    kinds = collections.Counter("recorded" if not rs[0][1] else {"g": "general", "f": "worked out"}[rs[0][1]]
                                for rs in t["chars"].values())
    print(f"{len(t['chars']):,} characters: {dict(kinds)}; {len(t['words']):,} words")
    for k, (a, b) in score().items():
        print(f"  {k}: first pick right {a}/{b} ({100 * a / b:.1f}%)")
