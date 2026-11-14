#!/usr/bin/env python3
"""Verify that report quotes exist verbatim in a fetched comments.txt.

UTF-8-safe replacement for grep-based spot checks (Bash grep can abort on
smart quotes/em-dashes; the Grep tool works but is one call per quote).

Usage:
  # Explicit quotes (Quick mode — no report file):
  python3 verify_quotes.py comments.txt --quotes "first quote" "second quote"

  # Extract every *"..."* quote from a Deep-mode report and check all:
  python3 verify_quotes.py comments.txt --report report.md

Matching is whitespace-collapsed, case-insensitive, and normalizes curly
quotes/dashes on both sides. Ellipses in a quote ("...", "[...]") split it
into fragments that must all appear, in order, within a single comment line.
Output per quote: OK with line number + actual author, or MISS with the
first fragment that failed.
"""
import argparse
import re
import sys

ELLIPSIS_SPLIT = re.compile(r"\[\s*\.\.\.\s*\]|\[…\]|\.\.\.+|…")
COMMENT_LINE = re.compile(r"^\s*\[d:\d+ r:\d+ s:-?\d+\]\s*(?:\[controversial\]\s*)?(\S+?)(?:\s*\[OP\])?:\s")
REPORT_QUOTE = re.compile(r'\*[“"](.+?)[”"]\*')


def normalize(s: str) -> str:
    s = (s.replace("‘", "'").replace("’", "'")
          .replace("“", '"').replace("”", '"')
          .replace("–", "-").replace("—", "-")
          .replace(" ", " "))
    return re.sub(r"\s+", " ", s).strip().lower()


def check(quote: str, lines):
    fragments = [normalize(f) for f in ELLIPSIS_SPLIT.split(quote)]
    fragments = [f for f in fragments if f]
    if not fragments:
        return None
    for lineno, raw, norm in lines:
        pos = 0
        for frag in fragments:
            idx = norm.find(frag, pos)
            if idx < 0:
                break
            pos = idx + len(frag)
        else:
            m = COMMENT_LINE.match(raw)
            author = m.group(1) if m else "(thread header/self-text)"
            return lineno, author
    return False, fragments[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("comments_file")
    ap.add_argument("--quotes", nargs="+", default=[], help="Quotes to verify.")
    ap.add_argument("--report", help="Report file; extracts every *\"...\"* quote.")
    args = ap.parse_args()

    quotes = list(args.quotes)
    if args.report:
        with open(args.report, encoding="utf-8") as f:
            quotes.extend(REPORT_QUOTE.findall(f.read()))
    if not quotes:
        sys.exit("No quotes given (use --quotes and/or --report).")

    with open(args.comments_file, encoding="utf-8") as f:
        lines = [(i, raw, normalize(raw)) for i, raw in enumerate(f, 1)]

    misses = 0
    for q in quotes:
        result = check(q, lines)
        label = q if len(q) <= 70 else q[:67] + "..."
        if result is None:
            print(f"SKIP  (empty after normalization): {label}")
        elif result[0] is False:
            misses += 1
            print(f"MISS  {label}\n      first failing fragment: {result[1][:80]}")
        else:
            lineno, author = result
            print(f"OK    line {lineno:>5}  author={author:<24} {label}")
    print(f"\n{len(quotes) - misses}/{len(quotes)} quotes verified.")
    sys.exit(1 if misses else 0)


if __name__ == "__main__":
    main()
