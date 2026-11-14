---
name: opinion-reddit
description: Analyze Reddit opinions on any topic with subreddit discovery, structural awareness, and cross-community comparison. OAuth2 version — requires REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET env vars. Use when the user asks what Reddit thinks about something, Reddit opinions, Reddit reactions, or Reddit sentiment on a topic.
allowed-tools: Read, Write, Agent, Bash(python *), Bash(python3 *), Bash(mkdir *), Bash(rm *), Bash(cut *), Bash(cat *), Bash(wc *), Bash(grep *), Bash(head *), Bash(tail *), Bash(ls *), AskUserQuestion
---

# Reddit Opinions (OAuth)

**Tuned against:** Opus 4.8 (2026-08)

Analyze what Reddit thinks about a topic by discovering relevant subreddits, searching threads, fetching comments, and synthesizing a report. Unlike HN (single feed, truth-seeking), Reddit has thousands of communities with different cultures — cross-subreddit comparison is a first-class feature.

**Key difference from HN analysis:** Reddit engagement signals include jokes, memes, and heavily-downvoted takes. Keep ALL of them — high-upvote humor reveals community identity, negative scores reveal community rejection, and controversial markers reveal fault lines. This is engagement analysis, not truth-seeking.

---

## Step 0 — OAuth and permissions

Needs Reddit OAuth2 credentials in `.env` in the skill directory. `grep -c REDDIT_CLIENT .env` — if the file is missing or the values still contain `your_`, tell the user:

> **Reddit OAuth2 credentials needed.** Go to https://www.reddit.com/prefs/apps → "create another app" → type **script**, redirect URI `http://localhost:8080` → copy the 14-char **client_id** (under the app name) and the **client_secret** into `.env` (copy `.env.example`). Then re-run.

**Wait for confirmation before proceeding.** The scripts load `.env` themselves — no exporting. On macOS use `python3`; there is no `python` alias.

Also check `.claude/settings.local.json` `permissions.allow` for `Bash(cat:*), Bash(cut:*), Bash(wc:*), Bash(head:*), Bash(tail:*), Bash(sed:*), Bash(sort:*), Bash(tr:*), Bash(ls:*)` and ask once to add any that are missing. This skill always runs in **Deep mode** — a full report in `reports-opinion-reddit/` with `threads.tsv`, `comments.txt`, `report.md`. There is no chat-only variant.

---

## Step 1 — Design search approach (YOUR JUDGMENT)

Think about the user's topic. You need TWO things:

1. **Candidate subreddits** — communities where this topic is discussed
2. **Search queries** — 3-5 short keyword variations

### Subreddit selection

Brainstorm 5-8 candidates across four roles: the **primary** sub (obvious home), **adjacent** ones (same topic, different stake — career, ops, senior), a **contrarian/niche** one, and a **general** one where the topic surfaces for a lay audience.

**Subreddit bias is a feature, not a bug** — it is what makes the cross-sub comparison worth anything. Name the bias you expect from each before you search (technical correctness vs career anxiety vs senior cynicism vs junior optimism vs consumer impact), then check whether the corpus bears it out.

### Query design

**Keep queries to 2-3 words** — Reddit search matches individual words and long queries return noise. Mix the direct topic name, the jargon this crowd actually uses, and the controversy framing. Plain keywords, no subreddit-specific syntax.

Example for "AI replacing developers" — subs: programming, cscareerquestions, ExperiencedDevs, webdev, MachineLearning, technology; queries: `"AI replacing developers"`, `"copilot productivity"`, `"LLM coding jobs"`, `"vibe coding"`.

---

## Step 1.5 — Discover and validate subreddits (SCRIPT)

Validates your candidates and finds ones you missed:

```bash
python SKILL_DIR/scripts/discover_subreddits.py programming cscareerquestions ExperiencedDevs webdev \
  --search "AI coding" "vibe coding" --similar
```

`--search Q...` queries Reddit's subreddit directory, 1 API call each. `--limit N` / `--max-recs N` default to 10.

**Skip `--similar`.** It calls `/api/similar_subreddits` and has returned noise for ~15 consecutive runs, including 100% garbage on B2B seeds; it also inherits and amplifies pollution from a bad seed set, so a wrong seed poisons the whole output. Spend the call on a third `--search` instead.

