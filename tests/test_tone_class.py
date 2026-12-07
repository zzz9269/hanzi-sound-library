from hanzihub.tone_class import tone_class


def test_marked_and_numbered_schemes():
    cases = [
        ("Mandarin", "yè", None, "去聲"), ("Mandarin", "dōng", None, "陰平"), ("Mandarin", "de", None, "輕聲"),
        ("Cantonese", "jip6", None, "陽入"), ("Cantonese", "sip3", None, "中入"), ("Cantonese", "hou2", None, "陰上"),
        ("Hokkien", "ia̍p", "poj", "陽入"), ("Hokkien", "hòⁿ", "poj", "陰去"), ("Hokkien", "tang", "poj", "陰平"),
        ("Teochew", "iab8", "teochew", "陽入"), ("Teochew", "dang1", "teochew", "陰平"),
        ("Eastern Min (Fuzhou)", "iĕk", "buc", "陽入"), ("Eastern Min (Fuzhou)", "dĕ̤ng", "buc", "陰平"),
        ("Hakka", "ya̍p", "pfs", "陽入"), ("Hakka", "tûng", "pfs", "陰平"),
        ("Wu", "8yiq", "wugniu", "陽入"), ("Gan", "iet7", "gan", "陽入"), ("Gan", "soh6", "gan", "陰入"), ("Jin", "ieh5", "jin", "陽入"),
        ("Vietnamese", "diệp", None, "陽入"), ("Vietnamese", "hảo", None, "陰上"), ("Vietnamese", "đông", None, "陰平"),
        ("Middle Chinese (Baxter)", "jep⁴", None, "入聲"), ("Middle Chinese", "yep", None, "入聲"),
        ("Middle Chinese", "xawX", None, "上聲"), ("Middle Chinese", "xawH", None, "去聲"),
        ("Middle Chinese", "tuwng", None, "平聲"),
    ]
    for col, r, scheme, want in cases:
        assert tone_class(col, r, scheme) == want, (col, r)


def test_contour_tables_and_refusals():
    assert tone_class("Northern Min (Jian'ou)", "niɔ˦˨") == "陽入"
    assert tone_class("Hui (Shexian)", "xɔ˧˥") == "上聲"
    # an entering class needs a stop final, and the other way round
    assert tone_class("Teochew", "dang8", "teochew") == ""
    assert tone_class("Vietnamese", "diềp") == ""
    # several syllables, unknown contours, unlisted columns: no class
    assert tone_class("Mandarin", "yè shè") == ""
    assert tone_class("Hui (Shexian)", "xɔ˥˥˥") == ""
    assert tone_class("Japanese On", "you") == ""
