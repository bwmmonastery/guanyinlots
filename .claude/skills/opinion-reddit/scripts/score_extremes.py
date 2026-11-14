#!/usr/bin/env python3
"""Print the highest-scoring AND most-downvoted comments in one pass.

Why both halves matter: on practitioner-craft topics the top-scored comments
are frequently content-free (jokes, verdicts, fluent contempt) while the
operational advice sits at score 1-3 -- so the top list tells you what the
community *rewards*, not what it *knows*. The negative tail is community
rejection, which is separate data again. Hand-rolled in at least four prior
sessions; scripted here.

Usage:
    score_extremes.py CORPUS [--top N] [--bottom N] [--chars N]
                             [--min-len N] [--validate STR]
"""
import argparse
import re
import sys

THREAD_RE = re.compile(r"^=== THREAD (\w+) ===")
SUB_RE = re.compile(r"^SUBREDDIT:\s*r/(\S+)")
# Reddit: "  [d:2 r:1 s:15] author:"  /  HN: "  [d:2 r:1] author:"
CMT_RE = re.compile(
    r"^\s*\[d:(\d+)\s+r:(\d+)(?:\s+s:(-?\d+))?\]\s*(?:\[controversial\]\s*)?"
    r"(\S+?):\s*(.*)$"
)


def parse(path):
    """Yield comment dicts. Body lines are joined until the next annotation."""
    out = []
    thread = sub = None
    cur = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = THREAD_RE.match(line)
            if m:
                if cur:
                    out.append(cur)
                    cur = None
                thread, sub = m.group(1), None
                continue
            m = SUB_RE.match(line)
            if m:
                sub = m.group(1)
                continue
            m = CMT_RE.match(line)
            if m:
                if cur:
                    out.append(cur)
                cur = {
                    "thread": thread, "sub": sub or "-",
                    "depth": int(m.group(1)), "replies": int(m.group(2)),
                    "score": int(m.group(3)) if m.group(3) is not None else None,
                    "author": m.group(4), "body": m.group(5).strip(),
                }
                continue
            if cur is not None and line.strip():
                cur["body"] += " " + line.strip()
    if cur:
        out.append(cur)
    return out


def show(label, rows, chars):
    print(f"\n--- {label} ({len(rows)}) ---")
    for c in rows:
        s = "n/a" if c["score"] is None else str(c["score"])
        body = re.sub(r"\s+", " ", c["body"])[:chars]
        print(f"\n  [s:{s} d:{c['depth']} r:{c['replies']}] "
              f"{c['author']} (r/{c['sub']} {c['thread']})")
        print(f"    {body}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--bottom", type=int, default=10)
    ap.add_argument("--chars", type=int, default=320)
    ap.add_argument("--min-len", type=int, default=0,
                    help="skip bodies shorter than this (drops '+1'/'this' noise)")
    ap.add_argument("--validate", help="a string you have personally read in the corpus")
    args = ap.parse_args()

    rows = parse(args.corpus)
    if not rows:
        sys.exit("no comments parsed -- check the annotation format")

    if args.validate:
        hits = sum(1 for c in rows if args.validate.lower() in c["body"].lower())
        print(f"VALIDATE {args.validate!r}: {hits} hits -- "
              f"{'OK' if hits else 'FAILED (parser found nothing)'}")
        if not hits:
            sys.exit(1)

    scored = [c for c in rows if c["score"] is not None
              and len(c["body"]) >= args.min_len]
    print(f"parsed {len(rows)} comments ({len(scored)} scored, "
          f"len>={args.min_len})")
    if not scored:
        sys.exit("no scored comments -- HN corpora carry no scores; "
                 "use replies as the proxy instead")

    scored.sort(key=lambda c: c["score"], reverse=True)
    show(f"TOP {args.top} BY SCORE", scored[: args.top], args.chars)
    neg = [c for c in scored if c["score"] < 1]
    show(f"MOST DOWNVOTED (bottom {args.bottom} of {len(neg)} at score<1)",
         scored[-args.bottom:][::-1], args.chars)


if __name__ == "__main__":
    main()
