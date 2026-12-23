"""Web exporter helpers: IPA→Jyutping, POJ→Tâi-lô, Unihan and zh-pron parsing."""
import pytest

from hanzihub.build_web import poj_to_tailo, yue_ipa_to_jyutping
from hanzihub.scrapers import _extract_template
from hanzihub.sources.unihan_readings import _readings_after_colon
from hanzihub.sources.wiktionary_zhpron import parse_zhpron


@pytest.mark.parametrize("ipa, jp", [
    ("hɔːŋ˨˩", "hong4"), ("haːŋ˨˩", "haang4"), ("hɐŋ˨", "hang6"),
    ("t͡sʰœːŋ˧˥", "coeng2"), ("t͡sœːŋ˥", "zoeng1"), ("kʷʰɐn˨˩", "kwan4"),
    ("kʷɐi̯˧", "gwai3"), ("jyːt˨", "jyut6"), ("sɵy̯˧", "seoi3"), ("wuːy̯˨˩", "wui4"),
    ("kʰɔːk˧", "kok3"), ("ŋ̩˩˧", "ng5"), ("ŋaːu̯˨", "ngaau6"), ("lɵn˨", "leon6"),
    ("faːt̚˥", "faat1"), ("jiːp˨", "jip6"), ("ɔːi̯˧", "oi3"), ("sɛː˥", "se1"),
])
def test_yue_ipa_to_jyutping(ipa, jp):
    assert yue_ipa_to_jyutping(ipa) == jp


@pytest.mark.parametrize("bad", ["", "hɔːŋ", "kɔːk˧˥", "xyz˥", "hɔːŋ˧˧˧"])
def test_yue_ipa_to_jyutping_rejects_unclean(bad):
    assert yue_ipa_to_jyutping(bad) == ""


@pytest.mark.parametrize("poj, tl", [
    ("kiâⁿ", "kiânn"), ("chhiū", "tshiū"), ("chiá", "tsiá"), ("hoa", "hua"),
    ("hêng", "hîng"), ("e̍k", "i̍k"), ("o͘", "oo"),
    ("góa", "guá"), ("ngó͘", "ngóo"), ("thiⁿ", "thinn"), ("chúi", "tsuí"), ("n̄g", "n̄g"),
    ("m̄", "m̄"), ("hòⁿ", "hònn"), ("koaiⁿ", "kuainn"), ("khìr", "khìr"), ("ke-á", "ke-á"),
])
def test_poj_to_tailo(poj, tl):
    assert poj_to_tailo(poj) == tl


def test_unihan_readings_after_colon():
    assert _readings_after_colon("0436.020:háng 1285.050:xíng,xìng") == ["háng", "xíng", "xìng"]
    assert _readings_after_colon("") == []


def test_zhpron_comments_are_dropped_before_splitting_params():
    wt = "{{zh-pron\n|m=zhě<!--, zhe-->\n|c=ze2\n|mn=<!--chiá-->chiá\n|cat=pron}}"
    assert "<!--" not in _extract_template(wt, "zh-pron")
    out = parse_zhpron(wt)
    assert out["Mandarin"] == "zhě"
    assert out["Cantonese"] == "ze2"


# ---------------------------------------------- Min: Taiwan / Swatow picks --
import hanzihub.build_web as bw

# raw zh-pron Min parameters as the snapshot stores them (trimmed)
EAT = [{"mn": "ml,jj,ly,tw:si̍t/xm,zz:se̍k", "mn-t": "sig8",
        "mn_note": "si̍t - vernacular (Xiamen, Zhangzhou), literary (Quanzhou, Jinjiang, Taiwan); se̍k - literary"},
       {"mn": "xm:sū", "mn-t": "se6"},
       {"mn": "ml,jj,dh,tp,kh,tn,tc,hc,lk,km,mg,pn,sg,ph:chia̍h/sx,yl:chiā/ly:chǎ", "mn-t": "ziah8"}]
SKY = [{"mn": "ml,jj,tw,sg:thiⁿ/ml,jj,tw,sg:thian/ha:then", "mn-t": "tin1/tiêng1/tiang1",
        "mn-t_note": "tin1 - vernacular; tiêng1/tiang1 - literary (tiêng1 - Chaozhou)",
        "mn_note": "thiⁿ - vernacular; thian/then - literary"}]
