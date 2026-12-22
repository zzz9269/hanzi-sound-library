"""Japanese names read as names (ja_names.py): 藻岩 もいわ, 新宿 しんじゅく."""
import json
import xml.etree.ElementTree as ET

import pytest

from hanzihub import ja_names as N


@pytest.fixture(scope="module")
def names():
    return N.load()


def test_committed_readings(names):
    first = {w: names[w].lstrip("=?!").split(",")[0] for w in
             ["藻岩", "藻岩山", "新宿", "日本橋", "我孫子", "佐藤", "長谷川", "五反田", "霞ヶ関", "夏目漱石"]}
    assert first == {"藻岩": "もいわ", "藻岩山": "もいわやま", "新宿": "しんじゅく", "日本橋": "にほんばし",
                     "我孫子": "あびこ", "佐藤": "さとう", "長谷川": "はせがわ", "五反田": "ごたんだ",
                     "霞ヶ関": "かすみがせき", "夏目漱石": "なつめそうせき"}


def test_no_clear_reading_is_marked(names):
    # 角田 is つのだ and かくだ about equally often
    assert "?" in names["角田"] and {"つのだ", "かくだ"} <= set(names["角田"].lstrip("=?!").split(","))


def test_known_people_come_before_unused_surnames(names):
    assert names["李白"].startswith("りはく")


def test_names_and_ordinary_words(names):
    words = json.loads(N.WORDS.read_text("utf-8"))
    assert names["上野"].startswith("=!うえの") and words["上野"] == "こうずけ"
    assert names["平野"].startswith("=ひらの") and words["平野"].startswith("へいや")      # everyday word stays first
    assert "!" not in names["山上"]                                             # not a well-known name
    # a word whose dictionary reading is the name's own isn't repeated
    assert not {"東京", "日光", "大学", "公園"} & names.keys()
    for w, r in names.items():
        if w in words and r != "=":
            assert r.lstrip("=?!").split(",")[0] not in words[w].split(","), w


def test_ordinary_chinese_words_are_not_names(names):
    # each is a rare Japanese surname, but means "tomorrow", "spend it all", "21"
    assert not {"明天", "花光", "廿一"} & names.keys()
    zh = N.chinese_words()
    assert {"明天", "学生", "學生"} <= zh and not {"長崎市", "足立"} & zh


def test_given_names_only_after_a_surname(names):
    assert names["*一郎"].startswith("いちろう") and "一郎" not in names
    assert names["鈴木"].startswith("=すずき")
    assert names["山本"] == "="                                  # JMdict already reads it やまもと
    assert "=" in names["高木"] and "=" not in names.get("大家", "")    # 大家好 is a greeting
    fam, own = N.people_say([("鈴木一郎", "すずきいちろう"), ("鈴木花", "ブルース")],
                            {"鈴木": {"すずき"}}, {"一郎": {"いちろう"}, "花": {"はな"}})
    assert fam == {"鈴木": 1} and own == {"一郎": {"いちろう": 1}}


def test_shape(names):
    for w, r in names.items():
        if r == "=":
            continue
        rs, given = r.lstrip("=?!").split(","), w[0] == "*"
        assert (1 if given else 2) <= len(w.lstrip("*")) <= (3 if given else 8), w
        assert 1 <= len(rs) <= 3 and all(rs) and len(set(rs)) == len(rs), w
        assert "?" not in r or len(rs) > 1, w


def test_longer_names_show_the_usual_reading():
    names = {"三田": ["さん", "さんだ", "みた"]}
    got = N.support(names, [("三田市", "さんだし", {"place name"}), ("三田尻", "みたじり", {"place name"}),
                            ("三田駅", "みたえき", {"railway station"})])
    assert got["三田"] == {"さんだ": 10, "みた": 4}             # and none for さん
    assert N.usual(["a"], {}) == (True, ["a"])
    assert N.usual(["a", "b", "c"], {"b": 30, "a": 5}) == (True, ["b", "a"])
    assert N.usual(["a", "b"], {"a": 5, "b": 6}) == (False, ["b", "a"])
    assert N.usual(["a", "b"], {}) == (False, ["a", "b"])
    assert N.usual(["a", "b"], {}, {"a": 1, "b": 1}) == (True, ["a", "b"])             # one place, said two ways
    assert N.usual(["a", "b"], {}, {"a": 1, "b": 2}) == (False, ["a", "b"])
    assert N.usual(["a", "b"], {}, {"a": 1, "b": 2}, {"b"}) == (True, ["b", "a"])      # 李白 the poet
    assert N.usual(["a", "b"], {"a": 20}, {"a": 1, "b": 2}, {"b"}) == (True, ["a"])


def test_court_names_and_restrictions():
    assert N.tidy("藤原", ["ふじわら", "ふじわらの"]) == ["ふじわら"]
    assert N.tidy("上野", ["うえ", "うえの"]) == ["うえ", "うえの"]
    el = ET.fromstring("<entry><k_ele><keb>甲乙</keb></k_ele><k_ele><keb>甲丙</keb></k_ele>"
                       "<r_ele><reb>こうおつ</reb><re_restr>甲乙</re_restr></r_ele><r_ele><reb>かぶと</reb></r_ele></entry>")
    assert N.pairs_of(el) == [("甲乙", "こうおつ"), ("甲乙", "かぶと"), ("甲丙", "かぶと")]
