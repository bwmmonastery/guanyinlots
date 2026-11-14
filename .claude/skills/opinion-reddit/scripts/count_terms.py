#!/usr/bin/env python3
"""Quantitative passes over a fetched Reddit corpus (comments.txt).

Three moves that NOTES.md has found repeatedly useful:

  1. term counts with \\b word boundaries    -> --terms "kei truck" "camera" ...
  2. absence-count of the user's own framing -> same, just read the zeros
  3. astroturf / entity-cluster dump         -> --mentions "buyee"

CRITICAL (see NOTES.md 2026-07-29): comment lines are INDENTED, so a naive
`^\\[d:` regex only matches depth-0 lines and silently deletes their bodies.
This parser anchors on optional leading whitespace and strips only the
"[d:N r:N s:N] author:" PREFIX, keeping the body text.

Always run with --validate <a string you have personally read in the file>.
A plausible-looking distribution is not validation.

Usage:
  python count_terms.py comments.txt --terms "kei truck" "buyee" --validate "BeForward"
  python count_terms.py comments.txt --mentions "buyee" --max 40
"""
import argparse
import re
import sys
import io
from collections import Counter

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HEAD = re.compile(r"^\s*\[d:(\d+) r:(\d+) s:(-?\d+)\]\s*([^:]+?):\s?(.*)$")


def parse(path):
    """Yield dicts: author, score, depth, replies, body (multi-line joined)."""
    comments = []
    cur = None
    for line in open(path, encoding="utf-8"):
        m = HEAD.match(line)
        if m:
            if cur:
                comments.append(cur)
            author = m.group(4).replace("[OP]", "").replace("[controversial]", "").strip()
            cur = {
                "depth": int(m.group(1)),
                "replies": int(m.group(2)),
                "score": int(m.group(3)),
                "author": author,
                "body": m.group(5),
            }
        elif cur is not None and not line.startswith("=== THREAD"):
            cur["body"] += " " + line.strip()
    if cur:
        comments.append(cur)
    return comments


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--terms", nargs="*", default=[])
    ap.add_argument("--mentions")
    ap.add_argument("--validate")
    ap.add_argument("--max", type=int, default=60)
    a = ap.parse_args()

    cs = parse(a.corpus)
    text = "\n".join(c["body"] for c in cs).lower()
    print(f"parsed {len(cs)} comments, {len(text):,} chars of body text\n")

    if a.validate:
        n = text.count(a.validate.lower())
        print(f"VALIDATE {a.validate!r}: {n} hits -- {'OK' if n else 'FAILED, PARSER IS BROKEN'}\n")
        if not n:
            sys.exit(1)

    if a.terms:
        rows = []
        for t in a.terms:
            pat = re.compile(r"\b" + re.escape(t.lower()) + r"\b")
            hits = pat.findall(text)
            authors = len({c["author"] for c in cs if pat.search(c["body"].lower())})
            rows.append((len(hits), authors, t))
        for n, au, t in sorted(rows, reverse=True):
            print(f"{n:6d}  {au:4d} accts  {t}")
        print()

    if a.mentions:
        pat = re.compile(r"\b" + re.escape(a.mentions.lower()) + r"\b")
        hit = [c for c in cs if pat.search(c["body"].lower())]
        print(f"--- {len(hit)} comments mention {a.mentions!r} "
              f"({len({c['author'] for c in hit})} distinct accounts) ---")
        scores = [c["score"] for c in hit]
        if scores:
            print(f"score: mean {sum(scores)/len(scores):.1f}  max {max(scores)}  "
                  f"min {min(scores)}  <=2: {sum(1 for s in scores if s <= 2)}/{len(scores)}")
        for c in sorted(hit, key=lambda x: -x["score"])[: a.max]:
            print(f"  [s:{c['score']:>4} d:{c['depth']}] {c['author']}: {c['body'][:220]}")


if __name__ == "__main__":
    main()
