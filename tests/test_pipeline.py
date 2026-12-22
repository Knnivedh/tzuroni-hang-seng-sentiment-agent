"""Tests - run with: python tests/test_pipeline.py  (or python -m pytest tests/)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.aggregate import aggregate, index_label
from src.classify import (classify, detect_themes, lexicon_score,
                          lexicon_score_with_rationale)
from src.clean import dedupe
from src.config import Config, default_exchanges
from src.models import Headline
from src.pipeline import run_pipeline
from src.report import render_html, render_json, render_markdown


def test_lexicon_direction():
    assert lexicon_score("Hang Seng rallies as stocks surge") > 0.3
    assert lexicon_score("KOSPI plunges amid crisis fears") < -0.3
    assert abs(lexicon_score("Market opens on Monday")) < 0.08


def test_negation_and_intensifier():
    # Negated positive term flips sign; intensifier scales the weight.
    assert lexicon_score("Stocks see no growth this quarter") < 0
    assert (lexicon_score("Shares fall sharply")
            < lexicon_score("Shares fall slightly") < 0)


def test_rationale_names_terms():
    score, rationale = lexicon_score_with_rationale(
        "Hang Seng rallies as tech stocks surge")
    assert score > 0.3
    assert "rallies" in rationale and "surge" in rationale
    _, neutral = lexicon_score_with_rationale("Market opens on Monday")
    assert "no lexicon terms" in neutral


def test_themes_word_boundary():
    # "ai" inside "gains"/"said" must not tag Technology / AI.
    assert "Technology / AI" not in detect_themes(
        "Investors said gains were available again")
    assert "Technology / AI" in detect_themes("AI chip shares surge")
    assert "Central bank / rates" in detect_themes(
        "Bank of Korea holds rate steady")


def test_dedupe_exact_and_near():
    items = [Headline("Stocks rally today"), Headline("Stocks rally today!"),
             Headline("Stocks fall today")]
    assert len(dedupe(items)) == 2
    near = [Headline("Hang Seng rallies as tech stocks surge on earnings"),
            Headline("Hang Seng rallies as tech stocks surge on strong earnings"),
            Headline("KOSPI drops amid foreign selling pressure today")]
    assert len(dedupe(near)) == 2


def test_index_bands_and_empty():
    assert index_label(40) == "Strongly Bullish"
    assert index_label(15) == "Bullish"
    assert index_label(0) == "Neutral / Mixed"
    assert index_label(-15) == "Bearish"
    assert index_label(-40) == "Strongly Bearish"
    empty = aggregate(default_exchanges()[0], [])
    assert empty.index == 0.0 and empty.total == 0


def test_classify_attaches_rationale():
    scored = classify(Config.from_env(),
                      [Headline("KOSPI jumps on chip demand")])
    assert scored[0].label == "positive"
    assert scored[0].rationale and scored[0].method == "lexicon"


def test_offline_pipeline_and_reports():
    results = run_pipeline(Config.from_env(), offline=True)
    assert len(results) == 2
    for r in results:
        assert -100 <= r.index <= 100
        assert r.total > 0
        assert r.positive + r.negative + r.neutral == r.total
        assert len(r.scored) == r.total
        assert all(s.rationale for s in r.scored)
    md = render_markdown(results)
    assert "Hang Seng" in md and "Rationale" in md
    assert "<html" in render_html(results)
    payload = json.loads(render_json(results))
    assert len(payload["exchanges"]) == 2
    assert payload["exchanges"][0]["scored_headlines"]


if __name__ == "__main__":
    test_lexicon_direction()
    test_negation_and_intensifier()
    test_rationale_names_terms()
    test_themes_word_boundary()
    test_dedupe_exact_and_near()
    test_index_bands_and_empty()
    test_classify_attaches_rationale()
    test_offline_pipeline_and_reports()
    print("All tests passed (8 tests).")
