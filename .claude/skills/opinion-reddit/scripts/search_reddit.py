#!/usr/bin/env python3
"""Search Reddit for posts matching queries within specified subreddits.

Uses OAuth2 authentication via reddit_auth module.
"""

import argparse
import os
import sys
import time
import urllib.error
import urllib.parse
from datetime import datetime, timezone

# Ensure UTF-8 output on Windows
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

# Add scripts dir to path for reddit_auth import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reddit_auth import oauth_request

RATE_DELAY = 1  # Authenticated: 100 req/min allows ~0.6s delay; use 1s for safety


def search_subreddit(subreddit, query, sort="comments", time_filter="all", limit=100):
    """Search a subreddit for posts matching a query."""
    encoded = urllib.parse.quote(query)
    path = (f"/r/{subreddit}/search"
            f"?q={encoded}&restrict_sr=on&sort={sort}&t={time_filter}&limit={limit}")
    try:
        data = oauth_request(path)
        return data.get("data", {}).get("children", [])
    except urllib.error.HTTPError as e:
        print(f"WARNING: Failed to search r/{subreddit} for '{query}': HTTP {e.code}", file=sys.stderr)
        return []
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"WARNING: Failed to search r/{subreddit} for '{query}': {e}", file=sys.stderr)
        return []


def search_global(query, sort="comments", time_filter="all", limit=100):
    """Search all of Reddit for posts matching a query."""
    encoded = urllib.parse.quote(query)
    path = f"/search?q={encoded}&sort={sort}&t={time_filter}&limit={limit}"
    try:
        data = oauth_request(path)
        return data.get("data", {}).get("children", [])
    except urllib.error.HTTPError as e:
        print(f"WARNING: Failed global search for '{query}': HTTP {e.code}", file=sys.stderr)
        return []
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"WARNING: Failed global search for '{query}': {e}", file=sys.stderr)
        return []


def main():
    parser = argparse.ArgumentParser(
        description="Search Reddit posts (OAuth2). "
        "Outputs top 50 results as TSV: id, comments, score, date, author, title, subreddit, url."
    )
    parser.add_argument(
        "queries",
        nargs="+",
        help="One or more search queries.",
    )
    parser.add_argument(
        "--subreddits",
        nargs="+",
        metavar="SUB",
        help="Subreddits to search within. If omitted, searches all of Reddit.",
    )
    parser.add_argument(
        "--sort",
        default="comments",
        choices=["comments", "top", "relevance", "new"],
        help="Sort order (default: comments).",
    )
    parser.add_argument(
        "--time",
        default="all",
        choices=["all", "year", "month", "week", "day"],
        dest="time_filter",
        help="Time filter (default: all).",
    )
    parser.add_argument(
        "--per-query",
        type=int,
        default=100,
        dest="per_query",
        help="Results per query per subreddit (default: 100).",
    )
    parser.add_argument(
        "--title-any",
        nargs="+",
        metavar="WORD",
        dest="title_any",
        help="Keep only posts whose title contains any of these words (case-insensitive), "
             "applied BEFORE the comment-count ranking/top-50 cap. Surfaces topical threads "
             "that would otherwise be buried under high-comment generic/viral posts.",
    )
    args = parser.parse_args()

    seen_ids = set()
    results = []
    request_count = 0

    subreddits = args.subreddits or [None]  # None = global search

    for sub in subreddits:
        for query in args.queries:
            if request_count > 0:
                time.sleep(RATE_DELAY)
            request_count += 1

            sub_label = f"r/{sub}" if sub else "global"
            print(f"Searching {sub_label} for '{query}'...", file=sys.stderr)

            if sub:
                children = search_subreddit(sub, query, sort=args.sort,
                                            time_filter=args.time_filter, limit=args.per_query)
            else:
                children = search_global(query, sort=args.sort,
                                         time_filter=args.time_filter, limit=args.per_query)

            found = 0
            for child in children:
                d = child.get("data", {})
                post_id = d.get("id", "")
                if not post_id or post_id in seen_ids:
                    continue
                # Collapse ALL whitespace (tabs, newlines, CRs) to single spaces so
                # a title never breaks the one-record-per-line TSV contract.
                title = " ".join((d.get("title") or "").split())
                # --title-any: keep only posts whose title matches a keyword.
                # Applied here, before the comment-count sort/cap, so topical
                # threads survive instead of being crowded out by viral posts.
                if args.title_any:
                    title_lower = title.lower()
                    if not any(w.lower() in title_lower for w in args.title_any):
                        continue
                seen_ids.add(post_id)
                found += 1

                created = d.get("created_utc", 0)
                date = datetime.fromtimestamp(created, tz=timezone.utc).strftime("%Y-%m-%d") if created else ""

                url = ""
                if not d.get("is_self", False):
                    url = d.get("url", "")

                results.append({
                    "id": post_id,
                    "comments": d.get("num_comments", 0) or 0,
                    "score": d.get("score", 0) or 0,
                    "date": date,
                    "author": (d.get("author") or "").replace("\t", " "),
                    "title": title,
                    "subreddit": d.get("subreddit", ""),
                    "url": url,
                })

            print(f"  Found {found} new posts", file=sys.stderr)

    # Sort by comment count descending, take top 50
    results.sort(key=lambda r: r["comments"], reverse=True)
    results = results[:50]

    print(f"\nTotal: {len(results)} unique posts (from {request_count} API calls)", file=sys.stderr)

    for r in results:
        print(f"{r['id']}\t{r['comments']}\t{r['score']}\t{r['date']}\t{r['author']}\t{r['title']}\t{r['subreddit']}\t{r['url']}")


if __name__ == "__main__":
    main()
