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
    # everyday speech looks like other words: 去夜, 溫帶, 寒待, 四
    ("내일 뭐 할 거야?", "What will you do tomorrow?", "來日 뭐 할 거야?"),
    ("걔 내일 못 온대요.", "He says he can't come tomorrow.", "걔 來日 못 온대요."),
    ("한국은 온대 기후다.", "Korea has a temperate climate.", "韓國은 溫帶 氣候다."),
    ("비싸서 안 사.", "It's expensive so I won't buy it.", "비싸서 안 사."),
    ("벌써 도착했대요. 시대가 변했잖아.", "", "벌써 到着했대요. 時代가 變했잖아."),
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
    ("Thật á? Ai cơ?", "Really? Who?", "寔 á? 埃 cơ?"),               # neither Asia nor muscle
    ("Mai gặp lúc 8 giờ tối ngày 3.", "Let's meet tomorrow at 8 p.m. on the 3rd.", "𣈕 及 𣅶 8 𣇞 最 𣈜 3."),
]


@needs_node
def test_korean(tables):
    got = mixed(tables, "ko", [(t, en, "") for t, en, _ in KO])
    # 歷史家다 is one word (역사가 "historian"), and either reading is right
    want = [w for *_, w in KO]
    assert [g.replace("歷史家", "歷史가") for g in got] == want


@needs_node
def test_korean_romanisation():
    """As it is said, not letter by letter; checked against the 58,000 words
    the dictionary romanises when the rules were written: 99.8% the same."""
    want = {"파이팅!": "paiting!", "한국어": "hangugeo", "독립": "dongnip", "신라": "silla", "같이": "gachi", "좋다": "jota", "학교": "hakgyo",
            "감사합니다": "gamsahamnida", "괜찮아요": "gwaenchanayo", "읽고": "ilgo", "없어요": "eopseoyo", "가져가": "gajeoga", "설날": "seollal", "밝혀": "balkyeo",
            "닫혀": "dacheo", "맛있어요": "masisseoyo", "맛없어요": "madeopseoyo", "식용유를": "sigyongnyureul", "집일까": "jibilkka", "않는": "anneun",
            "싫어": "sireo", "3일이": "3iri", "축하해": "chukhahae", "있잖아": "itjana", "종로": "jongno"}
    got = node("""
import { pathToFileURL } from "node:url";
const N = await import(pathToFileURL("web/js/notation.js"));
console.log(JSON.stringify(process.argv.slice(2).map(N.romanWord)));""", *want)
    assert dict(zip(want, got)) == want


@needs_node
def test_numbers():
    """"five hundred" came back as a bare 500 with no reading (2026-12-28)."""
    got = node("""
import { pathToFileURL } from "node:url";
const N = await import(pathToFileURL("web/js/numbers.js")), X = await import(pathToFileURL("web/js/notation.js"));
let back = 0; for (let n = 11; n < 20000; n++) if (N.kanjiValue(N.written(n, "ja")) !== n && ![100, 1000].includes(n)) back++;
console.log(JSON.stringify([
  ["ja", "zh", "yue", "ko"].map((to) => N.inWords("five hundred", "500", to)), N.inWords("500", "500", "ja"), N.inWords("五百", "500", "ko"),
  [105, 110, 215, 12000, 10010].map((n) => ["ja", "zh", "ko"].map((to) => N.written(n, to)).join(" ")),
  [["300"], ["1,000"], ["10", "分", "ふん"], ["14", "人", "にん"], ["8", "本", "ほん"], ["6", "か月"], ["3", "つ"], ["9", "時"], ["17", "日", "にち"], ["4", "月"], ["2.5"], ["090"]].map((a) => N.readNumber(...a)).join(" "),
  back, X.romanSyllables("없어요!")]));""")
    assert got == [["五百", "五百", "五百", "오백"], "500", "오백",
                   ["百五 一百零五 백오", "百十 一百一十 백십", "二百十五 二百一十五 이백십오", "一万二千 一萬二千 만이천", "一万十 一萬零一十 만십"],
                   "さんびゃく せん じゅっ じゅうよ はっ ろっ みっ く じゅうしち し にてんご ", 0, ["eop", "seo", "yo", "!"]]


