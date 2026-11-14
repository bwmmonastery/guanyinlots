#!/usr/bin/env python3
"""Cluster-count a fetched Reddit corpus: how many distinct PEOPLE and how many
distinct THREADS bring up each idea.

Why this exists (NOTES.md, 2026-07-30): `count_terms.py` counts one literal at a
time, so a synonym family ("walk" / "walking" / "walks" / "go for a walk") is
reported as four separate rows and the distinct-account figures cannot be added
(the same person says several of them). For any "what do people ALWAYS recommend"
question the honest metrics are:

  * distinct ACCOUNTS mentioning the cluster  -> how many people, not how loud
  * distinct THREADS mentioning the cluster   -> "always comes up" is literally
    "appears in N of the corpus's M threads"

THREAD SPREAD IS THE HEADLINE METRIC. A term with 900 hits inside 3 threads is a
niche obsession; a term in 70 of 88 threads is community doctrine.

Parser notes (inherited from count_terms.py, do not regress):
  * comment lines are INDENTED, so anchor on `^\\s*\\[d:` -- a bare `^\\[d:`
    matches only depth-0 lines and silently deletes their bodies.
  * strip only the "[d:N r:N s:N] author:" PREFIX; keep the body text.
  * always pass --validate <a string you have personally read in the file>.

Usage:
  # clusters from a JSON file: {"walking": ["walk", "walking", "walks"], ...}
  python count_clusters.py comments.txt --clusters clusters.json --validate "smart but stuck"

  # ad-hoc: one cluster per --group, first token is the label
  python count_clusters.py comments.txt --group walking walk walking walks \\
      --group lifting lifting weightlifting "lift weights" --validate "some string"

  # split each cluster's mentions by score band to separate advocacy from complaint
  python count_clusters.py comments.txt --clusters clusters.json --scores --validate "x"
"""
import argparse
import io
import json
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

HEAD = re.compile(r"^\s*\[d:(\d+) r:(\d+) s:(-?\d+)\]\s*([^:]+?):\s?(.*)$")
THREAD = re.compile(r"^=== THREAD (\S+) ===")


def parse(path):
    """Yield dicts: thread, author, score, depth, replies, body (multi-line joined)."""
    comments = []
    cur = None
    thread = "?"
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


def build(terms):
    """One regex per cluster, \\b-bounded, longest-first so overlaps don't matter."""
    parts = sorted((re.escape(t.lower()) for t in terms), key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--clusters", help="JSON file: {label: [term, ...], ...}")
    ap.add_argument("--group", nargs="+", action="append", default=[],
                    help="label followed by its terms; repeatable")
    ap.add_argument("--validate", help="a string you have personally read in the corpus")
    ap.add_argument("--scores", action="store_true",
                    help="also print score bands of mentioning comments")
    ap.add_argument("--sort", choices=["threads", "accounts", "hits"], default="threads")
    a = ap.parse_args()

    clusters = {}
    if a.clusters:
        clusters.update(json.load(open(a.clusters, encoding="utf-8")))
    for g in a.group:
        clusters[g[0]] = g[1:] or [g[0]]
    if not clusters:
        sys.exit("no clusters given (--clusters or --group)")

    cs = parse(a.corpus)
    n_threads = len({c["thread"] for c in cs})
    n_accts = len({c["author"] for c in cs})
    print(f"parsed {len(cs):,} comments / {n_accts:,} accounts / {n_threads} threads\n")

    if a.validate:
        blob = "\n".join(c["body"] for c in cs).lower()
        n = blob.count(a.validate.lower())
        print(f"VALIDATE {a.validate!r}: {n} hits -- "
              f"{'OK' if n else 'FAILED, PARSER IS BROKEN'}\n")
        if not n:
            sys.exit(1)

    rows = []
    for label, terms in clusters.items():
        pat = build(terms)
        hits = 0
        accts, threads, scores = set(), set(), []
        for c in cs:
            found = pat.findall(c["body"].lower())
            if found:
                hits += len(found)
                accts.add(c["author"])
                threads.add(c["thread"])
                scores.append(c["score"])
        rows.append({"label": label, "hits": hits, "accts": len(accts),
                     "threads": len(threads), "scores": scores})

    key = {"threads": lambda r: (r["threads"], r["accts"]),
           "accounts": lambda r: (r["accts"], r["threads"]),
           "hits": lambda r: (r["hits"], r["accts"])}[a.sort]
    rows.sort(key=key, reverse=True)

    hdr = f"{'threads':>8} {'/tot':>5}  {'accounts':>8}  {'hits':>6}"
    if a.scores:
        hdr += f"  {'mean_s':>7} {'max_s':>6} {'<=2':>9}"
    print(hdr + "  cluster")
    for r in rows:
        line = (f"{r['threads']:>8} {r['threads']*100//n_threads:>4}%  "
                f"{r['accts']:>8}  {r['hits']:>6}")
        if a.scores:
            s = r["scores"]
            if s:
                lo = sum(1 for x in s if x <= 2)
                line += (f"  {sum(s)/len(s):>7.1f} {max(s):>6} "
                         f"{lo}/{len(s):<7}")
            else:
                line += f"  {'-':>7} {'-':>6} {'-':>9}"
        print(line + f"  {r['label']}")


if __name__ == "__main__":
    main()
