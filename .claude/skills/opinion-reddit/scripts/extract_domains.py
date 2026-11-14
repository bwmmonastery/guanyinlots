#!/usr/bin/env python3
"""Discover named domains / apps / vendors in a corpus and rank them by DISTINCT ACCOUNTS.

Built for block-list / tool-discovery runs where the deliverable is a list of named
entities the community actually points at, not a sentiment summary.

Why accounts, not mentions: NOTES 2026-07-30 established that raw mention counts rank
entities misleadingly (one loud vendor inflates its own product). Distinct-account count
is the vouch-vs-self-promo discriminator. mentions/accounts > ~3 means one voice;
near 1.0 means genuine spread.

Usage:
  extract_domains.py corpus.txt                      # auto-discover domains
  extract_domains.py corpus.txt --min-accounts 2     # only entities >1 account vouches
  extract_domains.py corpus.txt --apps               # also mine app/network names
  extract_domains.py corpus.txt --context sitescout  # print the lines mentioning it
"""
import argparse
import re
import sys
from collections import defaultdict

# Domains that are infrastructure/noise, not ad publishers worth listing.
STOPLIST = {
    "reddit.com", "www.reddit.com", "old.reddit.com", "i.redd.it", "v.redd.it",
    "imgur.com", "youtube.com", "youtu.be", "www.youtube.com", "google.com",
    "www.google.com", "docs.google.com", "support.google.com", "ads.google.com",
    "facebook.com", "www.facebook.com", "business.facebook.com", "developers.facebook.com",
    "twitter.com", "x.com", "linkedin.com", "www.linkedin.com", "github.com",
    "en.wikipedia.org", "medium.com", "news.ycombinator.com", "amazon.com",
    "example.com", "gmail.com", "apple.com", "microsoft.com", "bing.com",
    "instagram.com", "tiktok.com", "chatgpt.com", "openai.com", "archive.org",
}

DOMAIN_RE = re.compile(
    r"\b((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:com|net|org|io|co|tv|app|xyz|info|biz|club|site|online|news|me|ru|cn|in|uk|de|br|top|live|blog|games|gg))\b",
    re.I,
)

# Ad-network / SSP / exchange / vendor names worth surfacing even without a TLD.
APP_TERMS = [
    "audience network", "taboola", "outbrain", "mgid", "revcontent", "adsense",
    "adx", "admob", "unity ads", "ironsource", "applovin", "vungle", "chartboost",
    "mopub", "inmobi", "startapp", "adcolony", "fyber", "tapjoy", "digital turbine",
    "criteo", "pubmatic", "magnite", "rubicon", "openx", "sovrn", "triplelift",
    "sharethrough", "index exchange", "smaato", "verve", "liftoff", "moloco",
    "xandr", "the trade desk", "dv360", "amazon dsp", "yahoo dsp", "verizon media",
    "ias", "doubleverify", "moat", "white ops", "human security", "pixalate",
    "confiant", "geoedge", "protected media", "cheq", "clickcease", "polygraph",
    "fraudblocker", "lunio", "spider af", "adjust", "appsflyer", "kochava", "branch",
]


def parse_comments(path):
    """Yield (author, text).

    comments.txt lines look like:  `  [d:1 r:2 s:11] someuser: body text`
    (leading whitespace = reply depth, optional ` [OP]` after the name).
    selftexts.txt uses `=== SELFTEXT <id> ===` blocks with no per-line author.
    """
    author = None
    buf = []
    cmt = re.compile(r"^\s*\[d:\d+\s+r:\d+\s+s:-?\d+\]\s*([A-Za-z0-9_\-]+)(?:\s*\[OP\])?:\s?(.*)$")
    selftext_hdr = re.compile(r"^=== SELFTEXT (\S+)")
    for line in open(path, encoding="utf-8", errors="replace"):
        m = selftext_hdr.match(line)
        if m:
            if author and buf:
                yield author, " ".join(buf)
            author, buf = "selftext:" + m.group(1), []
            continue
        m = cmt.match(line)
        if m:
            if author and buf:
                yield author, " ".join(buf)
            author, buf = m.group(1), [m.group(2)]
        elif author:
            buf.append(line)
    if author and buf:
        yield author, " ".join(buf)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus")
    ap.add_argument("--min-accounts", type=int, default=1)
    ap.add_argument("--apps", action="store_true", help="also count known ad-network/vendor names")
    ap.add_argument("--context", help="print every line mentioning this entity")
    ap.add_argument("--max", type=int, default=60)
    args = ap.parse_args()

    if args.context:
        needle = args.context.lower()
        n = 0
        for line in open(args.corpus, encoding="utf-8", errors="replace"):
            if needle in line.lower():
                print(line.rstrip()[:400])
                n += 1
                if n >= 40:
                    break
        return

    mentions = defaultdict(int)
    accounts = defaultdict(set)

    for author, text in parse_comments(args.corpus):
        low = text.lower()
        found = set()
        for d in DOMAIN_RE.findall(text):
            d = d.lower().lstrip(".")
            if d in STOPLIST or d.endswith(".reddit.com"):
                continue
            found.add(d)
        if args.apps:
            for t in APP_TERMS:
                if t in low:
                    found.add(t)
        for f in found:
            mentions[f] += 1
            accounts[f].add(author)

    rows = [(m, len(accounts[k]), k) for k, m in mentions.items()]
    rows = [r for r in rows if r[1] >= args.min_accounts]
    rows.sort(key=lambda r: (-r[1], -r[0]))

    print(f"{'mentions':>8} {'accts':>6}  ratio  entity")
    for m, a, k in rows[: args.max]:
        ratio = m / a if a else 0
        flag = "  <-- one voice" if ratio >= 3 and m >= 4 else ""
        print(f"{m:>8} {a:>6}  {ratio:5.2f}  {k}{flag}")


if __name__ == "__main__":
    main()
