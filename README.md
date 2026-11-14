# tenxlp-project

## Goal
One or two lines: what this project is trying to achieve.

## Status
{YYYY-MM-DD} — where things stand right now. One line.

## Map
- `00_Sources/` — what we read. Frozen after capture.
- `01_Drafts/` — scratchpads: `plan.md` and `architecture.md`. Loose, rewritten in place.
- `02_Specs/` — the locked-in versions.
  - `Plan/` and `Architecture/` — one file per topic, versioned (see Naming).
  - `Plan/_Decisions/` and `Architecture/_Decisions/` — one file per decision: chosen, rejected, why.
  - `_Explainers/` — the architecture and the plan explained, versioned like the specs, plus explainer notes written along the way.
- `sample_src/`, `sample_tests/`, `sample_docs/` — placeholders for the code, its tests and its code docs. Each project has its own code convention; rename these to match it, or delete them.
- `_Documentations/` — operator docs: how the built thing is run and fixed.
- `CLAUDE.md`, `.claude/` — the rules Claude must not break, and the hooks that enforce the naming convention and remind about explainer refreshes. Hooks only run when Claude Code is started inside this folder.

## Naming
Specs and explainers: `{topic}_{YYYY-MM-DD}_v{N}.md`, e.g. `ingest_2026-09-05_v1.md`.
- A new version is a new file. Never edit an old version in place.
- The highest `v{N}` is the current one. Nothing is ever renamed to mark it final; `final`, `latest`, `new`, `old` are banned from filenames.
- A superseded file gets one line at the top, `superseded by {filename}`, and is otherwise left alone.
- Same `topic` across Plan, Architecture and `_Explainers` when they describe the same thing.

Decisions: `{YYYY-MM-DD}_{topic}.md`, e.g. `2026-09-05_chatwoot-over-intercom.md`. Not versioned; a reversal is a new decision that names the old one.

Drafts: `plan.md` and `architecture.md`, no date, no version. They are scratchpads.

## Rules
- Decisions: if it changes what gets built it goes under `Architecture/_Decisions/` and Plan links to it. Only sequencing and scope decisions go under `Plan/_Decisions/`.
- Refresh offers: when a piece moves from a draft into `02_Specs/`, when a spec gets a new version, when a decision is written, or when the newest spec is dated later than the newest explainer, offer (one line, not automatic) to write a new version of the matching explainer.
