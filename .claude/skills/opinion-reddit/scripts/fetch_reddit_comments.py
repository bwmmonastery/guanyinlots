#!/usr/bin/env python3
"""Fetch and display the full comment tree for one or more Reddit threads.

Uses OAuth2 authentication via reddit_auth module.
"""

import argparse
import html as html_lib
import json
import os
import re
import sys
import time
import urllib.error
from collections import defaultdict

# Ensure UTF-8 output on Windows
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

# Add scripts dir to path for reddit_auth import
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reddit_auth import oauth_request

RATE_DELAY = 1  # Authenticated: faster than unauthenticated

TAG_RE = re.compile(r"<[^>]+>")

KNOWN_BOTS = {
    "AutoModerator", "RemindMeBot", "sneakpeekbot", "WikiSummarizerBot",
    "SaveVideo", "stabbot", "RepostSleuthBot", "HelperBot_",
    "LocationBot", "TotesMessenger", "BotDefense", "B0tRank",
}


def clean_text(text):
    """Clean Reddit comment text — strip HTML, markdown links, normalize whitespace."""
    if not text:
        return ""
    text = TAG_RE.sub("", text)
    text = html_lib.unescape(text)
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    text = " ".join(text.split())
    return text.strip()


def fetch_thread(post_id):
    """Fetch a Reddit thread with comments via OAuth API."""
    try:
        return oauth_request(f"/comments/{post_id}?sort=top&limit=500")
    except urllib.error.HTTPError as e:
        print(f"WARNING: Failed to fetch thread {post_id}: HTTP {e.code}", file=sys.stderr)
        return None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"WARNING: Failed to fetch thread {post_id}: {e}", file=sys.stderr)
        return None


def walk_comments(children, op_author=None):
    """Recursively walk Reddit comment tree.

    Returns:
        comments: list of (author, text, depth, reply_count, score, is_op, controversiality)
        deleted_count: number of deleted/removed comments skipped
        more_count: number of comments hidden behind "more" stubs
    """
    comments = []
    deleted_count = 0
    more_count = 0

    for child in children:
        if child["kind"] == "more":
            more_count += child.get("data", {}).get("count", 0)
            continue

        d = child.get("data", {})
        author = d.get("author", "")
        body = d.get("body", "")
        depth = d.get("depth", 0)
        score = d.get("score", 0)
        controversiality = d.get("controversiality", 0)
        is_submitter = d.get("is_submitter", False)

        replies = d.get("replies")
        reply_children = []
        if isinstance(replies, dict):
            reply_children = replies.get("data", {}).get("children", [])

        if author in ("[deleted]", "[removed]") or body in ("[deleted]", "[removed]"):
            deleted_count += 1
            if reply_children:
                sub_comments, sub_deleted, sub_more = walk_comments(reply_children, op_author)
                comments.extend(sub_comments)
                deleted_count += sub_deleted
                more_count += sub_more
            continue

        if author in KNOWN_BOTS:
            if reply_children:
                sub_comments, sub_deleted, sub_more = walk_comments(reply_children, op_author)
                comments.extend(sub_comments)
                deleted_count += sub_deleted
                more_count += sub_more
            continue

        reply_count = sum(1 for c in reply_children if c["kind"] == "t1")
        is_op = is_submitter or (bool(op_author) and author == op_author)

        comments.append((author, clean_text(body), depth, reply_count, score, is_op, controversiality))

        if reply_children:
            sub_comments, sub_deleted, sub_more = walk_comments(reply_children, op_author)
            comments.extend(sub_comments)
            deleted_count += sub_deleted
            more_count += sub_more

    return comments, deleted_count, more_count


def compute_top_voices(comments):
    """Compute per-author engagement stats from comment list."""
    author_stats = defaultdict(lambda: {
        "count": 0, "max_score": 0, "depths": set(), "is_op": False, "total_score": 0,
    })

    for author, text, depth, reply_count, score, is_op, controversiality in comments:
        stats = author_stats[author]
        stats["count"] += 1
        if abs(score) > abs(stats["max_score"]):
            stats["max_score"] = score
        stats["total_score"] += score
        stats["depths"].add(depth)
        if is_op:
            stats["is_op"] = True

    ranked = sorted(
        author_stats.items(),
        key=lambda x: x[1]["count"] * max(abs(x[1]["max_score"]), 1),
        reverse=True,
    )

    return ranked[:10]


