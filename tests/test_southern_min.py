"""Proto-Southern-Min: Kwok's published forms, as listed, minus other words' forms."""
import re

from hanzihub import build_web, southern_min as sm
from hanzihub.reconstruct import _tsv

FORMS = sm.forms()


def test_every_form_is_in_the_published_list():
    listed = {}
    for r in _tsv("proto_southern_min_kwok.tsv"):
        listed.setdefault(r["char"], "")
        listed[r["char"]] += " ~ " + r["notes"].replace("õ\u0303", "õ")
    for char, fs in FORMS.items():
        for f in fs:
            assert re.search(rf"(?<![^\s*]){re.escape(f['t'][1:])}(?![^\s])", listed[char]), (char, f)
            assert f["g"] and "<" not in f["g"], (char, f)
    assert len(FORMS) == len({r["char"] for r in _tsv("proto_southern_min_kwok.tsv")}) - 4


def test_known_forms():
    got = {c: [f["t"] for f in FORMS[c]] for c in "花水手心天鹽唔"}
    assert got == {"花": ["*hue1"], "水": ["*tsui3"], "手": ["*tsʰiu3"], "心": ["*sim1"],
                   "天": ["*tʰĩ1"], "鹽": ["*iam2", "*sĩ6"], "唔": ["*m6"]}
    assert [f["g"] for f in FORMS["鹽"]] == ["salt", "to salt"]
    assert FORMS["尾"][0]["g"] == "tail; measure word for fish"


def test_other_words_are_left_out():
    listed = {(r["char"], "*" + a.strip().lstrip("*")) for r in _tsv("proto_southern_min_kwok.tsv")
              for a in r["notes"].split("~")}
    assert set(sm.SKIP) <= listed                       # each still names a listed form
    assert [f["t"] for f in FORMS["事"]] == ["*sɿ6"]
    assert not {"層", "樹", "綴", "簪"} & set(FORMS)


def test_uncertain_marks_are_kept():
    assert FORMS["看"][0]["q"] == 1 and "q" not in FORMS["花"][0]
    assert [f.get("q") for f in FORMS["六"]] == [None, 1]


def test_column_is_described():
    assert build_web.COLUMN_INFO[sm.COLUMN][0] == "Proto-Southern-Min"
