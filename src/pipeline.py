"""Pipeline orchestration: fetch -> clean -> classify -> aggregate -> report."""
from __future__ import annotations

import logging
from pathlib import Path

from .aggregate import aggregate
from .classify import classify
from .clean import dedupe
from .config import Config
from .fetch import fetch_exchange
from .models import ExchangeSentiment
from .report import render_html, render_json, render_markdown

log = logging.getLogger(__name__)


def run_pipeline(config: Config, offline: bool = False) -> list[ExchangeSentiment]:
    results: list[ExchangeSentiment] = []
    for exchange in config.exchanges:
        headlines, used_fallback = fetch_exchange(config, exchange, offline=offline)
        headlines = dedupe(headlines)[: config.limit_per_exchange]
        scored = classify(config, headlines)
        result = aggregate(exchange, scored, used_fallback=used_fallback)
        log.info("%s index %+.1f (%s) from %d headlines",
                 result.code, result.index, result.label, result.total)
        results.append(result)
    return results


def write_reports(results: list[ExchangeSentiment],
                  output_dir: Path) -> tuple[Path, Path, Path]:
    """Write Markdown, HTML and JSON reports; return their paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    md_path = output_dir / "sentiment_report.md"
    html_path = output_dir / "sentiment_report.html"
    json_path = output_dir / "sentiment_report.json"
    md_path.write_text(render_markdown(results), encoding="utf-8")
    html_path.write_text(render_html(results), encoding="utf-8")
    json_path.write_text(render_json(results), encoding="utf-8")
    log.info("wrote %s, %s and %s", md_path, html_path, json_path)
    return md_path, html_path, json_path
