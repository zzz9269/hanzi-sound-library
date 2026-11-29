# -*- coding: utf-8 -*-
"""The Wu column is Shanghai in Wugniu. Wiktionary's Wu field also lists other
places (Suzhou, Ningbo …), and those must not leak in as extra readings. Tones
and sounds follow Wiktionary's own Shanghai tables (Module:wuu-pron/data)."""
from hanzihub import appkit as ak
from hanzihub.scrapers import _parse_wu


def test_parse_wu_keeps_shanghai_only():
    assert _parse_wu("sh:6noe;jd,cm:2nie;sj:2ne;sz,ks,cz:2noe") == "6noe"      # 南
    assert _parse_wu("sh,cm,jx:1chin;jd,sj,sz:1tshin;sx:3chin;nb:5chin") == "1chin"
    assert _parse_wu("sh,sz:7khaq;sz,hy:7kheq") == "7khaq"                      # 客
    assert _parse_wu("1shi") == "1shi"            # no place codes = Shanghainese
    assert _parse_wu("jd,sz:1si") == ""           # no Shanghai reading at all
    assert _parse_wu("sh:5khuaon5") == "5khuaon"  # stray trailing digit


def test_wugniu_shanghai_tones():
    # 1 陰平 53, 5 陰去 34, 6 陽去 23, 7 陰入 55, 8 陽入 12
    assert ak.wikt_rom_to_chao("1shi", "wugniu") == "shi˥˧"        # 西
    assert ak.wikt_rom_to_chao("5tshaon", "wugniu") == "tshaon˧˦"  # 唱
    assert ak.wikt_rom_to_chao("6zoe", "wugniu") == "zoe˨˧"        # 蟬
    assert ak.wikt_rom_to_chao("7khaq", "wugniu") == "khaq˥˥"      # 客
    assert ak.wikt_rom_to_chao("8loq", "wugniu") == "loq˩˨"        # 陸
    assert ak.wikt_rom_to_chao("0leq", "wugniu") == "leq"          # toneless


def test_wugniu_english_hint_follows_its_ipa():
    assert ak.romanization_to_english("1kuoe", "wugniu") == "gwer˥˧"     # 冠 kuø
    assert ak.romanization_to_english("6zoe", "wugniu") == "zer˨˧"       # 蟬 zø
    assert ak.romanization_to_english("5tshaon", "wugniu") == "tsahⁿ˧˦"  # 唱 tsʰɑ̃
    assert ak.romanization_to_english("1sy", "wugniu") == "sz˥˧"         # 思
    assert ak.romanization_to_english("6wa", "wugniu") == "wah˨˧"

