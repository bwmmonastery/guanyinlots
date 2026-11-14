#!/usr/bin/env python3
"""Pull out the comments that carry QUANTIFIED claims, and cross-tabulate them.

Why this exists (NOTES.md 2026-07-30): a corpus can argue for years without
resolving because nobody normalises their results by the variable that matters
(deal size, team size, timeframe). The numbers ARE in the corpus -- scattered
across different comments and never joined. This script joins them.

Two modes:

  --pair A B   Keep only comments containing BOTH a pattern-A match and a
               pattern-B match, and print them with both extracted values.
               e.g. --pair rate money  ->  "2% reply rate ... $15k deals"
               This is the cross-tab the community never built.

  --has A      Just dump every comment matching pattern A, with score/author,
               sorted by score. Use to audit whether a claim type exists at all.

Built-in pattern names (use with --pair / --has):
  rate     percentages and rate words (reply rate, close rate, 3%, 1 in 30)
  money    $ / £ / € figures, k/m suffixes, "per month", MRR/ARR
  volume   counts of emails/calls/contacts/leads/clients
  time     hours/days/weeks/months/years, "per day", "a week"
  ratio    "X out of Y", "1 in N", "N:1"

Anything else is treated as a raw regex, so you can pass your own.

Parser is shared with count_terms/forensics: anchors on `^\\s*\\[d:` (INDENTED
comments included) and strips only the "[d:N r:N s:N] author:" prefix.
Always pass --validate <a string you have personally read>.

Usage:
  python extract_claims.py comments.txt --validate "x" --pair rate money
  python extract_claims.py comments.txt --validate "x" --has time --max 40
"""
import argparse
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HEAD = re.compile(r"^\s*\[d:(\d+) r:(\d+) s:(-?\d+)\]\s*([^:]+?):\s?(.*)$")
THREAD = re.compile(r"^=== THREAD (\S+) ===")

PATTERNS = {
    "rate": re.compile(
        r"\b\d+(?:\.\d+)?\s?(?:%|percent)|"
        r"\b(?:reply|response|open|click|close|conversion|connect|bounce|show|win)\s"
        r"rates?\s*(?:of|was|is|at|around|~)?\s*\d+(?:\.\d+)?", re.I),
    "money": re.compile(
        r"[$£€]\s?\d[\d,]*(?:\.\d+)?\s?[kKmM]?\b|"
        r"\b\d[\d,]*\s?[kK]\s?(?:/|per\s)?(?:mo\b|month|yr\b|year|mrr|arr)|"
        r"\b(?:mrr|arr)\b|\b\d[\d,]*\s?(?:dollars|pounds|euros)\b", re.I),
    "volume": re.compile(
        r"\b\d[\d,]*\s?[kK]?\s?(?:emails?|dials?|calls?|contacts?|leads?|"
        r"prospects?|clients?|meetings?|replies|sends?|domains?|inboxes)\b", re.I),
    "time": re.compile(
        r"\b\d+\s?(?:hours?|hrs?|days?|weeks?|months?|years?)\b|"
        r"\bper\s(?:day|week|month|hour)\b|\ban?\s(?:hour|day|week)\b", re.I),
    "ratio": re.compile(
        r"\b\d[\d,]*\s?(?:out of|of)\s?\d[\d,]*\b|\b1\s?in\s?\d+\b|\b\d+\s?:\s?\d+\b",
        re.I),
}


def parse(path):
    comments, cur, thread = [], None, "?"
    for line in open(path, encoding="utf-8"):
        tm = THREAD.match(line)
        if tm:
            if cur:
                comments.append(cur)
                cur = None
            thread = tm.group(1)
            continue
        m = HEAD.match(line)
        if m:
            if cur:
                comments.append(cur)
            author = m.group(4).replace("[OP]", "").replace("[controversial]", "").strip()
            cur = {"thread": thread, "depth": int(m.group(1)), "replies": int(m.group(2)),
                   "score": int(m.group(3)), "author": author, "body": m.group(5)}
        elif cur is not None:
            cur["body"] += " " + line.strip()
    if cur:
        comments.append(cur)
    return comments


def get(name):
    return PATTERNS.get(name) or re.compile(name, re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--validate", required=True)
    ap.add_argument("--pair", nargs=2, metavar=("A", "B"))
    ap.add_argument("--has")
    ap.add_argument("--max", type=int, default=60)
    ap.add_argument("--chars", type=int, default=300)
    a = ap.parse_args()

    cs = parse(a.corpus)
    text = "\n".join(c["body"] for c in cs).lower()
    print(f"parsed {len(cs):,} comments / {len({c['author'] for c in cs}):,} accounts")
    n = text.count(a.validate.lower())
    print(f"VALIDATE {a.validate!r}: {n} hits -- "
          f"{'OK' if n else 'FAILED, PARSER IS BROKEN'}\n")
    if not n:
        sys.exit(1)

    if a.pair:
        pa, pb = get(a.pair[0]), get(a.pair[1])
        hits = []
        for c in cs:
            ma, mb = pa.findall(c["body"]), pb.findall(c["body"])
            if ma and mb:
                hits.append((c, ma, mb))
        print(f"--- {len(hits)} comments contain BOTH {a.pair[0]!r} and {a.pair[1]!r} "
              f"({len({c['author'] for c, _, _ in hits})} accounts, "
              f"{100*len(hits)/len(cs):.1f}% of corpus) ---\n")
        for c, ma, mb in sorted(hits, key=lambda x: -x[0]["score"])[: a.max]:
            av = ", ".join(str(x).strip() for x in ma[:5] if str(x).strip())
            bv = ", ".join(str(x).strip() for x in mb[:5] if str(x).strip())
            print(f"[s:{c['score']:>4} d:{c['depth']} t:{c['thread']}] {c['author']}")
            print(f"   {a.pair[0].upper()}: {av}")
            print(f"   {a.pair[1].upper()}: {bv}")
            print(f"   {c['body'][: a.chars]}\n")

    if a.has:
        p = get(a.has)
        hits = [c for c in cs if p.search(c["body"])]
        print(f"--- {len(hits)} comments match {a.has!r} "
              f"({len({c['author'] for c in hits})} accounts, "
              f"{100*len(hits)/len(cs):.1f}% of corpus) ---\n")
        for c in sorted(hits, key=lambda x: -x["score"])[: a.max]:
            print(f"[s:{c['score']:>4} t:{c['thread']}] {c['author']}: "
                  f"{c['body'][: a.chars]}\n")


if __name__ == "__main__":
    main()