@needs_node
def test_korean_numbers_in_hanja(tables):
    words = ["오백", "삼천에 샀어요.", "이백오십", "이만 갈게요.", "오이 주세요.", "천사 같아.", "오백 주세요.", "오백이 넘어요."]
    got = mixed(tables, "ko", [(w, "", "") for w in words])
    assert got[:3] == ["五百", "三千에 샀어요.", "二百五十"]
    assert got[4] == "오이 주세요." and got[6:] == ["五百 주세요.", "五百이 넘어요."]
    assert not set("".join(got[3:6])) & set("二五千")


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
let url = ""; globalThis.fetch = async (u) => {{ url = String(u); return Response.json({{ responseStatus: 200, ...R.exact }}); }};
await T.translate("school", "en", "ko").catch(() => 0);
console.log(JSON.stringify({{
  url, detect: ["我聽日去圖書館溫書。", "明天去圖書館。", "明日は図書館へ行く", "내일 가요", "Ngày mai tôi đi", "See you tomorrow"].map(T.detect),
  picks: Object.values(R).map(T.pick),
  whole: cs.join(" ") === long.trim(), most: Math.max(...[...cs, ...wide].map((c) => Buffer.byteLength(c))), wide: wide.join("").length,
}}));""")
    assert got["detect"] == ["yue", "zh", "ja", "ko", "vi", "en"]
    # never a sentence somebody stored, not even one for exactly these words
    assert got["picks"] == ["Ga gần nhất ở đâu & khi nào?", "", ""]
    assert "onlyprivate=1" in got["url"] and "mt=1" in got["url"]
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


# ---------------------------------------------------------- Taiwanese Hokkien --
@needs_node
def test_tailo_to_poj():
    got = node("""
import { pathToFileURL } from "node:url";
const T = await import(pathToFileURL("web/js/taigi.js"));
console.log(JSON.stringify(process.argv.slice(2).map(T.poj)));""", "tshiûnn", "kuāi", "hōo", "tsuī", "tshuānn", "bua̍h", "tsn̄g", "m̄",
               "sik", "tiám-tsing".split("-")[1], "--ah", "hiahnn", "kuân", "Lí", "ū", "tsio̍h", "ia̍h")
    assert got == ["chhiûⁿ", "koāi", "hō͘", "chūi", "chhōaⁿ", "boa̍h", "chn̄g", "m̄", "sek", "cheng", "--ah", "hiahⁿ", "koân", "lí", "ū", "chio̍h", "ia̍h"]


@needs_node
def test_tailo_to_poj_undoes_the_builds_own():
    """web/js/taigi.js and build_web.poj_to_tailo are each other's reverse."""
    from hanzihub.build_web import poj_to_tailo
    pojs = ["kòaⁿ", "chhùi", "góa", "ōe", "kiâⁿ", "tōa", "hn̂g", "iáⁿ", "bô", "koh", "siuⁿ", "tó", "ūi", "kám", "chia̍h", "o͘", "bo̍k", "eng", "sìn", "khòa"]
    code = """
import { pathToFileURL } from "node:url";
const T = await import(pathToFileURL("web/js/taigi.js"));
console.log(JSON.stringify(process.argv.slice(2).map(T.poj)));"""
    import unicodedata
    assert node(code, *[poj_to_tailo(p) for p in pojs]) == [unicodedata.normalize("NFC", p) for p in pojs]