**`--search` has its own homograph problem** — the query is matched against subreddit names and descriptions, so a generic term lands in an unrelated community. Confirm each returned sub is about your subject before seeding it.

Output TSV: `name, subscribers, description, status, flags, source`, where `source` is `seed | search | similar`. Drop anything banned, removed, not-found or private; flag quarantined/NSFW to the user; keep sub-10K subs only if you want the niche signal.

---

## Breakpoint — Confirm subreddits and angle with the user

Present the validated subreddits (name, subscribers, status) with your recommended 3-5 marked, the angle in 1-2 sentences, and the planned queries. Ask: *"Does this subreddit selection and angle look right, or should I adjust?"* **Wait for the response.** Re-validate any subreddit they add.

Skip this breakpoint when the harness is autonomous, the user's directive is already specific, or their own instructions forbid pushing decisions back — state the angle inline instead and record the curation in the report's method note.

---

## Step 2 — Search and select threads (SCRIPT, then YOUR JUDGMENT)

### Create project folder

Create a timestamped project folder:

```bash
TIMESTAMP=$(python -c "from datetime import datetime; print(datetime.now().strftime('%Y%m%d-%H%M'))")
mkdir -p reports-opinion-reddit/<topic-slug>-$TIMESTAMP
```

Slugify the topic: lowercase, hyphens, no special chars, then append the timestamp (e.g. "AI replacing developers" -> `ai-replacing-developers-20260314-1203`). Use this full timestamped name as `<topic-slug>` for all subsequent steps.

### Run search

```bash
python SKILL_DIR/scripts/search_reddit.py "query one" "query two" "query three" --subreddits programming cscareerquestions ExperiencedDevs | python SKILL_DIR/scripts/select_threads.py reports-opinion-reddit/<topic-slug>/threads.tsv
```

**`--sort` picks what the API returns; it does NOT pick what survives.** Lines 168-169 of `search_reddit.py` re-sort the pooled results by comment count unconditionally, then hard-cap at the top 50 — so `--sort top` and `--sort relevance` cannot on their own fix megathread bias. The cap eats the topical threads before `select_threads.py` ever sees them, and no later `--keep` recovers a row that was never written. **`--title-any` is the only lever that acts before the cap.** Values: `comments` (default), `top`, `relevance`, `new`; `--time all|year|month|week|day`; `--per-query N` (there is no `--limit`, and no `--exclude` — that one belongs to `select_threads.py`, after the pipe).

**The 50-row cap is shared across every subreddit in the call.** A genuinely new population — another sub, platform, country or tier — needs its **own `search_reddit.py` call**, never an `--append` onto a saturated pool. Tee each raw round to `scratch/rN.tsv` too, so the rows below the cap stay available to a later `--keep`.

**`--title-any WORD...` — title-keyword filter. USE THIS for NICHE / PRODUCT-CATEGORY topics.**
`search_reddit.py` sorts the entire result pool by comment count and hard-caps at the top 50 **before** anything reaches `select_threads.py`. So for a niche/category topic pulled from large general subs (e.g. r/singapore, r/askSingapore), viral social megathreads ("marriage", "having kids", politics) crowd out the actually-topical threads, which get discarded at the search stage — and no downstream `--keep` can recover them (they were never written to the file). Fix: pass `--title-any` with on-topic keywords (instruments, product/brand names, use-case phrases) to keep only title-matching posts **before** the cap. Pair with `--sort relevance`. Example:
```bash
python SKILL_DIR/scripts/search_reddit.py "T-bills" "cash management" "fixed deposit" --subreddits singaporefi askSingapore singapore --sort relevance \
  --title-any "t-bill" "fixed deposit" "cash management" "money market" "ssb" "savings account" "where to park" "emergency fund" \
  | python SKILL_DIR/scripts/select_threads.py reports-opinion-reddit/<topic-slug>/threads.tsv --top 40 --min 8
```
This flips results from mostly-viral-noise to nearly-all-topical in one shot. Broad topics (e.g. "SG approach to personal finance") do NOT need it — there the comment-count bias is a feature. Omit the flag = original behavior. (Added 2026-06-08 after 5+ sessions hit the megathread-bias wall.)

**When does a DEDICATED sub still need `--title-any`? Use this 2×2 (refined 2026-07-30 after the rule as written cost a round).** The earlier note said "run the bullseye sub with NO `--title-any` — the sub IS the filter." That is only half true:

