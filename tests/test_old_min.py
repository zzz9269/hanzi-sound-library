"""Recorded old Min readings, and the Proto-Southern-Min worked out from Kwok's words."""
import pandas as pd
import pytest

from hanzihub import build_web, old_min as om, paths, reconstruct as rc, southern_min as sm

R = om.readings()


@pytest.fixture(scope="module")
def positions():
    return rc._mc_positions(pd.read_parquet(paths.ROOT / "data" / "out" / "readings_long.parquet",
                                            columns=["char", "column", "reading"]))


def got(col, char):
    return [r["t"] for r in R[col].get(char, [])]


def test_known_readings():
    assert got(om.MANILA, "東") == ["taŋ1", "tɔŋ1"] and got(om.ZHANGPU, "東") == ["taŋ1", "tɔŋ1"]
    assert [r.get("k") for r in R[om.ZHANGPU]["東"]] == ["v", "l"]
    # 戚林八音 numbers its tones differently: its 5 is 陽平, our 2
    assert got(om.FUZHOU, "人") == ["iŋ2", "nøŋ2"] and got(om.FUZHOU, "水")[0] == "tsui3"


def test_another_words_reading_is_named_or_dropped():
    assert {r["t"]: r.get("w") for r in R[om.MANILA]["人"]} == {"dzin2": None, "laŋ2": "儂"}
    assert "tã1" not in got(om.MANILA, "今")


def test_simplified_mix_ups_are_sorted_out():
    assert "au6" in got(om.MANILA, "後")            # typed as 后 in the table
    assert got(om.MANILA, "面") == ["bin6", "bian6"] and got(om.MANILA, "麵")[0] == "mĩ6"


def test_two_code_points_of_one_character():
    assert got(om.ZHANGPU, "內") == got(om.ZHANGPU, "内") != []


def test_coverage():
    assert len(R[om.MANILA]) > 3400 and len(R[om.ZHANGPU]) > 9000 and len(R[om.FUZHOU]) > 9700


def test_worked_out_forms_score_on_hidden_words(positions):
    asked, wrong = sm.score(positions)
    assert asked > 300 and len(wrong) / asked < .06


def test_worked_out_forms(positions):
    new, published = sm.worked_out(positions), sm.forms()
    assert len(new) > 950 and not set(new) & set(published)
    assert new["東"]["t"] == "*taŋ1" and "冬 *taŋ1" in new["東"]["f"] and new["東"]["k"] == "fit"
    listed = {f"{c} {f['t']}" for c, fs in published.items() for f in fs}
    for char, d in new.items():
        assert set(d["f"]) | set(d["i"]) <= listed and len(d["w"]) >= sm.MIN_PLACES, char


def test_columns_are_described():
    assert set(build_web.MIN_HISTORY) <= set(build_web.COLUMN_INFO)
