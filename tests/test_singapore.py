"""Singaporean Hokkien (hanzihub.singapore and its place in the web build)."""
import pytest

from hanzihub import appkit as ak
from hanzihub import build_web
from hanzihub import singapore as sg

T = sg.load()


def rows(c):
    return {r[0]: r[1:] for r in T["chars"][c]}


def test_recorded_readings_lead():
    assert T["chars"]["人"][0][0] == "lâng"
    assert T["chars"]["自"][0][0] == "chīr"            # Taipei chū
    assert {f for f, (kind, *_) in rows("我").items() if not kind} == {"góa", "óa"}


def test_readings_say_how_they_are_known():
    assert rows("學")["o̍h"][0] == "" and "學" in rows("學")["o̍h"][1]     # with the word it is in
    assert rows("東")["tang"][0] == "g"                 # general Hokkien, not recorded for Singapore
    assert {k for rs in T["chars"].values() for _, k, _, _ in rs} == {"", "g", "f"}
    for rs in T["chars"].values():                      # recorded before unrecorded
        kinds = [bool(r[1]) for r in rs]
        assert kinds == sorted(kinds) and len(rs) <= sg.MAX_SHOWN
        assert len({r[0] for r in rs}) == len(rs)


def test_words_pair_with_characters():
    assert sg._syllables("學生", "ha̍k-seng") == [("學", "ha̍k"), ("生", "seng")]
    assert sg._syllables("今仔日", "kiaⁿ-ji̍t") == []     # a contraction


def test_table_matches_the_pages():
    own, words = sg.recorded()
    assert words == T["words"]
    for c, rs in own.items():
        assert {r for r, _ in rs} & set(rows(c)), c


def test_coverage():
    kinds = [rs[0][1] for rs in T["chars"].values()]
    assert len(kinds) > 5800 and kinds.count("") > 1800
    assert len(T["words"]) > 2600


def test_accuracy_holds():
    pytest.importorskip("sklearn")
    s = sg.score()
    for k, least in (("one Hokkien reading everywhere", .95), ("general", .9), ("worked out", .9)):
        right, n = s[k]
        assert right / n >= least, k


def test_hints_use_singapore_sounds():
    r = ak.romanization_to_english
    assert r("seng", "poj-sg") == "sehng˦˦" and r("seng", "poj").startswith("sing")
    assert r("hóe", "poj-sg") == "hweh˦˨"
    assert r("gīrn", "poj-sg") == "gihn˨˨"


def test_web_column():
    assert build_web.COLUMN_INFO[sg.COLUMN][0] == "Singaporean Hokkien"
    tong, tang = build_web.singapore_readings("東")
    assert "s" not in tong and "東" in tong["w"]
    assert tang["s"] == "g" and "w" not in tang
    assert all("a" not in r for r in (tong, tang))      # no recordings, so no play button


def test_word_readings():
    col = {sg.COLUMN: 0}
    entries = {c: {"v": {0: build_web.singapore_readings(c)}} for c in "中學代誌"}
    xg = build_web.word_readings_singapore(entries, col)["xg"]
    assert xg["代"]["代誌"] == "tāi chì"
    assert xg["中"]["中學"].split()[1] in ("o̍h", "ha̍k")


def test_unrecorded_words_follow_general_hokkien():
    # 方 is recorded as png and hng; its bookish hong comes as general Hokkien
    assert rows("方")["png"][0] == "" and rows("方")["hong"][0] == "g"
    col = {sg.COLUMN: 0, "Hokkien": 1}
    entries = {c: {"v": {0: build_web.singapore_readings(c)}} for c in "東方人"}
    assert "東方" not in T["words"]
    xg = build_web.word_readings_singapore(entries, col, {"東方": [["tang", "hong"]], "人": [["lâng"]]})["xg"]
    assert xg["東"]["東方"] == "~tang ~hong"
    # of several forms, the one closest to Singapore's readings: hóe, not Taiwan's hé
    xg2 = build_web.word_readings_singapore({}, col, {"火山": [["hé", "soaⁿ"], ["hóe", "soaⁿ"]]})["xg"]
    assert xg2["火"]["火山"] == "~hóe ~soaⁿ"
    assert "姣" not in build_web.word_readings_singapore({}, col, {"姣呢": [["hiâu", "⁻neh"]]})["xg"]
    every = {c: {**entries.get(c, {}), "xg": dict(ws)} for c, ws in xg.items()}
    col3 = {**col, "Cantonese": 2, "Teochew": 3}
    build_web.drop_plain_words(every, col3, {})
    assert "人" not in every["人"].get("xg", {})         # the same as its first reading


def test_very_common_variants_have_readings():
    # Wiktionary's page is 為, not 爲, which only points to it
    assert all(c in T["chars"] for c in "為眾偽啟")
    assert set(rows("為")) == {"ûi", "ūi"}               # "to do", "because"
