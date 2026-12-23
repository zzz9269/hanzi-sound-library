# -*- coding: utf-8 -*-
"""English sounds-like approximations + romanisation tone recovery
(hanzihub.appkit) — the green ≈ line."""
import pytest

from hanzihub import appkit as ak


# ------------------------------------------------- romanisation → English --
def test_teochew_trailing_digit():
    assert ak.romanization_to_english("tiang1", "teochew") == "tyahng˧˧"


def test_wugniu_leading_digit():
    assert ak.romanization_to_english("8laq", "wugniu") == "lah˩˨"


def test_poj_diacritic_tone_recovered():
    # unmarked open POJ syllable = tone 1 (陰平 55 in the Taipei table)
    assert ak.romanization_to_english("thi", "poj") == "tee˥˥"


def test_unknown_scheme_keeps_class_digit_superscript():
    # no scheme → the class digit must NOT be dressed up as a pitch trace
    assert ak.romanization_to_english("sam3", None) == "sahm³"


def test_poj_checked_final_unmarked_is_tone4():
    out = ak.romanization_to_english("sit", "poj")
    assert out.endswith("˧˨")  # POJ tone 4 → 32 checked


# -------------------------------------------------- diacritic tone tables --
def test_diacritic_tone_poj():
    assert ak._diacritic_tone("lím", "poj") == "2"
    assert ak._diacritic_tone("lâm", "poj") == "5"
    assert ak._diacritic_tone("sim", "poj") == "1"   # unmarked, open
    assert ak._diacritic_tone("sit", "poj") == "4"   # unmarked, checked


def test_diacritic_tone_buc_checked_shift():
    # acute = 上去(3), but with a stop final it means 上入(4)
    assert ak._diacritic_tone("áik", "buc") == "4"


# --------------------------------------------------------- IPA → English --
def test_ipa_to_english_keeps_chao_letters():
    assert ak.ipa_to_english("tʰieŋ˥˥") == "tyehng˥˥"
    assert ak.ipa_to_english("tʰĩ˥") == "teeⁿ˥"


def test_ipa_to_english_never_leaks_cjk():
    out = ak.ipa_to_english("tʰien (陰平˦˦)")
    assert "陰" not in out and "平" not in out


def test_ipa_to_english_one_syllable_per_syllable():
    # vowel-run folding: a diphthong must not become two syllables
    assert ak.ipa_to_english("kʰau") == "kow"


def test_ipa_to_english_coda_labial_reordered():
    # syllable-final /Cʷ/ is the rime's off-glide: read "ghawk" not "ghakw"
    # (學 = haewk = ɣæwk). ONSET /kʷa/ keeps its real "kw-".
    assert ak.ipa_to_english("ɣækʷ⁴") == "ghawk⁴"
    assert ak.ipa_to_english("ɣækʷ") == "ghawk"
    assert ak.ipa_to_english("kʷɑ") == "kwah"      # onset untouched


# ----------------------------------------------------- Baxter–Sagart gloss --
def test_baxter_sagart_markup_stripped():
    assert ak.baxter_sagart_approx("*[k]ʷʰˤret-s") == "khwret-s"
    assert ak.baxter_sagart_approx("") == ""


# ---------------------------------------------------------- approx_html ----
def test_approx_html_ipa_column():
    out = ak.approx_html("Hokkien", "tʰĩ˥/tʰi̯ɛn˥")
    assert out.startswith("<span") and "≈" in out and "˥" in out


def test_approx_html_leaves_normans_notation_alone():
    # *th- is an aspirated t, *tš- a ch: not IPA, so no IPA respelling
    assert ak.approx_html("Proto-Min", "*thianᴬ") == ""


def test_approx_html_non_phonetic_column_empty():
    assert ak.approx_html("Definition", "sky, heaven") == ""


# ------------------------------------------------------- sandhi hints ------
# The positional model is switched off in the apps (ak.MIN_SANDHI); these
# keep testing the model itself.
@pytest.fixture
def sandhi_on(monkeypatch):
    monkeypatch.setattr(ak, "MIN_SANDHI", True)


def test_sandhi_hint_off_by_default():
    assert ak.MIN_SANDHI is False
    assert ak.sandhi_hint_html("thiⁿ", "poj") == ""
    assert ak.phrase_sandhi_html([("豬", "ti˥"), ("肉", "baʔ˧˨")], "Hokkien") == ""


def test_sandhi_hint_poj_tone_circle(sandhi_on):
    out = ak.sandhi_hint_html("thiⁿ / thian", "poj")
    assert "˥˥" in out and "˧˧" in out       # citation 55 → sandhi 33 (1→7)


def test_sandhi_hint_teochew(sandhi_on):
    assert "˧˦" in ak.sandhi_hint_html("tiang1", "teochew")


def test_sandhi_hint_inapplicable():
    assert ak.sandhi_hint_html("tin1", None) == ""
    assert ak.sandhi_hint_html("", "poj") == ""


# ------------------------------------------------- MC division medials -----
def test_mc_division_medials():
    # spelled like the web app's IPA line: u "oo", a "ah" (father), i-glide "y"
    assert ak.mc_readable_syllable("見三東平") == "kyoong"   # 三等 -j-
    assert ak.mc_readable_syllable("心開四先平") == "syen"   # 四等 -i-
    assert ak.mc_readable_syllable("心合一寒平") == "swahn"  # 一等 unchanged


