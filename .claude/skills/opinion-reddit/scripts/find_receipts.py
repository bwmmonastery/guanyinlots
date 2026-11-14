#!/usr/bin/env python3
"""Extract 'receipts' -- comments that carry a concrete NUMBER, optionally plus a
first-person MECHANISM.

Built for the standing question "who actually posts real numbers, and can they
attach a specific outcome to a specific piece of their own work?" Reading a whole
corpus to find these wastes most of the read budget; this pulls just the
number-bearing comments, sorted by score, so the qualitative pass starts from
evidence instead of vibes.

Usage:
  python3 find_receipts.py comments.txt --validate "traffic"
  python3 find_receipts.py comments.txt --require-mechanism --min-len 200
  python3 find_receipts.py comments.txt --min-score 3 --max 60 --chars 600

Two-tier reading, matching how the numbers actually behave:
  plain            -> anything with a number (broad; includes questions and asks)
  --require-mechanism -> number AND first-person AND causal//how language.
                      This is the tier that answers "number + mechanism".

Counts printed at the end are the headline stat: what share of a corpus that is
*selected for* case studies actually contains a number at all.
"""
import argparse
import re
import sys
from collections import defaultdict

COMMENT_RE = re.compile(r"^\s*\[d:(\d+)\s+r:(\d+)\s+s:(-?\d+)\]\s+([^:]+):\s*(.*)$")
THREAD_RE = re.compile(r"^=== THREAD (\S+)")
TITLE_RE = re.compile(r"^TITLE:\s*(.*)$")

# --- what counts as a number worth having ---
UNITS = (r"visitors?|visits?|pageviews?|page views?|impressions?|sessions?|clicks?|"
         r"subscribers?|followers?|leads?|users?|customers?|signups?|sign-ups?|"
         r"conversions?|sales|installs?|downloads?|calls?|replies|opens?|"
         r"keywords?|backlinks?|articles?|posts?|words?|videos?|emails?")

NUMBER_PATTERNS = [
    re.compile(r"[$£€]\s?\d[\d,]*(?:\.\d+)?\s?(?:k|m|mm|million|billion)?\b", re.I),
    re.compile(r"\b\d[\d,]*(?:\.\d+)?\s?%"),
    re.compile(r"\b\d+(?:\.\d+)?\s?x\b", re.I),
    re.compile(r"\b\d[\d,]*(?:\.\d+)?\s?(?:k|m)?\s?(?:" + UNITS + r")\b", re.I),
    re.compile(r"\b(?:mrr|arr|roas|cpa|cpc|cpm|ctr|aov|ltv|cac|rpm)\b[^.]{0,30}?\d", re.I),
    re.compile(r"\d[^.]{0,25}\b(?:mrr|arr|roas|cpa|cpc|cpm|ctr|aov|ltv|cac|rpm)\b", re.I),
    re.compile(r"\b\d[\d,]*(?:\.\d+)?\s?(?:k|m)?\s?/\s?(?:mo|month|day|week|yr|year)\b", re.I),
]

FIRST_PERSON = re.compile(r"\b(?:i|we|my|our|i've|we've|i'm|we're|i'd)\b", re.I)
MECHANISM = re.compile(
    r"\b(?:because|by |through |we did|i did|the way|what worked|worked was|"
    r"strategy|process|method|tactic|we built|i built|we started|i started|"
    r"we switched|i switched|we tested|i tested|we found|i found|reason|"
    r"so i|so we|which is why|the trick|specifically|step)\b", re.I)


def parse(path):
    out = []
    thread, title, cur = None, None, None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            m_thread = THREAD_RE.match(line)
            if m_thread:
                if cur:
                    out.append(cur)
                    cur = None
                thread, title = m_thread.group(1), None
                continue
            m_title = TITLE_RE.match(line)
            if m_title and title is None:
                title = m_title.group(1).strip()
                continue
            m = COMMENT_RE.match(line)
            if m:
                if cur:
                    out.append(cur)
                cur = {"thread": thread, "title": title, "depth": int(m.group(1)),
                       "replies": int(m.group(2)), "score": int(m.group(3)),
                       "author": m.group(4).strip(), "body": m.group(5)}
            elif cur is not None and line.strip():
                cur["body"] += " " + line.strip()
    if cur:
        out.append(cur)
    return out


