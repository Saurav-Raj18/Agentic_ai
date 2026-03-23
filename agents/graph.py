"""
agents/graph.py
────────────────
Builds and compiles the LangGraph StateGraph.

This is the HEART of the application. It wires all nodes together
and defines which order they execute in.

Graph flow:
  START
    └─► fetch_news     ─┐
    └─► fetch_trends   ─┤  (parallel — both run at the same time)
                        ▼
                   summarize     (waits for both above to finish)
                        │
                        ▼
                   send_email
                        │
                        ▼
                      END

Why parallel nodes?
  LangGraph supports parallel execution when multiple nodes have the
  same entry point. Fetching news and trends are independent HTTP calls,
  so running them simultaneously cuts wall-clock time roughly in half.
"""
from __future__ import annotations
import logging

from langgraph.graph import StateGraph, END, START

from agents.state import AgentState
from tools.news_fetcher import fetch_news_node
from tools.trends_fetcher import fetch_trends_node
from tools.summarizer import summarize_node
from tools.email_sender import send_email_node

logger = logging.getLogger(__name__)


def build_graph() -> StateGraph:
    """
    Construct and compile the LangGraph StateGraph.

    Returns a *compiled* graph ready to be invoked with:
        graph.invoke(initial_state)
    """
    # ── 1. Create the graph, tell it what the shared state looks like ──────
    graph = StateGraph(AgentState)

    # ── 2. Register every node ─────────────────────────────────────────────
    #   Each node is a plain Python function with signature:
    #       def node_fn(state: AgentState) -> dict:
    #   The returned dict is MERGED into the running state.
    graph.add_node("fetch_news",    fetch_news_node)
    graph.add_node("fetch_trends",  fetch_trends_node)
    graph.add_node("summarize",     summarize_node)
    graph.add_node("send_email",    send_email_node)

    # ── 3. Define edges (execution order) ──────────────────────────────────
    #
    # START → fetch_news   \
    # START → fetch_trends  ► Both fan out from START — they run in parallel
    #
    graph.add_edge(START, "fetch_news")
    graph.add_edge(START, "fetch_trends")

    # Both fetch nodes → summarize (LangGraph waits for ALL predecessors)
    graph.add_edge("fetch_news",   "summarize")
    graph.add_edge("fetch_trends", "summarize")

    # summarize → send_email → END
    graph.add_edge("summarize",  "send_email")
    graph.add_edge("send_email", END)

    # ── 4. Compile ─────────────────────────────────────────────────────────
    compiled = graph.compile()
    logger.info("LangGraph compiled successfully.")
    return compiled


# Module-level singleton — import and invoke this from main.py
news_agent_graph = build_graph()