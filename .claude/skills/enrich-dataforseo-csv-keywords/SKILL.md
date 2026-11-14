---
name: enrich-dataforseo-csv-keywords
description: Take a CSV of keywords the user already has and fill in each row with DataForSEO data — monthly search volume, CPC, top-of-page bids, competition, 12-month trend, keyword difficulty + search intent — at the cheapest DataForSEO price that still covers the long tail. Use when the user hands over a keyword list/CSV/export and asks for search volume, CPC, keyword data, "how much is each searched", "enrich these keywords", "add volume to this sheet", or "check these keywords in DataForSEO". NOT for discovering new keywords from seeds (that is expansion — the parked ads-keyword-research skill) and NOT for building a campaign plan.
allowed-tools: Read, Write, AskUserQuestion, Bash(uv run *), Bash(mkdir *), Bash(ls *), Bash(head *), Bash(cut *)
---

# Enrich a keyword CSV with DataForSEO

**Tuned against:** Opus 5.5 (2026-10)

Bring your own rows, get them filled in. One script does everything:
`SKILL_DIR/scripts/enrich_keywords.py` (`SKILL_DIR` = `.claude/skills/enrich-dataforseo-csv-keywords`).
Run it with **`uv run`**. Its deps are declared inline, so nothing needs pip, and system
`python` lacks `requests` on this machine.

**On skill start:** read `SKILL_DIR/NOTES.md`.

## Why it is cheap (the decisions, so you don't re-derive them)

| Mode | Endpoint | Price | Gives |
|---|---|---|---|
| `ads` (default) | Google Ads `search_volume` **standard queue**, then Labs on the hits | $0.06 flat per task of ≤1000 kw + Labs pennies | vol, CPC, bids, competition, 12-mo history, + KD/intent where Labs knows the keyword |
| `ads-live` | same, live | $0.09 per task | same, no wait |
| `overview` | Labs `keyword_overview` alone | $0.012/task + $0.00012/kw found, ≤700/task | same fields, **but misses the long tail** |

- **Volume always comes from Google Ads**, which asks Google directly. Labs is a pre-built
  database. On a 394-keyword niche B2B list (power supplies, SG), Google Ads had volume for 131
  and Labs knew only 45 of them. On small lists Labs looks cheaper, but it silently drops the
  long tail. Use `--mode overview` only for lists of well-known head terms.
- Difficulty/intent: after the volume pull, Labs is asked **only about keywords with volume**.
  Labs bills only the keywords it finds, so this costs cents. Skip it with `--no-difficulty`.
  Expect KD on a minority of niche keywords, and say so in the report.
- Before sending, the script lowercases, collapses whitespace, strips emoji/symbols, **dedupes**,
  and rejects rows Google Ads refuses (>80 chars, >10 words). Rejected rows are never paid for.
- **30-day cache** in `SKILL_DIR/cache/` (gitignored), per endpoint family + location + language.
  Re-running a CSV, or an overlapping one, only pays for new keywords.
- `--max-cost` (default **$1.00**) refuses to spend past a ceiling.
- Standard-queue task ids go to `pending.json` *before* polling. A timeout or crash is
  recovered with `resume`, and fetching results is free.

## Steps

1. **Check creds + balance (free):**
   ```bash
   uv run SKILL_DIR/scripts/enrich_keywords.py check
   ```
   Creds come from `SKILL_DIR/.env` (gitignored), falling back to the repo-root `.env`.
   Missing in a new worktree or after landing? Copy the `DATAFORSEO_*` lines from the
   repo-root `.env`.

2. **Estimate (free).** Confirm location with the user if the CSV doesn't make it obvious.
   Default is **2702 = Singapore**; 2840 = US. Pass `--column` if auto-detect fails. It looks for
   `keyword`/`keywords`/`query`/`search term`/`term`/`kw`, or takes a single headerless column.
   ```bash
   uv run SKILL_DIR/scripts/enrich_keywords.py estimate <file.csv> [--location-code 2702]
   ```

3. **Run.** Output goes to the report bucket:
   ```bash
   uv run SKILL_DIR/scripts/enrich_keywords.py run <file.csv> \
     --out-dir reports-enrich-dataforseo-csv-keywords/<slug>-<YYYYMMDD-HHMM>
   ```
   The estimate includes a worst-case figure for the difficulty step; the real cost is usually
   far less. If the estimate is
   over $1, tell the user the number and re-run with `--max-cost <n>` only after they agree.

4. **If it timed out** (default 15 min of polling): `uv run ... resume --out-dir <same dir>`.

5. **Report back** briefly from `manifest.json` + `enriched.csv`: rows, how many have volume,
   cost, top keywords by volume. Always state these caveats:
   - **`variant_group_size` > 1** means Google gave close variants one shared number
     (`fixed deposit singapore` = `sg fixed deposit` = 27,100). **Never sum those rows.** Count
     each group once before quoting a total. `total_volume_raw` in the manifest is the
     un-deduped upper bound.
   - **CPC is USD** even for SG locations (×~1.35 for SGD).
   - **Report CPC as a range, not one number.** `cpc` is the 12-month average actually paid.
     `low_top_of_page_bid` / `high_top_of_page_bid` are the ~20th / ~80th percentile bids that
     won a top-of-page slot. Budget off the high bid. Bids are sparser than `cpc` (on a niche
     B2B list: 18 of 113 keywords with volume had a bid range, 38 had a CPC), so say how many
     rows each figure covers.
   - `no_data` = Google has no volume for that string (too rare or nonsense). It is not an error.
   - **10/mo with no CPC** is Google's floor bucket, so read it as "rare", not "10". The variant
     flag ignores these rows on purpose.

## Output (`<out-dir>/`)

- `enriched.csv`: every original row and column, in order, plus `search_volume, cpc,
  competition, competition_index, low/high_top_of_page_bid, keyword_difficulty, search_intent,
  trend_3m_pct, monthly_searches, variant_group_size, dfs_status`
  (`ok` / `no_data` / `rejected:<why>` / `missing`)
- `manifest.json`: mode, location, actual cost, counts
- `input.csv`: copy of the source

## Tests

```bash
uv run --with pytest --with requests --with python-dotenv pytest -q -p no:cacheprovider SKILL_DIR/scripts/tests
```
Offline. No API calls.
