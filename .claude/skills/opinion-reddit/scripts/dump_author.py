#!/usr/bin/env python3
"""Dump every comment by one or more authors from a comments.txt corpus.

Why this exists (see NOTES.md, 2026-07-30 TikTok + B2B runs): once `forensics.py`
ranks accounts by comment count and by thread spread, the next move is always the
same -- read ALL of the top account's comments and diff their claims across
threads. Ranking tells you WHO dominates; only the dump tells you whether they are
a generous practitioner, an OP working their own thread, or a vendor whose pitch
has become the corpus's apparent consensus.

Usage:
  dump_author.py comments.txt --author Available_Cup5454
  dump_author.py comments.txt --author acct1 acct2 --max-chars 400
  dump_author.py comments.txt --author acct1 --numbers-only   # claims w/ digits
"""
import argparse
import re
import sys

COMMENT_RE = re.compile(r"^\s*\[d:(\d+) r:(\d+) s:(-?\d+)\]([^:]*?): (.*)$")
THREAD_RE = re.compile(r"^=== THREAD (\S+) ===")
TITLE_RE = re.compile(r"^TITLE: (.*)$")
SUB_RE = re.compile(r"^SUBREDDIT: (.*)$")


def parse(path):
    """Yield (thread_id, title, subreddit, depth, replies, score, author, body)."""
    tid = title = sub = ""
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m = THREAD_RE.match(line)
            if m:
                tid, title, sub = m.group(1), "", ""
                continue
            m = TITLE_RE.match(line)
            if m and not title:
                title = m.group(1)
                continue
            m = SUB_RE.match(line)
            if m and not sub:
                sub = m.group(1)
                continue
            m = COMMENT_RE.match(line)
            if m:
                depth, replies, score, author, body = m.groups()
                author = author.replace("[OP]", "").replace("[controversial]", "").strip()
                yield (tid, title, sub, int(depth), int(replies), int(score), author, body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--author", nargs="+", required=True,
                    help="one or more account names (case-insensitive)")
    ap.add_argument("--max-chars", type=int, default=0,
                    help="truncate each body to N chars (0 = full)")
    ap.add_argument("--numbers-only", action="store_true",
                    help="only print comments containing a digit -- use to diff "
                         "quantitative claims across threads")
    args = ap.parse_args()

    wanted = {a.lower().lstrip("u/") for a in args.author}
    hits = {a: [] for a in wanted}

    for tid, title, sub, depth, replies, score, author, body in parse(args.corpus):
        key = author.lower().lstrip("u/")
        if key in wanted:
            if args.numbers_only and not re.search(r"\d", body):
                continue
            hits[key].append((tid, title, sub, depth, replies, score, body))

    for acct in wanted:
        rows = hits[acct]
        if not rows:
            print(f"\n=== {acct}: NO MATCHES (check spelling against forensics output) ===")
            continue
        threads = {r[0] for r in rows}
        subs = sorted({r[2] for r in rows})
        depths = sorted({r[3] for r in rows})
        scores = [r[5] for r in rows]
        print(f"\n{'='*78}")
        print(f"=== {acct}: {len(rows)} comments / {len(threads)} threads ===")
        print(f"subreddits: {', '.join(subs)}")
        print(f"depths: {depths}   score min/max/mean: "
              f"{min(scores)}/{max(scores)}/{sum(scores)/len(scores):.2f}")
        print(f"{'='*78}")
        for tid, title, sub, depth, replies, score, body in rows:
            if args.max_chars and len(body) > args.max_chars:
                body = body[:args.max_chars] + " […]"
            print(f"\n[{tid} | {sub} | d:{depth} r:{replies} s:{score}] {title[:70]}")
            print(f"  {body}")


if __name__ == "__main__":
    sys.exit(main())
