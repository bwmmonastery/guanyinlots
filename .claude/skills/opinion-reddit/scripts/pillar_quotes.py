#!/usr/bin/env python3
"""Pull the top-scoring comments that ground a named claim ("pillar").

Why this exists: after a report makes a claim like "buyers compare X", the
follow-up question is always "show me the comments". score_extremes.py ranks
the whole corpus; filter_comments.py subsets but does not rank. This does both
in one pass, keeps the thread title (needed to judge whether a quote is on-
topic), and takes several pillars at once so one invocation produces the whole
evidence appendix.

Usage:
    pillar_quotes.py CORPUS --pillar NAME:kw1,kw2,kw3 [--pillar ...]
                            [--top N] [--chars N] [--min-len N]
                            [--require kw1,kw2]   # comment must ALSO match one
                            [--validate STR]

Keywords are substring, case-insensitive. A comment matches a pillar if it
contains ANY of that pillar's keywords (and, if --require is given, any of
those too).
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


def parse(path):
    out = []
    thread = title = sub = None
    cur = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = THREAD_RE.match(line)
            if m:
                if cur:
                    out.append(cur)
                    cur = None
                thread, title, sub = m.group(1), None, None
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
                    out.append(cur)
                cur = {
                    "thread": thread, "title": title or "-", "sub": sub or "-",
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--pillar", action="append", required=True,
                    help="NAME:kw1,kw2,...")
    ap.add_argument("--require", help="comma-separated; comment must also match one")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--chars", type=int, default=420)
    ap.add_argument("--min-len", type=int, default=80)
    ap.add_argument("--validate", help="a string you have personally read in the corpus")
    args = ap.parse_args()

    rows = parse(args.corpus)
    if not rows:
        sys.exit("no comments parsed -- check the annotation format")

    if args.validate:
        hits = sum(1 for c in rows if args.validate.lower() in c["body"].lower())
        print(f"VALIDATE {args.validate!r}: {hits} hits -- "
              f"{'OK' if hits else 'FAILED'}")
        if not hits:
            sys.exit(1)

    req = [k.strip().lower() for k in args.require.split(",")] if args.require else None
    print(f"parsed {len(rows)} comments from {args.corpus}")

    for spec in args.pillar:
        name, _, kws = spec.partition(":")
        keys = [k.strip().lower() for k in kws.split(",") if k.strip()]
        hits = []
        for c in rows:
            if c["score"] is None or len(c["body"]) < args.min_len:
                continue
            b = c["body"].lower()
            if not any(k in b for k in keys):
                continue
            if req and not any(k in b for k in req):
                continue
            hits.append(c)
        hits.sort(key=lambda c: c["score"], reverse=True)
        accts = len({c["author"] for c in hits})
        print(f"\n\n===== {name} ===== {len(hits)} comments / {accts} accounts")
        for c in hits[: args.top]:
            body = re.sub(r"\s+", " ", c["body"])[: args.chars]
            print(f"\n  [s:{c['score']} d:{c['depth']} r:{c['replies']}] "
                  f"u/{c['author']} — r/{c['sub']} — {c['title'][:80]} ({c['thread']})")
            print(f"    {body}")


if __name__ == "__main__":
    main()
