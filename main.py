#!/usr/bin/env python3
"""CLI entry point — Hang Seng & Korea news sentiment agent.

Author: K N Nivedh Bhat (M.Tech by Research, DSAI, IIIT Dharwad)
        github.com/Knnivedh · nivedhbhat15@gmail.com

Examples:
    python main.py                 # live RSS, fallback if network fails
    python main.py --offline       # bundled sample headlines only
    python main.py --limit 10 --output-dir output
Optional LLM scoring: set SENTIMENT_LLM_API_KEY and SENTIMENT_LLM_ENDPOINT
(OpenAI-compatible chat-completions URL). No key is ever hard-coded.
Reports (Markdown + HTML + JSON) are written to the output directory.
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.config import Config
from src.pipeline import run_pipeline, write_reports


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Hang Seng & Korea news sentiment agent "
                    "(index -100 bearish .. +100 bullish per exchange)")
    parser.add_argument("--offline", action="store_true",
                        help="use bundled sample headlines instead of live RSS")
    parser.add_argument("--limit", type=int, default=25,
                        help="max headlines per exchange (default 25)")
    parser.add_argument("--output-dir", default="output",
                        help="where to write sentiment_report.md/.html/.json")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = Config.from_env()
    config.limit_per_exchange = args.limit

    results = run_pipeline(config, offline=args.offline)
    md_path, html_path, json_path = write_reports(results, Path(args.output_dir))

    print("\n=== Sentiment summary ===")
    for r in results:
        src = "sample data" if r.used_fallback_data else "live RSS"
        print(f"{r.name}: index {r.index:+.1f} ({r.label}), "
              f"{r.total} headlines [{src}]")
    print(f"\nReports written:\n  {md_path}\n  {html_path}\n  {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
