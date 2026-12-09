"""One Guangyun backbone for a character's Middle Chinese rows.

The character page shows Middle Chinese four ways, each from its own source:
  * Baxter's spelling (the Baxter–Sagart list, else MCPDict's 廣韻 table),
  * its IPA (WikiHan),
  * the rime position and
  * the fanqie (both nk2028's 廣韻).

The merged table keeps each column as a sorted set. So 行 came out with its
four readings in different orders from row to row, three spellings out of
four, and a fanqie explained with the wrong tone.

Here every Guangyun entry of a character is a *slot*, in the book's order, and
each source's reading goes in the slot it belongs to:
  * The spelling: Baxter–Sagart's when it fits the slot, else the one MCPDict's
    table gives for the slot's position. nk2028 derives that one from the
    position, and every position has exactly one.
  * The IPA: the WikiHan value that fits the slot.

A reading fits a slot when it is the slot's own spelling or IPA. Failing that,
it fits when it is the only one left in the slot's tone and the slot is the
only one left in that tone; Baxter–Sagart 2014 respells a few readings, e.g.
碧 pjaek for pjiek. Anything else stays, after the slots.
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

from . import paths

GUANGYUN_CSV = paths.QIEYUN_CACHE / "廣韻.csv"
MCPDICT_GUANGYUN = paths.RAW_DIR / "mcpdict" / "output" / "廣韻.tsv"
_IPA_TONE = {"¹": "平", "²": "上", "³": "去", "⁴": "入"}
ML = "[ML]"


def load_guangyun(path: Path = GUANGYUN_CSV) -> dict[str, list[tuple[str, str]]]:
    """Each character's Guangyun entries as ``(position, fanqie)``, in the
    book's order: 行 → 匣開一唐平 胡郎, 匣開二庚平 戶庚, 匣開一唐去 下浪, 匣開二庚去 下更."""
    out: dict[str, list[tuple[str, str]]] = defaultdict(list)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ch = (row.get("字頭") or "").strip()
            pos = (row.get("音韻地位") or "").strip()
            fq = (row.get("反切") or "").strip()
            if len(ch) == 1 and pos and (pos, fq) not in out[ch]:
                out[ch].append((pos, fq))
    return dict(out)


def load_position_spelling(path: Path = MCPDICT_GUANGYUN) -> dict[str, str]:
    """Baxter's spelling of each Guangyun position (匣開一唐去 → hangH), from
    MCPDict's 廣韻 table: field 1 is the spelling, field 18 the position."""
    seen: dict[str, Counter] = defaultdict(Counter)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        for row in csv.reader(f, delimiter="\t"):
            if len(row) < 2 or row[0].startswith("#"):
                continue
            fields = row[1].split("/")
            if len(fields) > 18 and fields[1].isascii() and fields[1]:
                seen[fields[18]][fields[1]] += 1
    # every position has one spelling; should a later table give two, trust neither
    return {p: c.most_common(1)[0][0] for p, c in seen.items() if len(c) == 1}


def baxter_tone(s: str) -> str:
    s = s.removesuffix(ML).strip()
    if not s:
        return ""
    return "上" if s[-1] == "X" else "去" if s[-1] == "H" else "入" if s[-1] in "ptk" else "平"


def ipa_tone(s: str) -> str:
    s = s.removesuffix(ML).strip()
    return _IPA_TONE.get(s[-1:], "")


def learn_ipa(guangyun: dict, ipa: dict[str, list[str]]) -> dict[str, str]:
    """The IPA of each position, from characters with one Guangyun entry and
    one sourced (not ML) IPA reading; positions where those disagree are left out."""
    seen: dict[str, Counter] = defaultdict(Counter)
    for ch, vals in ipa.items():
        real = [v for v in vals if not v.endswith(ML)]
        if len(guangyun.get(ch, ())) == 1 and len(real) == 1:
            seen[guangyun[ch][0][0]][real[0]] += 1
    return {p: c.most_common(1)[0][0] for p, c in seen.items()
            if c.most_common(1)[0][1] / sum(c.values()) >= 0.9}


def baxter_onset(s: str) -> str:
    from .appkit import baxter_parts
    return (baxter_parts(s.removesuffix(ML).strip()) or ("",))[0]


def ipa_onset(s: str) -> str:
    return s.removesuffix(ML).strip()[:1]


def place(positions: list[str], readings: list[str], expect: dict[str, str],
          tone, onset=None) -> tuple[list[str | None], list[str]]:
    """Put each reading in the slot it belongs to. Returns the slots (None
    where no reading fits) and the readings that fit none, in their order.

    A reading that isn't the slot's own value still goes there when it is the
    only one left in the slot's tone, the slot is the only one left in that
    tone, and (``onset`` given) it starts like the slot's own value: 碧 pjaek
    for pjiek, but not Baxter–Sagart's 𠬝 bjuwk (read as 服) for tset."""
    slots: list[str | None] = [None] * len(positions)
    left = list(dict.fromkeys(readings))
    for i, p in enumerate(positions):
        want = expect.get(p)
        hit = next((r for r in left if want and r.removesuffix(ML).strip() == want), None)
        if hit is not None:
            slots[i] = hit
            left.remove(hit)
    for t in {p[-1] for p in positions}:
        open_ = [i for i, p in enumerate(positions) if slots[i] is None and p[-1] == t]
        cand = [r for r in left if tone(r) == t and not r.endswith(ML)]
        if len(open_) == 1 and len(cand) == 1:
            want = expect.get(positions[open_[0]])
            if onset and want and onset(cand[0]) != onset(want):
                continue
            slots[open_[0]] = cand[0]
            left.remove(cand[0])
    return slots, left


