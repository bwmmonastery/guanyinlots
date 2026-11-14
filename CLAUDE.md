# tenxlp-project

Read `README.md` first. It is the map; this file is only the rules that must not be broken.

## Never
- Never edit an old spec or explainer version in place. A new version is a new file with a higher `v{N}`. The naming hook enforces this on new files.
- Never rename a file to mark it final. The highest version is the current one.
- Never lock something into `02_Specs/` without a decision file when a choice was made. Chosen, rejected, why.
- Never write an explainer into a draft or a spec. Explanations go in `02_Specs/_Explainers/`.

## Motion
Sources in (`00_Sources/`, frozen) → drafts (`01_Drafts/`, rewritten freely) → specs (`02_Specs/`, versioned, with decisions) → code (`sample_*` folders, renamed to this project's own convention).

## Offers, not actions
When a spec or decision changes, or a session starts with explainers older than the newest spec, offer in one line to write a new explainer version. The hooks in `.claude/hooks/` will remind you; they never rewrite anything.

## Hooks
Defined in `.claude/settings.json`, scripts in `.claude/hooks/`. They only run when Claude Code is started inside this folder, not from the vault root.
