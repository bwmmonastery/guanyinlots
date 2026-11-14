#!/usr/bin/env python3
"""Condense a large comments.txt to a high-signal subset that fits in one Read call.

Motivation: for large corpora (20+ threads, >600KB), the analysis subagent's paged
Read round-trips stall or hit mid-response API drops. This keeps every thread header
block intact plus only the high-signal comments, dropping deep low-score leaves — so
the whole corpus fits under the ~256KB single-Read cap and can be analyzed in one pass.

Two modes:
  A) --top-per-thread N  (RECOMMENDED for balanced cross-sub coverage): keep the N
     highest-score comments in EACH thread, re-emitted in original tree order. This
     gives every thread equal voice regardless of its absolute score level, so small
     niche-sub threads aren't starved by a global score threshold.
  B) threshold mode (default): a comment is kept if ANY holds:
       - depth <= keep-depth (default 1)  -> all top-level + first replies
       - score >= min-score (default 4)   -> community consensus / upvoted
       - replies >= min-replies (default 1) -> fault lines / anything that sparked exchange
     Set --keep-depth -1 to disable the depth auto-keep and gate purely on score/replies.

Continuation lines (multi-line comment bodies without a [d: r: s:] tag) follow the
keep/drop decision of the comment they belong to. Header blocks are always kept whole.

Usage:
  python3 condense_comments.py comments.txt --top-per-thread 22 --out condensed.txt
  python3 condense_comments.py comments.txt --keep-depth -1 --min-score 6 --min-replies 2 --out c.txt
"""
import argparse
import re
import sys

TAG = re.compile(r"\[d:(\d+)\s+r:(\d+)\s+s:(-?\d+)\]")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("infile")
    ap.add_argument("--out", help="output path (default: stdout)")
    ap.add_argument("--min-score", type=int, default=4)
    ap.add_argument("--min-replies", type=int, default=1)
    ap.add_argument("--keep-depth", type=int, default=1)
    ap.add_argument("--top-per-thread", type=int, default=0,
                    help="if >0, keep the N highest-score comments per thread (balanced mode)")
    args = ap.parse_args()

    with open(args.infile, encoding="utf-8") as f:
        lines = f.readlines()

    # First pass: group lines into thread blocks, each block = (header_lines, comments)
    # where a comment is a dict {score, idx, lines:[...]}. Continuation lines append to
    # the current comment's lines.
    blocks = []            # list of (header_lines, comments)
    header_lines = None
    comments = None
    in_header = False
    cur = None

    def flush():
        if header_lines is not None:
            blocks.append((header_lines, comments))

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("=== THREAD"):
            flush()
            header_lines = [line]
            comments = []
            in_header = True
            cur = None
            continue
        if header_lines is None:
            continue  # preamble before first thread (none expected)
        if in_header:
            header_lines.append(line)
            if stripped == "---":
                in_header = False
            continue
        m = TAG.search(line)
        if m:
            depth, replies, score = int(m.group(1)), int(m.group(2)), int(m.group(3))
            cur = {"score": score, "depth": depth, "replies": replies,
                   "idx": len(comments), "lines": [line]}
            comments.append(cur)
        else:
            if cur is not None:
                cur["lines"].append(line)
            # blank/preamble lines between comments are dropped silently
    flush()

    # Second pass: decide keeps and emit in original order.
    out = []
    kept_c = dropped_c = 0
    for header_lines, comments in blocks:
        out.extend(header_lines)
        if args.top_per_thread > 0:
            ranked = sorted(comments, key=lambda c: c["score"], reverse=True)
            keep_ids = {c["idx"] for c in ranked[: args.top_per_thread]}
        else:
            keep_ids = set()
            for c in comments:
                if (c["depth"] <= args.keep_depth or c["score"] >= args.min_score
                        or c["replies"] >= args.min_replies):
                    keep_ids.add(c["idx"])
        for c in comments:
            if c["idx"] in keep_ids:
                out.extend(c["lines"])
                kept_c += 1
            else:
                dropped_c += 1

    text = "".join(out)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        dest = args.out
    else:
        sys.stdout.write(text)
        dest = "stdout"

    total = kept_c + dropped_c
    pct = (100 * kept_c / total) if total else 0
    sys.stderr.write(
        f"Kept {kept_c}/{total} comments ({pct:.0f}%), dropped {dropped_c}. "
        f"Output {len(text)} bytes -> {dest}\n"
    )


if __name__ == "__main__":
    main()