@needs_node
def test_taiwanese_readings_and_detection():
    got = node("""
import { pathToFileURL } from "node:url";
const T = await import(pathToFileURL("web/js/taigi.js"));
const say = (h, r) => T.readings(h, r).map((x) => x && x.t);
console.log(JSON.stringify({
  a: say("這領衫傷貴矣，敢會當較俗咧？", "Tsit niá sann siunn kuì--ah, kám ē-tàng khah sio̍k--leh?"),
  b: say("我有3个囡仔。", "Guá ū sann ê gín-á."),
  c: say("我有25个。好！", "Guá ū jī-tsa̍p-gōo ê. Hó!"),
  d: say("伊今年25歲，講OK。", "I kin-nî 25 huè, kóng OK."),
  audio: T.readings("矣", "--ah")[0].a,
  yes: ["我毋知影", "佇佗位？", "今仔日真熱", "你食飽未", "𪜶兜", "阮兜"].map(T.isTaiwanese),
  no: ["毋庸置疑", "佇立", "聯袂出席", "華佗", "阮先生", "遮住", "今天天氣很好", "我唔知", "小囡", "愛人"].map(T.isTaiwanese),
  own: [["毋", "知"], ["咧", "食"], ["咧", "。"], ["這", "本"], ["這", "是"], ["書", ""]].map(([c, n]) => T.usual(c, n)?.t ?? null),
}));""")
    assert got["a"] == ["chit", "niá", "saⁿ", "siuⁿ", "kùi", "--ah", "kám", "ē", "tàng", "khah", "sio̍k", "--leh"]
    assert got["b"] == ["góa", "ū", "ê", "gín", "á"]
    assert got["c"] == [None, None, None, "hó"]              # doesn't line up: left to the app
    assert got["d"] == ["i", "kin", "nî", "hòe", "kóng"]
    assert got["audio"] == "h:--ah"
    assert all(got["yes"]) and not any(got["no"])
    assert got["own"] == ["m̄", "teh", "--leh", "chit", "che", None]


RELAY = """
import { pathToFileURL } from "node:url";
const W = (await import(pathToFileURL("relay/worker.js"))).default, sent = [];
let polls = 0;
globalThis.fetch = async (u, o = {}) => {
  sent.push([u, o.method || "GET", o.headers || {}, String(o.body || "")]);
  if (u.includes("lohankha")) {
    if (o.method !== "POST") return new Response("", { headers: { "Set-Cookie": "csrftoken=tok" + sent.length + "; Path=/" } });
    if (globalThis.stale) { globalThis.stale = false; return new Response("", { status: 403 }); }
    return Response.json({ success: true, result: { output: "\u4eca\u4ed4\u65e5", lmj: "Kin-a-jit" } });
  }
  if (o.method === "POST") return Response.json({ id: "j1", status: "queued" }, { status: 202 });
  return Response.json(polls++ ? { id: "j1", status: "completed", result: { hanji: "H", tailo: "T" } } : { id: "j1", status: "processing" });
};
const HOME = "https://zzz9269.github.io";
const ask = async (body, env = { ENGINE: "lohankha" }, origin = HOME, method = "POST", ip = "1") => {
  const r = await W.fetch(new Request("https://relay.test/", { method, headers: { Origin: origin, "CF-Connecting-IP": ip }, body: method === "POST" ? JSON.stringify(body) : undefined }), env);
  return [r.status, r.headers.get("Access-Control-Allow-Origin"), r.status === 204 ? null : await r.json()];
};
"""


@needs_node
def test_relay_refuses_what_it_should():
    got = node(RELAY + """
const ok = { q: "x", from: "zh", to: "nan" }, L = { ENGINE: "lohankha" };
const out = {
  site: await ask(ok, L, "https://elsewhere.test"), off: await ask(ok, {}), odd: await ask(ok, { ENGINE: "constructor" }),
  get: await ask(null, L, HOME, "GET"), pre: await ask(null, L, HOME, "OPTIONS"),
  empty: await ask({ ...ok, q: "  " }), long: await ask({ ...ok, q: "x".repeat(501) }), type: await ask({ ...ok, q: 5 }),
  pair: await ask({ ...ok, to: "en" }), lang: await ask({ ...ok, from: "toString" }),
};
out.sent = sent.length;
const many = []; for (let i = 0; i < 22; i++) many.push((await ask(ok, L, HOME, "POST", "busy"))[0]);
out.many = many; out.other = (await ask(ok, L, HOME, "POST", "2"))[0];
console.log(JSON.stringify(out));""")
    assert got["site"][:2] == [403, None]
    assert [got[k][0] for k in ("off", "odd", "get", "pre")] == [503, 503, 405, 204]
    assert [got[k][0] for k in ("empty", "long", "type", "pair", "lang")] == [400] * 5
    assert got["sent"] == 0                                  # nothing reached a translator
    assert got["many"] == [200] * 20 + [429] * 2 and got["other"] == 200


