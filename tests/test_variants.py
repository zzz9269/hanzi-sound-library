"""One character's forms share their readings; lookalikes don't."""
import pytest

from hanzihub import variants as V

COLS = ["Mandarin", "Cantonese", "Hokkien", "Middle Chinese (Baxter)", "Korean (Hangul)", "Japanese", "Japanese On"]
IDX = {c: i for i, c in enumerate(COLS)}


def entry(jt=None, ml=(), ipa=None, **cols):
    names = {"man": 0, "yue": 1, "nan": 2, "mc": 3, "ko": 4, "ja": 5, "on": 6}
    e = {"v": {str(names[k]): [{"t": t, **({"m": 1} if k in ml else {})} for t in v.split()] for k, v in cols.items()}}
    if ipa:
        e["i"] = {"2": [{"t": ipa}]}
    return {**e, **({"jt": jt} if jt else {})}


def col(e, k):
    return [r["t"] for r in (e.get("v") or {}).get(IDX[k], [])]


@pytest.fixture
def entries():
    return {
        "関": entry(man="guān", yue="gwaan1", mc="kwan¹", ml=("mc",), ja="カン ケン",
                   jt={"o": {"ケン": "goon", "カン": "kan'on"}, "j": 1}),
        "關": entry(man="guān", yue="gwaan1", nan="koan", mc="kwæn¹", ja="カン", jt={"o": {"カン": "kan'on"}}),
        "伝": entry(man="yún", yue="wan4", ja="デン"),
        "傳": entry(man="chuán zhuàn", yue="cyun4", nan="thoân", mc="ɖjwen¹", ja="デン"),
        "芸": entry(man="yún", yue="wan4", mc="ɣjun¹", ja="ウン ゲイ"),
        "藝": entry(man="yì", yue="ngai6", nan="gē", mc="ŋjej³", ja="ゲイ"),
        "衆": entry(man="zhòng", ipa="tsioŋ˦˦"),
        "眾": entry(man="zhòng", nan="chèng", mc="t͡ɕuŋʷ³"),
        "着": entry(man="zhe zhuó", yue="zoek6"),
        "著": entry(man="zhù zhuó zhe", yue="zyu3 zoek6", nan="tù tio̍h", mc="ʈjo³"),
        "颱": entry(man="tái", yue="toi4"),
        "台": entry(man="tái", yue="toi4", nan="tâi", mc="doj¹"),
        "隣": entry(man="lín", yue="leon4"),
        "鄰": entry(man="lín", yue="leon4", nan="lîn", mc="lin¹"),
        "係": entry(man="xì"),
        "証": entry(man="zhèng", mc="t͡ɕieŋ³", ko="정"),
        "證": entry(man="zhèng", nan="chèng", mc="t͡ɕiŋ³", ko="증"),
    }


TAB = {"jp": {"関": "關", "伝": "傳", "芸": "藝", "証": "證"}, "std": [["眾", "衆"], ["着", "著"]],
       "simp": [["台", "颱"]], "loose": [["鄰", "隣"]]}


def test_japanese_form_gets_the_traditional_rows_and_back(entries):
    new, taken = V.fill(entries, IDX, {}, TAB)
    assert col(new["関"], "Hokkien") == ["koan"]
    assert col(new["関"], "Middle Chinese (Baxter)") == ["kwæn¹"]          # recorded, not predicted
    assert taken["関"]["Hokkien"] == "關" and new["関"]["sf"] == [["關", "t", 1]]
    assert new["關"]["jt"]["o"] == {"ケン": "goon", "カン": "kan'on"}
    assert taken["關"] == {}


def test_a_japanese_form_with_no_history_reads_as_its_traditional_one(entries):
    new, _ = V.fill(entries, IDX, {}, TAB)
    assert col(new["伝"], "Mandarin") == ["chuán", "zhuàn", "yún"]


