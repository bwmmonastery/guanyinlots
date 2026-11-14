#!/usr/bin/env python3
"""Filter and select top Reddit threads from search results piped via stdin."""

import argparse
from datetime import datetime, timezone
import os
import sys

# Ensure UTF-8 output on Windows
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")
if sys.stdin.encoding != "utf-8":
    sys.stdin.reconfigure(encoding="utf-8")


def load_existing(path):
    """Load existing threads from TSV file, return dict keyed by post ID."""
    existing = {}
    if not os.path.exists(path):
        return existing
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("\t")
            if parts:
                existing[parts[0]] = parts
    return existing


def main():
    parser = argparse.ArgumentParser(
        description="Read TSV from stdin (from search_reddit.py), filter by comment count, "
        "write selected threads to an output file, and print a summary."
    )
    parser.add_argument(
        "output",
        help="File path to write the selected threads TSV.",
    )
    parser.add_argument(
        "--min",
        type=int,
        default=5,
        dest="min_comments",
        help="Minimum comment count to include a thread (default: 5).",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=10,
        dest="top_n",
        help="Maximum number of threads to select (default: 10).",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Keep existing threads in the output file and add new ones (up to --top total).",
    )
    parser.add_argument(
        "--keep",
        nargs="+",
        metavar="ID",
        help="Keep only these thread IDs from the existing file, drop the rest. No stdin needed.",
    )
    parser.add_argument(
        "--exclude",
        nargs="+",
        metavar="WORD",
        help="Exclude threads whose title contains any of these words (case-insensitive).",
    )
    args = parser.parse_args()

    # TSV columns: id(0) comments(1) score(2) date(3) author(4) title(5) subreddit(6) url(7)

    # --keep mode: filter existing file to only specified IDs, then exit
    if args.keep:
        existing = load_existing(args.output)
        kept = [existing[k] for k in args.keep if k in existing]
        missing = [k for k in args.keep if k not in existing]
        if missing:
            print(f"WARNING: IDs not found in file: {', '.join(missing)}", file=sys.stderr)
        if not kept:
            print("ERROR: No matching threads found.", file=sys.stderr)
            sys.exit(1)
        with open(args.output, "w", encoding="utf-8") as f:
            for parts in kept:
                f.write("\t".join(parts) + "\n")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        print(f"\n=== Kept {len(kept)} of {len(existing)} threads === [{now}]")
        for parts in kept:
            title = parts[5] if len(parts) > 5 else "(no title)"
            sub = parts[6] if len(parts) > 6 else ""
            sub_tag = f" [r/{sub}]" if sub else ""
            print(f"  {parts[0]}   {parts[1]} comments   {parts[2]} score   {title}{sub_tag}")
        print()
        return

    # Load existing threads if appending
    retained = {}
    if args.append:
        retained = load_existing(args.output)

    rows = []
    seen_ids = set(retained.keys())
    for line in sys.stdin:
        line = line.rstrip("\n")
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) < 8:
            continue
        post_id = parts[0]
        if post_id in seen_ids:
            continue
        try:
            comment_count = int(parts[1])
        except ValueError:
            continue
        if comment_count >= args.min_comments:
            # --exclude: skip threads whose title contains any excluded word
            if args.exclude:
                title = parts[5].lower() if len(parts) > 5 else ""
                if any(word.lower() in title for word in args.exclude):
                    continue
            rows.append(parts)
            seen_ids.add(post_id)

    # Merge: retained threads first, then new ones, up to --top total
    retained_list = sorted(retained.values(), key=lambda p: int(p[1]) if len(p) > 1 else 0, reverse=True)
    slots_left = max(0, args.top_n - len(retained_list))
    new_selected = rows[:slots_left]
    selected = retained_list + new_selected

    if not selected:
        print(
            f"ERROR: No threads found with >= {args.min_comments} comments. "
            "Try broader queries or lower --min.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Write TSV to output file
    with open(args.output, "w", encoding="utf-8") as f:
        for parts in selected:
            f.write("\t".join(parts) + "\n")

    # Print human-readable summary to stdout
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    retained_ids = set(retained.keys())
    if retained_ids:
        print(f"\n=== {len(retained_ids)} retained + {len(new_selected)} new = {len(selected)} threads === [{now}]")
    else:
        print(f"\n=== Selected {len(selected)} threads === [{now}]")
    for parts in selected:
        post_id = parts[0]
        comments = parts[1]
        score = parts[2]
        title = parts[5] if len(parts) > 5 else "(no title)"
        sub = parts[6] if len(parts) > 6 else ""
        url = parts[7] if len(parts) > 7 else ""
        self_post = " [self]" if not url else ""
        sub_tag = f" [r/{sub}]" if sub else ""
        tag = " [retained]" if post_id in retained_ids else " [new]" if retained_ids else ""
        print(f"  {post_id}   {comments} comments   {score} score   {title}{sub_tag}{self_post}{tag}")
    print()


if __name__ == "__main__":
    main()
