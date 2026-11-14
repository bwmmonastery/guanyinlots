"""PreToolUse on Write. Blocks a NEW file under 02_Specs/ whose name breaks the convention.
Existing files may be rewritten (that is editing the current version, which is allowed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import read_input, rel, spec_kind, SPEC_RE, DECISION_RE, BANNED

data = read_input()
path = (data.get("tool_input") or {}).get("file_path")
r = rel(path)
kind = spec_kind(r)
if not kind or os.path.exists(path):
    sys.exit(0)

name = os.path.basename(r)
low = name.lower()
problems = []
if any(b in low.replace(".md", "").split("_") or b in low.split("-") for b in BANNED):
    problems.append("contains a banned word (final, latest, new, old)")
if kind == "spec" and not SPEC_RE.match(name):
    problems.append("expected {topic}_{YYYY-MM-DD}_v{N}.md, e.g. ingest_2026-09-05_v1.md")
if kind == "decision" and not DECISION_RE.match(name):
    problems.append("expected {YYYY-MM-DD}_{topic}.md, e.g. 2026-09-05_chatwoot-over-intercom.md")
if problems:
    sys.stderr.write(
        "Blocked: '%s' breaks the 02_Specs naming convention (%s). "
        "Topic is lowercase kebab. A new version is a new file with a higher v{N}; never rename to mark something final. See README.md > Naming.\n"
        % (name, "; ".join(problems))
    )
    sys.exit(2)
sys.exit(0)
