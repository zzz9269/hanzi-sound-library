"""Score the Proto-Min reconstruction against published forms.

    python -m hanzihub.eval_protomin

runs :func:`hanzihub.reconstruct.reconstruct` with every published answer
switched off and compares what it finds with what is in print
(``data/gold/proto_min_*.tsv``):

* **finals, held out**: words Wu Rui-wen (吳瑞文) assigns to Norman's finals. The
  correspondence table was written without them, so this is the real test.
* **finals, Norman's own examples**: the words the table was learnt from.
* **initials**: Norman's (1974) example words, never used for the rules' finals
  but looked at while the initial rules were written, so not a blind test.
* **tone class**: against Kwok's Proto-Southern-Min (2018), another reconstruction
  of a later stage, whose tones 1-8 pair off into the same four classes.

A character the method leaves out counts as silent, not as wrong: silence is what
it does when the dialects don't settle the matter.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

import pandas as pd

from . import paths, reconstruct as rc


@dataclass
class Score:
    right: int = 0
    open: int = 0          # undecided, and the published value is one of the options
    wrong: int = 0
    silent: int = 0
    misses: list[tuple[str, str, str]] = field(default_factory=list)

    @property
    def answered(self) -> int:
        return self.right + self.open + self.wrong

    def __str__(self) -> str:
        n = self.answered
        pct = f"{100 * (n - self.wrong) / n:.0f}% of {n} answered" if n else "none answered"
        opened = f", {self.open} left open" if self.open else ""
        return f"{self.right} right{opened}, {self.wrong} wrong ({pct}); {self.silent} silent"


def options(initial: str) -> set[str]:
    """Every initial a bracketed one stands for: "(-)[ts]" -> ts, tš, -ts, -tš."""
    out = {initial}
    for mark, without, with_ in (("(-)", "", "-"), ("(h)", "", "h"), ("(ɦ)", "", "ɦ")):
        out = {x.replace(mark, y) for x in out for y in ((without, with_) if mark in x else (mark,))}
    bare = {re.sub(r"[\[\]]", "", x) for x in out}
    if any("[" in x for x in out):
        bare |= {x.replace("s", "š").replace("z", "ž") for x in bare}
    return bare


def initial_of(p: rc.Proto) -> str:
    return p.form[1:-1].removesuffix(p.final)


def score_finals(forms: dict[str, rc.Proto], by: str) -> Score:
    s = Score()
    for row in rc._tsv("proto_min_finals.tsv"):
        if row["by"] != by:
            continue
        p = forms.get(row["char"])
        if p is None:
            s.silent += 1
        elif p.final == row["final"]:
            s.right += 1
        else:
            s.wrong += 1
            s.misses.append((row["char"], "*-" + row["final"], p.form))
    return s


def score_initials(forms: dict[str, rc.Proto]) -> Score:
    gold: dict[str, set[str]] = {}
    for row in rc._tsv("proto_min_norman_initials.tsv"):
        o = row["proto_onset"].strip().lstrip("*").replace("ń", "n").replace("∅", "")
        gold.setdefault(row["char"], set()).add(o)
    s = Score()
    for char, want in gold.items():
        p = forms.get(char)
        if p is None:
            s.silent += 1
            continue
        got = options(initial_of(p))
        if not got & want:
            s.wrong += 1
            s.misses.append((char, " / ".join(f"*{w}-" for w in sorted(want)), p.form))
        elif len(got) == 1:
            s.right += 1
        else:
            s.open += 1
    return s


def score_tones(forms: dict[str, rc.Proto]) -> Score:
    kwok: dict[str, set[str]] = {}
    for row in rc._tsv("proto_southern_min_kwok.tsv"):
        for d in re.findall(r"[1-8]$", row["proto_sm"].strip()):
            kwok.setdefault(row["char"], set()).add("ABCD"[(int(d) - 1) // 2])
    s = Score()
    for char, want in kwok.items():
        p = forms.get(char)
        if p is None:
            s.silent += 1
        elif p.tone in want:
            s.right += 1
        else:
            s.wrong += 1
            s.misses.append((char, "/".join(sorted(want)), p.form))
    return s


def report(long_df: pd.DataFrame) -> str:
    blind = rc.reconstruct(long_df, use_published=False)
    shown = rc.reconstruct(long_df)
    kinds = Counter("published" if p.published else "final or initial published"
                    if p.final_cite or p.initial_cite else "worked out" for p in shown.values())
    lines = [f"Shown in the app: {len(shown)} forms ({dict(kinds)})",
             f"Published answers off: {len(blind)} forms"]
    for name, s in (("finals, held out (Wu)", score_finals(blind, "wu")),
                    ("finals, Norman's examples", score_finals(blind, "norman")),
                    ("initials (Norman 1974)", score_initials(blind)),
                    ("tone class (Kwok 2018)", score_tones(blind))):
        lines.append(f"  {name:28s} {s}")
        lines += [f"      {c}: published {w}, here {g}" for c, w, g in s.misses]
    return "\n".join(lines)


def main() -> None:
    df = pd.read_parquet(paths.READINGS_LONG, columns=["char", "column", "reading"])
    print(report(df))


if __name__ == "__main__":
    main()