def test_lookalikes_stay_apart(entries):
    links = V.links(entries, IDX, {}, TAB)
    assert "芸" not in links and "藝" not in links
    assert "颱" not in links                    # 台 is only how 颱 is simplified
    assert "着" not in links                    # 着 isn't read zhù


def test_a_spelled_reading_joins_an_ipa_one(entries):
    new, _ = V.fill(entries, IDX, {}, TAB)
    assert col(new["衆"], "Hokkien") == ["chèng"]
    assert new["衆"]["i"][2] == [{"t": "tsioŋ˦˦"}]


def test_lesser_forms_only_take(entries):
    links = V.links(entries, IDX, {}, TAB)
    assert links["隣"] == [("鄰", "o")] and "鄰" not in links


def test_simplified_forms_are_left_to_the_app(entries):
    links = V.links(entries, IDX, {"関": "關"}, TAB)
    assert "関" not in links and links["關"] == [("関", "j")]


def test_a_page_that_says_see_another(entries):
    entries["盃"], entries["杯"] = entry(man="bēi", ko="배"), entry(man="bēi", nan="poe", mc="pwoj¹")
    tab = {**TAB, "see": [("盃", "杯"), ("着", "著"), ("藝", "芸")]}
    links = V.links(entries, IDX, {}, tab)
    assert links["盃"] == [("杯", "o")] and "杯" not in links
    assert "着" not in links and "藝" not in links          # the readings must still agree


def test_hand_checked_forms_lead_with_the_main_reading(entries):
    entries["綉"], entries["繡"] = entry(man="tòu xiù"), entry(man="xiù", nan="siù")
    entries["閑"], entries["閒"] = entry(man="xián", mc="ɣɛn¹"), entry(man="xián jiān", nan="êng hân", mc="kɛn¹")
    new, _ = V.fill(entries, IDX, {}, TAB)
    assert col(new["綉"], "Mandarin") == ["xiù", "tòu"] and col(new["綉"], "Hokkien") == ["siù"]
    assert col(new["閑"], "Hokkien") == ["êng", "hân"] and col(new["閑"], "Middle Chinese (Baxter)") == ["ɣɛn¹"]


def test_survey_hokkien_joins_the_other_forms(entries):
    entries["煅"] = {**entry(man="duàn", nan="toān"), "hs": 1}
    entries["鍛"] = entry(man="duàn", nan="toàn")
    new, _ = V.fill(entries, IDX, {}, {**TAB, "std": [["鍛", "煅"]]})
    assert col(new["煅"], "Hokkien") == ["toàn", "toān"]
    assert not any("hs" in e for e in (*entries.values(), *new.values()))


def test_words_are_found_under_every_form(entries):
    entries["關"]["xh"] = {"關係": "koan hē"}
    new, _ = V.fill(entries, IDX, {}, TAB)
    every = {**entries, **new}
    V.fill_words(every)
    assert every["関"]["cf"] == "關" and every["関"]["xh"]["關係"] == "koan hē"
    assert "cf" not in every["關"]


def test_an_older_lookalikes_onyomi_stays_behind():
    mine = V._merge_types({"o": {"チュウ": "kan'on"}}, {"o": {"キ": "kan'on", "チュウ": "kan'on"}}, "虫")
    assert mine["o"] == {"チュウ": "kan'on"}


def test_an_older_characters_history_makes_way(entries):
    new, _ = V.fill(entries, IDX, {}, TAB)
    assert [col(new["証"], k) for k in ("Middle Chinese (Baxter)", "Korean (Hangul)", "Hokkien")] == [["t͡ɕiŋ³"], ["증"], ["chèng"]]


def test_the_committed_table():
    t = V.table()
    assert t["jp"]["関"] == "關" and t["jp"]["駅"] == "驛"
    assert "弁" not in t["jp"]                  # 辨, 瓣 and 辯: no single one
    assert ["台", "颱"] in t["simp"]
