"""Fetch the Korean Basic Dictionary (한국어기초사전, krdict.korean.go.kr) through
its Open API, into ~/hanzi-dict-src/krdict/, for hanzihub.dictionary to merge.

    python -X utf8 -m hanzihub.krdict list     # every entry: search by first syllable
    python -X utf8 -m hanzihub.krdict view     # each entry's full page (examples …)

The API key is read from ~/.hanzi-dict/krdict-key.txt (outside the repository;
never printed, never logged). The API allows 50,000 requests a day: both
stages count what they send, stop at DAILY_CAP, and pick up where they left
off when run again. Text is CC BY-SA 2.0 KR (National Institute of Korean
Language); multimedia has its own licences and isn't fetched.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

KEY_FILE = Path.home() / ".hanzi-dict" / "krdict-key.txt"
OUT = Path.home() / "hanzi-dict-src" / "krdict"
API = "https://krdict.korean.go.kr/api/"
DAILY_CAP = 45_000          # of the API's 50,000, leaving room for the app's own use
PAUSE = 0.25                # seconds between one worker's requests
WORKERS = 2                 # requests in flight at once


class Stop(Exception):
    """The API said no more today (010) or the key is paused (021)."""


class Client:
    def __init__(self):
        self.key = KEY_FILE.read_text("utf-8-sig").strip()
        OUT.mkdir(parents=True, exist_ok=True)
        self.count_file = OUT / "requests.json"
        try:
            c = json.loads(self.count_file.read_text("utf-8"))
        except Exception:
            c = {}
        self.day = dt.date.today().isoformat()
        self.sent = c.get(self.day, 0)
        self.lock = threading.Lock()

    def _count(self):
        with self.lock:
            self.sent += 1
            if self.sent % 50 == 0:
                self.count_file.write_text(json.dumps({self.day: self.sent}), "utf-8")

    def call(self, endpoint: str, **params) -> ET.Element:
        if self.sent >= DAILY_CAP:
            raise Stop(f"daily cap reached ({self.sent:,} requests today)")
        params = dict(params, key=self.key)
        url = API + endpoint + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": "hanzi-sound-library dictionary build"})
        for attempt in range(5):
            time.sleep(PAUSE if attempt == 0 else 3 * 2 ** attempt)
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    body = r.read().decode("utf-8")
                self._count()
                break
            except Exception as e:      # the URL holds the key: report only the kind of error
                err = type(e).__name__
        else:
            raise Stop(f"network keeps failing ({err})")
        root = ET.fromstring(body.strip())
        if root.tag == "error":
            code = root.findtext("error_code", "").strip()
            msg = root.findtext("message", "").strip()
            if code in ("010", "020", "021"):
                raise Stop(f"API error {code}: {msg}")
            raise ValueError(f"API error {code}: {msg}")
        return root

    def save_count(self):
        with self.lock:
            self.count_file.write_text(json.dumps({self.day: self.sent}), "utf-8")


def _t(el, path):
    return re.sub(r"\s+", " ", (el.findtext(path) or "")).strip()


def _trans(el):
    tr = el.find("translation")
    if tr is None:
        return "", ""
    return _t(tr, "trans_word"), _t(tr, "trans_dfn")


# ------------------------------------------------------------------ list --
def _syllables() -> list[str]:
    """Every first syllable to search: the 2,350 everyday syllables (KS X 1001)
    plus any other that starts a Korean Wiktionary headword."""
    out = []
    for cp in range(0xAC00, 0xD7A4):
        ch = chr(cp)
        # Python's euc-kr also encodes rare syllables as 8-byte make-up
        # sequences; only the 2-byte ones are the 2,350 everyday syllables.
        try:
            if len(ch.encode("euc-kr")) == 2:
                out.append(ch)
        except UnicodeEncodeError:
            pass
    seen = set(out)
    wk = Path.home() / "hanzi-dict-src" / "kaikki.org-dictionary-Korean.jsonl"
    if wk.exists():
        with open(wk, encoding="utf-8") as f:
            for line in f:
                m = re.search(r'"word": "(.)', line)
                if m and "가" <= m.group(1) <= "힣" and m.group(1) not in seen:
                    seen.add(m.group(1))
                    out.append(m.group(1))
    return out


def _list_one(c: Client, s: str) -> list[dict]:
    rows, page = [], 1
    while True:
        root = c.call("search", q=s, advanced="y", target="1", method="start", num="100",
                      start=str(page), translated="y", trans_lang="1")
        items = root.findall("item")
        for it in items:
            senses = []
            for se in it.findall("sense"):
                w, d = _trans(se)
                senses.append({"ko": _t(se, "definition"), "en": w, "dfn": d})
            rows.append({
                "code": int(_t(it, "target_code")), "word": _t(it, "word"),
                "sup": _t(it, "sup_no"), "origin": _t(it, "origin"),
                "pron": _t(it, "pronunciation"), "grade": _t(it, "word_grade"),
                "pos": _t(it, "pos"), "senses": senses})
        total = int(root.findtext("total") or 0)
        if len(items) < 100 or page * 100 >= total or page >= 1000:
            return rows
        page += 1


def stage_list(c: Client):
    done_file, items_file = OUT / "list-done.txt", OUT / "list.jsonl"
    done = set(done_file.read_text("utf-8").split()) if done_file.exists() else set()
    syl = [s for s in _syllables() if s not in done]
    print(f"[krdict] list: {len(done):,} syllables done, {len(syl):,} to go", flush=True)
    pool = ThreadPoolExecutor(WORKERS)
    try:
        with open(items_file, "a", encoding="utf-8") as out, open(done_file, "a", encoding="utf-8") as dn:
            for n, (s, rows) in enumerate(zip(syl, pool.map(lambda s: _list_one(c, s), syl))):
                for r in rows:
                    out.write(json.dumps(r, ensure_ascii=False) + "\n")
                dn.write(s + "\n")
                if n % 100 == 0:
                    out.flush(); dn.flush(); c.save_count()
                    print(f"[krdict] list: {s} ({n + 1:,}/{len(syl):,}), {c.sent:,} requests today", flush=True)
    finally:
        pool.shutdown(cancel_futures=True)   # on Stop, don't run the queued requests


# ------------------------------------------------------------------ view --
def _view(root) -> dict | None:
    it = root.find("item")
    if it is None:
        return None
    w = it.find("word_info")
    hanja = [_t(o, "original_language") for o in w.findall("original_language_info")
             if _t(o, "language_type") == "한자"]
    senses = []
    for si in w.findall("sense_info"):
        tw, td = _trans(si)
        ex = [{"type": _t(e, "type"), "t": _t(e, "example")} for e in si.findall("example_info")]
        rel = [{"w": _t(r, "word"), "type": _t(r, "type")} for r in si.findall("rel_info")]
        senses.append({"ko": _t(si, "definition"), "en": tw, "dfn": td, "x": ex, "rel": rel})
    idioms = []
    for sw in w.findall("subword_info"):
        for ss in sw.findall("subsense_info"):
            tw, td = _trans(ss)
            idioms.append({"w": _t(sw, "subword"), "unit": _t(sw, "subword_unit"),
                           "en": tw, "dfn": td,
                           "x": [_t(e, "example") for e in ss.findall("example_info")][:2]})
    return {"code": int(_t(it, "target_code")), "word": _t(w, "word"), "sup": _t(w, "sup_no"),
            "unit": _t(w, "word_unit"), "pos": _t(w, "pos"), "type": _t(w, "word_type"),
            "hanja": hanja, "pron": [_t(p, "pronunciation") for p in w.findall("pronunciation_info")],
            "grade": _t(w, "word_grade"), "senses": senses, "idioms": idioms}


def stage_view(c: Client):
    codes = []
    seen = set()
    rank = {"초급": 0, "중급": 1, "고급": 2}
    with open(OUT / "list.jsonl", encoding="utf-8") as f:
        for line in f:
            try:
                it = json.loads(line)
            except ValueError:
                continue
            if it["code"] not in seen:
                seen.add(it["code"])
                codes.append((rank.get(it["grade"], 3), it["code"]))
    # beginner words first, then intermediate …: a run cut short by the
    # daily limit has already fetched the words learners look up most
    codes = [code for _, code in sorted(codes, key=lambda x: x[0])]
    vf = OUT / "view.jsonl"
    have = set()
    if vf.exists():
        with open(vf, encoding="utf-8") as f:
            for line in f:
                try:
                    have.add(json.loads(line)["code"])
                except Exception:
                    pass                      # a line cut off when the last run stopped
    todo = [x for x in codes if x not in have]
    print(f"[krdict] view: {len(have):,} entries done, {len(todo):,} to go")
    def one(code):
        try:
            return code, _view(c.call("view", q=str(code), method="target_code", translated="y", trans_lang="1"))
        except ValueError as e:
            print(f"[krdict] view {code}: {e}", flush=True)
            return code, False

    pool = ThreadPoolExecutor(WORKERS)
    try:
        with open(vf, "a", encoding="utf-8") as out:
            for n, (code, v) in enumerate(pool.map(one, todo)):
                if v is not False:
                    out.write(json.dumps(v or {"code": code, "missing": True}, ensure_ascii=False) + "\n")
                if n % 500 == 0:
                    out.flush(); c.save_count()
                    print(f"[krdict] view: {n + 1:,}/{len(todo):,}, {c.sent:,} requests today", flush=True)
    finally:
        pool.shutdown(cancel_futures=True)   # on Stop, don't run the queued requests


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    c = Client()
    try:
        for stage in argv or ["list", "view"]:
            {"list": stage_list, "view": stage_view}[stage](c)
        print("[krdict] finished")
    except Stop as e:
        print(f"[krdict] stopped for now: {e}. Run again later to continue.")
    finally:
        c.save_count()


if __name__ == "__main__":
    main()