def test_jyutping_respelled_by_initial_and_final():
    # long aa vs short a, yu = ü, oe/eo = eu, z/c/j = j/ch/y
    cases = {"gyun1": "gün˥˥", "jan4": "yun˨˩", "saam1": "sahm˥˥",
             "hoeng1": "heung˥˥", "zi6": "jee˨˨", "ceot1": "cheut˥˥",
             "jyut6": "yüt˨˨", "ng5": "ng˩˧", "saa1 aa6": "sah˥˥ ah˨˨"}
    for jp, en in cases.items():
        assert ak.romanization_to_english(jp, "jyutping") == en


def test_ipa_hint_glides_stops_and_affricates():
    assert ak.ipa_to_english("pʰei̯˥") == "pay˥"       # not "payy"
    assert ak.ipa_to_english("pʰai̯˥˩") == "pigh˥˩"    # not "pahy"
    assert ak.ipa_to_english("tʃʰap˧˧") == "chahp˧˧"  # not "dshhahb"
    assert ak.ipa_to_english("t͡sz̩˥˩") == "dz˥˩"       # not "dzz"
    assert ak.ipa_to_english("mãu˦˦") == "mowⁿ˦˦"      # one nasal diphthong
    assert ak.ipa_to_english("it˥") == "eet˥"          # final stop stays voiceless


def test_romanisation_hint_fixes():
    assert ak.romanization_to_english("zhan", "xiang").startswith("jahn")  # Changsha zh = tʃ
    assert ak.romanization_to_english("jiou", "jin").startswith("jyoh")
    assert ak.romanization_to_english("hoh", "teochew").startswith("hoh")   # -h glottal, not "hohh"


def test_dotted_vowels_and_rounded_diphthongs():
    # PFS ṳ is /ɨ/ (思 sṳ̂ ~ sɨ), BUC ṳ /y/, e̤ /ø/, o̤ /ɔ/ — not plain u / e / o
    assert ak.romanization_to_english("sṳ̂", "pfs") == "sih˨˦"
    assert ak.romanization_to_english("cṳ̆", "buc") == "tsew˥˥"
    assert ak.romanization_to_english("sê̤ṳ", "buc") == "seui˨˦˨"
    assert ak.romanization_to_english("dô̤i", "buc") == "doy˨˦˨"
    # their IPA rows say the same (水 sɵy̯ like Jyutping eoi → "eui")
    assert ak.ipa_to_english("sɵy̯˧˥") == "seui˧˥"
    assert ak.ipa_to_english("søy˨˦˨") == "seui˨˦˨"
    assert ak.ipa_to_english("tɔy˨˦˨") == "doy˨˦˨"
    assert ak.ipa_to_english("sɨ˥") == "sih˥"


def test_nasal_vowels_have_no_n():
    # 影: POJ iáⁿ and Peng'im ian2 are both /ĩã/, a nasal vowel with no n
    r = ak.romanization_to_english
    assert r("iáⁿ", "poj").startswith("yahⁿ")
    assert r("iánn", "poj").startswith("yahⁿ")          # Tâi-lô spelling
    assert r("ian2", "teochew").startswith("yahⁿ")
    assert r("minh8", "teochew").startswith("meeⁿh")     # nasal + glottal stop
    assert r("san1", "jin").startswith("sahⁿ")           # Taiyuan 三 /sæ̃/
    assert r("lonn5", "xiang").startswith("lohⁿ")        # Changsha 亂 /lõ/
    # a real final n stays: POJ 山 san, Changsha 三 san; -ng is untouched
    assert r("san", "poj").startswith("sahn")
    assert r("san1", "xiang").startswith("sahn")
    assert r("ziang2", "teochew").startswith("dzyahng")
    assert r("soin1", "teochew").startswith("soyⁿ")      # 先 /sõĩ/


@pytest.mark.parametrize("scheme,rom,en", [
    ("poj", "hóe", "hweh"), ("poj", "hoe", "hweh"), ("poj", "hoa", "hwah"),     # 火 花
    ("poj", "o͘", "aw"), ("poj", "tong", "tawng"), ("poj", "kok", "kawk"), ("poj", "ko", "koh"),
    ("poj", "chêng", "tsing"), ("poj", "be̍k", "bik"), ("poj", "koai", "kwigh"),
    ("poj", "thian", "tyen"), ("poj", "chia̍h", "chah"), ("poj", "chai", "tsigh"),
    ("poj", "nn̄g", "nng"), ("poj", "m̄", "m"), ("poj", "chn̂g", "tsng"), ("poj", "n̂g", "ng"),
    ("poj", "kiaⁿ", "kyahⁿ"), ("poj", "lâng", "lahng"), ("poj", "gōa", "gwah"),
    ("teochew", "huê2", "hweh"), ("teochew", "ke3", "kih"), ("teochew", "deng1", "duhng"),
    ("teochew", "tiao3", "tyow"), ("teochew", "gng1", "gng"), ("teochew", "dang1", "dahng"),
    ("teochew", "zên2", "dzehⁿ"), ("pfs", "khoai", "kwy"),
])
def test_min_finals(scheme, rom, en):
    assert ak.romanization_to_english(rom, scheme).rstrip("˥˦˧˨˩") == en
