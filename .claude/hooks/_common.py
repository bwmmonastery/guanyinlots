"""Shared helpers for the project hooks. Paths are normalised to forward slashes."""
import json, os, re, sys

SPEC_RE = re.compile(r"^[a-z0-9][a-z0-9-]*_\d{4}-\d{2}-\d{2}_v\d+\.md$")
DECISION_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_[a-z0-9][a-z0-9-]*\.md$")
BANNED = ("final", "latest", "new", "old")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def read_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def project_dir():
    return os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def rel(path):
    """Path relative to the project dir, forward slashes, or None if outside it."""
    if not path:
        return None
    root = os.path.abspath(project_dir()).replace("\\", "/").rstrip("/")
    p = os.path.abspath(path).replace("\\", "/")
    if not p.lower().startswith(root.lower() + "/"):
        return None
    return p[len(root) + 1:]


def spec_kind(relpath):
    """'spec' for Plan/Architecture/_Explainers files, 'decision' for _Decisions files, else None."""
    if not relpath or not relpath.startswith("02_Specs/") or not relpath.endswith(".md"):
        return None
    parts = relpath.split("/")
    if "_Decisions" in parts:
        return "decision"
    if parts[1] in ("Plan", "Architecture", "_Explainers"):
        return "spec"
    return None


def newest_date(folder):
    """Newest YYYY-MM-DD found in filenames under folder, or None."""
    best = None
    for dirpath, _, files in os.walk(folder):
        for f in files:
            m = DATE_RE.search(f)
            if m and (best is None or m.group(0) > best):
                best = m.group(0)
    return best
