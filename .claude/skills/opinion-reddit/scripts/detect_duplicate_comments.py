#!/usr/bin/env python3
"""Cross-account near-duplicate detection over a fetched Reddit corpus.

Why this exists (NOTES.md 2026-07-30, emerging-leadgen run): the cheapest reliable
astroturf tell is not score, depth, or account age -- it is the SAME TEXT appearing
under DIFFERENT usernames. Normalise each comment, bucket by a prefix, and flag any
bucket whose members have >1 distinct author.

It also flags two participation shapes that the fetch script's TOP VOICES block
hints at but does not name:

  * FLOOD   -- one account, many comments, all one depth, max_score <= 2
               (the 2026-07-30 Meta run: 47 near-identical tool plugs from one acct)
  * TEMPLATE-- N accounts opening with the same rhetorical frame
               (the 2026-07-30 content-marketing run: "gurus are recycled, follow
                operators who post real numbers, <product name>")

Known false positive: quote-replies (lines starting ">") land in the same bucket as
the quoted comment. Eyeball every hit -- this tool nominates, it does not convict.

Usage:
  python detect_duplicate_comments.py comments.txt
  python detect_duplicate_comments.py comments.txt --prefix 90 --min-len 40
  python detect_duplicate_comments.py comments.txt --flood-min 15
"""
import argparse
import io
import re
import sys
from collections import defaultdict

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HEAD = re.compile(r"^\s*\[d:(\d+) r:(\d+) s:(-?\d+)\]\s*([^:]+?):\s?(.*)$")
THREAD = re.compile(r"^=== THREAD (\S+) ===")
PUNCT = re.compile(r"[^a-z0-9 ]+")
WS = re.compile(r"\s+")


def parse(path):
    """Yield dicts: thread, author, score, depth, replies, body."""
    comments, cur, thread = [], None, None
    for line in open(path, encoding="utf-8"):
        m_t = THREAD.match(line)
        if m_t:
            if cur:
                comments.append(cur)
                cur = None
            thread = m_t.group(1)
            continue
        m = HEAD.match(line)
        if m:
            if cur:
                comments.append(cur)
            author = m.group(4).replace("[OP]", "").replace("[controversial]", "").strip()
            cur = {
                "thread": thread,
                "depth": int(m.group(1)),
                "replies": int(m.group(2)),
                "score": int(m.group(3)),
                "author": author,
                "body": m.group(5),
            }
        elif cur is not None:
            cur["body"] += " " + line.strip()
    if cur:
        comments.append(cur)
    return comments


def normalise(text):
    # Punctuation becomes a SPACE, not nothing. Deleting it fused words across
    # run-on formatting ("desire.....Primal" -> "desireprimal"), which silently
    # broke both the prefix key and token comparison for exactly the reposted
    # lists this tool exists to catch. (NOTES 2026-07-30, booklist run.)
    norm = WS.sub(" ", PUNCT.sub(" ", text.lower())).strip()
    # Drop leading list enumeration ("1 ", "01 ") so a RENUMBERED copy still
    # aligns on the same prefix key.
    return re.sub(r"^\d{1,2} ", "", norm)


def tokenset_key(norm, n=15):
    """Order-independent signature: the n longest distinct tokens, sorted.

    Why (NOTES 2026-07-30, booklist run): prefix bucketing misses the same LIST
    reposted with different numbering/formatting, because the key is anchored at
    the start. Two accounts posted an identical book list as "1) **Playing to
    win**" and "Playing to win -....."; only this pass caught it. Looser than the
    prefix pass by design -- expect more noise, eyeball every hit.
    """
    tokens = {t for t in norm.split() if len(t) > 4}
    if len(tokens) < n:
        return None
    return " ".join(sorted(tokens, key=lambda t: (-len(t), t))[:n])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--prefix", type=int, default=90,
                    help="chars of normalised text used as the bucket key (default 90)")
    ap.add_argument("--min-len", type=int, default=40,
                    help="skip comments shorter than this after normalising (default 40)")
    ap.add_argument("--flood-min", type=int, default=12,
                    help="min comments from one account in one thread to flag a flood")
    a = ap.parse_args()

    cs = parse(a.corpus)
    threads = len({c["thread"] for c in cs})
    print(f"parsed {len(cs):,} comments / "
          f"{len({c['author'] for c in cs}):,} accounts / {threads} threads\n")

    # --- 1. cross-account near-duplicates -------------------------------------
    buckets = defaultdict(list)
    for c in cs:
        norm = normalise(c["body"])
        if len(norm) < a.min_len:
            continue
        buckets[norm[: a.prefix]].append(c)

    hits = [(k, v) for k, v in buckets.items()
            if len({c["author"] for c in v}) > 1]
    reported = set()

    def show(group):
        authors = sorted({c["author"] for c in group})
        print(f"\n  [{len(group)} comments / {len(authors)} accounts] {authors}")
        for c in group[:4]:
            flag = " <-- quote-reply?" if c["body"].lstrip().startswith(">") else ""
            op = " [OP]" if c.get("is_op") else ""
            print(f"    r/{c['thread']} s:{c['score']:>4} {c['author']}{op}: "
                  f"{c['body'][:150]}{flag}")

    print(f"--- CROSS-ACCOUNT NEAR-DUPLICATES (prefix): {len(hits)} bucket(s) ---")
    if not hits:
        print("  (none)")
    for key, group in sorted(hits, key=lambda kv: -len(kv[1])):
        reported.add(frozenset((c["author"], c["thread"], c["score"]) for c in group))
        show(group)

    # --- 1b. order-independent pass: catches renumbered/reordered copies -------
    tbuckets = defaultdict(list)
    for c in cs:
        norm = normalise(c["body"])
        if len(norm) < a.min_len:
            continue
        tkey = tokenset_key(norm)
        if tkey:
            tbuckets[tkey].append(c)

    thits = [(k, v) for k, v in tbuckets.items()
             if len({c["author"] for c in v}) > 1
             and frozenset((c["author"], c["thread"], c["score"]) for c in v)
             not in reported]
    print(f"\n--- CROSS-ACCOUNT NEAR-DUPLICATES (order-independent): "
          f"{len(thits)} additional bucket(s) ---")
    if not thits:
        print("  (none)")
    for key, group in sorted(thits, key=lambda kv: -len(kv[1])):
        show(group)

    # --- 2. single-account floods ---------------------------------------------
    per = defaultdict(list)
    for c in cs:
        per[(c["thread"], c["author"])].append(c)

    floods = []
    for (thread, author), group in per.items():
        if len(group) < a.flood_min:
            continue
        depths = {c["depth"] for c in group}
        top = max(c["score"] for c in group)
        floods.append((len(group), thread, author, sorted(depths), top))

    print(f"\n--- SINGLE-ACCOUNT FLOODS (>={a.flood_min} comments in one thread) ---")
    if not floods:
        print("  (none)")
    for n, thread, author, depths, top in sorted(floods, reverse=True):
        # the spam signature: many comments, one or two depths, nothing upvoted
        sig = "  <-- SPAM/PLUG SHAPE" if len(depths) <= 2 and top <= 2 else ""
        print(f"  {n:>4} comments  r/{thread:<9} {author:<26} "
              f"depths:{depths} max_score:{top}{sig}")


if __name__ == "__main__":
    main()