| | topic IS the sub's core subject | topic is a NICHE sub-topic |
|---|---|---|
| **dedicated sub** (r/FacebookAds, r/TikTokAds) | **no** `--title-any` — the sub is the filter | **`--title-any` REQUIRED** |
| **general sub** (r/marketing, r/singapore) | `--title-any` required | `--title-any` required |

The tell: **would the sub's own top megathreads answer your question?** If not, filter. Example: "Meta app-promotion objectives" in r/FacebookAds matched the *platform* but not the *subject* — that sub's default topic is ecom/DTC, so an unfiltered round returned 50 generic "I spend $400K/mo on Meta" megathreads at 100% on-platform / ~0% on-topic, and the app threads were capped out before selection. Adding `--title-any "app install" "app promotion" "installs" "mobile app" "cpi "` flipped it to ~95% topical in one call.

**Keyword-sense caution (2026-07-21):** the matcher is a plain substring `in` check, so a single *overloaded* word floods the pool with its WRONG sense and no downstream `--keep` can recover the real threads (they were capped out before selection). Observed: `"flow"` in r/writing → flow-STATE/productivity threads, not prose-that-flows; `"flesh out"` → flesh-out-CHARACTERS, not sparse prose; `"understand"`/`"difficult"` in r/books → "name the hardest book" LIST threads, not method threads. **Prefer distinctive multi-word tokens** (`"purple prose"`, `"sentence variety"`, `"active voice"`, `"how to read a book"`, `"t-bill"`) over single generic words (`flow`, `understand`, `difficult`, `flesh out`). Before adding a craft/emotion word, ask what else it means in that sub.

**A distinctive multi-word token is NOT safe when rival PLATFORMS ship the same product name.** Different failure from the one above — the token is precise and still returns the wrong platform, because ad vendors copy each other's feature names. `"audience network"` returns Microsoft and LinkedIn threads; `"in-stream"` returns YouTube; `"marketplace"` returns Shopee/TikTok-Shop selling threads, not the Facebook placement. On any multi-platform ad topic (`advantage+`, `performance max`, `smart bidding`, `audience network`, `in-stream`, `overlay`), pair the feature token with a platform token in `--title-any`, or budget a prune round — and note that the wrong-platform hits are themselves evidence the term is not owned by the platform you asked about.

**Rate limiting note:** With OAuth, rate delays are 1s instead of 6s. For 3 subreddits x 3 queries = 9 calls = ~9 seconds (vs ~54s unauthenticated).

Read the printed summary. **Review the selected threads:**
- Are the titles relevant to the user's actual question?
- Are there enough threads (ideally 5-10)?
- Do the threads have substantial discussion (50+ comments is ideal)?
- Note the `[r/subreddit]` tags — is the mix of communities good?
- Self-posts show `[self]` — these tend to have more personal experiences

**If threads look off-topic or too few:** Same iterative curation as HN:

```bash
python SKILL_DIR/scripts/select_threads.py <file>.tsv --keep abc123 def456          # prune to the good ones
python SKILL_DIR/scripts/search_reddit.py "new query" --subreddits other_sub \
  | python SKILL_DIR/scripts/select_threads.py <file>.tsv --append                  # then refill
```

Over-indexed on one subreddit? `--append` targeting the under-represented one. All threads old? Add `--time year` (or `month`) plus `--sort new` on the append round. `--min`, `--top` and `--exclude` work as on HN.

**`--append` is a no-op when the file is already at cap.** Retention keeps existing threads first; if the file already holds `--top` (default 50) threads and the incumbents have more comments than every new candidate, the append adds 0 rows ("N retained + 0 new"). To actually make room, pass a larger cap on the append call, e.g. `... | select_threads.py <file> --append --top 65`.

### Breakpoint — Confirm thread selection with the user

List the selected threads marked relevant / off-topic with subreddit and a one-line reason, say how many you'll keep, then ask: *"Re-search, adjust the subreddit mix, or proceed?"* **Wait for the response.** Same skip conditions as the first breakpoint.

---

## Step 3 — Fetch comments (SCRIPT)

Fetch the full comment trees for all selected threads:

```bash
python SKILL_DIR/scripts/fetch_reddit_comments.py $(cut -f1 reports-opinion-reddit/<topic-slug>/threads.tsv | tr '\n' ' ') > reports-opinion-reddit/<topic-slug>/comments.txt
```