def has_number(body):
    return any(p.search(body) for p in NUMBER_PATTERNS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--require-mechanism", action="store_true",
                    help="also require first-person AND causal/how language")
    ap.add_argument("--min-len", type=int, default=120,
                    help="skip bodies shorter than this (default 120)")
    ap.add_argument("--min-score", type=int, default=None)
    ap.add_argument("--max", type=int, default=50, help="how many to print")
    ap.add_argument("--chars", type=int, default=500, help="chars of body to print")
    ap.add_argument("--by-thread", action="store_true",
                    help="group output by thread instead of a flat score ranking")
    ap.add_argument("--validate", help="a string you have personally read in the corpus")
    args = ap.parse_args()

    comments = parse(args.corpus)
    if not comments:
        sys.exit("ERROR: parsed 0 comments -- the prefix format may have changed")

    threads = {c["thread"] for c in comments}
    print(f"parsed {len(comments):,} comments / {len(threads)} threads")

    if args.validate:
        needle = args.validate.lower()
        hits = sum(1 for c in comments if needle in c["body"].lower())
        print(f"VALIDATE {args.validate!r}: {hits} hits -- {'OK' if hits else 'FAILED'}")
        if not hits:
            sys.exit("ERROR: validation string not found -- parser is probably broken")

    long_enough = [c for c in comments if len(c["body"]) >= args.min_len]
    numbered = [c for c in long_enough if has_number(c["body"])]
    mech = [c for c in numbered
            if FIRST_PERSON.search(c["body"]) and MECHANISM.search(c["body"])]

    print(f"\nsubstantive (>={args.min_len} chars): {len(long_enough):,} "
          f"({len(long_enough)/len(comments):.0%} of corpus)")
    print(f"  ...of those, carrying a NUMBER:            {len(numbered):,} "
          f"({len(numbered)/max(1,len(long_enough)):.0%})")
    print(f"  ...of those, NUMBER + first-person MECHANISM: {len(mech):,} "
          f"({len(mech)/max(1,len(long_enough)):.0%} of substantive, "
          f"{len(mech)/len(comments):.0%} of all comments)")

    pool = mech if args.require_mechanism else numbered
    if args.min_score is not None:
        pool = [c for c in pool if c["score"] >= args.min_score]

    accounts = {c["author"] for c in pool}
    spread = {c["thread"] for c in pool}
    print(f"\npool: {len(pool):,} comments / {len(accounts):,} accounts / "
          f"{len(spread)} of {len(threads)} threads")

    label = "NUMBER + MECHANISM" if args.require_mechanism else "NUMBER"
    if args.by_thread:
        groups = defaultdict(list)
        for c in pool:
            groups[c["thread"]].append(c)
        print(f"\n=== {label}, grouped by thread ===")
        for tid, members in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            members.sort(key=lambda c: -c["score"])
            title = members[0]["title"] or ""
            print(f"\n--- t:{tid} ({len(members)} receipts) {title[:90]}")
            for c in members[: args.max]:
                print(f"  [s:{c['score']:>4} d:{c['depth']} r:{c['replies']}] "
                      f"{c['author']}: {c['body'][:args.chars]}")
        return

    pool.sort(key=lambda c: -c["score"])
    print(f"\n=== top {min(args.max, len(pool))} by score ({label}) ===")
    for c in pool[: args.max]:
        print(f"\n[s:{c['score']:>4} d:{c['depth']} r:{c['replies']} t:{c['thread']}] "
              f"{c['author']}: {c['body'][:args.chars]}")


if __name__ == "__main__":
    main()
