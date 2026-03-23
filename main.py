"""
main.py
────────
Entry point for the AI News Agent.

Usage:
  # Run once right now:
  python main.py --run-now

  # Start the daily scheduler (runs at DAILY_RUN_TIME from .env):
  python main.py --schedule

  # Run once AND start scheduler:
  python main.py --run-now --schedule

How it works:
  1. Builds an initial AgentState with your configured topics and keywords.
  2. Hands it to the compiled LangGraph graph (agents/graph.py).
  3. The graph orchestrates fetching → summarising → emailing — all agentic.
  4. (Optional) schedule module re-runs the graph every 24 h at a fixed time.
"""
from __future__ import annotations
import argparse
import logging
import sys
import time

import schedule

from utils.logger import setup_logging
from config.settings import (
    NEWS_TOPICS, TRENDS_KEYWORDS, DAILY_RUN_TIME
)
from agents.graph import news_agent_graph
from agents.state import AgentState

setup_logging()
logger = logging.getLogger(__name__)


def run_agent() -> None:
    """
    Builds the initial state and invokes the LangGraph agent.
    This is the function that does all the real work.
    """
    logger.info("=" * 60)
    logger.info("AI News Agent starting…")
    logger.info("  Topics    : %s", NEWS_TOPICS)
    logger.info("  Keywords  : %s", TRENDS_KEYWORDS)
    logger.info("=" * 60)

    # ── Build the initial state ────────────────────────────────────────────
    # Only the fields you set here matter — all other fields start empty/None
    # and get filled in by the graph nodes.
    initial_state: AgentState = {
        "topics":          NEWS_TOPICS,
        "trend_keywords":  TRENDS_KEYWORDS,
        "articles":        [],    # fetch_news_node will populate this
        "trends":          [],    # fetch_trends_node will populate this
        "summary":         "",    # summarize_node will populate this
        "email_sent":      False, # send_email_node will set this to True
        "errors":          [],    # any node can append errors here
    }

    # ── Invoke the graph ───────────────────────────────────────────────────
    # .invoke() runs the graph synchronously and returns the FINAL state.
    # For async / streaming use graph.astream() instead.
    try:
        final_state: AgentState = news_agent_graph.invoke(initial_state)
    except Exception as e:
        logger.critical("Graph execution crashed: %s", e, exc_info=True)
        return

    # ── Log results ────────────────────────────────────────────────────────
    logger.info("─" * 60)
    logger.info("Run complete.")
    logger.info("  Articles collected : %d", len(final_state.get("articles", [])))
    logger.info("  Trends collected   : %d", len(final_state.get("trends", [])))
    logger.info("  Email sent         : %s", final_state.get("email_sent"))

    if final_state.get("errors"):
        logger.warning("  Errors encountered (%d):", len(final_state["errors"]))
        for err in final_state["errors"]:
            logger.warning("    • %s", err)
    logger.info("=" * 60)


def start_scheduler() -> None:
    """
    Schedules run_agent() to fire every day at DAILY_RUN_TIME (from .env).
    Blocks forever — run in the foreground or as a systemd service.
    """
    logger.info("Scheduler started. Will run daily at %s.", DAILY_RUN_TIME)
    schedule.every().day.at(DAILY_RUN_TIME).do(run_agent)

    while True:
        schedule.run_pending()
        time.sleep(30)   # check every 30 seconds


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="AI News Agent — fetches news & trends, summarises with GPT, emails you daily."
    )
    parser.add_argument(
        "--run-now",
        action="store_true",
        help="Execute the agent immediately.",
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="Start the daily scheduler (blocks).",
    )
    args = parser.parse_args()

    if not args.run_now and not args.schedule:
        parser.print_help()
        sys.exit(0)

    if args.run_now:
        run_agent()

    if args.schedule:
        start_scheduler()