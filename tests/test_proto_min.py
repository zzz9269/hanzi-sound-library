# -*- coding: utf-8 -*-
"""Proto-Min (hanzihub.reconstruct): published forms, the comparison of
colloquial readings, and what it refuses to answer."""
import re

import pandas as pd
import pytest

from hanzihub import eval_protomin as ev
from hanzihub import paths
from hanzihub import reconstruct as rc


@pytest.fixture(scope="module")
def data():
    return pd.read_parquet(paths.READINGS_LONG, columns=["char", "column", "reading", "source"])


@pytest.fixture(scope="module")
def forms(data):
    return rc.reconstruct(data)


@pytest.fixture(scope="module")
def blind(data):
    return rc.reconstruct(data, use_published=False)


# ------------------------------------------------------------- accuracy ----
def test_held_out_finals_are_never_wrong(blind):
    s = ev.score_finals(blind, "wu")
    assert s.wrong == 0 and s.right >= 55, s


def test_normans_own_finals_are_never_wrong(blind):
    s = ev.score_finals(blind, "norman")
    assert s.wrong == 0 and s.right >= 30, s


def test_initials_miss_only_the_two_words_with_a_second_meaning(blind):
    s = ev.score_initials(blind)
    assert {c for c, _, _ in s.misses} <= {"淡", "成"}
    assert s.right + s.open >= 28, s


def test_tone_classes_agree_with_kwok(blind):
    assert ev.score_tones(blind).wrong == 0


# ------------------------------------------------------------ published ----
def test_normans_forms_are_shown_as_he_gives_them(forms):
    assert forms["鼎"].form == "*tiaŋᴮ" and "Norman 1981:35" in forms["鼎"].published
    assert forms["崩"].form == "*-peŋᴬ"
    assert forms["厝"].form == "*tšhioᶜ"
    for char, (form, cite) in rc.published_forms().items():
        assert forms[char].form == form and cite


def test_a_published_final_or_initial_always_wins(forms):
    finals, initials = rc.published_finals(), rc.published_initials()
    for char, p in forms.items():
        if p.published:
            continue
        if char in finals:
            assert p.final == finals[char][0] and p.final_cite
        if char in initials:
            assert ev.initial_of(p) == initials[char][0].replace("∅", "") and p.initial_cite


def test_every_gold_row_has_a_source_and_one_final():
    rows = rc._tsv("proto_min_finals.tsv")
    assert all(re.search(r"(Norman|Wu) \d{4}", r["citation"]) for r in rows)
    assert len({r["char"] for r in rows}) == len(rows)
    assert {r["final"] for r in rows} >= set(rc.FINALS) - {"ek"}


# ------------------------------------------------------- what it leaves out --
def test_borrowed_and_bookish_words_have_no_form(forms):
    assert not set("儉侈吝匯佛尹嚴義徐") & set(forms)


def test_two_words_under_one_character_are_left_out(forms):
    assert "淡" not in forms and "成" not in forms


def test_a_rime_with_no_published_word_gets_no_final(forms):
    # *-oŋ is published for 陽韻 (霜 牀); 蒜 酸 (桓韻) sound the same today but go
    # back to an -n final the four dialects don't keep
    assert "霜" in forms and not set("蒜酸算鑽") & set(forms)


def test_a_form_needs_three_witnesses_unless_published(forms):
    for p in forms.values():
        if not p.published and not p.final_cite:
            assert len(p.witnesses) >= rc.MIN_WITNESSES, p
        elif not p.published:
            assert len(p.witnesses) >= 2, p


def test_a_literary_reading_never_counts():
    r = rc.Reading("k", "iã", "A1", 1, True, "泉州")
    assert rc.match({"S": (r,)}, "iaŋ", "A") == {}
    plain = rc.Reading("k", rc._nfd("iã"), "A1", 1, False, "泉州")
    assert rc.match({"S": (plain,)}, "iaŋ", "A") == {"S": (plain,)}


# ------------------------------------------------------- undecided sounds ----
def test_softened_initials_need_jianou_to_say_so():
    assert rc._softness("k", "A", 1, {3}, "k") == "-k"
    assert rc._softness("k", "A", 1, {1}, "k") == "(-)k"      # 缸 and 肝 both have 1
    assert rc._softness("k", "C", 1, {5}, "k") == "k"
    assert rc._softness("d", "A", 2, {5}, "t") == "d"
    assert rc._softness("d", "D", 2, {8}, "t") == "-d"
    assert rc._softness("dž", "A", 2, {5}, "0") == "-dž"      # 船: no consonant left
    assert rc._softness("t", "D", 1, {3, 7}, "t") == "(-)t"


def test_undecided_sibilants_are_bracketed():
    assert rc._sib("t{}h", "š", 1) == "tšh" and rc._sib("d{}", "s", 2) == "dz"
    assert rc._sib("t{}h", "[s]", 1) == "[ts]h" and rc._sib("{}", "[s]", 2) == "[z]"


def test_options_spell_out_the_brackets():
    assert ev.options("(-)[ts]") == {"ts", "tš", "-ts", "-tš"}
    assert ev.options("l(h)") == {"l", "lh"}
    assert ev.options("(ɦ)") == {"", "ɦ"}
    assert ev.options("tšh") == {"tšh"}


def test_syllables_split_into_onset_and_rhyme():
    assert rc.split_syllable("tsʰiã") == ("tsʰ", "iã")
    assert rc.split_syllable("ŋ̍") == ("", "ŋ̍")
    assert rc.split_syllable("sŋ̍") == ("s", "ŋ̍")


# --------------------------------------------------------------- output ----
_FORM = re.compile(r"^\*(\(-\)|-)?(\(ɦ\)|\[(ts|dz|s|z)\]h?|tšh?|džh?|tsh?|dzh?"
                   r"|[pbtdkgmnŋl](h|\(h\))?|[szšžxɣɦʔ])?[aɑeoəiuy]+[mnŋptk]?[ᴬᴮᶜᴰ]$")


def test_every_form_is_one_the_app_can_explain(forms):
    # the same pattern as MIN_RE in web/js/notation.js
    assert [p.form for p in forms.values() if not _FORM.match(p.form)] == []


def test_the_dataset_holds_these_forms(data, forms):
    rows = data[data["column"] == "Proto-Min"]
    assert dict(zip(rows["char"], rows["reading"])) == {c: p.form for c, p in forms.items()}
    assert set(rows["source"]) == {"norman", "recon"}


def test_evidence_names_the_dialects_or_the_page(forms):
    assert rc.evidence(forms["山"]) == {
        "k": "pub", "c": "Norman 1981:60 (via en.wikipedia Proto-Min)"}
    e = rc.evidence(forms["姓"])
    assert e["k"] == "fit" and e["f"].startswith("Wu 2010")
    assert dict(map(tuple, e["w"]))["Fuzhou"] == "saŋ"
