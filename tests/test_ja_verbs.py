"""Japanese sentences: verbs and adjectives read in the form they are in
(ja_verbs.py for the stems, web/js/ja.js for the endings), and one kanji by
itself read by what is around it (ja_single.py, web/js/ja-alone.js)."""
import json
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from hanzihub import build_web, paths
from hanzihub.ja_verbs import verbs_of

JMDICT = paths.ROOT / "data" / "raw" / "jmdict"
VERBS = json.loads((JMDICT / "ja_verbs.json").read_text("utf-8"))
SINGLE = json.loads((JMDICT / "ja_single.json").read_text("utf-8"))

# text → how each kanji word in it is read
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
    "窓を開けて": "まど あけて", "本を開いて": "ほん ひらいて", "毎日学校へ通って": "まいにち がっこう かよって",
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
# one kanji by itself
ALONE = {
    "人が多い": "ひと おおい", "アメリカ人の友達": "じん ともだち", "桜の花が咲く": "さくら はな さく", "店の前で待つ": "みせ まえ まつ",
    # numbers: the counter's sound changes, and 1人, 3日 are words of their own
    "3人で行く": "にん いく", "1人で行く": "ひとり いく", "2人前を食べる": "ににんまえ たべる", "3月3日に会う": "がつ みっか あう", "2、3日休む": "にち やすむ",
    "1日中雨だった": "いちにちじゅう あめ", "10日間休む": "とおか かん やすむ", "2本と3本と10本": "ほん ぼん ぽん", "5分と10分": "ふん ぷん", "3分の1": "ぶん",
    "3階と4階": "がい かい", "1 日 3 回です": "いちにち かい", "1箱と3箱": "はこ はこ", "魚を三匹買う": "さかな さん びき かう", "本を八冊": "ほん はっ さつ",
    # by the words around it
    "食べる方が": "たべる ほう", "この方は": "かた", "山の方もよい": "やま ほう／かた", "後で会う": "あと あう", "二週間後に会う": "にしゅうかん ご あう",
    "何が好き": "なに すき", "何の話": "なん はなし", "何グラムと何ジュース": "なん なに", "いつの間にか": "ま", "夏の間に": "なつ あいだ", "こんな風に": "ふう", "風が強い": "かぜ つよい",
    "日本中を旅した": "にほんじゅう たびした", "食事中です": "しょくじ ちゅう", "その部屋の主な人": "へや おも ひと",
    # polite words
    "お茶とご飯": "ちゃ はん", "お腹とお金": "なか かね", "お姉ちゃん": "ねえ",
    # in Chinese spelling too
    "國の車": "くに くるま",
    # not known: only part of a verb; and text without kana may be Chinese
    "切が": "-", "人": "-",
}
NODE = """
globalThis.fetch = async (u) => ({ ok: true, json: async () => (/meta/.test(u) ? { columns: [{ id: "Japanese" }] } : {}) });
const [dataJs, jaJs] = process.argv.slice(1), D = await import(dataJs), J = await import(jaJs);
let input = ""; for await (const x of process.stdin) input += x;
const { ents, lines } = JSON.parse(input);
await D.init();
console.log(JSON.stringify(lines.map((t) => {
  const list = D.chars(t);
  return J.jaCells(list, list.map((c) => ents[c] || null)).filter((c) => c.han).map((c) => (c.word || c.alone ? c.r.t : "-")).join(" ");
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


def test_one_kanji():
    assert SINGLE["人"] == {"": "ひと", "#": "にん", "~": "じん,にん"}
    assert SINGLE["私"][""] == "わたし,わたくし" and SINGLE["母"]["お母"] == "かあ"
    # parts of verbs aren't words: 切る, 付く
    assert not SINGLE.get("切", {}).get("") and not SINGLE.get("付", {}).get("")


def test_stems_sit_on_every_spelling():
    xv, _ = build_web.word_readings_ja({c: {} for c in "学學来來"}, build_web.JA_VERBS)
    assert xv["學"]["学"] == xv["学"]["学"] and xv["來"]["来"] == VERBS["来"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_lines():
    lines = {**LINES, **ALONE}
    chars = {c: {} for t in lines for c in t if ord(c) > 0x3400}
    xj, jf = build_web.word_readings_ja(chars)
    xv, _ = build_web.word_readings_ja(chars, build_web.JA_VERBS)
    xs = build_web.kanji_alone_ja(chars)
    ents = {c: {"xs": xs.get(c), "xj": xj.get(c, {}), "xv": xv.get(c, {}), "jf": jf.get(c, "")} for c in chars}
    js = paths.ROOT / "web" / "js"
    out = subprocess.run(["node", "--input-type=module", "-e", NODE, "--", (js / "data.js").as_uri(), (js / "ja.js").as_uri()],
                         input=json.dumps({"ents": ents, "lines": list(lines)}).encode(), capture_output=True, timeout=120)
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")
    got = dict(zip(lines, json.loads(out.stdout)))
    assert got == lines
