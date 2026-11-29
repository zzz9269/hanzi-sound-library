# -*- coding: utf-8 -*-
"""The Hakka column is Sixian in Pha̍k-fa-sṳ: Wiktionary's other Hakka keys
(Hailu in Taiwan's official romanization, Meixian with tone numbers) must not
leak in as extra "readings"."""
from hanzihub.scrapers import _parse_hakka, is_pfs


def test_parse_hakka_keeps_sixian_pfs_only():
    assert _parse_hakka("pfs=chhûn;hrs=h:chunˋ;gd=cun1") == "chhûn"
    assert _parse_hakka("pfs=hàng/hèn;hrs=h:hang;gd=hang2") == "hàng / hèn"
    assert _parse_hakka("pfs=n:hèn/s:hen;gd=hên4") == "hèn / hen"   # north/south Sixian
    assert _parse_hakka("pfs=sái, chhí") == "sái / chhí"
    assert _parse_hakka("hrs=h:gog;gd=gog5") == ""                  # no Sixian form


def test_is_pfs_rejects_other_spellings():
    for ok in ("chhûn", "put", "kok", "ngìn", "yit", "sṳ̀", "ńg", "ǹg", "a̍p", "chhong"):
        assert is_pfs(ok), ok
    for bad in ("konˊ", "zui", "bang", "gied", "dêm", "gau4", "bud", "gog"):
        assert not is_pfs(bad), bad
