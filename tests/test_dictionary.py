"""Dictionary builder helpers, and search-key parity between Python and JS."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from hanzihub.dict_web import bucket, fold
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
