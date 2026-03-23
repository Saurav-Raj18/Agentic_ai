"""
agents/state.py
───────────────
Defines the shared state that flows through every node in the LangGraph graph.

LangGraph passes this TypedDict between nodes. Each node reads what it needs
and writes back its outputs. The graph engine merges the writes automatically.
"""
from __future__ import annotations
from typing import TypedDict, Annotated
import operator


class Article(TypedDict):
    title: str
    description: str
    url: str
    source: str
    published_at: str
    topic: str


class TrendItem(TypedDict):
    keyword: str
    rank: int          # 1 = most trending
    related_queries: list[str]


class AgentState(TypedDict):
    """
    The complete state shared across ALL nodes in the graph.

    Fields annotated with `operator.add` are *append-only* — each node
    appends to the list rather than overwriting it. This lets parallel
    nodes (news + trends) both write without clobbering each other.
    """

    # ── Input ──────────────────────────────────────────────────────────────
    topics: list[str]          # e.g. ["technology", "AI", "science"]
    trend_keywords: list[str]  # e.g. ["AI", "Python", "LangChain"]

    # ── Collected data (append-only so parallel nodes are safe) ───────────
    articles: Annotated[list[Article], operator.add]
    trends:   Annotated[list[TrendItem], operator.add]

    # ── Processed output ───────────────────────────────────────────────────
    summary: str        # LLM-generated digest text (HTML)
    email_sent: bool    # True once the email node succeeds

    # ── Error tracking ─────────────────────────────────────────────────────
    errors: Annotated[list[str], operator.add]