def thread_structure_summary(comments, deleted_count, more_count, num_comments):
    """Generate structural profile of the thread including TOP VOICES."""
    if not comments:
        return "  (no comments)"

    total = len(comments)
    depths = [c[2] for c in comments]
    reply_counts = [c[3] for c in comments]
    scores = [c[4] for c in comments]
    controversiality_count = sum(1 for c in comments if c[6] == 1)

    max_depth = max(depths)
    top_level = sum(1 for d in depths if d == 0)
    shallow = sum(1 for d in depths if d <= 2)
    deep = sum(1 for d in depths if d >= 5)
    leaves = sum(1 for r in reply_counts if r == 0)

    max_replies_idx = reply_counts.index(max(reply_counts))
    most_replied_author = comments[max_replies_idx][0]
    most_replied_count = comments[max_replies_idx][3]

    max_score_idx = scores.index(max(scores))
    highest_score_author = comments[max_score_idx][0]
    highest_score_val = comments[max_score_idx][4]

    min_score_idx = scores.index(min(scores))
    lowest_score_author = comments[min_score_idx][0]
    lowest_score_val = comments[min_score_idx][4]

    sorted_scores = sorted(scores)
    median_score = sorted_scores[len(sorted_scores) // 2]

    coverage = ""
    if deleted_count or more_count:
        coverage = f" (of {num_comments} -- {deleted_count} deleted, {more_count} truncated)"

    lines = [
        f"  total: {total}{coverage}",
        f"  max_depth: {max_depth}",
        f"  top_level (d:0): {top_level}",
        f"  shallow (d:0-2): {shallow} ({shallow * 100 // total}%)",
        f"  deep (d:5+): {deep} ({deep * 100 // total}%)",
        f"  most_replied: {most_replied_author} ({most_replied_count} replies)",
        f"  highest_score: {highest_score_author} ({highest_score_val} points)",
        f"  lowest_score: {lowest_score_author} ({lowest_score_val} points)",
        f"  controversial: {controversiality_count} comments",
        f"  deleted/removed: {deleted_count} (skipped)",
        f"  median_score: {median_score}",
        f"  leaves (r:0): {leaves} ({leaves * 100 // total}%)",
    ]

    top_voices = compute_top_voices(comments)
    if top_voices:
        lines.append("")
        lines.append("TOP VOICES:")
        for author, stats in top_voices:
            depths_str = ",".join(str(d) for d in sorted(stats["depths"]))
            op_tag = ", is_op: yes" if stats["is_op"] else ""
            lines.append(
                f"  {author} -- {stats['count']} comments, "
                f"max_score: {stats['max_score']}, "
                f"depths: {depths_str}{op_tag}"
            )

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Fetch full comment trees for Reddit threads (OAuth2)."
    )
    parser.add_argument(
        "ids",
        nargs="+",
        help="One or more Reddit post IDs to fetch.",
    )
    args = parser.parse_args()

    for i, post_id in enumerate(args.ids):
        if i > 0:
            time.sleep(RATE_DELAY)

        print(f"Fetching thread {post_id}...", file=sys.stderr)
        data = fetch_thread(post_id)
        if data is None or not isinstance(data, list) or len(data) < 2:
            continue

        post = data[0]["data"]["children"][0]["data"]
        title = post.get("title", "(no title)")
        subreddit = post.get("subreddit", "")
        num_comments = post.get("num_comments", 0)
        post_score = post.get("score", 0)
        upvote_ratio = post.get("upvote_ratio", 0)
        op_author = post.get("author", "")

        comment_children = data[1]["data"]["children"]
        comments, deleted_count, more_count = walk_comments(comment_children, op_author)

        print(f"  Got {len(comments)} comments ({deleted_count} deleted, {more_count} truncated)", file=sys.stderr)

        print(f"=== THREAD {post_id} ===")
        print(f"TITLE: {title}")
        print(f"SUBREDDIT: r/{subreddit}")
        print(f"URL: https://www.reddit.com/r/{subreddit}/comments/{post_id}")
        print(f"SCORE: {post_score} (upvote_ratio: {upvote_ratio})")
        print(f"COMMENTS: {num_comments}")
        print(f"STRUCTURE:")
        print(thread_structure_summary(comments, deleted_count, more_count, num_comments))
        print("---")

        for author, text, depth, reply_count, score, is_op, controversiality in comments:
            indent = "  " * min(depth, 4)
            op_marker = " [OP]" if is_op else ""
            controversial_marker = " [controversial]" if controversiality else ""
            print(f"{indent}[d:{depth} r:{reply_count} s:{score}] {author}{op_marker}{controversial_marker}: {text}")

        print()


if __name__ == "__main__":
    main()
