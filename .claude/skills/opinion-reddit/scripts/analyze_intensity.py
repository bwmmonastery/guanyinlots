#!/usr/bin/env python3
"""Rank threads (and surface hot comments) by genuine ARGUMENT INTENSITY from a
comments.txt produced by fetch_reddit_comments.py.

Thread Shape distinguishes broad-but-shallow "reaction pool" list threads (people
drop an item and leave) from real debate (deep reply chains, downvote dogpiles,
[controversial] markers, polarized scores). This script quantifies that so
"which items are people most INTENSE about" is measured, not eyeballed.

Intensity signals per thread:
  max_r        highest direct-reply count on any single comment (argument magnet)
  n_deep       comments at depth >= 3 (sustained back-and-forth)
  n_contro     [controversial] comments (split up/down votes = live fault line)
  n_neg        comments with negative score (rejection)
  min_s        most-downvoted score (dogpile depth)
  reply_rate   1 - (zero-reply leaves / comments)  (low = reaction pool)

Composite = max_r + 2*n_contro + n_deep + n_neg  (interpretable, argument-weighted)

Usage:
  python analyze_intensity.py <comments.txt> [--top N] [--hot N]
"""
import re, sys, argparse

CMT = re.compile(r'\[d:(\d+)\s+r:(\d+)\s+s:(-?\d+)\]\s+(.*)', re.S)

def parse(path):
    threads = []
    cur = None
    title = None
    pending_title = False
    with open(path, encoding='utf-8') as f:
        for line in f:
            s = line.rstrip('\n')
            if s.startswith('=== THREAD'):
                if cur is not None:
                    cur['title'] = title or cur['id']
                    threads.append(cur)
                tid = s.replace('===', '').replace('THREAD', '').strip()
                cur = {'id': tid, 'comments': []}
                title = None
                continue
            if cur is None:
                continue
            if s.strip().startswith('TITLE:'):
                title = s.split('TITLE:', 1)[1].strip()
                continue
            m = CMT.search(s)
            if not m:
                continue
            d, r, sc, rest = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
            contro = '[controversial]' in rest
            # author = token up to first ':' or '[' after the bracket
            author = rest.split(':', 1)[0]
            author = author.replace('[controversial]', '').replace('[OP]', '').strip()
            text = rest.split(':', 1)[1].strip() if ':' in rest else ''
            cur['comments'].append({'d': d, 'r': r, 's': sc, 'contro': contro,
                                    'author': author, 'text': text})
    if cur is not None:
        cur['title'] = title or cur['id']
        threads.append(cur)
    return threads

def score_thread(t):
    cs = t['comments']
    n = len(cs)
    if n == 0:
        return None
    max_r = max((c['r'] for c in cs), default=0)
    n_deep = sum(1 for c in cs if c['d'] >= 3)
    n_contro = sum(1 for c in cs if c['contro'])
    n_neg = sum(1 for c in cs if c['s'] < 0)
    min_s = min((c['s'] for c in cs), default=0)
    max_s = max((c['s'] for c in cs), default=0)
    leaves = sum(1 for c in cs if c['r'] == 0)
    reply_rate = 1 - leaves / n
    composite = max_r + 2 * n_contro + n_deep + n_neg
    return dict(n=n, max_r=max_r, n_deep=n_deep, n_contro=n_contro, n_neg=n_neg,
                min_s=min_s, max_s=max_s, reply_rate=reply_rate, composite=composite)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--top', type=int, default=12)
    ap.add_argument('--hot', type=int, default=15, help='N hottest single comments')
    a = ap.parse_args()
    threads = parse(a.path)
    rows = []
    for t in threads:
        sc = score_thread(t)
        if sc:
            rows.append((t, sc))
    rows.sort(key=lambda x: x[1]['composite'], reverse=True)

    print(f"\n=== THREAD INTENSITY RANKING ({len(rows)} threads) ===")
    print(f"{'comp':>4} {'n':>3} {'maxR':>4} {'deep':>4} {'ctrl':>4} {'neg':>3} "
          f"{'minS':>5} {'rply%':>5}  title")
    for t, sc in rows[:a.top]:
        print(f"{sc['composite']:>4} {sc['n']:>3} {sc['max_r']:>4} {sc['n_deep']:>4} "
              f"{sc['n_contro']:>4} {sc['n_neg']:>3} {sc['min_s']:>5} "
              f"{sc['reply_rate']*100:>4.0f}%  [{t['id']}] {t['title'][:60]}")

    # hottest individual comments across corpus: by reply count, then by |score|
    allc = []
    for t in threads:
        for c in t['comments']:
            allc.append((t, c))
    print(f"\n=== HOTTEST COMMENTS (most direct replies = argument magnets) ===")
    for t, c in sorted(allc, key=lambda x: (x[1]['r'], abs(x[1]['s'])), reverse=True)[:a.hot]:
        tag = ' [contro]' if c['contro'] else ''
        print(f"  r:{c['r']:>2} s:{c['s']:>4}{tag}  u/{c['author']} [{t['id']}]: {c['text'][:90]}")

    print(f"\n=== MOST DOWNVOTED (rejection / dogpile) ===")
    for t, c in sorted(allc, key=lambda x: x[1]['s'])[:a.hot]:
        if c['s'] >= 0:
            break
        tag = ' [contro]' if c['contro'] else ''
        print(f"  s:{c['s']:>4} r:{c['r']:>2}{tag}  u/{c['author']} [{t['id']}]: {c['text'][:90]}")

if __name__ == '__main__':
    main()