YOU = [{"mn": "xm,zz,kh,tn,tc,yl,hc,ph,sg:lí/qz,dh,lk,sx,km,hc,sg:lír/tp,mg,sg,pn:lú/ní", "mn-t": "le2",
        "mn_note": "lí/lír/lú - vernacular; ní - literary"}]
CHICKEN = [{"mn": "xm,qz,jj,tp,lk,km,mg,hc,sg,ph:koe/ml,jj,zp,yl,tn,kh,tc,pn:ke/sx:kere", "mn-t": "goi1",
            "mn_note": "Xiamen, Quanzhou: koe - vernacular; ke - literary"}]
GO = [{"mn": "xm,zz,jj,kh,tn,yl,hc,tc,ph:khì/qz,lk,sx,km,hc:khìr/xm,tp,mg:khù", "mn-t": "ke3/ku3",
       "mn-t_note": "ke3 - Chaozhou, Chenghai, Shantou, Jieyang, Pontianak; ku3 - Chaoyang, Puning, Huilai"}]


def test_note_label_per_place():
    # si̍t is vernacular in Xiamen but literary in Taiwan
    assert bw.min_note_info(EAT[0]["mn_note"], bw.TW_PLACES)["si̍t"]["k"] == "l"


def test_note_scoped_to_other_places_drops_labels():
    info = bw.min_note_info(CHICKEN[0]["mn_note"], bw.TW_PLACES)
    assert info["koe"]["k"] == "" and info["ke"]["k"] == ""


def test_taiwanese_everyday_reading_leads():
    assert bw.taiwanese_readings(EAT)[:2] == [("chia̍h", ""), ("si̍t", "l")]
    assert bw.taiwanese_readings(SKY) == [("thiⁿ", "v"), ("thian", "l")]   # no Hainan then


def test_taiwanese_city_only_variants_last():
    assert [r for r, _ in bw.taiwanese_readings(YOU)] == ["lí", "ní", "lír", "lú"]
    assert [r for r, _ in bw.taiwanese_readings(CHICKEN)][0] == "ke"


def test_swatow_drops_other_places():
    assert bw.swatow_readings(SKY) == [("tin1", "v"), ("tiang1", "l")]     # not Chaozhou tiêng1
    assert bw.swatow_readings(GO) == [("ke3", "")]                         # not Chaoyang ku3


def test_swatow_follows_the_taiwanese_etymology():
    # the zh-pron holding chia̍h holds ziah8: the everyday reading leads
    assert [r for r, _ in bw.swatow_readings(EAT)] == ["ziah8", "sig8", "se6"]


@pytest.mark.parametrize("ipa, pengim", [
    ("kʰɯ˨˩˧", "ke3"), ("tʰĩ˧˧", "tin1"), ("poiʔ˨", "boih4"), ("kuaŋ˧˧", "guang1"),
    ("t͡siaʔ˦", "ziah8"), ("ŋo˥˨", "ngo2"), ("sik˦", "sig8"), ("ᵐbue˥˥", "bhuê5"),
])
def test_shantou_ipa_to_pengim(ipa, pengim):
    assert bw.shantou_ipa_to_pengim(ipa) == pengim


@pytest.mark.parametrize("ipa, pengim", [
    ("tʰieŋ˧˧˨", "tiêng1"), ("tsə˧˧˨", "ze1"), ("tɛŋ˧˧˨", "dêng1"), ("siaŋ˧˧˨", "siang1"),
    ("kʰək˨", "keg4"), ("hiɜp˥˦", "hiêb8"),
])
def test_chaozhou_pengim(ipa, pengim):
    assert bw.chaozhou_pengim(ipa) == pengim


def test_xlsx_to_pengim():
    assert bw.xlsx_to_pengim("heng5") == "hêng5"
    assert bw.xlsx_to_pengim("hau2") == "hao2"
    assert bw.xlsx_to_pengim("ho2?") == ""


def test_teochew_audio_only_for_chaozhou_syllables(monkeypatch):
    monkeypatch.setattr(bw, "CZ_SYLLABLES", {"tiêng1", "siang1", "ke3"})
    monkeypatch.setattr(bw, "MOGHER_FILES", None)
    assert bw._audio_key("Teochew", "tiang1") == ""          # Swatow-only: no recording
    assert bw._audio_key("Teochew", "siang1").startswith("m:")
    assert bw._audio_key("Teochew", "ke3").startswith("m:")
    assert bw._audio_key("Teochew", "tin1").startswith("m:")   # filter is for -iang/-uang only


