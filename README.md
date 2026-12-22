# TZURONI Assignment — Hang Seng & Korea News Sentiment Agent

An agent that reads financial-news headlines for the **Hang Seng (Hong Kong)**
and the **Korea Exchange (KOSPI)**, scores their sentiment, and generates a
structured market-sentiment report with an index from **-100 (extremely
bearish)** to **+100 (extremely bullish)** for each exchange, including key
themes/drivers and the top positive/negative headlines.

> News-sentiment signal only — not investment advice.

## Quick start

No installs and no API key required (Python 3.10+ standard library only).

```bash
# Live headlines from Google News RSS (automatic sample-data fallback offline)
python main.py

# Fully offline, bundled sample headlines
python main.py --offline

# Options
python main.py --limit 10 --output-dir output

# Tests
python tests/test_pipeline.py        # or: python -m pytest tests/
```

Reports are written to `output/sentiment_report.md` and
`output/sentiment_report.html`.

### Google Colab

Open `tzuroni_sentiment_agent.ipynb` in Colab and run all cells. The notebook
is self-contained (standard library only), fetches live RSS headlines, falls
back to sample data if the network is blocked, and writes
`sentiment_report.md`. Executed outputs from a verified run are included.

## Sample run (live, 22 Dec 2026)

```
=== Sentiment summary ===
Hang Seng (Hong Kong): index +19.4 (Bullish), 25 headlines [live RSS]
Korea Exchange (KOSPI): index -2.4 (Neutral / Mixed), 25 headlines [live RSS]
```

Offline sample-data run: Hang Seng **+12.2**, KOSPI **+8.6** (8 headlines each).
See `output/sentiment_report.md` / `.html` for the full generated report.

## Architecture

```
main.py                  CLI (argparse, logging setup)
src/
  config.py              exchanges, RSS feeds, env-based LLM config
  models.py              Headline / ScoredHeadline / ExchangeSentiment
  fetch.py               RSS fetch + parse, offline fallback sample data
  clean.py               title normalisation + hash deduplication
  classify.py            lexicon/rule sentiment (+ optional LLM), themes
  aggregate.py           -100..+100 index, counts, drivers
  report.py              Markdown + HTML report rendering
  pipeline.py            fetch -> clean -> classify -> aggregate -> report
tests/test_pipeline.py   lexicon direction, dedupe, offline end-to-end
tzuroni_sentiment_agent.ipynb   self-contained Colab notebook (executed)
output/                  sample generated report (Markdown + HTML)
```

Pipeline: **fetch → clean/dedupe → classify → aggregate → report**, with
logging at every stage and non-fatal error handling (a failed feed or LLM call
never breaks the run).

## Method

- **Fetch:** Google News RSS queries per exchange (Hang Seng/Hong Kong
  equities; KOSPI/Korean equities), parsed with `xml.etree`.
- **Clean:** HTML-unescape, normalise, deduplicate by normalised-title hash.
- **Classify:** transparent weighted lexicon of market terms (rally, surge,
  plunge, selloff, …) with negation handling, squashed to (-1, +1) via
  `tanh`. Themes (Technology/AI, rates, earnings, trade, property, policy,
  inflation) detected by keyword groups.
- **Aggregate:** index = mean headline score × 100. Bands: ≥ +40 strongly
  bullish, ≥ +15 bullish, -15…+15 neutral/mixed, ≤ -15 bearish,
  ≤ -40 strongly bearish.
- **Report:** summary table, per-exchange themes, top positive/negative
  drivers, method note — in Markdown and HTML.

## Optional LLM scoring

Set environment variables to score headlines with any OpenAI-compatible
chat-completions endpoint instead of the lexicon (automatic lexicon fallback
on any error). No key is hard-coded or committed.

```bash
export SENTIMENT_LLM_API_KEY="..."                       # your key
export SENTIMENT_LLM_ENDPOINT="https://api.openai.com/v1/chat/completions"
export SENTIMENT_LLM_MODEL="gpt-4o-mini"                 # optional
python main.py
```

## Limitations & extensions

- English-language headlines only; lexicon misses sarcasm/context (LLM mode
  helps). Headline sentiment ≠ market direction.
- Extensions: scheduled runs with index history/charting, per-sector
  breakdown, source weighting, Korean/Chinese feeds, threshold alerts.
