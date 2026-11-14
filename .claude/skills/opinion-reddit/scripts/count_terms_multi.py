#!/usr/bin/env python3
"""Absence-count / vocabulary-ratio across SEVERAL fetched corpora at once.

count_terms.py answers "does this term exist in THIS corpus". This answers
"does this term exist in the DOMAIN" -- run the same term list over every
comments.txt for a family of topics (e.g. all paid-media corpora) and get
one merged table plus a per-corpus breakdown.

Why it exists (NOTES.md 2026-07-30, marketing-receipts run): the strongest
findings came from running ONE term list over TWO corpora. This generalises
that to N, so a domain-level claim ("nobody in paid media counts creative")
rests on every corpus at once instead of one lucky sample.

Reuses count_terms.parse(), so the indented-comment prefix bug stays fixed
in one place.

Usage:
  python count_terms_multi.py a/comments.txt b/comments.txt \
      --terms "concept" "iteration" "variant" --validate "creative"
  # --per-corpus adds a matrix of hits per file
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
# NB: importing count_terms already rebinds sys.stdout to a utf-8 wrapper.
# Do NOT wrap it a second time here -- the discarded wrapper gets GC'd and
# closes the underlying buffer ("I/O operation on closed file").
from count_terms import parse  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpora", nargs="+")
    ap.add_argument("--terms", nargs="*", default=[])
    ap.add_argument("--validate")
    ap.add_argument("--per-corpus", action="store_true")
    ap.add_argument("--regex", action="store_true",
                    help="treat terms as regexes instead of literal \\b-wrapped strings")
    ap.add_argument("--matches",
                    help="regex: tally the DISTINCT matched strings instead of counting. "
                         "Answers 'what values does this pattern actually take' -- e.g. which "
                         "quantities people name, not just that they name one.")
    ap.add_argument("--top", type=int, default=40)
    a = ap.parse_args()

    # Labels must be UNIQUE -- the per-corpus matrix is keyed by label, so two
    # corpora that share a parent dir (e.g. parts/demand.txt, parts/supply.txt)
    # silently collapse into one column. Prefer the parent dir (the usual
    # <topic>/comments.txt layout), fall back to stem, then to the full path.
    labels = []
    for path in a.corpora:
        p = Path(path)
        labels.append(p.parent.name or path)
    if len(set(labels)) != len(labels):
        labels = [Path(p).stem for p in a.corpora]
    if len(set(labels)) != len(labels):
        labels = list(a.corpora)

    loaded = []  # (label, comments)
    for label, path in zip(labels, a.corpora):
        cs = parse(path)
        loaded.append((label, cs))
        print(f"{len(cs):6d} comments  {label}")
    total = sum(len(cs) for _, cs in loaded)
    print(f"{total:6d} comments  TOTAL across {len(loaded)} corpora\n")

    if a.validate:
        n = sum(c["body"].lower().count(a.validate.lower())
                for _, cs in loaded for c in cs)
        print(f"VALIDATE {a.validate!r}: {n} hits -- "
              f"{'OK' if n else 'FAILED, PARSER IS BROKEN'}\n")
        if not n:
            sys.exit(1)

    if a.matches:
        pat = re.compile(a.matches.lower())
        tally = Counter()
        for _, cs in loaded:
            for c in cs:
                for m in pat.findall(c["body"].lower()):
                    tally[re.sub(r"\s+", " ", m if isinstance(m, str) else " ".join(m)).strip()] += 1
        print(f"--- {sum(tally.values())} matches, {len(tally)} distinct ---")
        for s, n in tally.most_common(a.top):
            print(f"{n:6d}  {s}")
        print()

    if not a.terms:
        return

    rows = []
    for t in a.terms:
        pat = re.compile(t.lower() if a.regex else r"\b" + re.escape(t.lower()) + r"\b")
        hits = 0
        authors = set()
        per = {}
        for label, cs in loaded:
            n = 0
            for c in cs:
                b = c["body"].lower()
                k = len(pat.findall(b))
                if k:
                    n += k
                    authors.add((label, c["author"]))
            per[label] = n
            hits += n
        rows.append((hits, len(authors), t, per))

    print(f"{'hits':>6}  {'accts':>5}  term")
    for n, au, t, _ in sorted(rows, reverse=True):
        print(f"{n:6d}  {au:5d}  {t}")

    if a.per_corpus:
        labels = [l for l, _ in loaded]
        w = max(len(t) for _, _, t, _ in rows) + 2
        print("\nper-corpus hits")
        for i, label in enumerate(labels):
            print(f"  c{i}: {label}")
        print("\n" + " " * w + "".join(f"{'c'+str(i):>7}" for i in range(len(labels))))
        for n, au, t, per in sorted(rows, reverse=True):
            print(f"{t:<{w}}" + "".join(f"{per[l]:>7}" for l in labels))


if __name__ == "__main__":
    main()
