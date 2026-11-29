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
          "console.log(JSON.stringify(s.map((x) => [fold(x), bucket(fold(x))])));")
    out = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True,
                         text=True, encoding="utf-8", check=True).stdout
    assert json.loads(out) == [[fold(x), bucket(fold(x))] for x in SAMPLES]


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
