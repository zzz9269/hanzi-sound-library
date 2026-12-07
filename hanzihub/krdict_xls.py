"""The Korean Basic Dictionary's own full export (xls_20230601), as published
on Hugging Face (hac541309/basic_korean_dict, CC BY-SA, one row per meaning,
each row flattened to "표제어: …, 구분: …, 용례: …").

It stands in for hanzihub.krdict's slow ``view`` stage: example phrases,
sentences and dialogues, and idioms. Words, hanja and English still come from
the API word list (list.jsonl, newer); a meaning takes the export's examples
only when the export has the same headword with the same Korean definition,
so a definition KRDict has reworded since 2023 simply gets none.

    ~/hanzi-dict-src/krdict-hf/krdict-20230601.parquet
"""
from __future__ import annotations

import collections
import re
from pathlib import Path

FILE = Path.home() / "hanzi-dict-src" / "krdict-hf" / "krdict-20230601.parquet"

_LANGS = "몽골어 베트남어 타이어 인도네시아어 러시아어 영어 일본어 프랑스어 스페인어 아랍어 중국어".split()
KEYS = ["표제어", "구분", "품사", "고유어 여부", "원어", "발음", "활용", "검색용 이형태", "관련어",
        "파생어", "가봐라", "참고어", "어휘 등급", "의미 범주", "주제 및 상황 범주", "전문 분야",
        "문형", "문형 참고", "뜻풀이", "의미 참고", "용례", "다중 매체 정보",
        "부표제어", "부표제어 관련어", "부표제어 문형", "부표제어 문형 참고", "부표제어 뜻풀이",
        "부표제어 의미 참고", "부표제어 용례"]
KEYS += [f"{l} 대역어" for l in _LANGS] + [f"{l} 대역어 뜻풀이" for l in _LANGS]
KEYS += [f"{l} 부표제어 대역어" for l in _LANGS] + [f"{l} 부표제어 대역어 뜻풀이" for l in _LANGS]
_SPLIT = re.compile(r", (?=(?:" + "|".join(map(re.escape, sorted(KEYS, key=len, reverse=True))) + r"): )")


def parse(text: str) -> dict:
    out = {}
    for part in _SPLIT.split(text):
        k, _, v = part.partition(": ")
        if k in KEYS and k not in out:
            out[k] = v.strip()
    return out


def examples(s: str) -> list[dict]:
    """"<구> 단원의 도입.\\n<대화> 가: …" → [{"type": "구", "t": …}, …], as the
    API gives them (a dialogue line without its 가: / 나: speaker)."""
    out = []
    for line in (s or "").splitlines():
        m = re.match(r"<(구|문장|대화)>\s*(.+)", line.strip())
        if m:
            t = re.sub(r"^[가나]:\s*", "", m.group(2)) if m.group(1) == "대화" else m.group(2)
            out.append({"type": m.group(1), "t": t.strip()})
    return out


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().rstrip(".")


def load(path: Path = FILE):
    """(meanings by headword, idioms by headword)."""
    import pandas as pd
    words, idioms = collections.defaultdict(list), collections.defaultdict(list)
    for text in pd.read_parquet(path)["text"]:
        r = parse(text)
        w = r.get("표제어", "")
        if r.get("구분") == "부표제어":
            m = re.match(r"\[(관용구|속담)\]\s*(.+)", r.get("부표제어", ""))
            if m:
                idioms[w].append({"w": m.group(2), "unit": m.group(1), "pos": r.get("품사", ""),
                                  "en": r.get("영어 부표제어 대역어", ""),
                                  "dfn": r.get("영어 부표제어 대역어 뜻풀이", ""),
                                  "x": [x["t"] for x in examples(r.get("부표제어 용례"))][:2]})
        elif r.get("뜻풀이"):
            words[w].append(r)
    return words, idioms


def _bigrams(s: str) -> set:
    s = re.sub(r"[\s.,]", "", s or "")
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _sim(a: str, b: str) -> float:
    a, b = _bigrams(a), _bigrams(b)
    return len(a & b) / len(a | b) if a and b else 0.0


def views(items: list[dict], path: Path = FILE) -> dict[int, dict]:
    """API list items → view records (the shape hanzihub.krdict's view stage
    writes) for the ones the export covers.

    A meaning matches an export row of the same headword with the same Korean
    definition (and, when two homographs share that wording, the same 원어).
    Failing that, a definition reworded since 2023 matches the row of the same
    headword, 원어 and part of speech whose definition is clearly the same text
    (character-bigram overlap ≥ 0.6, and no other row close)."""
    if not path.exists():
        return {}
    words, idioms = load(path)
    by_word_pos = collections.Counter((it["word"], it["pos"]) for it in items)
    out = {}
    for it in items:
        rows = words.get(it["word"], [])
        mine = [r for r in rows if r.get("원어", "") == it.get("origin", "") and r.get("품사", "") == it["pos"]]
        senses, hit = [], 0
        for s in it["senses"]:
            cand = [r for r in rows if _norm(r["뜻풀이"]) == _norm(s["ko"])]
            if len(cand) > 1:          # two homographs, one wording: the one with this item's 원어
                cand = [r for r in cand if r.get("원어", "") == it.get("origin", "")]
            if not cand:
                scored = sorted(((_sim(r["뜻풀이"], s["ko"]), i) for i, r in enumerate(mine)), reverse=True)
                if scored and scored[0][0] >= 0.6 and (len(scored) == 1 or scored[1][0] < 0.4):
                    cand = [mine[scored[0][1]]]
            x = examples(cand[0].get("용례")) if len(cand) == 1 else []
            hit += bool(x)
            senses.append({"ko": s["ko"], "en": s["en"], "dfn": s["dfn"], "x": x, "rel": []})
        ids = []
        # idioms name only their headword and part of speech: used when that
        # picks out one homograph
        if by_word_pos[(it["word"], it["pos"])] == 1:
            ids = [{k: v for k, v in i.items() if k != "pos"} for i in idioms.get(it["word"], [])
                   if i["pos"] == it["pos"]]
        if hit or ids:
            out[it["code"]] = {"code": it["code"], "senses": senses, "idioms": ids, "src": "xls_20230601"}
    return out