@needs_node
def test_relay_engines():
    got = node(RELAY + """
const a = await ask({ q: "\u4eca\u5929", from: "zh", to: "nan" });
const first = sent.length; await ask({ q: "x", from: "nan", to: "en" }); const second = sent.length - first;
globalThis.stale = true; const again = await ask({ q: "y", from: "zh-cn", to: "nan" });
const loh = sent.splice(0);
const ez = { ENGINE: "eztranslate", EZ_KEY: "secret-key" };
const b = await ask({ q: "\u4eca\u5929", from: "zh", to: "nan" }, ez), back = await ask({ q: "x", from: "nan", to: "zh" }, ez);
globalThis.fetch = async () => { throw new Error("secret-key leaked"); };
const broken = await ask({ q: "x", from: "zh", to: "nan" }, ez);
console.log(JSON.stringify({ a, first, second, again: again[0], body: loh[1][3], back: back[0], token: loh.at(-1)[2]["X-CSRFToken"], b, auth: sent.every((s) => s[2].Authorization === "Bearer secret-key"), job: sent.map((s) => s[1]), broken }));""")
    assert got["a"][0] == 200 and got["a"][2] == {"text": "今仔日", "tailo": "Kin-a-jit"}
    assert (got["first"], got["second"]) == (2, 1)           # the token is asked for once
    assert "input_lang=zh-tw" in got["body"] and "output_format=tai-han" in got["body"]
    assert got["again"] == 200 and got["token"] != "tok1"    # and again when it runs out
    assert got["b"][2] == {"text": "H", "tailo": "T"} and got["auth"] and got["job"] == ["POST", "GET", "GET"]
    assert got["back"] == 400
    assert got["broken"][0] == 502 and "secret" not in json.dumps(got["broken"])


