"""Compounds no dictionary lists are read as a whole (2026-12-30: "it should
be all compound kanji, pronounced as a local would")."""
import json
import shutil
import subprocess

import pytest

from hanzihub import ja_parts as P
from hanzihub import paths

PARTS = json.loads(P.OUT.read_text("utf-8"))


def test_cuts_never_start_with_a_small_kana():
    assert set(P.cuts("がっこう", 2)) == {("がっ", "こう"), ("がっこ", "う")}
    assert not list(P.cuts("んあ", 2))


def test_changed_sounds_are_still_onyomi():
    on = {"がく", "はつ"}
    assert [P.kind(p, on) for p in ("がく", "がっ", "ぱつ", "まな")] == ["o", "o", "o", "k"]


def test_learnt_from_words():
    d = P.learn({"学生": "がくせい", "学校": "がっこう", "校歌": "こうか", "大学": "だいがく", "生徒": "せいと", "大学生": "だいがくせい"},
                {"学": {"がく"}, "生": {"せい"}, "校": {"こう"}, "大": {"だい"}, "歌": {"か"}, "徒": {"と"}})
    assert d["k"]["学"].startswith("がく:o:") and "がっ:o:1,0,0" in d["k"]["学"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_reads_unlisted_compounds():
    want = {"審美感": "しんびかん", "観劇中": "かんげきちゅう", "旅行券": "りょこうけん", "赤駒": "あかごま", "飛機": "ひき", "突喊": "とっかん"}
    js = ("import fs from 'node:fs'; const {readParts} = await import(process.argv[1]);"
          "const {m, w} = JSON.parse(fs.readFileSync(0, 'utf8'));"
          "console.log(JSON.stringify(w.map((x) => { const c = [...x]; return readParts(c.map((k, i) => "
          "({parts: m.k[k], first: !i, last: i === c.length - 1})), m)[0].parts.join(''); })))")
    r = subprocess.run(["node", "--input-type=module", "-e", js, (paths.ROOT / "web/js/ja-parts.js").as_uri()],
                       input=json.dumps({"m": PARTS, "w": list(want)}), capture_output=True, text=True, encoding="utf-8", check=True)
    assert dict(zip(want, json.loads(r.stdout))) == want


LINES = {
    # cut where the words are, not 旅 + 行中, 朝 + 食前, 二百 + ...
    "旅行中です": "りょこう ちゅう", "朝食前に": "ちょうしょく まえ", "友人達と": "ゆうじん たち", "犯罪数が": "はんざい すう", "結婚前に": "けっこん まえ",
    "各部屋を": "かく へや", "三番目の": "さん ばんめ", "三時間の": "さん じかん", "二部屋を": "ふた へや", "十八歳の": "じゅうはっ さい", "四十八時間の": "よんじゅうはち じかん", "床一面に": "ゆか いちめん",
    "橋の上流に": "はし じょうりゅう", "大人気ない": "おとなげない", "諸葛亮": "しょかつりょう",
    # words the dictionary has keep its reading, the rest is worked out
    "審美感がある": "しんび かん", "犯罪数": "はんざい すう", "盗難届を": "とうなん とどけ", "突喊した": "とっかん", "赤駒の": "あかごま",
}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_compounds_in_lines():
    from hanzihub import build_web
    from test_ja_verbs import NODE
    chars = {c: {} for t in LINES for c in t if ord(c) > 0x3400}
    xj, jf = build_web.word_readings_ja(chars)
    xv, _ = build_web.word_readings_ja(chars, build_web.JA_VERBS)
    xs = build_web.kanji_alone_ja(chars)
    ents = {c: {"xs": xs.get(c), "xj": xj.get(c, {}), "xv": xv.get(c, {}), "jf": jf.get(c, ""),
                "xp": [PARTS["k"][c], *PARTS["a"].get(c, [0, 0])] if c in PARTS["k"] else None} for c in chars}
    node = NODE.replace('[{ id: "Japanese" }]', '[{ id: "Japanese" }], japarts: ' + json.dumps({k: PARTS[k] for k in "st"}, ensure_ascii=False))
    js = paths.ROOT / "web" / "js"
    out = subprocess.run(["node", "--input-type=module", "-e", node, "--", (js / "data.js").as_uri(), (js / "ja.js").as_uri()],
                         input=json.dumps({"ents": ents, "lines": list(LINES)}).encode(), capture_output=True, timeout=120)
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")
    assert dict(zip(LINES, json.loads(out.stdout))) == LINES
