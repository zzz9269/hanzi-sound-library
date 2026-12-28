# Data sources and attribution

The code in this repository is MIT-licensed (see `LICENSE`). The pronunciation
data in `data/raw/` (source caches) and `data/out/` (the built dataset) is
**compiled from the third-party sources below, which keep their own terms**.
Every reading in `data/out/readings_long.parquet` records which source it came
from, so any row can be traced back.

Because parts of the dataset are derived from Wiktionary, the built tables in
`data/out/` are shared under **CC BY-SA 4.0**, with credit to the sources
listed here.

| Source | Used for | Where it comes from | Terms |
|---|---|---|---|
| Unicode **Unihan** database | Mandarin, Cantonese, Tang, Japanese, Korean, Vietnamese, fanqie, definitions, phonetic series | <https://www.unicode.org/charts/unihan.html> | Unicode License v3 |
| **Wiktionary** (zh-pron, dial-pron, glyph origin, etymology; also fetched live by the app) | Sinitic romanisations, 39 dial-pron localities. Where no Hokkien spelling is recorded, the Taipei survey's IPA is spelled in Pe̍h-ōe-jī | <https://en.wiktionary.org> | CC BY-SA 4.0 |
| Old Min: Manila Hokkien (early 1600s), Zhangpu Hokkien (1837), Fuzhou 戚林八音 (c. 1600), via **MCPDict** | recorded historical readings (`1604馬尼拉漳州`, `1837漳浦`, `1600福州`) | <https://github.com/osfans/MCPDict> | as MCPDict above; sources it names: 《近四百年来漳州方言的语音演变》, 《十六、七世紀之間呂宋的漳州方言》, 《19世纪闽南话的语音与词汇：传教士文献研究》, 字統网 |
| **Wiktionary** readings tagged `sg`, plus 17 words from **Wikipedia**'s [Singaporean Hokkien](https://en.wikipedia.org/wiki/Singaporean_Hokkien) | Singaporean Hokkien: about 440 characters and 2,700 words (`data/raw/wiktionary/singapore.json`); the table with the general and worked-out readings is `data/singapore.json`, made by `hanzihub/singapore.py` | <https://en.wiktionary.org/wiki/Category:Singapore_Hokkien> | CC BY-SA 4.0 |
| Kwok (2018: 180–203), via **Wiktionary**'s [Proto-Southern Min appendix](https://en.wiktionary.org/wiki/Appendix:Proto-Southern_Min_reconstructions) | Proto-Southern-Min forms (`data/gold/proto_southern_min_kwok.tsv`) | as linked | CC BY-SA 4.0 |
| **kaikki.org** machine-readable Wiktionary (Chinese + Okinawan) | locality IPA (~45 points), Okinawan readings, go-on / kan-on labels, pre-1946 spellings of on'yomi (`data/raw/kaikki/ja_historical.json`) | <https://kaikki.org> | CC BY-SA 4.0 (Wiktionary-derived) |
| **WikiHan** (`wikihan-ipa.tsv`) | branch IPA, MC Baxter IPA | Chang et al. 2022, <https://github.com/kalvinchang/wikihan> | CC BY-SA 4.0 (Wiktionary-derived) |
| **漢字音典 / MCPDict** (`osfans/MCPDict`, pinned commit) | ~50 locality tables, Hán-Việt, Korean hanja, 廣韻, and nine reconstructions (by seven scholars) of each Middle Chinese position (from nk2028's Qieyun data) | <https://github.com/osfans/MCPDict> | see the repository; each table credits its published 方言志 / 調查報告 |
| **Baxter–Sagart** Old Chinese reconstruction (2014, v1.1) | Old Chinese, Middle Chinese transcription | <https://ocbaxtersagart.lsait.lsa.umich.edu> | distributed by the authors; see their site |
| **韻典網 ytenx** | Old Chinese (Zhengzhang) | <https://ytenx.org> | see the site |
| **nk2028 qieyun-data** (廣韻) | fanqie, MC rime positions | <https://github.com/nk2028/qieyun-data> | see the repository |
| **OpenCC** character tables and Unihan's variant fields | which characters are forms of one another (関 = 關, 裏 = 裡), so each form shows the others' readings (`hanzihub/variants.py`) | <https://github.com/BYVoid/OpenCC>, Unihan as above | Apache 2.0; Unicode licence |
| `客家話.xlsx`, `潮州話.xlsx` | Hakka, Teochew (Peng'im) | compiled spreadsheets bundled with the project | |

## Dictionary

The web app's dictionary (`data/dict/`, built by `hanzihub/dictionary.py`) is
compiled from the sources below and shared under **CC BY-SA 4.0**, with credit to
them. Every definition block in an entry names the source it came from.

| Source | Used for | Where it comes from | Terms |
|---|---|---|---|
| **CC-CEDICT** (MDBG) | Chinese words, Mandarin readings and definitions | <https://www.mdbg.net/chinese/dictionary?page=cedict> | CC BY-SA 4.0 |
| **CC-Canto** and the CC-CEDICT Cantonese readings (Pleco) | Cantonese words, Jyutping, definitions | <https://cccanto.org> | CC BY-SA 3.0 |
| **JMdict** (Electronic Dictionary Research and Development Group) | Japanese words, kana readings, definitions; how Japanese reads each word on the phrase and Read pages (`data/raw/jmdict/ja_words.json`, `ja_verbs.json` for verbs and adjectives in every form, and `ja_single.json` for one kanji by itself, corrected by hand) | <https://www.edrdg.org/jmdict/j_jmdict.html> | CC BY-SA 4.0, per the [EDRDG licence](https://www.edrdg.org/edrdg/licence.html) |
| **JMnedict** (Electronic Dictionary Research and Development Group) | how Japanese reads place names, surnames, people and organisations on the phrase and Read pages (`data/raw/jmnedict/ja_names.tsv.gz`, written by `hanzihub/ja_names.py`). JMnedict marks no reading as the usual one; which comes first is worked out by this project from the longer names built on it (新宿駅, 新宿区) | <https://www.edrdg.org/enamdict/enamdict_doc.html> | CC BY-SA 4.0, per the [EDRDG licence](https://www.edrdg.org/edrdg/licence.html) |
| **Wiktionary**, via **kaikki.org** | Chinese, Japanese, Korean and Vietnamese definitions and examples; Hokkien, Teochew, Hakka and Wu readings; hanja; chữ Hán / Nôm | <https://kaikki.org> | CC BY-SA 4.0 |
| **한국어기초사전 Korean Basic Dictionary** (National Institute of Korean Language), via its Open API and its full export of 2023-06-01 (as republished at <https://huggingface.co/datasets/hac541309/basic_korean_dict>), which supplies most example sentences and idioms | Korean words, English definitions, hanja, learner levels (also `data/raw/krdict/ko_levels.json`, for choosing between words spelled the same on the Translate page), standard pronunciation, example phrases and sentences, idioms | <https://krdict.korean.go.kr> | CC BY-SA 2.0 KR |
| Korean romanisation | Revised Romanization, worked out by `hanzihub/ko_rom.py` from KRDict's standard pronunciation (or, for a loanword, the spelling), else Wiktionary's | — | (this project, MIT) |
| **Tatoeba** | example sentences with English translations | <https://tatoeba.org> | CC BY 2.0 FR |
| **jieba** word frequencies | ordering Chinese results, matching sentences to words | <https://github.com/fxsjy/jieba> | MIT |
| **Nôm Na Việt** word list ([rime-nom-viet](https://github.com/nomnaviet/rime-nom-viet), © 2025 Nôm Na Việt) | chữ Nôm for about 450 native Vietnamese words Wiktionary has none for (hôm nay 𣋚𫢩), labelled "Nôm · Nôm Na Việt"; kept only when exactly one of its spellings has every character read as its syllable. On the Translate page, its weights (`data/raw/nom/weights.json`) choose among the spellings Wiktionary records for a syllable | <https://github.com/nomnaviet/rime-nom-viet> | MIT (notice below) |

Services the app calls at run time, for display only (nothing is stored in the
dataset): MyMemory (machine translation on the Translate page,
<https://mymemory.translated.net>), Wiktionary, JapanDict, koreanhanja.app, the Nôm Foundation lookup,
ithuan.tw (Taiwanese TTS), mogher.com (Teochew recordings), Lohankha
(Taiwanese Hokkien translation, <https://translate.lohankha.tw>, used on the
Translate page with its team's written permission), gpt-oss-120b and Gemma 4 on
Cloudflare Workers AI (they improve the translations on the Translate page,
Taiwanese excepted), and
Google Cloud Text-to-Speech / Translation (needs your own key).

If you are a rights holder and something here should be credited differently
or removed, please open an issue.

### Nom Na Tong font

`web/fonts/nom-*.woff2` are cut from **Nom Na Tong** 5.21
(<https://github.com/nomfoundation/font>, © 2011–2026 The Vietnamese Nôm
Preservation Foundation, MIT licence, in full in
`web/fonts/NomNaTong-LICENSE.txt`) by `hanzihub/nom_font.py`, so that chữ Nôm
and other rare characters show on phones.

### Nôm Na Việt word list licence

MIT License

Copyright (c) 2025 Nôm Na Việt

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