**Rate limiting note:** With OAuth, each thread fetch has a 1s delay. For 10 threads = ~10 seconds (vs ~60s unauthenticated).

This saves all comments as structured plain text preserving the reply tree. Each comment is annotated with depth, reply count, score, OP status, and controversiality. Thread headers include a structural profile and TOP VOICES section.

### Step 3b — Fetch POST BODIES (do not skip on method/playbook topics)

`fetch_reddit_comments.py` captures **comments only**. Any thread whose value lives in the OP's body — "script included", "real numbers inside", "here's what I learned running 43 campaigns", "here are the top performing concepts" — arrives **hollow**, and `[self]` posts are exactly what `select_threads.py` favors. You end up reading the discussion *around* a list you cannot see.

```bash
# only threads whose TITLE advertises body content (numbers, scripts, frameworks, "here's how"):
python SKILL_DIR/scripts/fetch_selftext.py --from-tsv reports-opinion-reddit/<topic-slug>/threads.tsv --title-promises \
  > reports-opinion-reddit/<topic-slug>/selftexts.txt

# or specific ids / a score floor:
python SKILL_DIR/scripts/fetch_selftext.py <id> <id> > selftexts.txt
python SKILL_DIR/scripts/fetch_selftext.py --from-tsv threads.tsv --min-score 40 > selftexts.txt
```

Bodies preserve line structure (they are usually lists). ~1 API call + 1s per thread. Read this file **before** the condensed comments — it is the highest value-per-token artifact in the whole run, and it routinely contains the claim the comments are arguing about.

**It also catches headline-vs-body fraud.** 2026-07-30: a +478 post titled "The cold call opener that gets me past gatekeepers **42%** of the time" turned out to never mention gatekeepers or 42% anywhere in its body — the body reported a 16% connect rate and opener results of 30/22/14%. Invisible without this step.

### Step 3c — Provenance forensics (mandatory on any recommendation-shaped topic)

For "who should I hire" / "what tool" / "how do I get clients" topics, a corpus can be topically perfect and still be mostly vendors talking. Run this **before** writing:

```bash
python SKILL_DIR/scripts/forensics.py comments.txt --validate "<a string you have READ in the file>"
python SKILL_DIR/scripts/forensics.py comments.txt --validate "x" --pass dominance --by-threads
```

Four passes: **dominance** (whose voice *is* the consensus), **floods** (many comments, one depth, max_score ≤1 = spam flood), **templates** (unsubstituted `[agency name]` placeholders), **types** (promo vs name-drop vs advice score distributions). Valid `--pass` values are `all|dominance|floods|templates|types|entities` — `type_scores` is NOT one of them and errors out.

`--by-threads` is a different and equally important view: ranking by raw comment count surfaces OPs working their own AMA thread (normal, healthy); ranking by **thread spread** surfaces the account that turns up everywhere at depth 0 and never replies — the vendor signature. Always look at both.

**Then DUMP the top-spread account — ranking only nominates, the dump convicts:**

```bash
python SKILL_DIR/scripts/dump_author.py comments.txt --author <top_spread_acct> --max-chars 300
python SKILL_DIR/scripts/dump_author.py comments.txt --author <acct> --numbers-only   # diff their stats across threads
```

