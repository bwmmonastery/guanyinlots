# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest", "requests", "python-dotenv"]
# ///
"""Offline tests. Run: uv run --with pytest --with requests --with python-dotenv pytest <this dir>"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import enrich_keywords as ek  # noqa: E402


def test_normalise():
    assert ek.normalise("  Fixed   Deposit SG ") == ("fixed deposit sg", "")
    assert ek.normalise("savings 🚀")[0] == "savings"
    assert ek.normalise("")[1] == "empty"
    assert ek.normalise("🚀🚀")[1] == "only_symbols"
    assert ek.normalise(" ".join(["w"] * 11))[1] == "over_10_words"
    assert ek.normalise("x" * 81)[1] == "over_80_chars"


def test_cost():
    assert ek.estimate_cost(1000, "ads") == (1, 0.06)
    assert ek.estimate_cost(1001, "ads") == (2, 0.12)
    assert ek.estimate_cost(700, "overview") == (1, 0.096)


def test_trend_and_variants():
    ms = [{"year": 2026, "month": m, "search_volume": v}
          for m, v in zip(range(1, 7), [100, 100, 100, 50, 50, 50])]
    assert ek.trend_3m_pct(ms) == "-50"
    assert ek.trend_3m_pct(ms[:5]) == ""
    data = {"a": {"search_volume": 10, "cpc": 1, "competition_index": 5},
            "b": {"search_volume": 10, "cpc": 1, "competition_index": 5},
            "c": {"search_volume": 0},
            # Google's '10 searches, no CPC' floor is shared by unrelated keywords: not a pool
            "d": {"search_volume": 10, "cpc": None, "competition_index": None},
            "e": {"search_volume": 10, "cpc": None, "competition_index": None}}
    assert ek.variant_groups(data) == {"a": 2, "b": 2, "c": 1, "d": 1, "e": 1}


def test_add_difficulty_only_asks_labs_about_hits(tmp_path, monkeypatch):
    monkeypatch.setattr(ek, "CACHE_DIR", tmp_path)
    sent = []
    def fake_live(s, todo, mode, loc, lang, cache, cpath):
        sent.extend(todo)
        cache["foo"] = {"search_volume": 5, "keyword_difficulty": 30, "search_intent": "commercial"}
        return 0.0121
    monkeypatch.setattr(ek, "run_live", fake_live)
    ads = {"foo": {"search_volume": 90, "cpc": 1.0}, "bar": {"search_volume": None}}
    merged, cost = ek.add_difficulty(object(), ads, ["foo", "bar"], 2702, "en")
    assert sent == ["foo"] and cost == 0.0121
    assert merged["foo"]["search_volume"] == 90  # volume stays from Google Ads
    assert merged["foo"]["keyword_difficulty"] == 30
    assert "keyword_difficulty" not in ads["foo"]  # ads cache not polluted


def test_read_csv_detects_column_and_headerless(tmp_path):
    p = tmp_path / "k.csv"
    p.write_text("id,Search Term\n1,foo\n2,bar\n", encoding="utf-8")
    assert ek.read_csv(p, None)[2] == "Search Term"
    p.write_text("foo\nbar\n", encoding="utf-8")
    rows, _f, col = ek.read_csv(p, None)
    assert [r[col] for r in rows] == ["foo", "bar"]


class FakeResp:
    def __init__(self, d): self.d = d
    def json(self): return self.d


class FakeSession:
    """task_get returns 'in queue' once, then the result."""
    def __init__(self): self.calls = 0
    def get(self, url, timeout):
        self.calls += 1
        if self.calls == 1:
            return FakeResp({"tasks": [{"status_code": 40602}]})
        return FakeResp({"tasks": [{"status_code": 20000, "data": {"keywords": ["foo", "bar"]},
                                    "result": [{"keyword": "foo", "search_volume": 90, "cpc": 1.5,
                                                "competition_index": 3, "monthly_searches": []}]}]})


def test_resume_writes_enriched(tmp_path, monkeypatch):
    monkeypatch.setattr(ek, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(ek, "session", lambda: FakeSession())
    monkeypatch.setattr(ek.time, "sleep", lambda s: None)
    (tmp_path / "input.csv").write_text("keyword\nfoo\nbar\n", encoding="utf-8")
    (tmp_path / "pending.json").write_text(json.dumps(
        {"ids": ["t1"], "mode": "ads", "location_code": 2702, "language": "en", "posted_cost": 0.06}))
    assert ek.cmd_resume(argparse.Namespace(out_dir=str(tmp_path), column=None, timeout=60)) == 0
    out = (tmp_path / "enriched.csv").read_text(encoding="utf-8").splitlines()
    assert out[1].startswith("foo,90,1.5") and out[1].endswith(",ok")
    assert out[2].endswith(",no_data")
    assert not (tmp_path / "pending.json").exists()


def test_resume_without_pending(tmp_path):
    try:
        ek.cmd_resume(argparse.Namespace(out_dir=str(tmp_path), column=None, timeout=1))
    except ek.DfsError as e:
        assert "nothing queued" in str(e)
    else:
        raise AssertionError("expected DfsError")