def test_teochew_audio_only_for_files_mogher_has(monkeypatch):
    monkeypatch.setattr(bw, "CZ_SYLLABLES", None)
    monkeypatch.setattr(bw, "MOGHER_FILES", {"liang5.mp3"})
    assert bw._audio_key("Teochew", "liang5") == "m:liang5.mp3"
    assert bw._audio_key("Teochew", "nion5") == ""              # 梁: nio~5.mp3 is a 404


@pytest.mark.parametrize("rom, ok", [("thiⁿ", True), ("ngó͘", True), ("chia̍h", True),
                                     ("tʰĩ˥", False), ("", False), ("ka˥", False)])
def test_is_poj(rom, ok):
    assert bw.is_poj(rom) is ok


def test_hokkien_nasal_readings_get_audio():
    assert bw._audio_key("Hokkien", "thiⁿ") == "h:thinn"
    assert bw._audio_key("Hokkien", "góa") == "h:guá"


EARTH = [{"mn": "xm,qz,jj,tp,lk,km,mg,hc,tc,ph:tōe/ml,jj,kh,tn,yl,ph:tē/lk:tǒe/sx:tēre/tī", "mn-t": "di7",
          "mn_note": "Xiamen, Quanzhou, Jinjiang, Philippines: tōe - vernacular; tē - literary\n"
                     "Zhangzhou, Taiwan: tē/tōe/tǒe/tēre - literary\n"
                     "Other readings: tī - vernacular (may be considered literary, only used in {{zh-l|*土地公}})"},
         {"mn": "ml:tē", "mn-t": "di7"},
         {"mn": "xm,zz,tw:tè/qz:tèr", "mn-t": "do3"}]


def test_note_scopes_each_line():
    info = bw.min_note_info(EARTH[0]["mn_note"], bw.TW_PLACES)
    assert info["tē"]["k"] == "l" and info["tōe"]["k"] == "l"     # the Taiwan line
    assert info["tī"]["k"] == "v" and info["tī"]["rare"]           # "Other readings:"


def test_min_only_word_does_not_lead():
    # 地 tè is 塊 "place" written 地: the main etymology's tōe / tē lead
    tw = bw.taiwanese_readings(EARTH)
    assert [r for r, _ in tw[:2]] == ["tōe", "tē"] and tw[-1][0] == "tī"


def kept(ents, key, words, cols, s2t={}):
    """The words left once those that read like their characters are out."""
    col = {"Mandarin": 90, "Cantonese": 91, "Hokkien": 92, "Teochew": 93, bw.singapore.COLUMN: 94, **cols}
    ents = {c: dict(e) for c, e in ents.items()}
    for c, ws in words.items():
        ents.setdefault(c, {})[key] = dict(ws)
    bw.drop_plain_words(ents, col, s2t)
    return {c: e[key] for c, e in ents.items() if key in e}


