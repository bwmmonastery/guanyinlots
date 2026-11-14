"""PostToolUse on Write|Edit. When a spec or decision under 02_Specs/ changes, remind Claude to offer an explainer refresh."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import read_input, rel, spec_kind

data = read_input()
path = (data.get("tool_input") or {}).get("file_path")
r = rel(path)
kind = spec_kind(r)
if not kind or "_Explainers" in r.split("/"):
    sys.exit(0)

side = r.split("/")[1]  # Plan or Architecture
what = "decision" if kind == "decision" else "spec"
msg = (
    "A %s under 02_Specs/%s changed (%s). Offer, in one line, to write a new version of the matching "
    "explainer in 02_Specs/_Explainers/. Do not rewrite it unasked." % (what, side, os.path.basename(r))
)
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
sys.exit(0)
