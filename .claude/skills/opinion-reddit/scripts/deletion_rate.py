#!/usr/bin/env python3
"""Deletion rate per subreddit, parsed from fetch_reddit_comments.py thread headers.

A high removal rate is a moderation/spam signal: it tells the reader which
subreddits in a corpus to discount. Observed spread on 2026-07-30:
r/LeadGeneration 31.2% vs r/freelance 4.6% -- a 6.8x gap that became a
headline finding. Recurs often enough to be a script rather than a one-liner.

Usage:
    deletion_rate.py CORPUS [CORPUS ...] [--by-thread]
"""
import argparse
import re
import sys
from collections import defaultdict

THREAD_RE = re.compile(r"^=== THREAD (\w+) ===")
SUB_RE = re.compile(r"^SUBREDDIT:\s*r/(\S+)")
TITLE_RE = re.compile(r"^TITLE:\s*(.*)")
# "  total: 249 (of 274 -- 11 deleted, 0 truncated)"
TOTAL_RE = re.compile(
    r"^\s*total:\s*(\d+)\s*\(of\s*(\d+)\s*--\s*(\d+)\s*deleted,\s*(\d+)\s*truncated\)"
)


def parse(path):
    """Yield one dict per thread found in a corpus file."""
    rows = []
    cur = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = THREAD_RE.match(line)
            if m:
                if cur:
                    rows.append(cur)
                cur = {"id": m.group(1), "sub": "?", "title": "", "listed": 0,
                       "fetched": 0, "deleted": 0, "truncated": 0}
                continue
            if cur is None:
                continue
            m = SUB_RE.match(line)
            if m:
                cur["sub"] = m.group(1)
                continue
            m = TITLE_RE.match(line)
            if m:
                cur["title"] = m.group(1)[:70]
                continue
            m = TOTAL_RE.match(line)
            if m:
                cur["fetched"] = int(m.group(1))
                cur["listed"] = int(m.group(2))
                cur["deleted"] = int(m.group(3))
                cur["truncated"] = int(m.group(4))
    if cur:
        rows.append(cur)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", nargs="+")
    ap.add_argument("--by-thread", action="store_true",
                    help="also list per-thread rates, worst first")
    args = ap.parse_args()

    rows = []
    for path in args.corpus:
        rows.extend(parse(path))

    if not rows:
        sys.exit("no threads parsed -- is the header format '=== THREAD <id> ==='?")

    per_sub = defaultdict(lambda: {"listed": 0, "deleted": 0, "truncated": 0,
                                   "threads": 0})
    for r in rows:
        s = per_sub[r["sub"]]
        s["listed"] += r["listed"]
        s["deleted"] += r["deleted"]
        s["truncated"] += r["truncated"]
        s["threads"] += 1

    print(f"parsed {len(rows)} threads across {len(per_sub)} subreddits\n")
    print(f"{'subreddit':<26}{'thrds':>6}{'listed':>8}{'deleted':>9}"
          f"{'del%':>8}{'trunc':>7}")
    print("-" * 64)
    tot_l = tot_d = tot_t = 0
    for sub, s in sorted(per_sub.items(),
                         key=lambda kv: (kv[1]["deleted"] / kv[1]["listed"]
                                         if kv[1]["listed"] else 0),
                         reverse=True):
        pct = 100.0 * s["deleted"] / s["listed"] if s["listed"] else 0.0
        print(f"r/{sub:<24}{s['threads']:>6}{s['listed']:>8}{s['deleted']:>9}"
              f"{pct:>7.1f}%{s['truncated']:>7}")
        tot_l += s["listed"]
        tot_d += s["deleted"]
        tot_t += s["truncated"]
    print("-" * 64)
    pct = 100.0 * tot_d / tot_l if tot_l else 0.0
    print(f"{'TOTAL':<26}{len(rows):>6}{tot_l:>8}{tot_d:>9}{pct:>7.1f}%{tot_t:>7}")

    if args.by_thread:
        print("\n--- per thread, worst deletion rate first ---")
        for r in sorted(rows,
                        key=lambda r: (r["deleted"] / r["listed"]
                                       if r["listed"] else 0),
                        reverse=True)[:25]:
            pct = 100.0 * r["deleted"] / r["listed"] if r["listed"] else 0.0
            print(f"  {pct:>5.1f}%  {r['deleted']:>4}/{r['listed']:<5} "
                  f"r/{r['sub']:<22} {r['title']}")


if __name__ == "__main__":
    main()
