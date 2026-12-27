"""The Translate page: hanja for Korean, Hán tự and chữ Nôm for Vietnamese
(hanzihub/mixed_script.py, web/js/mixed.js) and the translation requests
(web/js/translate.js)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from hanzihub import mixed_script as MS

ROOT = Path(__file__).resolve().parents[1]
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")


@pytest.fixture(scope="module")
def tables(tmp_path_factory):
    out = tmp_path_factory.mktemp("web")
    MS.build(out)
    return out / "tr"


def node(code, *args):
    r = subprocess.run(["node", "--input-type=module", "-", *map(str, args)], input=code, capture_output=True,
                       encoding="utf-8", cwd=ROOT, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def mixed(tables, lang, sentences):
    """``[(text, English, hanzi)]`` → the mixed text of each, ``[word?]`` where undecided."""
    code = f"""
import fs from "node:fs"; import {{ pathToFileURL }} from "node:url";
const M = await import(pathToFileURL("web/js/mixed.js"));
const T = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), S = {json.dumps(sentences)};
const mix = {{ ko: M.mixKorean, vi: M.mixVietnamese }}["{lang}"];
console.log(JSON.stringify(S.map(([t, en, han]) => {{
  const ps = mix(t, T, M.hints({{ en, han }}));
  if (ps.map((p) => p.t).join("") !== t.normalize("NFC")) throw new Error("text changed: " + t);
  return ps.map((p) => p.open ? `[${{p.t}}?]` : "{lang}" === "ko" ? p.form + p.t.slice(p.form.length) : p.form || p.t).join("");
}})));"""
    return node(code, tables / f"{lang}.json")


KO = [
    ("내일 도서관에서 친구와 공부할 거예요.", "", "來日 圖書館에서 親舊와 工夫할 거예요."),
    ("밖에서 운동해.", "", "밖에서 運動해."),                       # the ending stays
    ("군인 세 명이 부상을 당했다.", "Three soldiers were wounded.", "軍人 세 名이 負傷을 當했다."),
    ("2년 전에 이사했어요.", "I moved two years ago.", "2年 前에 移徙했어요."),
    ("할 수 있다.", "", "할 수 있다."),                               # native 수, not 數
    ("의사가 왔어요.", "The doctor came.", "醫師가 왔어요."),
    ("의사가 있다.", "I have the intention.", "意思가 있다."),
    ("의사가 왔어요.", "", "[의사가?] 왔어요."),                        # nothing says which
    ("나의 책이다.", "It is my book.", "나의 冊이다."),                 # not 儺儀
    ("배가 고파요.", "I'm hungry.", "배가 고파요."),                    # not 倍加
    ("저는 차를 좋아해요.", "I like tea.", "저는 茶를 좋아해요."),
    ("차를 타고 갔어요.", "I went by car.", "車를 타고 갔어요."),
    ("우리는 역사가다.", "We are historians.", "우리는 歷史가다."),
]
VI = [
    ("Ngày mai tôi sẽ học ở thư viện.", "", "𣈜𣈕 碎 仕 學 於 書院."),
    ("Tôi là học sinh.", "I am a student.", "碎 羅 學生."),
    ("Năm người.", "Five people.", "𠄼 𠊛."),
    ("Năm 2020.", "In 2020.", "𢆥 2020."),
    ("Nước này có nhiều đường.", "This water has a lot of sugar.", "渃 尼 固 𡗉 糖."),
    ("Con đường này dài.", "This road is long.", "昆 塘 尼 𨱽."),
    ("Hoà bình, hòa bình.", "", "和平, 和平."),                       # both ways to write the tone
    ("Tom thích pizza.", "", "Tom 適 pizza."),
]


@needs_node
def test_korean(tables):
    got = mixed(tables, "ko", [(t, en, "") for t, en, _ in KO])
    # 歷史家다 is one word (역사가 "historian"), and either reading is right
    want = [w for *_, w in KO]
    assert [g.replace("歷史家", "歷史가") for g in got] == want


@needs_node
def test_korean_hanzi_hint(tables):
    # the Chinese of the same sentence settles it as well as the English does
    assert mixed(tables, "ko", [("의사가 왔어요.", "", "醫生來了")]) == ["醫師가 왔어요."]


@needs_node
def test_vietnamese(tables):
    assert mixed(tables, "vi", [(t, en, "") for t, en, _ in VI]) == [w for *_, w in VI]


def test_tables(tables):
    ko, vi = (json.loads((tables / f"{x}.json").read_text("utf-8")) for x in ("ko", "vi"))
    han = re.compile(MS._HAN.pattern)
    # a form has one character for each syllable
    for table in (ko["w"], ko["v"]):
        for w, f in table.items():
            for form in [f] if isinstance(f, str) else [x[0] for x in f if x[0]]:
                assert len(form) == len(w) and han.search(form), (w, form)
    for k, rows in vi["w"].items():
        for r in rows if isinstance(rows[0], list) else [rows]:
            assert not r[0] or len(r[0]) == len(k.split()), (k, r)
    assert ko["w"]["도서관"] == "圖書館"


def test_usual_spellings(tables):
    vi = json.loads((tables / "vi.json").read_text("utf-8"))
    for w, f, _ in re.findall(r"(\S+) (\S)(!?)", MS._VI_USUAL):
        rows = vi["w"][MS.vi_key(w)]
        assert f in ([r[0] for r in rows] if isinstance(rows[0], list) else [rows[0]]), (w, f, rows)


@needs_node
def test_vi_key_matches_the_page():
    words = ["hoà", "hòa", "lý", "lí", "thuỷ", "quý", "y", "yêu", "đường", "nghĩ", "ngữ", "Ý"]
    js = node(f"""const M = await import("./web/js/mixed.js").catch(async () => import(new URL("web/js/mixed.js", "file:///" + process.cwd().replaceAll("\\\\", "/") + "/")));
