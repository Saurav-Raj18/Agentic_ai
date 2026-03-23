"""
tools/news_fetcher.py
──────────────────────
LangGraph node: fetches top headlines for every configured topic
using the NewsAPI and falls back to RSS feeds if the API fails.

Returns a partial AgentState with the `articles` list populated.
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import feedparser
import requests
from newsapi import NewsApiClient

from config.settings import NEWS_API_KEY, MAX_ARTICLES_PER_TOPIC
from agents.state import AgentState, Article

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# ── Public RSS fallback feeds (used when NewsAPI quota runs out) ────────────
RSS_FALLBACK_BY_TOPIC: dict[str, str] = {
    "technology":           "https://feeds.feedburner.com/TechCrunch",
    "artificial intelligence": "https://feeds.feedburner.com/venturebeat/SZYF",
    "science":              "https://rss.nytimes.com/services/xml/rss/nyt/Science.xml",
    "business":             "https://feeds.reuters.com/reuters/businessNews",
    "default":              "https://rss.cnn.com/rss/edition.rss",
}


def _fetch_via_newsapi(client: NewsApiClient, topic: str) -> list["Article"]:
    """Fetch articles from NewsAPI for a single topic."""
    yesterday = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    response = client.get_everything(
        q=topic,
        from_param=yesterday,
        language="en",
        sort_by="relevancy",
        page_size=MAX_ARTICLES_PER_TOPIC,
    )
    articles: list[Article] = []
    for a in response.get("articles", []):
        if a.get("title") and a.get("url"):
            articles.append(
                Article(
                    title=a["title"],
                    description=a.get("description") or "",
                    url=a["url"],
                    source=a.get("source", {}).get("name", "Unknown"),
                    published_at=a.get("publishedAt", ""),
                    topic=topic,
                )
            )
    return articles


def _fetch_via_rss(topic: str) -> list["Article"]:
    """RSS fallback: parse feed for the given topic."""
    feed_url = RSS_FALLBACK_BY_TOPIC.get(topic.lower(), RSS_FALLBACK_BY_TOPIC["default"])
    feed = feedparser.parse(feed_url)
    articles: list[Article] = []
    for entry in feed.entries[: MAX_ARTICLES_PER_TOPIC]:
        articles.append(
            Article(
                title=entry.get("title", "No title"),
                description=entry.get("summary", "")[:300],
                url=entry.get("link", ""),
                source=feed.feed.get("title", "RSS"),
                published_at=entry.get("published", ""),
                topic=topic,
            )
        )
    return articles


# ── LangGraph node ─────────────────────────────────────────────────────────────
def fetch_news_node(state: AgentState) -> dict:
    """
    LangGraph node signature: receives full state, returns a partial state dict.
    The graph engine will MERGE the returned dict into the running state.

    What this node does:
      1. For each topic in state["topics"], fetch up to MAX_ARTICLES articles.
      2. Falls back to RSS if NewsAPI raises an exception (quota or network).
      3. Returns {"articles": [...], "errors": [...]} to be merged.
    """
    client = NewsApiClient(api_key=NEWS_API_KEY)
    all_articles: list[Article] = []
    errors: list[str] = []

    for topic in state["topics"]:
        logger.info("Fetching news for topic: %s", topic)
        try:
            articles = _fetch_via_newsapi(client, topic)
            if not articles:
                raise ValueError("NewsAPI returned 0 articles — trying RSS")
            all_articles.extend(articles)
            logger.info("  Got %d articles via NewsAPI", len(articles))
        except Exception as primary_err:
            logger.warning("NewsAPI failed for '%s': %s — trying RSS", topic, primary_err)
            try:
                articles = _fetch_via_rss(topic)
                all_articles.extend(articles)
                logger.info("  Got %d articles via RSS fallback", len(articles))
            except Exception as rss_err:
                msg = f"Both NewsAPI and RSS failed for '{topic}': {rss_err}"
                logger.error(msg)
                errors.append(msg)

    return {"articles": all_articles, "errors": errors}