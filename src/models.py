"""Data models shared across pipeline stages."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Headline:
    title: str
    source: str = "unknown"
    url: str = ""
    published: str = ""
    exchange_code: str = ""


@dataclass
class ScoredHeadline:
    headline: Headline
    score: float  # -1.0 (very negative) .. +1.0 (very positive)
    label: str  # positive | negative | neutral
    themes: list[str] = field(default_factory=list)
    method: str = "lexicon"  # lexicon | llm
    # Human-readable explanation of the score, e.g.
    # "rallies (+1.00), surge (+1.00) -> tanh(+2.00/1.5) = +0.87".
    rationale: str = ""


@dataclass
class ExchangeSentiment:
    name: str
    code: str
    index: float  # -100 .. +100
    label: str
    total: int
    positive: int
    negative: int
    neutral: int
    themes: dict[str, int] = field(default_factory=dict)
    top_positive: list[ScoredHeadline] = field(default_factory=list)
    top_negative: list[ScoredHeadline] = field(default_factory=list)
    # Every scored headline, ranked most positive first (full report
    # table + JSON export).
    scored: list[ScoredHeadline] = field(default_factory=list)
    used_fallback_data: bool = False
