"""Stage 5 - structured report generation (Markdown + HTML + JSON).

All three formats render the same ExchangeSentiment results: summary index
(-100..+100) per exchange, key themes/drivers, top positive/negative
headlines with their score rationale, and the full scored-headline table.
JSON is the machine-readable form for downstream use (history, alerting).
"""
from __future__ import annotations

import html
import json
from datetime import datetime, timezone

from .models import ExchangeSentiment, ScoredHeadline

AUTHOR = "K N Nivedh Bhat"
METHOD_NOTE = (
    "RSS headlines (Google News) -> exact + near-duplicate removal -> "
    "lexicon/rule sentiment with per-headline rationale (optional LLM "
    "scoring via environment variables) -> mean score scaled to a "
    "-100..+100 index per exchange. This is a news-sentiment signal, "
    "not investment advice."
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _md_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _drivers_md(items: list[ScoredHeadline]) -> list[str]:
    if not items:
        return ["- _None in this sample._"]
    return [
        f"- ({s.score:+.2f}) {_md_cell(s.headline.title)} — "
        f"_{_md_cell(s.headline.source)}_\n"
        f"  - Rationale: `{s.rationale}`"
        for s in items
    ]


def render_markdown(results: list[ExchangeSentiment]) -> str:
    lines = [
        "# Asian Market Sentiment Report — Hang Seng & Korea",
        "",
        f"_Generated {_now()} by the TZURONI sentiment agent "
        f"(author: {AUTHOR}). Index range: -100 (extremely bearish) "
        "to +100 (extremely bullish)._",
        "",
        "## Summary",
        "",
        "| Exchange | Index | Signal | Headlines | + / - / neutral | Data |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        data = "sample fallback" if r.used_fallback_data else "live RSS"
        lines.append(
            f"| {r.name} | **{r.index:+.1f}** | {r.label} | {r.total} | "
            f"{r.positive} / {r.negative} / {r.neutral} | {data} |"
        )
    for r in results:
        lines += ["", f"## {r.name} ({r.code}) — {r.index:+.1f} · {r.label}", ""]
        if r.used_fallback_data:
            lines += ["> Note: live feeds were unreachable, so bundled sample "
                      "headlines were used for this exchange.", ""]
        lines += ["### Key themes / drivers", ""]
        if r.themes:
            lines += [f"- **{t}**: {c} headline(s)" for t, c in r.themes.items()]
        else:
            lines.append("- No dominant theme detected.")
        lines += ["", "### Top positive drivers", ""] + _drivers_md(r.top_positive)
        lines += ["", "### Top negative drivers", ""] + _drivers_md(r.top_negative)
        lines += ["", "### All scored headlines", "",
                  "| Score | Label | Headline | Source | Themes | Rationale |",
                  "|---|---|---|---|---|---|"]
        for s in r.scored:
            lines.append(
                f"| {s.score:+.2f} | {s.label} | {_md_cell(s.headline.title)} "
                f"| {_md_cell(s.headline.source)} "
                f"| {_md_cell(', '.join(s.themes) or '-')} "
                f"| `{_md_cell(s.rationale)}` |"
            )
    lines += ["", "## Method", "", METHOD_NOTE, ""]
    return "\n".join(lines)


def _index_bar(index: float) -> str:
    """CSS bar: marker position maps -100..+100 onto 0..100%."""
    pct = max(0.0, min(100.0, (index + 100) / 2))
    colour = "#1a9850" if index >= 15 else "#d73027" if index <= -15 else "#888"
    return (
        '<div class="bar" role="img" '
        f'aria-label="index {index:+.1f} on a -100 to +100 scale">'
        f'<span class="marker" style="left:{pct:.1f}%;background:{colour}">'
        "</span></div>"
        '<div class="scale"><span>-100 bearish</span><span>0</span>'
        "<span>+100 bullish</span></div>"
    )


def render_html(results: list[ExchangeSentiment]) -> str:
    esc = html.escape
    rows = "".join(
        f"<tr><td>{esc(r.name)}</td><td><strong>{r.index:+.1f}</strong></td>"
        f"<td>{esc(r.label)}</td><td>{r.total}</td>"
        f"<td>{r.positive} / {r.negative} / {r.neutral}</td>"
        f"<td>{'sample fallback' if r.used_fallback_data else 'live RSS'}</td></tr>"
        for r in results
    )
    sections = ""
    for r in results:
        themes = "".join(
            f"<li><strong>{esc(t)}</strong>: {c} headline(s)</li>"
            for t, c in r.themes.items()) or "<li>No dominant theme.</li>"

        def drivers(items: list[ScoredHeadline]) -> str:
            return "".join(
                f"<li>({s.score:+.2f}) {esc(s.headline.title)} — "
                f"<em>{esc(s.headline.source)}</em><br>"
                f"<small>Rationale: <code>{esc(s.rationale)}</code></small></li>"
                for s in items) or "<li>None in this sample.</li>"

        table_rows = "".join(
            f"<tr><td>{s.score:+.2f}</td><td>{esc(s.label)}</td>"
            f"<td>{esc(s.headline.title)}</td><td>{esc(s.headline.source)}</td>"
            f"<td>{esc(', '.join(s.themes) or '-')}</td>"
            f"<td><code>{esc(s.rationale)}</code></td></tr>"
            for s in r.scored
        )
        note = ("<p><em>Live feeds unreachable; bundled sample headlines "
                "used for this exchange.</em></p>"
                if r.used_fallback_data else "")
        sections += (
            f"<h2>{esc(r.name)} ({esc(r.code)}) — {r.index:+.1f} · "
            f"{esc(r.label)}</h2>{_index_bar(r.index)}{note}"
            f"<h3>Key themes / drivers</h3><ul>{themes}</ul>"
            f"<h3>Top positive drivers</h3><ul>{drivers(r.top_positive)}</ul>"
            f"<h3>Top negative drivers</h3><ul>{drivers(r.top_negative)}</ul>"
            "<h3>All scored headlines</h3><table><tr><th>Score</th>"
            "<th>Label</th><th>Headline</th><th>Source</th><th>Themes</th>"
            f"<th>Rationale</th></tr>{table_rows}</table>"
        )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Asian Market Sentiment Report — Hang Seng &amp; Korea</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 1rem;line-height:1.55;color:#1a1a1a}}
table{{border-collapse:collapse;width:100%;margin:.6rem 0;font-size:.92rem}}
td,th{{border:1px solid #ccc;padding:.45rem .6rem;text-align:left;vertical-align:top}}
th{{background:#f2f2f2}} code{{font-size:.85em}}
.bar{{position:relative;height:10px;background:linear-gradient(to right,#d73027,#f2f2f2,#1a9850);border-radius:5px;margin:.4rem 0 .15rem}}
.marker{{position:absolute;top:-4px;width:4px;height:18px;border-radius:2px;transform:translateX(-50%)}}
.scale{{display:flex;justify-content:space-between;font-size:.8rem;color:#666}}
footer{{margin-top:2rem;font-size:.9rem;color:#555}}
</style></head><body>
<h1>Asian Market Sentiment Report — Hang Seng &amp; Korea</h1>
<p><em>Generated {_now()} by the TZURONI sentiment agent (author: {esc(AUTHOR)}).
Index: -100 (extremely bearish) to +100 (extremely bullish).</em></p>
<table><tr><th>Exchange</th><th>Index</th><th>Signal</th><th>Headlines</th>
<th>+ / - / neutral</th><th>Data</th></tr>{rows}</table>
{sections}
<h2>Method</h2><p>{esc(METHOD_NOTE)}</p>
<footer>Author: {esc(AUTHOR)} · M.Tech by Research (DSAI), IIIT Dharwad ·
github.com/Knnivedh</footer>
</body></html>
"""


def render_json(results: list[ExchangeSentiment]) -> str:
    """Machine-readable form of the same report."""
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "author": AUTHOR,
        "index_range": [-100, 100],
        "method": METHOD_NOTE,
        "exchanges": [
            {
                "name": r.name,
                "code": r.code,
                "index": r.index,
                "label": r.label,
                "headlines": r.total,
                "positive": r.positive,
                "negative": r.negative,
                "neutral": r.neutral,
                "themes": r.themes,
                "used_fallback_data": r.used_fallback_data,
                "scored_headlines": [
                    {
                        "title": s.headline.title,
                        "source": s.headline.source,
                        "url": s.headline.url,
                        "published": s.headline.published,
                        "score": s.score,
                        "label": s.label,
                        "themes": s.themes,
                        "method": s.method,
                        "rationale": s.rationale,
                    }
                    for s in r.scored
                ],
            }
            for r in results
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