console.log(JSON.stringify({json.dumps(words)}.map(M.viKey)))""")
    assert js == [MS.vi_key(w) for w in words]


REPLY = {
    "near": {"responseStatus": 200, "responseData": {"translatedText": "Ga tàu hỏa ở đâu?"}, "matches": [
        {"translation": "Ga tàu hỏa ở đâu?", "created-by": "MateCat", "match": 0.86},
        {"translation": "Ga gần nhất ở đâu &amp; khi nào?", "created-by": "MT!", "match": 0.85}]},
    "exact": {"matches": [{"translation": "학교", "created-by": "MateCat", "match": 1}]},
    "none": {"matches": [{"translation": "x", "created-by": "MateCat", "match": 0.7}]},
}


@needs_node
def test_translate_module():
    got = node(f"""const T = await import(new URL("web/js/translate.js", "file:///" + process.cwd().replaceAll("\\\\", "/") + "/"));
const R = {json.dumps(REPLY)}, long = "나는 내일 도서관에서 친구와 함께 역사를 공부할 거예요. ".repeat(20);
const cs = T.chunks(long), wide = T.chunks("字".repeat(400));
console.log(JSON.stringify({{
  detect: ["我聽日去圖書館溫書。", "明天去圖書館。", "明日は図書館へ行く", "내일 가요", "Ngày mai tôi đi", "See you tomorrow"].map(T.detect),
  picks: Object.values(R).map(T.pick),
  whole: cs.join(" ") === long.trim(), most: Math.max(...[...cs, ...wide].map((c) => Buffer.byteLength(c))), wide: wide.join("").length,
}}));""")
    assert got["detect"] == ["yue", "zh", "ja", "ko", "vi", "en"]
    # never a stored sentence that is only like the one asked for
    assert got["picks"] == ["Ga gần nhất ở đâu & khi nào?", "학교", ""]
    assert got["whole"] and got["most"] <= 500 and got["wide"] == 400


def test_nom_font_covers_the_page(tables):
    """Phones have no font for most chữ Nôm. If this fails after a new
    dictionary, run ``python -m hanzihub.nom_font`` again."""
    from hanzihub.nom_font import rare
    css = (ROOT / "web" / "css" / "nom.css").read_text("utf-8")
    has = set()
    for a, b in re.findall(r"U\+([0-9A-F]+)(?:-([0-9A-F]+))?", css):
        has.update(range(int(a, 16), int(b or a, 16) + 1))
    files = re.findall(r"fonts/(nom-[^\"]+)", css)
    assert files and {f.name for f in (ROOT / "web" / "fonts").glob("nom-*")} == set(files)
    app = (ROOT / "web" / "css" / "app.css").read_text("utf-8")
    for stack in ("--font-ui", "--font-han"):
        assert '"Nom Na Tong"' in re.search(stack + r":(.*?);", app, re.S)[1], stack
    vi = json.loads((tables / "vi.json").read_text("utf-8"))["w"]
    need = {c for v in vi.values() for r in (v if isinstance(v[0], list) else [v]) for c in r[0] if rare(c)}
    assert len({c for c in need if ord(c) not in has}) <= 0.01 * len(need)


def test_offline_files_exist():
    shell = re.search(r"SHELL_FILES = \[(.*?)\];", (ROOT / "web" / "sw.js").read_text("utf-8"), re.S)[1]
    for f in re.findall(r'"([^"]+)"', shell):
        assert (ROOT / "web" / f).exists(), f
    # every script the app loads is kept for offline use
    for f in (ROOT / "web" / "js").glob("*.js"):
        assert f"js/{f.name}" in shell, f.name
