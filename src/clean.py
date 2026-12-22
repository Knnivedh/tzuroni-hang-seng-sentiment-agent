"""Stage 2 - clean and deduplicate headlines.

Two passes: exact duplicates by normalised-title hash, then near-duplicates
(token-set Jaccard >= 0.85) so the same wire story re-published with a word
changed is counted once.
"""
from __future__ import annotations

import hashlib
import html
import logging
import re

from .models import Headline

log = logging.getLogger(__name__)

_WS = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9 ]+")
NEAR_DUP_THRESHOLD = 0.85


def normalize_title(title: str) -> str:
    text = html.unescape(title).lower()
    text = _NON_ALNUM.sub(" ", text)
    return _WS.sub(" ", text).strip()


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def dedupe(headlines: list[Headline]) -> list[Headline]:
    seen: set[str] = set()
    kept_tokens: list[set[str]] = []
    unique: list[Headline] = []
    for h in headlines:
        normalised = normalize_title(h.title)
        if not normalised:
            continue
        key = hashlib.sha1(normalised.encode()).hexdigest()
        if key in seen:
            continue
        tokens = set(normalised.split())
        # Near-duplicate check only for titles long enough to be meaningful.
        if len(tokens) >= 4 and any(
            _jaccard(tokens, kept) >= NEAR_DUP_THRESHOLD for kept in kept_tokens
        ):
            continue
        seen.add(key)
        kept_tokens.append(tokens)
        h.title = _WS.sub(" ", html.unescape(h.title)).strip()
        unique.append(h)
    log.info("dedupe: %d -> %d headlines", len(headlines), len(unique))
    return unique
