#!/usr/bin/env python3
"""Filter a comments.txt corpus down to comments matching a sub-topic.

Use this to drill into a sub-theme of an already-fetched Reddit report without
re-running the whole pipeline. Reads a comments.txt produced by
fetch_reddit_comments.py, keeps only the comment lines that match the given
keywords (or a regex), and re-emits them grouped under their thread headers so
attribution + structural annotations ([d:N r:N s:N], [OP], [controversial]) are
preserved.

Examples:
  # keyword match (case-insensitive, whole-word by default)
  python3 filter_comments.py comments.txt --any t-bill tbill "treasury bill" sgs \
      --out tbill-comments.txt

  # custom regex (overrides --any matching semantics)
  python3 filter_comments.py comments.txt --regex "t-?\\s?bills?|treasury bill|sgs" \
      --out tbill-comments.txt

Output: matched comments grouped by thread (header printed once per thread that
has >=1 match), plus a summary line to stderr with per-thread and total counts.
"""
import argparse
import re
import sys

# A comment line looks like:  "    [d:2 r:1 s:3] username [OP]: text..."
COMMENT_RE = re.compile(r"^\s*\[d:\d+\s+r:\d+\s+s:-?\d+\]")
THREAD_RE = re.compile(r"^=== THREAD (\S+) ===")


def build_matcher(args):
    if args.regex:
        pat = re.compile(args.regex, re.IGNORECASE)
        return lambda line: bool(pat.search(line))
    # whole-word-ish match for each keyword; hyphen/space-insensitive for
    # things like "t-bill" / "t bill" / "tbill".
    pats = []
    for kw in args.any:
        kw = kw.strip()
        if not kw:
            continue
        # collapse internal spaces/hyphens into a flexible separator class
        flexible = re.escape(kw).replace("\\ ", "[\\s-]?").replace("\\-", "[\\s-]?")
        pats.append(re.compile(r"(?<![A-Za-z])" + flexible + r"(?![A-Za-z])", re.IGNORECASE))
    return lambda line: any(p.search(line) for p in pats)


def main():
    ap = argparse.ArgumentParser(description="Filter comments.txt to a sub-topic.")
    ap.add_argument("comments", help="path to comments.txt")
    ap.add_argument("--any", nargs="+", default=[], help="keywords; a comment matches if it contains ANY")
    ap.add_argument("--regex", help="custom regex (overrides --any)")
    ap.add_argument("--out", help="write filtered output here (default: stdout)")
    args = ap.parse_args()

    if not args.any and not args.regex:
        ap.error("provide --any KEYWORD... or --regex PATTERN")

    matches = build_matcher(args)

    with open(args.comments, encoding="utf-8") as f:
        lines = f.readlines()

    # Parse into thread blocks: capture header lines (=== THREAD .. up to the
    # first comment line, i.e. TITLE/SUBREDDIT/URL/SCORE/STRUCTURE/TOP VOICES)
    # and the comment body lines.
    out_chunks = []
    per_thread = []
    cur_id = None
    cur_header = []
    cur_matches = []
    in_header = False

    def flush():
        if cur_id and cur_matches:
            # Header: keep THREAD/TITLE/SUBREDDIT/URL/SCORE lines only (skip the
            # bulky STRUCTURE/TOP VOICES block — attribution is on each comment).
            slim = []
            for h in cur_header:
                if h.startswith("STRUCTURE:") or h.startswith("TOP VOICES:"):
                    break
                slim.append(h.rstrip("\n"))
            out_chunks.append("\n".join(slim))
            out_chunks.append("MATCHED COMMENTS: %d" % len(cur_matches))
            out_chunks.append("---")
            out_chunks.extend(c.rstrip("\n") for c in cur_matches)
            out_chunks.append("")
            per_thread.append((cur_id, len(cur_matches)))

    for line in lines:
        tm = THREAD_RE.match(line)
        if tm:
            flush()
            cur_id = tm.group(1)
            cur_header = [line]
            cur_matches = []
            in_header = True
            continue
        if cur_id is None:
            continue
        if COMMENT_RE.match(line):
            in_header = False
            if matches(line):
                cur_matches.append(line)
        elif in_header:
            cur_header.append(line)
    flush()

    text = "\n".join(out_chunks)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)

    total = sum(n for _, n in per_thread)
    print("\n[filter] %d matched comments across %d threads" % (total, len(per_thread)), file=sys.stderr)
    for tid, n in sorted(per_thread, key=lambda x: -x[1]):
        print("  %-10s %d" % (tid, n), file=sys.stderr)


if __name__ == "__main__":
    main()
