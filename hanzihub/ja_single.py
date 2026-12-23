"""Write data/raw/jmdict/ja_single.json: how Japanese reads one kanji standing
alone in a sentence, by what is around it.

    python -X utf8 -m hanzihub.ja_single        (reads ~/hanzi-dict-src)

{"人": {"": "ひと", "#": "にん", "~": "じん,にん"}}: ひと by itself, にん after a
number (3人), じん right after another word (アメリカ人); "+" is before another
word (各 かく). A key like "お母さん" is the kanji's reading in that word (かあ).

Source: JMdict (EDRDG, CC BY-SA 4.0), which marks counters and suffixes. Run
locally; the result is committed.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

from hanzihub.dictionary import _jm_rank
from hanzihub.ja_words import _BAD_K, _BAD_R, _HAN, _OLD

ROOT = Path(__file__).resolve().parent.parent
SRC = Path.home() / "hanzi-dict-src" / "JMdict_e.gz"
OUT = ROOT / "data" / "raw" / "jmdict" / "ja_single.json"
_ONE = re.compile(f"[{_HAN}]")
_POLITE = re.compile(f"([おご])([{_HAN}])(|さん|ちゃん|さま|う)")
# The usual reading (then others in use) where JMdict's marks put a rarer one
# first (彼 あれ) or don't mark any. Each was checked against 120,000 Tatoeba
# sentences read by a tokenizer and the human furigana of Wiktionary
FIRST = {
    "": "彼かれ 私わたし,わたくし 家いえ,うち 本ほん 何なに,なん 中なか 前まえ 空そら,から 風かぜ,ふう 他ほか,た 下した,もと 文ぶん 詩し "
        "床ゆか,とこ 息いき 市し,いち 石いし 種たね,しゅ 背せ,せい 先さき 案あん 一いち 字じ 社しゃ 語ご 米こめ,べい 頬ほお,ほほ 面めん,おもて "
        "側がわ,そば 分ぶん,ふん 象ぞう 鶏にわとり 階かい 縁えん,ふち 表ひょう,おもて 罰ばつ,ばち 的まと,てき 脇わき 球たま,きゅう 度たび,ど "
        "香かおり,こう 薪まき,たきぎ 霊れい 都みやこ,と 灯あかり,ひ 具ぐ 弦げん,つる 略りゃく 傍そば,かたわら 雛ひな 蓮はす 証あかし,しるし "
        "財ざい 旬しゅん 歩ほ 長ちょう,おさ 書しょ 鎖くさり 里さと 主ぬし,しゅ,あるじ 節せつ,ふし 公おおやけ 汝なんじ 陽ひ,よう 様さま,よう "
        "願がん,ねがい 画が 宴うたげ,えん 気き 金かね,きん 時とき 月つき 日ひ 年とし 店みせ 間あいだ,ま 後あと,のち 方ほう,かた 所ところ 角かど,つの,かく "
        "数かず,すう 辺へん,あたり 音おと,ね 人ひと 生なま,せい 子こ 上うえ 夜よる,よ 屋や 意い 徳とく 税ぜい 師し 余よ 葵あおい 糧かて 癪しゃく 腑ふ "
        "雹ひょう 鳶とび 鋤すき 髄ずい 達たち 第だい 二に 三さん 四よん,し 五ご 六ろく 七なな,しち 八はち 九きゅう,く 十じゅう 百ひゃく 千せん 万まん 億おく 兆ちょう "
        "件けん 岬みさき 刺とげ 高たか 物もの 者もの 事こと 訳わけ,やく 額ひたい,がく 魚さかな,うお 羽はね 葉は 形かたち 色いろ 品しな 仲なか "
        "箱はこ 女おんな 男おとこ 夫おっと 妻つま 皆みな,みんな 奴やつ 頃ころ 側がわ,そば 王おう 客きゃく 晩ばん 朝あさ 昼ひる 東ひがし 西にし 南みなみ 北きた "
        "母はは 父ちち 兄あに 姉あね 弟おとうと 妹いもうと 行ぎょう 命いのち 源みなもと 元もと 又また 糞くそ 直じか 端はし 隅すみ 陰かげ 影かげ 志こころざし "
        "円えん 京きょう 仏ほとけ 兵へい 勅ちょく 午うま,ひる 印しるし,いん 后きさき 否いな 園その,えん 地ち 塁るい 塵ちり,ごみ 壕ごう,ほり 士し 外そと,ほか 娘むすめ "
        "宗しゅう 対たい,つい 崎さき 己おのれ 心こころ 情じょう,なさけ 是ぜ 末すえ 札さつ,ふだ 朱しゅ 柄がら,え 株かぶ 棉わた,めん 槍やり 歯は 比ひ 溝みぞ 濠ほり 猟りょう "
        "獣けもの 瓦かわら 瓶びん 甲こう 畦あぜ,うね 益えき 盤ばん 眼め,まなこ 礫つぶて,こいし 祖そ 秋あき 科か 管かん,くだ 紅くれない,べに 素す,もと 経きょう 綿わた,めん 緒お "
        "翳かげ 股また 脊せ 苑その 菌きん 蝦えび 裏うら 貌かお,かたち 賊ぞく 身み 躯からだ 軍ぐん 途と 酸さん 鋒ほこさき 門もん 雁かり,がん 零れい,ゼロ 骸むくろ 代だい,よ "
        "業わざ,ぎょう,ごう 環わ,かん 辞じ 露つゆ,ろ 界かい 領りょう 蛤はまぐり 要かなめ,よう 敵てき,かたき 雄おす,ゆう 刃は,やいば 便びん,べん 暇ひま,いとま 等など,とう 糞くそ,ふん 能のう",
    "#": "時じ 月がつ 日にち 度ど 本ほん 杯はい 行ぎょう 足そく 巻かん 文ぶん 種しゅ 箱はこ 通つう 色しょく 里り 型がた 袋ふくろ 児じ 車しゃ 頁ページ 球きゅう "
         "国こく 所しょ 代だい 名めい 次じ 軒けん 等とう 乗じょう 世せい 周しゅう 社しゃ 億おく 百ひゃく 千せん 万まん 兆ちょう 円えん 秒びょう 週しゅう 号ごう "
         "割わり 位い 番ばん 曲きょく 章しょう 条じょう 対たい 隻せき 機き 間かん 倍ばい 歳さい 才さい 回かい 階かい 個こ 枚まい 台だい 頭とう 人にん 年ねん 分ふん "
         "点てん 冊さつ 件けん 州しゅう 県けん 区く 市し 校こう 戸こ 部ぶ 課か 期き 級きゅう 段だん 字じ 票ひょう 匹ひき 泊はく 発はつ 歩ほ 着ちゃく 話わ 羽わ 艘そう 脚きゃく "
         "品ひん 編へん 局きょく 組くみ 席せき 桁けた 班はん 輪りん 丁ちょう 畳じょう 両りょう 列れつ 節せつ 錠じょう 弾だん 基き 棟とう 床しょう 重じゅう",
    "~": "人じん,にん 前まえ 上じょう 家か,け 社しゃ 型がた 形がた,けい 本ほん 等など,とう 国こく 版ばん 音おん 山さん／やま 箱ばこ 顔がお 日び,ひ 色いろ 係がかり 水すい 海かい "
         "船せん 袋ぶくろ 男おとこ 女おんな 帝てい 星せい 幅はば 馬ば 年ねん 味あじ 盤ばん 所しょ,じょ 体たい 頭あたま 車しゃ 産さん 代だい 屋や 下か 教きょう 狂きょう 似に "
         "団だん 界かい 税ぜい 島とう／じま 戦せん 化か 者しゃ 湖こ 世せい 師し 源げん 隊たい 名めい 論ろん 犯はん 場じょう,ば 酒しゅ 病びょう 層そう 値ち 館かん 紙し 卒そつ 校こう "
         "減げん 朝ちょう 剤ざい 圏けん 駅えき 城じょう 寺じ／でら 町ちょう／まち 村むら,そん 区く 省しょう 港こう 橋ばし,きょう 川がわ 河がわ 軍ぐん 停てい 位くらい,い 度ど 方がた 比ひ "
         "状じょう 生せい 角かく 先さき 円えん 罪ざい 死し 犬けん 肉にく 組ぐみ 口ぐち 狩がり 済ずみ 玉だま 畑ばたけ 祭さい,まつり 皿ざら 柱ばしら 話わ 園えん 様さま 後ご 内ない 外がい "
         "中ちゅう,じゅう 語ご 側がわ 間かん 達たち 君くん 時じ 点てん 分ぶん 共とも 毎ごと 力りょく 量りょう 数すう 額がく 物ぶつ,もの 品ひん 風ふう 薬やく 灯とう 油ゆ 魚ぎょ 花か 鳥ちょう 歌か 詩し 曲きょく "
         "心しん 神しん 仏ぶつ 服ふく 食しょく 茶ちゃ 菜さい 国こく 語ご 迄まで 辺へん 線せん 書しょ 道どう 旗き 機き 頃ごろ 沿ぞい 用よう 展てん 級きゅう 賞しょう 市し 県けん 州しゅう 室しつ 店てん "
         "公こう 葉ば 暦れき 字じ 弾だん 高だか 霊れい 等とう,など 舟ぶね 付づけ 領りょう 花か 猟りょう 筆ひつ 汁じる 殿どの 娘むすめ 器き 庵あん 群ぐん 禍か",
    "+": "各かく 数すう 総そう 諸しょ 毎まい 未み 幾いく 約やく 同どう 全ぜん 両りょう 第だい 副ふく 現げん 非ひ 無む 超ちょう 旧きゅう 高こう 低てい 再さい 対たい 反はん 名めい 某ぼう "
         "昨さく 新しん 元もと 多た 最さい 準じゅん 翌よく 該がい 当とう 本ほん 御ご,お 半はん 計けい 満まん 大だい,おお 小しょう,こ 単たん 逆ぎゃく 真しん,ま 初はつ 被ひ 複ふく 異い 汎はん 被ひ 激げき",
    "お": "母かあ 父とう 兄にい 姉ねえ 婆ばあ 爺じい 腹なか 飯はん 米こめ 前まえ 皿さら 本ほん",
}
# left out: parts of verbs (付, 切), old words (電 いなずま) and kanji that
# are more often half of a word JMdict lacks
_SKIP = {
    "": "来咲醜椎圕偉加効倒刻付仕伺傾届済狩織起貸適飛限雇釣甦睡儲擒掛懸拾断揺入切刷割住兼凝出合打抑擬易標此其之界之些信動制史基多寂廿弗怪想扨扠政斎料族景无権正決洋了介任伎伯倭偶債匠匹区単医員"
        "將将序弱徒恒態把斗旁栖熟疑積純級編維肢興製観記評詞試詮讃貫賛農酷関電韻頑頓験没渇漸申疋緯縡義聊複傭僻偖俗凶兇劃剋劍創勇什仙兎処辱因垂媒守欠状虚伴冷古忍未簡終総諸寡工容悪折重薄辛"
        "響響箇個巻濃淡圓蹟鏁瓩瓲粁粍竓糎",
    "~": "一入処函凾匣円初出刑割双可問回垂壱壹弌岳嶽峠差届底懸把折掛擬早暮束条枠框棟槽歿殿没珠球璧畠眼筋筐筥糸縞縡罰翁肌肚腹膚苑菴廬豊著跣針鈎鉤階隅願魂魄丸姿媛判愛瓣辨辯気取敷重叢姉兄宛尽尊口",
    "#": "俵函凾匣因幕手折晩服束株棹槽玉珠璧盤竿筆筋筐筥管素総肚腹襲針鈎鉤鎖鏁限風冠元信船舟礼客門劃画疋",
    "+": "下否生空風素円物山",
}
_FREE = ("noun (common)", "pronoun", "adverb", "adjectival noun", "nouns which may take", "conjunction", "expressions", "noun or participle", "temporal noun")


def roles(pos: set[str]) -> set[str]:
    out = set()
    for p in pos:
        if p.startswith("counter"):
            out.add("#")
        elif "suffix" in p:
            out.add("~")
        elif "prefix" in p or "prenominal" in p:
            out.add("+")
        elif p.startswith(_FREE):
            out.add("")
    return out


def build(src: Path = SRC) -> dict[str, dict[str, str]]:
    import xml.etree.ElementTree as ET
    found: dict[tuple, list] = {}
    pri = lambda x, tag: [p.text for p in x.findall(tag)]
    with gzip.open(src, "rb") as f:
        for _, el in ET.iterparse(f, events=("end",)):
            if el.tag != "entry":
                continue
            ks = [k for k in el.findall("k_ele") if not {x.text for x in k.findall("ke_inf")} & _BAD_K]
            ks = [k for k in ks if _ONE.fullmatch(k.findtext("keb")) or _POLITE.fullmatch(k.findtext("keb"))]
            if ks:
                now, by = [], {}
                for n, s in enumerate(el.findall("sense")):
                    now = [p.text for p in s.findall("pos")] or now
                    old = bool({m.text for m in s.findall("misc")} & _OLD)
                    for r in roles(set(now)):
                        by[r] = min(by.get(r, (True, 99)), (old, n))
                for k in ks:
                    w, kpri = k.findtext("keb"), pri(k, "ke_pri")
                    rs = [r for r in el.findall("r_ele") if r.find("re_nokanji") is None
                          and not {x.text for x in r.findall("re_inf")} & _BAD_R
                          and (not r.findall("re_restr") or w in {x.text for x in r.findall("re_restr")})]
                    marked = [r for r in rs if pri(r, "re_pri")]
                    for r in marked or rs[:1]:
                        kana, rank = r.findtext("reb"), _jm_rank(kpri + pri(r, "re_pri"))
                        m = _POLITE.fullmatch(w)
                        if m:
                            tail = m[3]
                            if kana.startswith(m[1]) and kana.endswith(tail) and len(kana) > 1 + len(tail):
                                found.setdefault((m[2], w), []).append(((False, 0, rank), kana[1:len(kana) - len(tail)]))
                            continue
                        for role, (old, n) in by.items():
                            found.setdefault((w, role), []).append(((old, rank == 10**6, rank), kana))
            el.clear()
    out: dict[str, dict[str, str]] = {}
    for (c, role), rs in found.items():
        rs.sort(key=lambda x: x[0])
        best = rs[0][0]
        reads = list(dict.fromkeys(r for key, r in rs if key[:2] == best[:2]))[:3]
        out.setdefault(c, {})[role] = ",".join(reads) + ("" if not best[1] and not best[0] else "-")
    for role, table in FIRST.items():
        for x in table.split():
            c, reads = x[0], x[1:]
            if role == "お":
                out[c] = {k: r for k, r in out.get(c, {}).items() if not k.startswith(("お", "ご"))}
                role_key = "ご飯" if c == "飯" else "お" + c
            else:
                role_key = role
            out.setdefault(c, {})[role_key] = reads
    clean = {}
    for c, e in out.items():
        # what JMdict doesn't mark as common stays out unless it was checked,
        # and so does anything read the same as when alone
        e = {k: r for k, r in e.items() if not r.endswith("-") and c not in _SKIP.get(k, "")}
        e = {k: r for k, r in e.items() if k[:1] in "おご#~" or r != e.get("")}
        if e:
            clean[c] = dict(sorted(e.items()))
    return dict(sorted(clean.items()))


def main():
    d = build()
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(f"[ja] {len(d):,} kanji read alone → {OUT} ({OUT.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
