# /// script
# requires-python = ">=3.10"
# dependencies = ["requests", "python-dotenv"]
# ///
"""Enrich a CSV of keywords with DataForSEO search volume / CPC / competition.

Run with uv (deps install themselves, nothing to pip):
  uv run enrich_keywords.py check
  uv run enrich_keywords.py estimate keywords.csv
  uv run enrich_keywords.py run keywords.csv --out-dir <dir>
  uv run enrich_keywords.py run keywords.csv --out-dir <dir> --mode overview
  uv run enrich_keywords.py resume --out-dir <dir>

Modes:
  ads       Default. Google Ads search_volume, STANDARD queue. $0.06 flat per task of <=1000
            keywords; results in ~1-5 min. Asks Google directly, so it has the full long tail.
            Then (unless --no-difficulty) Labs keyword_overview is called ONLY for keywords
            that came back with volume, adding keyword_difficulty + search intent for pennies.
  ads-live  Same, live. $0.09 per task. Use only when you can't wait.
  overview  Labs keyword_overview alone (<=700/task, $0.012/task + $0.00012/kw found). Cheaper
            on small lists BUT Labs is a pre-built database: on a niche B2B list it knew 45 of
            the 131 keywords Google Ads had volume for. Only for head-term lists.

Money guards: normalise + dedupe before sending; a 30-day local cache so a re-run never
pays twice for the same keyword; --max-cost refuses to spend past a ceiling; standard-queue
task ids are saved to pending.json BEFORE polling, so a timeout or crash is resumed for free.

Creds: DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD from the skill-dir .env, else the repo-root
.env. Loaded with override=True -- a stale OS env var otherwise shadows the file and 40100s.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if _s.encoding and _s.encoding.lower() != "utf-8":
        _s.reconfigure(encoding="utf-8")

BASE = "https://api.dataforseo.com"
SKILL_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = SKILL_DIR / "cache"
CACHE_TTL_DAYS = 30

# USD, from dataforseo.com/pricing (checked 2026-10-08). Actual cost is read back from
# each response's `cost` field and recorded in manifest.json; these are for estimates only.
PRICE = {
    "ads": {"per_task": 0.06, "per_kw": 0.0, "batch": 1000},
    "ads-live": {"per_task": 0.09, "per_kw": 0.0, "batch": 1000},
    "overview": {"per_task": 0.012, "per_kw": 0.00012, "batch": 700},
}
MAX_TASKS_PER_POST = 100
KEYWORD_COLUMNS = ("keyword", "keywords", "query", "search term", "term", "kw")

OUT_FIELDS = [
    "search_volume", "cpc", "competition", "competition_index",
    "low_top_of_page_bid", "high_top_of_page_bid",
    "keyword_difficulty", "search_intent",
    "trend_3m_pct", "monthly_searches", "variant_group_size", "dfs_status",
]


class DfsError(RuntimeError):
    pass


# ------------------------------------------------------------------ pure helpers

_ALLOWED = re.compile(r"[^\w\s'&.\-+/#$%]", re.UNICODE)


def normalise(raw: str) -> tuple[str, str]:
    """Return (normalised keyword, reject reason or ''). Mirrors what Google Ads accepts:
    lowercase, <=80 chars, <=10 words, no emoji / odd symbols."""
    kw = re.sub(r"\s+", " ", (raw or "").strip().lower())
    if not kw:
        return "", "empty"
    if _ALLOWED.search(kw):
        kw = re.sub(r"\s+", " ", _ALLOWED.sub(" ", kw)).strip()
        if not kw:
            return "", "only_symbols"
    if len(kw) > 80:
        return kw, "over_80_chars"
    if len(kw.split()) > 10:
        return kw, "over_10_words"
    return kw, ""


def estimate_cost(n: int, mode: str) -> tuple[int, float]:
    p = PRICE[mode]
    tasks = math.ceil(n / p["batch"]) if n else 0
    return tasks, round(tasks * p["per_task"] + n * p["per_kw"], 4)


def chunks(seq: list, size: int):
    for i in range(0, len(seq), size):
        yield seq[i:i + size]


def trend_3m_pct(monthly: list[dict]) -> str:
    """% change of the latest 3 months vs the 3 before. '' when not computable."""
    pts = sorted(
        (m for m in (monthly or []) if m.get("search_volume") is not None),
        key=lambda m: (m["year"], m["month"]),
    )
    if len(pts) < 6:
        return ""
    recent = sum(m["search_volume"] for m in pts[-3:])
    prior = sum(m["search_volume"] for m in pts[-6:-3])
    return "" if prior == 0 else f"{(recent - prior) / prior * 100:.0f}"


def monthly_str(monthly: list[dict]) -> str:
    pts = sorted(monthly or [], key=lambda m: (m["year"], m["month"]))
    return ";".join(f"{m['year']}-{m['month']:02d}:{m.get('search_volume') or 0}" for m in pts)


def from_ads_item(it: dict) -> dict:
    ms = it.get("monthly_searches") or []
    return {
        "search_volume": it.get("search_volume"),
        "cpc": it.get("cpc"),
        "competition": it.get("competition"),
        "competition_index": it.get("competition_index"),
        "low_top_of_page_bid": it.get("low_top_of_page_bid"),
        "high_top_of_page_bid": it.get("high_top_of_page_bid"),
        "keyword_difficulty": "",
        "search_intent": "",
        "trend_3m_pct": trend_3m_pct(ms),
        "monthly_searches": monthly_str(ms),
    }


def from_overview_item(it: dict) -> dict:
    ki = it.get("keyword_info") or {}
    ms = ki.get("monthly_searches") or []
    comp = ki.get("competition")
    return {
        "search_volume": ki.get("search_volume"),
        "cpc": ki.get("cpc"),
        "competition": ki.get("competition_level"),
        "competition_index": "" if comp is None else round(comp * 100),
        "low_top_of_page_bid": ki.get("low_top_of_page_bid"),
        "high_top_of_page_bid": ki.get("high_top_of_page_bid"),
        "keyword_difficulty": (it.get("keyword_properties") or {}).get("keyword_difficulty"),
        "search_intent": (it.get("search_intent_info") or {}).get("main_intent"),
        "trend_3m_pct": trend_3m_pct(ms),
        "monthly_searches": monthly_str(ms),
    }


def variant_groups(data: dict[str, dict]) -> dict[str, int]:
    """Google Ads returns one shared number for close variants ('sg reit etf' / 'reit etf
    singapore'). Same (volume, cpc, competition_index) with volume>0 => same pool. Summing
    them double-counts; this column lets the reader dedupe before quoting a total.
    Rows with no CPC are excluded: '10 searches, no CPC' is Google's floor bucket, shared by
    dozens of unrelated keywords, not a variant pool."""
    sig = lambda d: (d.get("search_volume"), d.get("cpc"), d.get("competition_index"))
    pooled = lambda d: (d.get("search_volume") or 0) > 0 and d.get("cpc") is not None
    counts = Counter(sig(d) for d in data.values() if pooled(d))
    return {k: (counts[sig(d)] if pooled(d) else 1) for k, d in data.items()}


# ------------------------------------------------------------------ csv io

def read_csv(path: Path, column: str | None) -> tuple[list[dict], list[str], str]:
    raw = path.read_text(encoding="utf-8-sig")
    try:
        dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",\t;")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.DictReader(raw.splitlines(), dialect=dialect))
    if not rows:
        raise DfsError(f"{path} has no data rows.")
    fields = list(rows[0].keys())
    if column:
        if column not in fields:
            raise DfsError(f"Column '{column}' not in CSV. Columns: {fields}")
        return rows, fields, column
    lower = {f.lower().strip(): f for f in fields}
    for c in KEYWORD_COLUMNS:
        if c in lower:
            return rows, fields, lower[c]
    # No header that looks like a keyword column: a 1-column file may be headerless.
    if len(fields) == 1:
        rows = [{fields[0]: line} for line in [fields[0]] + [r[fields[0]] for r in rows]]
        return rows, fields, fields[0]
    raise DfsError(f"Can't tell which column holds keywords. Pass --column. Columns: {fields}")


def collect_keywords(rows: list[dict], col: str) -> tuple[list[str], dict[str, str]]:
    unique: dict[str, None] = {}
    rejected: dict[str, str] = {}
    for r in rows:
        kw, why = normalise(r.get(col, ""))
        if why:
            rejected[r.get(col, "")] = why
        else:
            unique.setdefault(kw, None)
    return list(unique), rejected


# ------------------------------------------------------------------ cache

def cache_path(mode: str, loc: int, lang: str) -> Path:
    family = "overview" if mode == "overview" else "ads"
    return CACHE_DIR / f"{family}-{loc}-{lang}.json"


def load_cache(p: Path) -> dict:
    if not p.exists():
        return {}
    data = json.loads(p.read_text(encoding="utf-8"))
    cutoff = time.time() - CACHE_TTL_DAYS * 86400
    return {k: v for k, v in data.items() if v.get("_ts", 0) >= cutoff}


def save_cache(p: Path, cache: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------ REST

def load_creds() -> tuple[str, str]:
    from dotenv import load_dotenv, find_dotenv
    skill_env = SKILL_DIR / ".env"
    if skill_env.exists():
        load_dotenv(skill_env, override=True)
    else:
        load_dotenv(find_dotenv(usecwd=True), override=True)
    login, pwd = os.getenv("DATAFORSEO_LOGIN"), os.getenv("DATAFORSEO_PASSWORD")
    if not login or not pwd:
        raise DfsError(f"DATAFORSEO_LOGIN / DATAFORSEO_PASSWORD not set ({skill_env} or repo-root .env).")
    return login, pwd


def session():
    import requests
    s = requests.Session()
    s.auth = load_creds()
    s.headers["Content-Type"] = "application/json"
    return s


def call(s, method: str, path: str, body=None) -> dict:
    r = s.request(method, BASE + path, json=body, timeout=120)
    if r.status_code == 401:
        raise DfsError("401 from DataForSEO: credentials rejected. Check the .env values.")
    data = r.json()
    if data.get("status_code") != 20000:
        raise DfsError(f"{path}: {data.get('status_code')} {data.get('status_message')}")
    return data


def task_body(kws: list[str], loc: int, lang: str, mode: str) -> dict:
    b = {"keywords": kws, "location_code": loc, "language_code": lang}
    if mode == "overview":
        b["include_serp_info"] = False
    return b


# ------------------------------------------------------------------ commands

def cmd_check(_a) -> int:
    s = session()
    d = call(s, "GET", "/v3/appendix/user_data")
    res = d["tasks"][0]["result"][0]
    money = res.get("money") or {}
    print(f"CREDS OK  login={res.get('login')}  balance=${money.get('balance')}")
    return 0


def plan(a) -> tuple[list[dict], list[str], str, list[str], dict, dict]:
    rows, fields, col = read_csv(Path(a.csv), a.column)
    kws, rejected = collect_keywords(rows, col)
    cache = {} if a.no_cache else load_cache(cache_path(a.mode, a.location_code, a.language))
    todo = [k for k in kws if k not in cache]
    return rows, fields, col, todo, cache, rejected | {"_unique": len(kws)}


def print_plan(rows, col, todo, cache, rejected, a) -> float:
    unique = rejected.pop("_unique")
    tasks, cost = estimate_cost(len(todo), a.mode)
    print(f"CSV rows:            {len(rows)}  (keyword column: '{col}')")
    print(f"Unique keywords:     {unique}")
    print(f"Rejected (not sent): {len(rejected)}" + (f"  e.g. {list(rejected.items())[:3]}" if rejected else ""))
    print(f"Cached (free):       {unique - len(todo)}")
    print(f"To fetch:            {len(todo)} in {tasks} task(s)")
    print(f"Mode / location:     {a.mode} / {a.location_code} / {a.language}")
    print(f"Estimated cost:      ${cost:.4f}")
    if a.mode != "overview" and not a.no_difficulty:
        # Upper bound: Labs is only asked about keywords with volume, and bills only found ones.
        extra = estimate_cost(len(todo), "overview")[1]
        print(f"  + difficulty/intent: at most ${extra:.4f} (usually far less)")
        cost += extra
    return cost


def cmd_estimate(a) -> int:
    rows, _f, col, todo, cache, rej = plan(a)
    print_plan(rows, col, todo, cache, rej, a)
    return 0


def run_ads_standard(s, todo, a, out: Path, cache: dict, cpath: Path) -> float:
    pending = out / "pending.json"
    ids: list[str] = []
    batches = list(chunks(todo, PRICE["ads"]["batch"]))
    for group in chunks(batches, MAX_TASKS_PER_POST):
        d = call(s, "POST", "/v3/keywords_data/google_ads/search_volume/task_post",
                 [task_body(b, a.location_code, a.language, a.mode) for b in group])
        for t in d["tasks"]:
            if t["status_code"] != 20100:
                raise DfsError(f"task_post rejected: {t['status_code']} {t['status_message']}")
            ids.append(t["id"])
    cost = round(len(ids) * PRICE["ads"]["per_task"], 4)
    pending.write_text(json.dumps({"ids": ids, "mode": a.mode, "location_code": a.location_code,
                                   "language": a.language, "posted_cost": cost}), encoding="utf-8")
    print(f"Posted {len(ids)} task(s). Ids saved to {pending} (resume is free).")
    poll_ads(s, ids, a.timeout, cache, cpath)
    pending.unlink()
    return cost


def poll_ads(s, ids: list[str], timeout: int, cache: dict, cpath: Path) -> None:
    left, start, wait = list(ids), time.time(), 15
    while left:
        for tid in list(left):
            d = s.get(f"{BASE}/v3/keywords_data/google_ads/search_volume/task_get/{tid}", timeout=120).json()
            t = (d.get("tasks") or [{}])[0]
            code = t.get("status_code")
            if code == 20000:
                now = time.time()
                for it in t.get("result") or []:
                    cache[it["keyword"]] = from_ads_item(it) | {"_ts": now}
                for kw in t["data"]["keywords"]:  # sent but Google returned nothing
                    cache.setdefault(kw, {"search_volume": None, "_ts": now})
                save_cache(cpath, cache)
                left.remove(tid)
            elif code in (40601, 40602, 20100):  # handed / in queue / created
                continue
            else:
                raise DfsError(f"task {tid}: {code} {t.get('status_message')}")
        if left:
            if time.time() - start > timeout:
                raise DfsError(f"Timed out with {len(left)} task(s) still queued. "
                               "Run the `resume` command later; nothing is re-charged.")
            print(f"  {len(ids) - len(left)}/{len(ids)} tasks done, waiting {wait}s...")
            time.sleep(wait)
            wait = min(wait + 15, 60)


def run_live(s, todo, mode: str, loc: int, lang: str, cache: dict, cpath: Path) -> float:
    path = ("/v3/dataforseo_labs/google/keyword_overview/live" if mode == "overview"
            else "/v3/keywords_data/google_ads/search_volume/live")
    cost = 0.0
    for batch in chunks(todo, PRICE[mode]["batch"]):
        d = call(s, "POST", path, [task_body(batch, loc, lang, mode)])
        t = d["tasks"][0]
        if t["status_code"] != 20000:
            raise DfsError(f"{t['status_code']} {t['status_message']}")
        cost += t.get("cost") or 0
        now = time.time()
        if mode == "overview":
            items = ((t.get("result") or [{}])[0] or {}).get("items") or []
            for it in items:
                cache[it["keyword"]] = from_overview_item(it) | {"_ts": now}
        else:
            for it in t.get("result") or []:
                cache[it["keyword"]] = from_ads_item(it) | {"_ts": now}
        for kw in batch:
            cache.setdefault(kw, {"search_volume": None, "_ts": now})
        save_cache(cpath, cache)
        print(f"  batch of {len(batch)} done (${t.get('cost')})")
    return round(cost, 4)


def add_difficulty(s, cache: dict, kws: list[str], loc: int, lang: str) -> tuple[dict, float]:
    """Labs keyword_overview for the keywords Google Ads found volume for; returns a copy of
    `cache` with keyword_difficulty / search_intent merged in. Volume/CPC stay from Google Ads."""
    ov_path = cache_path("overview", loc, lang)
    ov = load_cache(ov_path)
    hits = [k for k in kws if (cache.get(k, {}).get("search_volume") or 0) > 0]
    todo = [k for k in hits if k not in ov]
    cost = 0.0
    if todo:
        print(f"Difficulty/intent: asking Labs about {len(todo)} keyword(s) with volume...")
        cost = run_live(s or session(), todo, "overview", loc, lang, ov, ov_path)
    merged = dict(cache)
    for k in hits:
        o = ov.get(k) or {}
        merged[k] = cache[k] | {"keyword_difficulty": o.get("keyword_difficulty"),
                                "search_intent": o.get("search_intent")}
    return merged, cost


def write_outputs(out: Path, rows, fields, col, cache, rejected, meta) -> None:
    data = {}
    for r in rows:
        kw, why = normalise(r.get(col, ""))
        if not why and kw in cache:
            data[kw] = cache[kw]
    vg = variant_groups(data)
    out_path = out / "enriched.csv"
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields + OUT_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            kw, why = normalise(r.get(col, ""))
            rec = dict(r)
            if why:
                rec["dfs_status"] = f"rejected:{why}"
            elif kw not in data:
                rec["dfs_status"] = "missing"
            else:
                d = data[kw]
                rec.update({k: ("" if d.get(k) is None else d.get(k)) for k in OUT_FIELDS[:-2]})
                rec["variant_group_size"] = vg[kw]
                rec["dfs_status"] = "ok" if d.get("search_volume") is not None else "no_data"
            w.writerow(rec)
    vols = [d.get("search_volume") or 0 for d in data.values()]
    meta |= {
        "rows": len(rows), "unique_sent_or_cached": len(data), "rejected": len(rejected),
        "with_volume": sum(1 for v in vols if v > 0),
        "total_volume_raw": sum(vols),
        "keywords_in_variant_groups": sum(1 for k in data if vg[k] > 1),
        "finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (out / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")
    print(json.dumps({k: meta[k] for k in ("rows", "with_volume", "total_volume_raw",
                                            "keywords_in_variant_groups", "cost_usd")}))


def cmd_run(a) -> int:
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows, fields, col, todo, cache, rej = plan(a)
    cost_est = print_plan(rows, col, todo, cache, rej, a)
    if cost_est > a.max_cost:
        print(f"REFUSED: estimate ${cost_est:.4f} > --max-cost ${a.max_cost}. Raise it to proceed.")
        return 2
    cpath = cache_path(a.mode, a.location_code, a.language)
    if a.no_cache:
        cache = load_cache(cpath)  # still write through, just don't skip
    # Saved before fetching so `resume` can still write enriched.csv after a timeout.
    (out / "input.csv").write_text(Path(a.csv).read_text(encoding="utf-8-sig"), encoding="utf-8")
    cost, s = 0.0, None
    if todo:
        s = session()
        cost = (run_ads_standard(s, todo, a, out, cache, cpath) if a.mode == "ads"
                else run_live(s, todo, a.mode, a.location_code, a.language, cache, cpath))
    view, diff_cost = cache, 0.0
    if a.mode != "overview" and not a.no_difficulty:
        kws = collect_keywords(rows, col)[0]
        view, diff_cost = add_difficulty(s, cache, kws, a.location_code, a.language)
    meta = {"source_csv": str(Path(a.csv).resolve()), "column": col, "mode": a.mode,
            "difficulty": a.mode != "overview" and not a.no_difficulty,
            "location_code": a.location_code, "language": a.language,
            "fetched": len(todo), "cost_usd": round(cost + diff_cost, 4)}
    write_outputs(out, rows, fields, col, view, rej, meta)
    return 0


def cmd_resume(a) -> int:
    out = Path(a.out_dir)
    if not (out / "pending.json").exists():
        raise DfsError(f"No pending.json in {out}: nothing queued to resume.")
    p = json.loads((out / "pending.json").read_text(encoding="utf-8"))
    cpath = cache_path(p["mode"], p["location_code"], p["language"])
    cache = load_cache(cpath)
    poll_ads(session(), p["ids"], a.timeout, cache, cpath)
    (out / "pending.json").unlink()
    src = out / "input.csv"
    if not src.exists():
        print("Results cached. Re-run `run` on the original CSV to write enriched.csv (free).")
        return 0
    a2 = argparse.Namespace(csv=str(src), column=a.column, mode=p["mode"],
                            location_code=p["location_code"], language=p["language"], no_cache=False)
    rows, fields, col, _todo, cache, rej = plan(a2)
    rej.pop("_unique")
    write_outputs(out, rows, fields, col, cache, rej,
                  {"mode": p["mode"], "location_code": p["location_code"],
                   "language": p["language"], "cost_usd": p["posted_cost"], "resumed": True})
    print("Volume only. To add difficulty/intent, re-run `run` on the same CSV: volume is cached.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="verify creds + show balance (free)")
    for name in ("estimate", "run"):
        p = sub.add_parser(name)
        p.add_argument("csv")
        p.add_argument("--column", help="keyword column (auto-detected if omitted)")
        p.add_argument("--mode", choices=list(PRICE), default="ads")
        p.add_argument("--no-difficulty", action="store_true",
                       help="skip the Labs keyword_difficulty/intent step")
        p.add_argument("--location-code", type=int, default=2702, help="2702=Singapore, 2840=US")
        p.add_argument("--language", default="en")
        p.add_argument("--no-cache", action="store_true", help="re-fetch even cached keywords")
        if name == "run":
            p.add_argument("--out-dir", required=True)
            p.add_argument("--max-cost", type=float, default=1.0, help="USD ceiling (default 1.00)")
            p.add_argument("--timeout", type=int, default=900, help="seconds to poll the queue")
    r = sub.add_parser("resume")
    r.add_argument("--out-dir", required=True)
    r.add_argument("--column")
    r.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    try:
        return {"check": cmd_check, "estimate": cmd_estimate, "run": cmd_run, "resume": cmd_resume}[a.cmd](a)
    except DfsError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