@needs_node
def test_cantonese_goes_by_way_of_mandarin():
    got = node("""
import { pathToFileURL } from "node:url";
const T = await import(pathToFileURL("web/js/translate.js"));
const sent = [], SAY = { "en|zh-TW": "他放我鴿子。", "zh-TW|yue": "佢放我鴿子。", "yue|zh-TW": "我沒空。", "zh-TW|en": "I'm busy.", "zh-TW|ko": "KO" };
let down = false, asked = [], ai = () => ({ status: 503 });
globalThis.fetch = async (u, o = {}) => {
  if (u === T.RELAY.url) { const b = JSON.parse(o.body); asked.push(b); const a = ai(b); return Response.json({ text: a.text }, { status: a.status || 200 }); }
  const p = new URL(u).searchParams, pair = p.get("langpair"); sent.push(pair);
  if (down) return Response.json({ responseStatus: 500, matches: [] });
  return Response.json({ responseStatus: 200, matches: [{ "created-by": "MT!", translation: SAY[pair] || pair }] });
};
const run = async (f) => { sent.length = 0; const r = await f(); return [r, [...sent].sort()]; };
const out = {
  into: await run(() => Promise.all([T.translate("He stood me up.", "en", "zh"), T.translate("He stood me up.", "en", "yue"), T.translate("He stood me up.", "en", "ja")])),
  from: await run(() => Promise.all(["en", "ko"].map((l) => T.translate("我唔得閒。", "yue", l)))),
  straight: await run(() => T.translate("我很忙。", "zh", "yue")),
};
down = true; out.lost = await T.translate("x y", "en", "ko").catch(() => "none"); down = false; out.back = await T.translate("x y", "en", "ko");
out.local = [["我只係開玩笑嘅", "我只是開玩笑的"], ["呢度真係好擠", "这里真的好挤"], ["我受唔到呢種天氣", "我受不了這種天氣"], ["佢受唔到保護", "他得不到保護"], ["佢養鴿子", "他養鴿子"], ["我唔見咗對鎖匙喺你嗰度", "我把鑰匙忘在你家了"], ["我唔見咗對鎖匙", "我的鑰匙不見了"]].map(([y, z]) => T.localYue(y, z));
asked = []; ai = (b) => ({ text: b.to === "yue" ? "佢放我飛機呀。" : "我沒有空。" });
out.fixed = await run(() => Promise.all([T.translate("He stood me up.", "en", "yue"), T.translate("我唔得閒。", "yue", "zh"), T.translate("我唔得閒。", "yue", "en")]));
out.asked = asked.map((b) => [b.q, b.from, b.to, b.drafts]);
SAY["en|zh-TW"] = "這裡好擠。"; SAY["zh-TW|yue"] = "呢度好擠。"; ai = () => ({ text: "呢度好擠呀。" }); out.crowd = await T.translate("It is crowded here.", "en", "yue");
SAY["en|zh-TW"] = "他放我鴿子。"; SAY["zh-TW|yue"] = "佢放我鴿子。";
ai = () => ({ text: "A: 佢放我飛機。\\n(natural)" }); out.odd = await T.translate("He stood  me up.", "en", "yue");
ai = () => { throw new TypeError("offline"); }; out.off = await T.translate("He stood   me up.", "en", "yue");
out.sound = [["佢放我飛機。", "佢放我鴿子。", "He stood me up."], ["我3點去", "我三點去", "I go at 3"], ["我4點去", "我三點去", "I go at 3"], ["Sorry, I can't.", "唔可以", "No"],
  ["この", "呢個", "this"], ["以下係翻譯：好", "好", "ok"], ["好".repeat(40), "好好好", "good"], ["我用iPhone", "我用iphone", "I use an iPhone"], ["전화할게.", "전화하겠습니다.", "I'll call", "ko"], ["電話할게.", "전화하겠습니다.", "I'll call", "ko"], ["電話するね。", "電話します。", "I'll call", "ja"],
  ["전화할게.", "電話します。", "I'll call", "ja"], ["Mệt quá.", "Tôi rất mệt.", "I'm so tired", "vi"], ["累死了。", "Tôi rất mệt.", "I'm so tired", "vi"], ["累死了。", "我很累。", "I'm so tired", "zh"],
  ["Mình đặt chỗ lúc 7 giờ ạ.", "Tôi có đặt chỗ lúc bảy giờ.", "I have a reservation for seven o'clock.", "vi"], ["Mình đặt chỗ lúc 8 giờ ạ.", "Tôi có đặt chỗ lúc bảy giờ.", "I have a reservation for seven o'clock.", "vi"], ["7時に予約してます。", "七時に予約があります。", "七點有訂位。", "ja"], ["10人です。", "人です。", "attend", "ja"],
  ["Giữ gìn sức khỏe nhé!", "Bảo trọng!", "Take care!", "vi"], ["我哋AA啦。", "我哋平分帳單啦。", "Let's split the bill.", "yue"], ["我公公/爺爺鍾意飲茶。", "我爺爺鍾意飲茶。", "My grandfather likes tea.", "yue"]].map((a) => T.soundFix(...a));
asked = []; const plain = globalThis.fetch; globalThis.fetch = (u, o) => u === T.RELAY.url && !asked.length ? (asked.push(1), new Promise(() => {})) : plain(u, o);
ai = () => ({ text: "佢放我飛機呀。" }); out.hung = [await T.translate("He stood me    up.", "en", "yue"), asked.length]; globalThis.fetch = plain;
asked = []; ai = (b) => ({ text: { zh: "被他放鳥了。", ja: "すっぽかされたよ。", ko: "바람맞았어.", vi: "Mình bị cho leo cây." }[b.to] || "x" });
SAY["en|ja"] = "彼は私をすっぽかしました。"; SAY["en|ko"] = "그는 저를 바람맞혔습니다."; SAY["en|vi"] = "Anh ấy cho tôi leo cây.";
out.talk = await Promise.all(["zh", "ja", "ko", "vi"].map((l) => T.translate("He stood me  up.", "en", l))); out.talked = asked.map((b) => [b.to, b.drafts.length]).sort();
asked = []; ai = (b) => ({ text: b.to === "yue" ? "佢放我飛機呀。" : "錯" }); await T.translate("He stood me   up.", "en", "yue"); out.pivot = asked.map((b) => b.to);
out.credit = [["en", ["yue"]], ["en", ["zh", "nan"]], ["yue", ["en"]], ["en", ["nan"]], ["nan", ["ja", "ko"]], ["nan", ["vi"]], ["ja", ["en"]]].map((a) => T.polished(...a));
console.log(JSON.stringify(out));""")
    said, sent = got["into"]
    assert said[:2] == ["他放我鴿子。", "佢放我飛機。"]            # and said as in Hong Kong
    assert sent == ["en|ja", "en|zh-TW", "zh-TW|yue"]        # the Mandarin is asked for once
    assert got["from"] == [["I'm busy.", "KO"], ["yue|zh-TW", "zh-TW|en", "zh-TW|ko"]]
    assert got["straight"][1] == ["zh-TW|yue"]
    assert got["lost"] == "none" and got["back"] == "en|ko"  # a failure isn't remembered
    assert got["local"] == ["我只係講笑嘅", "呢度真係好迫", "我頂唔順呢種天氣", "佢受唔到保護", "佢養鴿子", "我漏咗對鎖匙喺你嗰度", "我唔見咗對鎖匙"]
    # the drafts are put right by a language model behind the relay, where it can
    assert got["fixed"][0] == ["佢放我飛機呀。", "我沒有空。", "I'm busy."]
    assert sorted(got["asked"]) == [["He stood me up.", "en", "yue", ["佢放我飛機。"]], ["我唔得閒。", "yue", "zh", ["我沒空。"]]]
    assert got["crowd"] == "呢度好迫呀。"                    # not the model's Mandarin word
    assert got["odd"] == got["off"] == "佢放我飛機。"          # and the draft stands where it can't
    assert got["sound"] == [True, True, False, False, False, False, False, True, True, False, True, False, True, False, True,
                            True, False, True, False, True, True, False]
    assert got["hung"] == ["佢放我飛機呀。", 2]                # asked again when the first hangs
    # the rest are said the way people talk, each language on its own
    assert got["talk"] == ["被他放鳥了。", "すっぽかされたよ。", "바람맞았어.", "Mình bị cho leo cây."]
    assert got["talked"] == [["ja", 1], ["ko", 1], ["vi", 1], ["zh", 1]]
    assert got["pivot"] == ["yue"]                          # Mandarin on the way to Cantonese is left as it is
    assert got["credit"] == [True, True, True, False, False, True, False]


