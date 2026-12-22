"""Dictionary builder helpers, and search-key parity between Python and JS."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from hanzihub.dict_web import bucket, fold, split_homographs
from hanzihub.dictionary import _jm_pos, _merge_blocks, kana_romaji, translation_fits, zh_readings

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ["Nǐ hǎo", "ni3hao3", "nihao", "我們", "食べる", "たべる", "학교", "Học",
           "Việt Nam", "đi", "lǜ", "sik6 faan6", "School", "𠊛", "あ", "行", "coffee-shop"]


@pytest.mark.parametrize("raw, key", [
    ("Nǐ hǎo", "nihao"), ("ni3hao3", "nihao"), ("Việt Nam", "vietnam"), ("đi", "di"),
    ("lǜ", "lu"), ("sik6 faan6", "sikfaan"), ("我們", "我們"), ("食べる", "食べる"),
    ("你好！", "你好"), ("학교", "학교"),
])
def test_fold(raw, key):
    assert fold(raw) == key


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_fold_and_bucket_match_js():
    # web/js/dict.js must fold and hash exactly like hanzihub/dict_web.py,
    # or the app looks in the wrong bucket and finds nothing
    url = (ROOT / "web" / "js" / "dict.js").as_uri()
    js = (f"import {{ fold, bucket }} from {json.dumps(url)};"
          f"const s = {json.dumps(SAMPLES, ensure_ascii=False)};"
          "console.log(JSON.stringify(s.map((x) => [fold(x), bucket(fold(x)), bucket(fold(x), 256)])));")
    out = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == [[fold(x), bucket(fold(x)), bucket(fold(x), 256)] for x in SAMPLES]


def test_kanji_variants_table():
    # Chinese characters → the Japanese kanji the Japanese index uses
    d = json.loads((ROOT / "hanzihub" / "data" / "kanji_variants.json").read_text("utf-8"))
    kj, hz = d["kj"], d["hz"]
    # the usual Japanese form first, then older ones its words also use
    assert kj["學"] == "学" and [kj[c][0] for c in "气广铁"] == ["気", "広", "鉄"]
    assert {"発", "髪"} <= set(kj["发"])
    assert kj["国"] == "國" and "校" not in kj
    assert hz["駅"].startswith("驛") and hz["気"].startswith("氣")
    # look-alike characters with codes of their own: 查 is 査 in Korean
    assert "査" in d["kh"]["查"] and "敎" in d["kh"]["教"] and "産" in d["kh"]["产"]
    assert d["trad"]["駅"] == "驛"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_search_variants_js():
    url = (ROOT / "web" / "js" / "dict.js").as_uri()
    table = str(ROOT / "hanzihub" / "data" / "kanji_variants.json")
    js = (f"import {{ variants }} from {json.dumps(url)}; import fs from 'fs';"
          f"const d = JSON.parse(fs.readFileSync({json.dumps(table)}, 'utf-8')), t = d.kj;"
          "console.log(JSON.stringify([variants('學校', t), variants('发明', t), variants('校', t),"
          " variants('hello', t), variants('審查', d.kh), variants('审查', d.kh)]));")
    out = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    v = json.loads(out)
    assert v[0][0] == "学校"
    assert v[1][0] == "発明" and "髪明" in v[1]
    assert v[2] == [] and v[3] == []
    assert "審査" in v[4] and "審査" in v[5]    # Korean writes 심사 with 査, not 查


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_english_stem_js():
    url = (ROOT / "web" / "js" / "dict.js").as_uri()
    words = ["convergent", "converge", "convergence", "converging", "converged",
             "general", "generation", "present", "press", "happiness", "cat"]
    js = (f"import {{ stem, related }} from {json.dumps(url)};"
          f"console.log(JSON.stringify([{json.dumps(words)}.map(stem),"
          " related('scrap', 'scrape', 'scrap'), related('office', 'officer', stem('office')),"
          " related('convergent', 'converge', 'converg')]));")
    out = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    stems, scrape, officer, converge = json.loads(out)
    s = dict(zip(words, stems))
    assert not scrape and not officer and converge
    assert len({s[w] for w in words[:5]}) == 1 and s["convergent"] == "converg"
    assert s["general"] != s["generation"]
    assert s["present"] != s["press"]
    assert s["cat"] == ""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_gloss_for_english_query_js():
    url = (ROOT / "web" / "js" / "dict.js").as_uri()
    s = ["수렴", "收斂", "collection", ["convergence", "astringency"]]
    js = (f"import {{ glossFor }} from {json.dumps(url)};"
          f"const s = {json.dumps(s, ensure_ascii=False)};"
          "console.log(JSON.stringify([glossFor('convergent', s), glossFor('astringency', s),"
          " glossFor('collection', s), glossFor('수렴', s), glossFor('cat', ['고양이', '', 'cat'])]));")
    out = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == ["convergence", "astringency", "collection", "collection", "cat"]


@pytest.mark.parametrize("kana, rom", [
    ("たべる", "taberu"), ("きょう", "kyou"), ("がっこう", "gakkou"), ("しんぶん", "shinbun"),
    ("コーヒー", "koohii"), ("ちょっと", "chotto"), ("まっちゃ", "matcha"), ("き", "ki"),
])
def test_kana_romaji(kana, rom):
    assert kana_romaji(kana) == rom


def test_jm_pos_short_names():
    assert _jm_pos("noun (common) (futsuumeishi)") == "noun"
    assert _jm_pos("Godan verb with 'ku' ending") == "godan verb (-ku)"
    assert _jm_pos("adverb (fukushi)") == "adverb"
    assert _jm_pos("adjective (keiyoushi)") == "i-adjective"


def test_merge_blocks_joins_same_source_and_reading():
    b = _merge_blocks([
        {"src": "CC-Canto", "r": "sik6 faan6", "s": [{"g": "to have a meal"}]},
        {"src": "CC-Canto", "r": "sik6 faan6", "s": [{"g": "to have a meal"}, {"g": "to eat"}]},
        {"src": "Wiktionary", "s": [{"g": "to eat"}]},
    ])
    assert [x["src"] for x in b] == ["CC-Canto", "Wiktionary"]
    assert [s["g"] for s in b[0]["s"]] == ["to have a meal", "to eat"]


def test_zh_readings_one_place_per_variety():
    r = zh_readings([
        {"zh_pron": "nǐ hǎo", "tags": ["Mandarin", "Standard", "Pinyin"]},
        {"zh_pron": "nei⁵ hou²", "tags": ["Cantonese", "Guangzhou", "Jyutping"]},
        {"zh_pron": "lí hó", "tags": ["Min-Nan", "Hokkien", "POJ"], "raw_tags": ["General Taiwanese"]},
        {"zh_pron": "li hoo", "tags": ["Min-Nan", "Hokkien", "POJ"]},
        {"zh_pron": "le² ho²", "tags": ["Min-Nan", "Teochew", "Peng'im"]},
        {"zh_pron": "ngì-hó", "tags": ["Hakka", "Sixian", "Phak-fa-su"]},
        {"zh_pron": "ngì-hó", "tags": ["Hakka", "Hailu", "Phak-fa-su"]},
    ])
    assert r == {"m": ["nǐ hǎo"], "y": ["nei5 hou2"], "h": ["lí hó"],
                 "t": ["le² ho²"], "k": ["ngì-hó"]}



def test_zh_readings_general_taiwanese_first():
    """大學: Wiktionary lists the Taiwan variant tōa-o̍h before the General
    Taiwanese tāi-ha̍k; the variant goes last. City-tagged forms keep their
    place (你 lí, tagged for Taiwanese cities, before General Taiwanese ní)."""
    pl = ["Min-Nan", "Hokkien", "Xiamen", "Quanzhou", "Zhangzhou", "POJ"]
    r = zh_readings([
        {"zh_pron": "tōa-o̍h", "tags": pl + ["Taiwan", "variant"]},
        {"zh_pron": "tāi-ha̍k", "tags": pl, "raw_tags": ["General Taiwanese"]},
    ])
    assert r["h"] == ["tāi-ha̍k", "tōa-o̍h"]
    r = zh_readings([
        {"zh_pron": "lí", "tags": ["Min-Nan", "Hokkien", "Xiamen", "Kaohsiung", "Tainan", "POJ"]},
        {"zh_pron": "ní", "tags": pl, "raw_tags": ["General Taiwanese"]},
    ])
    assert r["h"] == ["lí", "ní"]

def test_translation_fits_rejects_wrong_word_splits():
    hello = {"d": [{"s": [{"g": "hello; hi"}]}]}
    assert translation_fits(hello, "Hello!")
    # 你好香: 你 好香 "you smell good", not 你好 "hello"
    assert not translation_fits(hello, "You smell good.")
    school = {"d": [{"s": [{"g": "school (institution)"}]}]}
    assert translation_fits(school, "Do you go to schools?")


def test_export_per_language_index(tmp_path, monkeypatch):
    import gzip as gz
    from hanzihub import dict_web
    src = tmp_path / "dict"
    src.mkdir()
    rows = [{"h": "學校", "r": {"m": ["xuéxiào"]}, "d": [{"src": "t", "s": [{"g": "school"}]}]},
            {"h": "家", "d": [{"src": "t", "s": [{"g": "home"}, {"g": "school (of thought)"}]}]}]
    with gz.open(src / "zh.jsonl.gz", "wt", encoding="utf-8") as f:
        f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    monkeypatch.setattr(dict_web, "DICT_DIR", src)
    out = tmp_path / "web"
    meta = dict_web.export(out, verbose=False)
    assert meta["langs"]["zh"]["count"] == 2
    idx = json.loads((out / "x" / "zh" / f"{bucket('school')}.json").read_text("utf-8"))
    # code = id * 5 + score: 學校 (id 0) is a whole gloss (2); 家 (id 1) only
    # has "school (of thought)" in a later sense (4)
    assert idx["school"] == [0 * 5 + 2, 1 * 5 + 4]
    one = json.loads((out / "x1" / "zh" / f"{bucket('家', dict_web.BUCKETS1)}.json").read_text("utf-8"))
    assert one["家"]["e"] == [1 * 5 + 0]
    files = json.loads((out / "dict-files.json").read_text("utf-8"))["zh"]
    assert files["d"] == 1 and bucket("school") in [files["x"][i:i + 3] for i in range(0, len(files["x"]), 3)]
    assert dict_web.is_dict_file("x1/zh/abc.json") and not dict_web.is_dict_file("daily.json")
    # every file carries the build stamp dict.json names (dict.js checks it)
    t = meta["langs"]["zh"]["t"]
    assert idx[""] == t and one[""] == t
    for f in ("0.json", "s0.json"):
        shard = json.loads((out / "d" / "zh" / f).read_text("utf-8"))
        assert shard[-1] == t and len(shard) == 3


def test_krdict_merge_hanja_per_entry(tmp_path):
    from hanzihub.dictionary import krdict_merge
    d = tmp_path / "krdict"
    d.mkdir()
    rows = [
        {"code": 1, "word": "사랑", "sup": "1", "origin": "", "pron": "사랑", "grade": "초급", "pos": "명사",
         "senses": [{"ko": "…", "en": "love", "dfn": "The feeling of …"}]},
        {"code": 2, "word": "사랑", "sup": "2", "origin": "舍廊", "pron": "사랑", "grade": "", "pos": "명사",
         "senses": [{"ko": "…", "en": "sarang", "dfn": "A room in a traditional house …"}]},
        {"code": 3, "word": "버스", "sup": "0", "origin": "bus", "pron": "버쓰", "grade": "초급", "pos": "명사",
         "senses": [{"ko": "…", "en": "bus", "dfn": ""}]},
    ]
    (d / "list.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), "utf-8")
    view = {"code": 1, "word": "사랑", "pos": "명사", "hanja": [], "pron": ["사랑"], "grade": "초급",
            "senses": [{"en": "love", "dfn": "The feeling of …",
                        "x": [{"type": "구", "t": "사랑을 받다."}, {"type": "문장", "t": "나는 너를 사랑해."}]}],
            "idioms": [{"w": "사랑을 받다", "en": "be loved", "unit": "관용구"}]}
    (d / "view.jsonl").write_text(json.dumps(view, ensure_ascii=False), "utf-8")
    E = {}
    assert krdict_merge(E, tmp_path) == 3
    love, room = E["사랑"]["d"]
    assert "a" not in love and room["a"] == [["舍廊", "hanja"]]     # hanja only where it belongs
    assert love["s"][0] == {"g": "love", "n": "The feeling of …",
                            "x": [{"t": "사랑을 받다."}, {"t": "나는 너를 사랑해."}]}
    assert E["사랑"]["lv"] == 1 and E["사랑"]["id"][0]["g"] == "be loved"
    assert "a" not in E["버스"]                                      # a loanword's source isn't hanja
    assert E["버스"]["r"]["pr"] == ["버쓰"]


def test_krdict_homographs_sorted_with_own_pronunciation(tmp_path):
    from hanzihub.dictionary import krdict_merge
    d = tmp_path / "krdict"
    d.mkdir()
    rows = [
        {"code": 1, "word": "먹다", "sup": "1", "origin": "", "pron": "먹따", "grade": "고급", "pos": "동사",
         "senses": [{"ko": "…", "en": "be deaf", "dfn": "To become unable to hear …"}]},
        {"code": 2, "word": "먹다", "sup": "2", "origin": "", "pron": "먹따", "grade": "초급", "pos": "동사",
         "senses": [{"ko": "…", "en": "eat", "dfn": "To put food into one's mouth …"}]},
        {"code": 3, "word": "먹다", "sup": "3", "origin": "", "pron": "먹따", "grade": "중급", "pos": "보조 동사",
         "senses": [{"ko": "…", "en": "meokda", "dfn": "An auxiliary verb used to …"}]},
        {"code": 4, "word": "배", "sup": "1", "origin": "", "pron": "배", "grade": "초급", "pos": "명사",
         "senses": [{"ko": "…", "en": "belly", "dfn": "The part of the body …"}]},
        {"code": 5, "word": "배", "sup": "4", "origin": "倍", "pron": "배ː", "grade": "중급", "pos": "명사",
         "senses": [{"ko": "…", "en": "double", "dfn": "Twice as much …"}]},
        {"code": 6, "word": "달러", "sup": "2", "origin": "dollar", "pron": "", "grade": "초급", "pos": "의존 명사",
         "senses": [{"ko": "…", "en": "dollar", "dfn": "A unit of currency …"}]},
    ]
    (d / "list.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), "utf-8")
    E = {}
    krdict_merge(E, tmp_path)
    eat, aux, deaf = E["먹다"]["d"]                       # beginner first, then intermediate …
    assert eat["s"][0]["g"] == "eat" and deaf["s"][0]["g"] == "be deaf"
    assert aux["s"][0] == {"g": "An auxiliary verb used to …"}  # not the romanisation "meokda"
    assert E["먹다"]["r"]["pr"] == ["먹따"] and "r" not in eat   # same for all: said once
    belly, times = E["배"]["d"]
    assert "pr" not in E["배"].get("r", {}) and "r" not in belly and times["r"] == "[배ː]"
    assert E["달러"]["d"][0]["s"][0]["g"] == "dollar"        # a loanword's English is the word


def test_is_romanisation():
    from hanzihub.dictionary import _is_romanisation as f
    for g, w in [("ga", "가"), ("motada", "못하다"), ("ga-", "가-"), ("-neun gosahago", "는 고사하고"), ("e gwanhan", "에 관한")]:
        assert f(g, w), (g, w)
    for g, w in [("price", "가격"), ("go", "가다"), ("it", "거"), ("here", "여기"), ("thing", "거"), ("between", "간")]:
        assert not f(g, w), (g, w)


def test_vi_han_reading_check():
    from hanzihub import vi_han
    assert vi_han.syl_key("hoà") == vi_han.syl_key("hòa")
    assert vi_han.syl_key("lý") == vi_han.syl_key("lí")
    R = {"海": {vi_han.syl_key("hải")}, "產": {vi_han.syl_key("sản")}, "鮮": {vi_han.syl_key("tiên")}}
    assert vi_han.fits("hải sản", "海產", R)
    assert not vi_han.fits("hải sản", "海鮮", R)          # 海鮮 reads hải tiên
    assert not vi_han.fits("hải sản", "海", R)            # one character per syllable
    assert not vi_han.fits("hải sản", "海顏", R)          # 顏: no reading on record …
    assert vi_han.fits("hải sản", "海顏", R | {"顏": set()}) is False
    assert vi_han.fits("hải nhan", "海顏", R, own=True)   # … allowed only from the word's own entry
    d = {"etymology_templates": [{"name": "vi-etym-sino", "args": {"1": "海", "2": "sea", "3": "產", "4": "product"}}]}
    assert vi_han.etym_han(d) == "海產"


def _sino(*args, **kw):
    a = {str(i + 1): v for i, v in enumerate(args)} | kw
    return {"etymology_templates": [{"name": "vi-etym-sino", "args": a}]}


def test_vi_etym_spellings():
    from hanzihub import vi_han
    S = vi_han.etym_spellings
    assert ("海產", True) in S(_sino("海", "sea", "產", "product"))
    assert ("四靈", True) in S(_sino("四靈", "", "四", "four", "靈", "spirit"))    # whole, then parts
    assert S(_sino("倡/唱")) == [("倡", True), ("唱", True)]
    # công chúa: "Non-Sino-Vietnamese reading of Chinese 公主 (SV: công chủ)"
    assert S(_sino("公主", "", "công chủ", hv="n")) == [("公主", False)]
    assert S(_sino("萬", "", "vạn", preMC="y")) == [("萬", False)]
    assert S(_sino("不", "not", "倚; 奇; 其", "")) == []                          # a list of guesses
    loan = {"etymology_templates": [{"name": "der", "args": {"1": "vi", "2": "ltc", "3": "消化"}},
                                    {"name": "bor", "args": {"1": "vi", "2": "yue", "3": "叉燒"}}]}
    assert vi_han.loan_spellings(loan) == ["消化"]                                # not Cantonese xá xíu


def test_vi_attested_readings(tmp_path):
    from hanzihub import vi_han
    k = vi_han.syl_key
    R = {"革": {k("cách")}, "命": {k("mệnh")}, "致": {k("trí")}, "性": {k("tính")},
         "脫": {k("thoát")}, "衣": {k("y")}, "無": {k("vô")}}
    words = [("cách mạng", _sino("革命")), ("trí mạng", _sino("致命")), ("tính mạng", _sino("性命")),
             ("thoát y vũ", _sino("脫衣", "", "無")),           # a slip for 舞, in one word only
             ("cách mạng hoá", _sino("革命化"))]
    p = tmp_path / "vi.jsonl"
    p.write_text("\n".join(json.dumps(d | {"word": w, "pos": "noun"}, ensure_ascii=False)
                           for w, d in words), "utf-8")
    A = vi_han.attested(R, p)
    assert k("mạng") in A["命"]                 # three words
    assert k("vũ") not in A["無"]               # one
    assert vi_han.fits("sinh mạng", "生命", A | {"生": {k("sinh")}})
    assert not vi_han.fits("mạng", "命", R)


def _com(word, *parts, name="com", **kw):
    a = {"1": "vi", **{str(i + 2): p for i, p in enumerate(parts)}, **kw}
    return {"word": word, "etymology_templates": [{"name": name, "args": a}]}


def test_write_skips_entries_without_meaning(tmp_path, monkeypatch):
    import gzip as gz
    from hanzihub import dictionary
    monkeypatch.setattr(dictionary, "OUT_DIR", tmp_path)
    p = dictionary.write("zz", [{"h": "啤啤夫", "d": [{"src": "x", "s": [{"g": ""}]}]},
                                {"h": "好", "d": [{"src": "x", "s": [{"g": "good"}]}]}])
    assert [json.loads(l)["h"] for l in gz.open(p, "rt", encoding="utf-8")] == ["好"]


def test_ko_chinese_loan():
    from hanzihub.ko_hanja import chinese_loan
    bor = lambda text, src="cmn", name="bor": {"etymology_text": text,
                                               "etymology_templates": [{"name": name, "args": {"1": "ko", "2": src}}]}
    assert chinese_loan("찌창", bor("From Mandarin 機場／机场 (jīchǎng).")) == ["機場", "from Mandarin"]
    assert chinese_loan("딤섬", bor("Borrowed from Cantonese 點心／点心 (dim2 sam1).", "yue")) == ["點心", "from Cantonese"]
    assert chinese_loan("영성모", bor("From Chinese 零聲母 (língshēngmǔ).", "zh")) == ["零聲母", "hanja"]  # read the Korean way
    assert chinese_loan("호사유피 인사유명", bor("Borrowed from Chinese 虎死留皮，人死留名 (hǔ sǐ).", "zh")) == \
        ["虎死留皮 人死留名", "hanja"]
    assert chinese_loan("우어", bor("From Chinese 吳／吴 (Wú) + -어(語) (-eo).", "zh")) is None       # only part
    assert chinese_loan("세모꼴", bor("Calque of Chinese 三角形.", "zh", "calque")) is None
    assert chinese_loan("울면", bor("Likely from Chinese 滷麵 (lǔmiàn)", "zh")) is None             # a guess
    assert chinese_loan("라면", bor("Derived from Japanese ラーメン, from Mandarin 拉麵.", "cmn", "der")) is None
    assert chinese_loan("찌창", {"etymology_text": "From Mandarin 機場."}) is None                # not tagged


def test_vi_compound_parts():
    from hanzihub import vi_han
    P = vi_han.compound_parts
    assert P(_com("sân bay", "sân", "bay", t1="yard, field", t2="to fly")) == \
        [("sân", "yard, field", ""), ("bay", "to fly", "")]
    # Wiktionary's markup inside the part: quốc tế (<span …>國際</span>, “international”)
    assert P(_com("sân bay quốc tế", "sân bay (“airport”)",
                  'quốc tế (<span class="Hani" lang="vi">國際</span>, “international”)')) == \
        [("sân bay", "airport", ""), ("quốc tế", "international", "國際")]
    assert P(_com("giá chợ", "giá", "chợ", t1="價, price")) == [("giá", "price", "價"), ("chợ", "", "")]
    assert P(_com("ống chân", "ống", "chân", "")) == [("ống", "", ""), ("chân", "", "")]   # empty arg
    assert P(_com("quốc xã hoá", "Quốc xã", "-hoá", name="af"))[1][0] == "-hoá"
    assert P(_com("ban trưa", "ban#Etymology_1_9", "trưa"))[0][0] == "ban"
    assert P(_com("mã độc", "mã nguồn", "độc hại")) == []        # clipped from these: not its syllables
    assert P(_com("trọc lốc", "trọc")) == []                     # one part only


def test_vi_part_spelling():
    from hanzihub import vi_han
    blk = lambda a, *gs: {"a": [[f, "Hán Nôm"] for f in a], "s": [{"g": g} for g in gs]}
    am = [blk(["音"], "sound"), blk(["陰"], "yin"), blk(["陰"], "minus; negative")]
    assert vi_han.part_spelling(am, "sound") == ["音"]
    assert vi_han.part_spelling(am, "") is None                 # can't tell which
    assert vi_han.part_spelling(am, "to stop") is None
    bao = [blk(["包"], "bag; sack"), blk(["包"], "how; how much")]
    assert vi_han.part_spelling(bao, "") == ["包"]               # every meaning agrees
    assert vi_han.part_spelling([blk([], "to stop")], "") == []
    assert vi_han.part_spelling([blk(["碼"], "code (short symbol)"), blk(["𦄀"], "joss paper")], "code") == ["碼"]
    assert vi_han.slice_parts("luật quốc tế", "律國際", ["luật", "quốc tế"]) == ["律", "國際"]
    assert vi_han.slice_parts("máy bay", "𣛠", ["máy", "bay"]) is None


def test_vi_parts_resolved_and_linked():
    from hanzihub import vi_han
    from hanzihub.dictionary import compound_parts
    from hanzihub.dict_web import link_parts
    k = vi_han.syl_key
    blk = lambda a, g, **x: {"src": "Wiktionary", "s": [{"g": g}], **({"a": [[a, "Hán Nôm"]]} if a else {}), **x}
    E = {"sân bay": {"h": "sân bay", "d": [blk(None, "airport", _pt=[("sân", "yard", ""), ("bay", "to fly", "")])]},
         "máy bay": {"h": "máy bay", "a": [["𣛠𠖤", "Nôm"]],
                     "d": [blk("𣛠𠖤", "airplane", _pt=[("máy", "machine", ""), ("bay", "to fly", "")])]},
         "sân": {"h": "sân", "d": [blk("𡓏", "yard")]},
         "bay": {"h": "bay", "d": [blk("拜", "to fly"), blk("𨭍", "trowel")]}}
    assert compound_parts(E, {"拜": {k("bay")}}) == 2
    assert E["sân bay"]["d"][0]["pt"] == [["sân", "yard", ["𡓏"]], ["bay", "to fly", ["拜"]]]
    assert E["máy bay"]["d"][0]["pt"] == [["máy", "machine", ["𣛠"]], ["bay", "to fly", ["𠖤"]]]   # its own
    assert "_pt" not in E["sân bay"]["d"][0]
    # the web splits bay into its homographs: each part links to the one meant
    entries = [E["sân bay"], E["máy bay"], E["sân"],
               {"h": "bay", "a": [["拜", "Hán Nôm"]], "d": [blk("拜", "to fly")]},
               {"h": "bay", "a": [["𨭍", "Hán Nôm"]], "d": [blk("𨭍", "trowel")]},
               {"h": "máy", "d": [blk(None, "machine")]}]
    link_parts(entries, "vi")
    assert [p[3] for p in entries[0]["d"][0]["pt"]] == ["vi2", "vi3"]           # bay 拜 "to fly"
    assert [p[3] for p in entries[1]["d"][0]["pt"]] == ["vi5", "vi3"]           # 𠖤: by the gloss


def test_vi_spell_from_parts():
    from hanzihub.dictionary import PARTS_LABEL, spell_from_parts
    blk = lambda pt, a=None: {"s": [{"g": "x"}], "pt": pt, **({"a": [[a, "Hán Nôm"]]} if a else {})}
    E = {"cảng hàng không": {"h": "cảng hàng không", "d": [blk([["cảng", "port", ["港"]],
                                                                ["hàng không", "aviation", ["航空"]]])]},
         "sân bay": {"h": "sân bay", "d": [blk([["sân", "yard", ["𡓏", "𡑝"]], ["bay", "to fly", ["拜"]]])]},
         "sân bay quốc tế": {"h": "sân bay quốc tế", "d": [blk([["sân bay", "airport", []],
                                                                ["quốc tế", "international", ["國際"]]])]},
         "âm tắc": {"h": "âm tắc", "d": [blk([["âm", "sound", ["音"]], ["tắc", "to stop", []]])]},
         "máy bay": {"h": "máy bay", "a": [["𣛠𠖤", "Nôm"]],
                     "d": [blk([["máy", "", ["𣛠"]], ["bay", "", ["𠖤"]]], "𣛠𠖤")]}}
    assert spell_from_parts(E) == 3
    assert E["cảng hàng không"]["a"] == [["港航空", PARTS_LABEL]]
    assert E["sân bay"]["a"] == [["𡓏拜", PARTS_LABEL]]                  # first form of each part
    assert E["sân bay quốc tế"]["a"] == [["𡓏拜國際", PARTS_LABEL]]       # sân bay through its parts
    assert E["sân bay quốc tế"]["d"][0]["pt"][0][2] == ["𡓏拜"]           # and its parts row says so
    assert "a" not in E["âm tắc"]                                        # tắc: none, so no spelling
    assert E["máy bay"]["a"] == [["𣛠𠖤", "Nôm"]]                         # its own, untouched


def test_nnv_telex_and_check():
    from hanzihub import vi_han
    assert vi_han.telex_syllable("hoom") == "hôm"
    assert vi_han.telex_syllable("boojc") == "bộc"            # tone key mid-syllable
    assert vi_han.word_key("hôm nay") == vi_han.word_key("Hôm Nay")
    R = {"𣋚": {vi_han.syl_key("hôm")}, "𫢩": {vi_han.syl_key("nay")},
         "𩄲": {vi_han.syl_key("mây")}, "𩄎": {vi_han.syl_key("mưa")}}
    assert vi_han.fits("hôm nay", "𣋚𫢩", R)
    assert not vi_han.fits("mây mưa", "𩄎𩄲", R)              # swapped: rejected


def test_split_homographs():
    from hanzihub.dict_web import _reading, split_homographs
    blk = lambda g, a=None, src="Wiktionary": {"src": src, "s": [{"g": g}], **({"a": [[a, "hanja"]]} if a else {})}
    e = {"h": "동화", "d": [blk("children's story", "童話", "KRDict"), blk("assimilation", "同化", "KRDict"),
                           blk("fairy tale", "童話")], "r": {"rom": ["donghwa"]}, "lv": 2}
    xs = split_homographs(e)
    assert [(x["a"][0][0], len(x["d"]), "lv" in x) for x in xs] == [("童話", 2, True), ("同化", 1, False)]
    # a meaning without hanja joins the spelling whose meaning it shares
    e = {"h": "편지", "d": [blk("letter", src="KRDict"), blk("letter (written message)", "便紙")], "r": {"rom": ["pyeonji"]}}
    (x,) = split_homographs(e)
    assert _reading("ko", x) == "便紙 · pyeonji"
    # …or stands apart when it shares none (사랑 "love" ≠ 舍廊)
    e = {"h": "사랑", "d": [blk("love", src="KRDict"), blk("guest room", "舍廊")], "r": {"rom": ["sarang"]}}
    assert [_reading("ko", x) for x in split_homographs(e)] == ["sarang", "舍廊 · sarang"]
    # spellings sharing a character are one word's variants
    e = {"h": "ở", "d": [{"s": [{"g": "at"}], "a": [["於", "Hán Nôm"], ["扵", "Hán Nôm"]]},
                         {"s": [{"g": "to live"}], "a": [["於", "Hán Nôm"], ["菸", "Hán Nôm"]]}]}
    assert len(split_homographs(e, "vi")) == 1


def test_krdict_export_rows():
    from hanzihub import krdict_xls as X
    r = X.parse("표제어: 가늠, 구분: 단어, 품사: 명사, 뜻풀이: 목표나 기준에 맞고 안 맞음을 헤아림, 또는 그 기준., "
                "용례: <구> 가늠이 되다.\n<대화> 가: 몇 층이야?\n<대화> 나: 모르겠어., 영어 대역어: aim")
    assert r["뜻풀이"] == "목표나 기준에 맞고 안 맞음을 헤아림, 또는 그 기준."     # a comma inside a value stays
    assert r["영어 대역어"] == "aim"
    assert X.examples(r["용례"]) == [{"type": "구", "t": "가늠이 되다."}, {"type": "대화", "t": "몇 층이야?"},
                                     {"type": "대화", "t": "모르겠어."}]
    assert X._sim("건강을 유지하거나 회복하기 위해 특별히 마련한 식사.", "건강을 유지하거나 회복하기 위하여 특별히 마련한 식사.") > 0.6


@pytest.mark.parametrize("word, pron, rr", [
    ("학교", "학꾜", "hakgyo"),            # tensing isn't written
    ("신라", "실라", "silla"),
    ("국민", "궁민", "gungmin"),
    ("좋다", "조ː타", "jota"),
    ("착하다", "차카다", "chakhada"),       # ㅎ after ㄱ written, as Wiktionary does
    ("깨끗하다", "깨끄타다", "kkaekkeuthada"),
    ("바닷가", "바다까", "badatga"),        # 사이시옷
    ("없이", "업ː씨", "eopsi"),
    ("희망", "히망", "huimang"),            # 의 keeps its spelling
    ("가져오다", "가저오다", "gajeooda"),
    ("뱃놀이", "밴놀이", "baennori"),
    ("알약", "알략", "allyak"),             # ㄴ-insertion, as the standard pronunciation has it
    ("라디오", None, "radio"),
    ("공항버스", None, "gonghangbeoseu"),
    ("싫어하다", None, "sireohada"),
    ("묻히다", None, "muchida"),
    ("핫라인", None, "hannain"),
    ("솜이불", None, None),                 # ㄴ-insertion possible: not guessed
    ("신라", None, None),                   # ㄴ+ㄹ: [ㄹㄹ] or [ㄴㄴ], not guessed
    ("맛없다", None, None),                 # linking across a word boundary: not guessed
    ("밟다", None, None),
])
def test_korean_romanisation(word, pron, rr):
    from hanzihub.ko_rom import romanize
    assert romanize(word, pron) == rr


def test_korean_hanja_whole_word():
    from hanzihub import ko_hanja as K
    assert K.from_origin("공항버스", "空港bus") == ["空港버스"]
    assert K.from_origin("선생님", "先生님") == ["先生님"]
    assert K.from_origin("감탄하다", "感歎/感嘆하다") == ["感歎하다", "感嘆하다"]
    assert K.from_origin("그리스도교", "←Kristos敎") == ["그리스도敎"]
    assert K.from_origin("곤색", "kon[紺]色") == ["곤色"]
    assert K.from_origin("곤란", "困難▽") == ["困難"]
    assert K.from_origin("요금제", "料\uf90a制") == ["料金制"]        # compatibility ideograph
    assert K.from_origin("대출 이자", "貸出利子") == ["貸出 利子"]
    assert K.from_origin("라디오", "radio") == []
    assert K.from_origin("짜장면", "←zhajiangmian[炸醬麵]") == []        # a Chinese loan, not Sino-Korean
    assert K.from_origin("먼젓번", "먼저番") == ["먼젓番"]
    assert K.place("선생님", "先生") == "先生님"
    assert K.place("여동생", "女") == "女동생"
    assert K.place("공항버스", "空港") == "空港버스"
    assert K.place("미소", "味噌", check=True) is None              # 噌 isn't read 소
    assert K.from_etymology("열심히", [{"name": "af", "args": {"1": "ko", "2": "열심(熱心)<t:enthusiasm>", "3": "-히"}}]) == "熱心히"
    assert K.compatible("女동생", "女同生") and not K.compatible("時間", "時艱")


def test_split_homographs_merges_one_words_spellings():
    e = {"h": "여동생", "d": [
        {"src": "KRDict", "s": [{"g": "younger sister"}], "a": [["女동생", "hanja"]]},
        {"src": "Wiktionary", "s": [{"g": "little sister"}], "a": [["女同生", "hanja"]]}],
        "a": [["女동생", "hanja"], ["女同生", "hanja"]]}
    out = split_homographs(e)
    assert len(out) == 1 and [f for f, _ in out[0]["a"]] == ["女동생", "女同生"]
    e2 = {"h": "시간", "d": [
        {"src": "KRDict", "s": [{"g": "time"}], "a": [["時間", "hanja"]]},
        {"src": "Wiktionary", "s": [{"g": "hardships"}], "a": [["時艱", "hanja"]]}]}
    assert len(split_homographs(e2)) == 2


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_english_phrase_words_js():
    url = (ROOT / "web" / "js" / "dict.js").as_uri()
    js = (f"import {{ englishWords, glossFor }} from {json.dumps(url)};"
          "console.log(JSON.stringify([englishWords('younger sister'), englishWords('to eat'),"
          " englishWords('school'), englishWords('학교'),"
          " glossFor('younger sister', ['누이', '', 'sister', ['younger sister']])]));")
    out = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == [["younger", "sister"], ["eat"], [], [], "younger sister"]


def test_classifier_note_keeps_whole_gloss():
    from hanzihub.dict_web import _keys
    assert dict(_keys("zh", {"h": "學校", "d": [{"s": [{"g": "school (CL:所[suo3])"}]}]}))["school"] == 2
    assert dict(_keys("zh", {"h": "學派", "d": [{"s": [{"g": "school (of thought)"}]}]}))["school"] == 3