Prints per-account thread spread, depth set, and score min/max/mean, then every comment with its thread title. `--numbers-only` keeps only comments containing digits — the automated form of the vendor-contradiction check (dump one account's numbers and diff them across posts).

**What you are looking for — three distinct account shapes, none of which the aggregate view separates:**
- **Vendor / plug:** one product name, depth 0, never replies, score ~1.
- **Spam flood:** N comments, single depth, `max_score: 1`, near-identical text.
- **LLM answer-bot (2026-07-30):** appears in a *majority* of threads (record: **71 of 123 = 58%**), depth 0-2, fluent confident on-topic advice, light punctuation, never sustains an argument (whole comments reading just "Yes" / "You are welcome"), and **gives contradictory answers to the same question in different threads.** This is the dangerous one: its advice *is* the apparent consensus, so frequency-ranking the corpus makes it your main source. Restrict cited claims to accounts that supplied numbers or sustained a reply chain.

**Cheapest bot conviction available: grep a suspect account for vocabulary from a DIFFERENT domain than the sub.** An unattended bot eventually answers the wrong thread — one posted restaurant-job advice ("Your experience in the kitchen sounds like a tough ride") into a thread about CPI scaling. That single artifact is unambiguous where score/depth patterns are only suggestive.

**Deletion rate per subreddit — use the script, do not hand-parse the headers:**

```bash
python SKILL_DIR/scripts/deletion_rate.py comments.txt              # per subreddit
python SKILL_DIR/scripts/deletion_rate.py comments.txt --by-thread  # per thread
```

A high removal rate is a moderation/spam signal telling the reader which sources to discount. A 6.8× spread between two subs in one corpus (31.2% vs 4.6%) has been a headline finding on its own.

**Same-text-across-accounts is the cheapest astroturf tell** — cheaper and more reliable than score, depth or account age:

```bash
python SKILL_DIR/scripts/detect_duplicate_comments.py comments.txt --flood-min 3
```

`--min-len` sets the length floor, `--prefix` the comparison window.

---

### Step 3d — Count the user's own goal word FIRST (scope-absence check)

Before analyzing, run `count_terms.py` on **the literal noun the user asked about**. If it comes back near zero, the corpus is about something adjacent to their question, and the report's first job is to say so plainly rather than quietly analogising.

```bash
python SKILL_DIR/scripts/count_terms.py comments.txt --validate "<a string you have read>" --terms "<user's goal noun>" "<its plural>" "<vertical name>"
```

One run asked about app **deposits**; the corpus returned `deposit` 1, `deposits` 0, `banking` 0 across 1,197 comments — it was a corpus about installs and subscriptions. Saying so in the opening paragraph beat a confident report that pretended otherwise. Also count the make-or-break step in the user's vertical that generic corpora never mention.

**`count_terms.py` matches WHOLE WORDS (`\b`), unlike `--title-any`, which is a substring check.** Do not carry a token list between them. Four false-zero classes to re-run before any zero becomes a claim: **punctuation** (`advantage+`, `smart+`, `c++` all return 0), **truncated stems** (`consolidat`, `hallucin`, `productiz` — 0, because there is no word boundary), **hyphenation** (`lethal trifecta` misses `lethal-trifecta`), and **plurals** (`markup` vs `markups`). Also check the count is not inflated by a username containing the term.

**Distinct ACCOUNTS, not mentions, is the adoption metric.** Read the accounts column: mentions ÷ accounts above ~3 is one enthusiast; near 1.0 is real spread.

### Step 3e — The rest of the corpus toolkit

These exist. Reach for them instead of hand-rolling a grep — every one was built because a grep gave a wrong answer.

**Slice the corpus** (cross-sub comparison is this skill's headline feature, but every counting script reads a corpus as one blob — so cut it first):

```bash
python SKILL_DIR/scripts/split_by_subreddit.py comments.txt --outdir slices/     # one file per sub
python SKILL_DIR/scripts/split_corpus.py comments.txt --groups NAME:id,id --out-dir slices/
python SKILL_DIR/scripts/filter_comments.py comments.txt --any "term" "term" --out sub.txt
```

Note the flag names differ from the HN skill's `split_corpus.py`: here it is `--groups` and `--out-dir`. `filter_comments.py` also takes `--regex`, and drills into a sub-theme without re-running the pipeline.

**Count across corpora:**

```bash
python SKILL_DIR/scripts/count_terms_multi.py a.txt b.txt --terms X Y --per-corpus --validate "<string you read>"
python SKILL_DIR/scripts/compare_corpora.py a.txt b.txt --terms X Y --labels topic shoptalk --validate-a "<s>" --validate-b "<s>"
python SKILL_DIR/scripts/count_clusters.py comments.txt --group price cost pricing --group speed fast latency --scores --validate "<s>"
```

`count_terms_multi` asks "does this term exist in the DOMAIN" where `count_terms` asks "in THIS corpus". `compare_corpora` normalises for size, which is what separates *discussed* from *used*. `count_clusters` counts distinct **people** and **threads** per idea rather than raw hits — use it whenever one enthusiast could inflate a tally. Its `--clusters` takes a **JSON file**; the inline form is the repeatable `--group LABEL term term`. Build clusters loose to discover, then re-run strict to publish — loose synonym lists have inflated a tally by up to 4×.

**Cross-check any new or unfamiliar parser against `count_terms.py` on one shared term before trusting its numbers.** `extract_domains.py` shipped reporting 139 where `count_terms` said 6, and only the diff caught it.

**Find the evidence:**

```bash
python SKILL_DIR/scripts/find_receipts.py comments.txt --require-mechanism --validate "<s>"
python SKILL_DIR/scripts/extract_claims.py comments.txt --pair spend roas --validate "<s>"
python SKILL_DIR/scripts/score_extremes.py comments.txt --top 15 --bottom 15 --validate "<s>"
python SKILL_DIR/scripts/pillar_quotes.py comments.txt --pillar "buyers compare X" --validate "<s>"
python SKILL_DIR/scripts/extract_domains.py comments.txt --min-accounts 2 --context
python SKILL_DIR/scripts/analyze_intensity.py comments.txt
python SKILL_DIR/scripts/dump_thread.py comments.txt <id> --tree
```

`find_receipts` pulls comments carrying a real number, `--require-mechanism` restricting to first-person accounts. `extract_claims` cross-tabulates quantified claims — `--pair` normalises one by the other, which is what un-sticks a corpus that has argued for years without resolving. `score_extremes` prints top **and** most-downvoted in one pass, because on craft topics the top-scored comments are frequently content-free. `extract_domains` ranks named tools/vendors by **distinct accounts**, not mentions. `analyze_intensity` ranks threads by genuine argument intensity, separating a real debate from a broad-but-shallow list thread. `dump_thread` prints one thread whole (`--tree` or score-ranked) instead of a `grep -A` that truncates mid-body.

**Nine scripts take `--validate "<a string you have actually read in the file>"`** — `count_terms`, `count_terms_multi`, `count_clusters`, `compare_corpora` (as `--validate-a`/`--validate-b`), `extract_claims`, `find_receipts`, `pillar_quotes`, `score_extremes`, `forensics`. On `extract_claims` and `compare_corpora` it is **required**, not optional. Always pass it: it is what catches a parser that silently matched zero comments and would otherwise hand you a confident table of zeros.

**Take the validate string from a COMMENT BODY, never from a thread title or a `STRUCTURE:` /`TOP VOICES:` line.** A title string is the one input that validates inconsistently across the toolkit: `count_terms` accepts it (its parser leaks header blocks into the previous comment — see `BUGS.md`), while `forensics` and `find_receipts` reject it as `PARSER IS BROKEN`. Both readings are misleading — the first hides the leak, the second sends you debugging a script that is working. Grab the string off a `[d:N r:N s:N] author:` line.

## Step 4 — Analyze

**Delegate this step to a subagent** using the Agent tool. This keeps the heavy comment analysis out of the main context window.

**Pass data inline ONLY for a small corpus — under ~10K tokens.** Below that, reading the files yourself and embedding them in the prompt removes the agent's slow Read round-trips and is a clear win. Above it the inlining itself becomes the bottleneck and has failed outright (one 69K-token `comments.txt` blew up this way). **For anything larger: condense first, then have the agent file-read the condensed corpus** — that is the reliable path, and it supersedes the blanket "always inline" rule this file carried for months.

**BIG CORPUS (>600KB comments.txt) — condense first, then analyze yourself.** Past ~1MB, a subagent that paged-reads the file reliably dies mid-run ("Connection closed mid-response" / "stalled: no progress for 600s" — the 10+ Read round-trips are the flaky path; observed on a 1.18MB / ~5,650-comment oil corpus, 2026-07-21). Fix: `python3 SKILL_DIR/scripts/condense_comments.py comments.txt --top-per-thread 30 --out comments-condensed.txt` keeps each thread's 30 highest-score comments (+ all headers), typically shrinking to ~200KB while preserving every fault-line/consensus/quotable comment. **Use `--top-per-thread` (balanced), NOT a global `--min-score`** — a global threshold starves small niche-sub threads (top comment s:5-8) while the huge event threads keep everything, destroying cross-sub balance. Then read the condensed file yourself in ~4 chunks and write the report directly (most reliable), or hand the smaller file to a subagent.

**Before reading it yourself, map it.** `python SKILL_DIR/scripts/thread_map.py comments-condensed.txt` prints each thread's line range, kept/total comment count, score, subreddit and title, then a **READ PLAN** of `offset`/`limit` pairs sized to fit under the Read cap — paste them straight into `Read`. This replaces both the hand-typed `grep -n "^=== THREAD"` offset map and the `awk` join against `threads.tsv` for score/comments; the corpus headers already carry those, so no join is needed. Size the chunks with `--budget`, and pass `--skip <ids>` to drop threads the Step 3d/3e count passes already characterised. Prefer this over guessing a fixed line budget: NOTES.md records the 340-400 line figure failing on a corpus whose TOP VOICES blocks inflated line length, and the plan is sized by characters rather than lines.

Build the prompt by reading `threads.tsv` and `comments.txt` yourself and pasting both into the prompt body under "Here is the thread list:" / "Here are the comments:", followed by the instructions below.

### Analysis subagent prompt

> Here is the thread list:
> [INLINE threads.tsv content]
>
> Here are the comments:
> [INLINE comments.txt content]
>
> Write a structured opinion report to `reports-opinion-reddit/<topic-slug>/report.md` about: **[topic name]**
>
> Start the file with the YAML frontmatter block from `_SYSTEM_NOTES/REPORT-FRONTMATTER.md` (the parent passes you the user's question verbatim and the run timestamp for `question` / `run_at`).
>
> The report has two halves: **Summary** (what people said) and **Insight** (what it means). Both are mandatory.
>
> Open with a header: `# Reddit Opinions: [Topic]`, then **Generated** (YYYY-MM-DD HH:MM), **Subreddits analyzed**, **Threads analyzed**, **Total comments**, then `---`.
>
> **Part 1 — Summary**
> 1. **Opening** — overall sentiment in 2-3 sentences. Positive, negative, divided? Dominant tone?
> 2. **Key Themes (4-7)** — each a heading, 2-4 sentences, 1-3 quotes attributed as: *"exact words"* — u/username [r/subreddit]
> 3. **Contrarian / Uncommon Takes** — 2-4 minority opinions with quotes
> 4. **Engagement Signals** — high-upvote jokes, memes and one-liners with scores. What this crowd laughs at and mocks is its identity.
>
> **Part 2 — Insight.** Go beyond "people said X": *what would a smart person learn from these comments that they couldn't get from knowing the topic exists?*
> 5. **Thread Shape** — reaction pool (shallow, wide) or real debate (deep chains)? What share are zero-reply leaves? Say what that implies before interpreting content.
> 6. **Cross-Subreddit Comparison** — mandatory with 2+ subs. Compare dominant narrative, tone and expertise. Who is most nuanced, who most polarized?
> 7. **Tensions & Contradictions** — use the tree to separate arguments that actually met from parallel monologues.
> 8. **The Fault Lines** — the 2-3 comments with the most engagement AND most polarized scores, plus `[controversial]` and heavily-downvoted takes. Rejection is data.
> 9. **Top Voices** — from the TOP VOICES headers. Depth spread separates a drive-by from a debater. Note OP engagement.
> 10. **What's Missing from the Debate** — what did NO commenter raise? *(This is the next run's research brief — be specific.)*
> 11. **Who's Actually Right (and Why)** — make a call and defend it.
> 12. **So What** — 3-5 concrete recommendations.
> 13. **Sources** — each thread as a link with subreddit, score and comment count.
>
> **Structural awareness.** Comments are annotated `[d:N r:N s:N]` — depth, direct replies, score.
> - High `r:` = fault lines. High positive `s:` = consensus; negative = rejection. Both are signal.
> - `[controversial]` = roughly equal up/down votes — the sharpest fault lines. `[OP]` = original poster; track their engagement.
> - Deep chains (d:5+) = genuine exchange — but check what the chain is ABOUT and whether it converged before citing it. Depth measures engagement, not yield.
> - **Zero-reply substantive comments are payload, not a footnote.** On operational and advice topics, invert the score heuristic: the comment carrying a procedure, a number or a table reliably gets ignored while the comment carrying a stance gets the thread.
> - Jokes with high scores are identity signals — put them in Engagement Signals, not Themes.
>
> **Provenance.** Tier every claim: first-person use / recommendation / vendor-author. Flag any account whose advice *is* the apparent consensus. Date-flag age-sensitive claims.
>
> **Weight of evidence — never conclude on thin data.** Before any claim is promoted to a theme, a headline, or "the finding," state what backs it: how many DISTINCT accounts and threads said it. One well-phrased comment is an anecdote, not a finding — quote it as a voice, never elevate it to consensus (a single upvoted quote that reads like the point is the classic trap). When a conclusion rests on 1-2 comments or a single thread, label it explicitly as thin/suggestive and say what would confirm it. Prefer a count ("N of M accounts") over an adjective ("many"/"most"). If the corpus is too thin to answer the question, say so plainly rather than inflating the strongest quote — a stated gap is a valid result, not a failure.
>
> **Quoting rules:** exact words, always attributed with username and subreddit, never fabricated. **Paste from the corpus; never retype.** Keep any `*emphasis*`, `**bold**`, `[1]` or Reddit **superscript** (`^each ^word ^carets`, common in asides and punchlines) markers inside the span or truncate before them — this skill's verifier does NOT fold quote characters, so an inner quote, a bold run or a caret breaks the match. Never ellipsis-join two different comments. Make each fragment at least 6 words or 40 characters so it is unique. A comment beginning with `> ` is quoting someone else — attribute to the person quoted.
>
> Return a 2-3 sentence summary of overall sentiment AND a 1-2 sentence highlight of the most surprising structural or cross-subreddit insight.

Once the subagent finishes, print:

### Artifacts

- `reports-opinion-reddit/<topic-slug>/report.md` — analysis report
- `reports-opinion-reddit/<topic-slug>/threads.tsv` — selected threads
- `reports-opinion-reddit/<topic-slug>/comments.txt` — raw comment data

### Verify quotes

After the subagent returns, spot-check the load-bearing quotes with the UTF-8-safe verifier (Bash `grep` can abort on smart quotes/em-dashes in comments.txt):

```bash
# Targeted (recommended) — pass the specific quotes you plan to surface:
python SKILL_DIR/scripts/verify_quotes.py reports-opinion-reddit/<topic-slug>/comments.txt --quotes "first quote" "second quote"

# Auto-extract — pulls every *"..."* quote from the report (more false positives on bold labels/headings; see NOTES):
python SKILL_DIR/scripts/verify_quotes.py reports-opinion-reddit/<topic-slug>/comments.txt --report reports-opinion-reddit/<topic-slug>/report.md
```

Each quote prints `OK` with the matched line and actual author (compare against the report's attribution) or `MISS`. Ellipsized quotes (`...`/`[…]`) are matched as in-order fragments within one comment. Fix or drop any `MISS` before presenting.

---

## Edge Cases

- **No results from search:** Reddit search is notoriously mediocre. Retry with shorter/simpler queries. Try `--sort top` instead of `--sort comments`. If the topic is very niche, search globally without `--subreddits` to cast a wider net.
- **Too few threads pass the filter:** Lower `--min` to 3 or even 1. Niche topics may only have 1-2 good threads — that's fine, just note the limited sample.
- **Rate limiting (429 errors):** The scripts handle this with automatic 30-second backoff and retry. OAuth allows 60 req/min — much more headroom than unauthenticated.
- **Token expiry:** auto-refreshed. `reddit_auth.py` uses whatever `expires_in` the API returns (observed: 86400s / 24h; the 3600 in the code is only a fallback default) and refreshes 60s early. No manual intervention.
- **Windows `UnicodeEncodeError: charmap`** on any script that prints comment bodies — `dump_author.py`, `score_extremes.py`, `find_receipts.py`, `filter_comments.py`. Prefix `PYTHONIOENCODING=utf-8`. The failure is partial: the first block prints, then it dies mid-item on the first emoji.
- **Empty or deleted threads:** The fetch script handles these gracefully. If a thread returns zero comments, skip it in your analysis.
- **Very large threads (500+ comments):** The JSON API caps at ~500 comments per request (93% coverage in testing). Top/best comments surface first, which is ideal for engagement analysis. Note the coverage in the STRUCTURE header.
- **Conflicting opinions across subreddits:** This is expected and the whole point. Cross-subreddit comparison is the unique value-add of Reddit analysis vs. HN.
- **All results from one subreddit:** Re-search with `--append` targeting other subreddits specifically. Cross-subreddit diversity is more important than volume.
- **Private or quarantined subreddits:** The discovery script flags these. Don't try to search them — suggest alternatives to the user.
- **Missing credentials:** The auth module prints a clear error with setup instructions if REDDIT_CLIENT_ID or REDDIT_CLIENT_SECRET are not set.