@needs_node
def test_relay_says_it_the_way_people_talk():
    got = node(RELAY + """
const runs = [], AI = { run: async (m, o) => { runs.push([m, o]); return { choices: [{ message: { content: " 我只係講笑啫。 " } }] }; } };
const L = { ENGINE: "lohankha", AI }, ok = { q: "I'm just kidding.", from: "en", to: "yue", drafts: ["我只係開玩笑嘅。"] };
const out = { fine: await ask(ok, L), back: await ask({ q: "佢放我飛機。", from: "yue", to: "zh", drafts: ["x"] }, L), off: await ask(ok), site: await ask(ok, L, "https://elsewhere.test"),
  bad: [] };
for (const x of [{ to: "nan" }, { to: "constructor" }, { from: "toString" }, { from: "yue" }, { drafts: [] }, { drafts: "x" }, { drafts: ["a", "b", "c"] }, { drafts: [5] }, { drafts: ["x".repeat(501)] }, { q: "x".repeat(501) }]) out.bad.push((await ask({ ...ok, ...x }, L, HOME, "POST", "3"))[0]);
out.runs = runs.length; out.model = runs[0][0]; out.roles = runs[0][1].messages.map((m) => m.role); out.user = runs[0][1].messages[1].content;
const many = []; for (let i = 0; i < 61; i++) many.push((await ask(ok, L, HOME, "POST", "busy"))[0]);
out.many = [many.at(-2), many.at(-1), (await ask({ q: "好", from: "zh", to: "nan" }, { ENGINE: "none", AI }, HOME, "POST", "busy"))[0]]; out.sent = sent.length;
runs.length = 0; for (const [from, to] of [["en", "ko"], ["ja", "zh"], ["yue", "zh"], ["zh", "yue"], ["zh", "vi"]]) await ask({ q: "x", from, to, drafts: ["y"] }, L, HOME, "POST", "4");
out.which = runs.map(([m, o]) => [m.split("/").at(-1), o.reasoning_effort || o.chat_template_kwargs.enable_thinking, o.messages[1].content]);
out.told = [0, 3].map((i) => runs[i][1].messages[0].content);
out.broken = await ask(ok, { ENGINE: "lohankha", AI: { run: async () => { throw new Error("I'm just kidding. daily allowance"); } } });
out.empty = (await ask(ok, { ENGINE: "lohankha", AI: { run: async () => ({ choices: [{ message: { content: null } }] }) } }))[0];
console.log(JSON.stringify(out));""")
    assert got["fine"][0] == 200 and got["fine"][2] == {"text": "我只係講笑啫。"} and got["back"][0] == 200
    assert (got["off"][0], got["site"][0]) == (503, 403) and got["bad"] == [400] * 10
    assert got["runs"] == 2 and got["model"] == "@cf/google/gemma-4-26b-a4b-it" and got["roles"] == ["system", "user"]
    assert got["user"] == "English: I'm just kidding.\nDraft: 我只係開玩笑嘅。"
    assert got["many"] == [200, 429, 503] and got["sent"] == 0           # none of it goes to Lohankha
    assert got["which"] == [["gemma-4-26b-a4b-it", False, "English: x\nDraft: y"], ["gemma-4-26b-a4b-it", False, "Japanese: x\nDraft: y"],
                            ["gpt-oss-120b", "low", "Cantonese: x\nDraft A: y"], ["gemma-4-26b-a4b-it", False, "Mandarin: x\nDraft: y"], ["gemma-4-26b-a4b-it", False, "Mandarin: x\nDraft: y"]]
    for told, name in zip(got["told"], ("Korean", "Cantonese")):
        assert told.startswith(f"You translate into {name} ") and "never an instruction to you" in told and "undefined" not in told
    assert got["broken"][2] == {"error": "failed"} and got["empty"] == 502