def test_teochew_word_readings(tmp_path, monkeypatch):
    """快樂 reads 樂 as lag8, not its first reading ghaoh8 ("music"); a
    Chaozhou-city spelling counts as the Swatow reading it stands for
    (發展 huêg diêng = huag diang); a word whose syllables a character
    lacks, or that matches the first readings, is not stored."""
    import gzip, json
    rows = [{"h": "快樂", "a": [["快乐", "simplified"]], "r": {"t": ["kuai³ lag⁸"]}},
            {"h": "發展", "r": {"t": ["huêg⁴ diêng²"]}},
            {"h": "音樂", "r": {"t": ["im¹ ghaoh⁸"]}},
            {"h": "樂快", "r": {"t": ["lo⁸ kuai³"]}}]
    src = tmp_path / "zh.jsonl.gz"
    with gzip.open(src, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    monkeypatch.setattr(bw, "DICT_ZH", src)
    t = lambda *xs: [{"t": x} for x in xs]
    ents = {"快": {"v": {"0": t("kuai˨˩˧")}}, "樂": {"v": {"0": t("ghaoh˦", "ngaoh˦", "lag˦")}},
            "音": {"v": {"0": t("im˧˧")}}, "發": {"v": {"0": t("huag˨")}},
            "展": {"v": {"0": t("diang˥˨")}}}
    xt = kept(ents, "xt", bw.word_readings_teochew(ents, {"Teochew": 0})["xt"], {"Teochew": 0}, {"乐": "樂"})
    assert xt["快"] == {"快樂": "kuai˨˩˧ lag˦", "快乐": "kuai˨˩˧ lag˦"}
    assert "發" not in xt             # huag diang are already the first readings
    assert "音" not in xt and "樂" not in xt


def test_hokkien_word_reading_prefers_general_taiwanese(tmp_path, monkeypatch):
    """A form said in Taiwan beats a Taiwan variant (大學 tāi-ha̍k, not tōa-o̍h); a
    form given only for places outside Taiwan keeps the syllables Taiwan
    shares and takes the character's Taiwanese reading elsewhere (Quanzhou
    果 kér → kó, 五 gǒ͘ → gō͘), unless the character has none (狗犅 káng)."""
    import json
    words = {"大學": {"h": [["tōa-o̍h", "tv"], ["tāi-ha̍k", "gt"]]},
             "水果": {"h": [["chúi-kér", "x"], ["chúi-kó", "x"]]},
             "果子": {"h": [["kér-chí", "x"]]},
             "親情五": {"h": [["chhin-chiâⁿ-gǒ͘", "x"]]},
             "狗犅": {"h": [["káu-káng", "x"]]}}
    src = tmp_path / "zh_words.json"
    src.write_text(json.dumps(words, ensure_ascii=False), "utf-8")
    monkeypatch.setattr(bw, "ZH_WORDS", src)
    t = lambda *xs: [{"t": x} for x in xs]
    ents = {"大": {"v": {"0": t("tōa", "tāi")}}, "學": {"v": {"0": t("o̍h", "ha̍k")}},
            "水": {"v": {"0": t("chúi")}}, "果": {"v": {"0": t("kó")}}, "子": {"v": {"0": t("chí")}},
            "親": {"v": {"0": t("chhin")}}, "情": {"v": {"0": t("chêng", "chiâⁿ")}},
            "五": {"v": {"0": t("gō͘")}}, "狗": {"v": {"0": t("káu")}}, "犅": {"v": {}}}
    xh = kept(ents, "xh", bw.word_readings_yue_nan(ents, {"Cantonese": 1, "Hokkien": 0})["xh"], {"Cantonese": 1, "Hokkien": 0})
    assert xh["大"]["大學"] == "tāi ha̍k"
    assert "水" not in xh and "果" not in xh   # chúi kó, kó chí: the first readings
    assert xh["親"]["親情五"] == "chhin chiâⁿ gō͘"
    assert xh["狗"]["狗犅"] == "káu káng"


def test_zh_words_tags():
    from hanzihub.zh_words import poj_tag
    assert poj_tag({"Hokkien", "POJ", "Xiamen"}, {"General Taiwanese"}) == "gt"
    assert poj_tag({"Hokkien", "POJ", "Xiamen", "Taiwan", "variant"}, set()) == "tv"
    assert poj_tag({"Hokkien", "POJ", "Kaohsiung"}, {"Tamsui"}) == "tw"
    assert poj_tag({"Min-Nan", "Hokkien", "POJ", "Quanzhou"}, set()) == "x"
    assert poj_tag({"Min-Nan", "Hokkien", "POJ"}, set()) == ""


@pytest.mark.parametrize("ipa,poj", [
    ("tʰan˩˩", "thàn"), ("tsʰiũ˨˦", "chhiûⁿ"), ("tioʔ˦", "tio̍h"), ("hue˥˧", "hóe"), ("ue˧˧", "ōe"),
    ("kuan˦˦", "koan"), ("kuai˥˧", "koái"), ("tsui˥˧", "chúi"), ("kiu˥˧", "kiú"), ("ɡɔ̃˥˧", "ngó͘"),
    ("laũ˧˧", "nāu"), ("hɔ̃˩˩", "hòⁿ"), ("hɔ˥˧", "hó͘"), ("liɪŋ˨˦", "lêng"), ("lɔk̚˦", "lo̍k"), ("t͡siɪk̚˧˨", "chek"),
    ("ŋ̍˥˧", "ńg"), ("sŋ̍˦˦", "sng"), ("m̩˧˧", "m̄"), ("tien˦˦", "tian"), ("d͡zim˧˧", "jīm"), ("ua˥˧", "óa"),
    ("he˥˥˦", ""), ("tian", ""),                       # not the survey's tones
])
def test_taipei_survey_in_poj(ipa, poj):
    assert bw.taipei_ipa_to_poj(ipa) == poj


def test_survey_spellings_only_where_wiktionary_has_none():
    bucket = {"dial:Min-Taipei": "tʰan˩˩"}
    assert bw.min_column("Hokkien", {}, bucket, [], [])[0] == [("thàn", False, "")]
    zh = {"_min": [{"mn": "tw:thàn/thoàn"}]}
    assert [r for r, *_ in bw.min_column("Hokkien", zh, bucket, [], [])[0]] == ["thàn", "thoàn"]


def test_other_ipa_is_spelled_only_when_all_of_it_can_be():
    pick = lambda v: bw.min_column("Hokkien", {}, {"Hokkien": v}, [], [])[0]
    assert [r for r, *_ in pick("tioʔ˦ | tiɔk˦")] == ["tio̍h", "tio̍k"]
    assert pick("tioʔ˦ | kau˧˥") is None and pick("pue˦˦[ML]") is None


def test_see_another_character():
    assert parse_zhpron("==Chinese==\n{{zh-see|杯|v}}") == {"_see": "杯"}
    assert "_see" not in parse_zhpron("{{zh-see|幹|v}} {{zh-see|韓|v}}")       # two: which?
    assert "_see" not in parse_zhpron("{{zh-see|謫|hduo}}")


def test_the_survey_never_replaces_a_recorded_spelling():
    bucket = {"dial:Min-Taipei": "kʰɔ˩˩"}
    assert bw.min_column("Hokkien", {}, bucket, [], [("ko͘", False)])[0] is None
    assert bw.min_column("Hokkien", {}, bucket, [], [("kò", True)])[0] == [("khò͘", False, "")]     # predicted


def test_plain_words_go_by_the_spelling_the_reader_sees():
    """檯子 toi4 zi2 needs no entry, but its simplified spelling 台子 does: 台
    alone is ji4 first. 乐 has no row of its own, so it reads as 樂."""
    t = lambda *xs: [{"t": x} for x in xs]
    ents = {"檯": {"v": {0: t("toi4")}}, "台": {"v": {0: t("ji4", "toi4")}}, "子": {"v": {0: t("zi2")}},
            "樂": {"v": {0: t("lok6")}}, "乐": {}}
    words = {"檯": {"檯子": "toi4 zi2"}, "台": {"台子": "toi4 zi2"}, "乐": {"乐子": "lok6 zi2"}}
    assert kept(ents, "xy", words, {"Cantonese": 0}, {"乐": "樂", "台": "臺"}) == {"台": {"台子": "toi4 zi2"}}


def test_survey_readings_do_not_choose_a_words_form(tmp_path, monkeypatch):
    import json
    src = tmp_path / "zh_words.json"
    src.write_text(json.dumps({"𥍉目": {"h": [["nih-ba̍k", "gt"], ["liap-ba̍k", "gt"]]}}, ensure_ascii=False), "utf-8")
    monkeypatch.setattr(bw, "ZH_WORDS", src)
    ents = {"𥍉": {"v": {0: [{"t": "liap"}]}, "hs": 1}, "目": {"v": {0: [{"t": "ba̍k"}]}}}
    assert bw.word_readings_yue_nan(ents, {"Cantonese": 1, "Hokkien": 0})["xh"]["𥍉"]["𥍉目"] == "nih ba̍k"


def test_words_sharing_a_simplified_spelling():
    """反復 hoán-ho̍k and 反覆 péng-phak are both 反复: the one its characters
    don't already give is kept, whichever comes first."""
    for order in (0, 1):
        w = bw._Words()
        put = [lambda: w.put("反复", ["hoán", "ho̍k"], ["péng", "ho̍k"]), lambda: w.put("反复", ["péng", "phak"], ["péng", "phak"])]
        put[order](), put[1 - order]()
        assert w["反"]["反复"] == "hoán ho̍k"
