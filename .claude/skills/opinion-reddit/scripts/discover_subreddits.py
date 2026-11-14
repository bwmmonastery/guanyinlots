#!/usr/bin/env python3
"""Discover and validate Reddit subreddits for opinion research.

Uses OAuth2 authentication via reddit_auth module.

Discovery methods:
  1. Validate named subreddits via /r/{name}/about
  2. Search subreddit directory (multi-query) via /subreddits/search
  3. --similar: Reddit's /api/similar_subreddits endpoint (single API call)
"""

import argparse
import json
import os
import sys
import time
import urllib.error

# Ensure UTF-8 output on Windows
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

# Add scripts dir to path for reddit_auth import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reddit_auth import oauth_request

RATE_DELAY = 1  # Authenticated requests allow faster rates (100/min)


def fetch_subreddit_info(name):
    """Fetch subreddit metadata via /r/{name}/about."""
    try:
        data = oauth_request(f"/r/{name}/about")
        d = data.get("data", {})
        return {
            "name": d.get("display_name", name),
            "fullname": d.get("name", ""),  # t5_ prefixed ID
            "subscribers": d.get("subscribers", 0) or 0,
            "description": (d.get("public_description", "") or "").replace("\t", " ").replace("\n", " ")[:120],
            "subreddit_type": d.get("subreddit_type", "unknown"),
            "quarantine": d.get("quarantine", False),
            "over18": d.get("over18", False),
            "status": "ok",
            "source": "seed",
        }
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"name": name, "status": "banned/removed", "source": "seed"}
        elif e.code == 403:
            return {"name": name, "status": "private", "source": "seed"}
        else:
            return {"name": name, "status": f"error ({e.code})", "source": "seed"}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return {"name": name, "status": f"error ({e})", "source": "seed"}


def search_subreddits(query, limit=10):
    """Search Reddit's subreddit search API."""
    import urllib.parse
    encoded = urllib.parse.quote(query)
    try:
        data = oauth_request(f"/subreddits/search?q={encoded}&limit={limit}")
        results = []
        for child in data.get("data", {}).get("children", []):
            d = child.get("data", {})
            results.append({
                "name": d.get("display_name", ""),
                "fullname": d.get("name", ""),
                "subscribers": d.get("subscribers", 0) or 0,
                "description": (d.get("public_description", "") or "").replace("\t", " ").replace("\n", " ")[:120],
                "subreddit_type": d.get("subreddit_type", "unknown"),
                "quarantine": d.get("quarantine", False),
                "over18": d.get("over18", False),
                "status": "ok",
                "source": "search",
            })
        return results
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
        print(f"  WARNING: Failed to search subreddits for '{query}': {e}", file=sys.stderr)
        return []


def fetch_similar_subreddits(fullnames, max_recs=10):
    """Call Reddit's /api/similar_subreddits endpoint."""
    if not fullnames:
        return []
    sr_param = ",".join(fullnames)
    try:
        data = oauth_request(f"/api/similar_subreddits?sr_fullnames={sr_param}&max_recs={max_recs}")
        results = []
        children = data.get("data", {}).get("children", [])
        for child in children:
            d = child.get("data", {})
            results.append({
                "name": d.get("display_name", ""),
                "fullname": d.get("name", ""),
                "subscribers": d.get("subscribers", 0) or 0,
                "description": (d.get("public_description", "") or "").replace("\t", " ").replace("\n", " ")[:120],
                "subreddit_type": d.get("subreddit_type", "unknown"),
                "quarantine": d.get("quarantine", False),
                "over18": d.get("over18", False),
                "status": "ok",
                "source": "similar",
            })
        return results
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
        print(f"  WARNING: /api/similar_subreddits failed: {e}", file=sys.stderr)
        return []