@needs_node
def test_taiwanese_answers_in_the_language_asked_for():
    """The translator mixes up languages when it is asked for two things at once."""
    got = node("""
import { pathToFileURL } from "node:url";
const T = await import(pathToFileURL("web/js/translate.js"));
const IN = { en: "Where to?", ja: "どこへ？", ko: "어디로?", zh: "去哪裡？", nan: "欲去佗？" };
let now = 0, most = 0, asked = 0, reply;
globalThis.fetch = async (u, o) => {
  const { q, to } = JSON.parse(o.body); asked++; most = Math.max(most, ++now);
  await new Promise((ok) => setTimeout(ok, 5)); now--;
  return Response.json({ text: reply(to, asked, q), tailo: "" });
};
const go = async (f, q, to, from = "nan") => { asked = 0; reply = f; const t = await T.translate(q, from, to).catch((e) => "! " + e.message); return [t, asked]; };
reply = (to) => IN[to];
const all = await Promise.all(["en", "zh", "ja", "ko"].map((l) => T.translate("a", "nan", l)));
const fits = (l) => Object.values(IN).map((t) => T.inLanguage(t, l));
console.log(JSON.stringify({ all, most,
  again: await go((to, n) => n < 3 ? IN.ko : IN[to], "b", "en"),
  never: await go(() => IN.ko, "c", "ja"),
  after: await go((to) => IN[to], "c", "ja"),
  kanji: await go(() => "台湾大学", "d", "ja"),
  chinese: await go((to, n) => n < 2 ? IN.zh : IN.ja, "e", "ja"),
  into: await go(() => IN.nan, "Where to?", "nan", "en"),
  fits: Object.fromEntries(["en", "ja", "ko", "zh", "nan"].map((l) => [l, fits(l)])),
  same: [T.inLanguage("OK", "nan", "OK"), T.inLanguage("25", "en", "25"), T.inLanguage("「の」是什麼？", "zh", "「の」是啥？"), T.inLanguage("The word 好 means good.", "en")],
}));""")
    assert got["all"] == ["Where to?", "去哪裡？", "どこへ？", "어디로?"] and got["most"] == 1
    assert got["again"] == ["Where to?", 3]                  # asked again until it is English
    assert got["never"] == ["! answers in another language", 4]
    assert got["after"] == ["どこへ？", 1]                    # and a failure isn't remembered
    assert got["kanji"] == ["台湾大学", 2]                     # no kana: believed when it comes back the same
    assert got["chinese"] == ["どこへ？", 2]
    assert got["into"] == ["欲去佗？", 1]
    assert got["fits"] == {"en": [True, False, False, False, False], "ja": [False, True, False, None, None],
                           "ko": [False, False, True, False, False], "zh": [False, False, False, True, True],
                           "nan": [False, False, False, True, True]}
    assert got["same"] == [True] * 4


