"""
tools/trends_fetcher.py
────────────────────────
LangGraph node: fetches Google Trends data for the configured keywords.

pytrends makes unofficial calls to Google Trends — no API key needed,
but it can get rate-limited. We add a small sleep between requests and
handle errors gracefully.

Returns a partial AgentState with `trends` populated.
"""
from __future__ import annotations
import logging
import time
from typing import TYPE_CHECKING

from pytrends.request import TrendReq

from config.settings import TRENDS_KEYWORDS, TRENDS_COUNTRY
from agents.state import AgentState, TrendItem

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


def _safe_related_queries(pt: TrendReq, keyword: str) -> list[str]:
    """
    Fetch 'top' related queries for a keyword.
    Returns an empty list on failure so we don't blow up the whole node.
    """
    try:
        pt.build_payload([keyword], timeframe="now 1-d", geo=TRENDS_COUNTRY)
        related = pt.related_queries()
        top_df = related.get(keyword, {}).get("top")
        if top_df is not None and not top_df.empty:
            return top_df["query"].tolist()[:5]
    except Exception as e:
        logger.debug("Could not get related queries for '%s': %s", keyword, e)
    return []


def fetch_trends_node(state: AgentState) -> dict:
    """
    LangGraph node: fetches Google Trends interest-over-time for each
    keyword in state["trend_keywords"].

    Steps:
      1. Build a TrendReq session (uses hl=en-US, timezone for India if country=IN).
      2. Fetch interest_over_time — gives a DataFrame with one column per keyword.
      3. Average the last-24h scores to get a "trending rank".
      4. Fetch related queries for enrichment.
      5. Return {"trends": [...TrendItem], "errors": [...]}.
    """
    trends: list[TrendItem] = []
    errors: list[str] = []

    tz_offset = 330 if TRENDS_COUNTRY == "IN" else 0
    pt = TrendReq(hl="en-US", tz=tz_offset, timeout=(10, 25), retries=2, backoff_factor=0.5)

    keywords = state.get("trend_keywords") or TRENDS_KEYWORDS
    logger.info("Fetching Google Trends for: %s", keywords)

    # pytrends allows max 5 keywords per payload
    chunk_size = 5
    keyword_scores: dict[str, float] = {}

    for i in range(0, len(keywords), chunk_size):
        chunk = keywords[i : i + chunk_size]
        try:
            pt.build_payload(chunk, timeframe="now 1-d", geo=TRENDS_COUNTRY)
            df = pt.interest_over_time()
            if df is not None and not df.empty:
                for kw in chunk:
                    if kw in df.columns:
                        keyword_scores[kw] = float(df[kw].mean())
            time.sleep(1)  # be polite to Google's rate limiter
        except Exception as e:
            msg = f"Google Trends fetch failed for chunk {chunk}: {e}"
            logger.warning(msg)
            errors.append(msg)
            # Still give these keywords a score of 0 so they appear in the output
            for kw in chunk:
                keyword_scores.setdefault(kw, 0.0)

    # Sort by average interest (descending) → rank 1 = most trending
    sorted_kws = sorted(keyword_scores.items(), key=lambda x: x[1], reverse=True)

    for rank, (kw, _score) in enumerate(sorted_kws, start=1):
        related = _safe_related_queries(pt, kw)
        trends.append(
            TrendItem(keyword=kw, rank=rank, related_queries=related)
        )
        time.sleep(0.5)

    logger.info("Trends collected: %d keywords", len(trends))
    return {"trends": trends, "errors": errors}