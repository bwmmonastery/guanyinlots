#!/usr/bin/env python3
"""Reddit OAuth2 authentication helper.

Uses client_credentials grant (application-only, read-only access).
Reads REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET from environment variables.

Usage:
    from reddit_auth import get_auth_headers, oauth_request

    # Simple: get headers for manual requests
    headers = get_auth_headers()

    # Or: make an authenticated request directly
    data = oauth_request("/r/programming/about")
"""

import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

OAUTH_BASE = "https://oauth.reddit.com"
TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
USER_AGENT = "script:reddit-opinions:v2.0 (research tool)"

# Rate limit state — updated after every response from Reddit's headers
# Reddit free tier: 60 req/min (600 per 10-min window with bursting)
_rate_limit = {"remaining": 60, "reset_at": 0, "used": 0}

# Load .env from the skill directory (next to scripts/)
_SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DOTENV_PATH = os.path.join(_SKILL_DIR, ".env")

def _load_dotenv():
    """Load .env file into os.environ. No dependency required."""
    if not os.path.exists(_DOTENV_PATH):
        return
    with open(_DOTENV_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = value

_load_dotenv()

# Module-level token cache
_token_cache = {"access_token": None, "expires_at": 0}


def _get_credentials():
    """Read client_id and client_secret from .env or environment."""
    client_id = os.environ.get("REDDIT_CLIENT_ID", "")
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        print(
            "ERROR: Set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET.\n"
            f"Copy .env.example to .env in {_SKILL_DIR} and fill in your credentials.\n"
            "Create a Reddit app at https://www.reddit.com/prefs/apps (script type).",
            file=sys.stderr,
        )
        sys.exit(1)
    return client_id, client_secret


def _fetch_token():
    """Fetch a new OAuth2 access token using client_credentials grant."""
    client_id, client_secret = _get_credentials()

    # HTTP Basic auth: base64(client_id:client_secret)
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()

    data = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode()
    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={
            "Authorization": f"Basic {credentials}",
            "User-Agent": USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode() if e.fp else ""
        print(f"ERROR: Token request failed: HTTP {e.code} — {body}", file=sys.stderr)
        sys.exit(1)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print(f"ERROR: Token request failed: {e}", file=sys.stderr)
        sys.exit(1)

    access_token = result.get("access_token")
    expires_in = result.get("expires_in", 3600)

    if not access_token:
        print(f"ERROR: No access_token in response: {result}", file=sys.stderr)
        sys.exit(1)

    _token_cache["access_token"] = access_token
    _token_cache["expires_at"] = time.time() + expires_in - 60  # refresh 60s early

    print(f"  OAuth token acquired (expires in {expires_in}s)", file=sys.stderr)
    return access_token


def get_token():
    """Get a valid access token, refreshing if expired."""
    if _token_cache["access_token"] and time.time() < _token_cache["expires_at"]:
        return _token_cache["access_token"]
    return _fetch_token()


def get_auth_headers():
    """Return headers dict with Bearer auth and User-Agent."""
    token = get_token()
    return {
        "Authorization": f"Bearer {token}",
        "User-Agent": USER_AGENT,
    }


def _update_rate_limit(resp):
    """Read Reddit's rate limit headers and update internal state.

    Reddit sends on every response:
      X-Ratelimit-Remaining: float (requests left in this window)
      X-Ratelimit-Used: int (requests used in this window)
      X-Ratelimit-Reset: int (seconds until window resets)
    """
    try:
        remaining = resp.headers.get("X-Ratelimit-Remaining")
        used = resp.headers.get("X-Ratelimit-Used")
        reset = resp.headers.get("X-Ratelimit-Reset")
        if remaining is not None:
            _rate_limit["remaining"] = float(remaining)
        if used is not None:
            _rate_limit["used"] = int(used)
        if reset is not None:
            _rate_limit["reset_at"] = time.time() + int(reset)
    except (ValueError, TypeError):
        pass


def _wait_for_rate_limit():
    """Sleep if we're close to the rate limit. Called before each request.

    Reddit free tier: 60 req/min (600 per 10-min window with bursting).
    Thresholds tuned for this budget.
    """
    remaining = _rate_limit["remaining"]
    reset_at = _rate_limit["reset_at"]

    if remaining <= 0 and reset_at > time.time():
        # Exhausted — wait for window reset
        wait = reset_at - time.time() + 1
        print(f"  Rate limit exhausted, waiting {wait:.0f}s for reset...", file=sys.stderr)
        time.sleep(wait)
    elif remaining < 5:
        # Critical — almost out, long pause
        wait = max(5, reset_at - time.time()) if reset_at > time.time() else 10
        print(f"  Rate limit critical ({remaining:.0f} left), waiting {wait:.0f}s...", file=sys.stderr)
        time.sleep(wait)
    elif remaining < 15:
        # Getting low (under 25% of 60/min) — slow down
        wait = max(2, (15 - remaining) * 0.5)
        print(f"  Rate limit low ({remaining:.0f} left), slowing to {wait:.1f}s delay...", file=sys.stderr)
        time.sleep(wait)


def oauth_request(path, retries=2):
    """Make an authenticated GET request to oauth.reddit.com.

    Reads Reddit's rate limit headers on every response and throttles
    dynamically. Retries on 429 (rate limited) and 401 (token expired).

    Args:
        path: API path like "/r/programming/about" or "/subreddits/search?q=coding"
              Do NOT include .json suffix — OAuth endpoints return JSON by default.
    Returns:
        Parsed JSON response dict.
    """
    _wait_for_rate_limit()

    url = f"{OAUTH_BASE}{path}"
    headers = get_auth_headers()
    req = urllib.request.Request(url, headers=headers)

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            _update_rate_limit(resp)
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        if e.code == 429 and retries > 0:
            # Read reset time from headers if available
            reset = e.headers.get("X-Ratelimit-Reset") if e.headers else None
            if reset:
                wait = int(reset) + 1
                print(f"  WARNING: Rate limited, waiting {wait}s (from header)...", file=sys.stderr)
            else:
                wait = 30
                print(f"  WARNING: Rate limited, waiting {wait}s...", file=sys.stderr)
            _rate_limit["remaining"] = 0
            _rate_limit["reset_at"] = time.time() + wait
            time.sleep(wait)
            return oauth_request(path, retries - 1)
        if e.code == 401 and retries > 0:
            _token_cache["access_token"] = None
            print(f"  WARNING: Token expired, refreshing...", file=sys.stderr)
            return oauth_request(path, retries - 1)
        raise
    except (urllib.error.URLError, TimeoutError, OSError):
        raise
