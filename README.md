# TZURONI Assignment — Hang Seng & Korea News Sentiment Agent

An agent that reads financial-news headlines for the **Hang Seng (Hong Kong)**
and the **Korea Exchange (KOSPI)**, scores their sentiment with a per-headline
rationale, and generates a structured market-sentiment report with an index
from **-100 (extremely bearish)** to **+100 (extremely bullish)** for each
exchange, including key themes/drivers and the top positive/negative headlines.

**Author:** K N Nivedh Bhat · M.Tech by Research (DSAI), IIIT Dharwad ·
[github.com/Knnivedh](https://github.com/Knnivedh) · nivedhbhat15@gmail.com

**Repository:** https://github.com/Knnivedh/tzuroni-hang-seng-sentiment-agent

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

# Tests (8 tests: lexicon, negation, rationale, themes, dedupe, bands, e2e)
python tests/test_pipeline.py        # or: python -m pytest tests/
```

Reports are written to `output/sentiment_report.md` (Markdown),
`output/sentiment_report.html` (styled HTML with an index bar) and
`output/sentiment_report.json` (machine-readable, for history/alerting).

### Google Colab

Open `tzuroni_sentiment_agent.ipynb` in Colab and run all cells. The notebook
is self-contained (standard library only), mirrors this codebase, fetches live
RSS headlines, falls back to sample data if the network is blocked, and writes
`sentiment_report.md`. Executed outputs from a verified live run
(22 Dec 2026) are included.

## Sample run (live RSS, 22 Dec 2026, 12:22 UTC)

```
=== Sentiment summary ===
Hang Seng (Hong Kong): index +18.6 (Bullish), 25 headlines [live RSS]
Korea Exchange (KOSPI): index -6.1 (Neutral / Mixed), 25 headlines [live RSS]
```

Hang Seng: 13 positive / 5 negative / 7 neutral, top theme Technology / AI
(7 headlines). KOSPI: 6 / 8 / 11, top theme Technology / AI (13 headlines).
Full generated report: `output/sentiment_report.md` / `.html` / `.json`.
(An earlier live run the same day read +19.4 / -2.4 — the index moves with
the headline flow, as expected.)

Offline sample-data run (deterministic, 8 headlines each):
Hang Seng **+12.2**, KOSPI **+8.6**.

Every score is explainable, e.g. from the sample report:

```
(+0.92) Hong Kong stocks jump 3%, China shares edge higher as tech stocks rally
  Rationale: jump (+0.90), higher (+0.50), rally (+1.00) -> tanh(+2.40/1.5) = +0.92
```

## Architecture

```mermaid
flowchart LR
    A[Google News RSS<br/>2 queries per exchange] --> B[fetch.py<br/>retry + interleave<br/>sample fallback]
    B --> C[clean.py<br/>normalise + exact &<br/>near-duplicate removal]
    C --> D[classify.py<br/>lexicon score + rationale<br/>themes · optional LLM]
    D --> E[aggregate.py<br/>index -100..+100<br/>counts · themes · drivers]
    E --> F[report.py<br/>Markdown · HTML · JSON]
    G[main.py CLI<br/>--offline --limit --output-dir] --> B
```

```
main.py                  CLI (argparse, logging setup, input validation)
src/
  config.py              exchanges, RSS feeds, env-based LLM config
  models.py              Headline / ScoredHeadline / ExchangeSentiment
  fetch.py               RSS fetch (retry, feed interleaving) + fallback data
  clean.py               normalisation, exact + near-duplicate removal
  classify.py            lexicon/rule sentiment + rationale, themes, opt. LLM
  aggregate.py           -100..+100 index, counts, themes, drivers
  report.py              Markdown + HTML + JSON report rendering
  pipeline.py            fetch -> clean -> classify -> aggregate -> report
tests/test_pipeline.py   8 tests (plain python or pytest)
tzuroni_sentiment_agent.ipynb   self-contained Colab notebook (executed)
output/                  sample generated report (Markdown + HTML + JSON)
.env.example             optional LLM env vars (no real key)
```

Pipeline: **fetch → clean/dedupe → classify → aggregate → report**, with
logging at every stage and non-fatal error handling (a failed feed or LLM call
never breaks the run; bundled sample headlines keep it runnable offline).

## Method

- **Fetch:** two Google News RSS queries per exchange (Hang Seng/Hong Kong
  equities; KOSPI/Korean equities), parsed with `xml.etree`, one retry per
  feed, feeds interleaved round-robin so neither query dominates the sample.
- **Clean:** HTML-unescape, normalise, drop exact duplicates (normalised-title
  hash) and near-duplicates (token-set Jaccard ≥ 0.85), so a re-published
  wire story is counted once.
- **Classify:** transparent weighted lexicon of market terms (rally, surge,
  plunge, selloff, …) with a negation window ("no growth" flips sign) and
  intensifier adverbs ("fall sharply" > "fall slightly"), squashed to
  (-1, +1) via `tanh`. Each headline carries a **rationale** naming the exact
  terms and weights behind its score. Themes (Technology/AI, central
  bank/rates, earnings, trade/exports, property, policy/stimulus,
  inflation/macro, currencies/commodities) are detected with word-boundary
  matching — plain substring matching would tag "ai" inside "gains".
- **Aggregate:** index = mean headline score × 100 (in [-100, +100] by
  construction). Bands: ≥ +40 strongly bullish, ≥ +15 bullish,
  -15…+15 neutral/mixed, ≤ -15 bearish, ≤ -40 strongly bearish.
- **Report:** summary table, per-exchange index bar (HTML), themes, top
  positive/negative drivers with rationale, full scored-headline table, and
  a method note — in Markdown, HTML and JSON.

## Design decisions

- **Standard library only** — runs anywhere (laptop, Colab, CI) with zero
  installs and no API key; reproducibility over framework weight.
- **Explainable by default** — a transparent lexicon with per-headline
  rationale instead of a black-box score; LLM scoring is an optional upgrade
  behind env vars, never a hard dependency.
- **Graceful degradation** — feed/LLM failures are logged and routed around
  (retry → other feed → bundled sample data, clearly labelled in the report).
- **Honest labelling** — reports state whether data is live RSS or sample
  fallback, with generation time; sample numbers above are from actual runs.

## Optional LLM scoring

Set environment variables to score headlines with any OpenAI-compatible
chat-completions endpoint instead of the lexicon (automatic lexicon fallback
on any error). No key is hard-coded or committed; see `.env.example`.

```bash
export SENTIMENT_LLM_API_KEY="..."                       # your key
export SENTIMENT_LLM_ENDPOINT="https://api.openai.com/v1/chat/completions"
export SENTIMENT_LLM_MODEL="gpt-4o-mini"                 # optional
python main.py
```

## Limitations & extensions

- English-language headlines only; lexicon misses sarcasm/context (LLM mode
  helps). Headline sentiment ≠ market direction.
- Extensions: scheduled runs with index history/charting (the JSON output is
  the input for that), per-sector breakdown, source weighting, Korean/Chinese
  feeds, threshold alerts.

## License

MIT — see `LICENSE`.
