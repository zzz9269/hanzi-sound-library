"""Middle Chinese rows lined up on the Guangyun (hanzihub.mc_align)."""
from hanzihub import appkit as ak
from hanzihub import mc_align

XING = [("匣開一唐平", "胡郎"), ("匣開二庚平", "戶庚"), ("匣開一唐去", "下浪"), ("匣開二庚去", "下更")]
POS_BAX = {"匣開一唐平": "hang", "匣開二庚平": "haeng", "匣開一唐去": "hangH", "匣開二庚去": "haengH",
           "來開一唐平": "lang", "來開一唐去": "langH", "匣開二麻上": "haeX", "匣開二麻去": "haeH"}
POS_IPA = {"匣開一唐平": "ɣaŋ¹", "匣開二庚平": "ɣæŋ¹", "匣開一唐去": "ɣaŋ³", "匣開二庚去": "ɣæŋ³"}


def test_real_tables():
    gy = mc_align.load_guangyun()
    assert gy["行"] == XING
    pos = mc_align.load_position_spelling()
    assert {p: pos[p] for p, _ in XING} == {p: POS_BAX[p] for p, _ in XING}


def test_xing_rows_agree():
    # Baxter–Sagart lists three of 行's four readings, and the merged table
    # sorted every row its own way
    lu = mc_align.line_up(XING, ["haeng", "haengH", "hang"], ["ɣaŋ³", "ɣaŋ¹", "ɣæŋ³", "ɣæŋ¹"],
                          POS_BAX, POS_IPA)
    assert [s["bax"] for s in lu["slots"]] == ["hang", "haeng", "hangH", "haengH"]
    assert [s["filled"] for s in lu["slots"]] == [False, False, True, False]
    assert [s["ipa"] for s in lu["slots"]] == ["ɣaŋ¹", "ɣæŋ¹", "ɣaŋ³", "ɣæŋ³"]
    assert lu["bax_left"] == lu["ipa_left"] == []


def test_respelling_placed_by_tone():
    # Baxter–Sagart 2014 writes 碧 pjaek where the position gives pjiek: the
    # only entering-tone reading goes in the only entering-tone slot, as is
    slots, left = mc_align.place(["幫三B庚入"], ["pjaek"], {"幫三B庚入": "pjiek"}, mc_align.baxter_tone)
    assert slots == ["pjaek"] and left == []
    # two readings in one tone and no exact fit: neither is placed
    slots, left = mc_align.place(["A平", "B平"], ["x", "y"], {}, mc_align.baxter_tone)
    assert slots == [None, None] and left == ["x", "y"]


def test_ml_reading_only_placed_when_exact():
    slots, left = mc_align.place(["匣開一唐平"], ["ɣɑŋ¹[ML]"], POS_IPA, mc_align.ipa_tone)
    assert slots == [None] and left == ["ɣɑŋ¹[ML]"]
    slots, _ = mc_align.place(["匣開一唐平"], ["ɣaŋ¹[ML]"], POS_IPA, mc_align.ipa_tone)
    assert slots == ["ɣaŋ¹[ML]"]


def test_fanqie_uses_the_speller_reading_that_fits():
    lang = mc_align.line_up([("來開一唐平", "魯當"), ("來開一唐去", "來宕")], ["lang", "langH"], [],
                            POS_BAX, {})
    xia = mc_align.line_up([("匣開二麻上", "胡雅"), ("匣開二麻去", "胡駕")], ["haeX", "haeH"], [],
                           POS_BAX, {})
    lo = mc_align.speller_reading(lang["slots"], [], "匣開一唐去", upper=False)
    up = mc_align.speller_reading(xia["slots"], [], "匣開一唐去", upper=True)
    assert (up, lo) == ("haeX", "langH")
    info = ak.fanqie_explain("下浪", up, lo, "hangH")
    assert info["composed"] == "hangH" and info["tone"] == "去 departing" and info["matches"]


def test_speller_without_slots_needs_agreement():
    # no Guangyun entries: use the speller's readings only if they agree
    assert mc_align.speller_reading([], ["lang", "langH"], "匣開一唐去", upper=False) == "langH"
    assert mc_align.speller_reading([], ["haeX", "haeH"], "匣開一唐去", upper=True) == "haeX"
    assert mc_align.speller_reading([], ["kaeng", "kjaeng"], "匣開二庚平", upper=False) == ""


def test_respell_baxter_conventions():
    r = mc_align.respell
    # 重 直容: 容 yowng hides the -j- that Baxter writes after dr-
    assert "hides" in r("dr", "owng", "", "drjowng", "直", "容", "drik", "yowng")
    # 𠊪 常句: no -j- after dzy-
    assert r("dzy", "ju", "H", "dzyuH", "常", "句", "dzyang", "kjuH") == "Baxter writes no -j- after dzy-"
    # 𠑟 布玄: no -w- after p-
    assert r("p", "wen", "", "pen", "布", "玄", "puH", "hwen") == "Baxter writes no -w- after p-"
    # 𠁥 乖買: rounding from the upper speller
    assert r("k", "ea", "X", "kweaX", "乖", "買", "kwea", "meaX") == "the rounding (-w-) comes from 乖"
    # 俱往: both the hidden -j- (往 hjwangX) and nothing else
    assert "hides" in r("k", "wang", "X", "kjwangX", "俱", "往", "kju", "hjwangX")
    # a genuinely different reading is not explained away
    assert r("ts", "et", "", "bjuwk", "子", "結", "tsiX", "ket") == ""


def test_onset_guards_the_tone_fallback():
    slots, left = mc_align.place(["精開四先入"], ["bjuwk"], {"精開四先入": "tset"},
                                 mc_align.baxter_tone, mc_align.baxter_onset)
    assert slots == [None] and left == ["bjuwk"]


def test_agreed_spellers():
    assert mc_align.agreed(["haeX", "haeH"], upper=True) == "haeX"
    assert mc_align.agreed(["lang", "langH"], upper=False) == ""
    assert mc_align.agreed(["ket"], upper=False) == "ket"
