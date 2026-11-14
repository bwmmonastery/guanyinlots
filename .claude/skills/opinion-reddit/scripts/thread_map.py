#!/usr/bin/env python3
"""Map a comments corpus into threads and a chunked read plan.

Replaces the hand-typed `grep -n "^=== THREAD"` offset map that NOTES.md shows
being rebuilt from scratch in ~15 separate sessions across the HN and Reddit
skills. Same file, same idiom, retyped every run — so it lives here now.

It does the part the grep never did: sizing the chunks. NOTES.md 2026-07-30
records the failure mode — "Reddit's 340-400-line budget did NOT hold here;
these lines average ~126 chars but the TOP VOICES blocks inflate them, 150-180
was the safe chunk." Line counts are a bad proxy for the 25K-token Read cap
because line length swings by 3x between corpora and between threads. This
plans by CHARACTERS and emits the line ranges that fit.

Usage:
    python3 thread_map.py condensed.txt
    python3 thread_map.py condensed.txt --budget 40000       # tighter chunks
    python3 thread_map.py condensed.txt --skip 3,7,12        # already covered
    python3 thread_map.py condensed.txt --min-comments 5     # hide stubs

Output is two tables: THREADS (what is in the file and where) and READ PLAN
(offset/limit pairs to paste straight into Read). Works on both skills'
comments.txt and on condensed output — HN `[d:N r:N]` and Reddit
`[d:N r:N s:N]` comment lines are both recognised.
"""
import argparse
import io
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

THREAD_RE = re.compile(r"^=== THREAD (\w+) ===")
# HN has no score, Reddit does; s: group stays optional so one parser covers both.
COMMENT_RE = re.compile(r"^\s*\[d:(\d+) r:(\d+)(?: s:(-?\d+))?\]")
FIELD_RE = re.compile(r"^([A-Za-z][A-Za-z_ ]{2,20}):\s*(.+)$")
LEAD_INT_RE = re.compile(r"-?\d+")

# Read tops out near 25K tokens. At the ~3.6 chars/token these corpora average,
# that is ~90K chars; 55K is the default so a fat thread cannot blow the cap.
DEFAULT_BUDGET = 55_000
HEADER_SCAN_LINES = 15


class Thread:
    __slots__ = ("tid", "start", "end", "chars", "comments", "title", "sub",
                 "score", "total")

    def __init__(self, tid, start):
        self.tid = tid
        self.start = start          # 1-based line number of the === THREAD line
        self.end = start
        self.chars = 0
        self.comments = 0           # comment lines actually present in this file
        self.title = ""
        self.sub = ""
        self.score = None           # Reddit only; HN headers carry no score
        self.total = None           # COMMENTS: header = count before condensing

    @property
    def lines(self):
        return self.end - self.start + 1


def parse(path):
    """Return (threads, preamble_lines, total_lines). One pass, no file slurp."""
    threads = []
    cur = None
    preamble = 0
    n = 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for n, line in enumerate(fh, 1):
            m = THREAD_RE.match(line)
            if m:
                if cur:
                    cur.end = n - 1
                cur = Thread(m.group(1), n)
                threads.append(cur)
                continue
            if cur is None:
                preamble = n
                continue
            cur.end = n
            cur.chars += len(line)
            if COMMENT_RE.match(line):
                cur.comments += 1
            elif n - cur.start < HEADER_SCAN_LINES:
                # Header region. SCORE/COMMENTS come from here rather than from a
                # threads.tsv join — NOTES.md shows that join being hand-rolled
                # with awk every run, and the corpus already carries both.
                f = FIELD_RE.match(line.strip())
                if not f:
                    continue
                key, val = f.group(1).strip().lower(), f.group(2).strip()
                if key == "title" and not cur.title:
                    cur.title = val
                elif key in ("subreddit", "sub") and not cur.sub:
                    cur.sub = val
                elif key == "score" and cur.score is None:
                    # "203 (upvote_ratio: 0.92)" -> 203
                    m2 = LEAD_INT_RE.match(val)
                    if m2:
                        cur.score = int(m2.group())
                elif key == "comments" and cur.total is None:
                    m2 = LEAD_INT_RE.match(val)
                    if m2:
                        cur.total = int(m2.group())
    if cur:
        cur.end = max(cur.end, n)
    return threads, preamble, n


