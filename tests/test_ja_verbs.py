"""Japanese verbs and adjectives read in the form they are in
(ja_verbs.py for the stems, web/js/ja.js for the endings)."""
import json
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from hanzihub import build_web, paths
from hanzihub.ja_verbs import verbs_of

VERBS = json.loads((paths.ROOT / "data" / "raw" / "jmdict" / "ja_verbs.json").read_text("utf-8"))

# text → each kanji word and its reading; a lone kanji (人) has none here
LINES = {
    "日本に住んでいる": "にほん すんで", "食べました": "たべました", "食べさせられました": "たべさせられました",
    "新しくて高かった": "あたらしくて たかかった", "寒くなかった": "さむくなかった", "静かな部屋": "しずか へや",
    # 来る changes how 来 is read
    "来る": "くる", "来ました": "きました", "来ない": "こない", "来られる": "こられる", "來ました": "きました",
    # 行く and 行う, by the words before them
    "学校に行った": "がっこう いった", "会議を行った": "かいぎ おこなった", "彼女を迎えに行った": "かのじょ むかえ いった",
    "会議は昨日行われた": "かいぎ きのう おこなわれた",
    # two verbs that share a form
    "電車を降りました": "でんしゃ おりました", "雨が降ります": "あめがふります", "降ります": "ふります／おります",
    "窓を開けて": "あけて", "本を開いて": "ひらいて", "毎日学校へ通って": "まいにち がっこう かよって",
    "使い辛い": "つかい づらい", "人生は辛い": "じんせい つらい",
    # a noun and する isn't the verb its last kanji starts
    "電話した": "でんわ", "指示した": "しじ", "勉強して寝ます": "べんきょう ねます",
    # a noun whose last kanji belongs to the verb after it
    "成人向け": "せいじん むけ", "大学行った": "だいがく いった",
    # one kanji alone, before に行く; and 方, "way of"
    "映画を見に来た": "えいが み きた", "漢字の書き方": "かんじ かきかた",
    # written like a form, but words of their own
    "初めて会った": "はじめて あった", "同じように": "おなじ", "確認済み": "かくにん ずみ", "予定通り": "よてい どおり", "その通り": "とおり",
    "気持ちがよく分かる": "きもち わかる", "分かんない": "わかんない", "触っちゃだめ": "さわっちゃ",
    # the greeting, and 今日 + は
    "今日は": "こんにちは", "今日は寿司を食べた": "きょう すし たべた",
}
NODE = """
globalThis.fetch = async (u) => ({ ok: true, json: async () => (/meta/.test(u) ? { columns: [{ id: "Japanese" }] } : {}) });
const [dataJs, jaJs] = process.argv.slice(1), D = await import(dataJs), J = await import(jaJs);
let input = ""; for await (const x of process.stdin) input += x;
const { ents, lines } = JSON.parse(input);
await D.init();
console.log(JSON.stringify(lines.map((t) => {
  const list = D.chars(t);
  return J.jaCells(list, list.map((c) => ents[c] || null)).filter((c) => c.word).map((c) => c.r.t).join(" ");
})));
"""


def test_stems():
    first = {s: VERBS[s].split()[0] for s in ["住", "食べ", "行", "勝", "弾", "新し", "愛", "気に入"]}
    assert first == {"住": "すm", "食べ": "たべ1t", "行": "いI", "勝": "かc", "弾": "ひkt", "新し": "あたらしi", "愛": "あいSt", "気に入": "きにいr"}
    assert set(VERBS["来"].split()) >= {"きx", "くy", "こq"}
    assert "いj" in VERBS["良"].split()                       # 良い いい, but 良く よく


def test_a_stem_reads_like_its_kana():
    # a reading that belongs to another spelling isn't taken: 気持ちがよい, きもちがいい
    el = ET.fromstring("<entry><k_ele><keb>仲がよい</keb><ke_pri>spec1</ke_pri></k_ele><r_ele><reb>なかがいい</reb></r_ele><r_ele><reb>なかがよい</reb></r_ele>"
                       "<sense><pos>adjective (keiyoushi) - yoi/ii class</pos></sense></entry>")
    assert {(s, r) for s, r, *_ in verbs_of(el)} == {("仲がよ", "なかがよ")}


def test_stems_sit_on_every_spelling():
    xv, _ = build_web.word_readings_ja({c: {} for c in "学學来來"}, build_web.JA_VERBS)
    assert xv["學"]["学"] == xv["学"]["学"] and xv["來"]["来"] == VERBS["来"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_lines():
    chars = {c: {} for t in LINES for c in t if ord(c) > 0x3400}
    xj, jf = build_web.word_readings_ja(chars)
    xv, _ = build_web.word_readings_ja(chars, build_web.JA_VERBS)
    ents = {c: {"xj": xj.get(c, {}), "xv": xv.get(c, {}), "jf": jf.get(c, "")} for c in chars}
    js = paths.ROOT / "web" / "js"
    out = subprocess.run(["node", "--input-type=module", "-e", NODE, "--", (js / "data.js").as_uri(), (js / "ja.js").as_uri()],
                         input=json.dumps({"ents": ents, "lines": list(LINES)}).encode(), capture_output=True, timeout=120)
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")
    got = dict(zip(LINES, json.loads(out.stdout)))
    assert got == LINES