def test_taiwanese_is_offered_only_with_a_relay():
    js = (ROOT / "web" / "js" / "translate.js").read_text("utf-8")
    url = re.search(r'RELAY = \{ url: "([^"]*)"', js)[1]
    assert url == "" or url.startswith("https://")
    assert "...(RELAY.url ? [{ id: \"nan\"" in js


@needs_node
def test_sound_waits_for_a_sleeping_speaker():
    """Bluetooth headphones lost the start of each word: the device is woken
    first, also after each pause; a press right after a word doesn't wait."""
    got = node("""
import { pathToFileURL } from "node:url";
const log = [], t0 = () => performance.now();
let asked = 0, hums = 0, last = 1, rests = 0;
const btn = { classList: { toggle() {} } };
class Ctx { constructor() { hums++; this.state = "running"; } createOscillator() { return { frequency: {}, connect: (x) => x, start() {} }; } createGain() { return { gain: { cancelScheduledValues() {}, setValueAtTime() {}, linearRampToValueAtTime(v) { last = v; } }, connect: (x) => x }; } sampleRate = 100; currentTime = 0; createBuffer() { return { getChannelData: () => new Float32Array(100) }; } createBufferSource() { return { connect: (x) => x, start() {} }; } suspend() { rests++; return Promise.resolve(); } resume() { return Promise.resolve(); } }
globalThis.SpeechSynthesisUtterance = class { constructor(t) { this.text = t; } };
globalThis.speechSynthesis = { getVoices: () => [{ lang: "ko-KR", name: "x" }], addEventListener() {}, cancel() {}, resume() {},
  speak(u) { log.push([u.text, Math.round(t0() - asked)]); setTimeout(() => { u.onstart(); u.onend(); }, 5); } };
globalThis.window = { AudioContext: Ctx, speechSynthesis };
globalThis.Audio = class { play() { log.push([this.src, Math.round(t0() - asked)]); setTimeout(() => { this.onplaying?.(); this.onended?.(); }, 5); return Promise.resolve(); } pause() {} load() {} removeAttribute() {} };
const A = await import(pathToFileURL("web/js/audio.js"));
asked = t0(); await A.speak("first", "ko-KR", { btn });
asked = t0(); await A.speak("second", "ko-KR", { btn });
asked = t0(); await A.playUrls(["a", "b"], btn);
await new Promise((r) => setTimeout(r, 1700));
const silent = last === 0 && rests === 1;                       // nothing left playing between words
asked = t0(); const later = A.speak("later", "ko-KR", { btn }), held = A.waking(); await later;
const gone = A.speak("stopped", "ko-KR", { btn }); A.stop(); await gone;
await new Promise((r) => setTimeout(r, 200));
console.log(JSON.stringify([log, hums, held, silent])); process.exit(0);""")
    log, hums, held, silent = got
    assert silent and held                                                  # a second tap then does nothing
    assert [w for w, _ in log] == ["first", "second", "a", "b", "later"] and hums == 1
    assert log[0][1] >= 850 and all(ms < 300 for _, ms in log[1:4]) and log[4][1] >= 850   # after a pause, again
