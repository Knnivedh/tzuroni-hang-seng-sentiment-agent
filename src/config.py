"""Configuration for the TZURONI Hang Seng / Korea sentiment agent."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Exchange:
    name: str
    code: str
    rss_urls: list[str]


@dataclass
class Config:
    exchanges: list[Exchange] = field(default_factory=list)
    limit_per_exchange: int = 25
    request_timeout: int = 10
    user_agent: str = "tzuroni-sentiment-agent/1.0 (+assignment)"
    # Optional LLM enrichment (OpenAI-compatible chat completions endpoint).
    # Leave unset to run fully offline with the lexicon classifier.
    llm_api_key: str | None = None
    llm_endpoint: str | None = None
    llm_model: str = "gpt-4o-mini"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            exchanges=default_exchanges(),
            llm_api_key=os.getenv("SENTIMENT_LLM_API_KEY") or None,
            llm_endpoint=os.getenv("SENTIMENT_LLM_ENDPOINT") or None,
            llm_model=os.getenv("SENTIMENT_LLM_MODEL", "gpt-4o-mini"),
        )


def _google_news_rss(query: str) -> str:
    from urllib.parse import quote_plus

    return (
        "https://news.google.com/rss/search?q="
        + quote_plus(query)
        + "&hl=en-US&gl=US&ceid=US:en"
    )


def default_exchanges() -> list[Exchange]:
    return [
        Exchange(
            name="Hang Seng (Hong Kong)",
            code="HSI",
            rss_urls=[
                _google_news_rss("Hang Seng Hong Kong stocks market"),
                _google_news_rss("Hong Kong equities investors sentiment"),
            ],
        ),
        Exchange(
            name="Korea Exchange (KOSPI)",
            code="KOSPI",
            rss_urls=[
                _google_news_rss("KOSPI South Korea stocks market"),
                _google_news_rss("Korean equities investors sentiment"),
            ],
        ),
    ]
