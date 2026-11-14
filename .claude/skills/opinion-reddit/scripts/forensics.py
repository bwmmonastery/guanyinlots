
#!/usr/bin/env python3
"""Provenance forensics over a fetched Reddit corpus (comments.txt).

Why this exists: NOTES.md has hand-rolled these four passes in at least three
separate sessions and labelled them "add to standing kit". One of those hand-rolls
shipped a silent parser bug that nearly became a report headline. They belong in a
script with a mandatory --validate.

Run this on any RECOMMENDATION-shaped topic ("who should I hire", "what tool",
"how do I get clients") BEFORE writing the report. A corpus can be topically
perfect and still be mostly vendors talking.

Passes:
  1. DOMINANCE   -- top authors by comment count: what share of the apparent
                    consensus rests on one person? (NOTES 2026-07-29: one agency
                    owner wrote 5.7% of a corpus and appeared in 18 of 48 threads)
  2. FLOODS      -- accounts with many comments but ONE depth and max_score <= 1.
                    Individually each looks like an ordinary low-score reply; in
                    aggregate it is a spam flood. (NOTES 2026-07-30: 47 comments,
                    all d:0, all s:1, all shilling one tool.)
  3. TEMPLATES   -- unsubstituted placeholder brackets ("[agency name]", "[tool]")
                    and other copy-paste tells. One grep, found real astroturf.
  4. TYPE_SCORES -- bucket every comment as promo / name-drop / question / advice
                    and compare score distributions. Converts "feels like spam"
                    into evidence.

Parser notes (inherited, do not regress): comment lines are INDENTED, so anchor on
`^\\s*\\[d:`; strip only the "[d:N r:N s:N] author:" PREFIX and keep the body.

Usage:
  python forensics.py comments.txt --validate "a string you have read"
  python forensics.py comments.txt --validate "x" --pass dominance --top 40
"""
import argparse
import io
import re
import sys
from collections import Counter, defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HEAD = re.compile(r"^\s*\[d:(\d+) r:(\d+) s:(-?\d+)\]\s*([^:]+?):\s?(.*)$")
THREAD = re.compile(r"^=== THREAD (\S+) ===")

BOTS = {"AutoModerator", "ClaudeAI-mod-bot", "RemindMeBot", "sneakpeekbot"}

# Placeholder / copy-paste tells. Deliberately narrow to avoid false positives on
# ordinary bracketed asides.
TEMPLATE_PATS = [
    re.compile(r"\[(?:agency|company|tool|product|client|niche|industry|name|"
               r"your\s+\w+|insert[^\]]*)\s*(?:name|here)?\]", re.I),
    re.compile(r"\{\{[^}]+\}\}"),
    re.compile(r"\bas an ai language model\b", re.I),
    re.compile(r"\bhere'?s? (?:a |the )?(?:quick )?breakdown\b.{0,40}\bstep 1\b", re.I),
]

PROMO = re.compile(
    r"\b(?:dm me|dms? open|shoot me a (?:dm|message)|happy to (?:help|share|chat|hop)|"
    r"link in (?:bio|profile)|check out my|i built|i made|we built|we help|i help|"
    r"my agency|my company|my tool|our tool|our platform|our agency|feel free to reach|"
    r"book a call|free audit|free trial|reach out to me)\b", re.I)
NAMEDROP = re.compile(
    r"\b(?:apollo|clay|instantly|smartlead|lemlist|hubspot|salesforce|zoominfo|"
    r"lusha|snov|hunter\.io|maildoso|sales navigator|upwork|fiverr|clutch|"
    r"pipedrive|outreach\.io|reply\.io|woodpecker)\b", re.I)
QUESTION = re.compile(r"\?\s*$")
NUMERIC = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|percent|k\b|emails?|leads?|clients?|"
                     r"calls?|meetings?|replies|days?|weeks?|months?|years?)\b|[$£€]\s?\d")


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
                   "score": int(m.group(3)), "author": author, "body": m.group(5),
                   "op": "[OP]" in m.group(4)}
        elif cur is not None:
            cur["body"] += " " + line.strip()
    if cur:
        comments.append(cur)
    return comments


