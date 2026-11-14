#!/usr/bin/env python3
"""Split a comments.txt corpus into one file per subreddit.

Cross-subreddit comparison is this skill's headline feature, but every counting
script (count_terms.py, forensics.py, deletion_rate.py) reads a corpus as a
single undifferentiated blob. So "r/msp says X, r/agency says Y" stayed an
impression instead of a number.

This splits the corpus on the SUBREDDIT: header that fetch_reddit_comments.py
already writes into each thread block, preserving thread headers and the
[d:N r:N s:N] annotations. Feed the outputs to count_terms_multi.py
--per-corpus and the per-sub vocabulary split falls out as a matrix.

Usage:
  python split_by_subreddit.py comments.txt --outdir parts/
  python split_by_subreddit.py comments.txt --outdir parts/ \
      --group msp:msp,SmallMSP --group agency:agency,PPC,marketing

--group merges several subreddits into one named corpus (e.g. "the marketing
agency side" vs "the MSP side"). Subreddits not named in any --group are still
written individually. Matching is case-insensitive.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

THREAD_RE = re.compile(r"^=== THREAD (\S+) ===")
SUBREDDIT_RE = re.compile(r"^SUBREDDIT:\s*r/(\S+)", re.IGNORECASE)


def split_threads(text):
    """Yield (subreddit, thread_block) for each thread in the corpus."""
    lines = text.splitlines(keepends=True)
    starts = [i for i, l in enumerate(lines) if THREAD_RE.match(l)]
    if not starts:
        return
    bounds = starts + [len(lines)]
    for a, b in zip(bounds, bounds[1:]):
        block = lines[a:b]
        sub = None
        # SUBREDDIT: sits in the first few header lines of the block
        for l in block[:8]:
            m = SUBREDDIT_RE.match(l)
            if m:
                sub = m.group(1)
                break
        yield sub, "".join(block)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--outdir", required=True)
    ap.add_argument(
        "--group",
        action="append",
        default=[],
        metavar="NAME:sub1,sub2",
        help="merge listed subreddits into one corpus named NAME",
    )
    args = ap.parse_args()

    # name -> set of lowercased subreddit names
    groups = {}
    for g in args.group:
        if ":" not in g:
            sys.exit(f"ERROR: --group needs NAME:sub1,sub2 form, got {g!r}")
        name, subs = g.split(":", 1)
        groups[name.strip()] = {s.strip().lower() for s in subs.split(",") if s.strip()}

    text = Path(args.corpus).read_text(encoding="utf-8", errors="replace")
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    buckets = {}
    counts = Counter()
    threads = Counter()
    unknown = 0

    for sub, block in split_threads(text):
        if sub is None:
            unknown += 1
            continue
        target = sub
        for name, members in groups.items():
            if sub.lower() in members:
                target = name
                break
        buckets.setdefault(target, []).append(block)
        threads[target] += 1
        counts[target] += len(
            [l for l in block.splitlines() if re.match(r"^\s*\[d:\d+\s+r:\d+\s+s:-?\d+\]", l)]
        )

    if not buckets:
        sys.exit("ERROR: no threads found -- is this a fetch_reddit_comments.py corpus?")

    for name, blocks in sorted(buckets.items()):
        path = outdir / f"{name}.txt"
        path.write_text("".join(blocks), encoding="utf-8")
        print(f"{path}  --  {threads[name]} threads, {counts[name]} comments")

    if unknown:
        print(f"WARNING: {unknown} thread block(s) had no SUBREDDIT: header", file=sys.stderr)


if __name__ == "__main__":
    main()
