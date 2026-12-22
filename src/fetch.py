"""Stage 1 - fetch headlines from RSS feeds, with offline fallback data."""
from __future__ import annotations

import logging
import time
import urllib.request
import xml.etree.ElementTree as ET

from .config import Config, Exchange
from .models import Headline

log = logging.getLogger(__name__)

# Bundled sample headlines so the pipeline always runs end-to-end,
# even with no network (e.g. restricted Colab / offline review).
FALLBACK_HEADLINES: dict[str, list[tuple[str, str]]] = {
    "HSI": [
        ("Hang Seng rallies as tech stocks surge on strong earnings", "Sample Wire"),
        ("Hong Kong shares climb as investors welcome stimulus measures", "Sample Wire"),
        ("Hang Seng falls amid concerns over property sector debt", "Sample Wire"),
        ("Hong Kong market gains as mainland inflows hit record high", "Sample Wire"),
        ("Investors cautious as Hong Kong exports decline for third month", "Sample Wire"),
        ("Alibaba and Tencent lead Hang Seng higher on AI optimism", "Sample Wire"),
        ("Hong Kong stocks slip as rate hike fears weigh on sentiment", "Sample Wire"),
        ("Hang Seng closes flat as traders await central bank decision", "Sample Wire"),
    ],
    "KOSPI": [
        ("KOSPI jumps as Samsung and SK hynix rally on chip demand", "Sample Wire"),
        ("South Korean shares rise on strong export growth data", "Sample Wire"),
        ("KOSPI drops as foreign investors sell amid global uncertainty", "Sample Wire"),
        ("Korean market gains as battery makers win overseas orders", "Sample Wire"),
        ("Seoul stocks fall on weak consumer spending and inflation worries", "Sample Wire"),
        ("KOSPI hits record high on AI semiconductor optimism", "Sample Wire"),
        ("Investors cautious ahead of Bank of Korea rate decision", "Sample Wire"),
        ("Korean equities steady as shipbuilders offset tech losses", "Sample Wire"),
    ],
}


def _parse_rss(xml_bytes: bytes, exchange_code: str) -> list[Headline]:
    headlines: list[Headline] = []
    root = ET.fromstring(xml_bytes)
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        source_el = item.find("source")
        source = (source_el.text or "unknown").strip() if source_el is not None else "unknown"
        # Google News titles end with " - Source"; strip for cleaner dedupe.
        if source != "unknown" and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].strip()
        headlines.append(
            Headline(
                title=title,
                source=source,
                url=(item.findtext("link") or "").strip(),
                published=(item.findtext("pubDate") or "").strip(),
                exchange_code=exchange_code,
            )
        )
    return headlines


def fetch_exchange(config: Config, exchange: Exchange, offline: bool = False) -> tuple[list[Headline], bool]:
    """Return (headlines, used_fallback). Never raises on network failure."""
    per_feed: list[list[Headline]] = []
    if not offline:
        for url in exchange.rss_urls:
            # One retry per feed; every failure is non-fatal - the other
            # feed (or the bundled sample data) still produces a report.
            for attempt in (1, 2):
                try:
                    req = urllib.request.Request(
                        url, headers={"User-Agent": config.user_agent})
                    with urllib.request.urlopen(
                            req, timeout=config.request_timeout) as resp:
                        payload = resp.read(2_000_000)  # cap response size
                    parsed = _parse_rss(payload, exchange.code)
                    per_feed.append(parsed)
                    log.info("%s: fetched %d headlines from %s",
                             exchange.code, len(parsed), url.split("?")[0])
                    break
                except Exception as exc:  # network, parse, timeout
                    log.warning("%s: fetch attempt %d failed (%s): %s",
                                exchange.code, attempt, url.split("?")[0], exc)
                    if attempt == 1:
                        time.sleep(0.5)
    # Interleave feeds round-robin so neither query dominates the sample,
    # then let dedupe + the pipeline limit trim to the requested size.
    headlines = [h for group in zip(*per_feed) for h in group] if per_feed else []
    if len(per_feed) > 1:  # keep any tail beyond the shortest feed
        shortest = min(len(f) for f in per_feed)
        headlines += [h for feed in per_feed for h in feed[shortest:]]
    if headlines:
        return headlines, False
    log.warning("%s: using bundled fallback sample headlines", exchange.code)
    fallback = [
        Headline(title=t, source=s, exchange_code=exchange.code)
        for t, s in FALLBACK_HEADLINES.get(exchange.code, [])
    ]
    return fallback, True