def dominance(cs, top, by_threads=False):
    """Rank accounts by comment count, or by THREAD SPREAD with --by-threads.

    These find different things. Count-ranking surfaces OPs working their own
    AMA/clinic thread (thrds=1, high count) -- that is normal and healthy.
    Thread-spread ranking surfaces the account that turns up everywhere, which is
    the vendor/self-promo signature. Always look at both.
    """
    n = len(cs)
    by = defaultdict(list)
    for c in cs:
        if c["author"] not in BOTS and c["author"] != "[deleted]":
            by[c["author"]].append(c)
    key = ((lambda kv: (-len({c["thread"] for c in kv[1]}), -len(kv[1])))
           if by_threads else (lambda kv: -len(kv[1])))
    label = "THREAD SPREAD" if by_threads else "comment count"
    print(f"--- DOMINANCE by {label}: top {top} accounts of {len(by):,} ---")
    print(f"{'account':28} {'cmts':>5} {'%corp':>6} {'thrds':>6} {'maxs':>5} "
          f"{'meds':>5} depths")
    ranked = sorted(by.items(), key=key)[:top]
    for a, cl in ranked:
        scores = sorted(c["score"] for c in cl)
        med = scores[len(scores) // 2]
        ths = len({c["thread"] for c in cl})
        deps = ",".join(str(d) for d in sorted({c["depth"] for c in cl})[:6])
        print(f"{a[:28]:28} {len(cl):5d} {100*len(cl)/n:5.2f}% {ths:6d} "
              f"{max(scores):5d} {med:5d} {deps}")
    tot = sum(len(cl) for _, cl in ranked)
    print(f"\ntop {top} accounts = {tot} comments = {100*tot/n:.1f}% of corpus\n")


def floods(cs, min_comments):
    by = defaultdict(list)
    for c in cs:
        if c["author"] not in BOTS and c["author"] != "[deleted]":
            by[c["author"]].append(c)
    print(f"--- FLOODS: >={min_comments} comments, single depth, max_score <= 1 ---")
    found = 0
    for a, cl in sorted(by.items(), key=lambda kv: -len(kv[1])):
        if len(cl) < min_comments:
            continue
        depths = {c["depth"] for c in cl}
        mx = max(c["score"] for c in cl)
        if len(depths) == 1 and mx <= 1:
            found += 1
            ths = len({c["thread"] for c in cl})
            print(f"  {a}: {len(cl)} comments, {ths} thread(s), all d:{depths.pop()}, "
                  f"max_score {mx}")
            print(f"    sample: {cl[0]['body'][:160]}")
    print(f"  ({found} flood signature(s))\n")


def templates(cs):
    print("--- TEMPLATES: unsubstituted placeholders / copy-paste tells ---")
    hits = 0
    for c in cs:
        for p in TEMPLATE_PATS:
            m = p.search(c["body"])
            if m:
                hits += 1
                print(f"  [s:{c['score']} d:{c['depth']}] {c['author']}: "
                      f"...{c['body'][max(0,m.start()-70):m.end()+70]}...")
                break
    print(f"  ({hits} hit(s))\n")


def type_scores(cs):
    buckets = defaultdict(list)
    for c in cs:
        b = c["body"]
        if PROMO.search(b):
            k = "promo"
        elif QUESTION.search(b.strip()) and len(b) < 300:
            k = "question"
        elif NAMEDROP.search(b):
            k = "tool_namedrop"
        elif NUMERIC.search(b):
            k = "has_numbers"
        else:
            k = "other"
        buckets[k].append(c["score"])
    print("--- TYPE_SCORES: score distribution by comment type ---")
    print(f"{'type':16} {'n':>5} {'mean':>7} {'median':>7} {'max':>6} {'<=2':>9} {'>=10':>7}")
    for k, ss in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        ss = sorted(ss)
        med = ss[len(ss) // 2]
        le2 = sum(1 for s in ss if s <= 2)
        ge10 = sum(1 for s in ss if s >= 10)
        print(f"{k:16} {len(ss):5d} {sum(ss)/len(ss):7.2f} {med:7d} {max(ss):6d} "
              f"{le2:4d} ({100*le2/len(ss):3.0f}%) {ge10:7d}")
    print()


def entities(cs, names, min_mentions):
    """Trust-rank named entities (tools, vendors, agencies) by SPREAD, not volume.

    A name with 20 mentions from 1 account is a campaign. A name with 6 mentions
    from 6 accounts in 5 threads is a real recommendation. Volume alone cannot
    tell them apart, which is how astroturf gets laundered into "top tools".

    Columns: mentions, accounts, threads, acct_ratio (accounts/mentions -- 1.0 is
    healthy, <0.4 is suspicious), mean/max score, and a FLAG.
    """
    rows = []
    for name in names:
        pat = re.compile(r"\b" + re.escape(name.lower()) + r"\b")
        hit = [c for c in cs if pat.search(c["body"].lower())]
        if len(hit) < min_mentions:
            continue
        accts = {c["author"] for c in hit}
        ths = {c["thread"] for c in hit}
        scores = [c["score"] for c in hit]
        ratio = len(accts) / len(hit)
        flag = ""
        if len(accts) == 1:
            flag = "SINGLE-ACCOUNT"
        elif ratio < 0.5:
            flag = "low-spread"
        elif len(ths) == 1:
            flag = "one-thread"
        if max(scores) <= 1 and len(hit) >= 3:
            flag = (flag + " all-score-1").strip()
        rows.append((len(accts), len(hit), len(ths), ratio,
                     sum(scores) / len(scores), max(scores), name, flag))
    print(f"--- ENTITY TRUST: {len(rows)} names with >={min_mentions} mentions "
          f"(ranked by distinct accounts) ---")
    print(f"{'name':22} {'ment':>5} {'acct':>5} {'thr':>4} {'a/m':>5} "
          f"{'mean_s':>7} {'max_s':>6}  flag")
    for accts, ment, ths, ratio, mean, mx, name, flag in sorted(rows, reverse=True):
        print(f"{name[:22]:22} {ment:5d} {accts:5d} {ths:4d} {ratio:5.2f} "
              f"{mean:7.2f} {mx:6d}  {flag}")
    print()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--validate", required=True,
                    help="a string you have PERSONALLY READ in the corpus")
    ap.add_argument("--pass", dest="which", default="all",
                    choices=["all", "dominance", "floods", "templates", "types",
                             "entities"])
    ap.add_argument("--entities", nargs="*", default=[],
                    help="entity/tool/vendor names to trust-rank by account spread")
    ap.add_argument("--min-mentions", type=int, default=2)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--min-flood", type=int, default=8)
    ap.add_argument("--by-threads", action="store_true",
                    help="rank dominance by thread spread (vendor signature) "
                         "instead of raw comment count (OP-in-own-thread)")
    a = ap.parse_args()

    cs = parse(a.corpus)
    text = "\n".join(c["body"] for c in cs).lower()
    print(f"parsed {len(cs):,} comments / "
          f"{len({c['author'] for c in cs}):,} accounts / "
          f"{len({c['thread'] for c in cs})} threads")
    n = text.count(a.validate.lower())
    print(f"VALIDATE {a.validate!r}: {n} hits -- "
          f"{'OK' if n else 'FAILED, PARSER IS BROKEN'}\n")
    if not n:
        sys.exit(1)

    if a.which in ("all", "dominance"):
        dominance(cs, a.top, a.by_threads)
    if a.which in ("all", "floods"):
        floods(cs, a.min_flood)
    if a.which in ("all", "templates"):
        templates(cs)
    if a.which in ("all", "types"):
        type_scores(cs)
    if a.which == "entities" or (a.which == "all" and a.entities):
        if not a.entities:
            print("--pass entities requires --entities NAME [NAME ...]")
            sys.exit(2)
        entities(cs, a.entities, a.min_mentions)


if __name__ == "__main__":
    main()
