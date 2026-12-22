"""The syllable splitters (web/js/phono.js, hanzihub/correspond.py), the
correspondence counts, and matching a reading to its Middle Chinese source."""
import json
import shutil
import subprocess

import pytest

from hanzihub import correspond as K
from hanzihub import paths
from hanzihub.ja_history import cuts, modern

ROOT = paths.ROOT
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
SAMPLES = {
    "ja": ["ダン", "ナン", "ビョウ", "ヘイ", "ガク", "ニチ", "ジツ", "コウ", "イン", "シュウ", "キョク", "ワ", "エイ", "リョク"],
    "ko": list("남행락악평광학일법심사영왕원의귀"),
    "vi": ["nam", "bình", "nghĩa", "gia", "giới", "quốc", "nguyệt", "tất", "học", "khuyên", "oan", "đường", "ưu", "yến", "uy"],
    "cmn": ["nán", "píng", "yuè", "xué", "wǒ", "yī", "wǔ", "jiǔ", "shuǐ", "lǜ", "xiong", "ér", "zhōng", "nǚ", "kuài"],
    "yue": ["naam4", "ping4", "gwok3", "jyut6", "ng5", "m4", "hoeng1", "seoi2", "ngo5", "kwan4"],
    "nan": ["lâm", "pêng", "ha̍k", "o̍h", "goán", "chhiū", "piâⁿ", "tn̂g", "thiam", "sng", "kòe", "o͘", "hoat"],
    "hak": ["nàm", "phìn", "ho̍k", "ngì", "vòng", "sṳ", "chhûng", "yit"],
}


