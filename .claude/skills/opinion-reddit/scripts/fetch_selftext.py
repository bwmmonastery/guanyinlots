#!/usr/bin/env python3
"""Fetch the POST BODY (selftext) for Reddit threads.

Why this exists (NOTES.md 2026-07-30, confirmed skill limitation):
`fetch_reddit_comments.py` captures COMMENTS ONLY. Any thread whose value lives
in the OP's body -- "here's the framework", "script included", "real numbers
inside", "what I learned running 43 campaigns" -- comes through HOLLOW. You end
up reading the discussion *around* a list you cannot see, and `[self]` threads
are exactly the ones select_threads.py selects for.

Use alongside comments.txt, not instead of it:
  python fetch_selftext.py <id> <id> ... > selftexts.txt
  python fetch_selftext.py --from-tsv threads.tsv --min-score 40 > selftexts.txt
  python fetch_selftext.py --from-tsv threads.tsv --title-promises > selftexts.txt

`--title-promises` fetches only threads whose TITLE advertises body content
(numbers, scripts, frameworks, "here's how/what") -- usually the ones worth the
API calls when the pool is large.
"""

import argparse
import csv
import html as html_lib
import os
import re
import sys
import time
import urllib.error

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reddit_auth import oauth_request

RATE_DELAY = 1
TAG_RE = re.compile(r"<[^>]+>")

# Titles that advertise body content worth reading.
PROMISE_RE = re.compile(
    r"here'?s|here is|what i|how i|how we|script|template|framework|steps?\b|"
    r"lessons?|learned|breakdown|playbook|process|exactly|real numbers|"
    r"\d+\s*(?:%|k\b|emails?|clients?|campaigns?|calls?|months?|years?)|"
    r"\$\d|tips?\b|guide|checklist|shortlist|observations",
    re.I,
)


def clean_body(text):
    """Strip HTML/entities but PRESERVE line structure -- bodies are lists."""
    if not text:
        return ""
    text = TAG_RE.sub("", text)
    text = html_lib.unescape(text)
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def fetch_post(post_id):
    try:
        data = oauth_request(f"/comments/{post_id}?limit=1")
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"WARNING: {post_id}: {e}", file=sys.stderr)
        return None
    try:
        return data[0]["data"]["children"][0]["data"]
    except (KeyError, IndexError, TypeError):
        print(f"WARNING: {post_id}: unexpected payload shape", file=sys.stderr)
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*", help="Reddit post ids")
    ap.add_argument("--from-tsv", help="threads.tsv from select_threads.py")
    ap.add_argument("--min-score", type=int, default=0,
                    help="with --from-tsv: only threads at/above this score")
    ap.add_argument("--title-promises", action="store_true",
                    help="with --from-tsv: only titles advertising body content")
    ap.add_argument("--max-chars", type=int, default=6000,
                    help="truncate very long bodies (default 6000)")
    args = ap.parse_args()

    ids, titles = list(args.ids), {}
    if args.from_tsv:
        with open(args.from_tsv, encoding="utf-8") as fh:
            for row in csv.reader(fh, delimiter="\t"):
                if len(row) < 7:
                    continue
                pid, score, title = row[0], int(row[2]), row[5]
                if score < args.min_score:
                    continue
                if args.title_promises and not PROMISE_RE.search(title):
                    continue
                titles[pid] = title
                if pid not in ids:
                    ids.append(pid)

    if not ids:
        print("No ids to fetch. Pass ids or --from-tsv.", file=sys.stderr)
        return 1

    print(f"Fetching {len(ids)} post bodies...", file=sys.stderr)
    empty = []
    for i, pid in enumerate(ids):
        if i:
            time.sleep(RATE_DELAY)
        post = fetch_post(pid)
        if not post:
            continue
        body = clean_body(post.get("selftext", ""))
        title = post.get("title", titles.get(pid, ""))
        if not body:
            empty.append(pid)
            continue
        if len(body) > args.max_chars:
            body = body[: args.max_chars] + f"\n[...truncated, {len(body)} chars total]"
        print(f"=== SELFTEXT {pid} ===")
        print(f"TITLE: {title}")
        print(f"SUBREDDIT: r/{post.get('subreddit','')}")
        print(f"AUTHOR: {post.get('author','')}")
        print(f"SCORE: {post.get('score','')}  COMMENTS: {post.get('num_comments','')}")
        print("---")
        print(body)
        print()

    print(f"Done. {len(ids) - len(empty)} bodies, {len(empty)} empty/link-only.",
          file=sys.stderr)
    if empty:
        print(f"  empty: {' '.join(empty)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
