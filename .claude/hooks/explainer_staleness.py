"""SessionStart. If the newest spec is dated after the newest explainer, say so. Output goes into Claude's context."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import project_dir, newest_date

root = project_dir()
specs = os.path.join(root, "02_Specs")
if not os.path.isdir(specs):
    sys.exit(0)
newest_spec = max(filter(None, [newest_date(os.path.join(specs, "Plan")), newest_date(os.path.join(specs, "Architecture"))]), default=None)
newest_expl = newest_date(os.path.join(specs, "_Explainers"))
if newest_spec and (newest_expl is None or newest_spec > newest_expl):
    print(
        "Explainers look stale: newest spec is dated %s, newest explainer %s. "
        "Offer once, in one line, to write a new version of the affected explainer."
        % (newest_spec, newest_expl or "none")
    )
sys.exit(0)
