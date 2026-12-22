"""Stage 3 - sentiment classification with score + rationale.

Default: transparent lexicon/rule classifier (no API key, fully offline).
Every headline gets a score in (-1, +1), a label, detected themes, and a
human-readable rationale naming the exact terms that moved the score.

Optional: if SENTIMENT_LLM_API_KEY + SENTIMENT_LLM_ENDPOINT are set, an
OpenAI-compatible chat endpoint scores each headline; any failure falls
back to the lexicon so the pipeline never breaks. No key is hard-coded.
"""
from __future__ import annotations

import json
import logging
import math
import re
import urllib.request

from .clean import normalize_title
from .config import Config
from .models import Headline, ScoredHeadline

log = logging.getLogger(__name__)

POSITIVE: dict[str, float] = {
    "rally": 1.0, "rallies": 1.0, "surge": 1.0, "surges": 1.0, "jump": 0.9,
    "jumps": 0.9, "soar": 0.9, "soars": 0.9, "boom": 0.9, "bullish": 1.0,
    "rebound": 0.8, "rebounds": 0.8, "optimism": 0.8, "gain": 0.7,
    "gains": 0.7, "rise": 0.7, "rises": 0.7, "climb": 0.7, "climbs": 0.7,
    "beat": 0.7, "beats": 0.7, "recovery": 0.7, "upgrade": 0.7,
    "advance": 0.6, "advances": 0.6, "record": 0.6, "strong": 0.6,
    "growth": 0.6, "win": 0.6, "wins": 0.6, "outperform": 0.6,
    "higher": 0.5, "welcome": 0.5, "stimulus": 0.5, "profit": 0.5,
    "inflows": 0.5, "stabilize": 0.4, "stabilise": 0.4,
}
NEGATIVE: dict[str, float] = {
    "selloff": 1.0, "crisis": 1.0, "plunge": 1.0, "plunges": 1.0,
    "bearish": 1.0, "slump": 0.9, "recession": 0.9, "tumble": 0.9,
    "tumbles": 0.9, "fall": 0.8, "falls": 0.8, "drop": 0.8, "drops": 0.8,
    "decline": 0.8, "declines": 0.8, "downgrade": 0.8, "fear": 0.7,
    "fears": 0.7, "loss": 0.7, "losses": 0.7, "pessimism": 0.7,
    "slip": 0.6, "slips": 0.6, "weak": 0.6, "worries": 0.6,
    "retreat": 0.6, "underperform": 0.6, "concern": 0.5, "concerns": 0.5,
    "sell": 0.5, "uncertainty": 0.5, "weigh": 0.5, "weighs": 0.5,
    "outflows": 0.5, "sluggish": 0.5, "misses": 0.5, "lower": 0.5,
    "cautious": 0.4, "debt": 0.4, "inflation": 0.4, "down": 0.4,
}
NEGATORS = {"not", "no", "never", "without", "fails", "fail"}
# Adverbs immediately before a sentiment term scale its weight.
INTENSIFIERS = {"sharply": 1.3, "strongly": 1.3, "steeply": 1.3,
                "slightly": 0.6, "mildly": 0.6, "modestly": 0.7}

THEMES: dict[str, list[str]] = {
    "Technology / AI": ["tech", "ai", "artificial intelligence", "chip",
                        "chips", "semiconductor", "semiconductors",
                        "alibaba", "tencent", "samsung", "hynix"],
    "Central bank / rates": ["rate", "rates", "central bank",
                             "bank of korea", "fed", "monetary"],
    "Earnings": ["earnings", "profit", "profits", "revenue", "results"],
    "Trade / exports": ["export", "exports", "trade", "tariff", "tariffs",
                        "inflows", "outflows"],
    "Property": ["property", "housing", "real estate"],
    "Policy / stimulus": ["stimulus", "policy", "government", "measures",
                          "beijing"],
    "Inflation / macro": ["inflation", "consumer", "spending", "gdp",
                          "economy", "economic"],
    "Currencies / commodities": ["yuan", "won", "dollar", "oil", "gold",
                                 "precious metals"],
}
# Word-boundary patterns: plain substring matching would tag "ai" inside
# "gains"/"said" and inflate the Technology / AI theme.
_THEME_PATTERNS = {
    name: [re.compile(rf"\b{re.escape(kw)}\b") for kw in kws]
    for name, kws in THEMES.items()
}


def _label(score: float) -> str:
    if score > 0.08:
        return "positive"
    if score < -0.08:
        return "negative"
    return "neutral"


def detect_themes(title: str) -> list[str]:
    text = normalize_title(title)
    return [name for name, pats in _THEME_PATTERNS.items()
            if any(p.search(text) for p in pats)]


def lexicon_score_with_rationale(title: str) -> tuple[float, str]:
    """Score a headline and explain exactly which terms produced it."""
    words = normalize_title(title).split()
    raw = 0.0
    parts: list[str] = []
    for i, word in enumerate(words):
        weight = POSITIVE.get(word, 0.0) - NEGATIVE.get(word, 0.0)
        if not weight:
            continue
        notes = []
        # Intensifier adverb may precede ("sharply higher") or follow
        # ("fall sharply") the sentiment term.
        for neighbour in (words[i - 1] if i > 0 else "",
                          words[i + 1] if i + 1 < len(words) else ""):
            if neighbour in INTENSIFIERS:
                weight *= INTENSIFIERS[neighbour]
                notes.append(neighbour)
                break
        # Negation window: a negator within the two preceding words
        # ("not a rally", "no growth") flips the term's sign.
        if any(w in NEGATORS for w in words[max(0, i - 2):i]):
            weight = -weight
            notes.append("negated")
        raw += weight
        suffix = f" [{', '.join(notes)}]" if notes else ""
        parts.append(f"{word} ({weight:+.2f}){suffix}")
    # Squash to (-1, 1) so one strong word matters but stacking saturates.
    score = math.tanh(raw / 1.5)
    if parts:
        rationale = (", ".join(parts)
                     + f" -> tanh({raw:+.2f}/1.5) = {score:+.2f}")
    else:
        rationale = "no lexicon terms matched -> neutral 0.00"
    return score, rationale


def lexicon_score(title: str) -> float:
    return lexicon_score_with_rationale(title)[0]


def _llm_score(config: Config, title: str) -> float | None:
    if not (config.llm_api_key and config.llm_endpoint):
        return None
    payload = json.dumps({
        "model": config.llm_model,
        "messages": [
            {"role": "system", "content": "Reply with only a number from -1 (very negative for equities) to 1 (very positive)."},
            {"role": "user", "content": title},
        ],
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        config.llm_endpoint, data=payload,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {config.llm_api_key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=config.request_timeout) as resp:
            data = json.loads(resp.read())
        value = float(data["choices"][0]["message"]["content"].strip())
        return max(-1.0, min(1.0, value))
    except Exception as exc:
        log.warning("LLM scoring failed, using lexicon: %s", exc)
        return None


def classify(config: Config, headlines: list[Headline]) -> list[ScoredHeadline]:
    scored: list[ScoredHeadline] = []
    for h in headlines:
        llm = _llm_score(config, h.title)
        if llm is not None:
            score, method = llm, "llm"
            rationale = f"LLM ({config.llm_model}) scored {score:+.2f}"
        else:
            score, rationale = lexicon_score_with_rationale(h.title)
            method = "lexicon"
        scored.append(ScoredHeadline(
            headline=h, score=round(score, 4), label=_label(score),
            themes=detect_themes(h.title), method=method,
            rationale=rationale,
        ))
    log.info("classify: scored %d headlines", len(scored))
    return scored