def main():
    parser = argparse.ArgumentParser(
        description="Discover and validate subreddits (OAuth2). "
        "Outputs TSV: name, subscribers, description, status, flags, source."
    )
    parser.add_argument(
        "subreddits",
        nargs="*",
        help="Subreddit names to validate (without r/ prefix).",
    )
    parser.add_argument(
        "--search",
        nargs="+",
        metavar="QUERY",
        help="Search Reddit for subreddits matching these queries.",
    )
    parser.add_argument(
        "--similar",
        action="store_true",
        help="Use /api/similar_subreddits to find related communities.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Max results per search query (default: 10).",
    )
    parser.add_argument(
        "--max-recs",
        type=int,
        default=10,
        dest="max_recs",
        help="Max similar subreddit recommendations (default: 10).",
    )
    args = parser.parse_args()

    if not args.subreddits and not args.search:
        parser.error("Provide subreddit names and/or --search queries.")

    results = []
    seen = set()
    request_count = 0

    def add_result(info):
        name_lower = info.get("name", "").lower()
        if not name_lower or name_lower in seen:
            return False
        seen.add(name_lower)
        results.append(info)
        return True

    # Phase 1: Validate named subreddits
    if args.subreddits:
        print("--- Validating seed subreddits ---", file=sys.stderr)
        for name in args.subreddits:
            name = name.replace("r/", "").strip()
            if not name or name.lower() in seen:
                continue
            if request_count > 0:
                time.sleep(RATE_DELAY)
            request_count += 1
            info = fetch_subreddit_info(name)
            add_result(info)
            status = info["status"]
            subs = info.get("subscribers", 0)
            if status == "ok":
                print(f"  + r/{info['name']} -- {subs:,} subscribers", file=sys.stderr)
            else:
                print(f"  x r/{name} -- {status}", file=sys.stderr)

    # Phase 2: Search subreddit directory
    if args.search:
        print(f"\n--- Searching ({len(args.search)} queries) ---", file=sys.stderr)
        for query in args.search:
            if request_count > 0:
                time.sleep(RATE_DELAY)
            request_count += 1
            print(f"  Searching for '{query}'...", file=sys.stderr)
            search_results = search_subreddits(query, limit=args.limit)
            added = 0
            for info in search_results:
                if add_result(info):
                    subs = info.get("subscribers", 0)
                    print(f"    + r/{info['name']} -- {subs:,} subscribers", file=sys.stderr)
                    added += 1
            print(f"  Found {added} new subreddits", file=sys.stderr)

    # Phase 3: Similar subreddits
    if args.similar:
        fullnames = [r["fullname"] for r in results if r.get("status") == "ok" and r.get("fullname")]
        if fullnames:
            print(f"\n--- Similar subreddits (1 API call for {len(fullnames)} subs) ---", file=sys.stderr)
            if request_count > 0:
                time.sleep(RATE_DELAY)
            request_count += 1
            similar = fetch_similar_subreddits(fullnames, max_recs=args.max_recs)
            added = 0
            for info in similar:
                if add_result(info):
                    subs = info.get("subscribers", 0)
                    print(f"  + r/{info['name']} -- {subs:,} subscribers (similar)", file=sys.stderr)
                    added += 1
            print(f"  Found {added} similar subreddits", file=sys.stderr)
        else:
            print("\n--- Similar: skipped (no valid subs) ---", file=sys.stderr)

    # Output
    print(f"\n{'='*50}", file=sys.stderr)
    print(f"Total: {len(results)} subreddits ({request_count} API calls)", file=sys.stderr)

    for r in results:
        name = r.get("name", "")
        subs = r.get("subscribers", 0)
        desc = r.get("description", "")
        status = r.get("status", "unknown")
        quarantine = "quarantined" if r.get("quarantine") else ""
        nsfw = "nsfw" if r.get("over18") else ""
        flags = ",".join(f for f in [quarantine, nsfw] if f)
        source = r.get("source", "")
        print(f"{name}\t{subs}\t{desc}\t{status}\t{flags}\t{source}")


if __name__ == "__main__":
    main()
