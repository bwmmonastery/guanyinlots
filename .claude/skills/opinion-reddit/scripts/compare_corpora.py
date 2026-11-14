#!/usr/bin/env python3
"""Normalized term comparison across TWO corpora of different sizes.

Answers "is this term DISCUSSED or USED?" — count the same term list in a
topic corpus (threads about the thing) and a shop-talk corpus (threads about
ordinary work), normalize per 10k comments, and report the ratio.

A term that scores high in the topic corpus and ~zero in shop talk is talked
about, not used. A term that INVERTS (higher in shop talk) is working
vocabulary. That inversion is the finding worth looking for.

Written 2026-08-01 because count_terms_multi.py --per-corpus is broken
(mislabels every corpus with the parent dir, emits identical columns).

Handles both Reddit ([d:N r:N s:N] author:) and HN ([d:N r:N] author:) formats.

Usage:
  python compare_corpora.py topic.txt shoptalk.txt \
      --labels DISCUSSED USED \
      --validate-a "a string in file A" --validate-b "a string in file B" \
      --terms "swot" "jtbd" "funnel"
"""
import argparse
import io
import re
import sys
from collections import defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

# s: group optional -- HN corpora omit score
HEAD = re.compile(r"^\s*\[d:(\d+) r:(\d+)(?: s:(-?\d+))?\]\s*([^:]+?):\s?(.*)$")


def parse(path):
    comments, cur = [], None
    for line in open(path, encoding="utf-8"):
        m = HEAD.match(line)
        if m:
            if cur:
                comments.append(cur)
            author = m.group(4).replace("[OP]", "").replace("[controversial]", "").strip()
            cur = {"author": author, "body": m.group(5)}
        elif cur is not None and not line.startswith("=== THREAD"):
            cur["body"] += " " + line.strip()
    if cur:
        comments.append(cur)
    return comments


def count(comments, terms):
    hits = defaultdict(int)
    accts = defaultdict(set)
    for c in comments:
        low = c["body"].lower()
        for t in terms:
            n = len(re.findall(r"\b" + re.escape(t.lower()) + r"\b", low))
            if n:
                hits[t] += n
                accts[t].add(c["author"])
    return hits, accts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus_a")
    ap.add_argument("corpus_b")
    ap.add_argument("--terms", nargs="+", required=True)
    ap.add_argument("--labels", nargs=2, default=["A", "B"])
    ap.add_argument("--validate-a", required=True,
                    help="a string you have READ in corpus A")
    ap.add_argument("--validate-b", required=True,
                    help="a string you have READ in corpus B")
    args = ap.parse_args()

    a, b = parse(args.corpus_a), parse(args.corpus_b)
    la, lb = args.labels

    for corpus, val, label in ((a, args.validate_a, la), (b, args.validate_b, lb)):
        n = sum(corpus_c["body"].lower().count(val.lower()) for corpus_c in corpus)
        status = "OK" if n else "*** FAILED -- parser is not seeing bodies ***"
        print(f"VALIDATE {label} {val!r}: {n} hits -- {status}")
    print(f"\n{la}: {len(a):,} comments   |   {lb}: {len(b):,} comments\n")

    ha, aa = count(a, args.terms)
    hb, ab = count(b, args.terms)

    rows = []
    for t in args.terms:
        pa = ha[t] / len(a) * 10000 if a else 0
        pb = hb[t] / len(b) * 10000 if b else 0
        if pb == 0:
            ratio = float("inf") if pa > 0 else 0.0
        else:
            ratio = pa / pb
        rows.append((t, ha[t], len(aa[t]), pa, hb[t], len(ab[t]), pb, ratio))

    rows.sort(key=lambda r: (-r[7], -r[3]))

    print(f"{'term':<26}{la+' n':>8}{'acct':>6}{'/10k':>9}"
          f"{lb+' n':>9}{'acct':>6}{'/10k':>9}{'ratio':>10}")
    print("-" * 83)
    for t, na, ca, pa, nb, cb, pb, r in rows:
        rs = "USED-ONLY" if (r == 0 and nb) else ("inf" if r == float("inf") else f"{r:.1f}x")
        print(f"{t:<26}{na:>8}{ca:>6}{pa:>9.1f}{nb:>9}{cb:>6}{pb:>9.1f}{rs:>10}")

    print("\ninf = appears only where the topic itself is the subject (discussed, not used)")
    print("USED-ONLY = appears in shop talk but never in topic threads")
    print("low ratio / inversion = working vocabulary")


if __name__ == "__main__":
    main()
