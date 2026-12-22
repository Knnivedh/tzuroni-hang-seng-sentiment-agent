"""Stage 4 - aggregate scored headlines into a -100..+100 sentiment index."""
from __future__ import annotations

import logging
from collections import Counter

from .config import Exchange
from .models import ExchangeSentiment, ScoredHeadline

log = logging.getLogger(__name__)


def index_label(index: float) -> str:
    if index >= 40:
        return "Strongly Bullish"
    if index >= 15:
        return "Bullish"
    if index > -15:
        return "Neutral / Mixed"
    if index > -40:
        return "Bearish"
    return "Strongly Bearish"


def aggregate(exchange: Exchange, scored: list[ScoredHeadline],
              used_fallback: bool = False) -> ExchangeSentiment:
    total = len(scored)
    # Index = mean headline score x 100, so it stays in [-100, +100]
    # by construction (each score is in (-1, +1)).
    index = round(100 * sum(s.score for s in scored) / total, 1) if total else 0.0
    if not total:
        log.warning("%s: no headlines to aggregate; index defaults to 0.0",
                    exchange.code)
    themes: Counter[str] = Counter()
    for s in scored:
        themes.update(s.themes)
    ranked = sorted(scored, key=lambda s: s.score, reverse=True)
    return ExchangeSentiment(
        name=exchange.name, code=exchange.code, index=index,
        label=index_label(index), total=total,
        positive=sum(1 for s in scored if s.label == "positive"),
        negative=sum(1 for s in scored if s.label == "negative"),
        neutral=sum(1 for s in scored if s.label == "neutral"),
        themes=dict(themes.most_common()),
        top_positive=[s for s in ranked if s.score > 0][:3],
        top_negative=[s for s in reversed(ranked) if s.score < 0][:3],
        scored=ranked,
        used_fallback_data=used_fallback,
    )
