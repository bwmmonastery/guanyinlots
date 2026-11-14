#!/usr/bin/env python3
"""Dump one thread's comments from a corpus, ranked by score or in tree order.

Why: when a report cites a thread as the key artifact, the follow-up is "show
me that whole thread". grep -A guesses at a line count and truncates mid-body.

Usage:
    dump_thread.py CORPUS THREAD_ID [--top N] [--chars N] [--tree]
"""
import argparse
import re
import sys

# Windows consoles default to cp1252 and die on emoji in comment bodies.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

THREAD_RE = re.compile(r"^=== THREAD (\w+) ===")
TITLE_RE = re.compile(r"^TITLE:\s*(.*)$")
SUB_RE = re.compile(r"^SUBREDDIT:\s*r/(\S+)")
CMT_RE = re.compile(
    r"^\s*\[d:(\d+)\s+r:(\d+)(?:\s+s:(-?\d+))?\]\s*(?:\[controversial\]\s*)?"
    r"(\S+?):\s*(.*)$"
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("thread")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--chars", type=int, default=500)
    ap.add_argument("--tree", action="store_true", help="keep original order")
    args = ap.parse_args()

    rows, title, sub = [], None, None
    inside = False
    cur = None
    with open(args.corpus, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = THREAD_RE.match(line)
            if m:
                if cur:
                    rows.append(cur)
                    cur = None
                if inside:
                    break
                inside = m.group(1) == args.thread
                continue
            if not inside:
                continue
            m = TITLE_RE.match(line)
            if m and cur is None:
                title = m.group(1).strip()
                continue
            m = SUB_RE.match(line)
            if m and cur is None:
                sub = m.group(1)
                continue
            m = CMT_RE.match(line)
            if m:
                if cur:
                    rows.append(cur)
                cur = {"depth": int(m.group(1)), "replies": int(m.group(2)),
                       "score": int(m.group(3)) if m.group(3) is not None else None,
                       "author": m.group(4), "body": m.group(5).strip()}
                continue
            if cur is not None and line.strip():
                cur["body"] += " " + line.strip()
    if cur:
        rows.append(cur)

    if not rows:
        sys.exit(f"thread {args.thread} not found in {args.corpus}")

    print(f"=== {args.thread} r/{sub} — {title} — {len(rows)} comments parsed")
    if not args.tree:
        rows.sort(key=lambda c: (c["score"] is None, -(c["score"] or 0)))
    for c in rows[: args.top]:
        s = "n/a" if c["score"] is None else str(c["score"])
        body = re.sub(r"\s+", " ", c["body"])[: args.chars]
        print(f"\n[s:{s} d:{c['depth']} r:{c['replies']}] u/{c['author']}")
        print(f"  {body}")


if __name__ == "__main__":
    main()