def plan(threads, budget):
    """Group consecutive threads into <=budget char chunks. Split fat threads."""
    chunks = []          # (offset, limit, label)
    run = []
    run_chars = 0

    def flush():
        nonlocal run, run_chars
        if run:
            first, last = run[0], run[-1]
            label = f"thread {first.tid}" if len(run) == 1 else \
                    f"threads {first.tid}..{last.tid} ({len(run)})"
            chunks.append((first.start, last.end - first.start + 1, label))
            run, run_chars = [], 0

    for t in threads:
        if t.chars > budget:
            flush()
            # Too big to read whole: cut it into even line slices that each fit.
            parts = -(-t.chars // budget)          # ceil
            step = -(-t.lines // parts)
            for i in range(parts):
                off = t.start + i * step
                if off > t.end:
                    break
                lim = min(step, t.end - off + 1)
                chunks.append((off, lim, f"thread {t.tid} part {i+1}/{parts}"))
            continue
        if run_chars + t.chars > budget:
            flush()
        run.append(t)
        run_chars += t.chars
    flush()
    return chunks


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("corpus")
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                    help=f"max chars per read chunk (default {DEFAULT_BUDGET})")
    ap.add_argument("--skip", default="",
                    help="comma-separated thread ids to leave out of the read plan")
    ap.add_argument("--min-comments", type=int, default=0,
                    help="omit threads with fewer than N comments from the plan")
    args = ap.parse_args()

    try:
        threads, preamble, total = parse(args.corpus)
    except OSError as e:
        sys.exit(f"cannot read {args.corpus}: {e}")

    if not threads:
        sys.exit(f"no '=== THREAD' markers in {args.corpus} — wrong file?")

    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    unknown = skip - {t.tid for t in threads}
    if unknown:
        print(f"WARNING: --skip ids not in corpus: {sorted(unknown)}\n")

    body = sum(t.chars for t in threads)
    print(f"{args.corpus}  {total:,} lines  {body/1024:,.0f}KB  "
          f"{len(threads)} threads  {sum(t.comments for t in threads):,} comments")
    if preamble:
        print(f"preamble: lines 1-{preamble} (read once for context)")

    has_score = any(t.score is not None for t in threads)
    print("\nTHREADS")
    score_h = f"{'score':>7}" if has_score else ""
    print(f"  {'id':<10} {'lines':>13} {'kept':>9}{score_h} {'chars':>8}  title")
    for t in threads:
        mark = "  SKIP" if t.tid in skip else ""
        head = f"[{t.sub}] " if t.sub else ""
        kept = f"{t.comments}/{t.total}" if t.total else str(t.comments)
        score_c = f"{t.score if t.score is not None else '-':>7}" if has_score else ""
        print(f"  {t.tid:<10} {t.start:>6}-{t.end:<6} {kept:>9}{score_c} {t.chars:>8,}  "
              f"{head}{t.title[:52]}{mark}")

    keep = [t for t in threads
            if t.tid not in skip and t.comments >= args.min_comments]
    dropped = len(threads) - len(keep)
    if not keep:
        print("\nREAD PLAN: nothing left after --skip/--min-comments.")
        return

    chunks = plan(keep, args.budget)
    kept_chars = sum(t.chars for t in keep)
    print(f"\nREAD PLAN  {len(chunks)} reads, {kept_chars/1024:,.0f}KB"
          + (f"  ({dropped} thread(s) held back)" if dropped else ""))
    for off, lim, label in chunks:
        print(f"  Read offset={off:<6} limit={lim:<5}  {label}")


if __name__ == "__main__":
    main()
