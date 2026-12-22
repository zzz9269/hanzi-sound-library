"""Japanese words read as words (ja_words.py, build_web.word_readings_ja)."""
import json
import xml.etree.ElementTree as ET

from hanzihub import build_web, paths
from hanzihub.ja_words import words_of


def test_committed_readings():
    d = json.loads((paths.ROOT / "data" / "raw" / "jmdict" / "ja_words.json").read_text("utf-8"))
    first = {w: d[w].split(",")[0] for w in ["今日", "大人", "東京", "学生", "上海", "食べる", "審査", "明日"]}
    assert first == {"今日": "きょう", "大人": "おとな", "東京": "とうきょう", "学生": "がくせい", "上海": "シャンハイ",
                     "食べる": "たべる", "審査": "しんさ", "明日": "あした"}
    assert "こんち" not in d["今日"]                  # not marked as common


def test_reading_restrictions():
    # a reading limited to one spelling isn't given to the other
    el = ET.fromstring("<entry><k_ele><keb>甲乙</keb></k_ele><k_ele><keb>甲丙</keb></k_ele>"
                       "<r_ele><reb>こうおつ</reb><re_restr>甲乙</re_restr></r_ele><r_ele><reb>こうへい</reb><re_restr>甲丙</re_restr></r_ele>"
                       "<sense><gloss>x</gloss></sense></entry>")
    assert [(w, r) for w, _, r in words_of(el)] == [("甲乙", ["こうおつ"]), ("甲丙", ["こうへい"])]


def test_words_sit_on_every_spelling():
    e = {c: {} for c in "学學审審東"}
    xj, jf = build_web.word_readings_ja(e)
    assert xj["学"]["学生"] == xj["學"]["学生"] == "がくせい"
    assert xj["審"]["審査"] == "しんさ" and "学" in jf["學"]


def test_older_spellings_take_the_modern_forms_types():
    ix = {"Japanese On": 0, "Middle Chinese (position)": 1}
    e = {"學": {"v": {0: [{"t": "gaku"}], 1: [{"t": "匣二江入"}]}}, "学": {"v": {0: [{"t": "gaku"}]}},
         "瀋": {"v": {0: [{"t": "shin"}], 1: [{"t": "昌三侵上"}]}}, "沈": {"v": {0: [{"t": "chin"}, {"t": "shin"}], 1: [{"t": "澄三侵平"}]}}}
    jt = {"学": {"o": {"ガク": "goon", "カク": "kan'on"}, "k": ["まなぶ"], "j": 1}, "沈": {"o": {"シン": "kan'on"}}}
    got = build_web.share_ja_types(jt, e, ix)
    assert got["學"] == {"o": {"ガク": "goon"}, "f": "学"}       # カク isn't on 學's own list
    assert "瀋" not in got