def line_up(entries: list[tuple[str, str]], spellings: list[str], ipas: list[str],
            pos_spelling: dict[str, str], pos_ipa: dict[str, str]) -> dict:
    """A character's slots: ``[{pos, fq, bax, filled, ipa}]`` plus the spellings
    and IPA that fit no slot. ``filled`` marks a spelling taken from the
    position (MCPDict) because the character's own list has none for it."""
    positions = [p for p, _ in entries]
    bax, bax_left = place(positions, spellings, pos_spelling, baxter_tone, baxter_onset)
    ipa, ipa_left = place(positions, ipas, pos_ipa, ipa_tone, ipa_onset)
    slots = []
    for (p, fq), b, i in zip(entries, bax, ipa):
        filled = b is None and p in pos_spelling
        slots.append({"pos": p, "fq": fq, "bax": pos_spelling.get(p) if filled else b,
                      "filled": filled, "ipa": i})
    return {"slots": slots, "bax_left": bax_left, "ipa_left": ipa_left}


def speller_reading(slots: list[dict], extra: list[str], target_pos: str, upper: bool) -> str:
    """The reading of a fanqie speller that the spelling uses: for the upper
    speller one with the target's initial (母), for the lower one with the
    target's rime and tone (韻 + 聲). Falls back to the speller's readings when
    they all agree on the part that matters; else ""."""
    def same(p: str) -> bool:
        return p[0] == target_pos[0] if upper else p[-2:] == target_pos[-2:]
    hits = [s["bax"] for s in slots if s["bax"] and same(s["pos"])]
    if hits:
        return hits[0].removesuffix(ML).strip()
    from .appkit import baxter_parts
    pool = [r.removesuffix(ML).strip() for r in [s["bax"] for s in slots if s["bax"]] + extra]
    if not upper:
        pool = [r for r in pool if baxter_tone(r) == target_pos[-1]]
    parts = {(baxter_parts(r) or ("", "", ""))[0 if upper else 1] for r in pool}
    return pool[0] if pool and len(parts) == 1 else ""


def agreed(readings: list[str], upper: bool) -> str:
    """For a fanqie whose character has no Guangyun entry: a speller reading,
    if all the speller's readings agree on what it lends (the initial, or the
    final and tone); else ""."""
    from .appkit import baxter_parts
    pool = [r.removesuffix(ML).strip() for r in readings if r.strip()]
    parts = {(baxter_parts(r)[0] if upper else (baxter_parts(r)[1], baxter_tone(r))) for r in pool}
    return pool[0] if pool and len(parts) == 1 else ""


# Baxter's spelling hides or adds some letters by rule, so initial + final
# doesn't always spell his form even when the fanqie is regular:
#   * -j- (the glide of division III) is not written after a palatal initial
#     (tsy-, sy-, ny-, y- …) nor after hj- (云), which already has it. So 容
#     yowng lends -owng, and 直容 spells drjowng.
#   * -w- (rounding) is not written after p-, ph-, b-, m-.
#   * Sometimes the rounding comes from the upper speller instead (乖買 kweaX).
_PALATAL = ("tsyh", "tsy", "dzy", "sy", "zy", "ny", "y", "hj")
_LABIAL = ("p", "ph", "b", "m")


def respell(initial: str, final: str, mark: str, target: str, upper: str, lower: str,
            upper_reading: str, lower_reading: str) -> str:
    """Why Baxter spells the fanqie's initial + final as ``target``, or "" when
    no spelling rule explains the difference (a genuinely irregular fanqie)."""
    from .appkit import baxter_parts
    lo_init = (baxter_parts(lower_reading) or ("",))[0]
    up_final = (baxter_parts(upper_reading) or ("", ""))[1]
    pal = initial in _PALATAL

    def add_j(f): return "" if f.startswith("j") else "j" + f
    def drop_j(f): return f[1:] if f.startswith("j") else ""
    def drop_w(f):
        return f[1:] if f.startswith("w") else "j" + f[2:] if f.startswith("jw") else ""
    def add_w(f):
        return "" if f.startswith(("w", "jw")) else "jw" + f[1:] if f.startswith("j") else "w" + f

    steps = []
    if lo_init in _PALATAL and not pal:
        steps.append((add_j, f"Baxter writes the -j- that {lower}'s {lo_init}- hides"))
    if pal:
        steps.append((drop_j, f"Baxter writes no -j- after {initial}-"))
    if initial in _LABIAL:
        steps.append((drop_w, f"Baxter writes no -w- after {initial}-"))
    if up_final.startswith(("w", "jw")):
        steps.append((add_w, f"the rounding (-w-) comes from {upper}"))
    elif not pal and initial not in _LABIAL:
        steps.append((drop_w, f"{upper} is unrounded, so no -w-"))
    # one rule, then two (the hidden -j- and the rounding can both apply)
    combos = [[s] for s in steps] + [[a, b] for k, a in enumerate(steps) for b in steps[k + 1:]]
    for combo in combos:
        f = final
        for fn, _ in combo:
            f = fn(f) if f else ""
        if f and initial + f + mark == target:
            return "; ".join(why for _, why in combo)
    return ""
