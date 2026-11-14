#!/usr/bin/env python3
"""Split one comments.txt into sub-corpora so the same term list can be run on each.

The vocabulary-ratio / absence-count moves get much sharper when the corpus is
cut along the fault line you care about (buyer vs seller, platform A vs B,
supply side vs demand side) and the SAME terms are counted on both halves.
`count_terms_multi.py` then takes the outputs as separate corpora.

Splits on the `SUBREDDIT: <name>` line in each `=== THREAD <id> ===` header, so
the thread headers travel with their comments and every downstream script
(count_terms, condense_comments, forensics, score_extremes) still parses.

Usage:
  # one file per subreddit
  python split_corpus.py comments.txt --out-dir parts/

  # named groups (the useful mode)
  python split_corpus.py comments.txt --out-dir parts/ \
      --groups demand=FacebookAds,advertising,PPC,marketing,agency \
               supply=videography,editors,freelance,graphic_design
"""
import argparse
import os
import re
import sys
from collections import Counter

SUB = re.compile(r"^SUBREDDIT:\s*r?/?(\S+)", re.I)


def split_threads(path):
    """Yield (subreddit, thread_block_text)."""
    block, sub = [], None
    for line in open(path, encoding="utf-8"):
        if line.startswith("=== THREAD "):
            if block:
                yield sub, "".join(block)
            block, sub = [line], None
        else:
            block.append(line)
            if sub is None:
                m = SUB.match(line)
                if m:
                    sub = m.group(1)
    if block:
        yield sub, "".join(block)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--groups", nargs="*", default=[],
                    help="name=sub1,sub2,... (case-insensitive). Omit to split per subreddit.")
    a = ap.parse_args()

    os.makedirs(a.out_dir, exist_ok=True)
    mapping = {}
    for g in a.groups:
        name, subs = g.split("=", 1)
        for s in subs.split(","):
            mapping[s.strip().lower()] = name

    buckets, counts = {}, Counter()
    unmapped = Counter()
    for sub, block in split_threads(a.corpus):
        key = mapping.get((sub or "").lower(), sub or "unknown") if mapping else (sub or "unknown")
        if mapping and (sub or "").lower() not in mapping:
            unmapped[sub] += 1
            continue
        buckets.setdefault(key, []).append(block)
        counts[key] += 1

    for key, blocks in buckets.items():
        out = os.path.join(a.out_dir, f"{key}.txt")
        with open(out, "w", encoding="utf-8") as f:
            f.writelines(blocks)
        n = sum(b.count("\n[d:") + b.count("\n  [d:") for b in blocks)
        print(f"{counts[key]:4d} threads -> {out}")
    if unmapped:
        print(f"\nUNMAPPED (dropped): {dict(unmapped)}", file=sys.stderr)


if __name__ == "__main__":
    main()