def node(js: str):
    url = (ROOT / "web" / "js" / "phono.js").as_uri()
    out = subprocess.run(["node", "--input-type=module", "-e", f"import * as P from {json.dumps(url)};" + js],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return json.loads(out)


@needs_node
def test_splitters_agree():
    js = node(f"const s = {json.dumps(SAMPLES, ensure_ascii=False)};"
              "console.log(JSON.stringify(Object.fromEntries(Object.entries(s).map(([k, v]) =>"
              " [k, v.map((t) => { const p = P.SPLIT[k](t); return p && [p.ini, p.fin]; })]))));")
    py = {"ja": K.split_ja, "ko": K.split_ko, "vi": K.split_vi, "cmn": K.split_cmn,
          "yue": K.split_yue, "nan": K.split_poj, "hak": K.split_poj}
    for sys, ts in SAMPLES.items():
        assert js[sys] == [list(py[sys](t)) for t in ts], sys


@needs_node
def test_parts():
    got = node("""const f = (s, t, ...a) => { const p = P.SPLIT[s](t, ...a); return [p.ini, p.med, p.vow, p.coda].join("/"); };
      console.log(JSON.stringify([f("mc", "bjæŋ¹"), f("mc", "jaŋ¹"), f("mc", "ɣjwæŋ¹"), f("mc", "ŋækʷ⁴"),
        f("oc", "*[g]ˤraŋ-s"), f("oc", "*Cə.[g]ˤraŋ"), f("ja", "びやう", true), f("ja", "くわう", true), f("ja", "ビョウ"),
        P.oldKanaRomaji("えふ"), P.judge("cmn", "ini", "b", "p"), P.judge("cmn", "coda", "n", "m"), P.judge("cmn", "coda", "", "t"),
        ...[["ko", "엽"], ["cmn", "yè"], ["cmn", "yí"], ["hak", "ya̍p"], ["ja", "ヨウ"]].map(([s, t]) => { const p = P.SPLIT[s](t); return P.judge(s, "ini", p.ini, "j", p); }),
        ...[["cmn", "sì"], ["yue", "sei3"]].map(([s, t]) => { const p = P.SPLIT[s](t); return P.judge(s, "coda", p.coda, "j", p, P.splitMC("sij³")); }),
        P.judge("ko", "coda", "", "j", P.splitKo("래"), P.splitMC("loj¹"))]));""")
    assert got == ["b/j/æ/ŋ", "j//a/ŋ", "ɣ/jw/æ/ŋ", "ŋ//æ/k", "gˤ/r/a/ŋ-s", "Cə.gˤ/r/a/ŋ", "b/y/a/u", "k/w/a/u",
                   "b/y/o/u", "efu", "kept", "changed", "lost",
                   "kept", "kept", "", "kept", "kept", "", "kept", "changed"]


@needs_node
def test_source_matching():
    # 平: 仙 -en (biền) and 庚 -æŋ (bình): each reading goes to its own source;
    # カン fits both tones of 看, a tie on tone only; a tie in a tonal variety
    # is left open
    C = {"ini": {"並": {"kanon": {"n": 47, "r": [["h", 46, ""]]}}, "溪": {"kanon": {"n": 50, "r": [["k", 50, ""]]}}},
         "rime": {"三A仙": {"kanon": {"n": 20, "r": [["en", 20, ""]]}}, "三B庚": {"kanon": {"n": 10, "r": [["ei", 10, ""]]}},
                  "開一寒": {"kanon": {"n": 30, "r": [["an", 30, ""]]}}}}
    got = node(f"const C = {json.dumps(C, ensure_ascii=False)}, two = ['並三A仙平', '並三B庚平'], tones = ['溪開一寒平', '溪開一寒去'];"
               "console.log(JSON.stringify([P.sourcesOf(C, 'kanon', P.splitJa('ヘイ'), '', two), P.sourcesOf(C, 'kanon', P.splitJa('ヘン'), '', two),"
               " P.sourcesOf(C, 'kanon', P.splitJa('カン'), '', tones), P.sourcesOf(C, 'kanon', P.splitJa('カン'), '去聲', tones),"
               " P.sourcesOf(C, 'kanon', P.splitJa('ゾウ'), '', two)]));")
    assert got == [[1], [0], [0, 1], [1], []]


def test_correspondences_count_clear_cases_only():
    ix = {c: i for i, c in enumerate(["Middle Chinese (position)", "Middle Chinese (Baxter)", *K._COLS.values()])}
    man = ix["Mandarin"]
    e = {
        "男": {"v": {0: [{"t": "泥開一覃平"}], 1: [{"t": "nom¹"}], man: [{"t": "nán"}]}, "jt": {"o": {"ナン": "goon", "ダン": "kan'on"}}},
        "年": {"v": {0: [{"t": "泥開四先平"}], 1: [{"t": "nen¹"}], man: [{"t": "nián"}]}, "jt": {"o": {"ネン": "goon,kan'on"}}},
        "平": {"v": {0: [{"t": "並三A仙平"}, {"t": "並三B庚平"}], man: [{"t": "píng"}]}},          # two sources
        "看": {"v": {0: [{"t": "溪開一寒平"}], man: [{"t": "kān"}, {"t": "kàn"}]}},                 # two readings
        "貪": {"v": {0: [{"t": "透開一覃平"}], man: [{"t": "tān", "m": 1}]}},                       # machine-predicted
    }
    c = K.correspondences(e, ix, lambda ch: "年男".index(ch) if ch in "年男" else 9)
    assert c["ini"]["泥"]["cmn"] == {"n": 2, "r": [["n", 2, "年男"]]}
    assert c["ini"]["泥"]["kanon"]["r"] == [["d", 1, "男"], ["n", 1, "年"]]
    assert "並" not in c["ini"] and "溪" not in c["ini"] and "透" not in c["ini"]
    assert c["mc"] == {"ini": {"泥": "n"}, "rime": {"開一覃": "om", "開四先": "en"}}


def test_reconstructions():
    from hanzihub.sources import mcpdict
    r = K.reconstructions(mcpdict.OUT_DIR / "廣韻.tsv")
    row = dict(zip(r["systems"], r["pos"]["泥開一覃平"]))
    assert row["Karlgren 高本漢"] == "nɑ̆m" and row["Pulleyblank 蒲立本"] == "nəm"
    assert all(len(x) == len(r["systems"]) for x in r["pos"].values())


def test_historical_kana():
    rules = {"びやう": "びょう", "くわう": "こう", "えふ": "よう", "ぢやう": "じょう", "ゐん": "いん", "しふ": "しゅう",
             "けう": "きょう", "かふ": "こう", "にふ": "にゅう", "わう": "おう", "ゑい": "えい", "しゆく": "しゅく", "たい": "たい"}
    assert {k: modern(k) for k in rules} == rules
    assert cuts("びやうゐん", ["びょう", "いん"]) == [["びやう", "ゐん"]]
    d = json.loads((ROOT / "data" / "raw" / "kaikki" / "ja_historical.json").read_text("utf-8"))
    assert d["平"]["びょう"] == "びやう" and d["光"]["こう"] == "くわう" and d["葉"]["よう"] == "えふ"
    assert "ちゅう" not in d["中"]                    # ちゆう: only a small kana written large


@needs_node
def test_settings_agree():
    ps = ["並三B庚平", "並三陽上", "泥開一覃平", "見合三微平", "日開三真入", "來開三陽去"]
    langs = ["cmn", "kanon"]
    js = node(f"const p = {json.dumps(ps, ensure_ascii=False)}, l = {json.dumps(langs)};"
              "console.log(JSON.stringify(p.map((x) => l.map((y) => { const s = P.settingsOf(x, y); return [s.ie, s.re]; }))));")
    assert js == [[list(K.settings_of(p, x)) for x in langs] for p in ps]
    assert js[0] == [["並三B平", "幫滂並明三B庚"], ["並三B", "幫滂並明三B庚"]]


@needs_node
def test_finals_are_shown_as_spelled():
    got = node("""const f = (t) => { const p = P.spelled("cmn", P.splitCmn(t)); return [p.ini, p.med, p.vow, p.coda].join("/"); };
      console.log(JSON.stringify([f("píng"), f("nín"), f("zhōng"), f("xiōng"), f("jūn"), f("liáng"), f("wēng"),
        P.showFin("cmn", "ieng"), P.showFin("cmn", "iou"), P.showFin("nan", "ɔ"), P.showFin("yue", "aam")]));""")
    assert got == ["p//i/ng", "n//i/n", "zh//o/ng", "x/i/o/ng", "j//ü/n", "l/i/a/ng", "/u/e/ng", "ing", "iu", "o\u0358", "aam"]


def test_counts_compare_like_with_like():
    # 並 is p- in the 平 tone, b- elsewhere, f- where lips closed further:
    # three settings, none of them an exception to another
    c = json.loads((ROOT / "web" / "data" / "corr.json").read_text("utf-8")) if (ROOT / "web" / "data" / "corr.json").exists() else None
    if not c or "ie" not in c:
        pytest.skip("web data not built")
    top = {k: c["ie"][k]["cmn"]["r"][0][0] for k in ("並三B平", "並三B仄", "並三C平")}
    assert top == {"並三B平": "p", "並三B仄": "b", "並三C平": "f"}


@needs_node
def test_korean_base_reading():
    got = node("""const f = (...t) => P.koBase(t.map((x) => ({ t: x }))).map((r) => r.t).join("");
      console.log(JSON.stringify([f("내", "래"), f("여", "녀"), f("낙", "락", "악", "요"), f("악", "오"), f("차", "거"), f("남")]));""")
    assert got == ["래내", "녀여", "락낙악요", "악오", "차거", "남"]


def test_split_values():
    # the two versions agreeing isn't enough: both once dropped the dots of ü
    assert [K.split_cmn(t) for t in ("nǚ", "lüè", "lù", "yuè", "xué", "jiǔ", "píng")] == [
        ("n", "ü"), ("l", "üe"), ("l", "u"), ("", "üe"), ("x", "üe"), ("j", "iou"), ("p", "ieng")]
    assert [K.split_vi(t) for t in ("bình", "nghĩa", "đường", "quốc", "gia")] == [
        ("b", "inh"), ("ng", "ia"), ("đ", "ương"), ("c", "uôc"), ("gi", "a")]    # q- = c- [k]
    assert [K.split_yue(t) for t in ("naam4", "gwok3", "ng5", "jyut6")] == [("n", "aam"), ("gw", "ok"), ("", "ng"), ("j", "yut")]
    assert [K.split_poj(t) for t in ("ha̍k", "piâⁿ", "tn̂g")] == [("h", "ak"), ("p", "iaⁿ"), ("t", "ng")]
    assert [K.split_ko(t) for t in "남학일"] == [("n", "am"), ("h", "ak"), ("", "il")]
    assert [K.split_ja(t) for t in ("ダン", "ガク", "ビョウ")] == [("d", "an"), ("g", "aku"), ("b", "you")]
